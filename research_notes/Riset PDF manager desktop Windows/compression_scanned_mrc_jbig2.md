# Maximum compression for scanned / image-heavy PDFs: MRC, JBIG2, CCITT G4, JPEG 2000, binarization and the OCRmyPDF optimizer (state as of 12 December 2026)

Research method: primary sources wherever possible. That means the OCRmyPDF docs, release notes and source code on `main`, the jbig2enc source, ChangeLog and releases, the archive-pdf-tools source, README and PyPI files, the Langley & Bloomberg Google Books JBIG2 paper, the DML-CZ JBIG2 paper, FADGI 2023, 36 CFR 1236.48 and Kriesel's Xerox page. Release dates and versions come from the GitHub and PyPI APIs, queried 2026-12-12. Vendor numbers (Foxit/LuraTech, ABBYY, DjVu authors, JBIG committee) are labeled as claims. I found no independent benchmark that compares every codec on the same 300 dpi page (see Gaps under Q4).

## Q1. OCRmyPDF optimization levels -O0 to -O3: what each one does, measured savings, changes in v15, v16 and v17 (including the removal of lossy JBIG2), and Windows status

### Takeaway
OCRmyPDF's optimizer only recodes images. The levels work as follows:
- **-O1** (default) is "lossless": 1-bit images go to CCITT G4, or to lossless JBIG2 generic-region coding if `jbig2` is on PATH, plus Flate cleanup.
- **-O2** adds JPEG re-encoding at quality 75 and pngquant at quality 60–80.
- **-O3** lowers those to JPEG 40 and pngquant 20–40, re-quantizes indexed images and uses Flate level 9.

It never downsamples, merges or deduplicates images, and it does no MRC. Lossy JBIG2 (`--jbig2-lossy`, `--jbig2-page-group-size`) was removed in **v17.0.0 (2026-01-30)** because of the risk of character substitution. The current release is **v17.15.1 (2026-12-06)**. Native Windows is supported on 64-bit only, but jbig2enc and unpaper are not part of the documented Windows install.

