"""Compression and its verification gates (needs the bundled engines)."""
import pytest

from pdfm import compress, engines, verify
from conftest import LINES, image_pdf, text_image

pytestmark = pytest.mark.skipif(not (engines.have("qpdf") and engines.have("tesseract") and engines.have("jbig2")),
                                reason="engines not installed (run scripts/fetch_engines.ps1)")


def test_lossless_keeps_text_links_and_bookmarks(digital_pdf, out_dir):
    r = compress.compress(digital_pdf, "lossless", out_dir=out_dir)
    assert r["status"] in ("ok", "no_gain")
    assert all(g["passed"] for g in r["gates"])
    if r["status"] == "ok":
        assert verify.page_texts(r["output"]) == verify.page_texts(digital_pdf)
        assert not r["lossy"]


def test_balanced_shrinks_digital_document(digital_pdf, out_dir):
    r = compress.compress(digital_pdf, "balanced", out_dir=out_dir)
    assert r["status"] == "ok" and r["size_out"] < r["size_in"] / 2
    names = {g["name"]: g["passed"] for g in r["gates"]}
    assert names["G3 teks"] and names["G5 preservasi"]


def test_balanced_scan_keeps_every_number(scan_pdf, out_dir):
    r = compress.compress(scan_pdf, "balanced", out_dir=out_dir)
    assert r["status"] == "ok"
    assert r["ratio"] > 3
    g4 = [g for g in r["gates"] if g["name"] == "G4 OCR"]
    assert g4 and g4[0]["passed"]
    for page in r["pages"].values():
        assert page["missing_numbers"] == []


def test_number_gate_catches_digit_substitution():
    """A JBIG2-symbol-style error (one digit swapped) must be caught even if the page looks right."""
    good = text_image(LINES, noise=False)
    bad_lines = [LINES[0].replace("818660", "818668")] + LINES[1:]
    bad = text_image(bad_lines, noise=False)
    import numpy as np
    ref = verify.ocr_array(np.asarray(good), "ind+eng", "fast")
    cand = verify.ocr_array(np.asarray(bad), "ind+eng", "fast")
    res = verify.compare_ocr(ref, cand)
    assert "818660" in " ".join(res["missing_numbers"]), res
    # the character-level difference alone is tiny - this is why numbers are checked separately
    assert res["diff_rate"] < 0.01


def test_two_model_rule_catches_fragile_glyph():
    """Seen in the benchmark: after MRC, tessdata_best read '95,06%' as '95,062.' while fast still read it."""
    ref = "nilai 95,06% dari total 63451 item"
    r = verify.compare_dual(ref_a=ref, cand_a=ref, ref_b=ref, cand_b="nilai 95,062. dari total 63451 item")
    assert r["missing_numbers"] == ["95,06%"]


def test_two_model_rule_ignores_misread_of_the_original():
    """Seen in the benchmark: one model misread the *original* '67,39%' as '67,394'; not a compression loss."""
    good = "naik 67,39% pada 2025"
    r = verify.compare_dual(ref_a="naik 67,394 pada 2025", cand_a=good, ref_b=good, cand_b=good)
    assert r["missing_numbers"] == []
    assert r["numbers"] == 1  # only '2025' is a consensus token


def test_signed_pdf_is_refused(tmp_path, out_dir, digital_pdf):
    import pikepdf
    signed = tmp_path / "signed.pdf"
    with pikepdf.open(digital_pdf) as pdf:
        sig = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.Sig, Filter=pikepdf.Name("/Adobe.PPKLite")))
        field = pdf.make_indirect(pikepdf.Dictionary(FT=pikepdf.Name.Sig, T=pikepdf.String("Sig1"), V=sig,
                                                     Type=pikepdf.Name.Annot, Subtype=pikepdf.Name.Widget,
                                                     Rect=[0, 0, 0, 0], P=pdf.pages[0].obj))
        pdf.Root.AcroForm = pikepdf.Dictionary(Fields=[field], SigFlags=3)
        pdf.pages[0].obj.Annots = pikepdf.Array([field])
        pdf.save(signed)
    r = compress.compress(signed, "balanced", out_dir=out_dir)
    assert r["status"] == "refused"
    assert not list(out_dir.glob("*.pdf"))


def _bitonal_pdf(path):
    """A fax-style page: 1-bit image stored with Flate, which lossless mode turns into JBIG2."""
    import zlib
    import pikepdf
    im = text_image(noise=False).convert("L").point(lambda v: 255 if v > 128 else 0).convert("1")
    pdf = pikepdf.new()
    xo = pikepdf.Stream(pdf, zlib.compress(im.tobytes()))
    xo.Type, xo.Subtype = pikepdf.Name.XObject, pikepdf.Name.Image
    xo.Width, xo.Height, xo.BitsPerComponent = im.width, im.height, 1
    xo.ColorSpace, xo.Filter = pikepdf.Name.DeviceGray, pikepdf.Name.FlateDecode
    w, h = im.width * 72 / 300, im.height * 72 / 300
    page = pdf.add_blank_page(page_size=(w, h))
    page.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Im0=xo))
    page.Contents = pdf.make_stream(f"q {w:.2f} 0 0 {h:.2f} 0 0 cm /Im0 Do Q".encode())
    pdf.save(path)
    return path


def test_lossless_jbig2_pages_get_the_two_model_check(tmp_path, out_dir):
    r = compress.compress(_bitonal_pdf(tmp_path / "fax.pdf"), "lossless", out_dir=out_dir)
    assert r["lossless"]["bitonal_to_jbig2"] >= 1
    g4 = [g for g in r["gates"] if g["name"] == "G4 OCR"]
    assert g4 and g4[0]["passed"] and "2 model" in g4[0]["detail"], g4
    assert not r["lossy"]


@pytest.mark.skipif(not engines.have("ghostscript"), reason="Ghostscript (optional) not installed")
def test_ghostscript_candidate_faces_the_same_gate(scan_pdf, out_dir):
    r = compress.compress(scan_pdf, "max", out_dir=out_dir, use_ghostscript=True)
    assert r["status"] == "ok"
    gs = r["ghostscript_gates"]
    assert any(g["name"] == "G4 OCR" and "2 model" in g["detail"] for g in gs), gs
    if r.get("engine_used") == "ghostscript":   # only a candidate that passed everything may be used
        assert all(g["passed"] for g in gs)


def test_lossless_mode_reports_no_gain_on_jpeg_scan(tmp_path, out_dir):
    src = image_pdf(tmp_path / "jpeg_scan.pdf", [text_image(color=True)], quality=60)
    r = compress.compress(src, "lossless", out_dir=out_dir)
    assert r["status"] == "no_gain"
    assert not list(out_dir.glob("*.pdf"))
