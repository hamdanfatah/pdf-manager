"""Verified compression: Aman (lossless) / Seimbang / Maksimal.

Pipeline (see docs/DECISIONS.md for the data behind every choice):

  G0 pre-flight  -> refuse signed PDFs (rewrite would invalidate signatures)
  Stage A        -> lossless: dedupe identical images/fonts, 1-bit images to
                    JBIG2 generic, Flate level 9, object streams (qpdf)
  Stage B        -> per-image adaptive ladder, smallest candidate first:
                    scans: bitonal JBIG2 (only text-only pages) -> [MRC] -> JPEG
                    photos: downsample + JPEG;  graphics: lossless PNG/Flate
                    Images are replaced *in place*, so links, outlines, forms,
                    tags and any OCR text layer are untouched.
  Gates          -> G1 qpdf --check, G2 PDFium render, G3 text identical,
                    G4 re-OCR of every changed page by two OCR models (no number
                    both models read on the original may be lost by either),
                    visual SSIM, G5 structure counts. A failing page climbs one
                    rung (higher quality) until it passes or keeps its original.
  Publish        -> atomic rename to a new file; the original is never touched.
"""
from __future__ import annotations

import hashlib
import shutil
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import cv2
import numpy as np
import pikepdf
from pikepdf import Name, PdfImage
from PIL import Image

from . import engines, imaging, pdfinfo, safeio, verify

Progress = Callable[[float, str], None]

MODES = {
    "lossless": {
        "label": "Aman (lossless)", "lossy": False,
        "photo_ladder": [], "scan_jpeg": [], "bitonal_scans": False, "mrc": [],
        "ocr_delta": 0.005, "ssim_min": 0.98,
    },
    "balanced": {
        "label": "Seimbang", "lossy": True,
        "photo_ladder": [(200, 75), (250, 85)],
        "scan_jpeg": [(200, 60), (200, 75), (250, 85)],
        "bitonal_scans": True, "mrc": [],
        "ocr_delta": 0.01, "ssim_min": 0.90,
    },
    "max": {
        "label": "Maksimal", "lossy": True,
        "photo_ladder": [(150, 60), (200, 75), (250, 85)],
        "scan_jpeg": [(150, 50), (200, 60), (200, 75)],
        # benchmark: MRC /4 = 29-30x but lost 1 number on a stamped page; /3 = 18-20x, 0 lost
        "bitonal_scans": True, "mrc": [(4, 30, 40), (3, 40, 50)],
        "ocr_delta": 0.01, "ssim_min": 0.85,
    },
}
# benchmark (10 scan pages, ind+eng): fast CER 0.0004 @ 0.97 s/page, best CER 0.0003 @ 2.07 s/page.
# The 2x faster model screens every changed page first; pages that pass are re-read by the other model
# (PageVerifier), because the two models misread different glyphs (docs/BENCHMARK.md section 4).
GATE_OCR_MODEL = "fast"
STRICT_OCR_DELTA = 0.005
MIN_GAIN = 0.10          # a re-encoded image must be >=10% smaller to be used
NO_GAIN_RATIO = 0.97     # final file must be <97% of the original, else keep original
SSIM_DPI = 100


class CompressError(RuntimeError):
    pass


@dataclass
class Unit:
    """One image XObject that may be re-encoded."""
    objgen: tuple
    kind: str                     # scan | photo | graphic | bitonal
    pages: list                   # 1-based
    dpi: float | None
    ladder: list = field(default_factory=list)   # list of (label, builder, lossy)
    level: int = 0                # index into ladder; == len(ladder) means original
    note: str = ""

    @property
    def done(self) -> bool:
        return self.level >= len(self.ladder)

    def label(self) -> str:
        return "asli (tidak diubah)" if self.done else self.ladder[self.level][0]

    @property
    def lossy(self) -> bool:
        return (not self.done) and self.ladder[self.level][2]


# ==========================================================================
# Stage A: lossless
# ==========================================================================
def _stream_key(s: pikepdf.Stream) -> tuple:
    d = tuple(sorted((str(k), repr(v)) for k, v in s.stream_dict.items() if k not in ("/Length",)))
    return d, hashlib.sha256(s.read_raw_bytes()).hexdigest()