### Cited Findings
**Level definitions (official docs, current `main`)**
- The levels are: "-O0 Disable most optimizations"; "-O1 (default) Enables lossless optimizations, such as transcoding images to more efficient formats. Also compress other uncompressed objects in the PDF and enables the more efficient 'object streams'"; "-O2 All of the above, and enables lossy optimizations and color quantization"; "-O3 All of the above, and enables more aggressive optimizations and targets lower image quality." — [OCRmyPDF optimizer docs](https://ocrmypdf.readthedocs.io/en/latest/optimizer.html) ([source md](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/optimizer.md))
- Always-on, at every level: OCRmyPDF "will automatically replace obsolete or inferior compression schemes such as RLE or LZW with superior schemes such as Deflate, and convert monochrome images to CCITT G4. Since this is lossless, it always occurs and there is no way to disable it." — [optimizer docs](https://ocrmypdf.readthedocs.io/en/latest/optimizer.html)
- At -O1, "If a JBIG2 encoder is available, then monochrome images will be converted to JBIG2 ... OCRmyPDF does not implement JBIG2 encoding on its own." — [optimizer docs](https://ocrmypdf.readthedocs.io/en/latest/optimizer.html)
- Scope limits: the optimizer "does not perform other possible optimizations such as deduplicating resources, consolidating fonts, simplifying vector drawings". It also says "The exact type of optimizations performed will vary over time, and depend on what third party tools are installed", and "OCRmyPDF might still increase the overall file size, since it must embed information about the recognized text." — [optimizer docs](https://ocrmypdf.readthedocs.io/en/latest/optimizer.html)
- Lossy steps even at -O1: when Ghostscript makes the PDF/A (the default), "Ghostscript will optimize some images by converting them to JPEG, which are lossy. If `--output-type pdf` is used, there are no lossy optimizations." — [optimizer docs](https://ocrmypdf.readthedocs.io/en/latest/optimizer.html)

**Exact parameters (source code on `main`, matching v17.15.x)**
- `DEFAULT_JPEG_QUALITY = 75` and `DEFAULT_PNG_QUALITY = 70`. In `optimize()`, the JPEG quality is 75 if the level is below 3, otherwise 40. The PNG quality is 70 if the level is below 3, otherwise 30. — [optimize.py](https://github.com/ocrmypdf/OCRmyPDF/blob/main/src/ocrmypdf/optimize.py)
- JPEGs are re-encoded only when `options.optimize >= 2`. The one exception is files that came out of Ghostscript 10.6.x, which truncates JPEG passthrough data; those are re-encoded at lower levels too. — [optimize.py `_should_optimize_jpeg`](https://github.com/ocrmypdf/OCRmyPDF/blob/main/src/ocrmypdf/optimize.py)
- pngquant runs only at -O2 and above, with a quality range of (Q−10, Q+10). That gives 60–80 at -O2 and 20–40 at -O3. Indexed (palette) images are re-optimized only at -O3. 1-bit images are never PNG-optimized ("JBIG2 does it better"). — [optimize.py](https://github.com/ocrmypdf/OCRmyPDF/blob/main/src/ocrmypdf/optimize.py)
- Deflating JPEGs (Flate on top of DCT) uses compression level 9 at -O3 and 6 otherwise, with `FLATE_JPEG_THRESHOLD = 10000`. Per v16.12.0, Flate is no longer applied to large JPEGs "unless maximum optimization is requested". — [optimize.py](https://github.com/ocrmypdf/OCRmyPDF/blob/main/src/ocrmypdf/optimize.py); [v16 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version16.md)
- JBIG2 is now "lossless single-image encoding ... Each JBIG2 image is encoded independently using lossless compression. No symbol dictionary (JBIG2Globals) is used." The encoder call is `['jbig2', '--pdf', '-t', str(threshold), infile]`, with no `-s` (symbol mode) flag. — [optimize.py `convert_to_jbig2`](https://github.com/ocrmypdf/OCRmyPDF/blob/main/src/ocrmypdf/optimize.py); [_exec/jbig2enc.py](https://github.com/ocrmypdf/OCRmyPDF/blob/main/src/ocrmypdf/_exec/jbig2enc.py)
- The optimized file is discarded if it is not smaller ("Image optimization did not improve the file - optimizations will not be used"). — [optimize.py](https://github.com/ocrmypdf/OCRmyPDF/blob/main/src/ocrmypdf/optimize.py)
- CLI options: `--jpeg-quality Q` and `--png-quality Q` (0 = use the default; "100 is best quality ... 1 is lowest"), and `--jbig2-threshold` (default 0.85, range 0.4–0.9). `--jbig2-lossy` and `--jbig2-page-group-size` are hidden and deprecated: "The --jbig2-lossy option is deprecated and will be ignored. Lossy JBIG2 compression has been removed due to risks of ...". At -O2 and above, the tool warns if pngquant or jbig2enc is missing. — [builtin_plugins/optimize.py](https://github.com/ocrmypdf/OCRmyPDF/blob/main/src/ocrmypdf/builtin_plugins/optimize.py)
- The `-O` help string in the same file still says "To enable lossy JBIG2, see --jbig2-lossy", and the cookbook still says "Some users may consider enabling lossy JBIG2". Both are stale. — [builtin_plugins/optimize.py](https://github.com/ocrmypdf/OCRmyPDF/blob/main/src/ocrmypdf/builtin_plugins/optimize.py); [cookbook.md](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/cookbook.md)

**Lossy JBIG2 removal and its history**
- v17.0.0 release note: "**Lossy JBIG2 removed**: The `--jbig2-lossy` and `--jbig2-page-group-size` options have been removed due to well-documented risks of character substitution errors ... Only lossless JBIG2 compression is supported." — [v17 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md)
- Current JBIG2 doc: "OCRmyPDF uses JBIG2 lossless compression for bitonal (black and white) images ... preserving the exact pixel content". Lossy mode "has been removed due to the well-known risk of character substitution errors (e.g., 6/8 confusion)". The doc also says that if JBIG2 is unavailable, "lower quality CCITT encoding will be used". — [jbig2 docs](https://ocrmypdf.readthedocs.io/en/latest/jbig2.html) ([md](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/jbig2.md))
- Before v17 (v16.0.0 docs), lossy mode was "an advanced and potentially dangerous feature ... should not be used for archival purposes, should not be used when the original document is not available or will be destroyed, and should not be used when numbers present in the document are important, because there is a risk of 6/8 and 8/6 substitution errors." The same doc said "JBIG2 lossy mode does achieve higher compression ratios than any other monochrome (bitonal) compression technology", and "Due to an oversight, ocrmypdf v7.0 and v7.1 used lossy mode by default." — [OCRmyPDF v16.0.0 jbig2.rst](https://github.com/jbarlow83/OCRmyPDF/blob/v16.0.0/docs/jbig2.rst)
- v15.0.0 made the JBIG2 threshold configurable (`--jbig2-threshold`, issue 1133) and dropped 32-bit Linux wheels. — [v15 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version15.md)

**Other v16 and v17 changes that affect size or fidelity**
- v17.0.0 (2026-01-30):
  - Ghostscript became optional.
  - pypdfium2 became the preferred rasterizer.
  - A new `--output-type auto` produces PDF/A without Ghostscript when validation passes.
  - The fpdf2 text renderer was added.
  - — [v17 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md); dates from [GitHub releases](https://github.com/ocrmypdf/OCRmyPDF/releases)
- v17.6.0: `--pdfa-image-compression=auto` now picks lossless at -O0. At -O1 and above, "auto continues to defer to Ghostscript's heuristic, which may recompress images lossily. -O1 (the default level) is kept as a historical exception because coercing it to lossless can substantially bloat output." `--pdfa-image-compression=lossless` now passes JPEGs through unchanged. — [v17 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md)
- v17.9.0 fixed "`--jpeg-quality`/`--jpg-quality` having no effect on the CLI: the value was silently dropped before reaching the optimizer, which then always used its own built-in default JPEG quality". This bug existed in earlier v17 releases. — [v17 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md)
- From v16.12.0 to v17.10.0, a workaround for the Ghostscript 10.6 JPEG truncation bug forced lossy re-encoding of JPEGs even at -O1. v17.10.0 states that Ghostscript ≥10.7.0 users had "silently had every JPEG lossily re-encoded at `--optimize 1` (the default) to work around a bug their Ghostscript did not have", and fixed this. — [v16 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version16.md); [v17 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md)
- v17.5.0 added `--ghostscript-jpeg-quality` and `--ghostscript-jpeg-maxdpi`, the only DPI cap in the chain and Ghostscript-only. v17.13.0 added `--pdfa-backend {auto,ghostscript,internal}`. — [v17 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md)
- v17.15.1 (2026-12-06) fixed the pypdfium rasterizer "breaking thin strokes on 1-bit scanned pages, which cost OCR many characters on typewritten and faxed tables". It had been smoothing, then dithering. It now samples without smoothing and thresholds. — [v17 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md)

**Measured savings**
- The OCRmyPDF docs and release notes I checked give no size benchmarks. The only performance number is in v17.11.0: optimizing a 9000×9000 image went from 3.4 s to 0.6 s. — [v17 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md)
- One old user anecdote: on an 8-page B&W document, `--jbig2-lossy -O3` "halved" the size (14 MB → 7 MB). The numbers in the post are internally inconsistent. — [OCRmyPDF issue #237 (via search)](https://github.com/jbarlow83/OCRmyPDF/issues/237)

**Windows status**
- Native Windows is documented:
  - Install with `winget install tesseract-ocr.tesseract` plus `uv tool install ocrmypdf`.
  - Ghostscript must be installed manually ("not available from winget").
  - `choco install pngquant` is optional.
  - "32-bit Windows is not supported."
  - WSL and Docker are documented alternatives.
  - The Windows section does not mention jbig2enc or unpaper.
  - Cygwin: "The optional dependency 'unpaper' is currently not available under Cygwin. Without it, certain options such as `--clean` will produce an error message."
  - — [installation.md](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/installation.md) ([rendered](https://ocrmypdf.readthedocs.io/en/latest/installation.html))
- Minimum versions: Python 3.11+, Tesseract 4.1.1+, Ghostscript 9.54+ or pypdfium2, jbig2enc 0.28+ (optional), pngquant 2.12.2+ (optional), unpaper 6.1+ (optional). — [installation.md](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/installation.md)
- Windows-specific fixes:
  - v16.4.3 "Fixed attempts to use an incompatible jbig2.EXE provided by TeX Live". The code still guards against this.
  - v16.6.0 "Fixed an error that prevented JBIG2 optimization on Windows".
  - v17.7.1 fixed "a severe, Windows-specific performance regression".
  - — [v16 notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version16.md); [v17 notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md); [_exec/jbig2enc.py](https://github.com/ocrmypdf/OCRmyPDF/blob/main/src/ocrmypdf/_exec/jbig2enc.py)
- PyPI: ocrmypdf 17.15.1, license MPL-2.0, with the "Operating System :: Microsoft :: Windows" classifier. — [PyPI ocrmypdf](https://pypi.org/project/ocrmypdf/)

### Inferences
- For bitonal scans, OCRmyPDF -O1 with jbig2enc gives the same JBIG2 result as -O2 and -O3. Those levels only change JPEG and PNG (color and gray) images. So the "max compression" levers for text-only scans in OCRmyPDF are now limited to lossless JBIG2 generic coding. Generic coding cannot share symbols across a page or across pages, so it gives up the large gains of symbol mode.
- `--jbig2-threshold` is very likely a no-op now. OCRmyPDF never passes `-s`, and jbig2enc documents `-t` as the "classification threshold for symbol coder". The docs still describe it as tuning JBIG2 compression. This is a code-reading inference; verify by test.
- For trustworthiness, an app that embeds OCRmyPDF should:
  - pin a version ≥17.10 (avoids forced JPEG re-encoding, and has the working `--jpeg-quality` from 17.9); and
  - use `--output-type pdf`, `--pdfa-backend internal` or `--pdfa-image-compression=lossless` when "lossless" must really mean lossless, since Ghostscript's PDF/A path may JPEG-recompress at -O1.
- On Windows the app must ship its own `jbig2.exe` (official MSVC builds exist, see Q2) and place it on PATH ahead of TeX Live's `jbig2.exe`. Otherwise OCRmyPDF falls back to CCITT G4.
- Both are inferences from the docs above:
  - pngquant is GPL-3.0+ (see Q3 licenses), so bundling it affects distribution terms.
  - `--clean` and `--clean-final` should be treated as unavailable on native Windows unless an unpaper build is supplied.

### Gaps
- There are no official or independent benchmarks of -O1, -O2 and -O3 output size on scanned corpora. Only one ambiguous user anecdote exists.
- The exact release date of v15.0.0 was not retrieved.
- Whether a maintained native Windows unpaper build exists was not verified.
- Whether `--jbig2-threshold` affects output in generic mode was not tested empirically.

## Q2. jbig2enc: lossless generic vs lossy symbol mode, refinement, the Xerox incident, relevance of the risk, maintenance and Windows builds

### Takeaway
jbig2enc has two coding modes:
- **Default (no `-s`): lossless generic-region arithmetic coding.**
- **`-s`: symbol/text-region mode.** This is pattern matching & substitution (PM&S) built on Leptonica's classifier. It is lossy unless `-r` refinement is added, and refinement is documented to crash Acrobat.

Symbol mode works the same way as the Xerox failure (PM&S substituting similar glyphs). The risk is real for any PM&S encoder: Xerox, an Apryse/PDFNet Cyrillic case, and DML-CZ visible losses at threshold 0.85. It shrinks at higher thresholds but is not eliminated.

jbig2enc is actively maintained again:
- 0.30 (2024-12-24) raised the default symbol threshold to 0.92.
- 0.31 (2026-04-21) and 0.32 (2026-06-19) ship official Windows x64 and ARM64 MSVC builds.
- Commits continued until 2026-12-08.

### Cited Findings
**jbig2enc options and defaults (current source)**
- Usage:
  - `-s --symbol-mode: use text region, not generic coder`
  - `-t <threshold>: set classification threshold for symbol coder`
  - `-w <weight>`
  - `-r --refine: use refinement (requires -s: lossless)`
  - `-T <bw threshold>: set 1 bpp threshold (def: 200)`; `-G --global: use global BW threshold on 8 bpp images; the default is to use local (adaptive) thresholding`
  - `-a --auto-thresh`
  - `-p --pdf`
  - `-d` (TPGD)
  - `--emit-json <file>`
  - — [jbig2enc src/jbig2.cc](https://github.com/agl/jbig2enc/blob/master/src/jbig2.cc)
- Constants: `JBIG2_THRESHOLD_MIN 0.4`, `MAX 0.97`, `DEF 0.92`; `JBIG2_WEIGHT_DEF 0.5` (range 0.1–0.9); `BW_LOCAL_THRESHOLD_DEF 200`; `BW_GLOBAL_THRESHOLD_DEF 128`. — [jbig2enc src/jbig2.cc](https://github.com/agl/jbig2enc/blob/master/src/jbig2.cc)
- README "Known bugs": "The refinement coding causes Acrobat to crash. It's not known if this is a bug in Acrobat." The README also says JBIG2 "uses a number of clever tricks to get better compression than G4", Leptonica 1.74+ is required, and Windows Command Prompt does not expand wildcards (fixed for MSVC builds in 0.31). — [jbig2enc README](https://github.com/agl/jbig2enc)
- ChangeLog:
  - 0.30 (2024-12-24): "Neat symbolic threshold 0.92", "Make the weight parameter adjustable", "Add global BW threshold on 8 bpp images", "Replace vs2008 solution with CMake", Python 3 `jbig2topdf.py`.
  - 0.31 (2026-04-21): "Fix issue writing invalid jbig2 data for files that use per-page symtabs (#121)", "Add CI release workflow", "Enable wildcard globbing for MSVC built jbig2 executable".
  - 0.32 (2026-06-19): C++17, argument checks, memory-leak fixes.
  - 0.29 dates from 2017-01-30, so maintenance was dormant for about 7 years.
  - — [jbig2enc ChangeLog](https://github.com/agl/jbig2enc/blob/master/ChangeLog)
- Release assets: 0.32 ships `jbig2enc-0.32-Windows-X64-MSVC.zip` and `...-Windows-ARM64-MSVC.zip`. 0.31 also ships mingw64 and ucrt64 zips. Latest commit 2026-12-08 (a dependabot bump). `--emit-json` (glyph provenance sidecar for symbol mode, records the class and placement of every glyph) was merged 2026-10-18 (#154), after 0.32. — [jbig2enc releases](https://github.com/agl/jbig2enc/releases); [PR #154](https://github.com/agl/jbig2enc/pull/154)
- License: "Copyright (C) 2006 Google Inc. Licensed under the Apache License, Version 2.0". — [jbig2enc COPYING](https://github.com/agl/jbig2enc/blob/master/COPYING)

**Design paper (Langley & Bloomberg, Google, SPIE DRR XIV, preprint © 2006/2007)**
- Google chose symbol encoding "accepting some loss of image data. Although our compression is lossy it is not clear how much information is actually being lost". "Refinement is not used since it is costly to correct too many pixels and it makes little difference visually." — [Langley & Bloomberg, Google Books PDF paper](https://www.imperialviolet.org/binary/google-books-pdf.pdf)
- On the classifier, the paper says:
  - "for small text, character confusion can occur even using a Hausdorff distance threshold of 1". With rank Hausdorff, "0.95 or smaller results in character confusion".
  - For the correlation classifier, "Values of t = 0.8 and f = 0.6 form a reasonable compromise between accuracy and number of classes for characters with 300 ppi scans".
  - Oversegmenting (more classes) carries "relatively little penalty".
  - — [Langley & Bloomberg](https://www.imperialviolet.org/binary/google-books-pdf.pdf)
- Multi-page symbol dictionaries shrink files as the context grows. Google used a context of 16 pages in production because xpdf and Acrobat slowed down markedly with large shared dictionaries. — [Langley & Bloomberg](https://www.imperialviolet.org/binary/google-books-pdf.pdf)

**Measured risk at the default threshold (DML-CZ, 19,690 pages)**
- "In most documents the threshold value 0.85 is a sufficient guarantee of no visible loss but for documents of very poor quality, this does not suffice -- we found some visible losses for some letters using the Cyrillic alphabet. For this reason we use a threshold value 0.9 which seems to be safe." At the time, the jbig2enc default was 0.85 and the maximum was 0.9. — [Hatlapatka & Sojka, DML 2010](https://dml.cz/bitstream/handle/10338.dmlcz/702572/DML_003-2010-1_8.pdf)

**Xerox WorkCentre incident (David Kriesel, 2013)**
- Timeline:
  - Discovered 2013-07-24; Xerox informed 07-25; blog published 08-02.
  - Kriesel reproduced it with "higher" compression at 300 DPI on 08-09.
  - Xerox confirmed on 08-12 a bug about 8 years old that affected all compression modes.
  - Patches from 2013-08-22, in waves.
  - — [Kriesel, Xerox scanners/photocopiers randomly alter numbers](http://www.dkriesel.com/en/blog/2013/0802_xerox-workcentres_are_switching_written_numbers_when_scanning)
- Examples:
  - In a cost table, "The 65 became an 85".
  - A floor plan showed wrong m² values in three places.
  - In Arial 7 pt tests, many 6s became 8s.
  - — [Kriesel](http://www.dkriesel.com/en/blog/2013/0802_xerox-workcentres_are_switching_written_numbers_when_scanning)
- Affected devices: WorkCentre 232–275, 5030/5050, 51xx–58xx, 6400, 7220/7225, 75xx–78xx, and ColorQube 8700/8900/92xx/93xx. — [Kriesel](http://www.dkriesel.com/en/blog/2013/0802_xerox-workcentres_are_switching_written_numbers_when_scanning)
- Cause, per Kriesel: the pattern-matching engine wrongly treated segments as identical. He calls it "a wrong parameter setting during encoding", not JBIG2 itself. PM&S is lossy JBIG2; soft pattern matching (SPM) with refinement is lossless. — [Kriesel](http://www.dkriesel.com/en/blog/2013/0802_xerox-workcentres_are_switching_written_numbers_when_scanning); [Wikipedia JBIG2](https://en.wikipedia.org/wiki/JBIG2)
- Wikipedia: the Xerox patch "automatically disabled pattern matching", and previously scanned documents may still contain errors. PM&S "substitution errors could be made during the process if the image resolution is low"; SPM "greatly reduces substitution errors". — [Wikipedia JBIG2](https://en.wikipedia.org/wiki/JBIG2)
- Other encoders: an Apryse (PDFNet) user reported a Cyrillic "н" changed to "и" under lossy JBIG2. The suggested workaround was to adjust the matching threshold. — [Apryse community: JBIG2 Compression Issue](https://community.apryse.com/t/jbig2-compression-issue/1814)
- Vendor framing: Foxit says lossy JBIG2 "does not cause any perceptible visual degradation" but admits that "If not done well, using lossy encoding can lead to mismatched symbols and replacement of a character on the page with a different character". It describes "lossless" PM variants that store the non-common edge pixels separately. — [Foxit whitepaper "Not All PDF Compression is Created Equal"](https://cdn01.foxitsoftware.com/pub/foxit/whitepaper/general/en_us/Not%20All%20PDF%20Compression%20is%20Created%20Equal.pdf)
- Decoder security: a flaw in Xpdf's JBIG2 decoder, reused by Apple, was exploited as the zero-click "FORCEDENTRY" (Pegasus) attack. It was patched in iOS 14.8 (September 2021). — [Wikipedia JBIG2](https://en.wikipedia.org/wiki/JBIG2)

### Inferences
- jbig2enc `-s` without `-r` is the same class of algorithm (PM&S) that failed at Xerox, so it carries the same failure mode. The risk is concentrated in small text (about 7 pt or less at 300 dpi), low resolution, noisy or poor scans, and visually close glyph pairs (6/8, 0/8, 3/8, н/и, 1/l). Raising `-t` (default now 0.92, maximum 0.97) reduces but does not eliminate it. Both Langley & Bloomberg and DML found confusion near 0.85.
- The `-r` lossless refinement path is impractical for PDFs because of the documented Acrobat crash. In practice the only lossless jbig2enc mode for PDFs is generic.
- A "trust-first" app should default to generic (lossless) JBIG2. If it offers symbol mode as an expert option, it should:
  - require a high threshold (≥0.92);
  - limit symbol mode to ≥300 dpi pages;
  - use the new `--emit-json` provenance sidecar (master, post-0.32) to audit which glyph instances were merged, for example by running OCR on the original and the compressed page and flagging diffs inside merged classes;
  - never use it for numbers-heavy, legal or archival documents.
- Windows feasibility is now good: official MSVC x64 and ARM64 zips exist, and the license is Apache-2.0, which is compatible with commercial bundling.

### Gaps
- I found no published, quantified error rate (substitutions per 10⁶ glyphs) for jbig2enc symbol mode at 0.85, 0.92 or 0.97.
- No independent measurement of jbig2enc generic vs symbol size on the same 300 dpi corpus was found. Langley's numbers are 600 dpi and only cover symbol mode vs G4 and Flate.
- I did not verify whether the Acrobat refinement crash still reproduces in current Acrobat.

## Q3. MRC (Mixed Raster Content): archive-pdf-tools (recode_pdf) internals, ratios, license, dependencies, Windows feasibility; other open-source MRC/DjVu tools; commercial comparisons

### Takeaway
Internet Archive's archive-pdf-tools (`recode_pdf`, AGPL-3.0) is the most production-proven open-source MRC encoder. It claims "over 6 million PDFs in 2021" and "3–15x" compression ratios. It splits each page into three layers:
- **Mask:** 1-bit, lossless JBIG2 generic or CCITT. It is built from hOCR-guided per-line Sauvola thresholds OR'ed with a page-wide Sauvola threshold, then denoised.
- **Foreground:** the color of the text pixels, as JPEG 2000 or JPEG.
- **Background:** the page with text removed and in-painted, then downsampled, as JPEG 2000 or JPEG.

It needs hOCR, so OCR must run first. Windows wheels are on PyPI, but only Ubuntu is documented.

Commercial MRC claims:
- Foxit/LuraTech: 5–10× vs G4 for B&W, 10–100× vs JPEG for color.
- ABBYY: up to 8–10× vs JPEG.
- DjVu authors: 40–60 KB per 300 dpi color magazine page.

All of these are vendor or author claims.

### Cited Findings
**archive-pdf-tools: what it is and its status**
- MRC aims to "decompose the image into a background, foreground and mask". The mask is "losslessly compressed (typically using either JBIG2 or CCITT)". "In a PDF, this usually means the background image is inserted into a page, followed by the foreground image, which uses the mask as its alpha layer." — [archive-pdf-tools README](https://github.com/internetarchive/archive-pdf-tools)
- Claims:
  - "MRC compression of images, leading to anywhere from 3-15x compression ratios, depending on the quality setting provided".
  - "Improved compression based on OCR results (hOCR files)".
  - Hidden text layer insertion from hOCR.
  - "Reliable: has produced over 6 million PDFs in 2021 alone".
  - — [archive-pdf-tools README](https://github.com/internetarchive/archive-pdf-tools)
- README examples:
  - 9-page magazine image stack (JP2 input), `--dpi 400 --bg-downsample 3 --mask-compression jbig2`: "Compression ratio: 7.144962", at 1.16 s/page. In this example `-m 2` = MRC mode and `-t 10` = `--stop-after 10` pages, per the CLI source.
  - One 300 dpi color page from `scanimage --resolution 300 --mode Color --format tiff`, then Tesseract hOCR, then `recode_pdf -J openjpeg --bg-downsample 3`: "Compression ratio: 249.876613", at 11.40 s/page.
  - — [README](https://github.com/internetarchive/archive-pdf-tools); [bin/recode_pdf](https://github.com/internetarchive/archive-pdf-tools/blob/master/bin/recode_pdf)
- Known limitations:
  - "It is not possible to recode/compress a PDF without hOCR files."
  - Recoding an existing PDF "is not well tested".
  - `--image-mode 0` and `1` are "currently broken".
  - Planned: "Better background generation (text shade removal from the background)" and "Better compression parameter selection, I have not toyed around that much with kakadu and grok/openjpeg2000 parameters."
  - — [README](https://github.com/internetarchive/archive-pdf-tools)
- History: IA "had been using proprietary PDF compression technology for many years" (the vendor is not named). The switch to the open-source stack "was completed near the end of 2020". IA downsamples `sim_microfilm` items "to a value close to 400 dpi" when they exceed 400 dpi. — [IA doc-tools: PDF generation and compression at the Internet Archive](https://doc-tools.readthedocs.io/en/ia-test-gsod/pdf.html)
- Output is said to target "PDF/A 3b and PDF/UA compatible" files. — [PyPI archive-pdf-tools](https://pypi.org/project/archive-pdf-tools/)

**Algorithm (from source, `internetarchivepdf/mrc.py`, master = v1.5.7)**
- Binarization: `threshold_image()` uses Cython `binarise_sauvola` with k=0.34. The window is `dpi/4` (forced odd), or 51 when the DPI is unknown. — [mrc.py](https://github.com/internetarchive/archive-pdf-tools/blob/master/internetarchivepdf/mrc.py)
- hOCR-guided mask (`create_hocr_mask`):
  - For every OCR line with mean word confidence ≥20, it thresholds the line crop with Sauvola (k=0.1), and also the inverted crop.
  - It picks normal or inverted by foreground ratio and noise sigma, which handles light-on-dark text.
  - This mask is kept sharp: "We don't apply any of these blurs to the hOCR mask".
  - — [mrc.py](https://github.com/internetarchive/archive-pdf-tools/blob/master/internetarchivepdf/mrc.py)
- The whole-page threshold mask (`MIX_THRESHOLD = True`) is OR'ed in, so text the OCR missed still enters the mask. If estimated noise sigma >1.0, it is Gaussian-blurred by sigma×0.1 first. — [mrc.py](https://github.com/internetarchive/archive-pdf-tools/blob/master/internetarchivepdf/mrc.py)
- Mask denoise: `--denoise-mask {none,fast,bregman}`, default `fast` ("Denoise mask to improve compression"). — [bin/recode_pdf](https://github.com/internetarchive/archive-pdf-tools/blob/master/bin/recode_pdf)
- Foreground: non-mask pixels are filled to resemble nearby foreground (radius 3) for compressibility, with optional `--fg-downsample`. — [mrc.py](https://github.com/internetarchive/archive-pdf-tools/blob/master/internetarchivepdf/mrc.py)
- Background: mask pixels are replaced with surrounding background (radius 10), "reducing compression artifacts (thus improving quality) and at the same time making the image easier to compress", with optional `--bg-downsample`. — [mrc.py](https://github.com/internetarchive/archive-pdf-tools/blob/master/internetarchivepdf/mrc.py)
- The mask is encoded by calling `jbig2` or `jbig2 -p` with no `-s`, so it uses lossless generic coding. The CCITT path goes through PyMuPDF. — [mrc.py `encode_mrc_mask`](https://github.com/internetarchive/archive-pdf-tools/blob/master/internetarchivepdf/mrc.py)

**recode_pdf CLI defaults (v1.5.7 source)**
- Image mode: `-m/--image-mode` defaults to 2 (MRC).
- Mask: `--mask-compression {jbig2,ccitt}` defaults to jbig2.
- Image formats: `--mrc-image-format {jpeg2000,jpeg}` defaults to jpeg2000 ("JPEG2000 yields better compression and quality at the expense of computation").
- JPEG 2000 implementation: `-J {kakadu,openjpeg,grok,pillow}` defaults to pillow.
- Background flags: "Default for kakadu is '-slope 44250', default for grok/openjpeg is '-r 500'".
- Foreground flags: "kakadu '-slope 44500' ... grok/openjpeg '-r 750'".
- High-quality pages: `--hq-pages` (e.g. covers) are not downsampled and use bg `-slope 43500` / `-r 100` and fg `-slope 44500` / `-r 300`.
- Other options: `--grayscale-pdf`, `--bw-pdf`, `--downsample`, `--bg-downsample`, `--fg-downsample` (all default to no scaling), `-D/--dpi`.
- — [bin/recode_pdf](https://github.com/internetarchive/archive-pdf-tools/blob/master/bin/recode_pdf); [const.py](https://github.com/internetarchive/archive-pdf-tools/blob/master/internetarchivepdf/const.py)

**Dependencies, license, versions and Windows**
- Dependencies:
  - Python 3, PyMuPDF, lxml, scikit-image, Pillow, roman, archive-hocr-tools.
  - One of Kakadu, OpenJPEG, Grok, or jpegoptim (for JPEG).
  - jbig2enc plus PyMuPDF ≥1.19.0 for JBIG2.
  - Install docs cover Ubuntu only.
  - — [README](https://github.com/internetarchive/archive-pdf-tools)
- License: AGPL-3.0 for all code except `pdfrenderer.py`, which is Apache-2.0. — [README](https://github.com/internetarchive/archive-pdf-tools)
- PyMuPDF (pypi 2.2) is "Dual Licensed - GNU AFFERO GPL 3.0 or Artifex Commercial License". — [PyPI PyMuPDF](https://pypi.org/project/PyMuPDF/)
- Grok is AGPL-3.0. OpenJPEG is BSD-2-Clause. — [Grok LICENSE](https://github.com/GrokImageCompression/grok/blob/master/LICENSE); [OpenJPEG LICENSE](https://github.com/uclouvain/openjpeg/blob/master/LICENSE)
- PyPI versions:
  - The highest version is 1.5.7 (2025-08-20), with `win_amd64` wheels for cp310–cp313.
  - A 1.4.x line keeps releasing: 1.4.33–1.4.36 came out from 2026-10-28 to 2026-11-25, also with `win_amd64` wheels for cp310–cp313.
  - Master `const.py` says `VERSION = '1.5.7'`.
  - The GitHub repo was last pushed 2026-11-25.
  - — [PyPI archive-pdf-tools files](https://pypi.org/project/archive-pdf-tools/#files); [GitHub repo](https://github.com/internetarchive/archive-pdf-tools)

**Other open-source MRC and DjVu-like tools**
- DjVu (Bottou, Haffner, Howard, Simard, Bengio, LeCun, J. Electronic Imaging 7(3), 1998): "typical magazine page in color at 300dpi" compresses to "between 40 to 60 KB", "approximately 5 to 10 times better than JPEG" at similar subjective quality. The bi-level foreground used AT&T's JBIG2 proposal (JB2) and the background used a wavelet coder (IW44). — [Bottou et al. 1998](https://leon.bottou.org/papers/bottou-98)
- DjVu authors' pages:
  - A B&W 300 DPI page takes "5 to 30 KB", "3 to 8 times less than ... TIFF Group-IV".
  - Color pages are "30 to 100KB" at 300 dpi.
  - DjVu is about "2-3 times smaller than MRC/T.44 or TIFF/FX".
  - These are author claims, obtained via search snippets because the LeCun page refused connection.
  - — [LeCun DjVu page](https://yann.lecun.com/ex/djvu); [djvu.sourceforge.net abstract](https://djvu.sourceforge.net/abstract.html)
- DjVuLibre: the Windows installer `DjVuLibre-3.5.29_DjView-4.12_Setup.exe` is dated 2025-07-14, and the latest source is 3.5.30. — [SourceForge DjVuLibre files](https://sourceforge.net/projects/djvu/files/)
- pdfbeads (Ruby): "attempts to implement the approach typically used for DjVu books". It encodes B&W with G4 or JBIG2 via jbig2enc. Reported issues include OCR-layer alignment, crash bugs and mostly-Russian docs. The latest gem is 1.1.4 (2025-07-29), GPL-3.0-or-later. — [pdfbeads docs](https://www.rubydoc.info/gems/pdfbeads/1.1.1); [rubygems pdfbeads](https://rubygems.org/gems/pdfbeads)
- ScanTailor Advanced (community fork; the 4lex4 upstream is "no longer active"):
  - Can "split the mixed output scans into the pairs of a foreground (letters) and background (images) layer". This is an MRC-style split for downstream encoders.
  - Has MSVC Windows binaries.
  - "Scanning, optical character recognition, and assembling multi-page documents are out of scope".
  - — [ScanTailor-Advanced GitHub](https://github.com/ScanTailor-Advanced/scantailor-advanced)

**Commercial references (vendor claims)**
- Foxit (ex-LuraTech): "PDF Compressor compresses typical black and white scans by a factor of 5x-10x (compared to TIFF G4) and color scans by a factor of 10x-100x (compared to JPEG)". LuraTech was acquired by Foxit in October 2015. — [Foxit PDF Compressor page](https://www.foxit.com/landingpage/2018/pdf-compressor/); [Wikipedia LuraTech](https://en.wikipedia.org/wiki/LuraTech)
- Foxit whitepaper:
  - "compression rates of as much as 100:1 can be achieved using MRC".
  - JBIG2 lossy gives "typically between 60% and 20% of the original file size".
  - "JPEG2000 can yield compression rates that are 5 to 30 times smaller than JPEG". This last claim is implausibly high and not independently supported.
  - MRC "inherently tends to have trouble with photographs", so it needs "a good picture detection algorithm", and "no detection algorithm is foolproof".
  - — [Foxit whitepaper](https://cdn01.foxitsoftware.com/pub/foxit/whitepaper/general/en_us/Not%20All%20PDF%20Compression%20is%20Created%20Equal.pdf)
- ABBYY:
  - "Document image files are usually very large due to the background, which often takes up to 90% of the file size".
  - "The MRC technology allows for better document appearance and up to 8-10 times smaller file size than JPEG".
  - MRC in FineReader requires OCR.
  - — [ABBYY FRE 12 MRC article](https://support.abbyy.com/hc/en-us/articles/360016544840-How-highly-compressed-MRC-PDF-export-works-in-FineReader-Engine-12); [ABBYY Reduce file size](https://support.abbyy.com/hc/en-us/articles/360022234560-Reducing-the-size-of-the-PDF-document-in-FineReader-PDF)
- ABBYY known MRC side effects:
  - Users report blurry leftovers around characters the OCR missed.
  - ABBYY acknowledges slow page rendering when MRC is combined with PreciseScan.
  - — [ABBYY community: Blurry OCR leftovers in MRC PDF](https://support.abbyy.com/hc/ja/community/posts/360009092120-Blurry-OCR-leftovers-in-MRC-compressed-PDF); [ABBYY: Slow page rendering](https://support.abbyy.com/hc/en-us/articles/360016539360-Slow-page-rendering-in-PDF-files-made-with-FineReader)
- Adobe ClearScan (later "Editable text and images"):
  - Replaces scanned glyph images with synthesized vector font outlines over a downsampled background image.
  - Users report wrong or garbled words (e.g. "different" becoming "di erent") and variable file size.
  - Sources are a 2009 Adobe blog plus forum anecdotes.
  - — [Adobe blog: ClearScan is smaller](https://blog.adobe.com/en/publish/2009/05/05/better-pdf-ocr-clearscan-is-smal); [Adobe community thread](https://community.adobe.com/t5/acrobat-discussions/clearscan-no-longer-available-in-acrobat-dc/m-p/12208862)

### Inferences
- The 249.9× example is consistent with about 100 KB per page. A 300 dpi, 24-bit, uncompressed Letter TIFF is 2550×3300×3 ≈ 25.2 MB, which matches Foxit's ">25 MB". 25.2 MB / 249.9 ≈ 101 KB. Ratios against already-compressed JP2 input are much lower (7.1×). Quote ratios together with their baseline.
- The default OpenJPEG/Grok settings are very aggressive (`-r 500` background, `-r 750` foreground). Legibility rests almost entirely on the lossless full-resolution mask. MRC text is therefore as trustworthy as the binarization: there is no glyph substitution, but faint strokes, small diacritics, colored ink or pencil can fall out of the mask. Those pixels then land in a 3×-downsampled, 500:1 background and blur.
- IA mitigates this by OR'ing a page-wide Sauvola mask over the OCR-guided mask. ABBYY users see the blurry leftovers when that safety net is absent.
- For a Windows desktop app, two routes exist:
  - **Port the method:** about 600 lines of Python/Cython for mask, foreground and background, plus jbig2enc (Apache) and OpenJPEG (BSD) or Pillow's JPEG 2000.
  - **Call recode_pdf:** AGPL-3.0, and it pulls in AGPL/commercial PyMuPDF. The win_amd64 wheels suggest native use is feasible, but there is no Windows documentation and it is untested.
- A clean-room or re-implemented MRC encoder may be preferable for licensing. This is an inference, not legal advice.
- pdfbeads and didjvu are niche tools that are not Windows-oriented. DjVuLibre has a Windows installer, but its output is DjVu, not PDF. It is useful only as a reference for size.

### Gaps
- I found no independent, same-corpus benchmark of archive-pdf-tools against Foxit, ABBYY or DjVu.
- I could not determine why archive-pdf-tools publishes two parallel version lines (1.4.x in 2026, 1.5.7 in 2025). The changelog was not reviewed.
- didjvu's current status was not verified: the README fetch returned 404.
- The ITU-T T.44 text itself was not retrieved.
- Kakadu licensing terms were not verified (proprietary, kakadusoftware.com).
- Native Windows testing of recode_pdf was not done.

## Q4. Comparative size of a scanned text page (KB/page): G4 vs JBIG2 lossless and lossy vs JPEG vs JPEG 2000 vs MRC vs DjVu

### Takeaway
No independent source measures all codecs on the same 300 dpi page. The best primary measurement is Langley & Bloomberg's 161-page book at **600 dpi bitonal**: Flate 120 KB/page, **G4 52 KB/page**, **JBIG2 symbol-mode (lossy) 26 KB/page**.

At 300 dpi, the author and vendor claims put:
- DjVu bitonal pages at 5–30 KB;
- color MRC/DjVu pages at about 30–100 KB;
- "satisfactory" color JPEG at about 500 KB;
- the uncompressed color source at about 25 MB.

### Cited Findings
- **Flatland, 161 pages, 600 dpi 1-bit:** Flate 19.4 MB (120 KB/page), G4 8.5 MB (52 KB/page), JBIG2 4.2 MB (26 KB/page, symbol mode, 20-page context). Each uncompressed page is about 4 MB. Google's goal was "600-dpi, 1-bit images at the lowest possible bitrate". — [Langley & Bloomberg](https://www.imperialviolet.org/binary/google-books-pdf.pdf)
- **JBIG committee claim:** lossless JBIG2 "typically generates files 3–5 times smaller than Fax Group 4" and "2–4 times smaller than JBIG". This is the group's own press-release figure. — [Wikipedia JBIG2](https://en.wikipedia.org/wiki/JBIG2)
- **DML-CZ corpus (journal Applications of Mathematics, 19,690 pages, bitonal scans with OCR layer, made by FineReader/TeX):**
  - Whole-PDF size relative to the original: pdfJbIm (jbig2enc symbol mode, t=0.9) **79.21%**; pdfsizeopt (jbig2enc *generic* + Multivalent) **51.49%**; both **43.41%**.
  - pdf2djvu reduced sizes "on average to 28.05%". The paper calls this "half the size reduction compared to running both PDF optimizers", which suggests it means a reduction *by* 28%. They state DjVu was "smaller ... than unoptimized PDFs but not as small as the optimized ones".
  - — [Hatlapatka & Sojka 2010](https://dml.cz/bitstream/handle/10338.dmlcz/702572/DML_003-2010-1_8.pdf)
- **DjVu bitonal (author claim):** a B&W 300 DPI page is 5–30 KB, 3–8× smaller than TIFF G4. — [LeCun DjVu page (via search)](https://yann.lecun.com/ex/djvu)
- **DjVu color (author claim):** a 300 dpi color magazine page is 40–60 KB, 5–10× smaller than JPEG at similar quality. — [Bottou et al. 1998](https://leon.bottou.org/papers/bottou-98)
- **DjVu vs MRC (author claim):** 30–100 KB/page at 300 dpi color or gray, about 2–3× smaller than MRC/T.44 or TIFF/FX. — [djvu.sourceforge.net (via search)](https://djvu.sourceforge.net/abstract.html)
- **Uncompressed baseline:** "standard 300 dpi color scans create very large files—upwards of 25 MB for an uncompressed, letter-sized TIFF". — [Foxit blog](https://www.foxitsoftware.com/blog/converting-scanned-documents-to-compressed-pdf/)
- **MRC (IA):** 3–15× (claim); 7.14× vs JP2 input at 400 dpi; 249.9× vs a 300 dpi color TIFF scan. — [archive-pdf-tools README](https://github.com/internetarchive/archive-pdf-tools)
- **Commercial (claims):**
  - Foxit: B&W 5–10× vs G4; color 10–100× vs JPEG; MRC up to 100:1; lossy JBIG2 at 20–60% of the original.
  - ABBYY: MRC up to 8–10× smaller than JPEG.
  - — [Foxit](https://www.foxit.com/landingpage/2018/pdf-compressor/); [Foxit whitepaper](https://cdn01.foxitsoftware.com/pub/foxit/whitepaper/general/en_us/Not%20All%20PDF%20Compression%20is%20Created%20Equal.pdf); [ABBYY](https://support.abbyy.com/hc/en-us/articles/360016544840-How-highly-compressed-MRC-PDF-export-works-in-FineReader-Engine-12)
- **JPEG 2000 in archival use:** FADGI and NARA allow JPEG 2000 "visually lossless" up to **20:1** for masters. The FADGI 3-star newspaper profile uses JPEG 2000 "Compression rate: 20 (maximum)". — [FADGI 2023](https://www.digitizationguidelines.gov/guidelines/FADGI%20Technical%20Guidelines%20for%20Digitizing%20Cultural%20Heritage%20Materials_3rd%20Edition_05092023.pdf); [36 CFR 1236.48](https://www.law.cornell.edu/cfr/text/36/1236.48)

### Inferences
Indicative 300 dpi Letter/A4 text page. These are not measured on one page; they are derived from the sources above plus arithmetic.

| Encoding | Indicative size per page | Basis |
|---|---|---|
| Uncompressed 1-bit | ≈1.05 MB | 2550×3300 bits |
| Uncompressed 24-bit color | ≈25 MB | Foxit; 2550×3300×3 |
| CCITT G4 (lossless) | ≈25–50 KB for dense text | Langley's 52 KB at 600 dpi; G4 cost scales roughly with edge count, so about half at 300 dpi (rough inference) |
| JBIG2 generic (lossless) | somewhat below G4 | DML: pdfsizeopt's generic re-encode brought the corpus to 51% of original |
| JBIG2 symbol (lossy, multi-page) | ≈½ of G4 or less | Langley 26 vs 52 KB/page at 600 dpi; Foxit's 20–60% |
| DjVu JB2 bitonal | 5–30 KB | Author claim |
| Color MRC / DjVu (text + background) | ≈30–100 KB | DjVu claims; IA example ≈100 KB at 249.9× |
| Color JPEG "satisfactory" | ≈200–600 KB | DjVu's "5–10× larger"; Wikipedia DjVu's "500 kB" |

- For text-only pages, binarize at full resolution and use lossless JBIG2 or G4. That is already about 25× below uncompressed 1-bit and avoids glyph-substitution risk.
- For color or gray pages, MRC beats JPEG by roughly 5–10× at equal text legibility (consistent across DjVu, ABBYY and Foxit claims). It is the main lever for "maximum compression" with full legibility.
- Treat vendor "100×" figures as best-case, measured against uncompressed or high-quality JPEG baselines.

### Gaps
- I found no independent measurement of JPEG at q=50/75/90 and of JPEG 2000 at various rates on the same 300 dpi text page.
- I found no independent G4 vs JBIG2-generic (lossless) numbers at 300 dpi.
- A small in-house benchmark with jbig2enc 0.32, OpenJPEG, mozjpeg/jpegli and recode_pdf on a real 300 dpi corpus is recommended to fill this table.

## Q5. Binarization (Otsu, Sauvola, Wolf, adaptive) for text scans; when to keep grayscale or color; how tools detect page and region types

### Takeaway
For text masks and bitonal output, local adaptive methods are the standard choice:
- archive-pdf-tools uses Sauvola (k=0.34, window ≈ dpi/4).
- jbig2enc's built-in 8-bpp thresholding is local by default.
- ScanTailor Advanced added Sauvola and Wolf.
- Tesseract 5 offers Otsu (default), Adaptive Otsu and Sauvola.

Evidence on OCR accuracy is mixed: Otsu and Sauvola are often similar on clean office scans, and local methods win on uneven illumination or degraded paper.

Pages or regions with photos, signatures, stamps, colored highlights, handwriting or colored ink need grayscale or color preserved. MRC keeps color for non-text, and picture detection is "not foolproof". Detection approaches seen: OCR-guided masks (IA, ABBYY), picture detection (Foxit, ScanTailor mixed mode) and colorspace inspection (OCRmyPDF).

### Cited Findings
- archive-pdf-tools:
  - Sauvola via `binarise_sauvola` with k=0.34 page-wide and k=0.1 per hOCR line.
  - Window `dpi/4`, or 51 if the DPI is unknown.
  - Automatic choice between normal and inverted text per line.
  - Optional Gaussian pre-blur when noise sigma >1.0.
  - — [archive-pdf-tools mrc.py](https://github.com/internetarchive/archive-pdf-tools/blob/master/internetarchivepdf/mrc.py)
- jbig2enc: for 8-bpp input "the default is to use local (adaptive) thresholding" (`-T` default 200). `-G` gives a global threshold (128). `-2`/`-4` upsample before thresholding. — [jbig2enc src/jbig2.cc](https://github.com/agl/jbig2enc/blob/master/src/jbig2.cc)
- Tesseract binarizes "internally (Otsu algorithm)". "Tesseract 5.0.0 added two new Leptonica based binarization methods: Adaptive Otsu and Sauvola." — [Tesseract ImproveQuality](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html)
- OCRmyPDF exposes these through `tesseract_thresholding` (e.g. `'adaptive-otsu'`); v17 fixed the API rejecting such names. — [v17 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md)
- ScanTailor Advanced:
  - "Sauvola and Wolf binarization algorithms have been added", for use "when normalizing illumination does not help".
  - Mixed-page "Picture shape" (free or rectangular image zones).
  - Output split into a foreground (letters) layer and a background (images) layer.
  - Despeckle slider "1.0 ... cautious ... 2.0 normal ... 3.0 aggressive".
  - — [ScanTailor-Advanced](https://github.com/ScanTailor-Advanced/scantailor-advanced)
- Studies (search-level evidence, details not fully verified):
  - A 2026 paper cites Anggraeni (2023): Otsu and Sauvola gave similar OCR accuracy across noise levels. — [SJI 2026 paper](https://journal.unnes.ac.id/journals/sji/article/download/40245/8880/150288)
  - An older OCR-directed evaluation found Otsu (global) and Niblack (local) "performed, on the average, as well as the best-fixed method". — [UNLV OCR-directed evaluation of binarization](https://digitalscholarship.unlv.edu/rtds/3177)
  - A Sauvola-focused study ran pixel and OCR evaluations on more than 120 documents, using Tesseract 2.0.3, which is very old. — [DFKI/IUPR 2009](https://www-live.dfki.de/fileadmin/user_upload/import/4338_2009-IUPR-26Feb_1318.pdf)
- OCRmyPDF v17.6.0: pages drawn as 1-bit stencil masks with a gray or colored fill were previously "rasterized as 1-bit black-and-white before OCR". The rasterizer "now inspects the fill color ... and promotes the page to grayscale or full color as needed". — [v17 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md)
- OCRmyPDF v17.15.1: resampling 1-bit pages with smoothing and then dithering "scatter[ed] one-pixel strokes into dots" and cost OCR many characters. The fix thresholds instead of dithering. — [v17 release notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md)
- MRC and photos: MRC "inherently tends to have trouble with photographs ... no detection algorithm is foolproof, so in some cases it may be desirable to either increase the target MRC quality level or turn it off completely in favor of JPEG2000 compression." — [Foxit whitepaper](https://cdn01.foxitsoftware.com/pub/foxit/whitepaper/general/en_us/Not%20All%20PDF%20Compression%20is%20Created%20Equal.pdf)
- `--remove-background` in OCRmyPDF "should not be used on documents that contain color photos as it may remove them". — [OCRmyPDF cookbook](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/cookbook.md)
- FADGI 2023 requires 8-bit or more, in grayscale or color, for every documents category, including NARA's "Modern Textual Records". No bitonal profile is listed for masters. — [FADGI 2023](https://www.digitizationguidelines.gov/guidelines/FADGI%20Technical%20Guidelines%20for%20Digitizing%20Cultural%20Heritage%20Materials_3rd%20Edition_05092023.pdf)

### Inferences
- Recommended defaults:
  - Sauvola or Wolf (window ≈ dpi/4, k ≈ 0.2–0.34), or Leptonica adaptive-Otsu for full-page bitonal conversion.
  - Run binarization at native scan resolution, never after downsampling.
  - Prefer OCR on the original gray or color image, before any lossy step.
- Use bitonal-only output (JBIG2/G4) only when a page-type classifier says "text-only, near-monochrome". Signals: low saturation, bimodal histogram, no large non-text connected components. Route all other pages to MRC, or to JPEG/JPEG 2000 if MRC is rejected.
- Keep a color or gray fallback for detected photos, stamps, signatures and highlights. Such content needs the background or foreground layers at reasonable quality, or "HQ pages" (the recode_pdf `--hq-pages` concept).
- Signatures and handwriting are a special risk. Thin, light strokes may be dropped by the mask or turned into binary shapes that look altered.
- Offer a per-page "trust check": render the compressed page, re-OCR it, and diff against the OCR of the original. Flag pages where character error rate or digit sequences differ.

### Gaps
- I found no recent, rigorous benchmark of Otsu vs Sauvola vs Wolf with Tesseract 5 or LSTM OCR on modern office scans.
- No documented, open-source picture/region classifier was found specifically for MRC routing beyond ScanTailor's mixed mode and Leptonica page segmentation (the latter not researched here).

## Q6. Downsampling: what resolution stays legible and OCR-able (150 vs 200 vs 300 dpi); standards guidance

### Takeaway
Keep text and mask layers at **≥300 ppi**:
- Tesseract "works best" at ≥300 dpi.
- Accuracy drops below an x-height of about 20 px (≈10 pt at 300 dpi), and is poor below 10 px.
- FADGI 2023's 3-star and NARA's modern-records profiles are 300 ppi; 1-star is 200 ppi.

Backgrounds can be downsampled heavily. IA uses `--bg-downsample 3` on 300–400 dpi scans, so roughly 100–133 dpi backgrounds. Going to 150 dpi for the text itself puts 10 pt text at about a 10 px x-height, which is the OCR danger zone.

### Cited Findings
- "Tesseract works best on images which have a DPI of at least 300 dpi". "The quality of Tesseract's line segmentation reduces significantly if a page is too skewed." — [Tesseract ImproveQuality](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html)
- Old Tesseract FAQ, as quoted by secondary sources:
  - "Accuracy drops off below 10pt x 300dpi, rapidly below 8pt x 300dpi".
  - "At 10pt x 300dpi x-heights are typically about 20 pixels".
  - "Below an x-height of 10 pixels, you have very little chance of accurate results, and below about 8 pixels, most of the text will be 'noise removed'".
  - Community testing found the OCR error rate "most strongly correlated to the height of a capital letter in pixels".
  - — [iDigBio Technical Issues (quoting Tesseract FAQ)](https://www-new.idigbio.org/wiki/index.php/Technical_Issues); [tesseract-ocr group thread](https://groups.google.com/g/tesseract-ocr/c/Wdh_JJwnw94)
- FADGI 2023 (3rd ed.), Documents (Unbound), General Collections:
  - 1-star 200 ppi (190 minimum), 2-star 250 ppi, 3-star 300 ppi (294 minimum), 4-star 400 ppi (396 minimum).
  - Bit depth 8 / 8 / 8–16 / 16.
  - Color mode: grayscale or color at 1-star, color at 2- to 4-star.
  - — [FADGI 2023](https://www.digitizationguidelines.gov/guidelines/FADGI%20Technical%20Guidelines%20for%20Digitizing%20Cultural%20Heritage%20Materials_3rd%20Edition_05092023.pdf)
- FADGI Modern Textual Records (NARA-proposed): 300 ppi ±2%, 8 or 16 bit, gray or color. "For this category there are no star levels". JPEG 2000 visually lossless is limited to "not to exceed 20:1". — [FADGI 2023](https://www.digitizationguidelines.gov/guidelines/FADGI%20Technical%20Guidelines%20for%20Digitizing%20Cultural%20Heritage%20Materials_3rd%20Edition_05092023.pdf)
- FADGI on OCR: "FADGI three-star imaging generally produces image files capable of high quality conversion" to OCR. The 3-star newspaper profile "has been tested with OCR and found to provide excellent results". — [FADGI 2023](https://www.digitizationguidelines.gov/guidelines/FADGI%20Technical%20Guidelines%20for%20Digitizing%20Cultural%20Heritage%20Materials_3rd%20Edition_05092023.pdf)
- NARA 36 CFR 1236.48: agencies "must not transcode, or interpolate (upsample) files anywhere in the workflow". — [36 CFR 1236.48](https://www.law.cornell.edu/cfr/text/36/1236.48)
- Google Books delivered text as "600-dpi, 1-bit images ... easily readable on screen and when printed". — [Langley & Bloomberg](https://www.imperialviolet.org/binary/google-books-pdf.pdf)
- Internet Archive:
  - Microfilm above 400 dpi is downsampled "close to 400 dpi". — [IA doc-tools](https://doc-tools.readthedocs.io/en/ia-test-gsod/pdf.html)
  - README examples use `--dpi 400 --bg-downsample 3` and a 300 dpi scan with `--bg-downsample 3`. — [archive-pdf-tools README](https://github.com/internetarchive/archive-pdf-tools)
- Foxit: some converters resample 300 dpi to 150 dpi, which "can degrade the image quality if you go below 300 dpi". — [Foxit whitepaper](https://cdn01.foxitsoftware.com/pub/foxit/whitepaper/general/en_us/Not%20All%20PDF%20Compression%20is%20Created%20Equal.pdf)
- ABBYY "Compact size" mode reduces "the resolution of the pictures and page image ... to 300 dpi". — [ABBYY FineReader 16 PDF settings (via search)](https://help.abbyy.com/en-us/finereader/16/user_guide/pdf_settings)
- OCRmyPDF:
  - Rasterizes pages for OCR at the area-weighted average DPI (v15).
  - `--redo-ocr` rasterizes at 400 dpi (v17.14.2 note).
  - RapidOCR's default max side of 2000 px is "about 180 dpi for a Letter page scanned at 300 dpi".
  - — [v15 notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version15.md); [v17 notes](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/releasenotes/version17.md); [cookbook](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/cookbook.md)

### Inferences
x-height arithmetic for 10 pt text, scaling linearly from about 20 px at 300 dpi:

| Resolution | x-height | OCR outlook |
|---|---|---|
| 300 dpi | ≈20 px | good |
| 200 dpi | ≈13 px | marginal but often readable by humans |
| 150 dpi | ≈10 px | the "very little chance" threshold |

For 8 pt footnotes and fine print, 150 dpi gives about 8 px, which is unacceptable.

Recommended policy:
- Never downsample the bitonal or mask layer below 300 dpi. If the source is 400–600 dpi, consider keeping it at 300–400 dpi.
- Downsample only the MRC background, by 2–3× to about 100–150 dpi, and optionally the foreground color layer.
- Never upsample to "meet" a DPI target.
- Do not downsample at all when the source is already ≤200 dpi.

### Gaps
- The exact current text of the Tesseract minimum-size FAQ was not retrieved from an official page (it came from secondary quotes).
- Google Books and IA scan-capture DPI policies beyond the cited items were not found.
- I found no quantitative OCR CER-vs-DPI curve for Tesseract 5 or LSTM.

## Q7. Deskew, despeckle, background whitening and cleaning (unpaper, ScanTailor, OCRmyPDF --clean/--clean-final/--remove-background): effect on size and OCR

### Takeaway
Cleaning mainly helps compression by removing noise, which costs bits in G4/JBIG2 and in JPEG backgrounds. Deskew mainly helps OCR line segmentation.

Open-source tools make cleaning conservative or opt-in because it can delete content:
- OCRmyPDF's `--clean` only affects the OCR input.
- `--clean-final` changes the output and "you will want to review each page".
- IA denoises the MRC mask by default "to improve compression".

There is no published quantitative size or OCR delta for these steps, and unpaper is not packaged for native Windows.

### Cited Findings
- OCRmyPDF options:
  - `--clean` "uses unpaper to clean up pages before OCR, but does not alter the final output. This makes it less likely that OCR will try to find text in background noise."
  - `--clean-final` "inserts the page into the final output. You will want to review each page to ensure that unpaper did not remove something important."
  - `--remove-background` should not be used with color photos.
  - "`--clean-final` and `--remove-background` may leave undesirable visual artifacts ... Files should be visually reviewed".
  - Image processing "may rasterize PDF pages as images, potentially losing quality". Vector-only pages are untouched.
  - — [OCRmyPDF cookbook](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/cookbook.md)
- OCRmyPDF uses "only unpaper arguments that were found to be safe" by default; `--unpaper-args` forwards aggressive options. "Some unpaper features will reposition text within the image. --clean-final is recommended to avoid this issue." — [OCRmyPDF advanced](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/advanced.md)
- unpaper is "licensed under GNU GPL v2" (`GPL-2.0-only`). — [unpaper README](https://github.com/unpaper/unpaper)
- unpaper is "currently not available under Cygwin", and is not mentioned in OCRmyPDF's native Windows install steps. — [OCRmyPDF installation](https://github.com/ocrmypdf/OCRmyPDF/blob/main/docs/installation.md)
- Tesseract: "Certain types of noise cannot be removed by Tesseract in the binarisation step, which can cause accuracy rates to drop". On skew, line segmentation "reduces significantly if a page is too skewed". It recommends about a 10 px border and cropping scanner dark edges, which can be read as characters. — [Tesseract ImproveQuality](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html)
- IA recode_pdf: `--denoise-mask` default `fast` ("Denoise mask to improve compression"). The alternative is `bregman` (TV denoise). "fast denoising, turned on by default" since module 0.0.17/0.0.18. — [recode_pdf](https://github.com/internetarchive/archive-pdf-tools/blob/master/bin/recode_pdf); [IA doc-tools](https://doc-tools.readthedocs.io/en/ia-test-gsod/pdf.html)
- Flyspecks: "Scanned text often contains flyspecks (tiny pieces of dirt) and perceptually lossless coding can help get rid of the flyspecks". — [Hatlapatka & Sojka 2010](https://dml.cz/bitstream/handle/10338.dmlcz/702572/DML_003-2010-1_8.pdf)
- ScanTailor Advanced: despeckle levels (1.0 cautious, 2.0 normal, 3.0 aggressive), automatic marginal dewarping (only for scans with curved top and bottom page borders), deskew, page detection in black margins. MSVC Windows builds are available. — [ScanTailor-Advanced](https://github.com/ScanTailor-Advanced/scantailor-advanced)

### Inferences
- In a compression pipeline, deskew affects size and quality:
  - It helps OCR.
  - It is neutral to slightly positive for JBIG2 symbol matching, since glyphs become more uniform.
  - It costs one resampling of the source. Do it once, on the gray or color original, before binarization.
- Background whitening (pushing paper texture to pure white) is the single biggest size lever for JPEG/JPEG 2000 backgrounds and for G4/JBIG2. Speckle removal shrinks G4/JBIG2 by removing isolated components. Both are destructive:
  - Faint pencil, stamps, watermarks and security patterns can be erased.
  - Apply conservative defaults.
  - Keep the original or offer a "preserve originals" archive mode.
  - Show before/after previews.
- On native Windows, prefer libraries without the unpaper dependency, such as Leptonica, OpenCV, or a ScanTailor Advanced-style approach. Remember GPL-2.0 if unpaper is bundled.

### Gaps
- I found no measured before/after file-size or OCR-accuracy numbers for unpaper, ScanTailor or OCRmyPDF `--clean-final` on real corpora.
- No maintained native Windows unpaper binary was located (not researched exhaustively).

## Q8. Legal, archival and trust risks of lossy techniques (lossy JBIG2, MRC, JPEG, ClearScan-style glyph substitution)

### Takeaway
Lossy JBIG2 pattern matching is explicitly prohibited for legally relevant replacement scanning in Germany: BSI TR-03138 (TR-RESISCAN), effective 16 March 2015, also bans soft pattern matching. Sources disagree on whether lossless JBIG2 is affected. The Swiss KOST advises against JBIG2.

US NARA's digitization rule (36 CFR 1236.48) only lists Deflate, lossless JPEG 2000 or "visually lossless" JPEG 2000 up to 20:1 for permanent paper records. JBIG2 and lossy JPEG are not acceptable codecs.

Kriesel argues that documents produced with lossy JBIG2 have no evidentiary value. For a "trustworthy" app, lossless JBIG2/G4 for text and a clearly labeled lossy MRC/JPEG mode are defensible. Glyph-substituting modes (JBIG2 PM&S, ClearScan-like font synthesis) are not.

### Cited Findings
- BSI TR-03138 (via the PDF Association):
  - Without naming JBIG2, BSI prohibited, for German federal agencies, pattern-matching algorithms used in lossy JBIG2 for scans affecting "legal compliance", effective **March 16, 2015**.
  - Quoted text: "Auch das verwandte Soft Pattern Matching DARF NICHT eingesetzt werden."
  - JBIG2 without pattern matching "appears not to be affected".
  - — [PDF Association: German TR-RESISCAN bans lossy JBIG2](https://www.pdfa.org/german-tr-resiscan-bans-lossy-jbig2-for-legally-significant-content/) (direct fetch returned HTTP 403; content from search snippet)
- PDF Tools (vendor) reads it more broadly: it "forbids pattern matching / replacement and soft pattern matching algorithms. This implies that JBIG2 shall not be used neither lossless nor lossy". It notes BSI and KOST recommend against JBIG2 overall. — [PDF Tools: Is JBIG2 soon banned?](https://www.pdf-tools.com/pdf-knowledge/is-jbig2-soon-banned)
- Kriesel: in March 2015 the BSI "banned JBIG2 for archival purposes". On legal value, he says the affected PDFs "have no legal value at all" because the original characters cannot be proven, and calls his own legal evaluation "amateurish". — [Kriesel](http://www.dkriesel.com/en/blog/2013/0802_xerox-workcentres_are_switching_written_numbers_when_scanning)
- Wikipedia summary:
  - BSI guideline: JBIG2 "MUST NOT be used" for replacement scanning.
  - Swiss KOST "has recommended against the use of JBIG2 when creating PDF documents".
  - NARA "will not accept digitized records in PDF that have been saved with lossy compression (e.g., JPEG, JBIG2)".
  - — [Wikipedia JBIG2](https://en.wikipedia.org/wiki/JBIG2)
- 36 CFR 1236.48, the permanent paper records digitization rule (FR doc 2023-09050):
  - Acceptable formats are TIFF (uncompressed/Deflate), JPEG 2000 (lossless, or "visually lossless" ≤20:1), PNG (Deflate) and PDF/A (Deflate or JPEG 2000 lossless or ≤20:1 visually lossless; no PDF/A-3/4 attachments).
  - The visually lossless level must be set by testing for artifacts that "obscure or alter the information content".
  - Lossy JPEG and JBIG2 are not listed.
  - — [36 CFR 1236.48 (Cornell LII)](https://www.law.cornell.edu/cfr/text/36/1236.48); [Federal Register 2023-09050](https://public-inspection.federalregister.gov/2023-09050.pdf)
- NARA's older PDF transfer guidance rejects PDFs whose OCR step applied lossy compression to reduce size, naming the "Searchable Image - Compact" setting. It accepts uncorrected OCR text if the bitmap is not altered. Content is from a search snippet. — [NARA: Records in PDF](https://www.archives.gov/records-mgmt/initiatives/pdf-records.html)
- FADGI 2023: "Best practice dictates that master files should be lossless". Lossy "may be appropriate for specific applications or end uses". "Compression techniques using patented or proprietary programs should be avoided". — [FADGI 2023](https://www.digitizationguidelines.gov/guidelines/FADGI%20Technical%20Guidelines%20for%20Digitizing%20Cultural%20Heritage%20Materials_3rd%20Edition_05092023.pdf)
- OCRmyPDF's own guidance, pre-removal: lossy JBIG2 "should not be used for archival purposes, should not be used when the original document is not available or will be destroyed, and should not be used when numbers present in the document are important". — [OCRmyPDF v16.0.0 jbig2.rst](https://github.com/jbarlow83/OCRmyPDF/blob/v16.0.0/docs/jbig2.rst)
- Glyph re-synthesis (ClearScan): replaces glyph images with generated font outlines. Users report misrecognized or garbled words in the visible text. — [Adobe blog 2009](https://blog.adobe.com/en/publish/2009/05/05/better-pdf-ocr-clearscan-is-smal); [Adobe community](https://community.adobe.com/t5/acrobat-discussions/clearscan-no-longer-available-in-acrobat-dc/m-p/12208862)

### Inferences
Risk taxonomy for the app's UI and documentation:
1. **Lossless:** G4, JBIG2 generic, Deflate, lossless JPEG 2000. Pixel-exact; safe for legal and archival use. Note the residual BSI and KOST stance on JBIG2 in general.
2. **Lossy, non-substituting:** JPEG, lossy JPEG 2000, MRC with a lossless mask, downsampling. Degrades appearance but does not swap symbols. Acceptable for "access copies". NARA tolerates only JPEG 2000 ≤20:1 for records.
3. **Lossy, substituting:** JBIG2 PM&S/symbol mode, ClearScan-like font synthesis, any "word/symbol dedup". Can silently change meaning (6→8). Exclude by default, or require explicit opt-in with warnings, never for legal, financial, medical or archival documents.

Concrete steps:
- Embed provenance: XMP or PDF metadata recording the codecs and settings used, plus "lossy: yes/no".
- Keep the original or offer side-by-side verification.
- Run OCR on the pre-compression image so the text layer does not inherit compression errors.
- Treat the JBIG2 decoder attack surface (FORCEDENTRY) as a reason to keep viewer and decoder libraries patched. It is not a reason to avoid JBIG2 encoding.

### Gaps
- I did not retrieve the current primary text of BSI TR-03138 (RESISCAN). The PDF Association page was blocked (403), so the exact scope (pattern matching only vs JBIG2 as a whole) rests on conflicting secondary sources.
- I found no court decisions involving lossy-JBIG2-altered evidence.
- The KOST-CECO recommendation was not retrieved in the original.
- I found no EU or eIDAS-level guidance on lossy compression in scanned evidence.
