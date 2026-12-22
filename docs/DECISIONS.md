# Keputusan arsitektur dan datanya

Dokumen ini mencatat *mengapa* PDF Manager dibangun seperti sekarang. Setiap keputusan merujuk ke data: laporan riset (`reports/Riset PDF manager desktop Windows.md`) atau benchmark lokal (`docs/BENCHMARK.md`, mesin uji Ryzen 7 5800H, Windows 11).

## Ringkasan

```
┌──────────────────────── GUI (pywebview + WebView2) ────────────────────────┐
│ ui/index.html · app.js · reader.js · editor.js · print.js                  │
│ (CSP: tanpa akses jaringan)                                                │
└──────────────▲────────────────────────────────────────────┬────────────────┘
               │ event JSON                                 │ window.pywebview.api
┌──────────────┴────────────────────────────────────────────▼────────────────┐
│ pdfm/gui.py → pdfm/jobs.py (antrean, riwayat, pembatalan)                  │
└──────────────┬────────────────────────────────────────────┬────────────────┘
               │ 1 proses pekerja per job                   │ 1 proses render per
               │ (Job Object: batas memori, kill-on-close)  │ dokumen terbuka (Job
               │                                            │ Object; dimulai ulang
               │                                            │ bila crash)
┌──────────────▼─────────────────────────────────┐ ┌────────▼────────────────┐
│ pdfm/worker.py → pdfm/api.py →                 │ │ pdfm/render.py          │
│   compress · ops · edit · office ·             │ │ halaman, teks, link,    │
│   pdf2docx · printing                          │ │ cari, pratinjau cetak   │
│ pikepdf (libqpdf) · pypdfium2 (PDFium)         │ │ pypdfium2 (PDFium)      │
│ Pillow · OpenCV · fontTools + Liberation       │ │                         │
│ pdfminer.six · python-docx · msoffcrypto       │ │                         │
│ GDI/winspool (printer)                         │ │                         │
└──────────────┬─────────────────────────────────┘ └─────────────────────────┘
               │ setiap engine eksternal: proses + Job Object sendiri, env minimal, timeout
      qpdf · Tesseract · jbig2enc · OCRmyPDF · (opsional) Word, LibreOffice, Ghostscript
```

## D1. Stack: Python + pywebview untuk v1; Rust/Tauri ditunda

**Keputusan.** Core memakai Python 3.14. GUI memakai HTML/CSS/JS di jendela WebView2 (pywebview 6.2). Rust tidak dipakai di v1.

**Data yang menimbang:**
- Riset: belum ada optimizer PDF atau OCR pure-Rust yang siap produksi.
  - lopdf hanya mendukung enkripsi dengan password kosong.
  - hayro read-only dan masih bisa timeout/OOM pada file berbahaya.
  - ocrs masih preview.
  - Pekerjaan berat tetap dilakukan engine C/C++. Nilai Rust di proyek ini hanya pada lapisan orkestrasi.
- Lapisan orkestrasi itu sudah aman-memori di Python. Crash di kode native (PDFium, qpdf, OpenCV) diisolasi per proses pekerja, jadi GUI tidak ikut jatuh (lihat D6). Ini diuji dengan batas memori 120–150 MB: job gagal dengan pesan jelas dan GUI tetap hidup (`tests/test_worker.py`).
- Toolchain Rust di Windows butuh MSVC Build Tools, yang pemasangannya memerlukan hak admin. Mesin pengembangan ini tidak berjalan sebagai admin.
- Laporan riset sendiri menyebut "Tauri dengan sidecar Python (pikepdf + OCRmyPDF)" sebagai jalur tercepat menuju kualitas yang sudah terbukti.

**Jalur migrasi.** Frontend (`ui/`) tidak bergantung pada Python. Ia hanya memanggil `window.pywebview.api.*` dan menerima event JSON. Mengganti cangkang ke Tauri cukup dengan memetakan fungsi-fungsi itu ke `invoke()`, sementara worker Python tetap dipakai sebagai sidecar. Tinjau ulang dalam 12–24 bulan, atau bila crate PDF Rust sudah matang.

## D2. Kompresi: pipeline sendiri yang diverifikasi, bukan Ghostscript/MuPDF sebagai default

**Keputusan.** Engine kompresi default adalah rewriter berbasis pikepdf yang ditulis di proyek ini:
- deduplikasi;
- Flate level 9 dan object stream;
- resampling dan JPEG per gambar dengan "tangga kualitas";
- JBIG2 lossless untuk scan hitam-putih;
- MRC untuk scan berwarna.

Ghostscript hanya opsi tambahan di mode Maksimal. Hasilnya wajib lolos gerbang yang sama dan hanya dipakai jika lebih kecil. Di korpus uji, hasil Ghostscript tidak pernah lebih kecil (`BENCHMARK.md` bagian 6).

**Data benchmark lokal:**

| Temuan | Angka |
|---|---|
| Ghostscript `/screen` merusak keterbacaan scan | token angka utuh tinggal 58/81, 16/27, 7/69, 25/39 |
| Ghostscript `/ebook` dan JPEG 150 dpi q50 | kehilangan 1 angka pada scan berwarna 300 dpi |
| **MuPDF `rewrite_images` merusak scan grayscale secara diam-diam** | CER naik dari 0,0003 ke 0,54–0,71; angka utuh tinggal 3–19 dari 39–69; **`qpdf --check` tetap "ok"** |
| OCRmyPDF `-O3` pada scan | hanya ×3,8–×7,6 |
| JBIG2 lossless (generic) pada scan teks | ×40–×90, CER 0, semua angka utuh |
| MRC (mask JBIG2 penuh + latar JPEG ÷3/÷4) | ×18–×30, SSIM 0,96 |

Temuan MuPDF adalah alasan utama gerbang G2 (render) dan G4 (OCR ulang) wajib. Validator struktur saja tidak cukup mendeteksi kerusakan isi. PyMuPDF tidak dipasang di aplikasi.

## D3. JBIG2 lossy (symbol mode) dilarang