def dedupe_streams(pdf: pikepdf.Pdf) -> int:
    """Merge byte-identical image and font-program streams (common after merges)."""
    font_files = set()
    for obj in pdf.objects:
        if isinstance(obj, pikepdf.Dictionary) and obj.get("/Type") == "/FontDescriptor":
            for k in ("/FontFile", "/FontFile2", "/FontFile3"):
                ff = obj.get(k)
                if isinstance(ff, pikepdf.Stream):
                    font_files.add(ff.objgen)
    canon: dict = {}
    dup: dict = {}
    for obj in pdf.objects:
        if not isinstance(obj, pikepdf.Stream):
            continue
        if obj.get("/Subtype") != "/Image" and obj.objgen not in font_files:
            continue
        try:
            key = _stream_key(obj)
        except Exception:
            continue
        if key in canon:
            dup[obj.objgen] = canon[key]
        else:
            canon[key] = obj
    if not dup:
        return 0

    def fix(container, depth=0):
        if depth > 50:
            return
        items = container.items() if isinstance(container, (pikepdf.Dictionary, pikepdf.Stream)) \
            else enumerate(container)
        for k, v in list(items):
            if isinstance(v, pikepdf.Stream) and v.is_indirect and v.objgen in dup:
                container[k] = dup[v.objgen]
            elif isinstance(v, (pikepdf.Dictionary, pikepdf.Array)) and not v.is_indirect:
                fix(v, depth + 1)

    for obj in list(pdf.objects):
        if isinstance(obj, (pikepdf.Dictionary, pikepdf.Stream, pikepdf.Array)):
            try:
                fix(obj)
            except Exception:
                continue
    for page in pdf.pages:  # page dicts may not be listed if direct in arrays
        fix(page.obj)
    return len(dup)


def _bitonal_to_jbig2(xo: pikepdf.Stream, cancel) -> bool:
    """Lossless 1-bit re-encode (CCITT/Flate -> JBIG2 generic) if smaller."""
    if xo.get("/BitsPerComponent", 1) != 1 or "/Decode" in xo or "/SMask" in xo:
        return False
    if _filters(xo) and _filters(xo)[-1] in ("JBIG2Decode", "JPXDecode", "DCTDecode"):
        return False
    is_mask = bool(xo.get("/ImageMask", False))
    cs = xo.get("/ColorSpace")
    if not is_mask and cs not in (Name.DeviceGray,):
        return False
    try:
        pil = PdfImage(xo).as_pil_image()
    except Exception:
        return False
    if pil.mode != "1":
        return False
    ink = ~np.asarray(pil, dtype=bool)  # PIL '1': True = white
    data = imaging.jbig2_generic(ink, cancel)
    if len(data) >= len(xo.read_raw_bytes()) * (1 - MIN_GAIN):
        return False
    xo.write(data, filter=Name.JBIG2Decode, type_check=False)
    if "/DecodeParms" in xo:
        del xo["/DecodeParms"]
    return True


def _filters(xo) -> list:
    f = xo.get("/Filter")
    if f is None:
        return []
    return [str(x)[1:] for x in f] if isinstance(f, pikepdf.Array) else [str(f)[1:]]


def save_pdf(pdf: pikepdf.Pdf, path: Path, keep_encryption: bool) -> None:
    pikepdf.settings.set_flate_compression_level(9)
    pdf.save(path, object_stream_mode=pikepdf.ObjectStreamMode.generate, compress_streams=True,
             recompress_flate=True, encryption=True if keep_encryption else None)


def stage_lossless(src: Path, dst: Path, password: str | None, cancel) -> dict:
    with pdfinfo.open_pdf(src, password) as pdf:
        encrypted = pdf.is_encrypted
        merged = dedupe_streams(pdf)
        converted = 0
        for obj in list(pdf.objects):
            if cancel is not None and cancel.is_set():
                raise engines.Cancelled("dibatalkan")
            if isinstance(obj, pikepdf.Stream) and obj.get("/Subtype") == "/Image":
                try:
                    if engines.have("jbig2") and _bitonal_to_jbig2(obj, cancel):
                        converted += 1
                except engines.Cancelled:
                    raise
                except Exception:
                    continue
        save_pdf(pdf, dst, encrypted)
    return {"deduplicated": merged, "bitonal_to_jbig2": converted, "encrypted": encrypted}


# ==========================================================================
# Stage B: candidate encoders
# ==========================================================================
def _decode(xo) -> np.ndarray | None:
    """Decode an 8-bit Gray/RGB image XObject to a numpy array, else None."""
    if xo.get("/BitsPerComponent", 8) != 8 or xo.get("/ImageMask", False) or "/Decode" in xo:
        return None
    fl = _filters(xo)
    if fl and fl[-1] in ("JPXDecode", "JBIG2Decode", "CCITTFaxDecode"):
        return None  # report: leave JPX as-is; bitonal handled in stage A
    cs = pdfinfo._cs_name(xo.get("/ColorSpace"))
    if cs not in ("DeviceRGB", "DeviceGray", "ICCBased/3", "ICCBased/1", "CalRGB", "CalGray"):
        return None
    try:
        pil = PdfImage(xo).as_pil_image()
    except Exception:
        return None
    if pil.mode not in ("RGB", "L"):
        return None
    return np.asarray(pil)


