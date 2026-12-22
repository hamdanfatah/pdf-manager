"""Benchmark PDF compression pipelines on the generated corpus.

For every (document, pipeline) pair this measures:
  size / ratio / wall time, qpdf --check status, page count,
  SSIM of rendered pages vs. the original render,
  OCR accuracy of the *rendered compressed image* vs. ground truth (CER, WER),
  recall of number tokens (detects digit substitution, e.g. lossy JBIG2),
  and for born-digital files: text-layer similarity, link and bookmark counts.

Usage:  python -I run_bench.py <corpus_dir> <work_dir> [--only name1,name2]
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
import pikepdf
import pymupdf
import pypdfium2 as pdfium
from rapidfuzz.distance import Levenshtein
from skimage.filters import threshold_sauvola
from skimage.metrics import structural_similarity

ROOT = Path(__file__).resolve().parent.parent
ENG = ROOT / "engines"
QPDF = ENG / "qpdf" / "bin" / "qpdf.exe"
GS = ENG / "ghostscript" / "bin" / "gswin64c.exe"
TESS = ENG / "tesseract" / "tesseract.exe"
TESSDATA_BEST = ENG / "tesseract" / "tessdata_best"
JBIG2 = ENG / "jbig2enc" / "jbig2.exe"

OCR_LANG = "ind+eng"
EVAL_DPI = 300
SSIM_DPI = 100
NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def run(cmd: list, env=None, timeout=900) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], capture_output=True, env=env, timeout=timeout,
                          creationflags=NO_WINDOW)


# ==========================================================================
# Pipelines: each takes (src, dst, kind) and writes dst
# ==========================================================================
def p_qpdf_lossless(src: Path, dst: Path, kind: str) -> None:
    r = run([QPDF, "--object-streams=generate", "--recompress-flate", "--compression-level=9", src, dst])
    if r.returncode not in (0, 3):
        raise RuntimeError(r.stderr.decode(errors="replace"))


def p_mupdf_lossless(src: Path, dst: Path, kind: str) -> None:
    with pymupdf.open(src) as doc:
        doc.save(dst, garbage=4, deflate=True, use_objstms=1)


def _mupdf_images(dpi_target: int, quality: int):
    def f(src: Path, dst: Path, kind: str) -> None:
        with pymupdf.open(src) as doc:
            doc.rewrite_images(dpi_threshold=int(dpi_target * 1.1), dpi_target=dpi_target, quality=quality)
            doc.save(dst, garbage=4, deflate=True, use_objstms=1)
    return f


def _gs(preset: str, extra: list | None = None):
    def f(src: Path, dst: Path, kind: str) -> None:
        cmd = [GS, "-dSAFER", "-dBATCH", "-dNOPAUSE", "-dQUIET", "-sDEVICE=pdfwrite",
               "-dCompatibilityLevel=1.7", f"-dPDFSETTINGS=/{preset}", "-dDetectDuplicateImages=true",
               *(extra or []), f"-sOutputFile={dst}", src]
        r = run(cmd)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode(errors="replace")[-800:])
    return f


def ocrmypdf_env() -> dict:
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join([str(TESS.parent), str(JBIG2.parent), env.get("PATH", "")])
    env["TESSDATA_PREFIX"] = str(TESSDATA_BEST)
    return env


def _ocrmypdf(level: int):
    def f(src: Path, dst: Path, kind: str) -> None:
        cmd = [sys.executable, "-I", "-m", "ocrmypdf", "-q", "-O", str(level), "--output-type", "pdf",
               "--rasterizer", "pypdfium", "-l", OCR_LANG, "-j", "8"]
        cmd += ["--mode", "skip"] if kind == "digital" else []
        r = run(cmd + [src, dst], env=ocrmypdf_env(), timeout=1800)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode(errors="replace")[-1500:])
    return f


# ---------- custom scan pipelines (image-only inputs) ---------------------
def page_images(src: Path):
    """Yield (rgb ndarray, page width pt, page height pt, dpi) for single-image scan pages."""
    with pymupdf.open(src) as doc:
        for page in doc:
            xref = page.get_images(full=True)[0][0]
            data = doc.extract_image(xref)["image"]
            arr = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            rgb = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
            dpi = round(rgb.shape[1] / (page.rect.width / 72.0))
            yield rgb, page.rect.width, page.rect.height, dpi


def binarize(gray: np.ndarray, dpi: int) -> np.ndarray:
    """Sauvola local threshold; returns bool array, True = ink."""
    window = int(dpi / 4) | 1
    thr = threshold_sauvola(gray, window_size=window, k=0.2)
    ink = gray < thr
    # drop isolated speckles (1-2 px) that only cost bytes
    n, labels, stats, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8)
    small = stats[:, cv2.CC_STAT_AREA] <= 2
    small[0] = False
    ink[small[labels]] = False
    return ink


def jbig2_generic(ink: np.ndarray, tmp: Path, tag: str) -> bytes:
    png = tmp / f"{tag}.png"
    cv2.imwrite(str(png), np.where(ink, 0, 255).astype(np.uint8))
    r = run([JBIG2, "-p", png])
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError(r.stderr.decode(errors="replace"))
    return r.stdout


def new_page(pdf: pikepdf.Pdf, w_pt: float, h_pt: float, xobjects: dict, content: str) -> None:
    page = pikepdf.Dictionary(
        Type=pikepdf.Name.Page, MediaBox=[0, 0, w_pt, h_pt],
        Resources=pikepdf.Dictionary(XObject=pikepdf.Dictionary(xobjects)),
        Contents=pdf.make_stream(content.encode()))
    pdf.pages.append(pikepdf.Page(page))


def jbig2_image(pdf: pikepdf.Pdf, data: bytes, w: int, h: int, globals_obj=None, mask=False):
    d = dict(Type=pikepdf.Name.XObject, Subtype=pikepdf.Name.Image, Width=w, Height=h,
             BitsPerComponent=1, Filter=pikepdf.Name.JBIG2Decode)
    if mask:
        d["ImageMask"] = True
    else:
        d["ColorSpace"] = pikepdf.Name.DeviceGray
    if globals_obj is not None:
        d["DecodeParms"] = pikepdf.Dictionary(JBIG2Globals=globals_obj)
    return pikepdf.Stream(pdf, data, **d)


def jpeg_image(pdf: pikepdf.Pdf, rgb: np.ndarray, quality: int, gray: bool = False):
    if gray:
        ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY) if rgb.ndim == 3 else rgb,
                               [cv2.IMWRITE_JPEG_QUALITY, quality])
        cs = pikepdf.Name.DeviceGray
    else:
        ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, quality])
        cs = pikepdf.Name.DeviceRGB
    h, w = rgb.shape[:2]
    return pikepdf.Stream(pdf, buf.tobytes(), Type=pikepdf.Name.XObject, Subtype=pikepdf.Name.Image,
                          Width=w, Height=h, ColorSpace=cs, BitsPerComponent=8, Filter=pikepdf.Name.DCTDecode)


def save_pikepdf(pdf: pikepdf.Pdf, dst: Path) -> None:
    pdf.save(dst, object_stream_mode=pikepdf.ObjectStreamMode.generate, compress_streams=True)


def p_bitonal_jbig2(src: Path, dst: Path, kind: str) -> None:
    pdf = pikepdf.new()
    with tempfile.TemporaryDirectory() as td:
        for i, (rgb, wpt, hpt, dpi) in enumerate(page_images(src)):
            ink = binarize(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), dpi)
            data = jbig2_generic(ink, Path(td), f"p{i}")
            img = jbig2_image(pdf, data, ink.shape[1], ink.shape[0])
            new_page(pdf, wpt, hpt, {"/Im0": img}, f"q {wpt:.4f} 0 0 {hpt:.4f} 0 0 cm /Im0 Do Q")
    save_pikepdf(pdf, dst)


def p_bitonal_jbig2_symbol(src: Path, dst: Path, kind: str) -> None:
    """LOSSY JBIG2 symbol mode (pattern matching) - measured only to quantify substitution risk."""
    pdf = pikepdf.new()
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        pages, pngs = [], []
        for i, (rgb, wpt, hpt, dpi) in enumerate(page_images(src)):
            ink = binarize(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), dpi)
            png = tdp / f"p{i:04d}.png"
            cv2.imwrite(str(png), np.where(ink, 0, 255).astype(np.uint8))
            pngs.append(png)
            pages.append((ink.shape[1], ink.shape[0], wpt, hpt))
        base = tdp / "out"
        r = run([JBIG2, "-s", "-p", "-b", base, *pngs])
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode(errors="replace"))
        glob = pikepdf.Stream(pdf, (tdp / "out.sym").read_bytes())
        for i, (w, h, wpt, hpt) in enumerate(pages):
            data = (tdp / f"out.{i:04d}").read_bytes()
            img = jbig2_image(pdf, data, w, h, globals_obj=glob)
            new_page(pdf, wpt, hpt, {"/Im0": img}, f"q {wpt:.4f} 0 0 {hpt:.4f} 0 0 cm /Im0 Do Q")
    save_pikepdf(pdf, dst)


def _jpeg_resample(target_dpi: int, quality: int, gray: bool):
    def f(src: Path, dst: Path, kind: str) -> None:
        pdf = pikepdf.new()
        for rgb, wpt, hpt, dpi in page_images(src):
            if dpi > target_dpi:
                w = round(rgb.shape[1] * target_dpi / dpi)
                h = round(rgb.shape[0] * target_dpi / dpi)
                rgb = cv2.resize(rgb, (w, h), interpolation=cv2.INTER_AREA)
            img = jpeg_image(pdf, rgb, quality, gray=gray)
            new_page(pdf, wpt, hpt, {"/Im0": img}, f"q {wpt:.4f} 0 0 {hpt:.4f} 0 0 cm /Im0 Do Q")
        save_pikepdf(pdf, dst)
    return f


def mrc_layers(rgb: np.ndarray, dpi: int, factor: int):
    """Split a scan into ink mask (full res), background and foreground colour (low res)."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    ink = binarize(gray, dpi)
    h, w = ink.shape
    sw, sh = max(1, w // factor), max(1, h // factor)
    small = cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA)
    ink_small = cv2.resize(ink.astype(np.uint8) * 255, (sw, sh), interpolation=cv2.INTER_AREA) > 0
    hole = cv2.dilate(ink_small.astype(np.uint8), np.ones((3, 3), np.uint8))
    bg = cv2.inpaint(small, hole, 3, cv2.INPAINT_TELEA)
    inkf = ink.astype(np.float32)
    col_sum = cv2.resize(rgb.astype(np.float32) * inkf[..., None], (sw, sh), interpolation=cv2.INTER_AREA)
    cov = cv2.resize(inkf, (sw, sh), interpolation=cv2.INTER_AREA)
    fg = np.zeros_like(small)
    has = cov > 1e-3
    fg[has] = (col_sum[has] / cov[has][:, None]).clip(0, 255).astype(np.uint8)
    # fill blocks without ink so JPEG has smooth content (they are masked out anyway)
    fg = cv2.inpaint(fg, (~has).astype(np.uint8), 3, cv2.INPAINT_TELEA) if has.any() else fg
    return ink, bg, fg


