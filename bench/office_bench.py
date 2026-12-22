"""PDF -> Word and Word -> PDF benchmark: engines compared on a reproducible corpus.

    .venv\\Scripts\\python bench\\office_bench.py <workdir>

Corpus (built here, fixed seeds):
  report.docx   Word report: title, headings, bullets, ruled table, picture, header/footer, 3 pages
  columns.docx  two-column newsletter text (Word section with 2 columns)
  merged.docx   table with merged cells and shaded header row
  complex.docx  Times New Roman, justified 1.5 spacing, paragraph across a page break, PAGE/NUMPAGES
                header, numbered list, super/subscript, borderless table, landscape section + wide table
  fpdf.pdf      fpdf2 document (Helvetica, not embedded), link, photo, 3 pages
  scan.pdf      image-only scan of text (needs OCR)
The .docx files are exported to PDF by Word first (that is also the Word -> PDF measurement).

For every PDF and engine (word, builtin): time, word coverage, missing numbers, structure counts.
"""
from __future__ import annotations

import io
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pdfm import office  # noqa: E402

LINES = [
    "Invoice 818660 tanggal 2024-03-28: 233 unit @ USD 2156.56.",
    "Nomor Faktur INV-2024-54856 sebesar Rp 5.057.900.",
    "Telepon 08675149333 atau (021) 5390453, kode pos 52638.",
    "Laporan ini disusun untuk memberikan gambaran kinerja.",
    "The committee reviewed the quarterly results without objection.",
]
LOREM = ("Pemerintah daerah menetapkan anggaran sebesar Rp 12.450.000.000 untuk program pendidikan tahun 2026. "
         "Sebanyak 1.245 sekolah menerima bantuan, naik 8,5% dibanding tahun sebelumnya. ")