def _resample(arr: np.ndarray, src_dpi: float | None, target_dpi: int) -> np.ndarray:
    if not src_dpi or src_dpi <= target_dpi * 1.1:
        return arr
    f = target_dpi / src_dpi
    w, h = max(1, round(arr.shape[1] * f)), max(1, round(arr.shape[0] * f))
    return cv2.resize(arr, (w, h), interpolation=cv2.INTER_AREA)


def _spec_jpeg(arr: np.ndarray, quality: int, gray: bool, subsampling: int = 2) -> dict:
    if gray and arr.ndim == 3:
        arr = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    data = imaging.encode_jpeg(arr, quality, subsampling)
    return {"type": "image", "data": data, "filter": Name.DCTDecode, "width": arr.shape[1], "height": arr.shape[0],
            "bpc": 8, "gray": arr.ndim == 2, "parms": None}


def _spec_lossless(arr: np.ndarray) -> dict:
    im = Image.fromarray(arr)
    palette = None
    if im.mode == "RGB":
        colors = im.getcolors(256)
        if colors is not None:  # <=256 colours: lossless palette
            im = im.quantize(colors=len(colors), method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
            if len(im.getcolors(256) or []) != len(colors):
                im = Image.fromarray(arr)
    data, parms, plte = imaging.png_flate(im)
    if im.mode == "P":
        palette = plte
    return {"type": "image", "data": data, "filter": Name.FlateDecode, "width": im.width, "height": im.height,
            "bpc": parms["BitsPerComponent"], "gray": im.mode == "L", "parms": parms, "palette": palette}


def _spec_bitonal(arr: np.ndarray, dpi: float, cancel) -> dict:
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY) if arr.ndim == 3 else arr
    ink = imaging.sauvola_ink(gray, dpi or 300)
    data = imaging.jbig2_generic(ink, cancel)
    return {"type": "image", "data": data, "filter": Name.JBIG2Decode, "width": ink.shape[1], "height": ink.shape[0],
            "bpc": 1, "gray": True, "parms": None}


def _spec_mrc(arr: np.ndarray, dpi: float, factor: int, bg_q: int, fg_q: int, cancel) -> dict:
    rgb = arr if arr.ndim == 3 else cv2.cvtColor(arr, cv2.COLOR_GRAY2RGB)
    ink, bg, fg = imaging.mrc_layers(rgb, dpi or 300, factor)
    return {"type": "mrc", "mask": imaging.jbig2_generic(ink, cancel), "mask_w": ink.shape[1],
            "mask_h": ink.shape[0], "bg": imaging.encode_jpeg(bg, bg_q), "bg_w": bg.shape[1], "bg_h": bg.shape[0],
            "fg": imaging.encode_jpeg(fg, fg_q), "fg_w": fg.shape[1], "fg_h": fg.shape[0]}


def spec_size(spec: dict) -> int:
    if spec["type"] == "mrc":
        return len(spec["mask"]) + len(spec["bg"]) + len(spec["fg"])
    return len(spec["data"]) + len(spec.get("palette") or b"")


def apply_spec(pdf: pikepdf.Pdf, xo: pikepdf.Stream, spec: dict) -> None:
    for k in ("/DecodeParms", "/Decode", "/Interpolate", "/Alternates"):
        if k in xo:
            del xo[k]
    if spec["type"] == "image":
        xo.write(spec["data"], filter=spec["filter"], type_check=False)
        xo["/Width"], xo["/Height"], xo["/BitsPerComponent"] = spec["width"], spec["height"], spec["bpc"]
        if spec.get("palette"):
            base = xo.get("/ColorSpace", Name.DeviceRGB)
            n = len(spec["palette"]) // 3
            xo["/ColorSpace"] = pikepdf.Array([Name.Indexed, base, n - 1, pikepdf.String(spec["palette"])])
        elif spec["gray"]:
            cs = pdfinfo._cs_name(xo.get("/ColorSpace"))
            if cs not in ("DeviceGray", "ICCBased/1", "CalGray"):
                xo["/ColorSpace"] = Name.DeviceGray
        if spec["parms"]:
            xo["/DecodeParms"] = pikepdf.Dictionary({f"/{k}": v for k, v in spec["parms"].items()})
        return
    # MRC: turn the image XObject into a Form XObject drawing bg + masked fg.
    # The form's unit-square BBox matches how the page already places the image,
    # so the page content stream (and any OCR text layer) is left untouched.
    mask = pikepdf.Stream(pdf, spec["mask"], Type=Name.XObject, Subtype=Name.Image, Width=spec["mask_w"],
                          Height=spec["mask_h"], BitsPerComponent=1, ImageMask=True, Filter=Name.JBIG2Decode)
    bg = pikepdf.Stream(pdf, spec["bg"], Type=Name.XObject, Subtype=Name.Image, Width=spec["bg_w"],
                        Height=spec["bg_h"], BitsPerComponent=8, ColorSpace=Name.DeviceRGB, Filter=Name.DCTDecode)
    fg = pikepdf.Stream(pdf, spec["fg"], Type=Name.XObject, Subtype=Name.Image, Width=spec["fg_w"],
                        Height=spec["fg_h"], BitsPerComponent=8, ColorSpace=Name.DeviceRGB, Filter=Name.DCTDecode,
                        Mask=mask)
    for k in list(xo.keys()):
        if k not in ("/Type", "/Length"):  # /Length is managed by pikepdf
            del xo[k]
    xo.write(b"q /Bg Do Q q /Fg Do Q", type_check=False)
    xo["/Type"], xo["/Subtype"] = Name.XObject, Name.Form
    xo["/BBox"] = pikepdf.Array([0, 0, 1, 1])
    xo["/Resources"] = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Bg=bg, Fg=fg))


