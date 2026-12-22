"""PDF editing: every tool, rotated pages, verification gates, safety rules."""
import hashlib
from pathlib import Path

import numpy as np
import pikepdf
import pypdfium2 as pdfium
import pytest
from PIL import Image, ImageDraw

from pdfm import api, edit

A4 = [595.28, 841.89]


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def render(path, page=0, scale=1.0, password=None) -> np.ndarray:
    doc = pdfium.PdfDocument(str(path), password=password)
    try:
        return np.asarray(doc[page].render(scale=scale).to_pil().convert("RGB")).astype(int)
    finally:
        doc.close()


def region(img, x0, y0, x1, y1):
    return img[int(y0):int(y1), int(x0):int(x1)]


def signature_png(path: Path) -> Path:
    im = Image.new("RGB", (600, 200), "white")
    d = ImageDraw.Draw(im)
    d.line([(40, 150), (160, 40), (260, 150), (380, 50), (560, 140)], fill=(10, 20, 120), width=14)
    im.save(path)
    return path


def test_every_tool_is_drawn_where_the_reader_put_it(digital_pdf, out_dir, tmp_path):
    before = sha(digital_pdf)
    sig = signature_png(tmp_path / "ttd.png")
    edits = [
        {"page": 0, "kind": "text", "x": 300, "y": 600, "w": 220, "h": 40, "lines": ["Disetujui", "Kepala Dinas"],
         "size": 14, "font": "serif", "bold": True, "color": "#c00000", "view": A4},
        {"page": 0, "kind": "rect", "x": 60, "y": 700, "w": 120, "h": 60, "stroke": "#0000ff", "fill": "#00ff00", "lw": 2, "view": A4},
        {"page": 0, "kind": "ellipse", "x": 220, "y": 700, "w": 60, "h": 60, "stroke": "#000000", "lw": 3, "view": A4},
        {"page": 0, "kind": "arrow", "x1": 320, "y1": 730, "x2": 420, "y2": 730, "stroke": "#000000", "lw": 2, "view": A4},
        {"page": 0, "kind": "ink", "strokes": [[[450, 700], [470, 720], [490, 700], [510, 740]]], "stroke": "#ff00ff", "lw": 3, "view": A4},
        {"page": 0, "kind": "highlight", "rects": [[60, 70, 200, 14]], "color": "#ffd400", "opacity": 0.5, "view": A4},
        {"page": 0, "kind": "underline", "rects": [[60, 95, 200, 14]], "view": A4},
        {"page": 0, "kind": "strike", "rects": [[60, 118, 200, 14]], "view": A4},
        {"page": 0, "kind": "check", "x": 60, "y": 780, "w": 20, "h": 20, "stroke": "#000000", "view": A4},
        {"page": 0, "kind": "cross", "x": 100, "y": 780, "w": 20, "h": 20, "stroke": "#000000", "view": A4},
        {"page": 0, "kind": "whiteout", "x": 400, "y": 60, "w": 150, "h": 40, "view": A4},
        {"page": 0, "kind": "image", "x": 300, "y": 500, "w": 180, "h": 60, "path": str(sig), "remove_bg": True, "view": A4},
        {"page": 0, "kind": "note", "x": 540, "y": 300, "text": "Periksa lagi angka anggaran ini", "view": A4},
    ]
    r = edit.edit_pdf(digital_pdf, edits, out_dir=out_dir)
    assert r["status"] == "ok" and r["pages_edited"] == [1] and r["edits"] == len(edits)
    assert all(g["passed"] for g in r["gates"]), r["gates"]
    names = [g["name"] for g in r["gates"]]
    assert names == ["G1 struktur", "G2 render", "G3 area edit", "G4 teks"]
    assert sha(digital_pdf) == before and Path(r["output"]).name == "digital (diedit).pdf"
    img = render(r["output"])                                     # 1 px = 1 pt
    rect = region(img, 75, 715, 165, 745).reshape(-1, 3).mean(0)
    assert rect[1] > 200 and rect[0] < 60 and rect[2] < 60           # green fill
    assert region(img, 60, 700, 180, 703).reshape(-1, 3).mean(0)[2] > 150   # blue border on top
    white = region(img, 402, 62, 548, 98)
    assert white.min() >= 250                                     # whiteout covers the original text
    sig_px = region(img, 300, 500, 480, 560).reshape(-1, 3)
    dark = sig_px[sig_px.sum(1) < 300]
    assert len(dark) > 300 and dark[:, 2].mean() > dark[:, 0].mean()      # blue ink
    assert (sig_px.sum(1) > 740).mean() > 0.6                          # paper became transparent
    doc = pdfium.PdfDocument(r["output"])
    tp = doc[0].get_textpage()
    text = tp.get_text_bounded(300, 841.89 - 640, 520, 841.89 - 600)
    assert "Disetujui" in text and "Kepala Dinas" in text
    doc.close()
    red = region(img, 300, 600, 520, 640).reshape(-1, 3)
    assert (red[:, 0] - red[:, 1] > 120).sum() > 50                    # red text
    with pikepdf.open(r["output"]) as pdf:
        notes = [a for a in pdf.pages[0].obj.Annots if a.Subtype == "/Text"]
        assert len(notes) == 1 and str(notes[0].Contents) == "Periksa lagi angka anggaran ini"
        assert any(a.Subtype == "/Link" for a in pdf.pages[0].obj.Annots)      # the existing link is kept
    assert any("Penutup putih" in w for w in r["warnings"])


def test_other_pages_stay_byte_identical(digital_pdf, out_dir):
    r = edit.edit_pdf(digital_pdf, [{"page": 1, "kind": "rect", "x": 10, "y": 10, "w": 50, "h": 50, "fill": "#000000", "view": A4}],
                      out_dir=out_dir)
    g3 = next(g for g in r["gates"] if g["name"] == "G3 area edit")
    assert g3["passed"] and "2 halaman lain identik" in g3["detail"]


