"""PDF <-> Word: built-in converter (always), Microsoft Word engine (when Word is installed)."""
import hashlib
import subprocess
import threading
import time
from pathlib import Path

import pytest

from pdfm import api, engines, office, pdf2docx
from pdfm.pdf2docx import Line, PageData, Para, Style

HAVE_WORD = office.word_info() is not None
needs_word = pytest.mark.skipif(not HAVE_WORD, reason="Microsoft Word tidak terpasang")


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def line(text, x0, y0, size=11.0, order=0, width=None):
    st = Style("Arial", size, False, False, None)
    w = width if width is not None else 0.5 * size * len(text)
    step = w / max(1, len(text))
    pieces = [(ch, st, x0 + (k + 0.5) * step, y0 + size / 2, step) for k, ch in enumerate(text)]
    return Line(x0, y0, x0 + w, y0 + size, pieces, size, False, order)


# ----------------------------------------------------------------------------- built-in converter
def test_builtin_pdf_to_word_keeps_every_word(digital_pdf, out_dir):
    before = sha(digital_pdf)
    r = office.pdf_to_word(digital_pdf, engine="builtin", out_dir=out_dir)
    assert r["status"] == "ok"
    assert all(g["passed"] for g in r["gates"]), r["gates"]
    assert r["coverage"] == 1.0
    out = Path(r["output"])
    assert out.suffix == ".docx" and out.parent == out_dir
    assert sha(digital_pdf) == before                      # the original is never touched
    from docx import Document
    d = Document(str(out))
    text = "\n".join(p.text for p in d.paragraphs)
    assert "INV-2024-54856" in text and "08675149333" in text
    assert r["layout"]["paragraphs"] > 0 and r["layout"]["pages"] == 3
    # one Word section per page size, header/footer distance positive
    assert all(s.header_distance.pt > 0 for s in d.sections)


def test_builtin_does_not_overwrite_previous_result(digital_pdf, out_dir):
    a = office.pdf_to_word(digital_pdf, engine="builtin", out_dir=out_dir)["output"]
    b = office.pdf_to_word(digital_pdf, engine="builtin", out_dir=out_dir)["output"]
    assert a != b and Path(a).is_file() and Path(b).is_file()


def test_builtin_ocrs_scans(scan_pdf, out_dir):
    r = office.pdf_to_word(scan_pdf, engine="builtin", out_dir=out_dir)
    assert r["ocr_pages"] == 2
    assert all(g["passed"] for g in r["gates"]), r["gates"]
    from docx import Document
    text = " ".join(p.text for p in Document(r["output"]).paragraphs)
    assert "08675149333" in text


def test_auto_engine_is_builtin_for_pdf_to_word():
    assert office._choose("auto", "to_word") == "builtin"


def test_encrypted_pdf_asks_for_password(encrypted_pdf, out_dir):
    with pytest.raises(Exception) as ei:
        office.pdf_to_word(encrypted_pdf, engine="builtin", out_dir=out_dir)
    assert api.classify_error(ei.value)[0] == "password"


def test_merge_rows_makes_one_tabbed_line():
    a, b, c = line("Kegiatan", 90, 500, order=0), line("Volume", 234, 500.2, order=4), line("Biaya", 378, 499.9, order=8)
    other = line("Paragraf lain di bawahnya", 90, 470, order=1)
    out = pdf2docx.merge_rows([a, b, c, other])
    row = next(ln for ln in out if ln.tabs)
    assert row.text == "Kegiatan\tVolume\tBiaya"
    assert row.tabs == [234, 378]
    assert any(ln.text == "Paragraf lain di bawahnya" and not ln.tabs for ln in out)


def test_merge_rows_never_crosses_the_column_gutter():
    left, right = line("akhir kolom kiri", 72, 300, width=200), line("awal kolom kanan", 320, 300, width=200)
    out = pdf2docx.merge_rows([left, right], gutter=306)
    assert len(out) == 2 and not any(ln.tabs for ln in out)


