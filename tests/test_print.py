"""Printing: layout, copy/duplex plans, the printer drawing path against the preview, "save as PDF"
imposition and real print jobs to "Microsoft Print to PDF" only (PDFM_PRINT_ONLY guards the rest).

pytest's faulthandler prints "Windows fatal exception: code 0x80040155" during the print tests: a
first-chance COM exception (interface not registered) that the Microsoft Print to PDF driver raises
and handles itself inside DocumentProperties/DeviceCapabilities. The calls succeed; nothing crashes."""
from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

import numpy as np
import pikepdf
import pytest

from pdfm import printing as P

PDF_PRINTER = "Microsoft Print to PDF"
A4 = P.paper_geometry("A4")
A4P, A4L = (595.28, 841.89), (841.89, 595.28)


def _has_pdf_printer() -> bool:
    try:
        return PDF_PRINTER in P.list_printers()
    except Exception:  # noqa: BLE001
        return False


needs_printer = pytest.mark.skipif(sys.platform != "win32" or not _has_pdf_printer(),
                                   reason="Microsoft Print to PDF tidak terpasang")


@pytest.fixture
def print_only(monkeypatch):
    """Only the PDF printer can be used, and Windows' default printer is put back afterwards:
    with 'Let Windows manage my default printer' the last printer used becomes the default."""
    monkeypatch.setenv("PDFM_PRINT_ONLY", PDF_PRINTER)
    before = P.default_printer()
    yield
    if before and P.default_printer() != before:
        ws = ctypes.WinDLL("winspool.drv")
        ws.SetDefaultPrinterW.argtypes = [ctypes.c_wchar_p]
        ws.SetDefaultPrinterW(before)


def numbered_pdf(path: Path, sizes, rotate=None, crop=None) -> Path:
    """One page per size, each with a big page number, a coloured corner mark at its top-left and
    lines of text, so a wrong page, turn or position is visible in pixels."""
    from fpdf import FPDF
    d = FPDF(unit="pt")
    for i, (w, h) in enumerate(sizes):
        d.add_page(format=(w, h))
        d.set_font("helvetica", "B", 60)
        d.text(60, 130, f"P{i + 1}")
        d.set_fill_color(200, 30, 30)
        d.rect(20, 20, 80, 40, style="F")
        d.set_fill_color(30, 30, 200)
        d.rect(w - 70, h - 50, 50, 30, style="F")
        d.set_font("helvetica", size=11)
        for k in range(10):
            d.text(60, 200 + k * 16, f"Halaman {i + 1}, baris {k}: 0123456789 ABCDEFGHIJ")
    d.output(str(path))
    if rotate or crop:
        with pikepdf.open(path, allow_overwriting_input=True) as pdf:
            for i, r in (rotate or {}).items():
                pdf.pages[i].obj.Rotate = r
            for i, box in (crop or {}).items():
                pdf.pages[i].obj.CropBox = pikepdf.Array(box)
            pdf.save(path)
    return path


# ============================================================================ layout
def test_two_per_sheet_turns_the_paper_and_fills_it():
    lay = P.layout([A4P] * 4, {"nup": 2}, A4)
    assert lay["orientation"] == "landscape" and lay["grid"] == [2, 1] and len(lay["sides"]) == 2
    a, b = lay["sides"][0].places
    assert (a.page, b.page) == (0, 1) and a.rot == b.rot == 0
    assert a.w == pytest.approx(841.89 / 2, abs=0.2) and a.h == pytest.approx(595.28, abs=0.2)
    assert a.x + a.w <= b.x + 1e-6                     # side by side, no overlap


@pytest.mark.parametrize("order,expected", [("h", [0, 1, 2, 3, 4, 5]), ("h_rtl", [2, 1, 0, 5, 4, 3]), ("v", [0, 2, 4, 1, 3, 5])])
def test_page_order_on_a_side(order, expected):
    lay = P.layout([A4P] * 6, {"nup": 6, "order": order}, A4)
    assert lay["grid"] == [3, 2]
    places = sorted(lay["sides"][0].places, key=lambda p: (round(p.y), round(p.x)))   # row by row
    assert [p.page for p in places] == expected