def make_report(path: Path) -> None:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt, RGBColor
    d = Document()
    s = d.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.header.paragraphs[0].text = "PT Contoh Sejahtera - Laporan Internal"
    s.footer.paragraphs[0].text = "Rahasia - hanya untuk internal"
    d.add_heading("Laporan Kinerja Triwulan III 2026", 0)
    p = d.add_paragraph("Laporan ini disusun untuk memberikan gambaran ")
    p.add_run("kinerja keuangan").bold = True
    p.add_run(" dan ")
    p.add_run("operasional").italic = True
    p.add_run(" perusahaan. Nomor Faktur INV-2026-54856 sebesar Rp 5.057.900.")
    d.add_heading("1. Ringkasan", 1)
    for i in range(3):
        d.add_paragraph(f"Poin penting nomor {i + 1}: pendapatan naik {12 + i},5% dibanding periode sebelumnya.",
                        style="List Bullet")
    d.add_heading("2. Tabel Penjualan", 1)
    t = d.add_table(rows=4, cols=3)
    t.style = "Table Grid"
    for r, row in enumerate([("Wilayah", "Unit", "Nilai (Rp)"), ("Jakarta", "1.234", "567.890.000"),
                             ("Bandung", "876", "345.120.500"), ("Surabaya", "1.045", "498.300.250")]):
        for c, val in enumerate(row):
            t.cell(r, c).text = val
    d.add_heading("3. Grafik", 1)
    rng = np.random.default_rng(3)
    img = Image.fromarray((rng.random((300, 500, 3)) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(4))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    d.add_picture(buf, width=Cm(12))
    d.add_paragraph("Gambar 1. Distribusi penjualan per wilayah.").alignment = WD_ALIGN_PARAGRAPH.CENTER
    d.add_heading("4. Penutup", 1)
    d.add_paragraph("Komite meninjau hasil triwulanan tanpa keberatan. Telepon 08675149333 atau (021) 5390453. " * 6)
    r = d.add_paragraph().add_run("Teks berwarna merah untuk uji warna.")
    r.font.color.rgb = RGBColor(0xC0, 0x10, 0x10)
    r.font.size = Pt(12)
    d.add_page_break()
    d.add_heading("Lampiran", 1)
    for i in range(25):
        d.add_paragraph(f"Baris lampiran {i + 1}: kode barang BRG-{1000 + i}, jumlah {i * 7} unit.")
    d.save(path)


def make_columns(path: Path) -> None:
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    d = Document()
    d.add_heading("Buletin Desa Sukamaju", 0)
    sect = d.sections[0]
    cols = OxmlElement("w:cols")
    cols.set(qn("w:num"), "2")
    cols.set(qn("w:space"), "425")
    sect._sectPr.append(cols)
    for k in range(10):
        d.add_heading(f"Berita {k + 1}", 2)
        d.add_paragraph((LOREM * 2).replace("2026", str(2016 + k)))
    d.save(path)


def make_complex(path: Path) -> None:
    """Harder layout: Times New Roman, justified 1.5-spaced text, paragraph across a page break,
    "Halaman X dari Y" header fields, numbered list, super/subscript, mixed styles, borderless
    table, landscape section with a wide ruled table."""
    from docx import Document
    from docx.enum.section import WD_ORIENT, WD_SECTION
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor
    d = Document()
    st = d.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(12)
    st.element.get_or_add_rPr().find(qn("w:rFonts")).set(qn("w:eastAsia"), "Times New Roman")
    sec = d.sections[0]
    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    def field(p, instr):
        for kind, text in (("begin", None), (None, instr), ("end", None)):
            r = p.add_run()
            if kind:
                fc = OxmlElement("w:fldChar")
                fc.set(qn("w:fldCharType"), kind)
                r._element.append(fc)
            else:
                it = OxmlElement("w:instrText")
                it.set(qn("xml:space"), "preserve")
                it.text = f" {text} "
                r._element.append(it)
    hp.add_run("Halaman ")
    field(hp, "PAGE")
    hp.add_run(" dari ")
    field(hp, "NUMPAGES")
    sec.footer.paragraphs[0].text = "Dinas Pendidikan - Dokumen Uji"
    d.add_heading("Laporan Evaluasi Program 2026", 1)
    for k in range(5):
        p = d.add_paragraph(LOREM * 3)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.line_spacing = 1.5
    p = d.add_paragraph("Luas lahan 250 m")
    p.add_run("2").font.superscript = True
    p.add_run(", kadar H")
    p.add_run("2").font.subscript = True
    p.add_run("O 98%, ")
    r = p.add_run("teks tebal")
    r.bold = True
    p.add_run(", ")
    r = p.add_run("miring")
    r.italic = True
    p.add_run(" dan ")
    r = p.add_run("biru.")
    r.font.color.rgb = RGBColor(0x1F, 0x4E, 0x99)
    for item in ("Pengumpulan data lapangan", "Analisis anggaran Rp 4.500.000", "Penyusunan rekomendasi"):
        d.add_paragraph(item, style="List Number")
    t = d.add_table(rows=4, cols=3)               # no style: borderless
    for r_i, row in enumerate([("Kegiatan", "Volume", "Biaya"), ("Pelatihan guru", "120 orang", "Rp 360.000.000"),
                               ("Renovasi kelas", "35 ruang", "Rp 1.750.000.000"), ("Buku ajar", "8.400 eks", "Rp 420.000.000")]):
        for c_i, v in enumerate(row):
            t.cell(r_i, c_i).text = v
    cap = d.add_paragraph("Tabel 1. Rincian kegiatan (tanpa garis).")
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    land = d.add_section(WD_SECTION.NEW_PAGE)
    land.orientation = WD_ORIENT.LANDSCAPE
    land.page_width, land.page_height = sec.page_height, sec.page_width
    d.add_heading("Lampiran: Rekap per Kecamatan", 2)
    wt = d.add_table(rows=6, cols=6)
    wt.style = "Table Grid"
    heads = ["Kecamatan", "Sekolah", "Siswa", "Guru", "Anggaran", "Realisasi"]
    for c_i, h in enumerate(heads):
        wt.cell(0, c_i).text = h
    for r_i in range(1, 6):
        vals = [f"Kecamatan {r_i}", str(10 + r_i * 3), f"{1200 + r_i * 157:,}".replace(",", "."), str(80 + r_i * 9),
                f"Rp {r_i * 312_500_000:,}".replace(",", "."), f"{90 - r_i * 1.5:.1f}%".replace(".", ",")]
        for c_i, v in enumerate(vals):
            wt.cell(r_i, c_i).text = v
    d.save(path)


def make_merged(path: Path) -> None:
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    d = Document()
    d.add_heading("Rekap Anggaran per Bidang", 1)
    t = d.add_table(rows=6, cols=4)
    t.style = "Table Grid"
    t.cell(0, 0).merge(t.cell(0, 3)).text = "Rekap Anggaran 2026 (dalam ribu rupiah)"
    for c, h in enumerate(["Bidang", "Pagu", "Realisasi", "Sisa"]):
        t.cell(1, c).text = h
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:fill"), "D9E2F3")
        t.cell(1, c)._tc.get_or_add_tcPr().append(shd)
    rows = [("Pendidikan", "12.450.000", "11.032.500", "1.417.500"), ("Kesehatan", "8.300.250", "7.950.000", "350.250"),
            ("Infrastruktur", "15.000.000", "9.875.125", "5.124.875")]
    for r, row in enumerate(rows, start=2):
        for c, v in enumerate(row):
            t.cell(r, c).text = v
    t.cell(5, 0).merge(t.cell(5, 1)).text = "Total realisasi"
    t.cell(5, 2).text = "28.857.625"
    t.cell(5, 3).text = "6.892.625"
    d.add_paragraph("Catatan: angka sementara per 30 November 2026.")
    d.save(path)


def make_fpdf(path: Path) -> None:
    from fpdf import FPDF
    doc = FPDF(format="A4")
    rng = np.random.default_rng(3)
    photo = Image.fromarray((rng.random((900, 1400, 3)) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(3))
    for i in range(3):
        doc.add_page()
        doc.set_font("helvetica", "B", size=16)
        doc.cell(0, 10, f"Bagian {i + 1}", new_x="LMARGIN", new_y="NEXT")
        doc.set_font("helvetica", size=12)
        for ln in LINES:
            doc.cell(0, 8, ln, new_x="LMARGIN", new_y="NEXT")
        doc.multi_cell(0, 6, LOREM * 3, new_x="LMARGIN", new_y="NEXT")
        doc.cell(0, 8, "https://example.org/uji", link="https://example.org/uji", new_x="LMARGIN", new_y="NEXT")
        if i == 1:
            doc.image(photo, x=20, y=150, w=170)
    doc.output(str(path))


def make_scan(path: Path) -> None:
    import pikepdf
    dpi = 300
    w, h = int(8.27 * dpi), int(11.69 * dpi)
    img = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", int(11 / 72 * dpi))
    big = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", int(16 / 72 * dpi))
    d.text((dpi, int(1.0 * dpi)), "Surat Keterangan Nomor 470/123/2026", fill=0, font=big)
    y = int(1.5 * dpi)
    for ln in LINES * 3:
        d.text((dpi, y), ln, fill=20, font=font)
        y += int(0.3 * dpi)
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    pdf = pikepdf.new()
    x = pikepdf.Stream(pdf, buf.getvalue(), Type=pikepdf.Name.XObject, Subtype=pikepdf.Name.Image, Width=w, Height=h,
                       ColorSpace=pikepdf.Name.DeviceGray, BitsPerComponent=8, Filter=pikepdf.Name.DCTDecode)
    page = pdf.add_blank_page(page_size=(w * 72 / dpi, h * 72 / dpi))
    page.obj.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Im0=x))
    page.obj.Contents = pdf.make_stream(f"q {w * 72 / dpi} 0 0 {h * 72 / dpi} 0 0 cm /Im0 Do Q".encode())
    pdf.save(path)


