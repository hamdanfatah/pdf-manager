# Benchmark

Semua angka di sini diukur di mesin pengembangan (Ryzen 7 5800H, 16 thread, Windows 11, Desember 2026) dan bisa diulang dengan skrip di `bench/` (lihat bagian terakhir). Bagian 1–7 tentang kompresi, OCR, dan PDF/A; bagian 8–10 tentang konversi Word, pembaca, dan cetak.

## Ringkasan

- Pada 5 dokumen uji, mode **Maksimal** mengecilkan file **×24,9 sampai ×75,7**. Semua 328 angka di korpus tetap terbaca OCR, dinilai terhadap teks asli yang diketahui.
- **Ghostscript `/screen`** memberi file kecil pada scan, tetapi 28–90% angkanya hilang. **OCRmyPDF `-O3`** menjaga semua angka dan **Ghostscript `/ebook`** kehilangan satu angka, tetapi pada scan hasil keduanya 1,7–15 kali lebih besar daripada aplikasi ini.
- **MuPDF `rewrite_images`** merusak scan abu-abu: CER naik dari 0,0003 ke 0,54–0,71, sementara `qpdf --check` tetap "ok". Validator struktur saja tidak cukup.
- **JBIG2 mode simbol** memberi rasio tertinggi (×80–×261) dan kebetulan lolos di korpus ini. Mode itu tetap dilarang karena risiko substitusi glyph (kasus Xerox). Nol kesalahan pada 216 angka tidak membuktikan keamanannya.
- **PDF/A tanpa Ghostscript:** 53/53 sampel berhasil menjadi PDF/A-2b (sebelumnya 21/56), setelah stempel dan font yang hanya disebut namanya ditanam sebagai subset Liberation (bagian 7).
- Gerbang OCR dengan **dua model** menemukan dua halaman yang gerbang satu-model loloskan padahal satu model salah membaca angka. Biayanya: dua dokumen jadi lebih besar (lihat bagian 4).
- **PDF → Word bawaan** 0,5–1,0 s per dokumen (Word 8,3–10,7 s). Kemiripan halaman SSIM 0,978–0,990 (Word 0,877–0,891). Tidak ada kata atau angka yang hilang (bagian 8).
- **Pembaca:** satu halaman teks 1200 px dirender dalam 17 ms dan di-encode JPEG dalam 17–18 ms (bagian 9).
- **Cetak:** spool median 2,4 MB per halaman, dibanding 26 MB untuk bitmap utuh. Hasil cetak sama dengan pratinjau dengan selisih maksimum 1 dari 255 (bagian 10).

## Korpus

Dibuat oleh `bench/make_corpus.py` (seed 20261212). Teks setiap halaman diketahui pasti (ground truth): campuran Bahasa Indonesia dan Inggris dengan banyak angka (nominal, persen, tanggal, nomor).

| File | Isi | Hal. | Ukuran | Token angka |
|---|---|---|---|---|
| `digital_report.pdf` | PDF digital tak teroptimasi: teks 10,5 pt, foto JPEG 2400×1600, grafik PNG, 6 link, 6 bookmark | 6 | 5,8 MB | 112 |
| `scan_text_color300.pdf` | Scan warna 300 dpi (JPEG q90), teks 11 pt | 4 | 6,7 MB | 81 |
| `scan_mixed_color300.pdf` | Scan warna 300 dpi dengan stempel merah, tanda tangan biru, foto kecil | 2 | 3,3 MB | 27 |
| `scan_smalltext_gray300.pdf` | Scan abu-abu 300 dpi, teks kecil 8 pt | 2 | 3,1 MB | 69 |
| `scan_text_gray200.pdf` | Scan abu-abu 200 dpi (JPEG q85) | 2 | 1,1 MB | 39 |

Simulasi scan: kemiringan acak ±0,6°, blur, noise, warna kertas, vignetting.