def _mrc(factor: int, bg_q: int, fg_q: int):
    def f(src: Path, dst: Path, kind: str) -> None:
        pdf = pikepdf.new()
        with tempfile.TemporaryDirectory() as td:
            for i, (rgb, wpt, hpt, dpi) in enumerate(page_images(src)):
                ink, bg, fg = mrc_layers(rgb, dpi, factor)
                # JBIG2Decode yields ink as sample 0, and stencil-mask sample 0 = painted:
                # no /Decode array needed (verified by rendering; [1 0] inverts the mask).
                mask = jbig2_image(pdf, jbig2_generic(ink, Path(td), f"m{i}"), ink.shape[1], ink.shape[0], mask=True)
                bg_img = jpeg_image(pdf, bg, bg_q)
                fg_img = jpeg_image(pdf, fg, fg_q)
                fg_img["/Mask"] = mask
                cm = f"{wpt:.4f} 0 0 {hpt:.4f} 0 0 cm"
                new_page(pdf, wpt, hpt, {"/Bg": bg_img, "/Fg": fg_img},
                         f"q {cm} /Bg Do Q q {cm} /Fg Do Q")
        save_pikepdf(pdf, dst)
    return f


PIPELINES = {
    "qpdf_lossless": (p_qpdf_lossless, {"digital", "scan"}),
    "mupdf_lossless": (p_mupdf_lossless, {"digital", "scan"}),
    "mupdf_img150_q60": (_mupdf_images(150, 60), {"digital", "scan"}),
    "mupdf_img100_q50": (_mupdf_images(100, 50), {"digital", "scan"}),
    "gs_ebook": (_gs("ebook"), {"digital", "scan"}),
    "gs_screen": (_gs("screen"), {"digital", "scan"}),
    "ocrmypdf_O1": (_ocrmypdf(1), {"digital", "scan"}),
    "ocrmypdf_O2": (_ocrmypdf(2), {"digital", "scan"}),
    "ocrmypdf_O3": (_ocrmypdf(3), {"digital", "scan"}),
    "gray_jpeg200_q60": (_jpeg_resample(200, 60, gray=True), {"scan"}),
    "gray_jpeg150_q50": (_jpeg_resample(150, 50, gray=True), {"scan"}),
    "color_jpeg200_q60": (_jpeg_resample(200, 60, gray=False), {"scan"}),
    "color_jpeg200_q75": (_jpeg_resample(200, 75, gray=False), {"scan"}),
    "color_jpeg150_q60": (_jpeg_resample(150, 60, gray=False), {"scan"}),
    "bitonal_jbig2_lossless": (p_bitonal_jbig2, {"scan"}),
    "bitonal_jbig2_symbol_LOSSY": (p_bitonal_jbig2_symbol, {"scan"}),
    "mrc_f3_bg40_fg50": (_mrc(3, 40, 50), {"scan"}),
    "mrc_f4_bg30_fg40": (_mrc(4, 30, 40), {"scan"}),
}