def test_two_column_page_becomes_two_column_region():
    pd = PageData(0, 612, 792)
    for k in range(12):
        pd.lines.append(line(f"kiri baris nomor {k:02d} teks", 72, 700 - 14 * k, order=k, width=220))
        pd.lines.append(line(f"kanan baris nomor {k:02d} teks", 320, 700 - 14 * k, order=100 + k, width=220))
    assert pdf2docx.is_multicolumn(pd)
    geom = pdf2docx.column_geometry(pd)
    assert geom is not None and 292 <= geom[0] < geom[1] <= 320
    paras = pdf2docx.group_paragraphs(pd, 11, 1.27, None, gutter=(geom[0] + geom[1]) / 2)
    regions = pdf2docx.page_regions(pd, paras, 72, 540, geom)
    assert len(regions) == 1 and len(regions[0].cols) == 2
    left_text = " ".join(ln.text for b in regions[0].blocks[0] for ln in b.lines)
    right_text = " ".join(ln.text for b in regions[0].blocks[1] for ln in b.lines)
    assert "kiri" in left_text and "kanan" not in left_text
    assert "kanan" in right_text and "kiri" not in right_text


def test_borderless_table_page_is_not_two_columns():
    pd = PageData(0, 612, 792)
    for k in range(10):                      # short cells left and right of the centre
        pd.lines.append(line(f"Item {k}", 90, 700 - 20 * k, order=k))
        pd.lines.append(line(f"Rp {k}.000", 400, 700 - 20 * k, order=50 + k))
    assert not pdf2docx.is_multicolumn(pd)


def test_header_found_on_pages_of_other_size():
    pages = []
    for i, (w, h) in enumerate([(612, 792), (612, 792), (792, 612)]):
        pd = PageData(i, w, h)
        pd.lines.append(line(f"Halaman {i + 1} dari 3", w - 160, h - 50, order=0))
        for k in range(5):
            pd.lines.append(line(f"isi halaman {i} baris {k}", 72, h - 120 - 15 * k, order=k + 1, width=300))
        pages.append(pd)
    hf = pdf2docx.find_headers_footers(pages)
    assert len(hf["header"]) == 1
    assert all(not any(ln.text.startswith("Halaman") for ln in pd.lines) for pd in pages)
    assert hf["header"][0]["fields"] == {0: "PAGE", 1: "NUMPAGES"}


def test_word_text_offset_model_matches_calibration():
    # measured with Word 16 (calibration in docs/DECISIONS.md D13)
    for font, size, pitch, measured in [("Arial", 16, 25.6, 1.62), ("Arial", 11, 24.2, 2.35),
                                        ("Times New Roman", 11, 17.6, 1.05), ("Cambria", 16, 35.2, 3.37),
                                        ("Calibri", 16, 35.2, 2.92)]:
        assert abs(pdf2docx.word_offset(pitch, size, font) - measured) <= 0.15, (font, size, pitch)


def test_symbol_bullet_written_in_text_font(tmp_path):
    from docx import Document
    d = Document()
    p = d.add_paragraph()
    sym = Style("Symbol", 11, False, False, None)
    body = Style("Cambria", 11, False, False, None)
    pdf2docx._emit_pieces(p, [("\u2022", sym, 0, 0, 3), (" ", None, None, None, 0.0), ("Poin", body, 0, 0, 3)], "Cambria")
    bullet = next(r for r in p.runs if "\u2022" in r.text)
    assert bullet.font.name == "Cambria"
    assert p.text == "\u2022 Poin"


# ----------------------------------------------------------------------------- protected Word documents
SECRET = "Surat rahasia nomor 4471/XII/2026 senilai Rp 12.450.000"


def _encrypted_docx(path: Path, password: str) -> Path:
    import io
    from docx import Document
    from msoffcrypto.format.ooxml import OOXMLFile
    d = Document()
    d.add_paragraph(SECRET)
    buf = io.BytesIO()
    d.save(buf)
    buf.seek(0)
    with open(path, "wb") as f:
        OOXMLFile(buf).encrypt(password, f)
    return path