def docx_counts(path: Path) -> dict:
    from docx import Document
    d = Document(str(path))
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8")
        media = len([n for n in z.namelist() if n.startswith("word/media/")])
    return {"paragraphs": len([p for p in d.paragraphs if p.text.strip()]), "tables": len(d.tables),
            "headings": len([p for p in d.paragraphs if p.style.name.startswith(("Heading", "Title"))]),
            "media": media, "textboxes": xml.count("<w:txbxContent"), "sections": len(d.sections)}


def layout_similarity(orig_pdf: Path, docx: Path, work: Path) -> dict:
    """Print the .docx back to PDF with Word and compare page by page with the original PDF:
    mean SSIM of 40 dpi grayscale renders (blurred, so it measures layout, not glyph shapes),
    and the page counts. Same fonts and positions -> close to 1."""
    import pypdfium2 as pdfium
    from PIL import ImageFilter
    from pdfm import imaging
    out_dir = work / "roundtrip"
    out_dir.mkdir(exist_ok=True)
    for old in out_dir.glob(docx.stem + "*.pdf"):
        old.unlink()
    r = office.word_to_pdf(docx, out_dir=out_dir)

    def pages(path):
        doc = pdfium.PdfDocument(str(path))
        try:
            out = []
            for i in range(len(doc)):
                pg = doc[i]
                im = pg.render(scale=40 / 72, grayscale=True).to_pil().convert("L").filter(ImageFilter.GaussianBlur(1.2))
                out.append(np.asarray(im))
                pg.close()
            return out
        finally:
            doc.close()
    a, b = pages(orig_pdf), pages(Path(r["output"]))
    scores = []
    for x, y in zip(a, b):
        h, w = min(x.shape[0], y.shape[0]), min(x.shape[1], y.shape[1])
        scores.append(imaging.ssim(x[:h, :w], y[:h, :w]))
    return {"ssim": round(float(np.mean(scores)), 3) if scores else 0.0, "pages_orig": len(a), "pages_docx": len(b)}