Mode simbol memberi ×160–×261, tetapi bisa mengganti satu glyph dengan glyph lain yang mirip. Ini kasus Xerox, ketika angka 6 berubah menjadi 8 di dokumen nyata, dan OCRmyPDF sudah menghapus mode tersebut. Aplikasi hanya memakai `jbig2 -p` generic (lossless terhadap bitmap hasil binarisasi). Binarisasi tetap dilaporkan sebagai perubahan **lossy** di laporan job.

## D4. Gerbang verifikasi sebelum file dipublikasikan

| Gerbang | Isi | Alasan |
|---|---|---|
| G0 | Pre-flight: tanda tangan, form, XFA, PDF/A, enkripsi | Menolak atau memperingatkan sebelum merusak |
| G1 | `qpdf --check` | Struktur valid |
| G2 | Semua halaman dirender PDFium; ukuran dan rotasi halaman sama | Menangkap file yang "valid" tapi rusak (kasus MuPDF) |
| G3 | Lapisan teks identik (setelah normalisasi NFC/ligatur) | Teks yang bisa dicari tidak boleh berubah |
| G4 | Halaman yang diubah di-OCR ulang dengan **dua model** (`fast` dan `best`). Selisih edit ≤1% (ketat 0,5%) di kedua model, **tidak ada token angka yang hilang** di model mana pun, SSIM ≥0,90/0,85 | Keterbacaan manusia dan OCR |
| G5 | Link, bookmark, form, tag, lampiran, judul tetap ada | Struktur dokumen terjaga |
| G6 | Hasil <97% ukuran asli; kalau tidak, status "sudah optimal" dan tidak ada file baru | Tidak membuat file yang tidak berguna |

Kalau satu halaman gagal G4, hanya gambar di halaman itu yang naik ke anak tangga kualitas berikutnya. Halaman lain tetap kecil. Jika anak tangga habis, gambar itu dibiarkan seperti aslinya.

**Token angka dicek terpisah karena CER saja menipu.** Tes `test_number_gate_catches_digit_substitution` membuktikannya: mengganti satu digit (818660 → 818668) menghasilkan selisih karakter <1%, jadi lolos ambang CER, tetapi tertangkap sebagai angka yang hilang.

**Aturan dua model** (`verify.compare_dual`):
- Setiap token angka yang dibaca **sama oleh kedua model** pada halaman asli wajib tetap terbaca oleh **masing-masing** model pada hasil.
- Token yang dibaca berbeda oleh kedua model pada halaman asli tidak diwajibkan. Contohnya `67,39%` yang terbaca `67,394` oleh satu model: sumbernya sudah ambigu.

Versi awal hanya menolak halaman bila *kedua* model gagal. Penilaian terhadap ground truth membuktikan aturan itu terlalu longgar:
- MRC ÷4 membuat model `best` membaca `95,06%` sebagai `95,062.`;
- JBIG2 membuat model `fast` membaca `66,52%` sebagai `66,524`.

Kedua halaman itu lolos gerbang lama. Aturan baru menolak keduanya. Biayanya: dua dokumen uji turun dari ×37 ke ×25 dan dari ×81 ke ×30 (`BENCHMARK.md` bagian 4). Kami memilih biaya ini karena aplikasi menjanjikan hasil yang tetap terbaca OCR.

Gerbang yang sama (`compress.PageVerifier`) dipakai di semua jalur yang mengubah piksel: tangga kualitas, JBIG2 di mode Aman, kandidat Ghostscript, dan font pengganti pada PDF/A (D9).

**Orientasi halaman dideteksi dulu.** Tesseract OSD membaca orientasi setiap halaman asli. Jika keyakinannya ≥5, render asli dan hasil diputar tegak sebelum di-OCR. Tanpa ini, halaman yang sengaja diputar 180° terbaca sebagai teks acak, sehingga gerbang menolak hasil yang sebenarnya benar. Kasus ini ditemukan pada keluaran operasi Organize. Biayanya 1–3 detik per dokumen.

## D5. OCR: Tesseract 5.5.3, dua model untuk gerbang, `best` untuk hasil

| Model | CER | Angka utuh | Detik/halaman (1 thread) |
|---|---|---|---|
| tessdata_fast | 0,0004 | 214/216 | 0,97 |
| tessdata_best | 0,0003 | 215/216 | 2,07 |

Kedua model hampir sama akurat, tetapi salah membaca glyph yang berbeda (D4). Gerbang menjalankan `fast` lebih dulu karena dua kali lebih cepat. Halaman yang lolos uji pertama dan SSIM dibaca ulang oleh `best`. Hasil OCR halaman asli disimpan selama job, jadi ronde berikutnya hanya membaca halaman hasil. Fitur OCR untuk pengguna memakai `best` secara default.

**Keamanan.** Tesseract 5.5.5 menambal 28 advisory, tetapi build Windows resminya belum ada, sehingga yang dibundel adalah 5.5.3. Mitigasinya:
- setiap pemanggilan Tesseract berjalan di proses terpisah dengan batas memori 2 GB, timeout, `OMP_THREAD_LIMIT=1`, dan environment minimal;
- input Tesseract selalu PNG hasil render PDFium, bukan gambar mentah dari PDF.

## D6. Isolasi dan pembatalan

- **Satu proses pekerja per job** (`pdfm/worker.py`), di dalam Windows Job Object dengan batas memori 60% RAM (2–12 GB) dan *kill-on-close*. Menutup aplikasi atau membatalkan job tidak meninggalkan proses yatim.
- **Pembatalan lewat named event Win32, bukan lewat stdin.** Pada Windows, `ReadFile` yang tertahan di pipe stdin ikut menahan I/O lain di proses yang sama, dan ini terbukti membuat `subprocess.Popen` menggantung. Request job dikirim lalu stdin ditutup. Jika pekerja tidak berhenti dalam 15 detik, `TerminateJobObject` mematikan seluruh pohon proses, termasuk engine. Terukur: pembatalan OCR berhenti dalam 0,3 detik.
- **Setiap engine eksternal** berjalan dalam Job Object sendiri, prioritas below-normal, `CREATE_NO_WINDOW`, folder temp privat, dan PATH minimal.
- **GUI tanpa jaringan.** Halaman disuntikkan sebagai string, bukan dari server lokal atau `file://`. Content-Security-Policy `default-src 'none'` memblokir semua request. Dropped file tidak bisa menavigasi WebView.