**Metrik:**
- **Rasio** = ukuran asli ÷ ukuran hasil.
- **Angka utuh** = token ber-digit dari ground truth yang muncul persis di OCR halaman hasil (Tesseract 5.5.3 `tessdata_best`, `ind+eng`, render PDFium 300 dpi). Metrik ini menangkap substitusi digit yang tidak terlihat di CER. Karena dinilai terhadap teks yang benar, file asli pun bisa kurang dari 100%: `scan_text_gray200.pdf` asli hanya 38/39.
- **CER** = jarak edit karakter terhadap ground truth.
- **SSIM** = kemiripan visual render 100 dpi terhadap file asli (1 = identik).

## 1. Hasil aplikasi

Pipeline final dengan gerbang dua model (`bench/run_pipeline.py`, lalu dinilai dengan `bench/eval_pipeline.py`).

| Dokumen | Aman (lossless) | Seimbang | Maksimal | Angka utuh (Maks) | Waktu Maks |
|---|---|---|---|---|---|
| digital_report, 5,8 MB | 1.237 KB · ×4,8 | 132 KB · ×44,6 | **81 KB · ×72,5** | 112/112 | 8,5 s |
| scan_text_color300, 6,7 MB | sudah optimal | 229 KB · ×30,2 | **229 KB · ×30,2** | 81/81 | 24,4 s |
| scan_mixed_color300, 3,3 MB | sudah optimal | 293 KB · ×11,4 | **135 KB · ×24,9** | 27/27 | 23,4 s |
| scan_smalltext_gray300, 3,1 MB | sudah optimal | 42 KB · ×75,7 | **42 KB · ×75,7** | 69/69 | 11,4 s |
| scan_text_gray200, 1,1 MB | sudah optimal | 30 KB · ×37,0 | **30 KB · ×37,0** | 39/39 (asli 38/39) | 10,7 s |

- **Waktu** termasuk deteksi orientasi halaman (Tesseract OSD) yang ditambahkan untuk gerbang G4. Ukuran hasil tidak berubah karenanya.
- **"Sudah optimal"** berarti hasil lossless tidak sampai 97% ukuran asli. Aplikasi tidak membuat file baru dalam kasus ini.
- **PDF digital:** teks, 6 link, 6 bookmark, dan judul identik di ketiga mode (gerbang G3 dan G5).
- **`scan_text_gray200`:** OCR hasil kompresi lebih baik daripada file aslinya (39/39 vs 38/39). Binarisasi menghilangkan noise yang membuat `33,79%` salah terbaca.

**Keputusan per halaman, mode Maksimal:**

| Dokumen | Halaman | Tindakan |
|---|---|---|
| digital_report | 2, 5 | foto dan grafik → JPEG 150 dpi q60; teks dan vektor tidak disentuh |
| scan_text_color300 | 1, 3, 4 | binarisasi Sauvola + JBIG2 lossless |
| | 2 | JPEG abu-abu 200 dpi q60 (JBIG2 ditolak gerbang, lihat bagian 4) |
| scan_mixed_color300 | 1 | JPEG warna 150 dpi q50 (MRC ÷4 ditolak: 3 angka persen salah terbaca; MRC ÷3 ditolak: `74,62%`) |
| | 2 | MRC: mask JBIG2 + latar/warna JPEG ÷4 |
| scan_smalltext_gray300 | 1, 2 | binarisasi Sauvola + JBIG2 lossless |
| scan_text_gray200 | 1, 2 | binarisasi Sauvola + JBIG2 lossless |

Halaman berwarna (stempel, tanda tangan, foto) tidak pernah dibinarisasi. Untuk halaman seperti itu, aplikasi memakai MRC atau JPEG warna.

## 2. Perbandingan dengan engine lain

Sel: rasio · angka utuh. `bench/run_bench.py`.