def test_rotated_page(digital_pdf, tmp_path, out_dir):
    rot = tmp_path / "putar.pdf"
    with pikepdf.open(digital_pdf) as pdf:
        pdf.pages[0].Rotate = 90
        pdf.save(rot)
    view = [841.89, 595.28]                                         # landscape as displayed
    edits = [{"page": 0, "kind": "text", "x": 40, "y": 40, "w": 300, "h": 30, "lines": ["Teks di halaman miring"],
              "size": 20, "view": view},
             {"page": 0, "kind": "rect", "x": 600, "y": 450, "w": 150, "h": 100, "fill": "#ff0000", "view": view}]
    r = edit.edit_pdf(rot, edits, out_dir=out_dir)
    assert all(g["passed"] for g in r["gates"]), r["gates"]
    img = render(r["output"])                                     # PDFium shows it rotated: 842 x 595
    assert img.shape[1] > img.shape[0]
    red = region(img, 610, 460, 740, 540).reshape(-1, 3).mean(0)
    assert red[0] > 200 and red[1] < 60
    txt = region(img, 40, 40, 340, 70)
    assert (txt.sum(2) < 200).sum() > 200                          # dark glyphs top-left, upright


def test_text_outside_windows_1252_is_flagged(digital_pdf, out_dir):
    r = edit.edit_pdf(digital_pdf, [{"page": 0, "kind": "text", "x": 50, "y": 600, "w": 200, "h": 20,
                                     "lines": ["Harga 5€ — “bagus” ✓"], "size": 12, "view": A4}], out_dir=out_dir)
    assert all(g["passed"] for g in r["gates"])
    assert any("1 karakter" in w for w in r["warnings"])          # only ✓ is outside Windows-1252


def test_encrypted_input_stays_encrypted(encrypted_pdf, out_dir):
    r = edit.edit_pdf(encrypted_pdf, [{"page": 0, "kind": "check", "x": 50, "y": 50, "w": 20, "h": 20, "view": A4}],
                      out_dir=out_dir, password="rahasia")
    assert all(g["passed"] for g in r["gates"])
    with pytest.raises(pikepdf.PasswordError):
        pikepdf.open(r["output"])
    with pikepdf.open(r["output"], password="rahasia") as pdf:
        assert pdf.is_encrypted


def test_signed_pdf_needs_consent(digital_pdf, tmp_path, out_dir):
    signed = tmp_path / "bertanda.pdf"
    with pikepdf.open(digital_pdf) as pdf:
        field = pdf.make_indirect(pikepdf.Dictionary(FT=pikepdf.Name.Sig, T=pikepdf.String("TTD1"),
                                                     V=pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.Sig))))
        pdf.Root.AcroForm = pikepdf.Dictionary(Fields=[field], SigFlags=3)
        pdf.save(signed)
    e = [{"page": 0, "kind": "check", "x": 50, "y": 50, "w": 20, "h": 20, "view": A4}]
    with pytest.raises(edit.EditError) as ei:
        edit.edit_pdf(signed, e, out_dir=out_dir)
    assert "tanda tangan digital" in str(ei.value) and api.classify_error(ei.value)[0] == "user"
    assert not list(out_dir.glob("*.pdf"))
    assert edit.edit_pdf(signed, e, out_dir=out_dir, allow_signed=True)["status"] == "ok"


def test_g3_rejects_changes_outside_the_edits(digital_pdf, out_dir, monkeypatch):
    real = edit.edit_box
    monkeypatch.setattr(edit, "edit_box", lambda e: (lambda b: (b[0], b[1], b[0] + 2, b[1] + 2))(real(e)))
    with pytest.raises(edit.EditError) as ei:
        edit.edit_pdf(digital_pdf, [{"page": 0, "kind": "rect", "x": 100, "y": 100, "w": 200, "h": 100,
                                     "fill": "#000000", "view": A4}], out_dir=out_dir)
    assert "G3 area edit" in str(ei.value)
    assert not list(out_dir.iterdir())                            # nothing published, no temp file left


@pytest.mark.parametrize("bad", [
    [],
    [{"page": 9, "kind": "check", "x": 1, "y": 1, "w": 5, "h": 5}],
    [{"page": 0, "kind": "bom", "x": 1, "y": 1, "w": 5, "h": 5}],
    [{"page": 0, "kind": "text", "x": 1, "y": 1, "w": 5, "h": 5, "lines": ["  "], "size": 12}],
    [{"page": 0, "kind": "rect", "x": float("nan"), "y": 1, "w": 5, "h": 5}],
    [{"page": 0, "kind": "image", "x": 1, "y": 1, "w": 5, "h": 5, "path": "C:/tidak/ada.png"}],
    [{"page": 0, "kind": "rect", "x": 1, "y": 1, "w": 5, "h": 5, "fill": "merah"}],
])
def test_invalid_edits_are_refused(digital_pdf, out_dir, bad):
    with pytest.raises(edit.EditError):
        edit.edit_pdf(digital_pdf, bad, out_dir=out_dir)
    assert not list(out_dir.iterdir())


def test_through_api_dispatch(digital_pdf, out_dir):
    r = api.dispatch("edit_pdf", {"src": str(digital_pdf), "out_dir": str(out_dir),
                                  "edits": [{"page": 2, "kind": "text", "x": 72, "y": 72, "w": 200, "h": 20,
                                             "lines": ["Halo"], "size": 12, "view": A4}]})
    assert r["status"] == "ok" and r["pages_edited"] == [3]
