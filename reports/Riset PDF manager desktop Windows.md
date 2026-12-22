# Memadatkan PDF Maksimal Tanpa Mengorbankan Keterbacaan

Tidak ada satu engine open-source yang terbukti "paling reliable" untuk semua jenis PDF. Data yang ada menunjukkan bahwa kompresi maksimal yang tetap terbaca hanya tercapai lewat pipeline bertingkat yang memeriksa setiap hasilnya. Untuk PDF born-digital, **qpdf** adalah fondasi paling aman: lossless, memangkas 0–25%, tercepat, dan tanpa satu kegagalan pun di satu-satunya benchmark independen multi-tool. **MuPDF** adalah engine lossy terbaik yang tetap mempertahankan struktur dokumen. **Ghostscript ≥10.08.1** memberi pemangkasan terbesar (−94,8% pada satu uji), tetapi menulis ulang seluruh dokumen: tag dan field form hilang, file bisa membesar, dan versi 9.56–10.06.x merusak text layer. Untuk hasil scan, penghematan besar datang dari **JBIG2 lossless dan MRC dengan mask resolusi penuh**. JBIG2 lossy tidak termasuk: mode itu pernah mengubah angka 6 menjadi 8 di mesin Xerox dan sudah dihapus dari OCRmyPDF. Batas keterbacaan ditentukan ukuran huruf dalam piksel, bukan persentase kompresi. x-height teks perlu sekitar 20 piksel (≈300 dpi untuk teks 10 pt), dan gambar yang berisi teks sebaiknya tidak di-downsample di bawah 200 dpi. Rust layak dipakai sebagai cangkang Tauri 2 dan orkestrator yang aman-memori. Belum ada optimizer PDF atau OCR pure-Rust yang siap produksi, jadi engine C/C++ tetap dipakai sebagai proses terpisah. Lisensi ikut menentukan arsitektur. Ghostscript dan MuPDF (AGPL) bebas dipakai untuk keperluan pribadi dan untuk aplikasi open-source yang lisensinya kompatibel dengan AGPL. Menurut Artifex, distribusi closed-source memerlukan lisensi komersial. Aplikasi yang bisa dipercaya lahir dari disiplin rekayasa: engine berjalan dalam sandbox, file asli tidak pernah ditimpa, dan hasil yang gagal pemeriksaan teks, struktur, atau OCR ditolak.

## Tidak ada engine tunggal: qpdf aman di 0–25%, Ghostscript bisa sampai −95%

Bukti benchmark kompresi PDF lebih tipis daripada yang biasa diasumsikan. Belum ada benchmark independen yang membandingkan engine lossless dan lossy pada korpus yang sama sambil mengukur keterbacaan atau akurasi OCR. Yang tersedia hanya benchmark optimasi HexaPDF (enam file, khusus tool lossless), korpus TeX Szabó dari 2009, serta uji satu file dan klaim vendor. Polanya konsisten. Optimizer struktural lossless memangkas 0–25%. Engine yang menulis ulang gambar memangkas 40–95% pada file kaya gambar. File yang hanya berisi teks nyaris tidak bisa dipangkas. Karena itu pertanyaan "engine mana yang paling reliable" harus dijawab per lapisan pekerjaan, bukan per merek.

### Lapisan lossless: qpdf