| Dokumen | PDF Manager (Maks) | OCRmyPDF `-O3` | Ghostscript `/ebook` | Ghostscript `/screen` | MuPDF 150 dpi q60 |
|---|---|---|---|---|---|
| digital_report | ×72,5 · 112/112 | ×33,9 · 112/112 | ×66,9 · 112/112 | ×160,3 · 112/112 | ×36,5 · 112/112 |
| scan_text_color300 | **×30,2 · 81/81** | ×6,9 · 81/81 | ×13,3 · 80/81 | ×35,8 · **58/81** | ×3,4 · 81/81 |
| scan_mixed_color300 | **×24,9 · 27/27** | ×7,6 · 27/27 | ×14,9 · 27/27 | ×39,1 · **16/27** | ×3,4 · 27/27 |
| scan_smalltext_gray300 | **×75,7 · 69/69** | ×7,5 · 69/69 | ×14,3 · 69/69 | ×37,9 · **7/69** | ×3,7 · **19/69** |
| scan_text_gray200 | **×37,0 · 39/39** | ×3,8 · 39/39 | ×2,4 · 39/39 | ×12,1 · **25/39** | ×2,6 · **8/39** |

**Catatan:**
- **Ghostscript `/screen` pada PDF digital** memberi ×160 tanpa kehilangan angka, karena gambar di dokumen ini tidak memuat angka yang dinilai. Aplikasi tidak menurunkan foto di bawah 150 dpi, jadi pada dokumen seperti ini `/screen` lebih kecil. Batas 150 dpi adalah pilihan konservatif yang belum diukur dengan gambar bertulisan. Pada scan, preset `/screen` membuang 28–90% angka.
- **MuPDF pada scan abu-abu** (PyMuPDF 2.2 dengan MuPDF 1.28.6, `rewrite_images`): SSIM turun ke 0,75 dan CER naik ke 0,54–0,71, tetapi `qpdf --check` tetap "ok". Inilah alasan gerbang render (G2) dan OCR ulang (G4) wajib, dan alasan PyMuPDF tidak dipakai di aplikasi.
- **Semua hasil di tabel lolos `qpdf --check`.** Struktur yang valid tidak menjamin isi yang terbaca.

## 3. Codec per halaman scan

Data inilah yang menentukan anak tangga kualitas di aplikasi. Sel: rasio · angka utuh.

| Codec | text_color300 | mixed_color300 | smalltext_gray300 | text_gray200 |
|---|---|---|---|---|
| JPEG abu-abu 200 dpi q60 | ×9,9 · 81/81 | ×11,3 · 27/27 | ×10,4 · 69/69 | ×2,6 · 39/39 |
| JPEG abu-abu 150 dpi q50 | ×16,6 · **80/81** | ×19,3 · 27/27 | ×18,2 · 69/69 | ×5,3 · 39/39 |
| JPEG warna 150 dpi q60 | ×13,8 · 81/81 | ×15,5 · 27/27 | ×15,0 · 69/69 | ×4,2 · 39/39 |
| MRC ÷3 (latar q40, warna q50) | ×18,3 · 81/81 | ×19,2 · 27/27 | ×19,7 · 69/69 | ×11,6 · 39/39 |
| MRC ÷4 (latar q30, warna q40) | ×28,9 · 81/81 | ×29,8 · **26/27** | ×30,4 · 69/69 | ×17,1 · 39/39 |
| Binarisasi + JBIG2 lossless | ×81,2 · 81/81 | ×89,9 · 27/27 ¹ | ×80,4 · 69/69 | ×40,2 · 39/39 |
| JBIG2 mode simbol (lossy, **dilarang**) | ×261,3 · 81/81 | ×159,2 · 27/27 ¹ | ×169,5 · 69/69 | ×80,5 · 39/39 |

¹ Warna hilang: stempel, tanda tangan, dan foto menjadi hitam-putih. Aplikasi tidak memakai binarisasi untuk halaman berwarna.

**Pengamatan:**
- Tidak ada satu codec yang aman untuk semua halaman. JPEG 150 dpi q50 kehilangan angka di satu dokumen, MRC ÷4 di dokumen lain.
- Karena itu aplikasi mencoba anak tangga terkecil dulu, lalu memverifikasi **per halaman**. Halaman yang gagal saja yang naik kualitas.

## 4. Temuan: gerbang OCR dua model

Versi awal gerbang memakai satu model OCR (`fast`). Model kedua (`best`) hanya dipakai sebagai opini kedua untuk angka yang tampak hilang, dan halaman baru ditolak jika **kedua** model gagal. Penilaian terhadap ground truth menemukan celah pada aturan itu:

