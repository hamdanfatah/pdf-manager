"""Reader back end: the persistent render process and the reading-position store."""
import base64
import io
import time

import pytest
from PIL import Image

from pdfm import render
from pdfm.settings import ReaderStore, Settings


@pytest.fixture
def reader():
    r = render.Reader(memory_cap_mb=1024)
    yield r
    r.shutdown()


def jpeg(data_url: str) -> Image.Image:
    assert data_url.startswith("data:image/jpeg;base64,")
    return Image.open(io.BytesIO(base64.b64decode(data_url.split(",", 1)[1])))


def test_open_render_text_search_links(reader, digital_pdf):
    info = reader.open(str(digital_pdf))
    doc = info["doc"]
    assert info["pages"] == 3 and len(info["sizes"]) == 3
    assert [round(x) for x in info["sizes"][0]] == [595, 842]
    assert [o["t"] for o in info["outline"]] == ["Bagian 1", "Bagian 2", "Bagian 3"]
    assert [o["p"] for o in info["outline"]] == [0, 1, 2]
    r = reader.call(doc, "render", {"page": 1, "width": 800})
    img = jpeg(r["data"])
    assert img.size == (r["w"], r["h"]) and r["w"] == 800 and abs(r["h"] - 800 * 842 / 595) < 2
    t = reader.call(doc, "text", {"page": 0})
    text = " ".join(run[5] for run in t["runs"])
    assert "INV-2024-54856" in text and "08675149333" in text
    for x, y, w, h, ang, *_ in t["runs"]:
        assert 0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h < 0.1 and ang == 0
    s = reader.call(doc, "search", {"query": "08675149333"})
    assert [hit["page"] for hit in s["hits"]] == [0, 1, 2] and s["next"] is None
    assert s["hits"][0]["match"] == "08675149333"
    links = reader.call(doc, "links", {"page": 0})["links"]
    assert any(lk.get("uri") == "https://example.org/uji" for lk in links)
    assert sum(1 for lk in links if lk.get("uri")) == 1          # the printed URL is not listed twice


def test_text_layer_follows_view_rotation(reader, digital_pdf):
    doc = reader.open(str(digital_pdf))["doc"]
    r = reader.call(doc, "render", {"page": 0, "width": 600, "rot": 1})
    assert r["w"] == 600 and r["h"] < r["w"]                       # a quarter turn: landscape
    runs = reader.call(doc, "text", {"page": 0, "rot": 1})["runs"]
    assert runs and all(abs(run[4] - 90) < 1 for run in runs)      # text now runs downwards
    img = jpeg(r["data"]).convert("L")
    x, y, w, h = runs[0][:4]
    # the run's box (rotated 90 deg around its top-left corner) covers dark ink
    box = img.crop((int((x - h) * r["w"]), int(y * r["h"]), int(x * r["w"]) + 1, int((y + w) * r["h"])))
    assert box.getextrema()[0] < 100


def test_password(reader, encrypted_pdf):
    with pytest.raises(render.RenderError) as ei:
        reader.open(str(encrypted_pdf))
    assert ei.value.code == "password"
    with pytest.raises(render.RenderError):
        reader.open(str(encrypted_pdf), "salah")
    assert reader.open(str(encrypted_pdf), "rahasia")["pages"] == 3


def test_missing_and_not_pdf(reader, tmp_path):
    with pytest.raises(render.RenderError) as ei:
        reader.open(str(tmp_path / "tidak-ada.pdf"))
    assert ei.value.code == "missing"
    junk = tmp_path / "bukan.pdf"
    junk.write_bytes(b"ini bukan pdf" * 100)
    with pytest.raises(render.RenderError) as ei:
        reader.open(str(junk))
    assert ei.value.code in ("corrupt", "internal")


def test_crashed_render_process_is_replaced(reader, digital_pdf):
    doc = reader.open(str(digital_pdf))["doc"]
    d = reader.docs[doc]
    d["proc"].kill()
    end = time.monotonic() + 5
    while d["proc"].alive() and time.monotonic() < end:
        time.sleep(0.05)
    r = reader.call(doc, "render", {"page": 2, "width": 300})
    assert r["w"] == 300 and d["restarts"] == 1


def test_open_file_can_be_renamed(reader, digital_pdf):
    doc = reader.open(str(digital_pdf))["doc"]
    moved = digital_pdf.with_name("dipindah.pdf")
    digital_pdf.rename(moved)                       # Windows refuses this for a file kept open
    assert reader.call(doc, "render", {"page": 0, "width": 200})["w"] == 200


def test_least_recently_used_document_is_closed(reader, digital_pdf):
    ids = [reader.open(str(digital_pdf))["doc"] for _ in range(render.Reader.MAX_OPEN + 1)]
    assert ids[0] not in reader.docs and len(reader.docs) == render.Reader.MAX_OPEN
    with pytest.raises(render.RenderError) as ei:
        reader.call(ids[0], "render", {"page": 0, "width": 100})
    assert ei.value.code == "closed"


def test_unknown_operation_is_refused(reader, digital_pdf):
    doc = reader.open(str(digital_pdf))["doc"]
    with pytest.raises(render.RenderError):
        reader.call(doc, "open", {"path": "C:/Windows/win.ini"})


def test_reader_store(tmp_path):
    st = ReaderStore(tmp_path / "reader.json")
    st.save("C:/Dok/Laporan.pdf", {"page": 12, "zoom": 125, "fit": "custom", "pages": 40, "password": "x",
                                   "bookmarks": [{"page": 3, "label": "Bab 2"}, {"page": "x"}]})
    again = ReaderStore(tmp_path / "reader.json")
    rec = again.get("c:/dok/laporan.pdf")                      # same file, other spelling
    assert rec["page"] == 12 and rec["zoom"] == 125 and rec["pages"] == 40
    assert [b["page"] for b in rec["bookmarks"]] == [3]
    assert "password" not in (tmp_path / "reader.json").read_text(encoding="utf-8")
    assert again.recent()[0]["name"] == "Laporan.pdf"
    assert again.forget() == 1 and again.recent() == []


