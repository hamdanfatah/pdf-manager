# Open-source PDF compression/optimization engines for general (born-digital and mixed-content) PDFs, and the image codecs they use (state as of 12 Dec 2026)

Labels used below: **[docs]** official project documentation; **[vendor]** claim by the tool's author, vendor or maintainer; **[indep]** third-party measurement; **[old]** data from before 2023 that may be out of date; **[calc]** a percentage I computed from byte counts the source published. Scanned-document techniques (MRC, JBIG2, OCRmyPDF optimizer levels) are covered by another researcher. They appear here only where they overlap with the general engines.

---

## 1. Ghostscript pdfwrite: what the -dPDFSETTINGS presets do, known pitfalls, recommended parameters, and 10.x changes

### Takeaway
Ghostscript pdfwrite gives the largest reductions on image-heavy files. One measured case was −94.8% with /ebook. It gets them by rebuilding the whole PDF from the rendered page description, so it works as a re-writer, not an optimizer. It can make files *larger*. It drops structure tags and flattens form fields. Links, bookmarks and metadata are often kept, but not always. The /screen and /ebook presets convert colour spaces and codecs. Versions 9.56–10.06.x shipped bugs that corrupted the text layer (ToUnicode). For a "trustworthy" pipeline, use only version 10.07.0 or later (the latest listed release is 10.08.1), set the parameters explicitly instead of relying on a preset, and check every output before keeping it.

### Cited Findings
**Preset contents ([docs], Ghostscript "High Level Devices" page, fetched 2026-12-12)** — [VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)

| Parameter | /default | /screen | /ebook | /printer | /prepress |
|---|---|---|---|---|---|
| Color/Gray image resolution (dpi) | 72 (inactive: downsampling off) | 72 | 150 | 300 | 300 |
| Mono image resolution (dpi) | 300 (inactive) | 300 | 300 | 1200 | 1200 |
| Downsample{Color,Gray,Mono}Images | false | true | true | **false** | **false** |
| ColorImageDownsampleType | /Subsample | /Average | /Average | /Average | /Bicubic |
| GrayImageDownsampleType | /Subsample | /Average | /Bicubic | /Bicubic | /Bicubic |
| MonoImageDownsampleType | /Subsample | /Subsample | /Subsample | /Subsample | /Subsample |
| Downsample threshold (all types) | 1.5 | 1.5 | 1.5 | 1.5 | 1.5 |
| Color/Gray filter | /DCTEncode with AutoFilter=true (all presets) | | | | |
| ColorACSImageDict QFactor; H/V sampling | 0.9; [2 1 1 2] | 0.76; [2 1 1 2] | 0.76; [2 1 1 2] | 0.4; [1 1 1 1] | 0.15; [1 1 1 1] |
| EmbedAllFonts | true | **false** | true | true | true |
| SubsetFonts / CompressFonts | true / true | true / true | true / true | true / true | true / true |
| ColorConversionStrategy | LeaveColorUnchanged | RGB | RGB | UseDeviceIndependentColor | LeaveColorUnchanged |
| CompatibilityLevel | 1.7 | 1.5 | 1.5 | 1.7 | 1.7 |
| AutoRotatePages | /PageByPage | /PageByPage | /All | /None | /None |
| UCRandBGInfo | /Remove | /Remove | /Remove | /Preserve | /Preserve |
| CannotEmbedFontPolicy | /Warning | /Warning | /Warning | /Warning | /Error |
| DoThumbnails | false | false | false | false | true |