# ==========================================================================
# Evaluation
# ==========================================================================
def render_gray(pdf_path: Path, dpi: int) -> list[np.ndarray]:
    out = []
    pdf = pdfium.PdfDocument(str(pdf_path))
    try:
        for i in range(len(pdf)):
            bmp = pdf[i].render(scale=dpi / 72.0, grayscale=True)
            arr = bmp.to_numpy()
            out.append(arr[..., 0].copy() if arr.ndim == 3 else arr.copy())
    finally:
        pdf.close()
    return out


def tesseract_png(png: Path) -> str:
    env = os.environ.copy()
    env["OMP_THREAD_LIMIT"] = "1"
    r = run([TESS, png, "stdout", "-l", OCR_LANG, "--tessdata-dir", TESSDATA_BEST], env=env, timeout=600)
    return r.stdout.decode("utf-8", errors="replace")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


NUM_RE = re.compile(r"[^\s]*\d[^\s]*")


def num_tokens(s: str) -> list[str]:
    return [t.strip(".,:;()") for t in NUM_RE.findall(s)]


def score_text(gt: str, ocr: str) -> dict:
    g, o = norm(gt), norm(ocr)
    cer = Levenshtein.distance(g, o) / max(1, len(g))
    gw, ow = g.split(), o.split()
    wer = Levenshtein.distance(gw, ow) / max(1, len(gw))
    gt_nums = num_tokens(gt)
    pool = {}
    for t in num_tokens(ocr):
        pool[t] = pool.get(t, 0) + 1
    hit = 0
    for t in gt_nums:
        if pool.get(t, 0) > 0:
            pool[t] -= 1
            hit += 1
    return {"cer": cer, "wer": wer, "num_total": len(gt_nums), "num_hit": hit}