# ==========================================================================
# Building the units and their ladders
# ==========================================================================
def build_units(pdf: pikepdf.Pdf, page_classes: list, mode: dict, cancel) -> list:
    inv = pdfinfo.image_inventory(pdf)
    scan_pages = {p["page"] for p in page_classes if p["kind"] in ("scan", "scan_ocr")}
    units = []
    page_main: dict = {}
    for og, info in inv.items():  # the largest image on a scan page is "the scan"
        for p in info.pages:
            if p in scan_pages and (p not in page_main or info.width * info.height >
                                    inv[page_main[p]].width * inv[page_main[p]].height):
                page_main[p] = og
    scan_objs = set(page_main.values())
    for og, info in inv.items():
        if info.is_mask or info.bpc != 8 or info.min_dpi is None:
            continue
        if info.width * info.height < 64 * 64:
            continue  # icons/logos: nothing to gain, risk of visible damage
        kind = "scan" if og in scan_objs else "image"
        units.append(Unit(og, kind, sorted(info.pages), info.min_dpi))
    return units


def make_ladder(unit: Unit, arr: np.ndarray, mode: dict, analysis: dict | None, cancel) -> None:
    """Create (label, builder) candidates, smallest-expected first."""
    dpi = unit.dpi or 300
    lad = []  # (label, builder, lossy)
    if unit.kind == "scan":
        if mode["bitonal_scans"] and analysis and not analysis["has_color"] and not analysis["has_picture"]:
            lad.append(("scan → hitam-putih (binarisasi Sauvola) + JBIG2 lossless",
                        lambda a=arr: _spec_bitonal(a, dpi, cancel), True))
        for factor, bq, fq in mode["mrc"]:
            if dpi >= 200 and arr.ndim == 3 and analysis and analysis["has_color"]:
                lad.append((f"scan → MRC (mask JBIG2 + warna/latar JPEG ÷{factor})",
                            lambda a=arr, f=factor, b=bq, q=fq: _spec_mrc(a, dpi, f, b, q, cancel), True))
        gray = not (analysis and analysis["has_color"]) or arr.ndim == 2
        for tdpi, q in mode["scan_jpeg"]:
            tag = "abu-abu" if gray else "warna"
            lad.append((f"scan → JPEG {tag} {min(tdpi, round(dpi))} dpi q{q}",
                        lambda a=arr, t=tdpi, q=q, g=gray: _spec_jpeg(_resample(a, dpi, t), q, g), True))
    else:
        small = cv2.resize(arr, (min(128, arr.shape[1]), min(128, arr.shape[0])), interpolation=cv2.INTER_AREA)
        flat = small.reshape(-1, small.shape[2]) if small.ndim == 3 else small.reshape(-1, 1)
        n_colors = len(np.unique(flat, axis=0))
        if n_colors <= 64:
            unit.kind = "graphic"
            lad.append(("grafis → lossless (palet/PNG-Flate)", lambda a=arr: _spec_lossless(a), False))
        else:
            unit.kind = "photo"
            for tdpi, q in mode["photo_ladder"]:
                lad.append((f"foto → JPEG {min(tdpi, round(dpi))} dpi q{q}",
                            lambda a=arr, t=tdpi, q=q: _spec_jpeg(_resample(a, dpi, t), q, a.ndim == 2), True))
            lad.append(("foto → lossless (PNG-Flate)", lambda a=arr: _spec_lossless(a), False))
    unit.ladder = lad