def test_booklet_order_and_padding():
    assert P.booklet_sequence(list(range(8))) == [(7, 0), (1, 6), (5, 2), (3, 4)]
    assert P.booklet_sequence(list(range(5))) == [(None, 0), (1, None), (None, 2), (3, 4)]
    lay = P.layout([A4P] * 5, {"booklet": True}, A4)
    assert lay["orientation"] == "landscape" and lay["sheets"] == 2 and len(lay["sides"]) == 4
    assert [s.back for s in lay["sides"]] == [False, True, False, True]
    assert lay["options"]["duplex"] == "short"         # a booklet is turned over on its short edge


def test_scale_modes():
    small = [(300, 400)]
    fit = P.layout(small, {}, A4)["sides"][0].places[0]
    assert fit.w == pytest.approx(595.28, abs=0.1)                       # enlarged to the paper
    shrink = P.layout(small, {"scale": "shrink"}, A4)["sides"][0].places[0]
    assert (shrink.w, shrink.h) == (300, 400)                            # never enlarged
    actual = P.layout([A4P], {"scale": "actual"}, {"w": 612, "h": 792, "margins": (18, 18, 18, 18)})["sides"][0].places[0]
    assert (round(actual.w, 2), round(actual.h, 2)) == A4P                # 1:1 ...
    assert actual.x == pytest.approx((612 - 595.28) / 2) and actual.y == pytest.approx((792 - 841.89) / 2)   # ... centred on the paper
    custom = P.layout([A4P], {"scale": "custom", "custom_pct": 50}, A4)["sides"][0].places[0]
    assert custom.w == pytest.approx(595.28 / 2)


def test_fit_stays_inside_the_printers_margins_and_the_extra_margin():
    g = {"w": 595.2, "h": 841.68, "margins": (9.6, 8.4, 9.6, 47.28)}      # Canon E410, A4, as its driver reports it
    p = P.layout([A4P], {}, g)["sides"][0].places[0]
    assert p.x >= 9.6 - 1e-6 and p.y >= 8.4 - 1e-6 and p.x + p.w <= 595.2 - 9.6 + 1e-6 and p.y + p.h <= 841.68 - 47.28 + 1e-6
    m = P.layout([A4P], {"margin_mm": 20}, g)["sides"][0].places[0]
    assert m.x >= 20 * P.MM - 1e-6 and m.y + m.h <= 841.68 - 47.28 + 1e-6


def test_autorotate_and_auto_orientation():
    lay = P.layout([A4L], {}, A4)
    assert lay["orientation"] == "landscape" and lay["sides"][0].places[0].rot == 0
    mixed = P.layout([A4P, A4L, A4P], {}, A4)
    assert mixed["orientation"] == "portrait"
    p = mixed["sides"][1].places[0]
    assert p.rot == 3 and p.w == pytest.approx(595.28, abs=0.1)          # turned to fill the portrait sheet
    off = P.layout([A4P, A4L, A4P], {"autorotate": False}, A4)["sides"][1].places[0]
    assert off.rot == 0 and off.w == pytest.approx(595.28, abs=0.1) and off.h < 595.28


def test_page_choice():
    sizes = [A4P] * 7
    assert P.layout(sizes, {"pages": "2-5", "subset": "odd"}, A4)["pages"] == [2, 4]
    assert P.layout(sizes, {"subset": "even", "reverse": True}, A4)["pages"] == [5, 3, 1]
    with pytest.raises(P.PrintError):
        P.layout([A4P], {"subset": "even"}, A4)
    from pdfm.ops import OpError
    with pytest.raises(OpError):
        P.layout(sizes, {"pages": "9"}, A4)


def test_options_are_validated():
    for bad in ({"nup": 3}, {"dpi": 1000}, {"copies": 0}, {"scale": "zoom"}, {"warna": True}, {"margin_mm": -1}):
        with pytest.raises(P.PrintError):
            P.normalize(bad)


def test_copy_and_duplex_plans():
    plan = lambda n, o, drv=False, side="all": P.plan(n, P.normalize(o), drv, side)  # noqa: E731
    assert plan(3, {"copies": 2}) == [[0, 1, 2, 0, 1, 2]]
    assert plan(3, {"copies": 2, "collate": False}) == [[0, 0, 1, 1, 2, 2]]
    assert plan(3, {"copies": 2}, drv=True) == [[0, 1, 2]]                       # the driver makes the copies
    # duplex, odd sides: copy 2 must not start on the back of copy 1's last sheet
    assert plan(3, {"copies": 2, "duplex": "long"}) == [[0, 1, 2], [0, 1, 2]]
    assert plan(3, {"copies": 2, "duplex": "long", "collate": False}) == [[0, 1, 0, 1, 2, None, 2]]
    # manual duplex: fronts, then backs; a blank keeps the stack aligned when it is needed
    assert plan(5, {"duplex": "manual"}, side="front") == [[0, 2, 4]]
    assert plan(5, {"duplex": "manual"}, side="back") == [[1, 3]]
    assert plan(5, {"duplex": "manual", "reverse_backs": True}, side="back") == [[None, 3, 1]]
    assert plan(3, {"duplex": "manual", "copies": 2}, side="back") == [[1, None, 1]]
    with pytest.raises(P.PrintError):
        plan(3, {"duplex": "manual"})