## D7. Keamanan file pengguna

- File asli dibuka read-only dan tidak pernah ditulis.
- Hasil ditulis ke file sementara tersembunyi di folder tujuan, di-`fsync`, lalu dipublikasikan dengan `os.rename`. Di Windows, `os.rename` menolak menimpa file yang sudah ada, jadi bentrok nama menjadi "nama (2).pdf".
- PDF bertanda tangan digital ditolak secara default untuk semua operasi yang menulis ulang file.
- Password hanya ada di memori proses. Riwayat dan log menyimpan `***` (`api.redact`, diuji).

## D8. Lisensi

| Komponen | Lisensi | Status |
|---|---|---|
| pikepdf / qpdf / libqpdf | MPL-2.0 / Apache-2.0 | dibundel |
| pypdfium2 / PDFium | Apache-2.0 / BSD | dibundel |
| OCRmyPDF | MPL-2.0 | dibundel |
| Tesseract, jbig2enc | Apache-2.0 | dibundel |
| Pillow, NumPy, OpenCV, RapidFuzz, fontTools, pywebview | permisif | dibundel |
| python-docx, msoffcrypto-tool (+ olefile), pdfminer.six (sudah ikut OCRmyPDF) | MIT / BSD | dibundel (PDF↔Word) |
| Microsoft Word, LibreOffice | – | **tidak dibundel**; dipakai bila sudah terpasang di PC pengguna |
| Font Liberation 2.1.5 (Sans, Serif, Mono) | OFL-1.1 | dibundel tanpa diubah di `pdfm/fonts/` bersama `LICENSE`; hanya subset yang ditanam ke dokumen (OFL FAQ 1.12: subset untuk dokumen tidak terkena aturan modifikasi) |
| Ghostscript 10.08.1 | AGPL-3.0 | **opsional** (`fetch_engines.ps1 -WithGhostscript`) |
| PyMuPDF / MuPDF | AGPL-3.0 | **tidak dipakai** (lisensi + bug D2) |
| pngquant | GPL-3.0 | **dihapus**; kuantisasi palet dilakukan lossless lewat Pillow |

Untuk pemakaian pribadi semuanya aman. Jika aplikasi kelak didistribusikan sebagai closed-source, jangan sertakan Ghostscript. Itu sudah bisa dilakukan karena Ghostscript tidak wajib: kompresi tidak pernah memakai hasilnya di korpus uji (`BENCHMARK.md` bagian 6), dan PDF/A berjalan tanpa Ghostscript (D9).

## D9. PDF/A tanpa Ghostscript

Konversi memakai backend internal OCRmyPDF. Validator pikepdf di dalamnya hanya menerima file yang bisa ia pastikan sesuai PDF/A, jadi salinan kerja disiapkan dulu (`ops._pdfa_prepare`):
- **Kunci katalog non-standar dihapus.** Kunci yang tidak ada di ISO 32000-2 Tabel 29 dihapus, misalnya `/Info` di dalam Catalog. Nama kuncinya dicatat di laporan.
- **`/OpenAction` dihapus.** Kunci ini hanya mengatur halaman dan zoom saat file dibuka. PDF/A mengizinkannya, tetapi validator tidak bisa memeriksanya dan menolak file. Penghapusannya dicatat di laporan.
- **Font yang hanya disebut namanya ditanamkan** (`pdfm/fontembed.py`). PDF/A mewajibkan semua font tertanam. Helvetica, Times, Courier, Arial, Times New Roman, dan Courier New diganti subset Liberation yang metriknya sama, sehingga tidak ada baris teks yang bergeser.
  - Font ditanam sebagai TrueType simbolik dengan cmap (3,0) yang memetakan kode byte dokumen langsung ke glyph, ditambah ToUnicode. Encoding asli (Standard, WinAnsi, MacRoman, Differences) terjaga tanpa menulis ulang content stream.
  - Font lain (misalnya Calibri, Arial Narrow, Symbol, font CJK) **tidak dipalsukan**: dicatat sebagai "tanpa pengganti", dan konversi gagal dengan pesan yang menyebut nama fontnya.

Halaman yang memakai font pengganti, atau semua halaman bila Ghostscript dipakai, diperiksa dengan gerbang G4: dua model OCR, SSIM ≥0,97, teks identik. Ada satu perbedaan: angka dibandingkan sebagai nilai (`verify.numeric_values`: `95,06`, `1.234.567`), bukan token utuh. Glyph vektor tetap tajam, jadi risiko nyatanya adalah pemetaan glyph yang salah, yang mengubah digit atau pemisah. Sebaliknya, OCR bisa membaca huruf di dekat angka secara berbeda pada typeface pengganti walaupun teksnya tidak berubah. Contohnya `//example` pada URL 8 pt terbaca `//fexample`. Perbedaan seperti itu tidak dihitung, tetapi selisih edit keseluruhan tetap dibatasi 1%.

Stempel (watermark, nomor halaman, Bates) kini juga menanamkan subset Liberation Sans, satu font per operasi. Tambahannya 1–2 KB per file.

**Data** (`BENCHMARK.md` bagian 7; 53 PDF sampel: korpus, hasil kompresi, dan keluaran semua operasi):

| | Sebelum | Sesudah |
|---|---|---|
| PDF/A-2b tanpa Ghostscript | 21/56 | **53/53** |
| PDF/A-1b tanpa Ghostscript | 21/56 | **52/53** (satu-satunya yang gagal: watermark semi-transparan, dilarang PDF/A-1; Ghostscript pun gagal) |

