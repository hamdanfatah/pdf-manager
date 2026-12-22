"""Generate a reproducible benchmark corpus with ground-truth text.

Produces born-digital and simulated-scan PDFs whose exact text is known, so
compression pipelines can be scored on size, visual similarity and OCR
accuracy (CER/WER, number preservation).

Usage:  python -I make_corpus.py <out_dir>
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pymupdf
from PIL import Image

A4 = (595.0, 842.0)
MARGIN = 56.0

# --------------------------------------------------------------------------
# Ground-truth text (original content, Indonesian + English, number-heavy)
# --------------------------------------------------------------------------
ID_SENTENCES = [
    "Laporan ini disusun untuk memberikan gambaran menyeluruh mengenai kinerja operasional unit kerja selama periode berjalan.",
    "Seluruh angka dalam dokumen ini telah diverifikasi oleh tim keuangan dan disetujui oleh kepala divisi.",
    "Pengadaan barang dilakukan melalui proses lelang terbuka dengan memperhatikan prinsip efisiensi dan transparansi.",
    "Realisasi anggaran menunjukkan peningkatan dibandingkan tahun sebelumnya, terutama pada pos belanja modal.",
    "Dokumen pendukung berupa kuitansi, berita acara, dan faktur pajak disimpan dalam arsip digital yang terenkripsi.",
    "Rapat koordinasi berikutnya dijadwalkan setelah seluruh laporan triwulan diterima oleh sekretariat.",
    "Apabila terdapat perbedaan data, maka yang berlaku adalah data pada sistem informasi keuangan daerah.",
    "Pemeriksaan fisik terhadap aset tetap dilakukan secara berkala oleh petugas yang ditunjuk.",
]
EN_SENTENCES = [
    "The committee reviewed the quarterly results and approved the revised budget allocation without objection.",
    "All shipments must be inspected on arrival, and any discrepancy must be reported within two working days.",
    "Scanned archives should remain legible to people and searchable by software for many years.",
    "The contractor confirmed that the remaining work will be completed before the end of the fiscal year.",
    "Please keep the original invoice together with the payment receipt for audit purposes.",
    "Network maintenance is scheduled outside business hours to minimise disruption to users.",
]
NAMES = ["Siti Rahmawati", "Budi Santoso", "Agus Wijaya", "Dewi Lestari", "Rudi Hartono",
         "Maria Gonzales", "John Peterson", "Nur Aisyah", "Hendra Gunawan", "Putri Maharani"]
CITIES = ["Jakarta", "Bandung", "Surabaya", "Medan", "Makassar", "Yogyakarta", "Semarang", "Denpasar"]


def rupiah(n: int) -> str:
    return "Rp " + f"{n:,}".replace(",", ".")


def number_lines(rng: np.random.Generator, k: int) -> list[str]:
    lines = []
    for _ in range(k):
        kind = rng.integers(0, 5)
        d, m, y = int(rng.integers(1, 29)), int(rng.integers(1, 13)), int(rng.integers(2019, 2027))
        if kind == 0:
            lines.append(f"No. Faktur INV-{y}-{int(rng.integers(10000, 99999))} tanggal {d:02d}/{m:02d}/{y} "
                         f"sebesar {rupiah(int(rng.integers(100, 99999)) * 1000 + int(rng.integers(0, 10)) * 100)}.")
        elif kind == 1:
            lines.append(f"Invoice {int(rng.integers(100000, 999999))} dated {y}-{m:02d}-{d:02d}: "
                         f"{int(rng.integers(1, 500))} units at USD {int(rng.integers(1, 9999))}.{int(rng.integers(0, 100)):02d} each.")
        elif kind == 2:
            lines.append(f"NIK {int(rng.integers(3100000000000000, 3199999999999999))}, "
                         f"{NAMES[int(rng.integers(0, len(NAMES)))]}, {CITIES[int(rng.integers(0, len(CITIES)))]}.")
        elif kind == 3:
            lines.append(f"Telepon 08{int(rng.integers(100000000, 999999999))} atau (021) {int(rng.integers(1000000, 9999999))}, "
                         f"kode pos {int(rng.integers(10110, 99999))}.")
        else:
            lines.append(f"Pasal {int(rng.integers(1, 80))} ayat ({int(rng.integers(1, 9))}) huruf {chr(97 + int(rng.integers(0, 8)))}: "
                         f"nilai {int(rng.integers(0, 100))},{int(rng.integers(0, 100)):02d}% dari total {int(rng.integers(1000, 99999))} item.")
    return lines


def make_page_text(rng: np.random.Generator, title: str, n_para: int = 3, n_numbers: int = 6) -> str:
    parts = [title, ""]
    for _ in range(n_para):
        pool = ID_SENTENCES if rng.random() < 0.6 else EN_SENTENCES
        idx = rng.choice(len(pool), size=3, replace=False)
        parts.append(" ".join(pool[i] for i in idx))
        parts.append("")
    parts.extend(number_lines(rng, n_numbers))
    return "\n".join(parts).strip()


# --------------------------------------------------------------------------
# Synthetic images
# --------------------------------------------------------------------------
def synth_photo(w: int, h: int, rng: np.random.Generator) -> np.ndarray:
    """Photo-like RGB image: smooth colour fields, edges and fine texture."""
    low = cv2.resize(rng.random((h // 80 + 2, w // 80 + 2, 3)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    mid = cv2.resize(rng.random((h // 20 + 2, w // 20 + 2, 3)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    img = 0.75 * low + 0.25 * mid
    img = (img * 255).clip(0, 255).astype(np.uint8)
    for _ in range(12):  # objects with hard edges
        c = tuple(int(x) for x in rng.integers(0, 255, 3))
        center = (int(rng.integers(0, w)), int(rng.integers(0, h)))
        if rng.random() < 0.5:
            cv2.circle(img, center, int(rng.integers(w // 30, w // 8)), c, -1, cv2.LINE_AA)
        else:
            p2 = (center[0] + int(rng.integers(w // 20, w // 5)), center[1] + int(rng.integers(h // 20, h // 5)))
            cv2.rectangle(img, center, p2, c, -1, cv2.LINE_AA)
    img = cv2.GaussianBlur(img, (0, 0), 1.2)
    noise = rng.normal(0, 4.0, img.shape)
    return (img.astype(np.float32) + noise).clip(0, 255).astype(np.uint8)


def synth_chart(w: int, h: int, rng: np.random.Generator) -> np.ndarray:
    """Screenshot/chart-like RGB image with flat colours and labels."""
    img = np.full((h, w, 3), 255, np.uint8)
    cv2.rectangle(img, (60, 40), (w - 40, h - 80), (40, 40, 40), 2)
    bars = 9
    bw = (w - 160) // bars
    for i in range(bars):
        val = int(rng.integers(h // 6, h - 160))
        color = [(31, 119, 180), (255, 127, 14), (44, 160, 44)][i % 3]
        x0 = 80 + i * bw
        cv2.rectangle(img, (x0, h - 80 - val), (x0 + bw - 14, h - 81), color[::-1], -1)
        cv2.putText(img, f"Q{i + 1}", (x0 + 4, h - 50), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 2, cv2.LINE_AA)
        cv2.putText(img, str(val), (x0 + 4, h - 90 - val), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2, cv2.LINE_AA)
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def encode_jpeg(rgb: np.ndarray, quality: int, gray: bool = False) -> bytes:
    buf = io.BytesIO()
    im = Image.fromarray(rgb)
    if gray:
        im = im.convert("L")
    im.save(buf, "JPEG", quality=quality, optimize=False)
    return buf.getvalue()


def encode_png(rgb: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, "PNG")
    return buf.getvalue()


# --------------------------------------------------------------------------
# Page rendering helpers
# --------------------------------------------------------------------------
def add_text_page(doc: pymupdf.Document, text: str, fontsize: float, fontname: str = "helv",
                  top: float = MARGIN) -> pymupdf.Page:
    page = doc.new_page(width=A4[0], height=A4[1])
    rect = pymupdf.Rect(MARGIN, top, A4[0] - MARGIN, A4[1] - MARGIN)
    rc = page.insert_textbox(rect, text, fontsize=fontsize, fontname=fontname, align=pymupdf.TEXT_ALIGN_LEFT)
    if rc < 0:
        raise ValueError(f"text overflow by {-rc:.1f}pt; shorten text")
    return page


def simulate_scan(rgb: np.ndarray, rng: np.random.Generator, angle: float, noise: float,
                  blur: float, paper=(246, 243, 235)) -> np.ndarray:
    """Turn a clean RGB render into a scanner-like image (tint, skew, blur, noise, vignetting)."""
    h, w = rgb.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    img = cv2.warpAffine(rgb, m, (w, h), flags=cv2.INTER_LINEAR, borderValue=(255, 255, 255))
    img = cv2.GaussianBlur(img, (0, 0), blur).astype(np.float32) / 255.0
    paper_arr = np.array(paper, np.float32) / 255.0
    ink = 0.09
    img = ink + (paper_arr - ink) * img
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    shade = 1.0 - 0.05 * (((xx / w) - 0.5) ** 2 + ((yy / h) - 0.5) ** 2)
    img *= shade[..., None]
    img = img * 255.0 + rng.normal(0, noise, img.shape)
    return img.clip(0, 255).astype(np.uint8)


def render_rgb(page: pymupdf.Page, dpi: int) -> np.ndarray:
    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3).copy()


def image_only_pdf(pages_jpeg: list[bytes], out: Path) -> None:
    doc = pymupdf.open()
    for data in pages_jpeg:
        page = doc.new_page(width=A4[0], height=A4[1])
        page.insert_image(page.rect, stream=data)
    doc.save(out, garbage=3, deflate=True)
    doc.close()


# --------------------------------------------------------------------------
# Corpus documents
# --------------------------------------------------------------------------
def build_digital(out_dir: Path, rng: np.random.Generator, gt: dict) -> None:
    doc = pymupdf.open()
    texts = []
    photo = encode_jpeg(synth_photo(2400, 1600, rng), quality=95)   # camera-like JPEG
    chart = encode_png(synth_chart(1600, 1000, rng))                  # lossless screenshot
    for i in range(6):
        title = f"Bagian {i + 1}: Ringkasan Kegiatan Tahun Anggaran 2026"
        if i in (1, 4):
            text = make_page_text(rng, title, n_para=2, n_numbers=3)
            page = add_text_page(doc, text, 10.5, top=MARGIN + 330)
            img_rect = pymupdf.Rect(MARGIN, MARGIN, A4[0] - MARGIN, MARGIN + 310)
            page.insert_image(img_rect, stream=photo if i == 1 else chart, keep_proportion=True)
        else:
            text = make_page_text(rng, title, n_para=3, n_numbers=6)
            page = add_text_page(doc, text, 10.5)
        page.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(MARGIN, 790, 300, 805),
                          "uri": f"https://example.org/laporan/bagian-{i + 1}"})
        page.insert_text((MARGIN, 802), f"https://example.org/laporan/bagian-{i + 1}", fontsize=8, color=(0, 0, 1))
        texts.append(text)
    doc.set_toc([[1, f"Bagian {i + 1}", i + 1] for i in range(6)])
    doc.set_metadata({"title": "Laporan Uji Kompresi", "author": "PDF Manager Bench", "subject": "benchmark"})
    path = out_dir / "digital_report.pdf"
    doc.save(path, garbage=0, deflate=False)  # deliberately unoptimised, like many exported PDFs
    doc.close()
    gt[path.name] = {"kind": "digital", "pages": texts, "links": 6, "toc": 6}


def build_scan(out_dir: Path, rng: np.random.Generator, gt: dict, name: str, n_pages: int, fontsize: float,
               dpi: int, gray: bool, quality: int, mixed: bool = False) -> None:
    texts, jpegs = [], []
    for i in range(n_pages):
        title = f"Berita Acara Pemeriksaan Nomor {int(rng.integers(100, 999))}/BAP/{2020 + i}"
        tmp = pymupdf.open()
        if mixed:
            text = make_page_text(rng, title, n_para=2, n_numbers=4)
            page = add_text_page(tmp, text, fontsize, top=MARGIN)
            # red stamp, blue signature, small photo: colour content that must survive
            page.draw_circle((430, 700), 52, color=(0.85, 0.1, 0.1), width=3)
            page.insert_text((392, 704), "DISETUJUI", fontsize=12, color=(0.85, 0.1, 0.1))
            pts = [(120 + k * 9, 700 + 18 * np.sin(k / 2.0)) for k in range(22)]
            for a, b in zip(pts, pts[1:]):
                page.draw_line(a, b, color=(0.1, 0.2, 0.75), width=1.6)
            page.insert_image(pymupdf.Rect(MARGIN, 600, 230, 680),
                              stream=encode_jpeg(synth_photo(700, 320, rng), 92))
        else:
            text = make_page_text(rng, title, n_para=3, n_numbers=6 if fontsize >= 10 else 10)
            page = add_text_page(tmp, text, fontsize)
        clean = render_rgb(page, dpi)
        tmp.close()
        scan = simulate_scan(clean, rng, angle=float(rng.uniform(-0.6, 0.6)), noise=5.0, blur=0.55 * dpi / 300)
        jpegs.append(encode_jpeg(scan, quality, gray=gray))
        texts.append(text)
    path = out_dir / name
    image_only_pdf(jpegs, path)
    gt[path.name] = {"kind": "scan", "pages": texts, "dpi": dpi, "gray": gray, "fontsize": fontsize}


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("corpus")
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261212)
    gt: dict = {}
    build_digital(out_dir, rng, gt)
    build_scan(out_dir, rng, gt, "scan_text_color300.pdf", 4, 11, 300, gray=False, quality=90)
    build_scan(out_dir, rng, gt, "scan_mixed_color300.pdf", 2, 11, 300, gray=False, quality=90, mixed=True)
    build_scan(out_dir, rng, gt, "scan_smalltext_gray300.pdf", 2, 8, 300, gray=True, quality=90)
    build_scan(out_dir, rng, gt, "scan_text_gray200.pdf", 2, 11, 200, gray=True, quality=85)
    (out_dir / "ground_truth.json").write_text(json.dumps(gt, ensure_ascii=False, indent=1), encoding="utf-8")
    for p in sorted(out_dir.glob("*.pdf")):
        print(f"{p.name:32s} {p.stat().st_size / 1024:9.1f} KB")


if __name__ == "__main__":
    main()