# ==========================================================================
# Main entry
# ==========================================================================
def compress(src: str | Path, mode: str = "balanced", out_dir: str | Path | None = None,
             password: str | None = None, lang: str = "ind+eng", ocr_model: str = GATE_OCR_MODEL,
             strict: bool = False, use_ghostscript: bool = False, allow_signed: bool = False,
             suffix: str = " (terkompresi)", progress: Progress | None = None,
             cancel: threading.Event | None = None) -> dict:
    t0 = time.perf_counter()
    src = Path(src)
    cfg = MODES[mode]
    progress = progress or (lambda f, m: None)
    report: dict = {"operation": "compress", "input": str(src), "mode": mode, "mode_label": cfg["label"],
                    "size_in": src.stat().st_size, "gates": [], "units": [], "warnings": []}

    progress(0.02, "Pre-flight: memeriksa struktur dokumen")
    pre = pdfinfo.preflight(src, password)
    if pre.get("needs_password"):
        raise CompressError("PDF ini terkunci password. Masukkan password untuk membukanya.")
    report["preflight"] = {k: pre.get(k) for k in ("pages", "encrypted", "signed", "form_fields", "xfa",
                                                    "tagged", "pdfa", "outlines", "links", "attachments",
                                                    "javascript", "images", "space")}
    if pre.get("signed") and not allow_signed:
        report.update(status="refused", reason=(
            f"PDF berisi {pre['signed']} tanda tangan digital. Kompresi menulis ulang file dan PASTI "
            "membatalkan tanda tangan. Aktifkan 'izinkan membatalkan tanda tangan' bila Anda yakin."))
        return report
    if pre.get("pdfa"):
        report["warnings"].append(f"File mengklaim {pre['pdfa']}; kompresi lossy dapat membatalkan kepatuhan PDF/A.")
    if pre.get("xfa"):
        report["warnings"].append("File berisi form XFA (tidak didukung); konten XFA tidak diubah.")

    out_dir = Path(out_dir) if out_dir else src.parent
    final_name = safeio.candidate_path(src, suffix, out_dir)
    work = Path(tempfile.mkdtemp(prefix="pdfm-compress-"))
    try:
        # ---------------- Stage A ----------------
        progress(0.06, "Tahap A: optimasi lossless (dedup, JBIG2, Flate-9, object streams)")
        stage_a = work / "stage_a.pdf"
        report["lossless"] = stage_lossless(src, stage_a, password, cancel)
        base_struct = _struct(src, password)
        gates_a = [verify.gate_structure(stage_a, password), verify.gate_render(src, stage_a, password, password),
                   verify.gate_text(src, stage_a, password, password),
                   verify.gate_preserve(base_struct, _struct(stage_a, password))]
        if not all(g.passed for g in gates_a):
            report["warnings"].append("Tahap lossless gagal verifikasi; memakai file asli sebagai dasar. " +
                                      "; ".join(g.detail for g in gates_a if not g.passed))
            shutil.copyfile(src, stage_a)
        best = stage_a
        units: list = []
        page_info: dict = {}
        delta = STRICT_OCR_DELTA if strict else cfg["ocr_delta"]
        verifier = PageVerifier(src, password, lang, ocr_model, delta, cfg["ssim_min"], cancel)

        # ---------------- Stage B ----------------
        if cfg["lossy"]:
            best, units, page_info, verifier = _stage_b(src, stage_a, work, cfg, pre, password, lang, ocr_model,
                                                        delta, progress, cancel, report)
        elif report["lossless"]["bitonal_to_jbig2"]:
            pages = sorted(_changed_pages_bitonal(src, password))   # 0-based
            if pages:
                progress(0.5, "Memverifikasi halaman yang diubah ke JBIG2")
                verdicts = {p + 1: v for p, v in verifier.check(stage_a, pages).items()}
                g = verifier.gate(verdicts)
                report["gates"].append(g.to_json())
                if not g.passed:
                    shutil.copyfile(src, stage_a)

        # ---------------- optional Ghostscript (Maksimal) ----------------
        if use_ghostscript and mode == "max":
            gs_out = _try_ghostscript(src, work, pre, password, verifier, progress, cancel, report)
            if gs_out:
                gs_size, own_size = gs_out.stat().st_size, best.stat().st_size
                if gs_size < own_size:
                    best = gs_out
                    report["engine_used"] = "ghostscript"
                else:
                    report["warnings"].append(
                        f"Hasil Ghostscript lolos verifikasi tetapi lebih besar ({verify.id_decimal(gs_size / 1024, 0)} KB) "
                        f"daripada pipeline sendiri ({verify.id_decimal(own_size / 1024, 0)} KB); tidak dipakai.")

        # ---------------- final gates ----------------
        progress(0.93, "Verifikasi akhir (G1 struktur, G2 render, G3 teks, G5 preservasi)")
        final_gates = [verify.gate_structure(best, password), verify.gate_render(src, best, password, password),
                       verify.gate_text(src, best, password, password),
                       verify.gate_preserve(base_struct, _struct(best, password))]
        report["gates"] = [g.to_json() for g in final_gates] + report["gates"]
        if not all(g.passed for g in final_gates):
            raise CompressError("Verifikasi akhir gagal; file asli dipertahankan. " +
                                "; ".join(g.detail for g in final_gates if not g.passed))

        size_out = best.stat().st_size
        gs_used = report.get("engine_used") == "ghostscript"
        report["units"] = [] if gs_used else [
            {"pages": u.pages, "kind": u.kind, "action": u.label(), "dpi": round(u.dpi or 0), "lossy": u.lossy,
             "note": u.note} for u in units]
        report["pages"] = page_info
        report["lossy"] = gs_used or any(u.lossy for u in units)
        if size_out >= report["size_in"] * NO_GAIN_RATIO:
            report.update(status="no_gain", size_out=size_out,
                          reason="Hasil tidak lebih kecil secara berarti; tidak ada file baru yang dibuat.")
            return report
        tmp = safeio.temp_sibling(final_name)
        shutil.copyfile(best, tmp)
        out = safeio.publish(tmp, final_name)
        report.update(status="ok", output=str(out), size_out=size_out,
                      saved_pct=round(100 * (1 - size_out / report["size_in"]), 1),
                      ratio=round(report["size_in"] / max(1, size_out), 2))
        return report
    finally:
        report["duration_s"] = round(time.perf_counter() - t0, 2)
        report["engines"] = engines.versions()
        shutil.rmtree(work, ignore_errors=True)