# ============================================================================ drawing = preview
@pytest.mark.skipif(sys.platform != "win32", reason="GDI")
@pytest.mark.parametrize("opts", [{}, {"gray": True}, {"nup": 4, "border": True}, {"booklet": True}, {"pages": "3", "scale": "custom", "custom_pct": 140}])
def test_printer_drawing_equals_the_preview(tmp_path, opts):
    """The bitmaps sent to the printer (pieces, white skipped, grey as 8 bit) put together in a
    300 dpi memory DC are the preview's pixels."""
    from ctypes import wintypes as W
    src = numbered_pdf(tmp_path / "n.pdf", [A4P, A4P, A4L, A4P], rotate={3: 90})
    o = P.normalize(opts)
    doc = P.open_document(src)
    lay = P.layout([tuple(doc.get_page_size(i)) for i in range(len(doc))], o, A4)
    gdi = ctypes.WinDLL("gdi32")
    gdi.CreateCompatibleDC.argtypes = [W.HDC]; gdi.CreateCompatibleDC.restype = W.HDC
    gdi.CreateDIBSection.argtypes = [W.HDC, ctypes.c_void_p, W.UINT, ctypes.POINTER(ctypes.c_void_p), W.HANDLE, W.DWORD]
    gdi.CreateDIBSection.restype = W.HBITMAP
    gdi.PatBlt.argtypes = [W.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.DWORD]
    _, g2 = P._win()
    try:
        for side in lay["sides"][:2]:
            w, h = round(side.w * 300 / 72), round(side.h * 300 / 72)
            dc = gdi.CreateCompatibleDC(None)
            bits = ctypes.c_void_p()
            bmp = gdi.CreateDIBSection(dc, ctypes.byref(P._bmi(w, h, False)), 0, ctypes.byref(bits), None, 0)
            g2.SelectObject(dc, bmp)
            gdi.PatBlt(dc, 0, 0, w, h, 0x00FF0062)
            g2.SetStretchBltMode(dc, 3)
            P._draw_side(dc, {"dpi": [300, 300], "offset": [0, 0], "printable": [w, h]}, side, doc, o, None)
            stride = (w * 3 + 3) & ~3
            got = np.ctypeslib.as_array(ctypes.cast(bits, ctypes.POINTER(ctypes.c_uint8)), shape=(h, stride))[:, :w * 3].reshape(h, w, 3).copy()
            g2.DeleteDC(dc); g2.DeleteObject(bmp)
            exp = np.asarray(P.compose_side(doc, side, 300 / 72, o))[..., ::-1]
            assert got.shape == exp.shape
            assert int(np.abs(got.astype(np.int16) - exp.astype(np.int16)).max()) <= 1
    finally:
        doc.close()


def test_forms_and_annotations_print_by_their_print_flag(tmp_path):
    """A filled form field always prints; a comment with the Print flag prints when annotations are on;
    one without the flag never does."""
    src = numbered_pdf(tmp_path / "f.pdf", [A4P])
    with pikepdf.open(src, allow_overwriting_input=True) as pdf:
        page = pdf.pages[0]

        def box(rgb, flags, subtype):
            ap = pikepdf.Stream(pdf, f"{rgb} rg 0 0 100 40 re f".encode())
            ap.Type, ap.Subtype, ap.BBox = pikepdf.Name.XObject, pikepdf.Name.Form, [0, 0, 100, 40]
            return pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.Annot, Subtype=subtype, F=flags,
                                                        AP=pikepdf.Dictionary(N=ap)))
        field = box("0 1 0", 4, pikepdf.Name.Widget)
        field.Rect, field.FT, field.T, field.V = [100, 500, 200, 540], pikepdf.Name.Tx, "f", "x"
        printable = box("1 0 0", 4, pikepdf.Name.Square); printable.Rect = [250, 500, 350, 540]
        hidden = box("0 0 1", 0, pikepdf.Name.Square); hidden.Rect = [400, 500, 500, 540]
        page.obj.Annots = pdf.make_indirect(pikepdf.Array([field, printable, hidden]))
        pdf.Root.AcroForm = pikepdf.Dictionary(Fields=[field])
        pdf.save(src)
    doc = P.open_document(src)

    def colour_at(o, x, y):
        side = P.layout([A4P], o, A4)["sides"][0]
        img = np.asarray(P.compose_side(doc, side, 1.0, P.normalize(o)))
        return tuple(int(v) for v in img[round(841.89 - y), x])
    try:
        assert colour_at({}, 150, 520) == (0, 255, 0)
        assert colour_at({}, 300, 520) == (255, 0, 0)
        assert colour_at({}, 450, 520) == (255, 255, 255)
        assert colour_at({"annots": False}, 150, 520) == (0, 255, 0)
        assert colour_at({"annots": False}, 300, 520) == (255, 255, 255)
    finally:
        doc.close()