def test_reader_settings_accept_js_numbers(tmp_path):
    s = Settings(tmp_path / "settings.json")
    s.update({"reader_brightness": 80.0, "reader_paper": "sepia", "reader_break_on": True, "reader_warmth": True})
    assert s.values["reader_brightness"] == 80 and isinstance(s.values["reader_brightness"], int)
    assert s.values["reader_paper"] == "sepia" and s.values["reader_break_on"] is True
    assert s.values["reader_warmth"] == 0                     # a bool is not a percentage


# ---------------------------------------------------------------- editor support: the text under a point
def _text_pdf(path, content: bytes, fonts: dict, rotate: int = 0):
    import pikepdf
    pdf = pikepdf.new()
    pdf.add_blank_page(page_size=(595, 842))
    pg = pdf.pages[0]
    res = {}
    for name, base in fonts.items():
        res[name] = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1,
                                                         BaseFont=pikepdf.Name(base)))
    pg.obj.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary(res))
    pg.obj.Contents = pdf.make_stream(content)
    if rotate:
        pg.obj.Rotate = rotate
    pdf.save(path)
    return path


def test_text_at_reads_size_style_colour_and_segment(reader, tmp_path):
    p = _text_pdf(tmp_path / "t.pdf",
                  b"BT /F1 12 Tf 72 700 Td (Hello World) Tj ET "
                  b"BT /F1 12 Tf 400 700 Td (Kolom dua) Tj ET "
                  b"BT /F2 1 Tf 18 0 0 18 72 600 Tm 0.8 0.1 0.1 rg (Judul Tebal) Tj ET "
                  b"BT /F3 10 Tf 0 0 1 rg 72 500 Td (Times italic) Tj ET",
                  {"/F1": "/Helvetica", "/F2": "/Helvetica-Bold", "/F3": "/Times-Italic"})
    doc = reader.open(str(p))["doc"]
    at = lambda x, y: reader.call(doc, "text_at", {"page": 0, "x": x / 595, "y": y / 842})
    a = at(80, 842 - 704)
    assert a["found"] and a["text"] == "Hello World"                 # a column gap ends the segment
    assert a["size"] == 12 and a["family"] == "sans" and not a["bold"] and not a["italic"] and a["color"] == "#000000"
    assert abs(a["base"][0] * 595 - 72) < 0.1 and abs(a["base"][1] * 842 - 142) < 0.1 and a["angle"] == 0
    assert at(420, 842 - 704)["text"] == "Kolom dua"
    b = at(100, 842 - 605)
    assert b["text"] == "Judul Tebal" and b["size"] == 18 and b["bold"]   # "1 Tf" scaled by Tm: the real size
    assert b["color"] == "#cc1a1a"
    c = at(90, 842 - 503)
    assert c["family"] == "serif" and c["italic"] and c["size"] == 10 and c["color"] == "#0000ff"
    assert at(300, 300)["found"] is False


def test_text_at_on_a_rotated_page(reader, tmp_path):
    # /Rotate 90 page with text drawn so that it reads left to right on screen
    p = _text_pdf(tmp_path / "r.pdf", b"BT /F1 1 Tf 0 14 -14 0 300 100 Tm (Upright on screen) Tj ET",
                  {"/F1": "/Helvetica"}, rotate=90)
    doc = reader.open(str(p))["doc"]
    runs = reader.call(doc, "text", {"page": 0})["runs"]
    x, y, w, h, ang = runs[0][:5]
    assert abs(ang) < 1 and w * 842 > 5 * h * 595        # the selectable text layer reads left to right too
    r = reader.call(doc, "text_at", {"page": 0, "x": x + w * 0.3, "y": y + h / 2})
    assert r["found"] and r["text"] == "Upright on screen" and r["size"] == 14 and r["angle"] == 0


def test_image_preview_formats(tmp_path):
    from pdfm import api
    photo = tmp_path / "foto.png"
    Image.effect_noise((800, 500), 60).convert("RGB").save(photo)
    r = api.image_preview(str(photo))
    assert r["data"].startswith("data:image/jpeg;base64,") and (r["w"], r["h"]) == (800, 500) and not r["alpha"]
    sig = tmp_path / "ttd.png"
    im = Image.new("RGB", (300, 120), (252, 252, 250))
    for x in range(20, 280):
        im.putpixel((x, 60 + (x % 9)), (10, 20, 90))
    im.save(sig)
    r = api.image_preview(str(sig), remove_bg=True)
    assert r["data"].startswith("data:image/png;base64,") and r["alpha"]
    out = Image.open(io.BytesIO(base64.b64decode(r["data"].split(",", 1)[1])))
    assert out.mode == "RGBA" and out.getpixel((5, 5))[3] == 0 and out.getpixel((100, 60 + 100 % 9))[3] > 200


def test_closing_with_unsaved_edits_asks_first(monkeypatch):
    from pdfm import gui

    class Win:
        def __init__(self, answer):
            self.answer, self.asked = answer, []

        def create_confirmation_dialog(self, title, msg):
            self.asked.append(title)
            return self.answer

    b = gui.Bridge()
    try:
        b._window = Win(False)
        b.set_unsaved(True)
        assert b._on_closing() is False and b._window.asked == ["Suntingan belum disimpan"]
        b.set_unsaved(False)
        b._window = Win(False)
        assert b._on_closing() is True and b._window.asked == []
    finally:
        b._jobs.shutdown()
        b._reader.shutdown()