def _struct(path: Path, password: str | None) -> dict:
    pre = pdfinfo.preflight(path, password, with_pages=False)
    return {k: pre.get(k) for k in verify.PRESERVE_KEYS}


def _changed_pages_bitonal(src: Path, password: str | None) -> set:
    pages = set()
    with pdfinfo.open_pdf(src, password) as pdf:
        for og, info in pdfinfo.image_inventory(pdf).items():
            if info.bpc == 1 and not set(info.filters) & {"JBIG2Decode"}:
                pages.update(p - 1 for p in info.pages)
    return pages


class PageVerifier:
    """G4 readability check of changed pages against the original, shared by every path that alters pixels.

    Per page: OCR distance under the primary model and SSIM are measured first; a page that passes both
    is read again by the second model and must keep every consensus number token (verify.compare_dual).
    The original's OCR and renders are cached, so trying several candidates only costs the candidate side.
    """

    def __init__(self, src: Path, password, lang: str, model: str, delta: float, ssim_min: float, cancel,
                 tokens=verify.number_tokens):
        self.src, self.password, self.lang, self.cancel, self.tokens = src, password, lang, cancel, tokens
        self.model, self.alt = model, ("best" if model == "fast" else "fast")
        self.delta, self.ssim_min = delta, ssim_min
        self.orig: dict = {}
        self.orig_alt: dict = {}
        self.orig_small: dict = {}
        self.rot: dict = {}      # page -> clockwise degrees that make its text upright (same for both sides)

    def check(self, cand: Path, pages: list, say=None) -> dict:
        """Verdict per 0-based page index for ``cand``."""
        say = say or (lambda m: None)
        pw = self.password
        need = [p for p in pages if p not in self.orig]
        if need:
            say(f"OCR referensi dari halaman asli ({len(need)} halaman)")
            self.rot.update(verify.detect_rotations(self.src, need, pw, self.cancel))
            self.orig.update(verify.ocr_pages(self.src, need, self.lang, self.model, pw, self.cancel, self.rot))
            for p in need:
                self.orig_small[p] = verify.render_page_gray(self.src, p, SSIM_DPI, pw)
        say(f"OCR ulang {len(pages)} halaman hasil kompresi ({self.model})")
        cand_ocr = verify.ocr_pages(cand, pages, self.lang, self.model, pw, self.cancel, self.rot)
        ssims = {p: imaging.ssim(self.orig_small[p], verify.render_page_gray(cand, p, SSIM_DPI, pw)) for p in pages}
        prim = {p: verify.compare_ocr(self.orig[p], cand_ocr[p], self.tokens) for p in pages}
        # pages that already fail on text distance or SSIM need no second model
        viable = [p for p in pages if prim[p]["diff_rate"] <= self.delta and ssims[p] >= self.ssim_min]
        cand_alt: dict = {}
        if viable:
            say(f"Verifikasi dengan model OCR kedua ({self.alt}), {len(viable)} halaman")
            need_alt = [p for p in viable if p not in self.orig_alt]
            if need_alt:
                self.orig_alt.update(verify.ocr_pages(self.src, need_alt, self.lang, self.alt, pw, self.cancel,
                                                      self.rot))
            cand_alt = verify.ocr_pages(cand, viable, self.lang, self.alt, pw, self.cancel, self.rot)
        out = {}
        for p in pages:
            if p in cand_alt:
                r = verify.compare_dual(self.orig[p], cand_ocr[p], self.orig_alt[p], cand_alt[p], self.tokens)
                ok = r["diff_rate"] <= self.delta and not r["missing_numbers"]
            else:
                r = dict(prim[p], diff_rates=[round(prim[p]["diff_rate"], 5), None])
                ok = False
            out[p] = {"ocr_delta": round(r["diff_rate"], 5),
                      "ocr_delta_models": {self.model: r["diff_rates"][0], self.alt: r["diff_rates"][1]},
                      "numbers": r["numbers"], "missing_numbers": r["missing_numbers"][:10],
                      "ssim": round(ssims[p], 4), "passed": ok}
        return out

    def gate(self, verdicts: dict) -> verify.Gate:
        """Summarise verdicts (keyed by 1-based page) as the G4 gate."""
        failed = sorted(p for p, v in verdicts.items() if not v["passed"])
        models = f"2 model ({self.model}+{self.alt})"
        if failed:
            lost = sorted({t for p in failed for t in verdicts[p]["missing_numbers"]})
            return verify.Gate("G4 OCR", False, f"Keterbacaan turun pada halaman {failed[:10]} menurut {models}" +
                               (f"; angka hilang: {', '.join(lost[:5])}" if lost else ""),
                               {"failed": {p: verdicts[p] for p in failed[:20]}})
        if not verdicts:
            return verify.Gate("G4 OCR", True, "Tidak ada halaman bergambar yang perlu diuji ulang")
        return verify.Gate("G4 OCR", True, (
            f"{len(verdicts)} halaman berubah di-OCR ulang dengan {models}; selisih maks "
            f"{verify.id_decimal(max(v['ocr_delta'] for v in verdicts.values()) * 100, 2)}%; "
            f"{sum(v['numbers'] for v in verdicts.values())} token angka utuh; "
            f"SSIM min {verify.id_decimal(min(v['ssim'] for v in verdicts.values()), 3)}"))