# ============================================================================ save as PDF
@pytest.mark.parametrize("opts", [{}, {"nup": 2}, {"nup": 4, "border": True, "gap_mm": 4, "margin_mm": 8}, {"booklet": True},
                                  {"scale": "actual", "orientation": "landscape"}])
def test_impose_pdf_rotated_and_cropped_pages(tmp_path, opts):
    src = numbered_pdf(tmp_path / "mix.pdf", [A4P, A4P, A4L, A4P, (420, 595)],
                       rotate={1: 90, 3: 270}, crop={4: [40, 60, 380, 560]})
    r = P.impose_pdf(src, opts, out_dir=tmp_path / "out")
    gates = {g["name"]: g for g in r["gates"]}
    assert gates["G1 struktur"]["passed"] and gates["C2 tampilan"]["passed"], r["gates"]
    out = Path(r["output"])
    with pikepdf.open(out) as pdf:
        assert len(pdf.pages) == r["sides"]
    import pypdfium2 as pdfium
    text = pdfium.PdfDocument(str(out))[0].get_textpage().get_text_range()
    assert "baris" in text                                               # pages stay vector text


def test_impose_gate_catches_a_wrong_turn(tmp_path, monkeypatch):
    src = numbered_pdf(tmp_path / "a.pdf", [A4P, A4P])
    orig = P._form_matrix
    monkeypatch.setattr(P, "_form_matrix", lambda box, turns, s, x, y: orig(box, turns + 2, s, x, y))
    out_dir = tmp_path / "out"
    with pytest.raises(P.PrintError, match="C2 tampilan"):
        P.impose_pdf(src, {"nup": 2}, out_dir=out_dir)
    assert not list(out_dir.glob("*.pdf")) and not list(out_dir.glob(".~pdfm-*"))   # nothing published, no temp left


def test_print_restriction_needs_confirmation(tmp_path):
    src = numbered_pdf(tmp_path / "r.pdf", [A4P])
    locked = tmp_path / "locked.pdf"
    with pikepdf.open(src) as pdf:
        pdf.save(locked, encryption=pikepdf.Encryption(owner="pemilik", user="", allow=pikepdf.Permissions(print_lowres=False, print_highres=False)))
    with pytest.raises(P.PrintError, match="tidak mengizinkan"):
        P.impose_pdf(locked, {}, out_dir=tmp_path / "o")
    r = P.impose_pdf(locked, {}, out_dir=tmp_path / "o", allow_restricted=True)
    assert all(g["passed"] for g in r["gates"])


# ============================================================================ preview in the render process
def test_preview_sheet_from_the_render_process(tmp_path):
    from pdfm.render import Reader, RenderError
    src = numbered_pdf(tmp_path / "v.pdf", [A4P] * 5)
    rd = Reader()
    try:
        doc = rd.open(str(src))["doc"]
        r = rd.call(doc, "sheet", {"geometry": A4, "options": {"nup": 4}, "side": 1, "width": 400})
        assert (r["sides"], r["side"], r["pages"], r["grid"]) == (2, 1, [5], [2, 2])
        assert r["w"] == 400 and r["data"].startswith("data:image/jpeg;base64,")
        with pytest.raises(RenderError) as e:
            rd.call(doc, "sheet", {"geometry": A4, "options": {"pages": "7"}})
        assert e.value.code == "user" and "di luar jangkauan" in str(e.value)
    finally:
        rd.shutdown()


