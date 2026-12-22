"""Embedded fonts: stamps, substitutes for fonts a PDF only names, and PDF/A without Ghostscript."""
import numpy as np
import pikepdf
import pytest

from pdfm import engines, fontembed, ops, verify
from conftest import image_pdf, text_image

needs_engines = pytest.mark.skipif(not (engines.have("qpdf") and engines.have("tesseract")),
                                   reason="engines not installed (run scripts/fetch_engines.ps1)")


@pytest.fixture
def no_ghostscript(monkeypatch):
    """The app as it is distributed: Ghostscript (AGPL) not installed."""
    real = engines.have
    monkeypatch.setattr(engines, "have", lambda name: False if name == "ghostscript" else real(name))


def _font_report(path) -> list[tuple]:
    """(BaseFont, embedded?, objgen) for every font on every page."""
    out = []
    with pikepdf.open(path) as pdf:
        for page in pdf.pages:
            for _, f in page.obj.Resources.get("/Font", pikepdf.Dictionary()).items():
                d = f.get("/FontDescriptor")
                emb = d is not None and any(k in d for k in ("/FontFile", "/FontFile2", "/FontFile3"))
                out.append((str(f.BaseFont), emb, f.objgen))
    return out


# ---------------------------------------------------------------- step 1: stamps
def test_stamps_embed_one_shared_font(digital_pdf, out_dir):
    r = ops.page_numbers(digital_pdf, out_dir=out_dir)
    fonts = [f for f in _font_report(r["output"]) if "LiberationSans" in f[0]]
    assert len(fonts) == 3 and all(emb for _, emb, _ in fonts)
    assert len({og for *_, og in fonts}) == 1        # one font object for every page, not one per page
    assert "Halaman 2 dari 3" in verify.page_texts(r["output"])[1]


def test_stamp_width_matches_embedded_font():
    """Centring and right alignment use the same widths the embedded font carries."""
    assert fontembed.text_width("Halaman 1 dari 3", 10) == pytest.approx(76.2, abs=0.5)
    assert fontembed.text_width("€", 10) > 0 and fontembed.text_width("日本", 10) == fontembed.text_width("??", 10)


@needs_engines
def test_stamped_scan_becomes_pdfa_without_ghostscript(tmp_path, out_dir, no_ghostscript):
    scan = image_pdf(tmp_path / "scan.pdf", [text_image()])
    stamped = ops.watermark(scan, "RAHASIA", out_dir=out_dir)["output"]
    r = ops.to_pdfa(stamped, level="2", out_dir=out_dir)
    assert r["status"] == "ok"
    with pytest.raises(ops.OpError, match="transparansi"):   # PDF/A-1 forbids the watermark's opacity
        ops.to_pdfa(stamped, level="1", out_dir=out_dir)


# ---------------------------------------------------------------- step 2: substitutes
@needs_engines
def test_named_only_fonts_are_embedded_for_pdfa(digital_pdf, out_dir, no_ghostscript):
    assert not any(emb for _, emb, _ in _font_report(digital_pdf))    # fpdf2 core font: only named
    r = ops.to_pdfa(digital_pdf, level="2", out_dir=out_dir)
    assert r["status"] == "ok"
    assert r["fonts_embedded"] == {"Helvetica": "LiberationSans"}
    assert r["open_action_removed"] == "tujuan halaman"   # fpdf2 sets an opening view the validator can't check
    assert all(emb for _, emb, _ in _font_report(r["output"]))
    assert verify.page_texts(r["output"]) == verify.page_texts(digital_pdf)
    assert "2 model" in r["readability"]


def test_classify_only_metric_compatible_names():
    assert fontembed.classify("/Arial,BoldItalic", None) == ("sans", True, True)
    assert fontembed.classify("/TimesNewRomanPSMT", None) == ("serif", False, False)
    assert fontembed.classify("/Courier-Oblique", None) == ("mono", False, True)
    assert fontembed.classify("/Helvetica-Bold", None) == ("sans", True, False)
    for name in ("/ArialNarrow", "/Calibri", "/Helvetica-Light", "/Symbol", "/ZapfDingbats", "/ArialUnicodeMS"):
        assert fontembed.classify(name, None) is None, name


def test_effective_encoding_follows_the_pdf_rules():
    std = fontembed.effective_encoding(pikepdf.Dictionary(BaseFont=pikepdf.Name.Helvetica))
    assert std[0x27] == "’" and std[0x60] == "‘"          # StandardEncoding: curly quotes
    win = fontembed.effective_encoding(pikepdf.Dictionary(Encoding=pikepdf.Name.WinAnsiEncoding))
    assert win[0x27] == "'" and win[0x80] == "€" and win[0xA0] == "\xa0"   # no-break space is kept
    diff = fontembed.effective_encoding(pikepdf.Dictionary(Encoding=pikepdf.Dictionary(
        BaseEncoding=pikepdf.Name.WinAnsiEncoding,
        Differences=pikepdf.Array([65, pikepdf.Name("/Euro"), pikepdf.Name("/germandbls"), 200, pikepdf.Name("/fi")]))))
    assert diff[65] == "€" and diff[66] == "ß" and diff[200] == "ﬁ" and diff[67] == "C"


def test_unknown_font_is_reported_not_faked(tmp_path):
    pdf = pikepdf.new()
    page = pdf.add_blank_page()
    font = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.Font, Subtype=pikepdf.Name.TrueType,
                                                BaseFont=pikepdf.Name("/Calibri"), Encoding=pikepdf.Name.WinAnsiEncoding))
    page.obj.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary(F1=font))
    page.obj.Contents = pdf.make_stream(b"BT /F1 12 Tf 72 720 Td (Halo) Tj ET")
    rep = fontembed.embed_missing(pdf)
    assert rep["embedded"] == {} and "Calibri" in rep["skipped"]
    assert "/FontDescriptor" not in pdf.pages[0].obj.Resources.Font.F1


# ---------------------------------------------------------------- verification helpers
@needs_engines
@pytest.mark.parametrize("k, expected", [(2, 180), (1, 90), (3, 270)])
def test_orientation_is_detected_so_ocr_compares_text_not_noise(k, expected):
    page = np.asarray(text_image(noise=False))
    turned = np.ascontiguousarray(np.rot90(page, k))
    assert verify.detect_rotation(turned) == expected
    assert np.array_equal(verify.upright(turned, expected), page)


def test_numeric_values_ignore_letters_but_not_digits_or_separators():
    assert verify.numeric_values("lihat https://example.org/bagian-2 nilai 95,06% Rp1.234.567") == \
        ["2", "95,06", "1.234.567"]
    v = verify.numeric_values
    letter = verify.compare_dual("a //example.org/x-2", "a //example.org/x-2",
                                 "a //example.org/x-2", "a //fexample.org/x-2", v)
    assert letter["missing_numbers"] == []
    separator = verify.compare_dual("nilai 95,06%", "nilai 95,06%", "nilai 95,06%", "nilai 95.06%", v)
    assert separator["missing_numbers"] == ["95,06"]