def _stage_b(src, stage_a, work, cfg, pre, password, lang, model, delta, progress, cancel, report):
    page_classes = pre.get("page_classes") or pdfinfo.classify_pages(src, password)
    with pdfinfo.open_pdf(stage_a, password) as pdf:
        units = build_units(pdf, page_classes, cfg, cancel)
        progress(0.12, f"Tahap B: menganalisis {len(units)} gambar")
        by_og = {}
        for i, u in enumerate(units):
            if cancel is not None and cancel.is_set():
                raise engines.Cancelled("dibatalkan")
            xo = pdf.get_object(u.objgen)
            arr = _decode(xo)
            if arr is None:
                u.note = "format gambar dilewati (CMYK/JPX/Indexed/mask)"
                continue
            analysis = imaging.analyze_scan(arr) if u.kind == "scan" else None
            make_ladder(u, arr, cfg, analysis, cancel)
            u.note = "" if analysis is None else (
                f"warna={analysis['has_color']} foto={analysis['has_picture']}")
            by_og[u.objgen] = (arr, len(xo.read_raw_bytes()))
            progress(0.12 + 0.18 * (i + 1) / max(1, len(units)), f"Menganalisis gambar {i + 1}/{len(units)}")
    units = [u for u in units if u.ladder]
    cache: dict = {}

    def spec_for(u: Unit):
        key = (u.objgen, u.level)
        if key not in cache:
            label, builder, _lossy = u.ladder[u.level]
            try:
                spec = builder()
            except engines.Cancelled:
                raise
            except Exception as e:  # encoder failure -> treat as "not usable"
                spec = None
                report["warnings"].append(f"Encoder gagal untuk {label}: {e}")
            if spec is not None and spec_size(spec) >= by_og[u.objgen][1] * (1 - MIN_GAIN):
                spec = None  # not meaningfully smaller
            cache[key] = spec
        return cache[key]

    # skip rungs that do not shrink the image
    for u in units:
        while not u.done and spec_for(u) is None:
            u.level += 1

    def bump(u: Unit) -> None:
        u.level += 1
        while not u.done and spec_for(u) is None:
            u.level += 1

    verifier = PageVerifier(src, password, lang, model, delta, cfg["ssim_min"], cancel)
    verdicts: dict = {}   # (page, levels-on-page) -> page result; avoids re-OCR of unchanged pages
    page_state: dict = {}
    final = stage_a
    max_rounds = max((len(u.ladder) for u in units), default=0) + 1
    for rnd in range(max_rounds):
        active = [u for u in units if not u.done]
        if not active:
            final = stage_a
            break
        cand = work / f"cand_{rnd}.pdf"
        with pdfinfo.open_pdf(stage_a, password) as pdf:
            for u in active:
                apply_spec(pdf, pdf.get_object(u.objgen), spec_for(u))
            save_pdf(pdf, cand, pdf.is_encrypted)
        g1 = verify.gate_structure(cand, password)
        g2 = verify.gate_render(src, cand, password, password)
        if not (g1.passed and g2.passed):
            report["warnings"].append(f"Kandidat ronde {rnd + 1} gagal ({g1.detail}; {g2.detail}); semua gambar "
                                      "dinaikkan ke kualitas lebih tinggi.")
            for u in active:
                bump(u)
            continue
        on_page: dict = {}
        for u in active:
            for p in u.pages:
                on_page.setdefault(p - 1, []).append((u.objgen, u.level))
        todo = [p for p in sorted(on_page) if (p, tuple(sorted(on_page[p]))) not in verdicts]
        if todo:
            frac = min(0.88, 0.36 + 0.5 * rnd / max_rounds)
            res = verifier.check(cand, todo, lambda m, f=frac, r=rnd: progress(f, f"Ronde {r + 1}: {m}"))
            for p, v in res.items():
                verdicts[(p, tuple(sorted(on_page[p])))] = dict(v, round=rnd + 1)
        failed = set()
        for p in on_page:
            v = verdicts[(p, tuple(sorted(on_page[p])))]
            page_state[p + 1] = v
            if not v["passed"]:
                failed.add(p + 1)
        if not failed:
            final = cand
            break
        for u in active:
            if set(u.pages) & failed:
                bump(u)
    else:
        final = stage_a  # safety net: ladder exhausted without a passing round
        for u in units:
            u.level = len(u.ladder)
    if final is not stage_a:
        report["gates"].append(verifier.gate(page_state).to_json())
    return final, units, page_state, verifier


