"""Run every PDF operation once on the benchmark corpus and keep the outputs.

Runs in the APP venv (it imports pdfm). It is a smoke test (every operation must succeed) and
it makes the sample set that pdfa_sweep.py converts: merge, split, organize, metadata, repair,
sanitize, OCR, stamps, images to PDF. The work folder is emptied first.

Usage:  .venv\\Scripts\\python -X utf8 bench\\ops_samples.py <corpus folder> <work folder> [operation ...]
"""
import json
import shutil
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pdfm import ops, verify, pdfinfo  # noqa: E402

CORPUS, W = Path(sys.argv[1]), Path(sys.argv[2])
if W.exists():
    shutil.rmtree(W)
W.mkdir(parents=True)
for f in ("digital_report.pdf", "scan_mixed_color300.pdf", "scan_text_gray200.pdf"):
    shutil.copy(CORPUS / f, W / f)
D = W / "digital_report.pdf"
M = W / "scan_mixed_color300.pdf"
G = W / "scan_text_gray200.pdf"

only = set(sys.argv[3:])
results = {}


def t(name, fn):
    if only and name not in only:
        return None
    try:
        r = fn()
        results[name] = "OK"
        print(f"[OK] {name}: {json.dumps(r, ensure_ascii=False, default=str)[:400]}")
        return r
    except Exception as e:
        results[name] = f"FAIL {type(e).__name__}: {e}"
        print(f"[FAIL] {name}")
        traceback.print_exc()
        return None


t("parse_ranges", lambda: [ops.parse_ranges("1-3, 5, 8-", 10), ops.parse_ranges("akhir-1", 3), ops.parse_ranges("", 2)])
r = t("merge", lambda: ops.merge([D, M, G], out_dir=W / "merge"))
if r:
    with pdfinfo.open_pdf(r["output"]) as p:
        with p.open_outline() as ol:
            print("  outline:", [(str(i.title), len(i.children)) for i in ol.root])
        print("  pages", len(p.pages))
t("split_ranges", lambda: ops.split(D, "ranges", "1-2, 3-4, 5-", out_dir=W / "split1"))
t("split_single", lambda: ops.split(M, "single", out_dir=W / "split2"))
t("split_every", lambda: ops.split(D, "every", every=4, out_dir=W / "split3"))
t("split_bookmarks", lambda: ops.split(D, "bookmarks", out_dir=W / "split4"))
t("split_size", lambda: ops.split(D, "size", max_mb=1.5, out_dir=W / "split5"))
t("organize", lambda: ops.organize(D, [{"src": 3, "rotate": 90}, {"src": 0}, {"src": 1, "rotate": 180}, {"src": 1}],
                                  out_dir=W / "org"))
t("rotate", lambda: ops.rotate(D, 90, "1,3", out_dir=W / "org"))
t("delete", lambda: ops.delete_pages(D, "2-3", out_dir=W / "org"))
t("extract", lambda: ops.extract_pages(D, "last", out_dir=W / "org"))
t("reverse", lambda: ops.reverse(D, out_dir=W / "org"))


def mk_images():
    from PIL import Image
    import numpy as np
    d = W / "imgs"
    d.mkdir(exist_ok=True)
    a = (np.random.default_rng(1).random((600, 800, 3)) * 255).astype("uint8")
    Image.fromarray(a).save(d / "a.jpg", quality=85, dpi=(200, 200))
    Image.fromarray(a[:, :, 0]).save(d / "b.png", dpi=(300, 300))
    im = Image.fromarray(a).convert("RGBA")
    im.putalpha(128)
    im.save(d / "c.png")
    Image.fromarray(a).convert("1").save(d / "d.tif", compression="group4")
    return [d / "a.jpg", d / "b.png", d / "c.png", d / "d.tif"]


imgs = mk_images()
r = t("images_to_pdf", lambda: ops.images_to_pdf(imgs, out_dir=W / "img2pdf"))
t("images_to_pdf_A4", lambda: ops.images_to_pdf(imgs, out_dir=W / "img2pdf", name="a4", page_size="A4", margin_mm=10))
t("pdf_to_images_png", lambda: ops.pdf_to_images(D, "png", 72, "1-2", out_dir=W / "pdf2img"))
t("pdf_to_images_jpg", lambda: ops.pdf_to_images(D, "jpg", 100, "1", out_dir=W / "pdf2img"))
t("pdf_to_images_tiff", lambda: ops.pdf_to_images(D, "tiff", 72, "1", out_dir=W / "pdf2img"))
t("extract_text", lambda: ops.extract_text(D, out_dir=W / "txt"))
t("extract_images", lambda: ops.extract_images(D, out_dir=W / "ximg"))
r = t("protect", lambda: ops.protect(D, "rahasia", "pemilik", out_dir=W / "sec"))
if r:
    def _nopw():
        try:
            pdfinfo.open_pdf(r["output"]).close()
        except pdfinfo.PasswordRequired:
            return "PasswordRequired raised as expected"
        raise AssertionError("opened without password!")
    t("open_without_pw", _nopw)
    t("unprotect", lambda: ops.unprotect(r["output"], "rahasia", out_dir=W / "sec"))
    t("watermark_encrypted", lambda: ops.watermark(r["output"], "RAHASIA", password="rahasia", out_dir=W / "sec"))
t("get_metadata", lambda: ops.get_metadata(D))
r = t("set_metadata", lambda: ops.set_metadata(D, {"Title": "Judul Baru é", "Author": "Penulis", "Keywords": "a, b"},
                                              out_dir=W / "meta"))
if r:
    t("get_metadata2", lambda: ops.get_metadata(r["output"]))
t("strip_metadata", lambda: ops.set_metadata(D, {}, remove_all=True, out_dir=W / "meta"))
t("sanitize", lambda: ops.sanitize(D, remove_links=True, out_dir=W / "san"))
t("repair", lambda: ops.repair(D, out_dir=W / "rep"))
r = t("watermark", lambda: ops.watermark(D, "RAHASIA — Draft", out_dir=W / "stamp"))
r2 = t("page_numbers", lambda: ops.page_numbers(D, out_dir=W / "stamp"))
t("bates", lambda: ops.page_numbers(D, fmt="ABC{n:06d}", position="bottom-right", start=17, out_dir=W / "stamp"))
t("numbers_on_rotated", lambda: ops.page_numbers(
    ops.rotate(D, 90, "1", out_dir=W / "stamp")["output"], position="top-right", out_dir=W / "stamp"))
if r2:
    import re
    txt = verify.page_texts(Path(r2["output"]))
    print("  page1 tail:", repr(txt[0][-60:]))
t("ocr", lambda: ops.ocr(G, out_dir=W / "ocr", model="fast"))
t("ocr_pdfa", lambda: ops.ocr(M, out_dir=W / "ocr", model="fast", pdfa=True, deskew=True))
t("ocr_skip_digital", lambda: ops.ocr(D, out_dir=W / "ocr", model="fast"))
t("to_pdfa", lambda: ops.to_pdfa(D, out_dir=W / "pdfa"))

print("\n==== SUMMARY ====")
for k, v in results.items():
    print(f"{k:24s} {v}")

sys.exit(1 if any(v != "OK" for v in results.values()) else 0)