def test_decrypt_office_plain_and_protected(tmp_path):
    from docx import Document
    plain = tmp_path / "biasa.docx"
    Document().save(plain)
    assert office._decrypt_office(plain, tmp_path / "a.docx", None) == "plain"
    assert sha(tmp_path / "a.docx") == sha(plain)
    rtf = tmp_path / "x.rtf"
    rtf.write_bytes(b"{\\rtf1\\ansi Halo}")
    assert office._decrypt_office(rtf, tmp_path / "b.rtf", None) == "plain"
    locked = _encrypted_docx(tmp_path / "terkunci.docx", "rahasia123")
    for pw in (None, "", "salah"):
        t0 = time.monotonic()
        with pytest.raises(office.PasswordRequired) as ei:
            office._decrypt_office(locked, tmp_path / "c.docx", pw)
        assert time.monotonic() - t0 < 5                     # no Word started to find this out
        assert api.classify_error(ei.value)[0] == "password"
    assert office._decrypt_office(locked, tmp_path / "d.docx", "rahasia123") == "decrypted"
    assert Document(str(tmp_path / "d.docx")).paragraphs[0].text == SECRET


def test_password_never_reaches_the_converter(tmp_path, out_dir, monkeypatch):
    seen = {}

    def fake_run_word(request, **kw):
        seen.update(request)
        from docx import Document
        assert Document(request["input"]).paragraphs[0].text == SECRET      # Word gets a plain file
        raise office.OfficeError("berhenti di sini")
    monkeypatch.setattr(office, "run_word", fake_run_word)
    monkeypatch.setattr(office, "word_info", lambda: {"version": "16.0"})
    locked = _encrypted_docx(tmp_path / "terkunci.docx", "rahasia123")
    with pytest.raises(office.OfficeError, match="berhenti di sini"):
        office.word_to_pdf(locked, engine="word", out_dir=out_dir, password="rahasia123")
    assert seen["password"] is None
    assert not Path(seen["input"]).exists()          # the decrypted copy is gone, also after a failure


# ----------------------------------------------------------------------------- Microsoft Word
def _word_docx(path: Path, password: str | None = None) -> Path:
    """A .docx written by Word itself (for a password: Word's own encryption, as users make it)."""
    before = office.com_word_pids()
    pw = password.replace("'", "''") if password else ""
    target = str(path).replace("'", "''")
    save = f"$d.SaveAs2('{target}', 16, $false, '{pw}')" if password else f"$d.SaveAs2('{target}', 16)"
    script = ("$w = New-Object -ComObject Word.Application; $w.Visible = $false; $w.DisplayAlerts = 0; "
              "try { $d = $w.Documents.Add(); "
              "$d.Content.Text = 'Surat rahasia nomor 4471/XII/2026 senilai Rp 12.450.000'; "
              f"{save}; $d.Close([ref]0) }} finally {{ $w.Quit([ref]0) }}")
    try:
        subprocess.run([office._powershell(), "-NoProfile", "-NonInteractive", "-Command", script],
                       check=True, capture_output=True, timeout=120, creationflags=office.CREATE_NO_WINDOW)
    finally:
        mine = office.com_word_pids() - before
        end = time.monotonic() + 15
        while any(office._alive(p) for p in mine) and time.monotonic() < end:
            time.sleep(0.25)
        office._kill([p for p in mine if office._alive(p)])
    assert path.is_file()
    return path


def _no_new_word(before: set, wait: float = 15.0) -> bool:
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if not (office.com_word_pids() - before):
            return True
        time.sleep(0.5)
    return False


@needs_word
def test_word_to_pdf_verified_and_cleans_up(tmp_path, out_dir):
    from docx import Document
    src = tmp_path / "surat.docx"
    d = Document()
    d.add_heading("Surat Keputusan 12/2026", 1)
    d.add_paragraph("Anggaran Rp 12.450.000.000 untuk 1.245 sekolah, naik 8,5%.")
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text, t.cell(1, 1).text = "Nomor INV-2026-54856", "Telepon 08675149333"
    d.save(src)
    before_src, before_word = sha(src), office.com_word_pids()
    r = office.word_to_pdf(src, out_dir=out_dir)
    assert r["status"] == "ok" and r["pages"] == 1
    assert all(g["passed"] for g in r["gates"]), r["gates"]
    assert r["coverage"] == 1.0
    assert sha(src) == before_src
    assert _no_new_word(before_word), "Word milik konversi masih berjalan"


