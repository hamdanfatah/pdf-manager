"""Organise / convert / security / stamping operations."""
import pikepdf
import pytest
from PIL import Image

from pdfm import ops, pdfinfo, verify
from conftest import LINES, page_count


def test_parse_ranges():
    assert ops.parse_ranges("1-3, 5, 8-", 10) == [0, 1, 2, 4, 7, 8, 9]
    assert ops.parse_ranges("akhir-1", 3) == [2, 1, 0]
    assert ops.parse_ranges("", 2) == [0, 1]
    with pytest.raises(ops.OpError):
        ops.parse_ranges("0", 3)
    with pytest.raises(ops.OpError):
        ops.parse_ranges("2-9", 3)


def test_merge_keeps_pages_and_builds_bookmarks(digital_pdf, scan_pdf, out_dir):
    r = ops.merge([digital_pdf, scan_pdf], out_dir=out_dir)
    assert page_count(r["output"]) == 5
    with pikepdf.open(r["output"]) as pdf, pdf.open_outline() as ol:
        titles = [str(i.title) for i in ol.root]
        assert titles == ["digital", "scan"]
        assert [str(c.title) for c in ol.root[0].children] == ["Bagian 1", "Bagian 2", "Bagian 3"]


def test_split_modes(digital_pdf, out_dir):
    assert ops.split(digital_pdf, "single", out_dir=out_dir / "a")["parts"] == 3
    r = ops.split(digital_pdf, "ranges", ranges="1, 2-3", out_dir=out_dir / "b")
    assert [page_count(p) for p in r["outputs"]] == [1, 2]
    r = ops.split(digital_pdf, "bookmarks", out_dir=out_dir / "c")
    assert r["parts"] == 3


def test_organize_reorders_rotates_and_inserts_blank(digital_pdf, out_dir):
    r = ops.organize(digital_pdf, [{"src": 3}, {"src": 0}, {"src": 1, "rotate": 90}], out_dir=out_dir)
    texts = verify.page_texts(r["output"])
    assert len(texts) == 3 and texts[1].strip() == ""
    with pikepdf.open(r["output"]) as pdf:
        assert int(pdf.pages[2].obj.get("/Rotate", 0)) == 90


def test_protect_and_unprotect(digital_pdf, out_dir):
    r = ops.protect(digital_pdf, "rahasia", "pemilik", out_dir=out_dir)
    with pytest.raises(pdfinfo.PasswordRequired):
        pdfinfo.open_pdf(r["output"])
    with pikepdf.open(r["output"], password="rahasia") as pdf:
        assert pdf.encryption.R == 6 and "aes" in str(pdf.encryption.stream_method).lower()
    u = ops.unprotect(r["output"], "rahasia", out_dir=out_dir)
    with pikepdf.open(u["output"]) as pdf:
        assert not pdf.is_encrypted


def test_stamping_keeps_encryption(encrypted_pdf, out_dir):
    r = ops.page_numbers(encrypted_pdf, password="rahasia", out_dir=out_dir)
    with pytest.raises(pdfinfo.PasswordRequired):
        pdfinfo.open_pdf(r["output"])
    texts = verify.page_texts(r["output"], "rahasia")
    assert "Halaman 2 dari 3" in texts[1]


def test_bates_numbers(digital_pdf, out_dir):
    r = ops.page_numbers(digital_pdf, fmt="ABC{n:06d}", start=41, out_dir=out_dir)
    texts = verify.page_texts(r["output"])
    assert "ABC000041" in texts[0] and "ABC000043" in texts[2]


def test_watermark_text_is_added_on_top(digital_pdf, out_dir):
    r = ops.watermark(digital_pdf, "DRAF", out_dir=out_dir)
    assert all("DRAF" in t for t in verify.page_texts(r["output"]))
    assert LINES[0] in verify.page_texts(r["output"])[0]  # original content intact


def test_metadata_roundtrip(digital_pdf, out_dir):
    r = ops.set_metadata(digital_pdf, {"Title": "Judul Baru", "Author": "Ani"}, out_dir=out_dir)
    m = ops.get_metadata(r["output"])["metadata"]
    assert m["Title"] == "Judul Baru" and m["Author"] == "Ani"
    s = ops.set_metadata(digital_pdf, {}, remove_all=True, out_dir=out_dir)
    assert ops.get_metadata(s["output"])["metadata"] == {}


def test_sanitize_removes_links_and_metadata(digital_pdf, out_dir):
    r = ops.sanitize(digital_pdf, remove_links=True, out_dir=out_dir)
    pre = pdfinfo.preflight(r["output"], with_pages=False)
    assert pre["links"] == 0 and pre["title"] == ""


def test_images_roundtrip(tmp_path, out_dir):
    a = tmp_path / "a.jpg"
    Image.new("RGB", (800, 600), (200, 50, 50)).save(a, quality=90, dpi=(200, 200))
    b = tmp_path / "b.png"
    Image.new("L", (600, 800), 128).save(b)
    r = ops.images_to_pdf([a, b], out_dir=out_dir, page_size="A4", margin_mm=10)
    assert r["pages"] == 2
    with pikepdf.open(r["output"]) as pdf:  # JPEG passed through byte-for-byte
        img = next(iter(pdf.pages[0].get_images().values()))
        assert img.read_raw_bytes() == a.read_bytes()
    x = ops.pdf_to_images(r["output"], "png", 50, out_dir=out_dir / "img")
    assert len(x["outputs"]) == 2


def test_extract_text_and_images(digital_pdf, out_dir):
    t = ops.extract_text(digital_pdf, out_dir=out_dir)
    body = open(t["output"], encoding="utf-8").read()
    assert LINES[1] in body
    i = ops.extract_images(digital_pdf, out_dir=out_dir / "img")
    assert i["count"] == 1


def test_repair_rebuilds_broken_xref(digital_pdf, tmp_path, out_dir):
    broken = tmp_path / "broken.pdf"
    data = digital_pdf.read_bytes()
    cut = data.rfind(b"xref")
    broken.write_bytes(data[:cut] + b"xref\n0 9\ngarbage\n" + data[cut + 200:])
    r = ops.repair(broken, out_dir=out_dir)
    assert page_count(r["output"]) == 3