Angka "sebelum" diukur dengan kode lama pada sampel yang dibuat kode lama. Semua 35 kegagalannya berasal dari satu dokumen yang memakai Helvetica tanpa menanamnya.

Jika validator masih menolak dan Ghostscript terpasang, konversi dicoba ulang dengan backend Ghostscript, lalu diperiksa dengan gerbang yang sama. Validasi formal veraPDF belum disertakan.

## D10. Installer: Python embeddable + NSIS, per pengguna, tanpa tanda tangan digital

Sasaran distribusi: beberapa rekan sendiri (keputusan pengguna, 12 Desember 2026). Karena itu installer tanpa tanda tangan berbayar dianggap cukup: SmartScreen menampilkan peringatan sekali, lalu pengguna memilih "Run anyway".

**Pembaruan 22 Desember 2026: dirilis sebagai open source (MIT) di GitHub.** Installer dibagikan sebagai aset GitHub Releases. Repo menolak file di atas 100 MiB, sedangkan aset Release boleh sampai 2 GiB per file tanpa batas bandwidth (dokumentasi GitHub). Installer tetap tanpa tanda tangan.

Pilihan bila nanti ingin ditandatangani:
- **SignPath Foundation.** Gratis untuk proyek open source, dengan syarat (signpath.org/terms):
  - lisensi OSI;
  - tanpa komponen proprietary, kecuali system library;
  - build otomatis yang bisa ditelusuri ke source;
  - MFA;
  - persetujuan manual tiap rilis.

  Sertifikatnya atas nama SignPath Foundation sebagai penerbit.
- **Sertifikat OV.** Sekitar $150–300 per tahun.

Engine pihak ketiga (`tesseract.exe` dan lainnya) tetap tidak bertanda tangan, jadi risiko Smart App Control tidak hilang sepenuhnya.