def ssim_pages(a: list[np.ndarray], b: list[np.ndarray]) -> float:
    vals = []
    for x, y in zip(a, b):
        if x.shape != y.shape:
            y = cv2.resize(y, (x.shape[1], x.shape[0]), interpolation=cv2.INTER_AREA)
        vals.append(structural_similarity(x, y, data_range=255))
    return float(np.mean(vals)) if vals else 0.0


def qpdf_check(p: Path) -> str:
    r = run([QPDF, "--check", p])
    return {0: "ok", 2: "ERRORS", 3: "warnings"}.get(r.returncode, f"rc{r.returncode}")


def structure_info(p: Path) -> dict:
    with pymupdf.open(p) as doc:
        links = sum(len(pg.get_links()) for pg in doc)
        return {"pages": doc.page_count, "links": links, "toc": len(doc.get_toc()),
                "text": [pg.get_text() for pg in doc], "title": (doc.metadata or {}).get("title", "")}


def evaluate(pdf_path: Path, gt_doc: dict, ref_ssim: list[np.ndarray], ref_struct: dict,
             pool: cf.Executor, tmp: Path) -> dict:
    res = {"size": pdf_path.stat().st_size, "check": qpdf_check(pdf_path)}
    st = structure_info(pdf_path)
    res.update(pages=st["pages"], links=st["links"], toc=st["toc"], title_kept=st["title"] == ref_struct["title"])
    if gt_doc["kind"] == "digital":
        sims = [1 - Levenshtein.normalized_distance(norm(a), norm(b)) for a, b in zip(ref_struct["text"], st["text"])]
        res["textlayer_sim"] = float(np.mean(sims)) if sims else 0.0
    res["ssim"] = ssim_pages(ref_ssim, render_gray(pdf_path, SSIM_DPI))
    pngs = []
    for i, arr in enumerate(render_gray(pdf_path, EVAL_DPI)):
        png = tmp / f"{pdf_path.stem}_{i}.png"
        cv2.imwrite(str(png), arr)
        pngs.append(png)
    texts = list(pool.map(tesseract_png, pngs))
    scores = [score_text(g, o) for g, o in zip(gt_doc["pages"], texts)]
    tot = sum(len(norm(g)) for g in gt_doc["pages"])
    res["cer"] = sum(s["cer"] * len(norm(g)) for s, g in zip(scores, gt_doc["pages"])) / max(1, tot)
    res["wer"] = float(np.mean([s["wer"] for s in scores]))
    res["num_total"] = sum(s["num_total"] for s in scores)
    res["num_hit"] = sum(s["num_hit"] for s in scores)
    return res


