"""Test fixtures: small PDFs generated on the fly (no binary files in the repo)."""
from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import numpy as np
import pikepdf
import pytest
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FONT = r"C:\Windows\Fonts\arial.ttf"

LINES = [
    "Invoice 818660 tanggal 2024-03-28: 233 unit @ USD 2156.56.",
    "Nomor Faktur INV-2024-54856 sebesar Rp 5.057.900.",
    "Telepon 08675149333 atau (021) 5390453, kode pos 52638.",
    "Laporan ini disusun untuk memberikan gambaran kinerja.",
    "The committee reviewed the quarterly results without objection.",
]


@pytest.fixture(autouse=True)
def _isolated_data(tmp_path, monkeypatch):
    monkeypatch.setenv("PDFM_DATA", str(tmp_path / "appdata"))


def text_image(lines=LINES, dpi=300, color=False, noise=True) -> Image.Image:
    """A 'scanned' A4 page with real text, light blur and noise."""
    w, h = int(8.27 * dpi), int(11.69 * dpi)
    img = Image.new("RGB", (w, h), (250, 248, 240) if color else (255, 255, 255))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, int(11 / 72 * dpi))
    y = int(1.2 * dpi)
    for ln in lines:
        d.text((int(1.0 * dpi), y), ln, fill=(20, 20, 30), font=font)
        y += int(0.3 * dpi)
    if color:
        d.ellipse((int(5.5 * dpi), int(8 * dpi), int(7.2 * dpi), int(9.7 * dpi)), outline=(200, 30, 30), width=8)
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    if noise:
        arr = np.asarray(img).astype(np.int16)
        arr += np.random.default_rng(7).normal(0, 4, arr.shape).astype(np.int16)
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    return img if color else img.convert("L")


def image_pdf(path: Path, images: list[Image.Image], dpi=300, quality=92) -> Path:
    pdf = pikepdf.new()
    for im in images:
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=quality)
        w, h = im.size
        cs = pikepdf.Name.DeviceRGB if im.mode == "RGB" else pikepdf.Name.DeviceGray
        x = pikepdf.Stream(pdf, buf.getvalue(), Type=pikepdf.Name.XObject, Subtype=pikepdf.Name.Image, Width=w,
                           Height=h, ColorSpace=cs, BitsPerComponent=8, Filter=pikepdf.Name.DCTDecode)
        pw, ph = w * 72 / dpi, h * 72 / dpi
        page = pdf.add_blank_page(page_size=(pw, ph))
        page.obj.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Im0=x))
        page.obj.Contents = pdf.make_stream(f"q {pw} 0 0 {ph} 0 0 cm /Im0 Do Q".encode())
    pdf.save(path)
    return path


@pytest.fixture
def scan_pdf(tmp_path) -> Path:
    return image_pdf(tmp_path / "scan.pdf", [text_image(), text_image(LINES[::-1])])


@pytest.fixture
def digital_pdf(tmp_path) -> Path:
    """Text PDF with 3 pages, bookmarks, a link and a large photo."""
    from fpdf import FPDF
    doc = FPDF(format="A4")
    doc.set_title("Dokumen Uji")
    doc.set_author("Penguji")
    rng = np.random.default_rng(3)
    photo = Image.fromarray((rng.random((900, 1400, 3)) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(3))
    for i in range(3):
        doc.add_page()
        doc.set_font("helvetica", size=12)
        doc.start_section(f"Bagian {i + 1}")
        for ln in LINES:
            doc.cell(0, 8, ln, new_x="LMARGIN", new_y="NEXT")
        doc.cell(0, 8, "https://example.org/uji", link="https://example.org/uji", new_x="LMARGIN", new_y="NEXT")
        if i == 1:
            doc.image(photo, x=20, y=120, w=170)
    path = tmp_path / "digital.pdf"
    doc.output(str(path))
    return path


@pytest.fixture
def encrypted_pdf(tmp_path, digital_pdf) -> Path:
    path = tmp_path / "locked.pdf"
    with pikepdf.open(digital_pdf) as pdf:
        pdf.save(path, encryption=pikepdf.Encryption(user="rahasia", owner="pemilik", R=6))
    return path


def page_count(path) -> int:
    with pikepdf.open(path) as pdf:
        return len(pdf.pages)


@pytest.fixture
def out_dir(tmp_path) -> Path:
    d = tmp_path / "out"
    d.mkdir()
    return d


def pytest_configure(config):
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