| Kasus | Halaman hasil | Model `fast` | Model `best` | Gerbang lama |
|---|---|---|---|---|
| scan_mixed hal. 1, MRC ÷4 | `95,06%` | benar | `95,062.` | lolos |
| scan_text_color300 hal. 2, JBIG2 | `66,52%` | `66,524` | benar | lolos |

Di halaman scan_mixed itu, `30,70%` dan `74,62%` juga dibaca salah oleh salah satu model. Gerbang lama tidak menangkapnya karena tidak ada angka yang salah dibaca oleh kedua model sekaligus.

Pada kasus kedua, glyph `%` hasil binarisasi tampak bersih bagi mata manusia. Meski begitu, salah satu dari dua engine OCR sudah tidak bisa membacanya, padahal pada halaman asli keduanya membaca dengan benar. Tujuan aplikasi adalah hasil yang tetap terbaca OCR, jadi halaman seperti ini dianggap turun kualitas.

**Aturan sekarang** (`verify.compare_dual`). Setiap halaman yang berubah dibaca kedua model:
- Setiap token angka yang dibaca **sama oleh kedua model** pada halaman asli wajib tetap terbaca oleh **masing-masing** model pada hasil.
- Token yang dibaca berbeda oleh kedua model pada halaman asli tidak diwajibkan. Contohnya `67,39%` yang terbaca `67,394` oleh satu model: sumbernya sudah ambigu, jadi bukan kerugian akibat kompresi.

Aturan yang sama berlaku untuk tangga kualitas, untuk JBIG2 di mode Aman, dan untuk kandidat Ghostscript.

**Biaya aturan ini:**

| Dokumen | Gerbang lama | Gerbang dua model |
|---|---|---|
| scan_mixed_color300, Maks | 90,5 KB · ×37,0 · **26/27** | 134,7 KB · ×24,9 · 27/27 |
| scan_text_color300, Seimbang/Maks | 85,2 KB · ×81,1 · 81/81 ² | 229,2 KB · ×30,2 · 81/81 |
| tiga dokumen lain | — | tidak berubah |

² Lolos ground truth (dinilai dengan model `best`), tetapi model `fast` salah membaca `66,52%`.

Waktu bertambah karena halaman yang lolos uji pertama dibaca lagi oleh model `best` (sekitar 2 detik per halaman per sisi). Hasil OCR halaman asli disimpan, jadi ronde berikutnya hanya membaca halaman hasil.

## 5. Model OCR

`bench/ocr_models.py`, 10 halaman scan, 1 thread, `OMP_THREAD_LIMIT=1`.

| Model | CER | Angka utuh | Detik/halaman |
|---|---|---|---|
| `tessdata_fast` | 0,0004 | 214/216 | 0,97 |
| `tessdata_best` | 0,0003 | 215/216 | 2,07 |

Kedua model hampir sama akurat, tetapi salah membaca glyph yang **berbeda**. Inilah yang membuat pemeriksaan dua model menangkap lebih banyak masalah daripada satu model saja.

## 6. Ghostscript sebagai kandidat tambahan (opsional)

Mode Maksimal + "Coba Ghostscript" (`/ebook`, gambar 150 dpi, tanpa downsampling gambar hitam-putih). Hasil Ghostscript melewati gerbang yang sama dan hanya dipakai bila lolos **dan** lebih kecil.

| Dokumen | Hasil Ghostscript | Dipakai? |
|---|---|---|
| digital_report | 90 KB, lolos | tidak; pipeline 81 KB |
| scan_text_color300 | 503 KB, lolos | tidak; pipeline 229 KB |
| scan_mixed_color300 | 220 KB, lolos | tidak; pipeline 135 KB |
| scan_smalltext_gray300 | **ditolak**: `63,56%` hilang | tidak |
| scan_text_gray200 | 1.123 KB, lolos | tidak; tidak mengecil |

Di korpus ini Ghostscript menambah 4–9 detik per dokumen dan tidak pernah menang. Ghostscript tetap opsional karena dokumen nyata bisa berbeda, misalnya PDF dengan font tertanam penuh yang bisa di-subset. Lisensinya AGPL, lihat `DECISIONS.md` D8.