**qpdf 12.4.3** (Apache-2.0, rilis 2026-12-05) adalah pilihan terkuat menurut satu-satunya benchmark multi-tool independen. Dengan `--object-streams=generate`, qpdf memangkas −0,003% hingga **−23,7%** pada enam file uji. Termasuk di dalamnya file 154,8 MB berisi 28.365 halaman yang selesai dalam **6,6 detik**, tercepat dari semua tool, tanpa error. Sebaliknya, cpdf gagal pada file terenkripsi dan file raksasa, dan pdftk justru memperbesar file 0,2–2,0% ([HexaPDF benchmark](https://hexapdf.gettalong.org/documentation/benchmarks/optimization.html)).

Data yang sama memberi dua catatan:
- **Rewrite qpdf tanpa opsi bisa sedikit memperbesar file** (hingga +1,9%).
- Rekompresi content stream halaman, yang dimiliki cpdf dan HexaPDF tetapi tidak dilakukan qpdf, memberi −31,8% dan −32,1% pada file vektor padat yang dengan qpdf hanya turun −17,3%.

qpdf mempertahankan struktur secara default. Penghapusan structure tree, XMP dan Info harus diminta eksplisit lewat `--remove-structure`, `--remove-metadata` dan `--remove-info` ([qpdf CLI](https://qpdf.readthedocs.io/en/stable/cli.html)). Opsi `--optimize-images` tidak melakukan downsampling. Sejak 12.1.0, `--jpeg-quality` juga meng-encode ulang JPEG yang sudah ada. Jadi qpdf tidak cocok dijadikan engine lossy.

### Lapisan paling agresif: Ghostscript

**Ghostscript pdfwrite** memberi angka terbesar dengan risiko tertinggi. Pada uji satu file A4 dua halaman berisi sepuluh jenis gambar, preset `/ebook` memangkas 4.529.487 byte menjadi 235.036 byte (**−94,8%**), sementara qpdf hanya −0,7%. Namun Ghostscript juga mengubah:
- gambar CMYK, ICC dan Lab menjadi RGB;
- JPEG 2000 menjadi JPEG;
- JBIG2 menjadi CCITT.

Re-encode halaman faks pada 100 dpi bahkan "broke the strokes". Penulis uji ini tampak terafiliasi dengan salah satu tool yang diuji ([DEV.to](https://dev.to/pm_cheng_3f36acecfb9c59f5/same-pdf-948-smaller-or-267-smaller-the-default-decides-who-pays-4gh9)).

Ken Sharp dari Artifex sendiri menulis bahwa pdfwrite "may even produce a larger file!", tidak mempertahankan structure information, dan hanya "often" mempertahankan hyperlink dan bookmark ([Ghostscript blog](https://ghostscript.com/blog/optimizing-pdfs.html)). Dokumentasinya menyatakan anotasi Link dan Widget tidak dipertahankan, dan menyarankan MuPDF bila isi asli harus utuh ([VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)). Pada korpus 2009, Ghostscript 8.61 `/prepress` memperbesar 4 dari 9 file, salah satunya **+264%** ([Szabó 2009](https://ntg.nl/maps/39/15.pdf)).

Risiko yang paling berbahaya untuk aplikasi ini adalah kerusakan text layer:
- Ghostscript **9.56–10.04.x membuang blok ToUnicode CMap di atas 100 entri**, sehingga teks yang disalin atau dicari menjadi sampah.
- **10.05.0–10.06.x menghilangkan huruf pada ligatur** fi/ff/fl.
- Keduanya baru diperbaiki di 10.07.0, bersama bug pemotongan JPEG passthrough ([OCRmyPDF v17 release notes](https://ocrmypdf.readthedocs.io/en/latest/releasenotes/version17.html)).

Preset Ghostscript juga tidak netral. `/screen` menggabungkan gambar 72 dpi, chroma subsampling 4:2:0, font standar yang tidak di-embed, dan konversi paksa ke RGB: kombinasi terburuk untuk teks di dalam gambar. `/printer` dan `/prepress` sama sekali tidak melakukan downsampling ([VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)). Kesimpulannya, Ghostscript hanya layak sebagai mode "Maksimal" yang opsional, dengan parameter eksplisit, versi terbaru, dan pemeriksaan otomatis atas hasilnya.

### Lapisan tengah: MuPDF

**MuPDF** mengisi celah di antara keduanya. `mutool clean` (dokumentasi 1.28.7) bisa men-downsample dan me-rekompresi gambar per kelas (warna, abu-abu, bitonal × lossy/lossless). Defaultnya hanya mengganti gambar bila hasilnya lebih kecil, sambil mempertahankan struktur (`--structure=keep`) dan metadata (`-m`) ([mutool clean](https://mupdf.readthedocs.io/en/latest/tools/mutool-clean.html)). PyMuPDF menyediakan fungsi serupa lewat `Document.rewrite_images()` sejak 1.26.1 ([PyMuPDF changelog](https://pymupdf.readthedocs.io/en/latest/changes.html)).

Pada sampel vendor, rantai simpan lossless PyMuPDF memangkas 1,8 MB menjadi 831 KB (**−53,8%**). Opsi Brotli-nya (`deflate=2`) "experimental and unsupported in many tools and viewers", jadi harus dihindari ([PyMuPDF: Compressing Files](https://pymupdf.readthedocs.io/en/latest/compressing-files.html)). Klaim Artifex bahwa rewrite gambar "often" memangkas 70–90% tidak disertai korpus.

MuPDF juga punya riwayat bug yang relevan:
- PNG tidak lengkap dari `pdf_rewrite_images` ([bug 708567](https://bugs.ghostscript.com/show_bug.cgi?id=708567)).
- Karakter salah setelah font subsetting (diperbaiki di 1.26.4).
- Segfault saat subsetting (diperbaiki di 1.28.2) ([PyMuPDF changelog](https://pymupdf.readthedocs.io/en/latest/changes.html)).

Belum ada pengukuran independen berbasis korpus untuk rewrite gambar MuPDF. Ini celah data terbesar dalam keputusan engine dan harus diisi dengan benchmark lokal.

### Perbandingan engine

| Engine (versi terbaru) | Lossy pada gambar? | Penghematan menurut data | Tag, form, link, metadata | Risiko utama |
|---|---|---|---|---|
| qpdf 12.4.3 | Tidak (kecuali `--optimize-images`) | −0% s.d. −23,7% (HexaPDF, 6 file) | Dipertahankan secara default | Gain kecil pada file kaya gambar; rewrite polos bisa +1,9% |
| MuPDF 1.28.x / PyMuPDF 2.2 | Ya, per kelas, hanya bila lebih kecil | −53,8% lossless (vendor); 70–90% pada gambar (klaim vendor) | Ya, dengan `--structure=keep -m` | Bug subsetting font; belum ada benchmark independen; AGPL |
| Ghostscript 10.08.1 | Ya (preset atau kustom) | Hingga −94,8% (1 file) | Tag hilang, form diratakan, link/outline hanya "often" | Bisa membesar (+264%); bug text layer sebelum 10.07.0; konversi warna dan codec; AGPL |
| cpdf / HexaPDF / pdfcpu / pypdf | Tidak (pypdf manual) | −3% s.d. −32% | Sebagian besar (belum terverifikasi penuh) | cpdf dan HexaPDF gagal pada file terenkripsi atau raksasa |
| pdfsizeopt (rilis 2023) | Re-encode lossless | −21% s.d. −65% pada file TeX (2009) | Hyperlink diklaim | Python 2, Ghostscript 9.05, rapuh |

### Patokan ekspektasi dan optimasi font

Data dunia nyata memberi patokan ekspektasi yang jujur. Level 9 Stirling-PDF menggabungkan qpdf, kompresi gambar, Ghostscript (72/72/150 dpi) dan konversi CMYK→RGB. Hasilnya: dokumen bergambar **−55%**, dokumen Word **−42%**, dan dokumen teks lorem-ipsum hanya **−0,7%** ([Stirling-PDF PR #4703](https://github.com/Stirling-Tools/Stirling-PDF/pull/4703)).

Penghematan dramatis pypdf (−86% dari deduplikasi objek dan −70% dari kompresi content stream) berasal dari input patologis ([pypdf docs](https://pypdf.readthedocs.io/en/6.18.0/user/file-size.html)). Input seperti itu justru sering muncul setelah merge naif. Di sinilah ide pdfsizeopt relevan: menyatukan font dan menghapus duplikat antardokumen yang digabung. Binary pdfsizeopt sendiri sudah usang: hanya jalan di Python 2.4–2.7, membundel Ghostscript 9.05, dan "not resilient" terhadap PDF rusak ([pdfsizeopt](https://github.com/pts/pdfsizeopt)).

Untuk font, aturan yang aman:
- pertahankan font yang sudah di-embed;
- hapus stream font yang identik byte-per-byte;
- lakukan re-subsetting hanya di mode agresif, diikuti perbandingan teks hasil ekstraksi sebelum dan sesudah.

Setiap engine yang menulis ulang font pernah merilis bug yang merusak teks.

### Pilihan codec gambar

DCTDecode (JPEG baseline) tetap satu-satunya filter lossy yang aman untuk distribusi umum.

- **jpegli:** Google mengklaim "35% compression ratio improvement at high quality", dengan output tetap JPEG standar ([Google OSS blog](https://opensource.googleblog.com/2024/04/introducing-jpegli-new-jpeg-coding-library.html)). Uji independen di milis libjpeg-turbo mendapati manfaatnya "seems to depend on the image", dan encoding baseline-nya jauh lebih lambat ([libjpeg-turbo-users](https://groups.google.com/d/msgid/libjpeg-turbo-users/2213c40a-1ac1-49cb-9f22-f39b17c84172%40virtualgl.org)).
- **mozjpeg:** dalam uji independen Cloudflare hanya menghemat 3,0% (libjpeg-turbo 2,5%), dengan waktu 474 s vs 273 s ([Cloudflare](https://blog.cloudflare.com/experimenting-with-mozjpeg-2-0/)).
- **Zopfli:** memberi 3–8% lebih kecil daripada zlib maksimum, dengan beban CPU sekitar 80× ([Google Developers blog](https://developers.googleblog.com/2013/02/compress-data-more-densely-with-zopfli.html)).
- **JPEG 2000:** hanya "Partially supported" di Edge ([MS-PDF](https://learn.microsoft.com/en-us/openspecs/ie_standards/ms-pdf/fa312d4b-4e34-43af-b07e-1ec1c71bf607)).
- **JPEG XL:** per 12 November 2026 "is not yet part of ISO 32000-2", dan tidak boleh dipakai untuk distribusi umum ([IDRsolutions](https://blog.idrsolutions.com/jpedal-now-supports-the-jxldecode-filter/)).

Kebijakannya:
- tulis JPEG (chroma 4:4:4 untuk gambar yang berisi teks), Flate, CCITT, dan JBIG2 lossless;
- biarkan gambar JPX yang sudah ada lewat apa adanya;
- jangan pernah menulis JXL atau Brotli.

## Dokumen scan paling banyak menyusut lewat JBIG2 lossless dan MRC

### Angka per halaman

Pada halaman scan, perbedaan codec jauh lebih besar daripada perbedaan engine. Pengukuran primer terbaik memakai buku 161 halaman pada 600 dpi bitonal ([Langley & Bloomberg](https://www.imperialviolet.org/binary/google-books-pdf.pdf)):
- Flate: 120 KB/halaman;
- **CCITT G4: 52 KB/halaman**;
- **JBIG2 symbol mode (lossy): 26 KB/halaman**.

Komite JBIG mengklaim JBIG2 lossless 3–5× lebih kecil daripada G4, tetapi angka itu berasal dari press release komite sendiri ([Wikipedia JBIG2](https://en.wikipedia.org/wiki/JBIG2)).

Korpus nyata memberi gambaran yang lebih sederhana. Pada 19.690 halaman jurnal DML-CZ ([Hatlapatka & Sojka 2010](https://dml.cz/bitstream/handle/10338.dmlcz/702572/DML_003-2010-1_8.pdf)):
- re-encode JBIG2 generic (lossless) lewat pdfsizeopt + Multivalent menurunkan ukuran ke **51,49%** dari aslinya;
- symbol mode saja ke 79,21%;
- gabungan keduanya ke 43,41%.

### Mengapa JBIG2 lossy dikeluarkan

Mode yang paling ringkas adalah mode yang bisa mengubah isi. JBIG2 symbol mode bekerja dengan pattern matching & substitution: glyph yang "cukup mirip" disimpan sekali lalu dipakai ulang. Kasus nyatanya:
- Pada 2013, David Kriesel menemukan mesin Xerox WorkCentre mengganti angka di dokumen scan: "The 65 became an 85" di tabel biaya, dan luas ruangan salah di tiga tempat pada denah ([Kriesel](http://www.dkriesel.com/en/blog/2013/0802_xerox-workcentres_are_switching_written_numbers_when_scanning)).
- Masalahnya tidak terbatas pada Xerox. Tim DML-CZ menemukan kehilangan visual pada huruf Kiril di threshold 0,85 dan memilih 0,9 ([Hatlapatka & Sojka](https://dml.cz/bitstream/handle/10338.dmlcz/702572/DML_003-2010-1_8.pdf)).
- Pengguna Apryse melaporkan huruf "н" berubah menjadi "и" ([Apryse community](https://community.apryse.com/t/jbig2-compression-issue/1814)).

Opsi refinement `-r`, yang membuat symbol mode menjadi lossless, menurut README jbig2enc "causes Acrobat to crash" ([jbig2enc](https://github.com/agl/jbig2enc)). Dalam praktik, satu-satunya mode jbig2enc yang lossless untuk PDF adalah generic coding. OCRmyPDF sampai pada kesimpulan yang sama: **lossy JBIG2 dihapus di v17.0.0 (2026-01-30)** "due to well-documented risks of character substitution errors" ([OCRmyPDF v17 notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md)).

Regulasi bergerak ke arah yang sama:
- BSI TR-03138 Jerman melarang pattern matching, termasuk soft pattern matching, untuk scan yang relevan secara hukum sejak 16 Maret 2015. Sumber berbeda pendapat apakah JBIG2 lossless ikut terdampak ([PDF Association](https://www.pdfa.org/german-tr-resiscan-bans-lossy-jbig2-for-legally-significant-content/); [PDF Tools](https://www.pdf-tools.com/pdf-knowledge/is-jbig2-soon-banned)).
- Aturan digitalisasi NARA hanya menerima Deflate atau JPEG 2000 lossless/"visually lossless" hingga 20:1. JBIG2 dan JPEG lossy tidak termasuk ([36 CFR 1236.48](https://www.law.cornell.edu/cfr/text/36/1236.48)).

### Batas optimizer OCRmyPDF

OCRmyPDF 17.15.1 (2026-12-06, MPL-2.0) adalah rujukan pipeline scan yang paling matang, tetapi optimizer-nya lebih terbatas daripada namanya ([optimize.py](https://github.com/ocrmypdf/OCRmyPDF/blob/main/src/ocrmypdf/optimize.py)):
- `-O1` (default) bersifat lossless: gambar 1-bit menjadi CCITT G4, atau JBIG2 generic bila `jbig2` tersedia.
- `-O2` menambahkan re-encode JPEG kualitas 75 dan pngquant 60–80.
- `-O3` menurunkannya ke JPEG 40 dan pngquant 20–40.

Optimizer ini tidak pernah melakukan downsampling, deduplikasi resource, atau konsolidasi font. Hasil optimasi yang tidak lebih kecil dibuang ([OCRmyPDF optimizer docs](https://ocrmypdf.readthedocs.io/en/latest/optimizer.html)).

Ada tiga jebakan versi dan jalur ([v17 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md)):
- Sebelum v17.9.0, `--jpeg-quality` diam-diam diabaikan.
- Sebelum v17.10.0, pengguna Ghostscript ≥10.7.0 "silently had every JPEG lossily re-encoded at `--optimize 1`".
- Jalur PDF/A berbasis Ghostscript bisa me-rekompresi JPEG secara lossy bahkan di `-O1`.

Di Windows, aplikasi harus membawa `jbig2.exe` sendiri. jbig2enc 0.31 dan 0.32 kini menyediakan build MSVC resmi x64 dan ARM64 berlisensi Apache-2.0 ([jbig2enc releases](https://github.com/agl/jbig2enc/releases)). Tanpa itu, OCRmyPDF turun ke CCITT G4. Dokumentasi instalasi Windows-nya tidak menyebut jbig2enc maupun unpaper ([installation.md](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/installation.md)).

### MRC untuk scan berwarna

Untuk scan berwarna atau abu-abu, tuas terbesar adalah **MRC (Mixed Raster Content)**. Halaman dipecah menjadi tiga lapisan: mask 1-bit yang lossless, lapisan warna foreground, dan background yang teksnya sudah dihapus lalu di-downsample.

archive-pdf-tools (`recode_pdf`) milik Internet Archive adalah implementasi open-source yang paling teruji: "has produced over 6 million PDFs in 2021 alone" ([archive-pdf-tools](https://github.com/internetarchive/archive-pdf-tools)). Rasio kompresinya 7,1× terhadap input JP2, dan 249,9× terhadap TIFF 300 dpi warna (sekitar 100 KB/halaman). Mask-nya dibangun dari threshold Sauvola per baris OCR (k=0,1) yang di-OR-kan dengan Sauvola satu halaman (k=0,34, jendela ≈ dpi/4). Mask itu lalu di-encode dengan JBIG2 generic tanpa `-s`, sehingga tidak ada substitusi glyph ([mrc.py](https://github.com/internetarchive/archive-pdf-tools/blob/master/internetarchivepdf/mrc.py)).

Keterbatasan archive-pdf-tools ([README](https://github.com/internetarchive/archive-pdf-tools); [PyPI](https://pypi.org/project/archive-pdf-tools/)):
- berlisensi **AGPL-3.0 tanpa opsi komersial**;
- mewajibkan hOCR, jadi OCR harus jalan lebih dulu;
- mengakui bahwa recoding PDF yang sudah ada "is not well tested";
- hanya punya dokumentasi Ubuntu, meskipun wheel `win_amd64` tersedia.

Klaim vendor komersial lebih tinggi: Foxit 10–100× dibanding JPEG untuk scan warna, ABBYY hingga 8–10× ([Foxit](https://www.foxit.com/landingpage/2018/pdf-compressor/); [ABBYY](https://support.abbyy.com/hc/en-us/articles/360016544840-How-highly-compressed-MRC-PDF-export-works-in-FineReader-Engine-12)). Semuanya belum diverifikasi independen.

Kelemahan bawaan MRC: keterbacaannya hanya sebaik binarisasinya. Goresan tipis, diakritik kecil, tinta berwarna atau pensil yang tidak tertangkap mask akan jatuh ke background yang sudah di-downsample 3× dan dikompres agresif. Foxit sendiri mengakui deteksi foto "not foolproof" ([Foxit whitepaper](https://cdn01.foxitsoftware.com/pub/foxit/whitepaper/general/en_us/Not%20All%20PDF%20Compression%20is%20Created%20Equal.pdf)).

### Ukuran indikatif per halaman

Tabel berikut adalah ukuran indikatif untuk satu halaman teks A4/Letter 300 dpi. Angkanya diturunkan dari sumber di atas ditambah aritmetika, bukan diukur pada satu halaman yang sama.

| Encoding | Perkiraan per halaman | Dasar |
|---|---|---|
| 1-bit tanpa kompresi | ≈1,05 MB | 2550×3300 bit |
| Warna 24-bit tanpa kompresi | ≈25 MB | [Foxit](https://www.foxitsoftware.com/blog/converting-scanned-documents-to-compressed-pdf/) |
| CCITT G4 (lossless) | ≈25–50 KB (teks padat) | 52 KB pada 600 dpi (Langley), diskalakan kasar |
| JBIG2 generic (lossless) | sedikit di bawah G4 | DML-CZ: korpus turun ke 51% |
| JBIG2 symbol (lossy, risiko substitusi) | ≈½ G4 | Langley 26 vs 52 KB |
| MRC/DjVu warna | ≈30–100 KB | Klaim penulis DjVu; contoh IA ≈100 KB |
| JPEG warna "memadai" | ≈200–600 KB | Klaim DjVu "5–10× lebih besar" ([Bottou et al. 1998](https://leon.bottou.org/papers/bottou-98)) |

### Binarisasi dan pembersihan

Binarisasi adalah keputusan paling berisiko kedua setelah pattern matching. Studi GPO pada dokumen tua yang menguning mendapati akurasi OCR **77,12% untuk bitonal, dibanding 98,26% grayscale dan 98,27% warna**. Studi yang sama mendapati downsampling ke 300 dan 200 dpi "reduced the usable quality" ([GPO white paper](https://www.govinfo.gov/media/WhitePaper-OptimizingOCRAccuracy.pdf)). Sebaliknya, pada mikrofilm koran Australia, bitonal 93,8% dan grayscale 94% tidak berbeda nyata ([Holley 2009](https://www.dlib.org/dlib/march09/holley/03holley.html)).

Artinya, output bitonal (JBIG2/G4) hanya aman untuk halaman yang memang berisi teks hitam tajam di atas putih. Halaman dengan foto, stempel, tanda tangan, stabilo, atau tinta berwarna harus diarahkan ke MRC atau JPEG.

Pembersihan halaman (deskew, despeckle, pemutihan background) mengecilkan file, tetapi bisa ikut menghapus isi. OCRmyPDF menyarankan meninjau setiap halaman bila memakai `--clean-final` ([cookbook](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/cookbook.md)). unpaper, yang dipakai untuk opsi itu, berlisensi GPL-2.0-only dan tidak punya binary Windows ([unpaper releases](https://github.com/unpaper/unpaper/releases)).

## Batas keterbacaan: x-height 20 piksel, diverifikasi dengan OCR ulang

### Resolusi minimum

Data paling kuat soal "tetap terbaca manusia dan OCR" menyangkut ukuran glyph dalam piksel. FAQ Tesseract menyatakan ([Tesseract FAQ-Old](https://github.com/tesseract-ocr/tessdoc/blob/main/tess3/FAQ-Old.md)):
- akurasi "drops off below 10pt x 300dpi, rapidly below 8pt x 300dpi";
- pada 10 pt × 300 dpi, x-height sekitar 20 piksel;
- di bawah 10 piksel, "very little chance of accurate results";
- di bawah sekitar 8 piksel, teks dibuang sebagai noise;
- model LSTM juga memburuk bila x-height di atas ~30 piksel.

Dari angka itu, x-height (piksel) ≈ ukuran poin × dpi / 150:

| Resolusi | x-height teks 10 pt | x-height teks 8 pt | Prospek OCR |
|---|---|---|---|
| 300 dpi | ≈20 px | ≈16 px | Baik |
| 200 dpi | ≈13 px | ≈11 px | Marginal, umumnya masih terbaca manusia |
| 150 dpi | ≈10 px | ≈8 px | Ambang gagal; catatan kaki hilang |
| 100 dpi | ≈7 px | ≈5 px | Gagal |

Uji ISRI 1995 memberi angka empiris. Menurunkan resolusi dari 300 ke 200 dpi menaikkan jumlah error sekitar **50% pada surat bisnis, 75% pada majalah, dan 200% pada koran berbahasa Spanyol**. Naik ke 400 dpi hampir tidak menambah akurasi ([ISRI 1995](https://raw.githubusercontent.com/tesseract-ocr/docs/master/AT-1995.pdf)). Pedoman FADGI 2023 juga menetapkan 300 ppi untuk dokumen bintang-3 dan untuk catatan tekstual modern NARA ([FADGI 2023](https://www.digitizationguidelines.gov/guidelines/FADGI%20Technical%20Guidelines%20for%20Digitizing%20Cultural%20Heritage%20Materials_3rd%20Edition_05092023.pdf)).

Kebijakan resolusi yang mengikuti data ini:
- mask dan halaman bitonal tidak pernah di bawah 300 dpi;
- gambar yang berisi teks tidak di bawah 200 dpi (150 dpi hanya bila teks terkecil ≥10 pt);
- background MRC boleh turun ke ~100–150 dpi;
- tidak pernah melakukan upsampling.

### Derau, blur, dan JPEG

Studi Hegghammer pada 322 halaman buku 300 dpi menunjukkan Tesseract hanya kompetitif di halaman bersih: WER 2,6% (warna) dan 2,3% (biner). Angkanya melonjak ke **24,8% dengan blur, 70,2% dengan derau salt-and-pepper, dan 61,8% untuk citra biner yang di-blur**. Kondisi terakhir menjatuhkan semua engine, termasuk layanan cloud ([Hegghammer 2022](https://ora.ox.ac.uk/objects/uuid:0f922084-1e7a-425a-92b0-7cbc7aba7626/files/spz50gz40h)). Implikasinya langsung untuk urutan pipeline: binarisasi dilakukan pada resolusi asli, tidak pernah setelah downsampling atau blur.

Untuk JPEG 2000, Library of Congress menilai rasio 4:1–6:1 "visually lossless" dan mengadopsi 8:1 untuk koran ([Buckley, LoC 2013](https://www.digitizationguidelines.gov/still-image/documents/JP2LossyCompression.pdf)). Namun **belum ada studi terkontrol yang memetakan kualitas JPEG ke CER untuk OCR dokumen**, baik untuk Tesseract 5, PP-OCR, maupun VLM. Inilah alasan utama mengapa ambang JPEG harus dikalibrasi di mesin dan korpus milik pengguna sendiri, bukan diambil dari literatur.

### Pilihan engine OCR

Untuk OCR offline di laptop Windows tanpa GPU, pilihan realistis tinggal dua.

**Tesseract 5.5.5** (26 November 2026, Apache-2.0):
- Mendukung bahasa Indonesia (`ind`). Model tessdata_fast-nya hanya **1,1 MB**, ditambah 3,9 MB untuk `eng` ([Tesseract Data Files](https://tesseract-ocr.github.io/tessdoc/Data-Files.html); [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast)). Model resminya bertanggal 2017.
- Rilis 5.5.3–5.5.5 memperbaiki total **28 security advisory** yang dipicu gambar atau model yang dibuat khusus ([Tesseract releases](https://github.com/tesseract-ocr/tesseract/releases)).
- Installer Windows UB Mannheim masih di 5.5.3 ([UB Mannheim wiki](https://github.com/UB-Mannheim/tesseract/wiki)). Inspeksi lokal 12 Desember 2026 menemukan sertifikat penandatangan installer itu kedaluwarsa sejak 2023-12-10, sehingga Windows menolak tanda tangannya ([installer 5.5.3](https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe)). Aplikasi harus membawa build 5.5.5 sendiri.

**PP-OCR lewat RapidOCR/ONNX Runtime** (Apache-2.0):
- PP-OCRv6 small berjalan 0,59–0,61 detik per gambar di CPU Xeon server dengan OpenVINO atau ONNX Runtime (angka vendor) ([PP-OCRv6 docs](https://www.paddleocr.ai/latest/en/version3.x/algorithm/PP-OCRv6/PP-OCRv6.html)).
- Model Latin PP-OCRv5 mencantumkan bahasa Indonesia menurut ringkasan dokumentasinya, belum diverifikasi langsung ([PP-OCRv5 multilingual](https://www.paddleocr.ai/latest/en/version3.x/algorithm/PP-OCRv5/PP-OCRv5_multi_languages.html)).
- OCRmyPDF 17.14.0 sudah memasukkannya sebagai engine opsional ([OCRmyPDF releases](https://github.com/ocrmypdf/OCRmyPDF/releases)).

OCR berbasis VLM kini memuncaki benchmark: PaddleOCR-VL-1.8 (0,9B parameter) mencetak 97,43 di OmniDocBench v1.6 ([OmniDocBench](https://github.com/opendatalab/OmniDocBench)). Kendalanya untuk aplikasi ini:
- data CPU yang ada menunjukkan sekitar 30–40 detik per halaman;
- olmOCR mensyaratkan GPU NVIDIA ≥12 GB ([olmOCR](https://github.com/allenai/olmocr));
- weights Surya dibatasi untuk pemakaian komersial ([Surya](https://github.com/datalab-to/surya));
- TextRecognizer milik Windows AI hanya berjalan di perangkat ber-NPU ([MS Learn](https://learn.microsoft.com/en-us/windows/ai/apis/text-recognition)).

Untuk v1, kombinasi yang paling bisa dipertanggungjawabkan: Tesseract `ind+eng` sebagai default, RapidOCR sebagai mode akurasi tinggi.

### Urutan kerja: OCR dulu, baru kompres

Satu prinsip menyederhanakan banyak hal: **OCR dilakukan dari gambar berkualitas penuh, baru kemudian dikompres.** Dengan begitu kemampuan pencarian teks tidak bergantung pada kompresi gambar.

- Tesseract menulis teks tak terlihat dengan render mode 3 dan GlyphLessFont ([pdfrenderer.cpp](https://github.com/tesseract-ocr/tesseract/blob/main/src/api/pdfrenderer.cpp)).
- Sejak 17.0.0, OCRmyPDF memakai renderer fpdf2 per kata sebagai default. Renderer sandwich bisa membuat kata menempel di PDF.js dan Preview.
- OCRmyPDF menyediakan `--mode skip/redo/force`, dan bisa menghasilkan PDF/A tanpa Ghostscript lewat `--pdfa-backend internal` ([OCRmyPDF Advanced](https://ocrmypdf.readthedocs.io/en/latest/advanced.html)).

Jebakannya justru ada di tahap verifikasi. Text layer tak terlihat tetap utuh meskipun gambarnya sudah tidak terbaca. Membandingkan text layer sebelum dan sesudah kompresi tidak cukup: **gambar hasil kompresi harus di-OCR ulang**.

### Gerbang OCR

Belum ada standar yang menetapkan selisih CER (ΔCER) yang dapat diterima setelah kompresi. Preseden terdekat adalah metode Schlarb & Neudecker (2012): gambar asli dan gambar terkompresi sama-sama di-OCR, lalu hasilnya dibandingkan tanpa ground truth ([IS&T Archiving 2012](https://library.imaging.org/archiving/articles/9/1/art00055)). Target akurasi praktis yang dipakai lembaga adalah 99% (GPO) dan 98–99% sebagai "good" (Holley) ([GPO](https://www.govinfo.gov/media/WhitePaper-OptimizingOCRAccuracy.pdf); [Holley](https://www.dlib.org/dlib/march09/holley/03holley.html)).

Skor confidence OCR tidak bisa dijadikan gerbang. Holley mencatat perangkat lunak OCR "doesn't know whether any character is correct". Makalah NLP4DH 2023 tidak menemukan ambang confidence yang menghasilkan akurasi kata di atas ~95% ([NLP4DH 2023](https://aclanthology.org/2023.nlp4dh-1.20.pdf)).

Gerbang yang masuk akal berikut adalah sintesis rekayasa, bukan standar yang sudah terbit:
1. Render halaman asli dan halaman hasil pada 300 dpi.
2. OCR keduanya dengan engine dan model yang sama.
3. Normalisasi Unicode pada kedua teks.
4. Terima hasil bila:
   - ΔCER ≤0,5 poin persentase untuk dokumen hukum/keuangan, atau ≤1,0 pp untuk dokumen umum;
   - ΔWER ≤2 pp;
   - **tidak ada satu pun token angka yang berubah**. Gerbang terakhir ini yang menangkap substitusi ala Xerox, yang tidak terlihat oleh mata maupun oleh skor confidence.

Alat pendukungnya berlisensi permisif: RapidFuzz untuk Levenshtein, jiwer untuk WER/CER, dan dinglehopper untuk laporan selisih berbasis ground truth ([RapidFuzz](https://rapidfuzz.github.io/RapidFuzz/Usage/distance/Levenshtein.html); [jiwer](https://github.com/jitsi/jiwer); [dinglehopper](https://github.com/qurator-spk/dinglehopper)).

Untuk halaman born-digital, gerbangnya lebih sederhana: teks hasil ekstraksi harus identik. Halaman dengan lebih dari 10% karakter U+FFFD diperlakukan sebagai halaman yang butuh OCR, mengikuti heuristik `analyze_page` di PyMuPDF4LLM ([PyMuPDF4LLM](https://pymupdf.readthedocs.io/en/latest/pymupdf4llm/ocr-plugins.html)).

## Permintaan pengguna berpusat pada kompres, merge, dan PDF→Word

### Peta pesaing

Pesaing open-source terdekat sudah sangat lengkap:
- **Stirling-PDF v3.5.0** (sekitar 98,7 ribu bintang GitHub) punya sekitar 57 entri di pemilih tool dokumentasinya. Hitungan resminya sendiri tidak konsisten: "50+", "60+", dan "100+" ([GitHub](https://github.com/Stirling-Tools/Stirling-PDF); [Docs: Tools](https://docs.stirlingpdf.com/Tools/)).
- **BentoPDF v2.8.12** (AGPL) menawarkan sekitar 110 tool di browser. Engine AGPL-nya dimuat dari CDN jsDelivr saat runtime ([BentoPDF](https://github.com/alam00000/bentopdf)).
- **PDF24** punya sekitar 126 tool web ([PDF24 all tools](https://tools.pdf24.org/en/all-tools)).

Model bisnis yang paling mirip dengan target adalah **PDF24 Creator 11.36.1**: gratis untuk pemakaian pribadi dan komersial, offline ("Files remain locally on your PC"), hanya Windows, tersedia sebagai MSI, dan punya menu konteks Explorer ([PDF24 Creator](https://tools.pdf24.org/en/creator)). Di segmen komersial, PDF-XChange Editor 11.1.2.0 mencantumkan 402 fitur, 257 di antaranya gratis ([PDF-XChange](https://www.pdf-xchange.com/product/pdf-xchange-editor)). Pembeda kelas profesionalnya adalah preflight, validasi PDF/A, Bates numbering, tanda tangan sertifikat dengan timestamp/LTV, compare, dan pemeriksa aksesibilitas.

### Data permintaan

Data permintaan cukup konsisten, walau sebagian besar dilaporkan vendor:
- Smallpdf menyebut fitur paling banyak dipakai adalah kompresi (**34%**), e-sign (19%), dan PDF ke Word (16%). Metodenya tidak dijelaskan ([Smallpdf statistics](https://smallpdf.com/pdf-statistics)).
- Estimasi Ahrefs: "pdf to word" ≈4,0 juta pencarian per bulan ([Ahrefs](https://ahrefs.com/websites/pdf.io)); "merge pdf" ≈1,7 juta dan "compress pdf" ≈1,6 juta ([Ahrefs](https://ahrefs.com/websites/pdf24.org)).

Di tracker open-source, permintaan teratas adalah form dan edit teks. Isu lain menunjukkan pentingnya kepercayaan ([Stirling issues](https://github.com/Stirling-Tools/Stirling-PDF/issues?q=is%3Aissue+sort%3Areactions-%2B1-desc)):

| Isu Stirling-PDF | Topik | Sinyal |
|---|---|---|
| #320 | Isi form | 57 👍 |
| #1141 | Edit teks langsung | 46 👍 |
| #2974 | Mematikan ajakan "Upgrade to Pro" | 32 👍 |
| #3283 | Tracking pixel yang tetap mengirim data | 21 👍 |
| #2487 | "Installation freezes Windows 10" | 104 komentar (isu paling ramai) |

Kesimpulannya: aplikasi Windows yang ringan, offline sungguhan, tanpa telemetri default, dan tanpa login punya ruang nyata. Kepercayaan bisa menjadi pembeda, tidak harus lewat jumlah tool.

### Cakupan engine open-source

Hasil pemetaan fitur menunjukkan stack permisif bisa menutup sekitar 85–90% inventaris fitur tanpa AGPL (estimasi dari pemetaan, bukan hitungan formal):

| Engine | Versi / lisensi | Peran |
|---|---|---|
| qpdf | Apache-2.0 | Struktur, repair, enkripsi |
| pdfcpu | v0.16.4, Apache-2.0 | merge, split, N-up, booklet, stamp/watermark, form, attachment, bookmark, cek integritas tanda tangan ([pdfcpu](https://github.com/pdfcpu/pdfcpu)) |
| PDFium | BSD/Apache | Rendering |
| Tesseract | Apache-2.0 | OCR |
| pyHanko | 0.38.2, MIT | PAdES B-B s.d. B-LTA, timestamp RFC 3161, validasi ([pyHanko](https://github.com/MatthiasValvekens/pyHanko)) |
| veraPDF | 1.30.4, opsi MPL | Validasi PDF/A dan PDF/UA ([veraPDF](https://github.com/veraPDF/veraPDF-library)) |
| LibreOffice | headless | Office→PDF |

Celah yang nyata:
- pdf2docx "no longer actively maintained by Artifex" ([pdf2docx](https://github.com/ArtifexSoftware/pdf2docx));
- belum ada konverter PDF→PowerPoint open-source yang kredibel;
- belum ada engine permisif yang matang untuk edit teks yang sudah ada.

Engine AGPL (Ghostscript, PyMuPDF, cpdf) terutama "membeli" tiga hal: kompresi lossy yang lebih baik, PDF/A lewat pdfwrite, serta redaksi dan konversi DOCX yang praktis.

### Fitur kepercayaan di tool profesional

Tool profesional menambahkan lapisan kepercayaan:
- Acrobat punya "Audit space usage", yang menampilkan porsi tiap elemen sebelum optimasi ([Adobe](https://helpx.adobe.com/acrobat/desktop/create-documents/optimize-pdfs/audit-space.html)).
- Penyimpanan non-incremental membatalkan tanda tangan digital ([PDFNet group](https://groups.google.com/g/pdfnet-sdk/c/iRjSK4U8vaA)).
- Tanda tangan visual ala pdf.js "are not legally binding" ([Mozilla](https://support.mozilla.org/kb/view-pdf-files-firefox-or-choose-another-viewer)).

## Rust layak sebagai cangkang dan orkestrator, belum sebagai engine PDF

### Popularitas bukan bukti kesiapan ekosistem

Popularitas Rust nyata:
- Survei Stack Overflow 2025: "most admired" 72% (turun dari 83% pada 2024), dengan pemakaian naik dari 12,6% ke **14,8%** responden ([SO 2025](https://survey.stackoverflow.co/2025/technology/); [SO 2024](https://survey.stackoverflow.co/2024/technology)).
- Google melaporkan kerentanan memory-safety di Android turun di bawah 20% untuk pertama kalinya pada 2025, dengan kepadatan kerentanan di kode Rust sekitar 1000× lebih rendah (angka Google sendiri) ([Google](https://blog.google/security/rust-in-android-move-fast-fix-things/)).
- Kernel Linux menyatakan Rust "no longer experimental" ([LWN](https://lwn.net/Articles/1049831/)).

Namun "admired" mengukur kepuasan orang yang sudah memakai Rust. Angka itu tidak membuktikan bahwa ekosistem PDF-nya siap. Untuk proyek ini, yang menentukan adalah kematangan library PDF, codec, dan OCR.

### Ekosistem PDF Rust per Desember 2026

Pustaka PDF dasar:
- **lopdf 0.48.0** dipakai luas (38,4 juta unduhan). Namun enkripsinya "Currently only supports PDFs encrypted with empty passwords", merge outline "not supported yet", dan repair file rusak tidak disebut ([lopdf](https://github.com/J-F-Liu/lopdf)).
- **hayro 0.10.0** adalah renderer pure-Rust yang kredibel. Namun "Providing support for document manipulation is out-of-scope", dan masih ada "many ways to trigger timeouts and OOM errors" ([hayro](https://github.com/LaurenzV/hayro)).
- **pdfium-render** harus diasumsikan tidak thread-safe, sehingga semua panggilan diserialisasi di balik mutex ([pdfium-render](https://github.com/ajrcarey/pdfium-render)).
- **mupdf-rs** berlisensi AGPL ([crates.io mupdf](https://crates.io/crates/mupdf)).
- **qpdf-rs** baru sekitar 29 bintang ([qpdf-rs](https://crates.io/crates/qpdf)).
- Pencarian crates.io untuk "pdf compress" memberi 753 hasil, tetapi tidak satu pun optimizer PDF khusus di urutan teratas ([crates.io](https://crates.io/search?q=pdf%20compress&sort=downloads)).

Codec gambar:
- **jpeg-encoder** (pure Rust) tidak punya trellis atau optimasi perseptual ([jpeg-encoder](https://crates.io/crates/jpeg-encoder)).
- Binding **mozjpeg** melaporkan error lewat panic ([mozjpeg](https://crates.io/crates/mozjpeg)).
- Turunan jpegli pure-Rust (**zenjpeg**) berlisensi AGPL ([jpegli-rs](https://crates.io/crates/jpegli-rs)).
- **libimagequant** berlisensi GPL-3.0 ([imagequant](https://crates.io/crates/imagequant)).
- **jbig2enc-rust** menjanjikan, tetapi baru berumur beberapa bulan dengan sekitar 24 ribu unduhan ([jbig2enc-rust](https://crates.io/crates/jbig2enc-rust)).
- Titik terang: **oxipng** (MIT) untuk optimasi PNG lossless.

OCR:
- **ocrs** menyatakan "currently in an early preview", hanya mengenali huruf Latin, dan "Expect more errors than commercial OCR engines" ([ocrs](https://github.com/robertknight/ocrs)).
- **ort**, binding ONNX Runtime untuk Rust, masih di 2.0.0-rc.15 ([ort](https://crates.io/crates/ort)).

### Keamanan dan performa: engine C/C++ tetap permukaan serangan utama

Nilai Rust yang sebenarnya ada di keamanan, tetapi engine C/C++ tetap menjadi permukaan serangan utama. Jumlah CVE di NVD berdasarkan kata kunci ([NVD](https://services.nvd.nist.gov/rest/json/cves/2.0?keywordSearch=Ghostscript)):

| Engine | Jumlah CVE |
|---|---|
| Ghostscript | **201** |
| Xpdf | 184 |
| PDFium | 145 |
| Poppler | 143 |
| MuPDF | 73 |
| qpdf | 20 |
| lopdf | 0 |

Rust juga tidak otomatis kebal DoS. PdfCraft, editor PDF pure-Rust, mengakui fuzzing "still turns up crashes and hangs on hostile files" ([PdfCraft](https://github.com/storytold/pdfcraft)).

Soal performa: jika Ghostscript, qpdf, PDFium, dan Tesseract yang mengerjakan beban berat, kecepatan bahasa cangkang hampir tidak relevan. Throughput dibatasi engine, dan paralelisme per halaman datang dari menjalankan beberapa proses engine. Rust baru unggul untuk kerja di dalam proses: decode/encode ribuan gambar, resampling SIMD, dan logika verifikasi.

### Cangkang desktop: Tauri

Untuk cangkang desktop, **Tauri 2.13** unggul jelas dalam ukuran. Benchmark CI Windows mencatat build kosong ≈3 MB, dibanding ≈374 MB untuk Electron ([Elanis benchmark](https://github.com/Elanis/web-to-desktop-framework-comparison)). Benchmark yang sama memperlihatkan tiga kelemahan:
- RAM release ≈313 MB vs ≈282 MB untuk Electron, karena WebView2 sendiri berbasis Chromium multi-proses;
- startup ≈658 ms vs ≈193 ms;
- waktu build release ≈236 detik vs ≈6 detik.

Survei State of Rust 2025 juga masih mencatat waktu kompilasi yang lambat sebagai masalah utama ([Rust Blog](https://blog.rust-lang.org/2026/03/02/2025-State-Of-Rust-Survey-results)). Di sisi lain, Tauri menyediakan sidecar resmi (`externalBin`) dan updater dengan tanda tangan wajib yang "cannot be disabled" ([Tauri sidecar](https://v2.tauri.app/develop/sidecar/); [Tauri updater](https://v2.tauri.app/plugin/updater/)).

Kasus nyata menguatkan pola "Tauri + engine matang":
- Aplikasi desktop Stirling-PDF memakai Tauri plus JRE dan backend Java yang menjalankan qpdf dan Ghostscript. MSI-nya 234,7 MB ([Stirling releases](https://github.com/Stirling-Tools/Stirling-PDF/releases)).
- PdfCraft (pure Rust, sekitar 22,9 ribu bintang dalam 2,5 bulan) masih alpha dengan kesiapan sekitar 55% menurut penilaian sendiri, dan sama sekali tidak menyebut fitur kompresi ([PdfCraft](https://github.com/storytold/pdfcraft)).

Alternatif Python lebih cepat dibangun, tetapi build PyInstaller rutin ditandai antivirus. Maintainer PyInstaller menutup laporan semacam itu dan menyuruh pengguna melapor ke vendor AV ([pyinstaller#6062](https://github.com/pyinstaller/pyinstaller/issues/6062)).

## Lisensi, packaging, keamanan, dan reliabilitas ikut membentuk arsitektur

### Lisensi: AGPL aman untuk pemakaian pribadi, berisiko untuk closed-source

Komponen kandidat terbagi menjadi tiga kelompok:

| Kelompok | Komponen | Catatan |
|---|---|---|
| **AGPL** | Ghostscript, MuPDF/PyMuPDF, cpdf, archive-pdf-tools | Tiga yang pertama juga dijual dengan lisensi komersial; archive-pdf-tools tidak |
| **GPL** | pngquant (GPL-3+), unpaper (GPL-2-only), veraPDF (GPL-3+ atau MPL-2+) | — |
| **Permisif / weak copyleft** | qpdf, pikepdf (MPL-2.0), OCRmyPDF (MPL-2.0), Tesseract, Leptonica, jbig2enc, PDFium, pdf.js, pdfcpu, OpenJPEG, libjpeg-turbo, jpegli, oxipng, pyHanko, Tauri | — |

Sumber: [Artifex licensing](https://artifex.com/licensing); [archive-pdf-tools LICENSE](https://github.com/internetarchive/archive-pdf-tools/blob/master/LICENSE).

Posisi Artifex jelas ([Ghostscript FAQ](https://ghostscript.com/faq)):
- "If you are going to be using Ghostscript unchanged and won't be distributing it, then you can use the AGPL release."
- Lisensi komersial diperlukan "As soon as you want to distribute Ghostscript in a closed source, proprietary environment".

Doktrin "aggregate" FSF memang menyebut pipe dan argumen command line sebagai komunikasi antarprogram yang terpisah ([GPL FAQ](https://www.gnu.org/licenses/gpl-faq.html)). Namun Artifex pernah menggugat Hancom soal lisensi Ghostscript. Gugatan itu lolos tahap mosi penolakan pada 2017 sebelum berakhir damai ([WSGR](https://www.wsgr.com/en/insights/court-ruling-supports-contractual-and-statutory-enforcement-of-open-source-software-licenses.html)). Sejak 10.01.0, Artifex juga mematikan instalasi senyap Ghostscript karena "undeniable evidence that this option has been abused" ([Artifex blog](https://artifex.com/blog/ghostscript-10.01.0-disabling-silent-install-option)).

### Packaging Windows: engine tidak ada yang ditandatangani

Packaging Windows menyimpan banyak jebakan kecil. Inspeksi lokal pada 12 Desember 2026 menemukan:
- installer Ghostscript 10.08.1 ditandatangani Artifex, tetapi `gswin64c.exe` dan `gsdll64.dll` di dalamnya **NotSigned** dan membutuhkan runtime VC++ ([gs10081w64.exe](https://github.com/ArtifexSoftware/ghostpdl-downloads/releases/download/gs10081/gs10081w64.exe));
- zip MuPDF juga tidak ditandatangani dan tidak menyertakan runtime ([mupdf-1.28.5-windows.zip](https://github.com/ArtifexSoftware/mupdf-downloads/releases/download/1.28.5/mupdf-1.28.5-windows.zip));
- Ghostscript tidak ada di winget ([OCRmyPDF installation](https://ocrmypdf.readthedocs.io/en/latest/installation.html)).

Microsoft tidak merekomendasikan menaruh runtime VC++ di folder aplikasi (local deployment) kecuali aplikasi punya mekanisme update sendiri ([MS Learn](https://learn.microsoft.com/en-us/cpp/windows/deployment-in-visual-cpp)).

Untuk code signing ([MS Learn: code signing options](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options)):
- **EV tidak lagi melewati SmartScreen sejak 2024.**
- Azure Artifact Signing (sekitar $9,99/bulan) untuk individu hanya tersedia di AS dan Kanada.
- Microsoft Store (MSIX) gratis dan tanpa peringatan SmartScreen, karena paket di-re-sign oleh Microsoft.
- SignPath Foundation menyediakan signing gratis untuk proyek open-source yang memenuhi syarat.

Masa berlaku sertifikat code signing dipangkas menjadi **460 hari sejak 1 Maret 2026** ([CA/B Forum CSC-31](https://cabforum.org/2025/11/17/ballot-csc-31-maximum-validity-reduction)). Smart App Control di Windows 11 memblokir file tak bertanda tangan yang belum punya reputasi, termasuk helper .exe yang tidak diunduh dari internet ([MS Learn: SmartScreen](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)).

### Keamanan: sandbox SAFER Ghostscript berulang kali jebol

Riwayat kerentanan engine menegaskan perlunya isolasi:
- **Ghostscript.** Sandbox `-dSAFER` berulang kali bisa dilewati hingga RCE: CVE-2023-36664, CVE-2024-29510 (dieksploitasi di dunia nyata lewat EPS yang menyamar sebagai JPG), dan "Upload2Shell" CVE-2026-125396 yang dipicu PDF dengan font Type 1 ([BleepingComputer](https://www.bleepingcomputer.com/news/security/rce-bug-in-widely-used-ghostscript-library-now-exploited-in-attacks/); [Ostorlab](https://blog.ostorlab.co/ghostscript-upload2shell-rce-cve-2026-125396.html)). Semua CVE Ghostscript tahun 2026 baru diperbaiki di 10.08.0 ([Ghostscript CVE index](https://www.ghostscript.com/releases/cve/index.html)).
- **MuPDF.** Heap out-of-bounds write CVE-2026-3308. CERT/CC menyarankan "Isolate document rendering in a sandboxed, low-privilege process" dan menonaktifkan rendering otomatis untuk file tak tepercaya ([CERT/CC VU#951662](https://kb.cert.org/vuls/id/951662)).
- **pdf.js.** CVE-2024-4367 memungkinkan eksekusi JavaScript sembarang. Mitigasinya: set `isEvalSupported:false` ([Codean Labs](https://codeanlabs.com/blog/research/cve-2024-4367-arbitrary-js-execution-in-pdf-js/)).
- **PDFium.** Sekitar 35 CVE sepanjang 2026, yang di Chrome tertahan oleh sandbox browser. Aplikasi yang memuat PDFium di prosesnya sendiri tidak punya sandbox itu ([NVD](https://nvd.nist.gov/vuln/detail/CVE-2026-147868)).
- **qpdf.** CVE-2026-147285, DoS lewat alokasi memori raksasa, diperbaiki di 12.4.3 ([NVD](https://nvd.nist.gov/vuln/detail/CVE-2026-147285)).

OCRmyPDF sendiri menyatakan "should only be used on PDFs you trust" ([OCRmyPDF PDF security](https://ocrmypdf.readthedocs.io/en/latest/pdfsecurity.html)). Windows menyediakan primitif isolasi yang dibutuhkan:
- Job Object dengan batas memori, CPU, dan `KILL_ON_JOB_CLOSE` ([Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects));
- AppContainer untuk membatasi akses file, registry, dan jaringan ([AppContainer](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation)).

### Reliabilitas: tulis file baru, verifikasi, publikasikan secara atomik

Praktik reliabilitas terbaik sudah tersirat di dokumentasi engine:
- Model `--replace-input` qpdf: tulis ke file sementara, timpa hanya bila sukses, simpan file asli bila ada warning, dan biarkan input utuh bila ada error. Kode keluar `--check` membedakan 0 (bersih), 3 (warning) dan 2 (error). `--check` tidak menjamin isi stream bebas kesalahan ([qpdf CLI](https://qpdf.readthedocs.io/en/stable/cli.html)).
- Tanda tangan digital mencakup seluruh byte file kecuali `/Contents` melalui `/ByteRange`, jadi rewrite non-incremental pasti membatalkannya ([pyHanko](https://docs.pyhanko.eu/en/latest/lib-guide/signing.html)). OCRmyPDF karenanya tidak menyentuh PDF bertanda tangan kecuali diminta lewat `--invalidate-digital-signatures` ([OCRmyPDF PDF security](https://ocrmypdf.readthedocs.io/en/latest/pdfsecurity.html)).
- Korpus uji siap pakai: SafeDocs (sekitar 7,9 juta PDF) ([Digital Corpora](https://digitalcorpora.org/corpora/file-corpora/cc-main-2021-31-pdf-untruncated/)), manifest pdf.js (1.567 entri) ([pdf.js](https://github.com/mozilla/pdf.js/blob/master/test/test_manifest.json)), dan korpus veraPDF berlisensi CC BY 4.0 ([veraPDF corpus](https://github.com/veraPDF/veraPDF-corpus)).
- OSS-Fuzz sudah mencakup qpdf, Ghostscript, MuPDF, Tesseract, dan OpenJPEG, tetapi tidak PDFium maupun pdfcpu ([OSS-Fuzz](https://github.com/google/oss-fuzz/tree/master/projects)).

## Rekomendasi: arsitektur, tiga mode kompresi, dan gerbang verifikasi

### Arsitektur yang direkomendasikan

Arsitektur yang paling sesuai dengan data adalah **cangkang Tauri 2 dengan core Rust yang mengorkestrasi engine native matang sebagai proses terpisah**. Core Rust tidak mem-parse PDF sendiri. Tugasnya:
- mengelola antrean job;
- menjalankan pool worker (satu proses engine per tugas, dalam Job Object dengan batas memori, timeout, dan kill-on-close);
- memanggil engine dengan path absolut dan environment minimal, tanpa shell;
- menjalankan gerbang verifikasi;
- menulis file secara atomik;
- mencatat provenance.

Semua engine ditandatangani ulang dengan identitas yang sama dan dipasang di folder aplikasi. Runtime VC++ dipasang lewat redistributable resmi sebagai prasyarat installer.

Arsitektur ini adalah pola yang sudah dibuktikan Stirling-PDF, tanpa beban JRE. Dari ukuran komponennya, installer diperkirakan sekitar 40–120 MB, tergantung apakah Ghostscript dan data bahasa OCR dibundel. Angka ini estimasi, bukan hasil ukur.

| Lapisan | Pilihan v1 | Lisensi | Alasan dari data |
|---|---|---|---|
| UI | Tauri 2.13 + WebView2; installer NSIS per-user, opsional MSIX Store | MIT/Apache-2.0 | Build ≈3 MB vs ≈374 MB Electron; sidecar resmi; updater bertanda tangan wajib |
| Core | Rust: antrean, worker pool, Job Object, gerbang, atomic write, log | milik sendiri | Aman-memori untuk kode sendiri; crash engine terisolasi |
| Struktur & lossless | qpdf 12.4.3 (CLI sidecar; qpdf-rs bila matang) | Apache-2.0 | Tercepat, nol kegagalan di HexaPDF; kode keluar `--check` |
| Operasi halaman | pdfcpu 0.16.4 (satu exe statis) | Apache-2.0 | merge, split, N-up, booklet, stamp, form, attachment |
| Render, thumbnail, verifikasi | PDFium (pdfium-render + binaries bblanchon) di worker | BSD/Apache | Engine independen untuk gerbang render; tidak thread-safe, jadi multi-proses |
| Rewrite gambar yang menjaga struktur | `mutool clean` (MuPDF 1.28.x), atau rewriter Rust sendiri (qpdf/lopdf + jpegli/mozjpeg + oxipng) untuk jalur closed-source | AGPL / permisif | Satu-satunya engine OSS yang me-rewrite gambar sambil menjaga tag dan metadata |
| Mode Maksimal born-digital | Ghostscript 10.08.1, opsional dan terisolasi | AGPL | Pemangkasan terbesar, tetapi destruktif |
| Scan bitonal | jbig2enc 0.32 generic (tanpa `-s`) | Apache-2.0 | Lossless; build MSVC resmi |
| OCR | Tesseract 5.5.5 `ind+eng` (fast); RapidOCR/PP-OCR opsional | Apache-2.0 | Kecil, ada model Indonesia, word box tersedia |
| Text layer OCR | OCRmyPDF 17.15.x sebagai sidecar Python (onedir, ditandatangani) dengan `--output-type pdf` atau `--pdfa-backend internal`; jangka panjang writer Rust sendiri | MPL-2.0 | Pipeline teruji; menghindari Ghostscript |
| MRC (v1.x) | Implementasi ulang metode IA: Sauvola, mask JBIG2 generic, background JPEG | kode sendiri + Apache/BSD | archive-pdf-tools AGPL tanpa opsi komersial |
| Tanda tangan (v1.x) | pyHanko | MIT | PAdES, validasi, incremental update |
| Validasi PDF/A (v1.x) | veraPDF (opsi MPL; butuh Java) | GPL/MPL | Validasi standar industri |

Distribusi dan pembaruan:
- Untuk pengembang individu di luar AS/Kanada, jalur tanpa peringatan SmartScreen adalah Microsoft Store (MSIX). Untuk unduhan langsung, pakai sertifikat OV ($150–300/tahun, diperbarui paling lambat setiap ~15 bulan), atau SignPath bila proyeknya open-source. Peringatan "unrecognized app" tetap akan muncul beberapa minggu sampai reputasi terbentuk.
- Auto-update adalah fitur keamanan. PDFium mengikuti irama CVE Chrome, dan Ghostscript dirilis karena alasan keamanan berulang kali.
- Engine besar (LibreOffice, veraPDF/Java, Ghostscript) sebaiknya menjadi paket unduhan opsional, bukan isi installer inti.

### Pipeline kompresi per mode

Pipeline memakai tiga mode yang terlihat oleh pengguna, ditambah satu daftar teknik yang dikecualikan. Setiap mode diawali pre-flight dan diakhiri gerbang verifikasi (bagian berikutnya).

Prinsip utamanya adalah **tangga parameter adaptif**. Karena belum ada kurva JPEG→CER yang terbit, mode Seimbang dan Maksimal mencoba beberapa kandidat parameter dari yang terkecil, lalu mengambil kandidat pertama yang lolos semua gerbang. Contoh tangga untuk gambar berisi teks:
1. 150 dpi, q60
2. 150 dpi, q75
3. 200 dpi, q75
4. 225 dpi, q85
5. Lossless

Kegagalan selalu mundur ke hasil yang lebih aman, per halaman bila perlu, dan akhirnya ke file asli.

| Mode | Born-digital | Halaman scan | Ekspektasi menurut data | Kapan dipakai |
|---|---|---|---|---|
| **Aman** (lossless) | qpdf `--object-streams=generate --compress-streams=y --recompress-flate --compression-level=9`; dedup stream identik (`mutool clean -gggz`); tanpa opsi `--remove-*`; Zopfli hanya sebagai opsi lambat | Gambar 1-bit ke JBIG2 generic, atau G4 bila jbig2 tidak ada | 0–25% ([HexaPDF](https://hexapdf.gettalong.org/documentation/benchmarks/optimization.html)) | Dokumen hukum, arsip, PDF/A |
| **Seimbang** (default) | `mutool clean --structure=keep -m`: gambar warna/abu target 200 dpi, threshold 1,5×, JPEG q75–80 dengan 4:4:4; gambar bitonal lossless ≥300 dpi; hanya diganti bila lebih kecil; lalu tahap Aman | OCR lebih dulu dari gambar asli; halaman teks murni ke JBIG2 generic 300 dpi; halaman campuran ke JPEG ≥200 dpi lewat tangga + gerbang OCR | 40–60% untuk dokumen kantor berfoto (Stirling −42%/−55%); teks murni ~0–1% | Mayoritas dokumen |
| **Maksimal** | Tangga Ghostscript 10.08.1 dengan parameter eksplisit (Bicubic, QFactor 0,4 dengan 4:4:4, passthrough JPEG/JPX, `EmbedAllFonts`, ObjStms; 150→200→225 dpi). Hanya untuk file tanpa form, tag, atau tanda tangan; selain itu memakai tangga mutool | v1: tangga JPEG/grayscale + JBIG2 generic. v1.x: MRC (mask lossless pada dpi asli ≥300, background ÷3 dalam JPEG, foto sebagai "HQ page") | Hingga ~80–95% untuk file kaya foto (GS −94,8% pada 1 file); MRC 5–10× vs JPEG (klaim vendor) | Salinan akses, lampiran email |
| **Dikecualikan** | `/screen` apa adanya, un-embed font, JXL, Brotli, JPX baru | JBIG2 symbol/pattern matching, sintesis glyph ala ClearScan, binarisasi setelah downsampling | — | — |

Parameter Ghostscript di mode Maksimal mengikuti set eksplisit hasil sintesis dokumentasi, bukan preset. Mono di-downsample paling rendah ke 300 dpi, karena re-encode 100 dpi terbukti merusak goresan. `ColorConversionStrategy=LeaveColorUnchanged`, dan versi di bawah 10.07.0 ditolak karena bug ToUnicode ([VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html); [OCRmyPDF v17 notes](https://ocrmypdf.readthedocs.io/en/latest/releasenotes/version17.html)).

Setiap file hasil diberi metadata XMP yang mencatat engine, versi, parameter, dan status "lossy: ya/tidak".

### Gerbang verifikasi sebelum file dipublikasikan

| Gerbang | Pemeriksaan | Lolos jika | Jika gagal |
|---|---|---|---|
| **G0 Pre-flight** | `qpdf --check`, `--is-encrypted`, `--requires-password`; deteksi `/ByteRange` (tanda tangan), XMP `pdfaid`, `/XFA`, AcroForm, StructTreeRoot, jumlah outline dan link; inventaris gambar per filter; klasifikasi halaman (teks terlihat vs render mode 3, U+FFFD >10%) | Bukan gerbang lolos/gagal, melainkan routing | Bertanda tangan: tolak kecuali pengguna setuju pembatalan. Terenkripsi sertifikat: read-only. Ada form, tag, atau XFA: jangan dikirim ke Ghostscript. PDF/A: peringatan, lalu validasi ulang |
| **G1 Struktur** | `qpdf --check` atas output | Kode keluar 0 (3 = tinjau) | Kode 2: tolak |
| **G2 Render** | Semua halaman di-render dengan PDFium (engine yang berbeda dari penulis file) dalam batas waktu; jumlah halaman, box, dan rotasi sama | Tanpa error atau timeout | Mundur ke tingkat sebelumnya |
| **G3 Teks born-digital** | Teks hasil ekstraksi per halaman setelah normalisasi NFC, spasi, dan ligatur | Identik | Mundur (menangkap bug ToUnicode dan ligatur) |
| **G4 OCR raster** | OCR halaman asli vs hasil pada 300 dpi, engine dan model sama | ΔCER ≤0,5 pp (ketat) / ≤1,0 pp (umum); ΔWER ≤2 pp; **0 token angka berubah**; di atas noise floor | Naik satu anak tangga (dpi/kualitas), atau pertahankan gambar asli halaman itu |
| **G5 Preservasi** | Jumlah link, outline, field form, elemen struktur, attachment; keberadaan XMP | Sama, kecuali mode memang meratakan | Mundur |
| **G6 Ukuran** | Ukuran output vs input | Lebih kecil secara berarti (ambang dikalibrasi lokal) | Simpan hasil tingkat sebelumnya atau file asli |
| **G7 Standar** | veraPDF bila file mengklaim PDF/A | Valid | Peringatan dan mundur |
| **Publikasi** | Tulis file sementara di volume yang sama, rename atomik ke nama baru ("nama (compressed).pdf"), laporan per job | — | File asli tidak pernah ditimpa secara default |

Biaya G4 kira-kira menggandakan waktu proses. Untuk menekannya, OCR penuh dijalankan pada sampel: halaman pertama, halaman acak, dan semua halaman yang berisi angka atau font kecil.

API Win32 untuk rename atomik (`ReplaceFileW` atau `MoveFileExW` dengan `MOVEFILE_WRITE_THROUGH`) belum diverifikasi dari sumber primer dan perlu diuji.

### Vonis Rust

**Rust layak dan direkomendasikan untuk proyek ini, dengan batasan peran yang tegas.** Pakai Rust sebagai cangkang Tauri dan sebagai orkestrator: antrean job, isolasi proses, gerbang verifikasi, I/O atomik, dan akhirnya rewriter gambar in-process. Jangan pakai Rust sebagai pengganti engine PDF, kompresi, atau OCR, karena per Desember 2026 data menunjukkan:
- tidak ada optimizer pure-Rust yang siap produksi;
- lopdf terbatas pada enkripsi dengan password kosong;
- hayro hanya bisa membaca;
- ocrs masih preview dan hanya mengenali huruf Latin;
- jbig2enc-rust baru berumur beberapa bulan.

Popularitas Rust membantu di tooling dan bantuan AI coding, tetapi tidak menggantikan kematangan qpdf, Ghostscript, atau Tesseract. Biaya yang harus diterima: build release ≈4 menit di CI dan kompleksitas FFI di Windows. Biaya itu sepadan bila kode Rust dibatasi pada lapisan tipis yang teruji.

Alternatif yang jujur:
- Jika waktu rilis lebih penting daripada segalanya, Tauri dengan sidecar Python (pikepdf + OCRmyPDF) adalah jalur tercepat menuju kualitas yang sudah terbukti, dengan risiko false positive antivirus.
- Opsi .NET belum diteliti mendalam.
- Stack pure Rust layak ditinjau ulang dalam 12–24 bulan.

### Prioritas fitur v1 dan sesudahnya

| Prioritas | Fitur | Engine (lisensi) | Dasar data |
|---|---|---|---|
| **v1** | Kompres tiga mode + laporan verifikasi per file | qpdf, mutool/GS, jbig2enc, OCR | Kompresi 34% pemakaian Smallpdf; ±1,6 juta pencarian per bulan |
| **v1** | Merge (bookmark dipertahankan), split (rentang, ukuran, bookmark) | pdfcpu (Apache-2.0) | ±1,7 juta pencarian; Stirling #1804 |
| **v1** | Atur halaman dengan thumbnail: urutkan, putar, hapus, ekstrak, sisipkan | PDFium + pdfcpu | Tier-1 di semua pesaing |
| **v1** | OCR searchable PDF (`ind+eng`), skip/redo | Tesseract 5.5.5 + OCRmyPDF (MPL-2.0) | Fondasi gerbang G4 |
| **v1** | Gambar→PDF, PDF→gambar | PDFium; writer krilla/pdf-writer (MIT/Apache) atau img2pdf (LGPL) | Tier-1 Smallpdf/PDF24 |
| **v1** | Proteksi/buka password AES-256, izin, metadata (lihat/ubah/hapus), repair | qpdf, pdfcpu | Ada di semua pesaing |
| **v1** | Batch + laporan job, viewer dasar, tanpa telemetri | Core Rust, PDFium | Isu Stirling #3283, #2487 |
| **v1.x** | MRC untuk scan berwarna (mode Maksimal) | Implementasi sendiri + jbig2enc | Tuas 5–10× vs JPEG (klaim vendor) |
| **v1.x** | Watermark, nomor halaman, header/footer, Bates, N-up, booklet, crop, resize | pdfcpu | Standar pesaing; Bates pembeda pro |
| **v1.x** | Isi AcroForm, tanda tangan visual + digital (PAdES), validasi tanda tangan | pdfcpu/PDFium, pyHanko (MIT) | Form = permintaan #1 (57 👍) |
| **v1.x** | Compare visual/teks, PDF/A + veraPDF, sanitize, flatten | PDFium + diff, OCRmyPDF internal, veraPDF | Pembeda profesional |
| **v1.x** | Menu konteks Explorer, watch folder, Office→PDF (paket opsional LibreOffice) | Kustom, LibreOffice 26.8 | PDF24 Creator punya; MSIX melarang shell extension in-process |
| **Nanti** | Edit teks yang ada, buat form, redaksi sejati | Belum ada engine permisif yang matang; PyMuPDF (AGPL) | Permintaan #2 (46 👍) tetapi berisiko |
| **Nanti** | PDF→Word/Excel, PDF→Markdown, terjemahan, AI lokal | pdf2docx (tidak dirawat), Camelot, docling/markitdown | Permintaan tinggi, kualitas OSS lemah |
| **Tidak direncanakan** | PDF→PowerPoint, JBIG2 lossy | Tidak ada OSS kredibel / risiko substitusi | — |

### Implikasi lisensi per skenario

| Komponen | Pemakaian pribadi/internal | Distribusi open-source gratis | Distribusi closed-source/komersial |
|---|---|---|---|
| qpdf, pdfcpu, PDFium, Tesseract, Leptonica, jbig2enc, OpenJPEG, libjpeg-turbo, jpegli, oxipng, pyHanko, Tauri (permisif) | Bebas | Sertakan teks lisensi dan NOTICE, termasuk lisensi dependensi PDFium | Bebas, dengan kewajiban notice yang sama |
| OCRmyPDF, pikepdf, LibreOffice (MPL-2.0) | Bebas | Copyleft tingkat file: modifikasi file MPL harus dibuka | Boleh; hanya file MPL yang dimodifikasi yang wajib dibuka |
| Ghostscript, mutool, cpdf (AGPL, proses terpisah) | Bebas; Artifex: "unchanged and won't be distributing" boleh | Boleh bila aplikasi berlisensi AGPL/GPLv3-kompatibel; kirim teks lisensi dan source persis versi yang dibundel | Menurut FAQ Artifex wajib lisensi komersial. Argumen agregasi FSF berisiko (preseden Hancom). Opsi: beli lisensi, minta pengguna memasang sendiri, atau keluarkan dari bundel dan pakai rewriter Rust sendiri |
| PyMuPDF, archive-pdf-tools (AGPL, in-process) | Bebas | Aplikasi harus AGPL-kompatibel | Tidak layak: PyMuPDF hanya lewat lisensi komersial Artifex; archive-pdf-tools tidak punya opsi komersial |
| pngquant (GPL-3+), unpaper (GPL-2-only) | Bebas | Kirim source atau penawaran source | Hindari; pngquant punya lisensi komersial |
| Installer: NSIS / Inno Setup / WiX v6 | — | Gratis | NSIS (zlib) gratis; Inno meminta pembelian bila pendapatan >$5.000; WiX v6 OSMF bila pendapatan ≥$10.000 ([FireGiant](https://docs.firegiant.com/wix/osmf/); [jrsoftware](https://jrsoftware.org/isorder.php)) |

Rekomendasi praktis: tetapkan jalur lisensi sebelum menulis kode.
- **Untuk pemakaian pribadi atau rilis open-source**, lisensikan aplikasi sebagai GPL-3.0 atau AGPL-3.0. Dengan itu mutool dan Ghostscript bisa dibundel secara sah, dengan source persis setiap binary yang dibundel ikut dihosting.
- **Bila closed-source adalah kemungkinan nyata**, bangun abstraksi engine sejak hari pertama. Core harus berfungsi penuh dengan qpdf, pdfcpu, PDFium, Tesseract, dan jbig2enc, sementara MuPDF dan Ghostscript menjadi plugin yang dipasang pengguna sendiri atau dibeli lisensinya.

Ini analisis, bukan nasihat hukum.

### Pertanyaan terbuka yang harus dijawab dengan benchmark lokal

Sebelum mengunci default, bangun korpus lokal 100–300 file yang mewakili pemakaian nyata: dokumen kantor born-digital, PDF hasil print browser, scan surat berstempel dan bertanda tangan, scan abu-abu dan berwarna, tabel angka, file hasil merge, PDF bertanda tangan, PDF terenkripsi, dan PDF dengan form. Tambahkan subset manifest pdf.js dan korpus veraPDF untuk regresi.

| # | Pertanyaan | Mengapa belum terjawab | Cara uji lokal | Keputusan yang ditentukan |
|---|---|---|---|---|
| 1 | Kurva ukuran vs ΔCER untuk qpdf, mutool clean, Ghostscript eksplisit, dan `/ebook` | Tidak ada benchmark independen pada korpus yang sama dengan metrik OCR | Jalankan keempatnya; ukur byte, ΔCER, ΔWER, token angka, dan hasil G3/G5 | Engine default mode Seimbang dan Maksimal |
| 2 | Kualitas JPEG (95/85/75/60/50/40) × dpi (300/200/150) × warna/abu vs ΔCER Tesseract 5.5.5 `ind+eng` | Tidak ada kurva JPEG→CER yang terbit | Sweep parameter; pilih titik paling agresif yang lolos pada persentil-95 halaman | Anak tangga awal dan ambang G4 |
| 3 | Noise floor OCR | OCR tidak stabil terhadap perubahan piksel kecil | Re-encode lossless dan render ulang pada dpi berbeda; ukur ΔCER dasar | Ambang G4 di atas noise floor |
| 4 | jpegli vs mozjpeg vs libjpeg-turbo pada gambar dokumen | Klaim 35% dari vendor; uji independen menyebut "depends on the image" | Byte pada ΔCER/SSIM yang sama; waktu encode | Encoder bawaan rewriter |
| 5 | Tesseract fast vs best untuk `ind`; RapidOCR PP-OCRv5/v6 vs Tesseract; detik per halaman di CPU pengguna | Tidak ada CER untuk model `ind`; cakupan bahasa Indonesia PP-OCRv6 belum terkonfirmasi | Ground truth 30–50 halaman; dinglehopper; ukur waktu | Engine OCR default dan mode akurasi tinggi |
| 6 | JBIG2 generic vs G4 pada scan 300 dpi; apakah `--jbig2-threshold` berpengaruh di mode generic | Data lossless 300 dpi tidak ada | Encode korpus bitonal dengan keduanya | Codec bitonal default |
| 7 | MRC: layer JPEG vs JPEG 2000; rasio dan ΔCER pada dokumen Indonesia; kompatibilitas di Edge, Acrobat, pdf.js, PDFium | Klaim 3–15× atau 5–10× belum diverifikasi; JPX hanya "partially supported" | Prototipe MRC; render di berbagai viewer | Format layer MRC |
| 8 | Apakah mutool mempertahankan form, tag, dan link; apakah GS 10.08.1 masih meratakan form | Bukti form-flattening berasal dari 2022; belum ada uji bersama | Korpus AcroForm dan tagged; hitung elemen sebelum/sesudah | Aturan routing G0 |
| 9 | Interaksi `-dPDFSETTINGS` dengan override `-d` (apakah urutan berpengaruh) | Belum diverifikasi | Bandingkan output dengan variasi urutan argumen | Template perintah Ghostscript |
| 10 | Throughput dan memori: jumlah worker optimal, file raksasa, batas memori Job Object | PDFium tidak thread-safe; belum ada data halaman/detik | Profiling 1–N worker pada file 100–1.000 halaman | Ukuran pool dan batas memori |
| 11 | Kompatibilitas engine di dalam AppContainer/token low-integrity | Tidak ada data publik | Jalankan gs, mutool, tesseract, qpdf dengan izin minimal | Tingkat sandbox |
| 12 | Perilaku Defender, SmartScreen, dan Smart App Control terhadap helper .exe yang tidak ditandatangani vs yang ditandatangani ulang | Semua engine dari upstream NotSigned | Uji di VM Windows 11 bersih dengan SAC aktif | Strategi signing dan kanal distribusi (Store vs OV) |
| 13 | Ketersediaan paket OCR Windows `id-ID` di mesin pengguna | Belum terkonfirmasi ([MS Learn](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/features-on-demand-language-fod)) | `Get-WindowsCapability -Name Language.OCR*` (butuh elevasi) | Layak tidaknya Windows.Media.Ocr sebagai fallback |
| 14 | Paritas output jbig2enc-rust dengan jbig2enc (bila ingin pure Rust) | Crate baru beberapa bulan; rasio dan fuzzing belum diverifikasi | Decode silang dengan pdf.js, PDFium, hayro; bandingkan byte | Kapan engine C bisa diganti |
| 15 | Waktu build incremental Tauri dan ukuran installer akhir | Hanya data CI build release | Ukur di mesin pengembang | Produktivitas dan target ukuran |

## Kesimpulan

Pembeda aplikasi ini sebaiknya bukan rasio kompresi terbesar. Ghostscript `/screen` sudah memberi rasio itu kepada siapa saja. Pembeda yang lebih kuat adalah **kompresi yang terbukti tidak merusak**. Setiap file keluar membawa bukti: engine dan parameter yang dipakai, ΔCER per halaman, jumlah link, form, dan outline yang dipertahankan, dan jaminan bahwa tidak ada angka yang berubah. Bukti semacam ini tidak ditawarkan pesaing web maupun desktop yang diteliti, dan gerbang OCR-ulang dengan diff angka menutup tepat celah yang dibuka kasus Xerox.

Riset ini juga menggeser letak keputusan terpenting. Pilihan bahasa pemrograman ternyata bukan keputusan teknis paling menentukan. Yang paling menentukan adalah jalur lisensi: siapa yang boleh menerima binary Ghostscript dan MuPDF menentukan engine mana yang bisa menjadi default. Dalam peta itu, Rust paling berharga di kode "penjaga gerbang" (orkestrasi, isolasi, verifikasi), bukan di codec. Karena data publik untuk titik-titik kunci seperti kurva JPEG terhadap OCR dan MRC pada dokumen berbahasa Indonesia memang belum ada, benchmark lokal di atas adalah langkah pertama sebelum menulis fitur.