def _try_ghostscript(src, work, pre, password, verifier: PageVerifier, progress, cancel, report):
    if not engines.have("ghostscript"):
        report["warnings"].append("Ghostscript tidak terpasang; mode Ghostscript dilewati.")
        return None
    if pre.get("form_fields") or pre.get("tagged") or pre.get("signed") or pre.get("encrypted") \
            or pre.get("attachments"):
        report["warnings"].append("Ghostscript dilewati: dokumen punya form/tag/lampiran/enkripsi yang "
                                  "akan dirusak oleh penulisan ulang Ghostscript.")
        return None
    progress(0.9, "Mencoba Ghostscript (AGPL) dengan parameter eksplisit")
    out = work / "gs.pdf"
    args = ["-dSAFER", "-dBATCH", "-dNOPAUSE", "-dQUIET", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.7",
            "-dPDFSETTINGS=/ebook", "-dDetectDuplicateImages=true", "-dColorImageDownsampleType=/Bicubic",
            "-dGrayImageDownsampleType=/Bicubic", "-dColorImageResolution=150", "-dGrayImageResolution=150",
            "-dDownsampleMonoImages=false", "-dColorConversionStrategy=/LeaveColorUnchanged",
            "-dEmbedAllFonts=true", "-dSubsetFonts=true", "-dCompressFonts=true",
            f"-sOutputFile={out}", src]
    try:
        engines.run("ghostscript", args, timeout=1800, memory_mb=4096, cancel=cancel)
    except engines.Cancelled:
        raise
    except Exception as e:
        report["warnings"].append(f"Ghostscript gagal: {e}")
        return None
    gates = [verify.gate_structure(out), verify.gate_render(src, out, password),
             verify.gate_text(src, out, password), verify.gate_preserve(_struct(src, password), _struct(out, None))]
    if all(g.passed for g in gates):
        # Ghostscript re-encodes every image it meets, so every page that shows one is re-read, with the
        # same two-model rule as the own pipeline. Without a page classification, all pages are re-read.
        classes = pre.get("page_classes")
        pages = ([i for i, p in enumerate(classes) if p.get("image_cover", 0) > 0] if classes
                 else list(range(pre.get("pages") or 0)))
        if pages:
            progress(0.91, f"Memverifikasi hasil Ghostscript ({len(pages)} halaman bergambar)")
            gates.append(verifier.gate({p + 1: v for p, v in verifier.check(out, pages).items()}))
    report["ghostscript_gates"] = [g.to_json() for g in gates]
    if all(g.passed for g in gates):
        return out
    report["warnings"].append("Hasil Ghostscript ditolak oleh verifikasi: " +
                              "; ".join(g.detail for g in gates if not g.passed))
    return None