def main() -> int:
    work = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "build" / "office-bench")
    work.mkdir(parents=True, exist_ok=True)
    for name, fn in (("report.docx", make_report), ("columns.docx", make_columns), ("merged.docx", make_merged),
                     ("complex.docx", make_complex),
                     ("fpdf.pdf", make_fpdf), ("scan.pdf", make_scan)):
        if not (work / name).exists():
            fn(work / name)
    results = {"word_to_pdf": [], "pdf_to_word": []}
    have_word = office.word_info() is not None
    pdfs = [work / "fpdf.pdf", work / "scan.pdf"]
    for name in ("report.docx", "columns.docx", "merged.docx", "complex.docx"):
        out_dir = work / "w2p"
        out_dir.mkdir(exist_ok=True)
        if not have_word:
            continue
        for old in out_dir.glob(Path(name).stem + "*.pdf"):
            old.unlink()
        r = office.word_to_pdf(work / name, out_dir=out_dir)
        results["word_to_pdf"].append({"doc": name, "engine": r["engine"], "s": r["duration_s"], "pages": r["pages"],
                                       "coverage": r.get("coverage"), "gates": [(g["name"], g["passed"]) for g in r["gates"]],
                                       "warnings": r["warnings"]})
        pdfs.insert(0, Path(r["output"]))
    for pdf in pdfs:
        for engine in (["word"] if have_word else []) + ["builtin"]:
            out_dir = work / f"p2w-{engine}"
            out_dir.mkdir(exist_ok=True)
            for old in out_dir.glob(pdf.stem + "*.docx"):
                old.unlink()
            t0 = time.perf_counter()
            try:
                r = office.pdf_to_word(pdf, engine=engine, out_dir=out_dir)
            except Exception as e:
                results["pdf_to_word"].append({"doc": pdf.name, "engine": engine, "error": f"{type(e).__name__}: {e}"})
                continue
            g = next(x for x in r["gates"] if x["name"].startswith("G2"))
            results["pdf_to_word"].append({
                "doc": pdf.name, "engine": engine, "s": round(time.perf_counter() - t0, 1),
                "coverage": round(g["data"]["coverage"] * 100, 2), "words": g["data"]["words"],
                "numbers": g["data"]["numbers"], "numbers_missing": g["data"]["numbers_missing"],
                "missing_numbers": g["data"]["missing_numbers"][:6], "missing_words": g["data"]["missing_words"][:6],
                "ocr_pages": r.get("ocr_pages", 0), **docx_counts(Path(r["output"])),
                **(layout_similarity(pdf, Path(r["output"]), work) if have_word else {})})
            print(json.dumps(results["pdf_to_word"][-1], ensure_ascii=False))
    (work / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(results["word_to_pdf"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