# ============================================================================ real print jobs (PDF printer only)
def test_guard_refuses_other_printers(monkeypatch, tmp_path):
    monkeypatch.setenv("PDFM_PRINT_ONLY", PDF_PRINTER)
    src = numbered_pdf(tmp_path / "g.pdf", [A4P])
    with pytest.raises(P.PrintError, match="dibatasi"):
        P.print_pdf(src, "Printer Lain", {})


def _matches(src, printed, opts, sides_expected):
    """Printed pages (JPEG inside, from the PDF printer) against the preview composition: blurred
    area difference under 1 %; returns the per-page percentages."""
    import cv2
    o = P.normalize(opts)
    doc, out = P.open_document(src), P.open_document(printed)
    try:
        g = {"w": out.get_page_size(0)[0], "h": out.get_page_size(0)[1]}
        lay = P.layout([tuple(doc.get_page_size(i)) for i in range(len(doc))], o, g)
        assert len(out) == len(sides_expected)
        res = []
        for k, si in enumerate(sides_expected):
            if si is None:
                continue
            exp = np.asarray(P.compose_side(doc, lay["sides"][si], 60 / 72, o).convert("L"), dtype=np.float32)
            got = P.render_page(out, out[k], exp.shape[1], exp.shape[0]).astype(np.float32)
            d = np.abs(cv2.blur(exp, (9, 9)) - cv2.blur(got, (9, 9)))
            res.append(float((d > 40).mean() * 100))
        return res
    finally:
        doc.close(); out.close()


@needs_printer
def test_print_to_pdf_printer_two_up_two_copies(tmp_path, print_only):
    src = numbered_pdf(tmp_path / "p.pdf", [A4P] * 3)
    out = tmp_path / "hasil.pdf"
    r = P.print_pdf(src, PDF_PRINTER, {"nup": 2, "copies": 2, "paper": 9}, output=str(out))
    assert r["gates"][0]["passed"] and r["sides_sent"] == 4 and r["copies_by"] == "aplikasi"
    assert max(_matches(src, out, {"nup": 2}, [0, 1, 0, 1])) < 1.0


@needs_printer
def test_print_gray_sends_no_colour(tmp_path, print_only):
    src = numbered_pdf(tmp_path / "c.pdf", [A4P])
    out = tmp_path / "abu.pdf"
    P.print_pdf(src, PDF_PRINTER, {"gray": True, "paper": 9}, output=str(out))
    doc = P.open_document(out)
    img = np.asarray(doc[0].render(scale=0.5).to_pil().convert("RGB"), dtype=np.int16)
    doc.close()
    assert int(np.abs(img[..., 0] - img[..., 2]).max()) <= 12          # red/blue marks became grey (JPEG noise only)


@needs_printer
def test_manual_duplex_two_passes(tmp_path, print_only, monkeypatch):
    """Front pass then back pass (reversed, with the blank that keeps the stack aligned); the PDF
    printer stands in for a paper printer by writing each pass to a file."""
    monkeypatch.setattr(P, "to_file_port", lambda port: False)
    src = numbered_pdf(tmp_path / "d.pdf", [A4P] * 5)
    opts = {"duplex": "manual", "reverse_backs": True, "paper": 9}
    front = P.print_pdf(src, PDF_PRINTER, opts, output=str(tmp_path / "depan.pdf"), side_pass="front")
    assert front["sides_sent"] == 3 and front["backs_pending"] == 3
    back = P.print_pdf(src, PDF_PRINTER, opts, output=str(tmp_path / "belakang.pdf"), side_pass="back")
    assert back["sides_sent"] == 3
    assert max(_matches(src, tmp_path / "depan.pdf", opts, [0, 2, 4])) < 1.0
    assert max(_matches(src, tmp_path / "belakang.pdf", opts, [None, 3, 1])) < 1.0


@needs_printer
def test_printer_info_reports_paper_geometry(print_only):
    info = P.printer_info(PDF_PRINTER, 9)
    assert info["to_file"] and info["allowed"] and info["paper"] == 9
    g = info["geometry"]["portrait"]
    assert g["w"] == pytest.approx(595.2, abs=1) and g["h"] == pytest.approx(841.7, abs=1)
    assert info["geometry"]["landscape"]["w"] == pytest.approx(g["h"], abs=0.5)
    assert any(p["id"] == 9 and p["name"] == "A4" for p in info["papers"])