## 7. PDF/A tanpa Ghostscript

`bench/pdfa_sweep.py` mengonversi setiap PDF sampel ke PDF/A-2b dan PDF/A-1b dengan Ghostscript disembunyikan dari aplikasi. File yang gagal dicoba ulang dengan Ghostscript.

**Sampel (53 file):** 5 dokumen korpus, 11 hasil kompresi dari bagian 1, dan 34 keluaran operasi dari `bench/ops_samples.py`: gabung, pisah (5 cara), atur/putar/hapus/ambil/balik halaman, metadata, perbaikan, sanitasi, OCR, watermark, nomor halaman, Bates, gambar → PDF. Ditambah 3 salinan dokumen korpus yang ikut di folder operasi.

| | PDF/A-2b | PDF/A-1b |
|---|---|---|
| Sebelum: stempel memakai Helvetica tak tertanam, tanpa font pengganti ¹ | 21/56 | 21/56 |
| Sebelum, file gagal dicoba ulang dengan Ghostscript | 29/35 terselamatkan | 28/35 terselamatkan |
| **Sekarang, tanpa Ghostscript** | **53/53** | **52/53** |
| Sekarang, file gagal dicoba ulang dengan Ghostscript | — | 0/1 |

¹ Diukur dengan kode lama pada sampel yang dibuat kode lama (56 file, satu keluaran lebih banyak). Semua 35 kegagalan berasal dari `digital_report.pdf`, yang memakai Helvetica tanpa menanamnya. Semua sampel turunan scan lolos. Enam file yang tetap gagal dengan Ghostscript ditolak gerbang G2: ukuran atau rotasi halaman berubah pada halaman yang pernah diputar.

**Satu-satunya kegagalan sekarang** adalah watermark semi-transparan ke PDF/A-1b. PDF/A-1 melarang transparansi (ISO 19005-1 6.4), jadi kegagalan ini benar. Aplikasi menyarankan PDF/A-2 atau PDF/A-3. Ghostscript juga gagal di sini: teks hasilnya tidak cocok dengan teks asli di semua halaman (kemiripan 0), jadi ditolak gerbang G3.

**Biaya penanaman font:**
- Stempel: subset Liberation Sans menambah 1,1–2,1 KB per file (watermark "RAHASIA": 6 glyph, 1,1 KB; "Halaman i dari 120": 20 glyph, 2,1 KB; Bates 1,8 KB).
- Font pengganti di `digital_report.pdf`: 16,9 KB sebelum kompresi stream. Teks hasil identik (G3), SSIM render 0,991–0,996 terhadap halaman asli, dan kedua model OCR membaca semua angka yang sama.

Ringkasnya, Ghostscript tidak diperlukan untuk PDF/A di sampel ini. Ghostscript tetap berguna sebagai cadangan untuk PDF yang fontnya tidak tertanam dan tidak punya pengganti bermetrik sama (misalnya Calibri). Seberapa sering dokumen seperti itu muncul belum diukur.

## 8. PDF ↔ Word

Diukur dengan `bench/office_bench.py`, Microsoft Word 16. Korpus dibuat oleh skrip yang sama dengan seed tetap. Alasan dan kalibrasi: DECISIONS D13.

**Word → PDF** (Word lewat COM). Cakupan teks = bagian teks dokumen menurut Word yang ditemukan di PDF hasil.

| Dokumen | Waktu | Halaman | Cakupan teks | Gerbang G1–G3 |
|---|---|---|---|---|
| report.docx | 31,4 s (termasuk Word pertama kali dijalankan) | 3 | 100% | lolos |
| columns.docx | 8,5 s | 2 | 100% | lolos |
| merged.docx | 8,2 s | 1 | 100% | lolos |

**PDF → Word.** SSIM = kemiripan halaman PDF asli dengan .docx hasil yang diekspor ulang ke PDF oleh Word.

