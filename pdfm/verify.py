"""Verification gates run on every output before it is published.

G1 structure : qpdf --check exit code (0 ok, 3 warnings, 2 errors)
G2 render    : every page renders in PDFium (an engine independent of the writer)
               with identical page count, size and rotation
G3 text      : extracted text of born-digital pages is unchanged
G4 OCR       : pages whose pixels changed are rendered at 300 dpi and re-OCR'd by
               two models; the CER increase must stay under a threshold and no
               number token both models read on the original may disappear under
               either (catches Xerox-style digit substitution; see compare_dual)
G5 preserve  : links, outlines, form fields, tags, attachments, title kept
G6 size      : output must be meaningfully smaller (checked by the caller)

Local benchmark (docs/BENCHMARK.md) showed why G2/G4 are mandatory: MuPDF
1.28.6 rewrite_images silently corrupted grayscale scans (CER 0.0003 -> 0.54)
while ``qpdf --check`` still reported the file as clean.
"""
from __future__ import annotations

import concurrent.futures as cf
import os
import re
import tempfile
import threading
import unicodedata
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from PIL import Image
from rapidfuzz.distance import Levenshtein

from . import engines

OCR_DPI = 300


def id_decimal(x: float, places: int) -> str:
    """Indonesian decimal for user-facing text: 0.585 -> '0,59' (half-up on the shortest repr, like the UI)."""
    q = Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)
    whole, _, frac = f"{q:f}".partition(".")
    whole = f"{int(whole):,}".replace(",", ".") if whole.lstrip("-").isdigit() else whole
    return whole + ("," + frac if frac else "")


@dataclass
class Gate:
    name: str
    passed: bool
    detail: str = ""
    data: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {"name": self.name, "passed": self.passed, "detail": self.detail, "data": self.data}


# --------------------------------------------------------------------------
# G1 structure
# --------------------------------------------------------------------------
def gate_structure(path: Path, password: str | None = None) -> Gate:
    args = ["--check"]
    if password:
        args.append(f"--password={password}")
    try:
        cp = engines.run("qpdf", [*args, path], ok_codes=(0, 2, 3), timeout=600)
    except Exception as e:
        return Gate("G1 struktur", False, f"qpdf --check tidak bisa dijalankan: {e}")
    code = cp.returncode
    msg = (cp.stdout + cp.stderr).decode("utf-8", errors="replace").strip().splitlines()
    tail = " | ".join(msg[-3:])
    if code == 0:
        return Gate("G1 struktur", True, "qpdf --check bersih")
    if code == 3:
        return Gate("G1 struktur", True, f"qpdf --check: peringatan ({tail})", {"warnings": True})
    return Gate("G1 struktur", False, f"qpdf --check menemukan error: {tail}")


# --------------------------------------------------------------------------
# G2 render
# --------------------------------------------------------------------------
_PDFIUM_LOCK = threading.Lock()  # PDFium is not thread-safe


def page_geometry(path: Path, password: str | None = None) -> list[tuple]:
    with _PDFIUM_LOCK:
        doc = pdfium.PdfDocument(str(path), password=password)
        try:
            out = []
            for i in range(len(doc)):
                p = doc[i]
                w, h = p.get_size()
                out.append((round(w, 1), round(h, 1), p.get_rotation()))
                p.close()
            return out
        finally:
            doc.close()


def gate_render(orig: Path, out: Path, password: str | None = None, out_password: str | None = None,
                check_geometry: bool = True) -> Gate:
    try:
        g_out = page_geometry(out, out_password)
        with _PDFIUM_LOCK:
            doc = pdfium.PdfDocument(str(out), password=out_password)
            try:
                for i in range(len(doc)):  # render every page small: catches undecodable streams
                    pg = doc[i]
                    pg.render(scale=36 / 72).close()
                    pg.close()
            finally:
                doc.close()
    except Exception as e:
        return Gate("G2 render", False, f"Output tidak bisa dirender oleh PDFium: {e}")
    if not check_geometry:
        return Gate("G2 render", True, f"{len(g_out)} halaman dirender")
    g_in = page_geometry(orig, password)
    if len(g_in) != len(g_out):
        return Gate("G2 render", False, f"Jumlah halaman berubah: {len(g_in)} -> {len(g_out)}")
    bad = [i + 1 for i, (a, b) in enumerate(zip(g_in, g_out)) if a != b]
    if bad:
        return Gate("G2 render", False, f"Ukuran/rotasi halaman berubah pada halaman {bad[:10]}")
    return Gate("G2 render", True, f"{len(g_out)} halaman dirender, geometri identik")


# --------------------------------------------------------------------------
# G3 text layer
# --------------------------------------------------------------------------
_LIGS = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "­": ""}


