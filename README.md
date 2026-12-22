# PDF Manager

Aplikasi desktop Windows untuk mengolah PDF secara lokal, dengan fokus pada **kompresi semaksimal mungkin tanpa merusak keterbacaan**. Hasil harus tetap jelas dibaca manusia dan tetap terbaca OCR, termasuk angka. Setiap hasil kompresi diverifikasi otomatis terhadap file aslinya sebelum disimpan. Kalau verifikasi gagal, kualitas dinaikkan atau bagian itu dibiarkan seperti aslinya.

Selain itu aplikasi ini bisa **membaca** PDF dengan nyaman, **mengedit** PDF, **mengonversi** PDF ↔ Word, dan **mencetak** dengan banyak pilihan tata letak. Aturannya sama: file asli tidak pernah diubah, dan setiap hasil diperiksa sebelum disimpan.

Semua pemrosesan berjalan di komputer Anda. Tidak ada file, statistik, atau telemetri yang dikirim ke internet.

**Unduh:** installer Windows ada di halaman [Releases](../../releases/latest). Panduan singkatnya ada di bagian [Memasang](#memasang).

> **English:** PDF Manager is an offline Windows desktop app for PDFs: verified compression (every result is checked against the original, including OCR of numbers), reading, editing, PDF ↔ Word, printing with layouts, page tools, OCR (Indonesian + English), PDF/A, passwords, stamps and repair. Nothing leaves your computer. Download the installer from [Releases](../../releases/latest). The UI and docs are in Indonesian. License: MIT.

## Fitur

| Kelompok | Fitur |
|---|---|
| Baca | Satu atau dua halaman berdampingan, zoom (lebar/halaman/kustom), putar tampilan, daftar isi, thumbnail, cari teks, salin teks, link. Untuk membaca lama: tema kertas sepia/malam/redup, kecerahan, cahaya hangat, penggaris baca, gulir otomatis, mode fokus, pengingat istirahat mata 20-20-20, posisi terakhir dan penanda halaman per dokumen |
| Edit | Tambah teks, ubah teks yang ada (ukuran/gaya/warna asli dibaca otomatis), gambar & tanda tangan, kotak/elips/garis/panah, coretan bebas, stabilo/garis bawah/coret, centang/silang, tutup putih, catatan. Hasil disimpan sebagai file baru dan diverifikasi (G1–G4: hanya area yang disunting yang berubah) |
| Word ↔ PDF | **Word → PDF** lewat Microsoft Word (atau LibreOffice) yang terpasang, termasuk dokumen berpassword. **PDF → Word** dengan mesin bawaan (tanpa Word; tabel, kolom, gambar, judul, header/footer, OCR untuk scan) atau dengan Word. Kelengkapan teks dan angka diverifikasi |
| Cetak | Pratinjau sama persis dengan hasil cetak; pilih printer, kertas, baki, jenis media; rentang/ganjil/genap/urutan terbalik; 1/2/4/6/9/16 halaman per lembar dengan urutan dan bingkai; buklet; sesuaikan/ukuran asli/kecilkan saja/skala kustom; orientasi, margin; salinan & susun; bolak-balik otomatis atau manual; hitam putih; anotasi; resolusi. "Simpan sebagai PDF" menulis tata letak yang sama sebagai PDF vektor |
| Kompresi | 3 mode: **Aman** (lossless), **Seimbang**, **Maksimal** (MRC untuk scan berwarna); batch banyak file; laporan verifikasi per file (struktur, render, teks, OCR ulang + angka, preservasi link/bookmark/form) |
| Halaman | Gabung (bookmark per file + bookmark asli), Pisah (rentang / tiap N halaman / per halaman / per bookmark / per ukuran), **Atur Halaman** visual (seret untuk urutkan, putar, hapus, duplikat, sisip halaman kosong, simpan sebagian), Putar, Hapus, Ambil halaman |
| Konversi | Gambar → PDF (JPEG tanpa kompresi ulang; A4/F4/Letter/Legal), PDF → PNG/JPG/TIFF, Ekstrak teks, Ekstrak gambar asli |
| OCR & arsip | OCR Bahasa Indonesia + Inggris (lewati/ulang/paksa, deskew, rotasi otomatis), PDF/A-1b/2b/3b tanpa Ghostscript (font yang hanya disebut namanya diganti font bermetrik sama, lalu diverifikasi) |
| Keamanan | Kunci password AES-256, buka password, bersihkan (JavaScript, lampiran, metadata, link, anotasi), edit metadata |
| Stempel | Watermark teks, nomor halaman, header/footer, nomor Bates; font ditanam sebagai subset (+1–2 KB), jadi hasilnya tetap bisa dijadikan PDF/A |
| Alat | Perbaiki PDF rusak, Info & Diagnosa (jenis halaman scan/teks, resolusi gambar, apa yang memakan ukuran, tanda tangan, form) |
| Aplikasi | Antrean & pembatalan, riwayat lokal, tema terang/gelap, folder hasil kustom |

**Jaminan keamanan file:**
- file asli tidak pernah ditimpa;
- hasil ditulis ke file sementara, diverifikasi, lalu dipublikasikan secara atomik dengan nama baru, misalnya `laporan (terkompresi).pdf`;
- PDF bertanda tangan digital ditolak kecuali Anda mengizinkannya;
- password tidak pernah disimpan.

## Hasil uji kompresi

Diukur di Ryzen 7 5800H pada korpus uji sintetis. Rinciannya ada di [docs/BENCHMARK.md](docs/BENCHMARK.md).

| Dokumen | Seimbang | Maksimal | Angka terbaca OCR |
|---|---|---|---|
| Laporan digital 6 hal. (foto + grafik), 5,8 MB | ×44,6 | ×72,5 → 81 KB | 112/112; teks, link, bookmark identik |
| Scan teks berwarna 300 dpi, 4 hal., 6,7 MB | ×30,2 | ×30,2 → 229 KB | 81/81 |
| Scan campuran (stempel, tanda tangan, foto), 3,3 MB | ×11,4 | ×24,9 → 135 KB | 27/27 |
| Scan abu-abu teks 8 pt, 3,1 MB | ×75,7 | ×75,7 → 42 KB | 69/69 |
| Scan abu-abu 200 dpi, 1,1 MB | ×37,0 | ×37,0 → 30 KB | 39/39 |

Pembanding pada scan yang sama:
- OCRmyPDF `-O3`: ×3,8–×7,6, semua angka utuh.
- Ghostscript `/screen`: ×12–×39, tetapi 28–90% angka hilang.

## Memasang

1. Buka halaman [Releases](../../releases/latest), lalu unduh `PDF-Manager-<versi>-setup.exe`.
2. Jalankan installer. Windows mungkin menampilkan "Windows protected your PC" (SmartScreen) karena installer belum bertanda tangan digital. Klik **More info**, lalu **Run anyway**.
3. Buka "PDF Manager" dari menu Start.

Kebutuhan: Windows 10/11 64-bit dan ruang kosong sekitar 600 MB. Tidak perlu hak administrator, Python, atau internet. Panduan lengkap untuk pengguna ada di [installer/CARA-MEMASANG.txt](installer/CARA-MEMASANG.txt). Panduan itu mencakup pemeriksaan keaslian file dengan `SHA256SUMS.txt`, pembaruan, dan cara menghapus aplikasi.

Jika Windows memblokir installer tanpa tombol "Run anyway", berarti Smart App Control aktif. Fitur ini menolak semua aplikasi tanpa tanda tangan digital. Jangan matikan fitur keamanan hanya untuk aplikasi ini.

Masalah atau saran bisa disampaikan lewat [Issues](../../issues).

## Installer

`PDF-Manager-1.1.0-setup.exe` (129,8 MB, terpasang 473 MB, dibangun 22 Desember 2026) memasang aplikasi lengkap untuk satu pengguna Windows. Isinya Python, semua paket, dan engine. Installer belum bertanda tangan digital. Hasil uji dan alasannya ada di [docs/DECISIONS.md](docs/DECISIONS.md) (D10).

Installer ini sudah berisi fitur Baca, Edit, Word ↔ PDF, dan Cetak. Semua 125 tes dijalankan dengan Python dari dalam installer: 124 lolos, 1 dilewati (Ghostscript, sengaja tidak disertakan). Uji GUI pembaca, editor, dan cetak juga lolos (D10). Menjalankan installer ini di atas versi 1.0.0 akan memperbarui aplikasi; pengaturan dan riwayat tetap tersimpan.

Membangun ulang installer (setelah `setup.bat`):

```bat
powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1
```

Skrip ini mengunduh Python 3.14.11 embeddable dan NSIS 3.13 (hash disematkan), lalu memasang paket dari `installer\requirements-lock.txt` dengan `--require-hashes`. Setelah itu skrip memeriksa bahwa setiap DLL yang dibutuhkan ikut di bundle atau merupakan bagian dari Windows, lalu menulis `dist\`. Bila `requirements.txt` berubah, perbarui lock dengan `.venv\Scripts\python installer\lock_requirements.py`.

### Riwayat versi

| Versi | Tanggal | Isi |
|---|---|---|
| 1.1.0 | 22 Desember 2026 | Baca PDF (mode nyaman untuk membaca lama), Edit PDF, PDF → Word (mesin bawaan) dan Word → PDF (lewat Word/LibreOffice), Cetak dengan pratinjau dan tata letak (N per lembar, buklet, bolak-balik, salinan) |
| 1.0.0 | 12 Desember 2026 | Kompresi terverifikasi, alat halaman, konversi gambar, OCR, PDF/A, keamanan, stempel, perbaikan, info |

## Instalasi untuk pengembangan

Kebutuhan: Windows 10/11 64-bit, [Python 3.12+](https://www.python.org/) (diuji dengan 3.14), [7-Zip](https://www.7-zip.org/), dan Microsoft Edge WebView2 (sudah ada di Windows 11).

```bat
setup.bat
```

`setup.bat` menjalankan tiga langkah:
1. membuat `.venv`;
2. memasang paket dari `requirements-dev.txt` (paket aplikasi di `requirements.txt` ditambah alat test);
3. mengunduh engine (qpdf, Tesseract + model `ind`/`eng`, jbig2enc) ke folder `engines\`. Setiap file diverifikasi dengan SHA-256 yang disematkan di `scripts\fetch_engines.ps1`.

Ghostscript (AGPL-3.0) bersifat opsional: `setup.bat -WithGhostscript`. Tanpa Ghostscript semua fitur tetap berjalan. Jika terpasang, Ghostscript hanya dipakai sebagai cadangan: kandidat tambahan di kompresi Maksimal (di korpus uji tidak pernah menang), dan percobaan kedua bila konversi PDF/A gagal. Data PDF/A tanpa Ghostscript ada di [docs/BENCHMARK.md](docs/BENCHMARK.md) bagian 7.

## Menjalankan

- **GUI:** klik dua kali `PDF Manager.vbs`, atau `.venv\Scripts\python -m pdfm`
- **CLI:** `.venv\Scripts\python -m pdfm <operasi> <file> [--parameter nilai]`

```bat
python -m pdfm compress laporan.pdf --mode max
python -m pdfm merge a.pdf b.pdf c.pdf --name gabungan
python -m pdfm split buku.pdf --mode bookmarks
python -m pdfm ocr scan.pdf --lang ind+eng --pdfa true
python -m pdfm info dokumen.pdf
python -m pdfm ops            &rem daftar semua operasi dan parameternya
```

CLI mencetak laporan JSON yang sama dengan laporan di GUI. Kode keluar 0 berarti berhasil.

## Tes

```bat
.venv\Scripts\python -m pytest tests
```

Ada 125 tes. Cakupannya:
- jaminan file tidak ditimpa;
- semua operasi;
- gerbang verifikasi, termasuk bukti bahwa substitusi satu digit tertangkap, aturan dua model OCR, deteksi orientasi halaman, dan gerbang yang sama untuk JBIG2 mode Aman serta kandidat Ghostscript;
- penanaman font: stempel memakai satu font tertanam, lebar teks cocok dengan font yang ditanam, font yang hanya disebut namanya diganti hanya bila metriknya sama, dan PDF/A berhasil tanpa Ghostscript;
- PDF bertanda tangan ditolak;
- isolasi proses pekerja, pembatalan, dan crash karena batas memori;
- pembaca: proses render (halaman, teks, link, cari, password), proses render yang crash diganti, lapisan teks mengikuti rotasi tampilan, ubah teks membaca ukuran/gaya/warna asli (juga di halaman ber-/Rotate);
- editor: setiap jenis suntingan digambar di tempat yang ditunjuk di pembaca, halaman lain tetap identik byte per byte, gerbang G3 menolak perubahan di luar area suntingan, karakter di luar Windows-1252 ditandai, PDF terenkripsi tetap terenkripsi;
- PDF ↔ Word: mesin bawaan (setiap kata tetap ada, tabel tanpa garis, dua kolom, header/footer, OCR scan), model tata letak Word, dekripsi dokumen berpassword (password tidak pernah sampai ke Word), pembatalan menghentikan Word. Tes yang butuh Word dilewati bila Word tidak terpasang;
- cetak: tata letak (N per lembar, buklet, skala, margin printer), rencana salinan dan bolak-balik, pratinjau = hasil cetak (selisih ≤ 1/255), gerbang C2, guard printer. Tes cetak hanya memakai "Microsoft Print to PDF" dan memulihkan printer bawaan Windows sesudahnya.

Tes cetak memicu pesan "Windows fatal exception: code 0x80040155" dari faulthandler pytest. Pesan itu berasal dari driver Microsoft Print to PDF yang menangani eksepsinya sendiri. Untuk keluaran yang bersih, tambahkan `-p no:faulthandler`.

Benchmark kompresi punya lingkungan terpisah (`bench\requirements.txt`). Langkah lengkapnya ada di [docs/BENCHMARK.md](docs/BENCHMARK.md#cara-mengulang).

## Struktur

```
pdfm/           core Python
  compress.py   pipeline kompresi bertingkat + gerbang G1–G5
  render.py     proses render persisten untuk pembaca dan pratinjau cetak
  edit.py       editor: suntingan aditif + gerbang G1–G4
  office.py     Word ↔ PDF (Word/LibreOffice, gerbang teks), word_automation.ps1
  pdf2docx.py   mesin PDF → Word bawaan (pdfminer.six + python-docx, model tata letak Word)
  printing.py   tata letak cetak, printer Windows (winspool/GDI), simpan sebagai PDF
  verify.py     gerbang verifikasi (qpdf --check, render PDFium, teks, OCR ulang, SSIM)
  imaging.py    binarisasi Sauvola, deteksi scan berwarna/foto, MRC, JBIG2, JPEG
  ops.py        operasi lain (gabung, pisah, atur, OCR, PDF/A, keamanan, stempel, ...)
  fontembed.py  penanaman subset font (stempel, font pengganti untuk PDF/A)
  fonts/        font Liberation 2.1.5 (OFL-1.1), tidak diubah, beserta lisensinya
  pdfinfo.py    pre-flight & inventaris gambar (DPI efektif)
  engines.py    menjalankan engine eksternal terisolasi (Job Object, timeout, env minimal)
  worker.py     proses pekerja per job
  jobs.py       antrean job, pembatalan, riwayat
  api.py        registry operasi (dipakai GUI, CLI, tes)
  gui.py        jendela pywebview
  cli.py        antarmuka baris perintah
ui/             antarmuka HTML/CSS/JS (tanpa dependensi eksternal):
                app.js, reader.js (pembaca), editor.js, print.js (dialog cetak)
engines/        binary engine (diunduh oleh scripts/fetch_engines.ps1)
bench/          pembuat korpus uji & benchmark
installer/      skrip NSIS, lock paket berhash, pemeriksa DLL, daftar lisensi, panduan pemasangan
tests/          pytest
docs/           DECISIONS.md (alasan & data), BENCHMARK.md (angka)
reports/        laporan riset awal
```

Data aplikasi (pengaturan, riwayat, log error) disimpan di `%LOCALAPPDATA%\PDF Manager`.

## Mengapa Python, bukan Rust?

Ringkasnya: pekerjaan berat (parsing PDF, kompresi gambar, OCR) tetap dilakukan engine C/C++ yang matang. Ekosistem PDF/OCR pure-Rust per Desember 2026 belum siap produksi. Frontend sudah siap dipindah ke Tauri bila suatu saat diinginkan. Data lengkapnya ada di [docs/DECISIONS.md](docs/DECISIONS.md) (D1).

## Lisensi

Kode PDF Manager dirilis dengan lisensi [MIT](LICENSE).

Komponen pihak ketiga tetap memakai lisensinya masing-masing:
- Daftarnya ada di [docs/DECISIONS.md](docs/DECISIONS.md) (D8).
- Daftar lengkap komponen yang ikut di installer, beserta lisensinya, ditulis ke `THIRD-PARTY-NOTICES.txt` di folder instalasi.
- Font Liberation di `pdfm/fonts/` memakai OFL-1.1.
- Ghostscript (AGPL-3.0) tidak ikut di installer dan hanya diunduh bila Anda memintanya sendiri lewat `setup.bat -WithGhostscript`.