| Pilihan | Alasan |
|---|---|
| **Paket embeddable resmi Python 3.14.11**, bukan PyInstaller | Build PyInstaller rutin ditandai antivirus (laporan riset, pyinstaller#6062). Aplikasi menjalankan proses pekerja dan OCRmyPDF dengan `python.exe -I`, yang tidak tersedia di exe beku. `python.exe`, `pythonw.exe`, dan `python314.dll` bertanda tangan sah Python Software Foundation. |
| **NSIS 3.13** (lisensi zlib) | Gratis tanpa syarat. Inno Setup meminta pembelian bila pendapatan >$5.000; WiX v6 meminta OSMF bila ≥$10.000 (laporan riset). |
| **Instalasi per pengguna** ke `%LOCALAPPDATA%\Programs\PDF Manager` | Tidak butuh hak administrator atau UAC. |
| **Paket dikunci dengan hash** (`installer/requirements-lock.txt`, 38 paket) | Daftar persis dari `.venv` tempat test dan benchmark dijalankan. pip memakai `--require-hashes`, sehingga build berhenti jika PyPI menyajikan isi berbeda. Mode ini juga menemukan dependensi yang terlewat di versi pertama lock (`pikepdf[pdfa]` → jsonschema). |
| **Ghostscript tidak disertakan** | D8 dan D9. |

**Pemeriksaan DLL statis** (`installer/check_bundle.py`). Test di mesin ini tidak bisa menangkap DLL yang kebetulan ada di System32. Karena itu setiap impor dari 186 file `.exe/.dll/.pyd` dicek: DLL-nya harus ikut di bundle, atau merupakan komponen Windows. Pemeriksaan pertama menemukan `jbig2.exe` membutuhkan `msvcp140.dll` yang tidak ikut. Di Windows bersih tanpa Visual C++ Redistributable, JBIG2 akan gagal. Runtime itu juga harus setara atau lebih baru dari toolset pembuatnya:

| | Versi |
|---|---|
| Toolset `jbig2.exe` | 14.51 |
| Runtime di System32 mesin pengembangan | 14.50 (lebih tua) |
| Runtime yang dibawa qpdf | 14.52 |

Jadi runtime milik qpdf sekarang disalin ke sebelah `jbig2.exe` (`fetch_engines.ps1`). Setelah perbaikan, semua 1.251 impor terpenuhi.

**Uji installer final** (`dist/PDF-Manager-1.0.0-setup.exe`, 129,1 MB):

| Uji | Hasil |
|---|---|
| Pasang silent | 23 detik, 469 MB terpasang; registry uninstall dan shortcut Start Menu benar |
| Semua test dengan Python terpasang, PATH hanya folder Windows, tanpa Python lain | 44 lolos, 1 dilewati (Ghostscript) |
| Kompresi Maksimal lewat CLI terpasang | Ukuran identik dengan versi pengembangan (81,4 KB dan 134,7 KB); semua gerbang lolos |
| Buka lewat shortcut Start Menu | Jendela tampil dengan ikon aplikasi; tutup normal, kode keluar 0 |
| Pasang ulang saat aplikasi terbuka | Ditolak (kode 2), file tidak berubah |
| Upgrade di atas versi lama | Modul lama dihapus; file milik pengguna di folder instalasi tetap ada |
| Klik melalui halaman installer | Teks Bahasa Indonesia; shortcut Desktop dibuat dan aplikasi terbuka dari halaman Selesai |
| Uninstall | Program, shortcut, dan registry terhapus; pengaturan, riwayat, dan file milik pengguna tetap ada |
| Microsoft Defender (signature 1.465.53.0) | Tidak ada ancaman di `setup.exe` maupun isi bundle |

**Versi 1.1.0, 22 Desember 2026** (`dist/PDF-Manager-1.1.0-setup.exe`, berisi pembaca, editor, PDF↔Word, dan cetak): 129,8 MB, terpasang 472,8 MB, SHA-256 `a3057f9f…d963b8`. Metadata file dan jendela aplikasi menampilkan 1.1.0. Di `pdfmanager.nsi` hanya teks halaman sambutan yang berubah (menyebut fitur baru). Logika pasang/uninstall di `pdfmanager.nsi` dan `check_bundle.py` tidak berubah sejak uji di atas, jadi yang diuji ulang adalah isinya. Supaya instalasi pengguna di mesin ini tidak tersentuh, installer tidak dipasang tetapi diekstrak dengan 7-Zip:

| Uji | Hasil |
|---|---|
| Isi installer vs `build\app` | 3.987 file, daftar identik; modul baru sama byte per byte dengan sumbernya |
| Pemeriksaan DLL statis | 186 file PE, 1.251 impor, semua terpenuhi |
| Semua test dengan Python dari installer, PATH hanya folder Windows | 124 lolos, 1 dilewati (Ghostscript), 282 s; semua modul aplikasi dimuat dari installer; tidak ada proses Word yang tertinggal |
| Uji GUI dengan WebView2, Python dari installer | Pembaca: halaman pertama 0,52 s, versi tampil "versi 1.1.0". Editor: 11 suntingan, G1–G4 lolos. Cetak: buklet ke Microsoft Print to PDF, selisih dengan pratinjau 0,000–0,020% per sisi; "Simpan sebagai PDF" lolos C2. Error JS 0 |
| Microsoft Defender (signature 1.467.113.0) | Tidak ada ancaman di `setup.exe` maupun isinya |

**Tanda tangan digital file yang dikirim:**
- **Sah:** biner Python (Python Software Foundation) dan runtime Visual C++ (Microsoft).
- **Tidak bertanda tangan:** `qpdf.exe`, `jbig2.exe`, dan installer.
- **Tidak sah:** `tesseract.exe` ditandatangani Universität Mannheim dengan sertifikat yang kedaluwarsa sejak Desember 2023.

Di PC dengan Smart App Control aktif, file-file ini bisa diblokir. Untuk distribusi lebih luas, lihat jalur sertifikat OV atau Microsoft Store di laporan riset.

## D11. Membaca, menyunting, konversi Word, mencetak: aturan yang sama dengan alat lain

Empat fitur ditambahkan setelah v1: pembaca PDF, editor, konversi PDF↔Word, dan cetak. Semuanya mengikuti aturan D4, D6, dan D7:

| Aturan | Penerapan |
|---|---|
| Kode native terisolasi | Pembaca dan pratinjau cetak memakai **proses render** persisten per dokumen (`pdfm/render.py`): proses terpisah dengan Job Object dan batas memori. Jika PDFium crash, proses dimulai ulang dan dokumen dibuka lagi; jendela tetap hidup. Menyimpan hasil edit, konversi, daftar printer, info printer, dan mencetak berjalan sebagai job di proses pekerja (D6), jadi driver printer tidak pernah dimuat di proses GUI. |
| File asli tidak disentuh | Edit, konversi, dan "Simpan sebagai PDF" menulis file baru lewat `safeio` (file sementara → verifikasi → publikasi atomik, nama bebas berikutnya). |
| Gerbang sebelum publikasi | Edit: G1–G4 (D12). Word: G1–G3 (D13). Tata letak cetak: G1 + C2 (D15). Cetak ke printer berbasis file (mis. Microsoft Print to PDF): C1. |
| Password | Hanya dipakai di proses yang membutuhkannya. Tidak disimpan, tidak dicatat (`api.redact`), tidak pernah lewat baris perintah. |

## D12. Editor: suntingan ditambahkan di atas halaman, koordinat layar = koordinat file

**Keputusan.** Setiap suntingan *ditambahkan* di atas halaman. Content stream halaman asli dibungkus `q … Q` dan dibiarkan byte per byte. "Ubah teks" berarti menutup teks lama dengan warna latar, lalu menulis teks baru di atasnya. Catatan menjadi anotasi `/Text` standar. Semua suntingan lain digambar ke dalam halaman, jadi tampil dan tercetak di semua viewer.

**Alasan.** Mengubah operator teks di content stream (reflow) bisa merusak kerning dan tata letak. Font subset juga sering tidak punya glyph untuk huruf baru. Hasilnya pun sulit diverifikasi. Pendekatan aditif bisa diverifikasi ketat:

| Gerbang | Isi |
|---|---|
| G1 struktur | `qpdf --check` |
| G2 render | Semua halaman bisa dirender; jumlah, ukuran, dan rotasi halaman tidak berubah |
| G3 area edit | Halaman tanpa suntingan: content identik byte per byte. Halaman yang disunting: dirender sebelum dan sesudah; setiap piksel yang berubah harus berada di dalam kotak salah satu suntingan, diperlebar sebesar tebal garisnya + 3 px anti-aliasing |
| G4 teks | Setiap baris teks baru dibaca ulang dari PDF hasil, di dalam kotaknya |

**Layar = file.** Editor menggambar di lapisan SVG dalam *display points*: halaman seperti yang ditampilkan PDFium (CropBox, /Rotate sudah diterapkan), origin di kiri atas. Koordinat yang sama dipakai `pdfm/edit.py`. Font di layar adalah Arial, Times New Roman, dan Courier New. Font yang ditanam di PDF adalah Liberation Sans/Serif/Mono, yang metriknya sama, sebagai subset. Ascent dan tinggi baris 1,2 × ukuran font dipakai bersama oleh JS dan Python.

Diukur di WebView2 dengan input asli (DevTools `Input.*`), lalu dibandingkan dengan PDF hasil yang dirender:

| Ukuran | Hasil |
|---|---|
| Pergeseran global layar vs file | dx +0,04 pt, dy −0,30 pt |
| Tepi kotak, elips, garis, panah | dalam ±1 pt |
| Baseline teks | tepat |
| Uji asap editor (11 suntingan) | G1–G4 lolos, error JS 0 |

**Ubah teks** membaca ukuran, gaya, dan warna asli lewat `text_at`. Ukuran sebenarnya = ukuran Tf × skala vertikal matriks teks; teks yang ditulis `1 Tf 18 0 0 18 Tm` berukuran 18, bukan 1. Arah baca diambil dari matriks teks, sehingga teks yang tegak di halaman ber-/Rotate dikenali benar.

## D13. PDF↔Word: Word untuk Word → PDF, mesin bawaan untuk PDF → Word

**Word → PDF.** Microsoft Word lewat COM (`word_automation.ps1`), atau LibreOffice bila terpasang.
- Word hanya membuka salinan bernama unik di folder sementara pribadi, bukan file pengguna.
- Dokumen berpassword didekripsi dulu dengan msoffcrypto-tool, jadi Word tidak pernah menerima password. Alasannya terukur di Word 16: setiap Word yang membuka .docx terenkripsi tidak pernah selesai keluar setelah Quit (4 dari 4 percobaan), sedangkan dokumen biasa tidak pernah macet (0 dari 10). Sisa prosesnya WINWORD.EXE mati ±60 MB yang tidak bisa dihentikan. Password salah juga langsung diketahui dalam <1 detik, tanpa menunggu Word.
- Gerbang: G1 struktur, G2 render, G3 teks lengkap (teks dokumen menurut Word harus ada di PDF; angka diperiksa terpisah).

Hasil `bench/office_bench.py`: report 31,4 s (termasuk Word pertama kali dijalankan), columns 8,5 s, merged 8,2 s. Cakupan teks 100% dan semua gerbang lolos.

**PDF → Word: mesin bawaan sebagai default** (pdfminer.six + python-docx, `pdfm/pdf2docx.py`). Data dari `bench/office_bench.py`, Word 16 sebagai pembanding:

| Dokumen | Waktu (Word / bawaan) | Kemiripan halaman, SSIM (Word / bawaan) | Kata ditemukan (Word / bawaan) |
|---|---|---|---|
| merged (tabel dengan sel gabung) | 8,4 s / 0,5 s | 0,889 / **0,984** | 100% / 100% |
| columns (2 kolom) | 8,3 s / 0,6 s | 0,891 / **0,978** | 100% / 100% |
| report (3 hal., gambar, tabel) | 8,5 s / 0,6 s | 0,883 / **0,988** | 100% / 100% |
| fpdf (font tidak ditanam) | 10,7 s / 1,0 s | 0,877 / **0,990** | 100% / 100% |
| scan (perlu OCR) | 17,0 s / 8,2 s | 0,821 / **0,915** | 97,1% / **100%** |

- Pada scan, hasil Word tidak memuat 2 dari 138 kata teks PDF ("guarterly", "nomor").
- Angka yang hilang: 0, di semua dokumen dan kedua mesin.
- Mesin bawaan juga bekerja di PC tanpa Word. Mesin Word tetap bisa dipilih.

**Model tata letak Word.** Jarak setiap blok dihitung dari tempat Word *akan* meletakkan blok sebelumnya, bukan dari posisinya di PDF, sehingga selisih kecil tidak menumpuk ke bawah halaman. Kalibrasi diukur di Word 16 (lihat komentar di atas `_Writer`):
- spasi baris EXACT L: setiap kotak baris berakhir L di bawah baris sebelumnya (terukur: dalam 0,2 pt);
- mode kompatibilitas **15**. Mode 14, bawaan template python-docx, meletakkan tepi kiri tabel 5,7 pt di luar margin.

Posisi baris di PDF asli vs file .docx hasil mesin bawaan yang diekspor ulang ke PDF oleh Word. Baris dicocokkan menurut teksnya (`linepos_cmp`):

| Dokumen | Sebelum model: median / p90 / maks dy | Sesudah: median / p90 / maks dy | Baris cocok | Halaman |
|---|---|---|---|---|
| report | 1,20 / 35,5 / 41,8 pt | **0,24 / 0,96 / 1,20 pt** | 59/59 | 3 = 3 |
| columns | 114 / 143 / 401 pt | **0,24 / 0,48 / 2,4 pt** | 32/32 (sebelumnya 4/32) | 2 = 2 (sebelumnya 3) |
| merged | 0,48 / 0,48 / 2,9 pt | **0,48 / 0,72 / 0,72 pt** | 20/20 | 1 = 1 |
| fpdf | 2,59 / 8,55 / 8,55 pt | **0,25 / 0,37 / 0,49 pt** | 21/21 | 3 = 3 |
| complex (1,5 spasi, halaman lanskap) | – | **0,24 / 0,24 / 24,5 pt** | 41/45 | 3 = 3 |

Pada `complex`, nilai maksimum 24,5 pt berasal dari satu baris kepala halaman ("Halaman 3 dari 3") di halaman lanskap, yang diletakkan Word 24,5 pt lebih tinggi. Empat baris tidak cocok karena pemenggalan barisnya berbeda.

**Proses Word yang macet.** Word dijalankan oleh DCOM, di luar Job Object kami. Modul ini melacak proses Word yang dibuatnya dan menghentikannya bila timeout, dibatalkan, atau muncul dialog tersembunyi. Masih ada kasus di luar kendali aplikasi: selama pengembangan fitur ini, 11 proses WINWORD otomatisasi tertinggal dengan 1 thread macet di kernel. `Stop-Process`/`TerminateProcess` melaporkan berhasil, tetapi prosesnya tetap ada (±160 MB masing-masing, tanpa jendela). Hanya restart Windows yang membersihkannya.

## D14. Pembaca: proses render persisten, JPEG, koordinat pecahan

| Pilihan | Data |
|---|---|
| Proses render persisten per dokumen | Parsing dan pemuatan font hanya sekali per dokumen. Render 1200 px: halaman teks 17 ms; halaman scan 59–75 ms. Pada 2000 px: 40 ms dan 91 ms |
| JPEG q92 tanpa subsampling chroma, bukan PNG/WebP | Halaman teks 1200 px, q92 vs render lossless: PSNR 44,2 dB, SSIM 0,9975; encode 18 ms, 632 KB. PNG 69 ms dan lebih besar (730 KB); WebP lossless 104 ms. Scan: JPEG 15 ms, 133 KB; PNG 106–113 ms, 1,7 MB |
| Gambar lewat bridge pywebview (data URL) | Round-trip JS→Python→JS: 100 KB 4,6 ms; 300 KB 10,7 ms; 800 KB 25,6 ms; 1,6 MB 55,3 ms. Satu halaman teks JPEG (±600 KB) ±20 ms |
| Lapisan teks dan link sebagai pecahan (0..1) halaman | Bisa diletakkan di atas halaman pada zoom berapa pun tanpa meminta ulang ke proses render |

Fitur untuk membaca lama berjalan sepenuhnya di tampilan; file PDF tidak pernah diubah:
- tema kertas sepia, malam, dan redup;
- kecerahan halaman (40–100%) dan cahaya hangat;
- penggaris baca (R) dan gulir otomatis (A);
- mode fokus (F) dan layar penuh (F11);
- pengingat istirahat mata 20-20-20;
- posisi terakhir dan penanda halaman per dokumen, disimpan di komputer ini.

## D15. Cetak: raster PDFium per potongan, satu tata letak untuk pratinjau, printer, dan PDF

**Keputusan.** Setiap halaman dirender PDFium dalam mode cetak (anotasi menurut flag cetaknya, isian formulir dengan nilainya), lalu dikirim ke printer sebagai bitmap (`StretchDIBits`). Cara ini sama dengan SumatraPDF dan opsi "print as image" di Chrome. Pratinjau, pencetakan, dan "Simpan sebagai PDF" memakai satu fungsi `layout()`.

**Raster vs vektor** (`FPDF_RenderPage` langsung ke DC printer). Diukur dengan merekam EMF (format spool Windows) dan memutarnya kembali dengan GDI:

| | Raster (dipilih) | Vektor |
|---|---|---|
| Isian formulir yang sudah diisi | tercetak | **hilang**: `FPDF_FFLDraw` tidak punya varian HDC; di uji, nilai "Budi Santoso" tidak tercetak |
| Gradasi | sama dengan layar | berbeda dari layar |
| Ukuran spool, halaman teks | lihat di bawah | 0,08–3 MB |
| Ukuran spool, halaman transparansi/gradasi | 9,0 MB | **139 MB** |

**Ukuran spool raster.** Satu halaman A4 300 dpi utuh berukuran 25–26 MB. Bitmap dikirim dalam potongan 64 baris. Area putih (kertas) dilewati, dan potongan tanpa warna dikirim sebagai abu-abu 8-bit. Piksel yang tercetak tetap sama. Diukur di 8 halaman uji:
- **berwarna**: median **2,4 MB**/halaman (maks 9,0 MB);
- **hitam putih**: median **2,1 MB**/halaman (maks 4,2 MB);
- waktu render dan kirim 0,3–0,5 s per halaman.

**Pratinjau = hasil cetak.** Resolusi render dipilih sebagai pembagi bulat dpi printer; contohnya, printer 600 dpi dengan pilihan 300 dpi berarti faktor 2. Setiap piksel render menjadi tepat fx × fy piksel printer, jadi tidak ada resampling. Sebelum perbaikan ini, separuh halaman bergeser 1 piksel. Uji `test_printer_drawing_equals_the_preview` menggambar ke DC memori 300 dpi dan membandingkannya dengan pratinjau dalam 5 set opsi (biasa, hitam putih, 4 per lembar + bingkai, buklet, skala kustom). Selisih maksimum: 1 dari 255.

**Geometri dari driver, bukan tebakan.** Ukuran kertas dan tepi yang tidak bisa dicetak dibaca lewat `GetDeviceCaps` per kertas dan orientasi.
- Contoh Canon E410, A4 potret: tepi kiri 3,4 mm, atas 3,0 mm, kanan 3,4 mm, bawah **16,7 mm**.
- Pada lanskap, Windows memutar kertas 90° berlawanan arah jarum jam, jadi tepi yang sama menjadi kiri 3,0, atas 3,4, kanan 16,7, bawah 3,4 mm (terverifikasi di driver Canon).
- "Sesuaikan ke kertas" selalu berada di dalam area cetak.
- "Ukuran asli" berpusat di kertas fisik, sehingga 100% benar-benar 1:1.

**Bolak-balik dan salinan.**
- Dupleks otomatis hanya ditawarkan bila driver melaporkannya (`DC_DUPLEX`).
- Dupleks manual berjalan dua tahap: sisi depan dicetak, lalu muncul panduan membalik kertas, lalu sisi belakang dicetak. Urutan sisi belakang bisa dibalik dan sisinya bisa diputar 180°.
- Salinan dibuat driver bila driver mendukung jumlah dan pengurutannya; jika tidak, aplikasi mengulang halaman sendiri. Laporan job menyebut siapa yang membuat salinan.
- Pada dupleks dengan jumlah sisi ganjil, setiap salinan menjadi job cetak tersendiri. Dengan begitu salinan berikutnya tidak mulai di balik lembar terakhir salinan sebelumnya.
- Buklet: halaman ditambah sampai kelipatan 4 lalu diurutkan untuk dilipat; lembar lanskap, dupleks sisi pendek.

**Simpan sebagai PDF** (vektor, misalnya buklet untuk percetakan):
- setiap halaman ditempel sebagai Form XObject dengan BBox = CropBox∩MediaBox, yaitu area yang ditampilkan PDFium;
- anotasi yang tercetak diratakan dulu;
- file dienkripsi lagi dengan password yang sama bila sumbernya berpassword;
- gerbang **C2 tampilan** merender setiap lembar hasil dan membandingkannya dengan pratinjau cetak.

Ambang C2 dikalibrasi di 7 tata letak dengan sengaja membuat versi yang salah (`calib_gate.py`), memakai % luas lembar yang berbeda:

| Resolusi / blur | Tata letak benar | Halaman diputar 180° |
|---|---|---|
| 50 dpi / 3×3 | sampai 1,32% (alarm palsu) | – |
| 72 dpi / 5×5 | ≤0,157% | ≥3,26% |
| **100 dpi / 9×9 (dipilih, ambang 0,5%)** | **≤0,001%** | **≥1,86%** |

Pergeseran 3 pt tidak tertangkap gerbang ini. Posisinya dijamin oleh fungsi `layout()` yang sama dengan pratinjau dan oleh test.

**Pengamanan uji.**
- `PDFM_PRINT_ONLY` membuat proses menolak semua printer kecuali yang disebut. Semua test memakai "Microsoft Print to PDF" dengan file keluaran (`DOCINFO.lpszOutput`), jadi printer kertas tidak pernah tersentuh. Gerbang C1 menunggu file hasil lengkap dan memeriksa jumlah halamannya.
- Temuan: di mesin ini Windows mengatur printer bawaan sendiri (`LegacyDefaultPrinterMode = 0`), jadi printer yang terakhir dipakai otomatis menjadi printer bawaan. Test cetak mencatat printer bawaan sebelum mencetak dan memulihkannya sesudahnya.
- Driver Microsoft Print to PDF melempar lalu menangani sendiri eksepsi COM 0x80040155 di dalam `DocumentProperties`. Faulthandler pytest ikut mencetaknya, tetapi pemanggilannya berhasil.

**Data printer** (`printer_info`, 0,7–2,1 s per query):
- Canon E410: 300 dpi; dupleks dilaporkan driver; salinan sampai 999 dengan pengurutan; 1 baki (Rear Tray); 4 jenis media.
- Microsoft Print to PDF: 600 dpi, tanpa tepi, 84 ukuran kertas, kertas bawaan Letter. Dialog cetak otomatis memilih kertas yang cocok dengan ukuran halaman dokumen (±3 mm), misalnya A4.

## Batasan yang diketahui

- Korpus benchmark bersifat sintetis (dibuat `bench/make_corpus.py`, seed tetap) karena tidak ada dokumen nyata yang boleh dipakai. Uji dengan dokumen Anda sendiri sebelum mengandalkan mode Maksimal untuk arsip penting. Laporan job menampilkan setiap keputusan dan hasil gerbangnya.
- pikepdf 10.18.4 membundel libqpdf 12.4.2, satu versi di bawah 12.4.3 yang menambal CVE terbaru. qpdf.exe yang dipakai untuk G1/repair sudah 12.4.3.
- Belum ada: redaksi permanen, tanda tangan digital (PAdES), perbandingan dokumen, konversi Excel/PowerPoint. Semua tercantum di roadmap riset (v1.x).
- **Editor.** "Tutup putih" dan "Ubah teks" hanya *menutupi* teks asli. Teks lama tetap ada di file dan masih bisa disalin atau dicari, jadi jangan dipakai untuk menyembunyikan informasi rahasia. Kemampuan lain yang belum ada:
  - Teks baru memakai font Liberation (pengganti Arial/Times/Courier), bukan font asli dokumen.
  - Karakter di luar Windows-1252 (misalnya huruf Arab, CJK, emoji) menjadi "?". Editor memberi tahu sebelum menyimpan.
  - Teks berotasi tidak bisa diubah, dan halaman scan perlu di-OCR dulu.
  - Ikon catatan bisa tampil berbeda di viewer lain.
- **PDF → Word.** Mesin bawaan belum membangun ulang text frame, catatan kaki, isian formulir, dan teks berotasi (menjadi teks mendatar). Paragraf 1,5 spasi tepat setelah judul bisa ±2 pt lebih rendah daripada di PDF. Kepala halaman di halaman lanskap bisa bergeser (24,5 pt pada `complex`).
- **Word → PDF** butuh Microsoft Word atau LibreOffice. Jalur LibreOffice belum diuji (tidak terpasang di mesin uji), begitu juga perilaku di PC tanpa Word. Semua angka di D13 berasal dari korpus sintetis dan Word 16. Proses Word yang macet di kernel (D13) hanya hilang setelah restart.
- **Cetak.** Semua uji memakai Microsoft Print to PDF. Belum pernah ada uji cetak ke printer kertas: dari Canon E410 hanya informasinya yang dibaca. Dupleks manual (panduan membalik kertas), dupleks otomatis, dan salinan dari driver belum dicoba dengan kertas sungguhan. Batasan lain:
  - Belum ada tombol ke dialog "Preferensi" bawaan driver. Pengaturan khusus driver, misalnya kualitas cetak, memakai nilai bawaan printer.
  - Karena dicetak sebagai gambar, PDF dari Microsoft Print to PDF tidak berisi teks yang bisa dicari. Untuk PDF yang tetap vektor, pakai "Simpan sebagai PDF".
  - Bila pengaturan Windows "Biarkan Windows mengelola printer default" aktif, mencetak ke printer mana pun, dari aplikasi apa pun, menjadikannya printer bawaan.
- Drag-and-drop file dari Explorer bergantung pada pywebview. Jalurnya sudah diuji lewat event sintetis, tetapi belum lewat seret-lepas fisik di semua versi WebView2.
- PDF/A tanpa Ghostscript hanya bisa menanamkan pengganti untuk keluarga Helvetica/Arial, Times/Times New Roman, dan Courier/Courier New. PDF yang memakai font lain tanpa ditanam (misalnya Calibri, Verdana, font komposit/CJK) tetap gagal dikonversi, dengan pesan yang menyebut nama fontnya. Seberapa sering kasus ini terjadi pada dokumen nyata belum diukur.
- Kepatuhan PDF/A diperiksa oleh validator pikepdf di dalam OCRmyPDF, bukan veraPDF. Untuk arsip yang diaudit, validasi ulang hasilnya dengan veraPDF.
- Installer belum diuji di PC kedua atau Windows bersih. Windows 11 Home di mesin pengembangan tidak punya Windows Sandbox atau Hyper-V. Sebagai gantinya ada pemeriksaan DLL statis dan test dengan PATH minimal. Dua jalur belum teruji: PC tanpa WebView2 Runtime (installer menampilkan peringatan dan tautan unduhan) dan PC dengan Smart App Control aktif.
- Python di installer (3.14.11) lebih baru daripada di `.venv` pengembangan (3.14.3). Semua test lolos di keduanya.