def normalize_text(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    for k, v in _LIGS.items():
        s = s.replace(k, v)
    return re.sub(r"\s+", " ", s).strip()


def page_texts(path: Path, password: str | None = None) -> list[str]:
    with _PDFIUM_LOCK:
        doc = pdfium.PdfDocument(str(path), password=password)
        try:
            out = []
            for i in range(len(doc)):
                p = doc[i]
                tp = p.get_textpage()
                out.append(tp.get_text_range())
                tp.close()
                p.close()
            return out
        finally:
            doc.close()


def gate_text(orig: Path, out: Path, password: str | None = None, out_password: str | None = None) -> Gate:
    a = page_texts(orig, password)
    b = page_texts(out, out_password)
    if len(a) != len(b):
        return Gate("G3 teks", False, "Jumlah halaman berbeda")
    changed = [i + 1 for i, (x, y) in enumerate(zip(a, b)) if normalize_text(x) != normalize_text(y)]
    if changed:
        sims = [1 - Levenshtein.normalized_distance(normalize_text(a[i - 1]), normalize_text(b[i - 1]))
                for i in changed]
        return Gate("G3 teks", False, f"Teks berubah pada halaman {changed[:10]} (kemiripan min {id_decimal(min(sims), 4)})",
                    {"pages": changed})
    n = sum(len(normalize_text(x)) for x in a)
    if n == 0:
        return Gate("G3 teks", True, "Tidak ada lapisan teks (dokumen scan); keterbacaan diuji lewat OCR")
    return Gate("G3 teks", True, f"Teks identik ({n:,} karakter)".replace(",", "."))


# --------------------------------------------------------------------------
# G4 OCR re-check
# --------------------------------------------------------------------------
NUM_RE = re.compile(r"\S*\d\S*")
VALUE_RE = re.compile(r"\d+(?:[.,:/\-]\d+)*")


def number_tokens(s: str) -> list[str]:
    """Whole whitespace tokens containing a digit ('AB-123', '95,06%', URLs): any changed character
    counts. Used where pixels change (compression), because degradation can alter letters in codes."""
    return [t.strip(".,:;()[]{}\"'") for t in NUM_RE.findall(s)]


def numeric_values(s: str) -> list[str]:
    """Only the numbers themselves, separators included ('95,06', '1.234.567', '2026'). Used where
    glyph shapes change but stay crisp (font substitution): there the risk is a wrong glyph mapping,
    which changes digits or separators, while a model reading a letter next to a number differently
    under another typeface (seen: '//example' -> '//fexample' at 8 pt) is not a loss of the number."""
    return VALUE_RE.findall(s)


def render_page_gray(path: Path, index: int, dpi: int = OCR_DPI, password: str | None = None) -> np.ndarray:
    with _PDFIUM_LOCK:
        doc = pdfium.PdfDocument(str(path), password=password)
        try:
            page = doc[index]
            bmp = page.render(scale=dpi / 72.0, grayscale=True)
            arr = bmp.to_numpy()
            arr = arr[..., 0].copy() if arr.ndim == 3 else arr.copy()
            bmp.close()
            page.close()
            return arr
        finally:
            doc.close()


def ocr_array(gray: np.ndarray, lang: str = "ind+eng", model: str = "best", timeout: float = 300,
              cancel=None) -> str:
    with tempfile.TemporaryDirectory(prefix="pdfm-ocr-") as td:
        png = Path(td) / "p.png"
        Image.fromarray(gray).save(png, dpi=(OCR_DPI, OCR_DPI))
        cp = engines.run("tesseract", [png, "stdout", "-l", lang, "--tessdata-dir", engines.tessdata_dir(model)],
                         timeout=timeout, memory_mb=2048, extra_env={"OMP_THREAD_LIMIT": "1"}, cancel=cancel)
        return cp.stdout.decode("utf-8", errors="replace")


def compare_ocr(ref: str, cand: str, tokens=number_tokens) -> dict:
    a, b = normalize_text(ref), normalize_text(cand)
    nums_a, nums_b = tokens(ref), tokens(cand)
    pool: dict = {}
    for t in nums_b:
        pool[t] = pool.get(t, 0) + 1
    missing = []
    for t in nums_a:
        if pool.get(t, 0) > 0:
            pool[t] -= 1
        else:
            missing.append(t)
    return {"diff_rate": Levenshtein.distance(a, b) / max(1, len(a)), "ref_len": len(a),
            "numbers": len(nums_a), "missing_numbers": missing}


def _counts(tokens: list[str]) -> dict:
    c: dict = {}
    for t in tokens:
        c[t] = c.get(t, 0) + 1
    return c


def compare_dual(ref_a: str, cand_a: str, ref_b: str, cand_b: str, tokens=number_tokens) -> dict:
    """Two-model OCR comparison of an original page (ref) and its compressed version (cand).

    Number rule: every number token that *both* models read identically on the
    original ("consensus" tokens) must still be read by *each* model on the
    compressed page. A token only one model reads on the original is already
    ambiguous in the source and is not required - this avoids false alarms such
    as '67,39%' misread as '67,394' on the original by one model only.

    Requiring survival under both models catches fragile glyphs that one model
    still reads and the other no longer does (benchmark: MRC turned '95,06%'
    into '95,062.' for tessdata_best while tessdata_fast still read it).
    """
    ra, rb = compare_ocr(ref_a, cand_a, tokens), compare_ocr(ref_b, cand_b, tokens)
    na, nb = _counts(tokens(ref_a)), _counts(tokens(ref_b))
    consensus = {t: min(n, nb[t]) for t, n in na.items() if t in nb}
    ca, cb = _counts(tokens(cand_a)), _counts(tokens(cand_b))
    lost = []
    for t, n in consensus.items():
        short = n - min(ca.get(t, 0), cb.get(t, 0))
        lost.extend([t] * max(0, short))
    return {"diff_rate": max(ra["diff_rate"], rb["diff_rate"]),
            "diff_rates": [round(ra["diff_rate"], 5), round(rb["diff_rate"], 5)],
            "ref_len": ra["ref_len"], "numbers": sum(consensus.values()), "missing_numbers": lost}


def ocr_workers() -> int:
    return max(1, min(8, (os.cpu_count() or 2) - 1))


OSD_MIN_CONFIDENCE = 5.0
_OSD_ROTATE = re.compile(r"Rotate:\s*(\d+)")
_OSD_CONF = re.compile(r"Orientation confidence:\s*([\d.]+)")


def detect_rotation(gray: np.ndarray, cancel=None) -> int:
    """Clockwise degrees (0/90/180/270) that make the page's text upright (Tesseract OSD); 0 when unsure.

    Sideways or upside-down text (a page turned with /Rotate, a scan fed in the wrong way) OCRs as
    noise, and comparing noise with noise is meaningless; the verifier turns both renders upright first.
    """
    with tempfile.TemporaryDirectory(prefix="pdfm-osd-") as td:
        png = Path(td) / "p.png"
        Image.fromarray(gray).save(png, dpi=(OCR_DPI, OCR_DPI))
        try:  # exit code 1 = "too few characters" (blank or picture page)
            cp = engines.run("tesseract", [png, "stdout", "--psm", "0", "-l", "osd", "--tessdata-dir",
                                           engines.tessdata_dir("fast")], timeout=120, memory_mb=1024,
                             extra_env={"OMP_THREAD_LIMIT": "1"}, cancel=cancel, ok_codes=(0, 1))
        except engines.Cancelled:
            raise
        except Exception:  # noqa: BLE001 - orientation is a refinement; never fail the job on it
            return 0
    out = cp.stdout.decode("utf-8", errors="replace")
    rot, conf = _OSD_ROTATE.search(out), _OSD_CONF.search(out)
    if not rot or not conf or float(conf.group(1)) < OSD_MIN_CONFIDENCE:
        return 0
    return int(rot.group(1)) % 360


def upright(gray: np.ndarray, rotation: int) -> np.ndarray:
    return np.ascontiguousarray(np.rot90(gray, k=(-(rotation // 90)) % 4)) if rotation else gray


def detect_rotations(path: Path, pages: list[int], password: str | None = None, cancel=None) -> dict[int, int]:
    imgs = {i: render_page_gray(path, i, OCR_DPI, password) for i in pages}
    with cf.ThreadPoolExecutor(max_workers=ocr_workers()) as ex:
        futs = {i: ex.submit(detect_rotation, imgs[i], cancel) for i in pages}
        return {i: f.result() for i, f in futs.items()}


def ocr_pages(path: Path, pages: list[int], lang: str, model: str, password: str | None = None,
              cancel=None, rotations: dict[int, int] | None = None) -> dict[int, str]:
    """OCR rendered pages (0-based indices) in parallel Tesseract processes, each turned upright first
    when ``rotations`` says so (detect_rotations of the original page)."""
    rotations = rotations or {}
    imgs = {i: upright(render_page_gray(path, i, OCR_DPI, password), rotations.get(i, 0)) for i in pages}
    with cf.ThreadPoolExecutor(max_workers=ocr_workers()) as ex:
        futs = {i: ex.submit(ocr_array, imgs[i], lang, model, 300, cancel) for i in pages}
        return {i: f.result() for i, f in futs.items()}


# --------------------------------------------------------------------------
# G5 preservation
# --------------------------------------------------------------------------
PRESERVE_KEYS = ("pages", "links", "outlines", "form_fields", "tagged", "attachments", "title")


def gate_preserve(before: dict, after: dict, allow: set | None = None) -> Gate:
    allow = allow or set()
    diffs = []
    for k in PRESERVE_KEYS:
        if k in allow:
            continue
        if before.get(k) != after.get(k):
            diffs.append(f"{k}: {before.get(k)!r} -> {after.get(k)!r}")
    if diffs:
        return Gate("G5 preservasi", False, "; ".join(diffs))
    return Gate("G5 preservasi", True, "Link, bookmark, form, tag, lampiran, dan judul utuh")
