"""Fictional demo PDFs for the tutorial video (scan-like, number-heavy)."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS = Path(r"C:\Data F\pdfmanager\pdfm\fonts")
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
DPI = 300
W, H = int(8.27 * DPI), int(11.69 * DPI)
rng = np.random.default_rng(7)


def font(size, bold=False, serif=False):
    fam = "Serif" if serif else "Sans"
    return ImageFont.truetype(str(FONTS / f"Liberation{fam}-{'Bold' if bold else 'Regular'}.ttf"), size)


ORG = "KOPERASI SERBA USAHA SEJAHTERA BERSAMA"
SUB = "Jl. Contoh Raya No. 12, Kota Contoh  |  (Dokumen fiktif untuk tutorial)"
PARA = [
    "Laporan ini menyajikan ringkasan kinerja koperasi selama tahun buku 2026. Seluruh angka telah",
    "diperiksa oleh pengawas dan disahkan dalam rapat pengurus tanggal 5 Desember 2026.",
    "Jumlah anggota aktif bertambah dari 1.284 orang menjadi 1.417 orang, sedangkan simpanan",
    "anggota naik 12,4% dibandingkan tahun sebelumnya.",
]
ROWS = [
    ("Simpanan pokok", "Rp 128.400.000", "Rp 141.700.000"),
    ("Simpanan wajib", "Rp 462.250.000", "Rp 519.380.000"),
    ("Pinjaman beredar", "Rp 1.875.600.000", "Rp 2.046.915.000"),
    ("Pendapatan jasa", "Rp 236.480.500", "Rp 271.903.250"),
    ("Biaya operasional", "Rp 98.115.700", "Rp 104.722.900"),
    ("Sisa hasil usaha", "Rp 138.364.800", "Rp 167.180.350"),
]


def paper():
    base = np.full((H, W, 3), (247, 244, 236), np.float32)
    base += rng.normal(0, 4, (H, W, 1)).astype(np.float32)
    yy = np.linspace(-1, 1, H)[:, None, None]
    base -= 10 * yy ** 2
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))


def header(d, page, total, title):
    d.rectangle([180, 170, W - 180, 178], fill=(20, 70, 140))
    d.text((180, 200), ORG, font=font(62, True), fill=(20, 50, 110))
    d.text((180, 285), SUB, font=font(34), fill=(70, 70, 70))
    d.rectangle([180, 345, W - 180, 349], fill=(20, 70, 140))
    d.text((180, 420), title, font=font(74, True, serif=True), fill=(25, 25, 25))
    d.text((W - 520, H - 200), f"Halaman {page} dari {total}", font=font(34), fill=(90, 90, 90))


def table(d, y):
    f, fb = font(42), font(42, True)
    cols = [180, 1000, 1640]
    d.rectangle([180, y - 10, W - 180, y + 70], fill=(225, 233, 245))
    for x, s in zip(cols, ("Uraian", "Tahun 2025", "Tahun 2026")):
        d.text((x + 20, y + 5), s, font=fb, fill=(20, 40, 80))
    y += 90
    for r in ROWS:
        for x, s in zip(cols, r):
            d.text((x + 20, y), s, font=f, fill=(20, 20, 20))
        d.line([180, y + 62, W - 180, y + 62], fill=(190, 190, 190), width=2)
        y += 80
    return y


def chart(img, y):
    d = ImageDraw.Draw(img)
    vals = [42, 55, 61, 58, 70, 77, 81, 79, 88, 93, 97, 104]
    x0, h0 = 260, 600
    d.text((180, y), "Grafik transaksi bulanan (juta rupiah)", font=font(44, True), fill=(30, 30, 30))
    y += 90
    for i, v in enumerate(vals):
        x = x0 + i * 150
        top = y + h0 - v * 5.2
        d.rectangle([x, top, x + 100, y + h0], fill=(40 + i * 8, 110 + i * 5, 190))
        d.text((x + 8, top - 50), str(v), font=font(34), fill=(30, 30, 30))
        d.text((x + 10, y + h0 + 15), ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"][i],
               font=font(32), fill=(60, 60, 60))
    return y + h0 + 90


def photo(img, box):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    gx = np.linspace(0, 1, w)[None, :]
    gy = np.linspace(0, 1, h)[:, None]
    sky = np.stack([120 + 80 * gy, 170 + 50 * gy, 230 - 20 * gy], -1) * np.ones((h, w, 1))
    hill = (gy > 0.55 + 0.12 * np.sin(gx * 7)) [..., None]
    one = np.ones((h, w))
    land = np.stack([(60 + 40 * gx) * one, (130 + 30 * gy) * one, 60 * one], -1)
    arr = np.where(hill, land, sky) + rng.normal(0, 9, (h, w, 3))
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    img.paste(im, (x0, y0))


def stamp_and_sign(img, x, y):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([x, y, x + 380, y + 380], outline=(40, 60, 170, 170), width=12)
    d.ellipse([x + 40, y + 40, x + 340, y + 340], outline=(40, 60, 170, 150), width=5)
    d.text((x + 85, y + 160), "KSU CONTOH", font=font(44, True), fill=(40, 60, 170, 170))
    t = np.linspace(0, 6.5, 400)
    pts = [(x + 300 + 90 * tt + 40 * np.sin(tt * 3.1), y + 200 + 60 * np.sin(tt * 2.3)) for tt in t]
    d.line(pts, fill=(20, 20, 90, 230), width=7)
    img.alpha_composite(layer)


def scanify(img, angle):
    img = img.rotate(angle, resample=Image.BICUBIC, fillcolor=(247, 244, 236))
    return img.filter(ImageFilter.GaussianBlur(0.6))


def page(n, total, kind):
    img = paper().convert("RGBA")
    d = ImageDraw.Draw(img)
    titles = {1: "Laporan Tahunan 2026", 2: "Ringkasan Keuangan", 3: "Kegiatan Anggota", 4: "Pengesahan"}
    header(d, n, total, titles[kind])
    y = 560
    f = font(44, serif=True)
    for line in PARA:
        d.text((180, y), line, font=f, fill=(25, 25, 25)); y += 70
    y += 40
    if kind == 1:
        y = chart(img, y)
        d.text((180, y), "Nomor register: 0457/KSU-SB/XII/2026  -  Total aset Rp 3.912.648.700", font=font(42), fill=(25, 25, 25))
    elif kind == 2:
        y = table(d, y)
        d.text((180, y + 40), "Rasio likuiditas 1,87 ; rasio solvabilitas 2,34 ; NPL 1,9%", font=font(42), fill=(25, 25, 25))
    elif kind == 3:
        photo(img, (180, y, W - 180, y + 1100))
        d.text((180, y + 1130), "Foto: pelatihan anggota, 14 Oktober 2026 (gambar sintetis).", font=font(38), fill=(60, 60, 60))
    else:
        d.text((180, y), "Kota Contoh, 5 Desember 2026", font=font(44), fill=(25, 25, 25))
        d.text((1400, y + 120), "Ketua Pengurus,", font=font(44), fill=(25, 25, 25))
        stamp_and_sign(img, 1300, y + 200)
        d = ImageDraw.Draw(img)
        d.text((1400, y + 640), "Nama Contoh, S.E.", font=font(44, True), fill=(25, 25, 25))
    return scanify(img.convert("RGB"), float(rng.uniform(-0.6, 0.6)))


def save(pages, name, quality=92):
    pages[0].save(OUT / name, save_all=True, append_images=pages[1:], resolution=DPI, quality=quality)
    print(name, round((OUT / name).stat().st_size / 1e6, 2), "MB")


rep = [page(i, 4, i) for i in range(1, 5)]
save(rep, "Laporan Tahunan 2026 (scan).pdf")


def letter(title, lines, name):
    img = paper()
    d = ImageDraw.Draw(img)
    header(d, 1, 1, title)
    y = 600
    for ln in lines:
        d.text((180, y), ln, font=font(46, serif=True), fill=(25, 25, 25)); y += 80
    img = img.resize((W // 2, H // 2), Image.LANCZOS)  # 150 dpi, small files
    img.save(OUT / name, resolution=150, quality=85)
    print(name, round((OUT / name).stat().st_size / 1e6, 2), "MB")


letter("Surat Undangan Rapat", ["Nomor: 112/KSU-SB/XII/2026", "Rapat Anggota Tahunan diadakan pada:",
       "Hari/tanggal : Sabtu, 19 Desember 2026", "Pukul : 09.00 WIB", "Tempat : Aula Koperasi"],
       "1. Surat Undangan.pdf")
letter("Lampiran A - Daftar Hadir", ["1. Anggota nomor 0012", "2. Anggota nomor 0045", "3. Anggota nomor 0118",
       "4. Anggota nomor 0203"], "2. Lampiran A.pdf")
letter("Lampiran B - Tata Tertib", ["1. Peserta hadir 15 menit sebelum acara.", "2. Membawa kartu anggota.",
       "3. Usulan disampaikan tertulis."], "3. Lampiran B.pdf")