@needs_word
def test_word_password_is_asked_then_accepted(tmp_path, out_dir):
    src = _word_docx(tmp_path / "terkunci.docx", password="rahasia123")
    before = office.com_word_pids()
    for pw in (None, "salah"):
        t0 = time.monotonic()
        with pytest.raises(office.PasswordRequired) as ei:
            office.word_to_pdf(src, out_dir=out_dir, password=pw)
        assert api.classify_error(ei.value)[0] == "password"
        assert time.monotonic() - t0 < 5 and office.com_word_pids() == before     # answered without Word
    r = office.word_to_pdf(src, out_dir=out_dir, password="rahasia123")
    assert r["status"] == "ok" and all(g["passed"] for g in r["gates"])
    assert r["decrypted"] and r["coverage"] == 1.0
    # Word never opened the encrypted file, so it exits like after any plain document
    assert _no_new_word(before), "Word tertinggal setelah dokumen berpassword"


@needs_word
def test_word_cancel_stops_word(tmp_path, out_dir):
    src = _word_docx(tmp_path / "biasa.docx")
    before = office.com_word_pids()
    cancel = threading.Event()
    threading.Timer(1.5, cancel.set).start()
    t0 = time.monotonic()
    with pytest.raises(engines.Cancelled):
        office.word_to_pdf(src, out_dir=out_dir, cancel=cancel)
    assert time.monotonic() - t0 < 10
    assert _no_new_word(before), "Word tertinggal setelah dibatalkan"
    assert not list(out_dir.glob("*.pdf"))


@needs_word
def test_word_engine_pdf_to_word(digital_pdf, out_dir):
    before = office.com_word_pids()
    r = office.pdf_to_word(digital_pdf, engine="word", out_dir=out_dir)
    assert all(g["passed"] for g in r["gates"]), r["gates"]
    assert _no_new_word(before)


# ----------------------------------------------------------------------------- through the job workers (as the GUI)
@pytest.fixture
def manager():
    from pdfm import jobs
    done, cv = {}, threading.Condition()

    def collect(ev):
        if ev["type"] == "job" and ev["job"]["status"] in ("done", "failed", "cancelled"):
            with cv:
                done[ev["job"]["id"]] = ev["job"]
                cv.notify_all()
    m = jobs.JobManager(collect)

    def wait(jid, timeout=300):
        with cv:
            cv.wait_for(lambda: jid in done, timeout)
        return done[jid]
    m.wait = wait
    yield m
    m.shutdown()


def test_job_pdf_to_word(manager, digital_pdf, out_dir):
    jid = manager.submit("pdf_to_word", {"src": str(digital_pdf), "out_dir": str(out_dir)})
    job = manager.wait(jid)
    assert job["status"] == "done", job
    rep = job["report"]
    assert rep["output"].endswith(".docx") and Path(rep["output"]).is_file()
    assert rep["engine"] == office.ENGINE_LABEL["builtin"]
    assert all(g["passed"] for g in rep["gates"])


def test_job_rejects_unknown_parameter(manager, digital_pdf, out_dir):
    jid = manager.submit("pdf_to_word", {"src": str(digital_pdf), "out_dir": str(out_dir), "halaman": "1-2"})
    job = manager.wait(jid)
    assert job["status"] == "failed" and job["error"]["code"] == "user"


@needs_word
def test_job_word_password_is_redacted(manager, tmp_path, out_dir):
    locked = _encrypted_docx(tmp_path / "terkunci.docx", "rahasia123")
    jid = manager.submit("word_to_pdf", {"src": str(locked), "out_dir": str(out_dir), "password": "salah"})
    job = manager.wait(jid)
    assert job["status"] == "failed" and job["error"]["code"] == "password"
    assert job["params"]["password"] == "***"
    jid = manager.submit("word_to_pdf", {"src": str(locked), "out_dir": str(out_dir), "password": "rahasia123"})
    job = manager.wait(jid)
    assert job["status"] == "done", job
    assert all(g["passed"] for g in job["report"]["gates"])