| PDF | Mesin | Waktu | Kata ditemukan | Angka hilang | SSIM | Halaman asli → .docx |
|---|---|---|---|---|---|---|
| merged | Word | 8,4 s | 100% | 0 dari 14 | 0,889 | 1 → 1 |
| | **bawaan** | **0,5 s** | 100% | 0 | **0,984** | 1 → 1 |
| columns | Word | 8,3 s | 100% | 0 dari 90 | 0,891 | 2 → 2 |
| | **bawaan** | **0,6 s** | 100% | 0 | **0,978** | 2 → 2 |
| report | Word | 8,5 s | 100% | 0 dari 113 | 0,883 | 3 → 3 |
| | **bawaan** | **0,6 s** | 100% | 0 | **0,988** | 3 → 3 |
| fpdf | Word | 10,7 s | 100% | 0 dari 69 | 0,877 | 3 → 3 |
| | **bawaan** | **1,0 s** | 100% | 0 | **0,990** | 3 → 3 |
| scan (OCR) | Word | 17,0 s | 97,1% (hilang: "guarterly", "nomor") | 0 dari 31 | 0,821 | 1 → 1 |
| | **bawaan** | **8,2 s** | 100% | 0 | **0,915** | 1 → 1 |

**Posisi baris** (mesin bawaan, .docx diekspor ulang ke PDF oleh Word). Dihitung dari selisih vertikal setiap baris yang teksnya unik di halaman. Angka sebelum dan sesudah model tata letak:

| Dokumen | Sebelum: median / p90 / maks | Sesudah: median / p90 / maks | Baris cocok sesudah |
|---|---|---|---|
| report | 1,20 / 35,5 / 41,8 pt | 0,24 / 0,96 / 1,20 pt | 59/59 |
| columns | 114 / 143 / 401 pt (3 halaman, seharusnya 2) | 0,24 / 0,48 / 2,4 pt | 32/32 |
| merged | 0,48 / 0,48 / 2,9 pt | 0,48 / 0,72 / 0,72 pt | 20/20 |
| fpdf | 2,59 / 8,55 / 8,55 pt | 0,25 / 0,37 / 0,49 pt | 21/21 |
| complex | – | 0,24 / 0,24 / 24,5 pt (kepala halaman lanskap) | 41/45 |

## 9. Pembaca

Alasan: DECISIONS D14.

**Render dan encode satu halaman** (PDFium, proses render yang sudah berjalan):

| Halaman | Render 1200 px | Render 2000 px | JPEG | PNG | WebP lossless |
|---|---|---|---|---|---|
| Teks | 17 ms | 40 ms | 17–18 ms, 593–632 KB | 65–69 ms, 730 KB | 86–104 ms |
| Scan | 59–75 ms | 91 ms | 15 ms, 133 KB | 106–113 ms, 1,7 MB | 273 ms |

JPEG yang dipakai adalah q92 tanpa subsampling chroma: PSNR 44,2 dB dan SSIM 0,9975 terhadap render lossless.

**Bridge pywebview** (round-trip JS → Python → JS):

| Muatan | Waktu |
|---|---|
| 100 KB | 4,6 ms |
| 300 KB | 10,7 ms |
| 800 KB | 25,6 ms |
| 1,6 MB | 55,3 ms |

Selama transfer 800 KB berulang, waktu frame halaman p95 = 17,5 ms (maks 26,3 ms). Untuk 1,6 MB: p95 26,3 ms (maks 36,3 ms).

## 10. Cetak

Alasan: DECISIONS D15. Semua cetakan uji dikirim ke **Microsoft Print to PDF**; tidak ada yang ke printer kertas.

**Ukuran spool per halaman** (raster 300 dpi, potongan 64 baris, area putih dilewati, potongan tanpa warna 8-bit). Satu halaman A4 utuh = 25–26 MB.

| Halaman | Berwarna | Hitam putih |
|---|---|---|
| hard (transparansi, gradasi, formulir terisi) | 9,04 MB | 4,12 MB |
| report hal. 1 | 5,82 MB | 2,83 MB |
| report hal. 2 | 0,18 MB | 0,10 MB |
| report hal. 3 | 1,41 MB | 1,39 MB |
| complex | 3,36 MB | – |
| scan | 1,28 MB | – |
| columns | 7,11 MB | 4,23 MB |
| fpdf | 1,26 MB | – |