def main() -> None:
    corpus, work = Path(sys.argv[1]), Path(sys.argv[2])
    only = None
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    work.mkdir(parents=True, exist_ok=True)
    gt = json.loads((corpus / "ground_truth.json").read_text(encoding="utf-8"))
    results = []
    tmp = Path(tempfile.mkdtemp(prefix="bench_", dir=work))
    with cf.ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
        for name, gt_doc in gt.items():
            src = corpus / name
            ref_ssim = render_gray(src, SSIM_DPI)
            ref_struct = structure_info(src)
            base = evaluate(src, gt_doc, ref_ssim, ref_struct, pool, tmp)
            base.update(doc=name, pipeline="original", time=0.0, ratio=1.0)
            results.append(base)
            print(f"{name:30s} {'original':28s} {base['size'] / 1024:9.1f} KB  CER {base['cer']:.4f}", flush=True)
            for pname, (fn, kinds) in PIPELINES.items():
                if gt_doc["kind"] not in kinds or (only and pname not in only):
                    continue
                dst = work / f"{Path(name).stem}__{pname}.pdf"
                t0 = time.perf_counter()
                try:
                    fn(src, dst, gt_doc["kind"])
                    elapsed = time.perf_counter() - t0
                    r = evaluate(dst, gt_doc, ref_ssim, ref_struct, pool, tmp)
                    r.update(doc=name, pipeline=pname, time=elapsed, ratio=r["size"] / base["size"])
                except Exception as e:  # record failures instead of aborting the run
                    r = {"doc": name, "pipeline": pname, "error": str(e)[:600]}
                results.append(r)
                if "error" in r:
                    print(f"{name:30s} {pname:28s} ERROR {r['error'][:200]}", flush=True)
                else:
                    print(f"{name:30s} {pname:28s} {r['size'] / 1024:9.1f} KB  x{1 / r['ratio']:6.1f}  "
                          f"{r['time']:6.1f}s  SSIM {r['ssim']:.3f}  CER {r['cer']:.4f}  "
                          f"num {r['num_hit']}/{r['num_total']}  {r['check']}", flush=True)
    shutil.rmtree(tmp, ignore_errors=True)
    (work / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