- Per the same docs page, the 14 standard fonts are never embedded under the /default, /screen and /ebook settings (docs "Note 11"), and "The 'best' quality (where best means closest to the original input) is obtained by not setting this parameter at all." — [VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)
- **PassThroughJPEGImages** (default true): JPEG data "will not be decompressed and then recompressed on output". This does not apply when the image must be changed (downsampling, colour conversion, transfer functions), nor to masked images. **PassThroughJPXImages** (default true) does the same for simple JPEG 2000 images. **DetectDuplicateImages** (default true) compares each new image against earlier ones and reuses the reference for duplicates. The docs warn the time "grows exponentially as more images are added". **CompressFonts** and **CompressStreams**: per the docs, setting them false "is intended only for debugging". [docs] — [VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)
- **-dWriteObjStms / -dWriteXRefStm** (both default true): "Using ObjStms can significantly reduce the size of some PDF files". The docs example went from about 32 MB to about 13.9 MB with both enabled (≈ −57% [calc]). Both are disabled when linearizing (-dFastWebView) and below PDF 1.5. -dFastWebView "will usually result in a slightly larger PDF file". [docs] — [VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)
- Object-stream output in pdfwrite was added in **Ghostscript 10.03.0 (2024-02-20)**, which "can result in considerably smaller PDF output files" (release notes, via search summary) — [Ghostscript News](https://ghostscript.readthedocs.io/en/master/News.html). This supersedes Ken Sharp's Sept 2022 blog statement that pdfwrite "does not support either XrefStm … or ObjStm" — [Ghostscript blog](https://ghostscript.com/blog/optimizing-pdfs.html)
- **Transparency flattening:** if the target cannot handle PDF 1.4 transparency (-dHaveTransparency=false, or CompatibilityLevel below 1.4), "the page is converted into a single plain image with all transparency flattened" [docs] — [VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)
- **Text turned into graphics:** -dNoOutputFonts stores all text "as vectors (or bitmaps in the case of bitmapped fonts)" and "will produce larger output". AlwaysOutline converts listed fonts to linework. The -dHaveTrueTypes note says that in some cases text is "emitted as simple images rather than as a (type 3) bitmap font" [docs] — [VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)
- **Annotations, links and bookmarks:** under -dPreserveAnnots, "There are a few annotation types which are not preserved, most notably Link and Widget annotations." -dNO_PDFMARK_OUTLINES makes the interpreter "ignore the Outlines in the input". -dModifiesPageOrder (new interpreter) "will not pass Outlines (what Acrobat calls Bookmarks) and Dests". pdfwrite "ignores the PDF 1.3 … pdfmarks related to document content structure". For keeping content unchanged the docs say "we'd suggest MuPDF" [docs] — [VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)
- **Ken Sharp (Artifex), "Optimizing PDFs", 2022-09-29:** pdfwrite "may even produce a larger file!". "The output only contains those parts of the input which draw on the page; other metadata is generally lost". "Currently, pdfwrite doesn't preserve Structure Information". Hyperlinks and bookmarks "will often be preserved". The new interpreter can preserve Marked Content and the old one cannot. Bicubic downsampling looks better but is slower, and mono images can only use Subsample. To force lossy compression, set AutoFilter false and disable PassThroughJPEGImages/PassThroughJPXImages. DetectDuplicateImages uses MD5. ColorConversionStrategy=Gray saves "66.6%" of image data for RGB and 75% for CMYK. ConvertCMYKImagesToRGB saves about 25%. The post suggests CompatibilityLevel 1.4 as a "safe, widely-supported default" [vendor] — [Ghostscript blog](https://ghostscript.com/blog/optimizing-pdfs.html)
- **Changes in 10.x:** the new C-based PDF interpreter is the default from 10.0.0 (the docs list ModifiesPageSize/ModifiesPageOrder as new-interpreter controls). In 10.03.0 the EmbedSubstituteFonts behaviour changed: with PDF input and EmbedAllFonts true, non-embedded fonts may no longer have substitutes embedded. 10.07.0 added **BlendConversionStrategy** (None/Simple/Managed) [docs] — [VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html). 10.04.0 allows only the device named on the command line unless `--permit-devices=` is given. 10.07.1 removed `.tempfile`. 10.08.0 removed old, unmaintained devices from default builds. The News page lists **10.08.1** ("security maintenance release") as the latest, with the date "09 December 2026" shown on the page — [Ghostscript News](https://ghostscript.readthedocs.io/en/latest/News.html)
- **Release dates:** 10.05.0 on 2025-03-12, 10.06.0 on 2025-09-09, 10.07.0 on 2026-03-16 (a Debian copy of News calls it a maintenance release), 10.07.1 on 2026-05-19. The ghostscript.com/releases page still said 10.05.1 (2025-04-29) was latest, so that page is stale — [Debian News copy](https://sources.debian.org/src/ghostscript/10.07.0~dfsg-2/doc/News.html), [gs10.06.0 News](https://ghostscript.readthedocs.io/en/gs10.06.0/News.html), [gs10.05.0 News](https://ghostscript.readthedocs.io/en/gs10.05.0/News.html), [gs10.07.1 News](https://ghostscript.readthedocs.io/en/gs10.07.1/News.html), [ghostscript.com/releases](https://ghostscript.com/releases)
- **Text-layer corruption in recent versions (OCRmyPDF v17 notes, [indep]):**
  - Ghostscript **9.56 through 10.04.x** "discard a ToUnicode CMap block larger than 100 entries", so copied or searched text "came out as garbage". This includes the Ghostscript in Ubuntu 24.04.
  - CFF CID-keyed fonts such as Noto Sans CJK had the same problem and also drew wrong glyphs.
  - **10.05.0 through 10.06.x** "drop ToUnicode entries that expand to more than one character", so fi/ff/fl ligatures lost letters (Ghostscript bug 709030, fixed in **10.07.0**).
  - A **JPEG passthrough truncation bug** was fixed in 10.07.0.
  - The Ghostscript PDF/A path also deleted hyperlinks, garbled text in fonts without /ToUnicode, and dropped some XMP metadata (addressed in OCRmyPDF 17.13.0).
  - [OCRmyPDF v17 release notes](https://ocrmypdf.readthedocs.io/en/latest/releasenotes/version17.html)
- **Older Ghostscript regressions:** Ghostscript 9.56.0 "simply removes all text" (OCRmyPDF added a workaround in 13.4.2). OCRmyPDF later added an error blocking several Ghostscript versions that "seem [to] corrupt existing text in input PDFs" and recommended 10.02.1 or newer — [OCRmyPDF release notes](https://ocrmypdf.readthedocs.io/en/latest/release_notes.html)
- **Form fields:** a 2022 Ghostscript mailing-list reply (via search summary) says pdfwrite does not keep AcroForm/Widget annotations as fields. The appearance is drawn onto the page, so fields become non-editable — [comp.lang.postscript thread](https://groups.google.com/g/comp.lang.postscript/c/MTOV4OfiZaU). Ghostscript bug 707198 reports PreserveAnnotTypes not behaving as specified — [Bug 707198](https://bugs.ghostscript.com/show_bug.cgi?id=707198). A Drupal module discussion warns that its Ghostscript option may flatten interactive form fields — [drupal.org](https://www.drupal.org/node/3480679)
- **Measured single-file test (2-page A4 PDF, 4,529,487 bytes, 10 image types; DEV.to, 2026; author appears affiliated with one of the tested tools, so treat as vendor-adjacent):**
  - Ghostscript **/ebook → 235,036 bytes (−94.8%)**. The photo stream went from 957,083 to 19,955 bytes.
  - /ebook converted CMYK, ICC-tagged and Lab images to RGB, JPEG 2000 to JPEG, and JBIG2 to CCITT.
  - CMYK colour error after Ghostscript: ΔE 0.45 rendered in MuPDF and 3.73 in poppler.
  - Forcing a Ghostscript re-encode of a fax page at 100 dpi "broke the strokes".
  - For comparison: qpdf −0.7%, macOS Quartz −87.6% (and its fax page grew 4.3×).
  - [DEV.to](https://dev.to/pm_cheng_3f36acecfb9c59f5/same-pdf-948-smaller-or-267-smaller-the-default-decides-who-pays-4gh9)
- **[old] Ghostscript 8.61 `ps2pdf14 -dPDFSETTINGS=/prepress` on 9 TeX-generated PDFs (Szabó, EuroTeX 2009, Table 5):**
  - Output grew on 4 of 9 files: beamer1 832,319 → 3,027,368 bytes (+264% [calc]), lme2006 +14.4%, texbook +11.3%, pgf2 +6.4%. It failed on one file.
  - It shrank pdfref from 32,472,771 to 15,949,169 bytes (−50.9% [calc]).
  - It kept hyperlinks and the outline but recompressed JPEGs. PassThroughJPEGImages did not exist then; it is now the default.
  - [Szabó 2009, MAPS 39](https://ntg.nl/maps/39/15.pdf)

### Inferences
- **QFactor and JPEG quality:** if Ghostscript passes QFactor×100 to libjpeg as a linear scale factor (100 = IJG quality 50), the presets work out to about IJG quality 55 (/default 0.9), 62 (/screen and /ebook 0.76), 80 (/printer 0.4) and 92 (/prepress 0.15). This mapping is my inference, not confirmed in this session.
- **Chroma subsampling:** /screen and /ebook use 4:2:0 subsampling ([2 1 1 2]), which blurs coloured text and thin coloured lines inside images. /printer and /prepress use [1 1 1 1].
- **/printer and /prepress do not downsample at all.** They can still re-encode JPEGs that need modification, at QFactor 0.4/0.15, so they are not "compression" presets.
- **Avoid /screen for this app.** It combines 72-dpi colour and gray images, QFactor 0.76 with 4:2:0, non-embedded base-14 fonts and forced RGB conversion. That is the worst combination for human and OCR readability of text inside images.
- **Recommended "max but readable" override set** (assembled from the documented parameters; verify on a test corpus):
  ```
  gswin64c -dSAFER -dBATCH -dNOPAUSE -sDEVICE=pdfwrite -dPDFSETTINGS=/ebook -dCompatibilityLevel=1.7
    -dDownsampleColorImages=true -dColorImageResolution=150 -dColorImageDownsampleType=/Bicubic -dColorImageDownsampleThreshold=1.5
    -dDownsampleGrayImages=true  -dGrayImageResolution=150  -dGrayImageDownsampleType=/Bicubic  -dGrayImageDownsampleThreshold=1.5
    -dDownsampleMonoImages=true  -dMonoImageResolution=300  -dMonoImageDownsampleType=/Subsample
    -dPassThroughJPEGImages=true -dPassThroughJPXImages=true -dDetectDuplicateImages=true
    -dEmbedAllFonts=true -dSubsetFonts=true -dCompressFonts=true -dWriteObjStms=true -dWriteXRefStm=true
    -sColorConversionStrategy=LeaveColorUnchanged   (or RGB if colour fidelity matters less than size)
    -o out.pdf -c "<< /ColorACSImageDict << /QFactor 0.4 /Blend 1 /HSamples [1 1 1 1] /VSamples [1 1 1 1] >>
                     /GrayACSImageDict  << /QFactor 0.4 /Blend 1 /HSamples [1 1 1 1] /VSamples [1 1 1 1] >> >> setdistillerparams"
    -f in.pdf
  ```
  Keep the mono resolution at 300 dpi or higher, since the 100-dpi re-encode test broke strokes. Leave pass-through on so JPEGs that are not being downsampled are not re-encoded a second time. Use 200–225 dpi instead of 150 as a "balanced" level when small text inside images must stay OCR-able.
- **Version floor:** use ≥10.07.0, because of the ToUnicode ligature bug, the >100-entry ToUnicode bug in 9.56–10.04.x, and the JPEG passthrough truncation bug. Prefer the newest 10.08.x for security fixes. Treat the 9.56–10.06.x range as unsafe for text-layer preservation. The OCRmyPDF reports came from its PDF/A path, but the bugs are in pdfwrite's ToUnicode handling, so ordinary pdfwrite rewrites are probably affected too (inference).
- **Keep the smaller file:** because pdfwrite can grow files (documented, and measured as 3.6× in 2009), the app should keep the original whenever the output is not smaller.

### Gaps
- I found no independent study measuring OCR accuracy (CER/WER) or human legibility as a function of Ghostscript preset or resolution on born-digital PDFs.
- No published speed benchmarks (seconds per page) for Ghostscript 10.x pdfwrite.
- The 10.08.0 release date and any pdfwrite-specific changes in 10.08.x were not found. The 09 Dec 2026 date on the News page may be a documentation-build date.
- I found no 2025–2026 primary statement on whether pdfi plus pdfwrite now keeps AcroForm fields. The "flattens forms" evidence is from 2022.
- The exact interaction between -dPDFSETTINGS and later explicit -d overrides (whether command-line order matters) was not verified.

---

## 2. qpdf and pikepdf: lossless structural optimization and typical savings on their own

### Takeaway
qpdf is lossless and preserves structure by default, so it is the safest base pass. On already-compressed modern PDFs it typically saves about 0–25% with `--object-streams=generate` (−0.003% to −23.7% on an independent 6-file corpus). Large gains (50–86%) happen only when the input has uncompressed streams or duplicate objects. It never shrinks images unless you opt into `--optimize-images`.

### Cited Findings
- **Latest release:** qpdf **12.4.3 (2026-12-05)**. Earlier: 12.4.2 (2026-09-26), 12.4.1 (2026-08-27), 12.4.0 (2026-08-09) [docs] — [qpdf release notes](https://qpdf.readthedocs.io/en/stable/release-notes.html)
- **Option semantics [docs]:**
  - `--compression-level=1..9` sets the zlib level for newly written Flate streams. It only affects existing Flate streams together with `--recompress-flate`, which decompresses and recompresses them ("can make writing much slower"; off by default).
  - `--object-streams=preserve|disable|generate`: the default is preserve; generate raises the header to ≥1.5.
  - `--compress-streams=y` is the default. `--decode-level=generalized` is the default (`all` also decodes lossy DCT).
  - `--remove-unreferenced-resources=auto|yes|no` (auto by default; applies when splitting pages). `--coalesce-contents`. `--linearize`.
  - [qpdf CLI](https://qpdf.readthedocs.io/en/stable/cli.html)
- **`--optimize-images` (lossy, off by default) [docs]:**
  - Recompresses non-JPEG images to DCT only if that makes them smaller, and skips images under `--oi-min-width` / `--oi-min-height` (128 px default) or `--oi-min-area` (16,384 px default). Inline images are included unless `--keep-inline-images` is set.
  - `--jpeg-quality=0..100` (new in **12.1.0, 2025-04-06**) also causes *already-JPEG* images to be decoded and recompressed, which can lose more quality.
  - Since 11.4.0 (2023-05-21) the option also processes images inside form XObjects.
  - [qpdf CLI](https://qpdf.readthedocs.io/en/stable/cli.html), [qpdf release notes](https://qpdf.readthedocs.io/en/stable/release-notes.html)
- **Zopfli:** since **11.10.0 (2025-02-08)** qpdf "can now be built with zopfli support". It is activated with the `QPDF_ZOPFLI` environment variable, and `--zopfli` reports whether support is compiled in [docs] — [qpdf release notes](https://qpdf.readthedocs.io/en/stable/release-notes.html), [qpdf CLI](https://qpdf.readthedocs.io/en/stable/cli.html)
- **Destructive options are opt-in:** `--remove-structure` (12.1.0) omits /StructTreeRoot and /MarkInfo. `--remove-metadata` and `--remove-info` (11.10.0) omit XMP and the Info dictionary. All are off by default [docs] — [qpdf CLI](https://qpdf.readthedocs.io/en/stable/cli.html)
- **Independent benchmark (HexaPDF optimization benchmark, page dated 2026-12-11, qpdf 12.3.2) [indep]:**
  - Plain `qpdf in out` changed the six files by +0.2%, −2.1%, +0.2%, −11.1%, +0.07% and +1.9% [calc]. A plain rewrite can slightly *grow* files.
  - `--object-streams=generate` gave −7.1%, −3.4%, −8.2%, −17.3%, −0.003% (encrypted, image-heavy) and −23.7% on a 154.8 MB / 28,365-page file [calc].
  - qpdf was the fastest tool: 18 ms on 53 KB, 6.6 s and about 585 MiB on the 154.8 MB file.
  - The benchmark did not use `--recompress-flate`.
  - [HexaPDF benchmark](https://hexapdf.gettalong.org/documentation/benchmarks/optimization.html)
- **Other measurements:**
  - On an image-heavy 4.5 MB test, qpdf "structure optimization" saved **−0.7%** [indep/vendor-adjacent] — [DEV.to](https://dev.to/pm_cheng_3f36acecfb9c59f5/same-pdf-948-smaller-or-267-smaller-the-default-decides-who-pays-4gh9)
  - In Stirling-PDF's qpdf pipeline, a text-only "lorem-ipsum" file went from only 44.7 KB to 44.4 KB, even at level 9 — [Stirling-PDF PR #4703](https://github.com/Stirling-Tools/Stirling-PDF/pull/4703)
- **Stirling-PDF's qpdf flag set** (PR #4703, merged 2025-10-30): global `--recompress-flate --compress-streams=y --object-streams=generate`, plus `--decode-level=generalized` and `--stream-data=compress`. It uses `--preserve-unreferenced` only at levels ≤3, `--optimize-images --jpeg-quality` from 35 to 75 depending on level, and QPDF_ZOPFLI at level ≥8 — [Stirling-PDF PR #4703](https://github.com/Stirling-Tools/Stirling-PDF/pull/4703)
- **pikepdf** is current and actively used: OCRmyPDF 17.12.0 requires pikepdf ≥10.2, 17.13.0 requires `pikepdf[pdfa]` ≥10.15, and 17.13.1 requires ≥10.17 — [OCRmyPDF v17 notes](https://ocrmypdf.readthedocs.io/en/latest/releasenotes/version17.html). In the benchmark, qpdf's CS mode needs `--object-streams=generate` (the equivalent of pikepdf's `object_stream_mode=generate`, per search summary) — [HexaPDF benchmark](https://hexapdf.gettalong.org/documentation/benchmarks/optimization.html)

### Inferences
- **Recommended lossless "always-on" pass:** `qpdf --object-streams=generate --compress-streams=y --recompress-flate --compression-level=9 in.pdf out.pdf`. Add `QPDF_ZOPFLI` only in a "maximum" mode, because zopfli is 2–3 orders of magnitude slower (see section 7). Never pass `--remove-structure`, `--remove-metadata` or `--remove-info` in the default path.
- pikepdf is a Python binding to qpdf (background knowledge, not re-verified here). Its `Pdf.save(object_stream_mode=ObjectStreamMode.generate, compress_streams=True, recompress_flate=True)` should give the same results as the qpdf CLI. Choose between them for packaging reasons only.
- **Do not use `--optimize-images` with `--jpeg-quality` on arbitrary input.** qpdf has no downsampling, re-encodes every JPEG, and offers no control over chroma subsampling or soft masks. Resolution-aware image rewriting (MuPDF or Ghostscript) is better suited.

### Gaps
- The pikepdf documentation was not fetched. Exact `Pdf.save()` parameter names, defaults and the Flate-level setting are unverified here.
- I found no independent measurement isolating the gain of `--recompress-flate --compression-level=9` or zopfli on a PDF corpus.
- qpdf's JPEG library (libjpeg vs libjpeg-turbo in Windows builds) is unknown.

---

## 3. MuPDF (mutool clean) and PyMuPDF: capabilities and measured results

### Takeaway
MuPDF (1.28.7 docs) and PyMuPDF (2.2, 2026-11-26) can rewrite images in place: downsample and recompress them by class (color, gray, bitonal × lossy, lossless) only when the result is smaller, while keeping the rest of the document object graph. That includes the structure tree (`--structure=keep`) and metadata (`-m`). This is the best "lossy but structure-preserving" engine among the open-source options. Lossless save options gave −54% on the vendor's sample. Avoid the Brotli option (non-standard). Font subsetting has had correctness regressions.

### Cited Findings
- **mutool clean options (docs version 1.28.7) [docs]:**
  - Garbage levels `-g` to `-gggg`: unused objects, xref compaction, duplicate-object merge, stream dedup.
  - `-z` deflate uncompressed streams. `-e effort` (0 default, 1 minimum, 100 maximum). `-f` / `-i` compress font / image streams.
  - `-Z` "object streams and cross-reference streams". `-S` subset fonts (marked **experimental**). `-m` preserve metadata. `--structure=keep|drop`.
  - Image rewriting: `--(color|gray|bitonal)-(|lossy-|lossless-)image-subsample-method=average|bicubic`, `…-image-subsample-dpi=dpi`, `…-image-recompress-method=never|same|lossless|jpeg|j2k|fax|jbig2`, and `--recompress-images-when` ("only when smaller" by default, or always).
  - `-l` (linearize) "is no longer supported". `-v` converts all text to vector graphics.
  - [mutool clean](https://mupdf.readthedocs.io/en/latest/tools/mutool-clean.html)
- The MuPDF C image-rewriter header keeps separate settings for color, gray and bitonal × lossy and lossless: a subsample threshold, a target dpi, and a recompression method or quality [docs] — [image-rewriter.h](https://mupdf.readthedocs.io/en/latest/_static/generated/c/html/image-rewriter_8h_source.html)
- **PyMuPDF versions [docs]:**
  - Latest is **2.2 (2026-11-26)**. 2.1 (2026-11-02) uses MuPDF 1.28.6.
  - `Document.rewrite_images()` arrived in **1.26.1 (2025-06-11)**, "useful for reducing file size, changing image formats, or converting color spaces". Memory-leak fixes followed in 1.26.6 (2025-11-05) and 1.27.2.3 (2026-04-24).
  - `use_objstms`, `compression_effort` and `preserve_metadata` were added in 1.24.1 (2024-04-02). Object streams and linearization became mutually exclusive in 1.24.10, and linearization was removed in 1.26.0 (2025-05-22).
  - [PyMuPDF changelog](https://pymupdf.readthedocs.io/en/latest/changes.html)
- **Lossless save results on `mupdf_explored.pdf` [vendor/docs]:**
  - 1.8 MB original.
  - `use_objstms=True`: 1.5 MB (−17% [calc]).
  - Plus `deflate=1`: 903 KB (−50%).
  - `deflate=2` (Brotli): 863 KB.
  - Plus `compression_effort=100`: 834 KB.
  - Plus `garbage=4`: 831 KB (−53.8% total).
  - The docs say Brotli is "experimental and unsupported in many tools and viewers". `garbage=4` "may be slow". `ez_save()` applies these defaults.
  - [PyMuPDF: Compressing Files](https://pymupdf.readthedocs.io/en/latest/compressing-files.html)
- **rewrite_images example (Artifex blog) [vendor]:** downsample images above 100 dpi to 72 dpi, convert to grayscale, JPEG quality 60. Artifex claims this "often" cuts image size by 70–90%, and that `use_objstms` gives "25%+" more in some cases. These are vendor claims with no corpus given — [Artifex blog](https://artifex.com/blog/optimizing-pdf-file-size-with-pymupdf-three-essential-techniques), [MuPDF forum](https://forum.mupdf.com/t/pdf-file-size-reduction/28)
- **Reliability issues:**
  - MuPDF bug 708567: "pdf_rewrite_images delivers incomplete PNG images" (reported against 1.26.1) — [Ghostscript/MuPDF bugzilla](https://bugs.ghostscript.com/show_bug.cgi?id=708567)
  - PyMuPDF issue 4457, "Wrong characters displayed after font subsetting (w/ native method)", fixed in 1.26.4 (2025-08-25).
  - Issue 5049, a font-subsetting segfault (regression in 1.28.0), fixed in 1.28.2 (2026-08-06).
  - [PyMuPDF changelog](https://pymupdf.readthedocs.io/en/latest/changes.html)
- Ghostscript's own docs point users to MuPDF when the original contents must be kept unchanged [docs] — [VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)

### Inferences
- **Suggested PyMuPDF sequence** (parameter names from the Artifex example; defaults unverified):
  1. `doc.rewrite_images(dpi_threshold=~225, dpi_target=150–200, quality=~75, …)`, leaving bitonal images lossless.
  2. Optionally `doc.subset_fonts()`, followed by a text-extraction diff.
  3. `doc.save(out, garbage=3 or 4, deflate=True, use_objstms=True)` without `deflate=2` (Brotli). Optionally finish with a qpdf `--recompress-flate` pass.
- **CLI equivalent:** `mutool clean -gggz -Z -m --structure=keep` plus the per-class subsample and recompress options. Keep `--recompress-images-when` at its default ("only when smaller") so the output never grows, which is a key trust property.
- **Prefer MuPDF over Ghostscript when compressing PDFs with tags, forms or links.** MuPDF edits the existing object graph, whereas Ghostscript re-creates the document.

### Gaps
- I found no independent, corpus-based measurement of `rewrite_images()` or `mutool clean` image recompression (size vs quality).
- The exact `rewrite_images()` signature and defaults, and the mutool `…-subsample-dpi` syntax (threshold vs target), were not confirmed.
- Whether rewrite_images handles soft masks, CMYK/ICC, indexed and 16-bit images correctly is not documented in what I found.

---

## 4. pdfsizeopt (Péter Szabó): claimed vs measured results, maintenance status, Windows availability

### Takeaway
pdfsizeopt's techniques remain among the most effective for TeX-style, font-heavy PDFs: Type1→CFF conversion, CFF subset unification and PNG re-optimization. In the author's 2009 tests, pdfsizeopt plus Multivalent reached −21% to −65%. However, it is effectively legacy software: Python 2.4–2.7 only, bundles Ghostscript 9.05, last Windows package 2023-04-18, and "not resilient" to corrupt PDFs. It is unsuitable as an embedded engine for a trustworthy 2026 Windows app. Copy its ideas, not the binary.

### Cited Findings
- **README [vendor/docs]:**
  - Converts large PDFs to small ones "without decreasing visual quality or removing interactive features (such as hyperlinks)", with a focus on TeX/LaTeX output.
  - Uses sam2p (always on), jbig2 and pngout (default, slowest). Optional: zopflipng, optipng, advpng, ECT and Multivalent.
  - Font flags: `--do-unify-fonts`, `--do-optimize-fonts`. "The most recent versions of Ghostscript don't work, especially for font optimization". The Windows and Linux bundles ship Ghostscript 9.05.
  - Windows: `pdfsizeopt_win32exec-v9.zip` from the **2023-04-18** release, also runs under Wine.
  - Requires **Python 2.4–2.7** ("does not work with Python 3.x"). "pdfsizeopt is not resilient in processing corrupt PDF files". Accented characters in Windows paths can break it.
  - GPL-2.0. At fetch time: 914 stars, 49 open issues, 8 open PRs. The README gives no size figures.
  - [pdfsizeopt GitHub](https://github.com/pts/pdfsizeopt)
- **Author's measured results [vendor, old], EuroTeX 2009 Tables 5–7, bytes, 9 TeX-related PDFs** (% are [calc]) — [Szabó 2009](https://ntg.nl/maps/39/15.pdf):

| Doc | Input | pdfsizeopt alone | Multivalent alone | pdfsizeopt+Multivalent | Ghostscript 8.61 /prepress | Acrobat 9 Pro |
|---|---|---|---|---|---|---|
| c | 521,909 | 230,675 (−55.8%) | 181,178 (−65.3%) | 180,987 (−65.3%) | 264,861 (−49.3%) | 329,315 (−36.9%) |
| beamer1 | 832,319 | 443,253 (−46.7%) | 341,732 (−58.9%) | 317,351 (−61.9%) | 3,027,368 (+264%) | 363,963 (−56.3%) |
| eu2006 | 8,411,464 | 4,993,913 (−40.6%) | 7,198,149 (−14.4%) | 4,812,306 (−42.8%) | 6,322,867 (−24.8%) | 7,991,997 (−5.0%) |
| inkscape | 18,245,172 | 17,183,194 (−5.8%) | 13,976,597 (−23.4%) | 13,944,481 (−23.6%) | failed | 13,962,583 (−23.5%) |
| lme2006 | 2,703,119 | 2,349,035 (−13.1%) | 2,285,956 (−15.4%) | 2,033,582 (−24.8%) | 3,091,842 (+14.4%) | 2,279,985 (−15.7%) |
| pdfref | 32,472,771 | 23,413,875 (−27.9%) | 11,235,006 (−65.4%) | 11,237,663 (−65.4%) | 15,949,169 (−50.9%) | 20,208,419 (−37.8%) |
| pgf2 | 3,783,193 | 3,449,386 (−8.8%) | 2,584,180 (−31.7%) | 2,438,261 (−35.6%) | 4,023,581 (+6.4%) | failed |
| texbook | 2,280,769 | 1,992,958 (−12.6%) | 2,057,755 (−9.8%) | 1,806,887 (−20.8%) | 2,539,424 (+11.3%) | 2,150,899 (−5.7%) |
| tuzv | 337,764 | 166,863 (−50.6%) | 314,508 (−6.9%) | 146,414 (−56.7%) | 199,279 (−41.0%) | 328,843 (−2.6%) |

- **Notes from the paper:**
  - The test PDFs used no object streams.
  - Multivalent (2006 jar) is "not free software or open source". It replaces images even when the result is larger, so pdfsizeopt restores the smaller originals.
  - pdfsizeopt's own contribution is mainly fonts (Type1→CFF, CFF subset unification) and images. eu2006's large font saving came from glyph duplication across concatenated articles, and from LZW instead of ZIP.
  - Object and xref streams save "about 10%", more with many hyperlinks.
  - Proper tooling can cut size "by a factor of 3 or even more".
  - [Szabó 2009](https://ntg.nl/maps/39/15.pdf)
- No independent head-to-head benchmark including pdfsizeopt with measured numbers turned up in searching. A general article says it often beats Ghostscript but is slower, without data — [funwithlinux](https://www.funwithlinux.net/blog/optimize-pdf-files-with-ghostscript-or-other/)

### Inferences
- The biggest pdfsizeopt-style wins (font unification, dedup across concatenated documents) map directly onto a PDF manager's **merge** feature. After merging, dedup identical streams (MuPDF `garbage=4` / `-gggg`) and, where possible, merge font subsets.
- Do not ship pdfsizeopt: Python 2, a 2012-era Ghostscript 9.05 with likely unpatched security issues (inference), GPL-2.0, and documented fragility on corrupt input.

### Gaps
- I found no independent measurement of pdfsizeopt on a modern, non-TeX corpus (Office, browser-printed, scanner-mixed PDFs).
- No information on how pdfsizeopt handles tags, forms, or bookmarks beyond the hyperlink claim.

---

## 5. pdfcpu, cpdf, Multivalent, Apache PDFBox and other open-source optimizers

### Takeaway
pdfcpu, cpdf (`-squeeze`), HexaPDF and pypdf are lossless, structure-level optimizers. They dedupe and recompress, but do not downsample, so they are in the same league as qpdf: typically −3% to −32% on real files, and about 20% on average per the cpdf manual. cpdf and HexaPDF add content-stream recompression, which helped most on one file (−32% vs qpdf's −17%). cpdf failed on an encrypted file. Multivalent is closed and dead. I found no PDFBox optimizer data.

### Cited Findings
- **pdfcpu optimize [docs]:** removes "redundant page resources" such as embedded fonts and images, "maxing out PDF compression". `--stats` writes CSV stats. The only example on the page is pdfcpu v0.1.21 (2019): 5,884 → 5,034 bytes (−14% [calc]), with the Title cleared and Producer/ModDate rewritten in that example. The page does not say whether images are recompressed or whether bookmarks, forms or links are kept — [pdfcpu optimize](https://pdfcpu.io/core/optimize)
- **cpdf -squeeze [vendor/docs]:** the manual says squeezing reduces size by an average of about 20%, "sometimes not at all". The example output is 187,200 bytes, "78.60% of original". Another manual page reports reductions from none to 80%, with an example at 66.97% of original — [cpdf manual ch.5](https://www.coherentpdf.com/cpdfmanual/indexch5.html), [coherentpdf compression](https://www.coherentpdf.com/compression.html)
- **HexaPDF benchmark (cpdf 2.8.1, qpdf 12.3.2, pdftk 3.3.3, combine_pdf 1.0.31, HexaPDF latest) [indep]:**
  - `cpdf -squeeze` (with content-stream recompression) reached −9.1%, −3.7%, −9.2% and **−31.8%** on four files.
  - cpdf failed on the encrypted e.pdf in both modes and on the 154.8 MB f.pdf in -squeeze mode.
  - HexaPDF `optimize --compress-pages` reached −32.1% on d.pdf but failed on f.pdf.
  - pdftk generally grew files (+0.2% to +2.0%).
  - The benchmark labels cpdf "commercial; evaluation use".
  - [HexaPDF benchmark](https://hexapdf.gettalong.org/documentation/benchmarks/optimization.html)
- **pypdf 6.18.0 [docs]:**
  - `compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)` measured 5.7 MB → 0.8 MB (−86%) on one real PDF.
  - `page.compress_content_streams(level=9)` measured 11.8 MB → 3.5 MB (−70%) on another ("CPU intensive").
  - `img.replace(img.image, quality=80)` for lossy image re-encoding, and `remove_images()`.
  - pypdf "currently cannot replace, merge, or subset fonts".
  - [pypdf file-size docs](https://pypdf.readthedocs.io/en/6.18.0/user/file-size.html)
- **Multivalent [old]:** a 2006 Java jar, "not free software or open source". Optimizations included object dedup, LZW→ZIP, object/xref streams, thumbnail removal and maximum-effort ZIP — [Szabó 2009](https://ntg.nl/maps/39/15.pdf)

### Inferences
- These tools are interchangeable "lossless tier" options. qpdf is the fastest and most robust in the only independent multi-tool benchmark. cpdf and HexaPDF content-stream recompression can add 1–15 percentage points on vector-heavy files.
- pypdf's large measured savings come from pathological inputs (duplicate or uncompressed objects), which a PDF manager will meet after naive merges.

### Gaps
- Apache PDFBox: I found no data on size optimization. Its 3.x object-stream compression is from background knowledge and was not verified.
- pdfcpu: current version, whether optimize preserves outlines, AcroForm and StructTree, and any measured results on real files were not found.
- cpdf and HexaPDF licensing terms for bundling in a commercial Windows app were not verified (cpdf is described as "commercial; evaluation use" by the benchmark).

---

## 6. Published side-by-side benchmarks on the same corpus (collected numbers)

### Takeaway
No rigorous, independent, multi-engine benchmark covers both lossless and lossy engines with a readability or OCR metric. The usable evidence is: (a) the HexaPDF benchmark for lossless optimizers (6 files, sizes and times); (b) Szabó's 2009 TeX corpus (pdfsizeopt, Multivalent, Ghostscript, Acrobat); (c) single-file or vendor tests for Ghostscript, PyMuPDF, Stirling-PDF and pypdf. The consistent pattern: lossless structural tools give 0–25% (occasionally 30%+), while image-rewriting tools give 40–95% on image-heavy files and almost nothing on text-only files.

### Cited Findings
- **HexaPDF optimization benchmark** (page dated 2026-12-11; dots are thousands separators; times in ms, converted to s) [indep] — [HexaPDF benchmark](https://hexapdf.gettalong.org/documentation/benchmarks/optimization.html)

| File (pages, size) | qpdf CS | cpdf CS | cpdf CSP | HexaPDF CS | HexaPDF CSP |
|---|---|---|---|---|---|
| a (4 p, 53,056 B) | −7.1%, 0.018 s | −7.4%, 0.020 s | −9.1%, 0.025 s | −7.2%, 0.335 s | −9.0%, 0.338 s |
| b (439 p, 11.52 MB) | −3.4%, 0.107 s | −3.6%, 0.157 s | −3.7%, 1.694 s | −4.1%, 0.587 s | −4.2%, 2.150 s |
| c (620 p, 14.40 MB, linearized) | −8.2%, 0.311 s | −8.5%, 0.409 s | −9.2%, 1.714 s | −8.5%, 0.740 s | −9.0%, 2.369 s |
| d (20 p, 8.11 MB, 34,513 objects) | −17.3%, 0.579 s | −19.0%, 0.893 s | −31.8%, 1.316 s | −19.5%, 1.236 s | −32.1%, 1.250 s |
| e (52 p, 21.79 MB, encrypted, image-heavy) | −0.003%, 0.157 s | ERROR | ERROR | −0.09%, 0.668 s | −2.7%, 11.744 s |
| f (28,365 p, 154.75 MB) | −23.7%, 6.619 s | −26.3%, 18.773 s | ERROR | −24.0%, 14.034 s | ERROR |

  (Percentages are [calc] from the published byte counts. "CS" means compact plus object/xref streams. "P" adds page content-stream recompression.)
- **Szabó 2009** TeX corpus: full table in section 4. pdfsizeopt plus Multivalent ranged from −20.8% to −65.4%. Ghostscript 8.61 /prepress ranged from +264% to −50.9% — [Szabó 2009](https://ntg.nl/maps/39/15.pdf)
- **Single-file, 10 image types, 4,529,487 B:** Ghostscript /ebook −94.8%, macOS Quartz −87.6%, ImgIng ebook −26.7%, qpdf −0.7%. ImgIng left 7 of 10 images byte-identical (71.7% of the original bytes) — [DEV.to](https://dev.to/pm_cheng_3f36acecfb9c59f5/same-pdf-948-smaller-or-267-smaller-the-default-decides-who-pays-4gh9)
- **Stirling-PDF level 9** (qpdf + image recompression + Ghostscript 72/72/150 dpi + CMYK→RGB): image-doc 1.0 MB → 454 KB (−55%), create-word 426 KB → 247 KB (−42%), lorem-ipsum 44.7 KB → 44.4 KB (−0.7%) [vendor] — [Stirling-PDF PR #4703](https://github.com/Stirling-Tools/Stirling-PDF/pull/4703). The level scale runs from 1 to 9, with levels 6+ adding Ghostscript passes, and there is a target-size mode — [Stirling-PDF docs](https://docs.stirlingpdf.com/Functionality/Compress/)
- **PyMuPDF lossless chain:** 1.8 MB → 831 KB (−53.8%) [vendor] — [PyMuPDF docs](https://pymupdf.readthedocs.io/en/latest/compressing-files.html)
- **pypdf:** −86% (dedup) and −70% (content-stream compression) on two single files [docs] — [pypdf docs](https://pypdf.readthedocs.io/en/6.18.0/user/file-size.html)
- **OCRmyPDF 17.11.0 performance:**
  - Repackaging Flate/PNG-predictor images directly cut the optimization step from 3.4 s to 0.6 s on a 6-page file with a 9000×9000 image (total 10.0 s → 7.0 s).
  - Peak memory on a 34-MP page fell from 752 MB to 492 MB.
  - 17.13.0 fixed recompression that dropped Flate predictors and grew outputs by about 30%.
  - [OCRmyPDF v17 notes](https://ocrmypdf.readthedocs.io/en/latest/releasenotes/version17.html)

### Inferences
- For a PDF manager, expected outcomes by document type:
  - **Text and vector-only born-digital:** lossless tools give 0–20%. Ghostscript gives little more and carries risk.
  - **Office documents with photos:** 40–60% at 150 dpi with JPEG quality around 75 (based on Stirling's create-word −42% and image-doc −55%).
  - **Photo-heavy:** 80–95%, but with colour-space and codec changes.

### Gaps
- No independent same-corpus benchmark covers Ghostscript vs mutool/PyMuPDF rewrite_images vs qpdf `--optimize-images` with an SSIM or OCR-accuracy readout.
- Secondary blog numbers (e.g., "Ghostscript /screen −86% on an 858 KB textbook vs qpdf <1%") surfaced in search summaries but could not be attributed to a verified URL. They are excluded.

---

## 7. Image codecs inside PDF: mozjpeg vs libjpeg-turbo vs jpegli, JPEG 2000, Flate/PNG optimizers, and JPEG XL status

### Takeaway
For a general-distribution PDF in 2026, DCTDecode (baseline JPEG) remains the only universally safe lossy filter. Encoder choice matters:
- **jpegli** (Google) claims about 25–35% fewer bits than libjpeg-turbo at high quality. Its output is standard JPEG and works as DCTDecode in PDF.
- **mozjpeg** gives about 3–10% over libjpeg-turbo and is much slower.

JPEG 2000 (JPXDecode) is readable in major viewers but offers no reliable size win and has partial support in some renderers. JPEG XL is not in ISO 32000 as of Nov 2026 and must not be used. For lossless content, zopfli-Flate gives another 3–8% at very high CPU cost.

### Cited Findings
- **jpegli [vendor]** (Google Open Source blog, 2024-04-03):
  - Claims "a 35% compression ratio improvement at high quality compression settings". In the rater study, jpegli at 2.8 bpp rated higher than libjpeg-turbo at 3.7 bpp ("32% higher" bitrate).
  - Speed is "comparable" to libjpeg-turbo and MozJPEG, and it has "API/ABI compatibility with libjpeg-turbo and MozJPEG".
  - It works internally at 10+ bits while staying 8-bit compatible. It was evaluated with crowd ELO on CID22 with XYB disabled. The code lives in the libjxl repo.
  - [Google OSS blog](https://opensource.googleblog.com/2024/04/introducing-jpegli-new-jpeg-coding-library.html)
- **jpegli rater paper [vendor-authored, peer-reviewed per search summary]:** at about libjpeg-turbo q95, jpegli at 2.8 bpp was preferred 54% of the time over libjpeg-turbo at 3.8 bpp and MozJPEG at 3.5 bpp. The advantage is strongest above about 1 bpp. Quantization was tuned to Butteraugli and SSIMULACRA, so those metrics are not independent — [arXiv 2403.18589](https://arxiv.org/pdf/2403.18589). Note: the blog says 3.7 bpp and the paper summary 3.8 bpp for libjpeg-turbo.
- **PDF Association, "Jpegli works in PDF":** jpegli output is stored with "the DCTDecode filter that was introduced with PDF 1.0" (the page returned 403 to fetch; text from search snippet) — [pdfa.org](https://pdfa.org/jpegli-works-in-pdf/)
- **mozjpeg:**
  - At launch (2014) Mozilla claimed up to 10% smaller, averaging about 10% on 1,500 Wikimedia images [vendor via press] — [TechCrunch](https://techcrunch.com/2014/03/05/mozillas-new-jpeg-encoder-promises-up-to-10-reduction-in-file-sizes). A later release was reported at about 5% vs libjpeg-turbo — [Computerworld](https://www.computerworld.com/article/1385022/mozilla-s-jpeg-compression-slims-down-file-sizes.html)
  - Cloudflare's independent test (lossless re-optimization of 10,000 JPEGs): mozjpeg 2.0 saved 3.0% vs 2.5% for libjpeg-turbo, but took 474 s vs 273 s [indep, old] — [Cloudflare](https://blog.cloudflare.com/experimenting-with-mozjpeg-2-0/)
  - The mozjpeg docs say it is significantly slower and "unsuitable for real-time compression" — [mozjpeg](https://github.com/mozilla/mozjpeg)
  - A 2026 pilot reported about 8% smaller files at matched SSIM, from only 10 images [weak] — [convertmypic](https://convertmypic.ai/blog/mozjpeg-vs-libjpeg-turbo-2026/)
- **JPEG 2000:**
  - Szabó (2009): JPEG and JPEG 2000 "usually yield the same size at the same quality settings but JPEG 2000 is more flexible" [vendor opinion, old] — [Szabó 2009](https://ntg.nl/maps/39/15.pdf)
  - pdf.js added an OpenJPEG 2.5.2 WebAssembly decoder (PR 17946, 2024) after hitting JPX files its old decoder could not handle — [Zotero forum](https://forums.zotero.org/discussion/comment/461075), [DeepWiki pdf.js](https://deepwiki.com/mozilla/pdf.js/2.5-image-decoding), [WebKit bug 273435](https://bugs.webkit.org/show_bug.cgi?id=273435)
  - Microsoft's MS-PDF implementation notes list JPXDecode as "Partially supported" in Edge — [MS-PDF](https://learn.microsoft.com/en-us/openspecs/ie_standards/ms-pdf/fa312d4b-4e34-43af-b07e-1ec1c71bf607)
  - Ghostscript /ebook transcoded JPEG 2000 to JPEG in a measured test — [DEV.to](https://dev.to/pm_cheng_3f36acecfb9c59f5/same-pdf-948-smaller-or-267-smaller-the-default-decides-who-pays-4gh9)
  - mutool clean can recompress to `j2k` — [mutool clean](https://mupdf.readthedocs.io/en/latest/tools/mutool-clean.html)
- **Flate optimization:**
  - Zopfli output "is typically 3–8% smaller compared to zlib at maximum compression", at 2–3 orders of magnitude more CPU, about 80× slower — [Google Developers blog](https://developers.googleblog.com/2013/02/compress-data-more-densely-with-zopfli.html), [Wikipedia](https://en.wikipedia.org/wiki/Zopfli)
  - qpdf ≥11.10.0 can use zopfli (QPDF_ZOPFLI) — [qpdf release notes](https://qpdf.readthedocs.io/en/stable/release-notes.html)
  - In oxipng's docs, on one test file, plain oxipng ran about 2.2× faster than `optipng -simulate` (i7-12700) — [oxipng docs](https://docs.rs/crate/oxipng/^9)
  - pngquant: no reliable size or quality benchmark found. One anecdotal gist showed mixed results, including a 1.5 MB file that grew — [gist](https://gist.github.com/Winterhuman/d19889d0d44c6403c8b43d3803c5cf55)
- **JPEG XL in PDF:**
  - PDF Association CTO Peter Wyatt called JPEG XL the "preferred solution" for HDR content in PDF (Nov 2025) — [heise](https://www.heise.de/en/news/PDF-Association-wants-to-support-JPEG-XL-second-chance-for-the-format-11073527.html), [The Register, 2025-11-10](https://www.theregister.com/2025/11/10/another_chance_for_jpeg_xl/)
  - As of the IDRsolutions post updated **2026-11-12**: "JPEG XL is not yet part of ISO 32000-2". The PDF Association "has not yet published or endorsed a JXL filter". JPedal 2026.11 supports an *experimental* JXLDecode because "a couple of PDF creation tools have started using it unofficially". "Most PDF viewers cannot display JXL images yet", other software "may show blank areas or errors", and "you should not create PDF files with them for general distribution" [vendor] — [IDRsolutions](https://blog.idrsolutions.com/jpedal-now-supports-the-jxldecode-filter/)
  - The PDF Association's July 2025 HDR FAQ says current HDR rendering is "entirely implementation-dependent", and that the defined filters are DCTDecode and JPXDecode — [PDF Association FAQ](https://www.pdfa.org/download-area/publications/FAQ-on-HDR-in-PDF-Focus-on-PDF_A-and-PDF_X.pdf)
- **Brotli (non-standard) in PDF:** PyMuPDF's `deflate=2` Brotli is "experimental and unsupported in many tools and viewers" — [PyMuPDF docs](https://pymupdf.readthedocs.io/en/latest/compressing-files.html)

### Inferences
- **Best "max but readable" lossy path for colour and gray images:** decode, then downsample (bicubic) to 150–200 dpi, then encode with **jpegli** (or mozjpeg) at quality 75–85 with **4:4:4 chroma** for images that contain text, and store as DCTDecode. Do not use jpegli's XYB/ICC mode in PDF. In XYB mode the colour meaning depends on an ICC profile inside the JPEG, which PDF viewers may ignore in favour of the PDF /ColorSpace (inference, consistent with the blog's XYB-off evaluation).
- **Encoders inside the engines:** Ghostscript, MuPDF and qpdf use their built-in libjpeg-family encoders. Getting jpegli or mozjpeg gains requires extracting images and replacing them via pikepdf or PyMuPDF (inference; engine encoder internals not verified).
- **Codecs to avoid:**
  - Avoid writing new JPXDecode images: no proven size win, slower decode, partial support in some renderers, and disallowed in PDF/A-1 (background knowledge, not verified here). Keep existing JPX images via pass-through.
  - Never emit JXL or Brotli in a general-distribution PDF in 2026.
- **Lossless images:** for screenshots and line art, Flate-plus-PNG-predictor recompression (oxipng or zopfli level) is safe. Palette quantization (pngquant-style) is lossy and can damage anti-aliased text edges. Test it before enabling it by default.

### Gaps
- I found no independent SSIM, DSSIM or Butteraugli table comparing jpegli, mozjpeg and libjpeg-turbo on document-type images (text on colour backgrounds, screenshots).
- No measured JPEG 2000 vs JPEG low-bitrate comparison for document images was found in this session.
- Chrome and Chromium JPEG XL status is contradictory in search results (Chrome 145 behind a flag vs "GA in Chrome 155"). Its relevance to PDF viewers (PDFium) is unknown, as is whether pdf.js, PDFium, MuPDF, Ghostscript, Acrobat or Windows viewers decode JXLDecode.
- PDFium's JPX implementation and robustness were not verified.

---

## 8. Font optimization: subsetting, deduplicating identical embedded fonts, Type 3 issues

### Takeaway
Fonts matter most in merged or concatenated documents, where the same font is embedded many times. Dedup of identical font streams (MuPDF garbage=4, pdfcpu, pypdf) is safe. Re-subsetting and Type1→CFF conversion save more, but every engine that rewrites fonts has shipped text-corrupting bugs (Ghostscript ToUnicode handling, PyMuPDF wrong characters after subsetting). Any font rewriting must be followed by a text-extraction comparison.

### Cited Findings
- **Ghostscript fonts:**
  - SubsetFonts and CompressFonts default to true. /screen sets EmbedAllFonts false, and the 14 standard fonts are never embedded under /default, /screen and /ebook (docs Note 11).
  - The EmbedSubstituteFonts behaviour changed in 10.03.0.
  - pdfwrite "now emits ToUnicode CMaps" for standard-encoding simple fonts, at a slight size cost.
  - `-sUseOCR` can OCR glyph bitmaps to build ToUnicode CMaps so text becomes searchable and copyable.
  - Text may be output as "simple images rather than as a (type 3) bitmap font" in some cases (-dHaveTrueTypes note).
  - [VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)
- **Ghostscript ToUnicode and CID bugs:** 9.56–10.04.x discarded ToUnicode CMap blocks with more than 100 entries. CFF CID-keyed fonts (Noto Sans CJK) also got wrong glyphs. 10.05.0–10.06.x dropped multi-character ToUnicode entries (ligatures; bug 709030, fixed 10.07.0). For PDF/A, Ghostscript substitutes and re-embeds non-embedded CID fonts, which mangles CJK text — [OCRmyPDF v17 notes](https://ocrmypdf.readthedocs.io/en/latest/releasenotes/version17.html)
- **pdfsizeopt [vendor, old]:** converts Type1 to CFF and unifies CFF subsets. eu2006's large saving came from glyph duplication across concatenated articles. The paper recommends vector Type1 fonts over Type 3 bitmap fonts (pdfTeX's bitmap fallback). Ghostscript 8.61 also shrank one file by converting Type1 to CFF — [Szabó 2009](https://ntg.nl/maps/39/15.pdf), [pdfsizeopt](https://github.com/pts/pdfsizeopt)
- **MuPDF and PyMuPDF:** `mutool clean -S` subsetting is "experimental" — [mutool clean](https://mupdf.readthedocs.io/en/latest/tools/mutool-clean.html). PyMuPDF's `subset_fonts()` moved to MuPDF's native `pdf_subset_fonts()` in 1.24.2. Bugs followed: "Wrong characters displayed after font subsetting" (fixed 1.26.4) and a subsetting segfault regression (fixed 1.28.2) — [PyMuPDF changelog](https://pymupdf.readthedocs.io/en/latest/changes.html)
- **pypdf** cannot replace, merge or subset fonts — [pypdf docs](https://pypdf.readthedocs.io/en/6.18.0/user/file-size.html). **pdfcpu optimize** removes redundant embedded fonts — [pdfcpu](https://pdfcpu.io/core/optimize)

### Inferences
- **Safe default:** keep the fonts already embedded. Dedup byte-identical font streams (garbage level 3/4). Only re-subset in an "aggressive" mode that runs a before/after text-extraction diff and falls back on any mismatch.
- **Never un-embed fonts** (/screen behaviour). Substitution changes metrics and appearance, and harms OCR and readability on systems without the font.
- **Type 3 bitmap fonts in the input** (old TeX, some scanners or printers) cannot be improved losslessly by these engines. Leave them alone; Ghostscript may rasterize them further.

### Gaps
- I found no measured study of font-dedup savings on merged Office/PDF corpora with modern tools.
- No tool for unifying different subsets of the same TrueType or CFF font, other than pdfsizeopt's Type1/CFF path, was found.

---

## 9. Safest approach for keeping the text layer, links, bookmarks, form fields, structure tags and metadata while compressing (with a recommended pipeline)

### Takeaway
Use **edit-in-place engines** (qpdf/pikepdf for lossless; MuPDF/PyMuPDF for image rewriting with `--structure=keep` and `-m`/`preserve_metadata`) as the default path. Use **Ghostscript only as an opt-in "maximum compression" mode**, on ≥10.07.0, with explicit parameters, and only after automatic checks that the text layer, links, outlines, forms and tags survived. Otherwise fall back to the edit-in-place result, or to the original if nothing got smaller. Any rewrite invalidates digital signatures, and encrypted files must be decrypted first.

### Cited Findings
- **Ghostscript re-creates the document:**
  - pdfwrite produces a new file that "should look the same as the original, but the actual insides … are not the same". Structure pdfmarks are ignored. Link and Widget annotations are "not preserved" by PreserveAnnots. Outlines and Dests can be dropped (NO_PDFMARK_OUTLINES, ModifiesPageOrder). The docs suggest MuPDF for keeping content unchanged — [VectorDevices](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)
  - "Currently, pdfwrite doesn't preserve Structure Information". Metadata is "generally lost", and hyperlinks and bookmarks are only "often" preserved — [Ghostscript blog](https://ghostscript.com/blog/optimizing-pdfs.html)
  - Forms are flattened (2022) — [comp.lang.postscript](https://groups.google.com/g/comp.lang.postscript/c/MTOV4OfiZaU)
- **OCRmyPDF moved away from Ghostscript for PDF/A:**
  - It added `--pdfa-backend {auto,ghostscript,internal}`, where `internal` "never uses Ghostscript, so JPEGs pass through unchanged". `auto` tries the internal path first.
  - This followed Ghostscript-path bugs that deleted hyperlinks, garbled text and dropped XMP (v17.13.0).
  - [OCRmyPDF v17 notes](https://ocrmypdf.readthedocs.io/en/latest/releasenotes/version17.html)
- **qpdf preserves by default.** Structure, metadata and Info removal are separate opt-in flags (`--remove-structure`, `--remove-metadata`, `--remove-info`) — [qpdf CLI](https://qpdf.readthedocs.io/en/stable/cli.html)
- **MuPDF** offers `--structure=keep|drop`, `-m` to preserve metadata, and image recompression only when smaller by default — [mutool clean](https://mupdf.readthedocs.io/en/latest/tools/mutool-clean.html). PyMuPDF `save()` has `preserve_metadata` (since 1.24.1) — [PyMuPDF changelog](https://pymupdf.readthedocs.io/en/latest/changes.html)
- **Signatures and encryption:** digital signatures become invalid after rewriting, and encrypted or permission-protected PDFs must be unlocked first — [DEV.to](https://dev.to/pm_cheng_3f36acecfb9c59f5/same-pdf-948-smaller-or-267-smaller-the-default-decides-who-pays-4gh9)
- **pdfsizeopt** claims to keep "interactive features (such as hyperlinks)" — [pdfsizeopt](https://github.com/pts/pdfsizeopt)

### Inferences
**Recommended pipeline for the Windows PDF manager** (synthesis of the findings above):

1. **Pre-flight.** Detect signatures (warn, or skip unless the user agrees), encryption, AcroForm, StructTreeRoot/MarkInfo, Outlines and Link annotation counts. Sum image bytes by filter (DCT, JPX, JBIG2, CCITT, Flate) to predict the achievable gain, following the DEV article's advice to list image filters first.
2. **Tier L (lossless, default for "Low").** Run qpdf (or pikepdf) `--object-streams=generate --compress-streams=y --recompress-flate --compression-level=9`. Optionally add dedup through MuPDF `garbage=3/4`. Optionally use zopfli in an overnight or "max" setting. Expected: 0–25%.
3. **Tier M (image-rewrite, structure-preserving, default for "Recommended").** Use PyMuPDF `rewrite_images` or mutool clean image options:
   - Colour and gray lossy images: threshold about 1.5× the target. Target 150 dpi ("smallest readable") to 200–225 dpi ("high quality"). JPEG quality 70–80, ideally 4:4:4. Pass through JPEG and JPX images that are already below the target.
   - Bitonal images: keep lossless (CCITT/JBIG2-lossless) at ≥300 dpi.
   - Keep structure and metadata.
   - Then run the Tier L pass.
4. **Tier H (opt-in "Maximum").** Use Ghostscript ≥10.07.0 (prefer the latest 10.08.x) with the explicit parameter set in section 1. Never use /screen as-is.
5. **Post-flight gates.** Accept the output only if it is smaller and passes all checks:
   - per-page extracted text is identical or nearly identical (catches ToUnicode and ligature loss);
   - the counts of links, outlines, form fields, structure elements and XMP presence match;
   - page count and boxes match;
   - optionally, a rendered-page SSIM on downsampled renders stays above a threshold.
   
   If a check fails, fall back to the previous tier's output. Never overwrite the original by default.
6. **Codec policy.** DCT (prefer jpegli or mozjpeg when re-encoding ourselves), Flate, CCITT and JBIG2-lossless only. Never JXL, never Brotli, never write new JPX.

**Engine matrix** (inference from the sections above):

| Engine (latest seen) | Lossy images? | Typical gain | Keeps tags, forms, links, metadata? | Main risks |
|---|---|---|---|---|
| qpdf 12.4.3 / pikepdf 10.x | Only with `--optimize-images` | 0–25% | Yes (default) | Little gain on image-heavy files |
| MuPDF 1.28.7 / PyMuPDF 2.2 | Yes (per class, only if smaller) | 40–90% on image-heavy files (vendor claims) | Yes with `--structure=keep`, `-m` | Font-subset bugs; rewrite_images bugs reported 2025 |
| Ghostscript 10.08.1 | Yes (presets or custom) | Up to −95% | Tags no; forms flattened; links and outlines "often" kept | Text-layer bugs before 10.07.0; can grow files; colour and codec conversion |
| cpdf 2.8.1 / HexaPDF / pdfcpu / pypdf 6.18.0 | No (pypdf: manual quality) | 3–32% | Mostly (not fully verified) | Failures on encrypted or huge files (cpdf, HexaPDF) |
| pdfsizeopt (v9, 2023) | Lossless image re-encoding | −21% to −65% on TeX files (2009) | Hyperlinks claimed | Python 2, Ghostscript 9.05, fragile |

### Gaps
- License terms were not verified in this session. From background knowledge: Ghostscript, MuPDF and PyMuPDF are AGPL with commercial licensing from Artifex; qpdf is Apache-2.0; pikepdf MPL-2.0; pdfcpu Apache-2.0; pdfsizeopt GPL-2.0 (verified); cpdf AGPL/commercial. This could decide whether a closed-source Windows app can bundle Ghostscript or MuPDF.
- Official Windows binary availability and code-signing status for qpdf, MuPDF, Ghostscript and pdfcpu were not re-verified here. Only pdfsizeopt's win32exec package was confirmed.
- I found no published study comparing these engines' preservation of tags, forms and links on a common test suite (e.g., a PDF/UA-tagged and AcroForm corpus). Preservation claims above come from each project's own docs.