Median 2,4 MB/halaman berwarna dan 2,1 MB hitam putih. Pembanding cetak vektor: 0,08–3 MB pada halaman teks, tetapi **139 MB** pada halaman transparansi/gradasi, dan isian formulir hilang.

**Waktu** (report.pdf ke Microsoft Print to PDF, termasuk menunggu file selesai ditulis dan gerbang C1):
- pekerjaan pertama, keluaran 2 halaman: 7,1 s;
- 4 per lembar: 3,3 s;
- hitam putih: 3,7 s;
- render dan kirim: 0,3–0,5 s per halaman.

**Pratinjau vs hasil.**
- DC memori 300 dpi vs pratinjau, 5 set opsi: selisih maksimum 1 dari 255 (`test_printer_drawing_equals_the_preview`).
- Buklet 6 halaman yang dicetak lewat GUI ke Microsoft Print to PDF vs pratinjaunya: luas area berbeda 0,003 / 0,000 / 0,020 / 0,007% per sisi.

**Gerbang C2 "Simpan sebagai PDF"**: kalibrasi ambang di DECISIONS D15. Tujuh tata letak (1, 2, 4, 6, 9 per lembar, urutan kanan-ke-kiri, buklet) semuanya 0,00%, dengan waktu 0,16–2,1 s. Test otomatis juga memeriksa halaman berotasi dan ber-CropBox.

**Info printer** (`printer_info`): 0,7–2,1 s per query.

## Cara mengulang

```bat
:: lingkungan benchmark terpisah (PyMuPDF AGPL hanya dipakai di sini)
python -m venv bench\.venv
bench\.venv\Scripts\pip install -r bench\requirements.txt

bench\.venv\Scripts\python -I bench\make_corpus.py C:\bench\corpus
bench\.venv\Scripts\python -I bench\run_bench.py C:\bench\corpus C:\bench\work
bench\.venv\Scripts\python -I bench\ocr_models.py C:\bench\corpus

:: pipeline aplikasi (venv aplikasi), lalu dinilai terhadap ground truth
xcopy C:\bench\corpus\*.pdf C:\bench\pipeline\
.venv\Scripts\python -X utf8 bench\run_pipeline.py C:\bench\pipeline
bench\.venv\Scripts\python -I bench\eval_pipeline.py C:\bench\corpus C:\bench\pipeline

:: PDF/A tanpa Ghostscript (bagian 7): keluaran semua operasi, lalu konversi
.venv\Scripts\python -X utf8 bench\ops_samples.py C:\bench\corpus C:\bench\ops
.venv\Scripts\python -X utf8 bench\pdfa_sweep.py C:\bench\pipeline C:\bench\ops

:: PDF <-> Word (bagian 8): butuh Microsoft Word; korpus dibuat oleh skrip ini
.venv\Scripts\python -X utf8 bench\office_bench.py C:\bench\office

:: Pratinjau cetak = hasil cetak, gerbang C2, guard printer (bagian 10)
.venv\Scripts\python -m pytest tests\test_print.py -p no:faulthandler
```

Angka pembaca (bagian 9), ukuran spool, dan kalibrasi C2 (bagian 10) diukur dengan skrip eksperimen yang tidak disertakan di `bench/`. Yang dijaga terus oleh test: kesamaan pratinjau dan hasil cetak, gerbang C2 menolak tata letak yang salah, dan guard printer.

## Batasan

- **Korpus sintetis**, 16 halaman. Tulisan tangan, tabel berhuruf sangat kecil, dokumen tua, dan aksara non-Latin tidak terwakili. Uji dengan dokumen Anda sendiri sebelum mengandalkan mode Maksimal untuk arsip penting. Laporan setiap job menampilkan keputusan dan hasil gerbang per halaman.
- **Keterbacaan diukur dengan Tesseract.** Engine OCR lain (misalnya Adobe atau ABBYY) bisa berbeda. Aturan dua model mengurangi ketergantungan pada keanehan satu model, tetapi tidak menghilangkannya.
- **Waktu** diukur dengan 8 proses OCR paralel. Di mesin dengan lebih sedikit core, kompresi scan lebih lambat.
