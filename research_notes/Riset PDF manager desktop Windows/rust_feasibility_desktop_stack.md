# Rust feasibility for a Windows desktop PDF manager (max-but-readable compression, OCR, merge/split) vs alternative stacks — as of December 2026

> **Data-snapshot method (applies to all tables below):** registry and repository numbers were pulled on **2026-12-12** from the crates.io API (`/api/v1/crates/<name>`; "90-day" = crates.io `recent_downloads`), PyPI JSON API, npm registry, NuGet flat-container API, GitHub data via the ungh.cc caching proxy of the GitHub API (the direct GitHub API was rate-limited), GitHub release assets (via the same proxy), and the NVD CVE API 2.0. Star counts are rounded snapshots and drift daily. Each row cites the canonical page (crates.io / GitHub / PyPI) where a reader can re-check the number.

## Q1. Rust popularity/adoption — and does popularity matter for this project?

### Takeaway
Rust is still the Stack Overflow "most admired" language (72% in 2025, down from 83% in 2024 and ~85% in 2023), its usage share is rising (12.6% → 14.8% of respondents), and Google, the Linux kernel and Microsoft have made concrete production commitments. For this specific project, though, popularity matters far less than whether **PDF/compression/OCR libraries are mature**. Popularity helps with tooling, examples and AI coding help. It does not substitute for qpdf/Ghostscript/Tesseract-grade engines.

### Cited Findings
- **SO 2025:** "Rust is yet again the most admired programming language (72%), followed by Gleam (70%), Elixir (66%) and Zig (64%)." Rust usage was 14.8% of all respondents and 14.5% of professional developers (31,771 responses to the language question). — [Stack Overflow Developer Survey 2025, Technology](https://survey.stackoverflow.co/2025/technology/)
- **SO 2024:** Rust was used by 12.6% of all respondents and 11.7% of professional developers (60,171 responses). — [SO Survey 2024, Technology](https://survey.stackoverflow.co/2024/technology). Rust was the most admired language with an 83% admiration rate. — [Stack Overflow blog, 2024 results](https://stackoverflow.blog/2025/01/01/developers-want-more-more-more-the-2024-results-from-stack-overflow-s-annual-developer-survey/)
- **SO 2023:** "nearly 85%" of developers who used Rust wanted to keep using it (the "admired" metric's first year). — [InfoWorld](https://www.infoworld.com/article/3699788/rust-most-admired-language-stack-overflow-survey-says.html)
- A secondary analysis calls 2025 the ninth consecutive year Rust led "most loved/admired". — [byteiota](https://byteiota.com/typescript-vs-rust-2025-why-most-loved-doesnt-mean-most-used/) (secondary; the "loved" and "admired" metrics differ before and after 2023)
- **Google/Android (Nov 13, 2025):** memory-safety vulnerabilities fell **below 20% of total Android vulnerabilities for the first time** in 2025. Google reports a **~1000x lower memory-safety vulnerability density** in Rust than in Android's C/C++, a **~4x lower rollback rate** for medium/large Rust changes, and **~25% less time in code review**. Google narrowly avoided its first Rust memory-safety bug (CVE-2025-48530, CrabbyAVIF). Android's 6.12 kernel ships its first production Rust driver. All figures are Google's own. — [Google Security Blog: "Rust in Android: move fast and fix things"](https://blog.google/security/rust-in-android-move-fast-fix-things/)
- **Linux kernel (Dec 2025):** the 2025 Maintainers Summit agreed that Rust "is no longer experimental". Kroah-Hartman noted that no CVE had yet been issued for Rust kernel code. Mixed GCC+LLVM builds are "still quite experimental". — [LWN](https://lwn.net/Articles/1049831/); [LKML patch "rust: conclude the Rust experiment"](https://lkml.iu.edu/2512.1/06201.html)
- **Microsoft:** In 2023 Microsoft announced it would rewrite parts of the Windows kernel in Rust. — [Techzine](https://www.techzine.eu/news/infrastructure/137484/microsoft-sets-2030-target-to-replace-c-and-c-with-rust/). In Dec 2025 Distinguished Engineer Galen Hunt posted a goal to "eliminate every line of C and C++ from Microsoft by 2030" using AI-assisted translation. He then clarified that this was a research project, not a Windows rewrite. — [Computerworld](https://www.computerworld.com/article/4111557/microsoft-is-not-rewriting-windows-in-rust.html); [TechRadar](https://www.techradar.com/computing/cloud-computing/microsoft-engineer-clarifies-speculation-around-plans-to-eliminate-c-c-languages-by-2030); [Igor's Lab](https://www.igorslab.de/en/microsoft-puts-the-brakes-on-speculation-about-a-full-rust-port-of-windows/)
- Microsoft's official `windows` crate (windows-rs) is at 0.101.0 (2026-11-30) with ~459M total downloads, a signal of first-party Rust-on-Windows investment. — [crates.io: windows](https://crates.io/crates/windows)
- **State of Rust 2025** (7,156 completed responses, Nov 17 – Dec 17, 2025, published Mar 2, 2026): "resource usage (slow compile times and storage usage) is still up there" among problems, and "concerns persist about the language becoming more and more complex". — [Rust Blog](https://blog.rust-lang.org/2026/03/02/2025-State-Of-Rust-Survey-results)

### Inferences
- "Most admired" measures satisfaction among people who already use Rust. It is not evidence that Rust's PDF ecosystem is ready. The admired score is falling (≈85% → 83% → 72%) while usage rises, which is normal as a language goes mainstream.
- The big-company adoption is mostly about **memory-safe systems code**, the same motivation that applies to parsing untrusted PDFs (see Q7). It is not about desktop GUI or document processing.
- For a solo developer, the practical benefit of popularity is better tooling, more Q&A, and better LLM assistance. The practical cost is that the domain-specific libraries (PDF optimization, OCR) still lag C/C++/Python (Q2–Q4).

### Gaps
- An official 2023 SO figure of 84.66% is commonly quoted, but I only found "nearly 85%" in InfoWorld.
- A secondary summary claimed 42.1% of State-of-Rust-2025 respondents worry about "insufficient industry adoption". The official blog text does not contain the number (it is in a chart image or the PDF), so it is unverified.
- No SO 2026 survey results were found. If the 2026 survey has been published, its Rust figures need checking.

---

## Q2. Rust PDF ecosystem maturity (Dec 2026) — is there a production-grade pure-Rust PDF optimizer/compressor?

### Takeaway
The Rust PDF ecosystem has grown fast in 2025–2026. lopdf is ubiquitous, hayro is a credible pure-Rust renderer/decoder family, and krilla/pdf-writer/typst-pdf are strong for *creation*. **There is still no production-grade pure-Rust PDF optimizer** with the capabilities of qpdf + Ghostscript/pdfwrite or OCRmyPDF's optimizer (object-stream rewriting, robust repair, image downsampling/recompression, font subsetting of existing files, JBIG2 for scans). The reliable Rust route is **bindings to C/C++ engines**: pdfium-render (PDFium, permissive), qpdf-rs (qpdf, Apache-2.0), or mupdf-rs (MuPDF, AGPL).

### Cited Findings
**PDF crates snapshot (2026-12-12):**

| Crate | Latest (date) | Total DL | 90-day DL | GitHub ★ | License | Key capability / limitation | Source |
|---|---|---|---|---|---|---|---|
| lopdf | 0.48.0 (2026-12-04) | 38.4M | 19.3M | ~2,305 | MIT | General manipulation; ~500 reverse deps | [crates.io](https://crates.io/crates/lopdf), [GitHub](https://github.com/J-F-Liu/lopdf) |
| pdf (pdf-rs) | 0.10.0 (2026-03-02) | 0.69M | 84k | ~1,737 | MIT | "Modifying and writing PDFs is still experimental" | [crates.io](https://crates.io/crates/pdf), [GitHub](https://github.com/pdf-rs/pdf) |
| pdfium-render | 0.9.7 (2026-12-06); README cites 0.9.8 | 4.72M | 2.39M | ~732 | MIT OR Apache-2.0 | Wraps Google PDFium (C++) | [crates.io](https://crates.io/crates/pdfium-render), [GitHub](https://github.com/ajrcarey/pdfium-render) |
| mupdf (mupdf-rs) | 0.8.0 (2026-06-22) | 1.81M | 171k | ~214 | **AGPL-3.0** | Full read/render/edit/save via MuPDF | [crates.io](https://crates.io/crates/mupdf), [GitHub](https://github.com/messense/mupdf-rs) |
| qpdf (qpdf-rs) | 0.3.8 (2026-11-28) | 68k | 17k | ~29 | MIT/Apache-2.0 | Safe bindings to the qpdf C API | [crates.io](https://crates.io/crates/qpdf), [GitHub](https://github.com/ancwrd1/qpdf-rs) |
| hayro | 0.10.0 (2026-12-07) | 8.16M | 6.01M | ~913 | Apache-2.0 OR MIT | Pure-Rust parse/interpret/render; read-only | [crates.io](https://crates.io/crates/hayro), [GitHub](https://github.com/LaurenzV/hayro) |
| hayro-syntax / -jpeg2000 / -jbig2 / -ccitt / -write | 0.10.0 / 0.6.0 / 0.5.0 / 0.6.0 / 0.10.0 (all 2026-12-07) | 9.63M / 10.53M / 9.71M / 11.76M / 4.19M | 7.03M / 8.71M / 7.68M / 9.74M / 2.62M | (same repo) | Apache-2.0 OR MIT | Pure-Rust parser and image decoders; hayro-write is "an internal crate and not meant for external use" | [crates.io hayro-jbig2](https://crates.io/crates/hayro-jbig2), [hayro-write](https://crates.io/crates/hayro-write) |
| krilla | 0.8.2 (2026-06-04) | 5.32M | 3.32M | ~511 | MIT OR Apache-2.0 | High-level PDF *creation* on top of pdf-writer | [crates.io](https://crates.io/crates/krilla), [GitHub](https://github.com/LaurenzV/krilla) |
| pdf-writer | 0.15.0 (2026-05-27) | 11.04M | 7.07M | ~752 | MIT OR Apache-2.0 | Low-level "step-by-step PDF writer" | [crates.io](https://crates.io/crates/pdf-writer) |
| printpdf | 0.13.1 (2026-12-03) | 4.66M | 1.86M | ~1,201 | MIT AND BSD-3-Clause | Create/read/write; image read "experimental" | [crates.io](https://crates.io/crates/printpdf) |
| oxidize-pdf | 5.7.0 (2026-12-03) | 240k | 147k | ~200 | MIT | Pure-Rust generate/parse/split/merge, PDF/A validation; **128 versions since 2025-07-10** | [crates.io](https://crates.io/crates/oxidize-pdf), [GitHub](https://github.com/bzsanti/oxidizePdf) |
| typst-pdf | 0.15.1 (2026-07-17) | 4.70M | 2.47M | Typst ~57,940 | Apache-2.0 | Typst's PDF exporter (depends on krilla) | [crates.io](https://crates.io/crates/typst-pdf) |
| pdf_oxide | 0.3.78 (2026-09-08) | 2.02M | 1.11M | ~1,227 | MIT OR Apache-2.0 | Extraction-focused, with self-reported speed claims | [crates.io](https://crates.io/crates/pdf_oxide), [GitHub](https://github.com/yfedoseev/pdf_oxide) |
| pdf-extract | 0.12.1 (2026-09-16) | 10.18M | 5.26M | n/a | MIT | Text extraction (built on lopdf) | [crates.io](https://crates.io/crates/pdf-extract) |
| pdfium (pdfium-rs) | 0.10.5 (2026-11-21) | 31k | 4k | n/a | GPL-3.0 | Alternative PDFium wrapper | [crates.io](https://crates.io/crates/pdfium) |

- **lopdf README:** "full support for creating and reading PDF object streams (PDF 1.5+ feature)". `save_modern()`/`use_xref_streams(true)` writes binary cross-reference streams. Encryption: "Currently only supports PDFs encrypted with empty passwords", "Password-protected PDFs require manual authentication (use `authenticate_password` method)", "Some encryption algorithms may not be fully supported". The merge example says outlines are "not supported yet". Incremental updates, pruning unused objects and repair of broken files are **not mentioned**. MSRV Rust 1.85. — [lopdf README](https://github.com/J-F-Liu/lopdf)
- **hayro README:** "you can use `hayro` and basically expect almost any PDF that renders in other viewers like Chrome (PDFium) or Firefox (pdf.js) to render correctly". It "excludes some more exotic features like knockout groups, CMYK blending or 3D content", "there are still many ways to trigger timeouts and OOM errors", and there are performance gaps "due to inefficiencies and lack of certain features, like glyph caching". "Providing support for document manipulation is out-of-scope." It has a visual regression suite of "1,600+ PDFs" and MSRV 1.92. — [hayro GitHub](https://github.com/LaurenzV/hayro). A hayro fork (`pdf-render`, beta) reports a median SSIM ≈0.98 against a PDFium oracle on a 1,000-PDF benchmark. This is the fork's own claim, not hayro's. — [docs.rs pdf-render](https://docs.rs/crate/pdf-render/latest)
- **hayro adoption:** crates.io reverse dependencies show `typst-library` depends on hayro-syntax. pdf_oxide, kreuzberg and docling-pdf depend on hayro-jbig2/hayro-jpeg2000. — [crates.io reverse deps: hayro-syntax](https://crates.io/crates/hayro-syntax/reverse_dependencies), [hayro-jbig2](https://crates.io/crates/hayro-jbig2/reverse_dependencies)
- **pdfium-render README:** binds at runtime to a prebuilt Pdfium dynamic library by default ("place an appropriate Pdfium library in the same folder as your compiled application", from [bblanchon/pdfium-binaries](https://github.com/bblanchon/pdfium-binaries/releases)). A `static` feature links statically. "Pdfium makes no guarantees about thread safety and should be assumed _not_ to be thread safe", so the crate serializes all calls behind a mutex. Features include rendering, text/image extraction, form filling, annotations, document concatenation and creating pages. No compression/optimization API is described. The default binding targets `pdfium_8179`. — [pdfium-render GitHub](https://github.com/ajrcarey/pdfium-render). pdfium-binaries' latest release is chromium/8206 (2026-12-09), and its linux-x64 archive is 4.0 MB (Windows asset size not captured). — [pdfium-binaries releases](https://github.com/bblanchon/pdfium-binaries/releases)
- **mupdf-rs README:** opens and authenticates encrypted files; renders; extracts; creates and edits (add pages, merge/copy/reorder pages); saves "with MuPDF PDF write options"; handles annotations, forms, redactions and embedded files. — [crates.io mupdf](https://crates.io/crates/mupdf). **Licensing:** MuPDF is AGPL. Artifex states that under the AGPL "your entire application that uses MuPDF must be distributed under the GNU AGPL", and that a commercial license lets "your application ... remain closed source". — [MuPDF license docs](https://mupdf.readthedocs.io/en/1.27.0/license.html). Ghostscript is likewise "available under both Open Source – AGPL and a commercial license agreement with Artifex". — [ghostscript.com/licensing](https://ghostscript.com/licensing)
- **qpdf-rs README:** "Rust safe bindings to a popular QPDF C++ library ... uses the QPDF C API". It is tested on `x86_64-pc-windows-msvc`. A `vendored` feature builds qpdf statically. Targets without prebuilt bindings need clang/libclang. The writer API exposes object-stream mode, stream compression and stream-data modes. — [crates.io qpdf](https://crates.io/crates/qpdf). Upstream **qpdf v12.4.3** was released 2026-12-05 (~5,653 ★). The Windows msvc64 zip is 28.1 MB and the installer 13.5 MB. — [qpdf releases](https://github.com/qpdf/qpdf/releases)
- **oxidize-pdf README:** "Pure Rust deployment ... without C bindings". "Explicit scope: page rasterization is not provided; use a renderer such as Pdfium". It offers optional Tesseract integration. Its benchmark claims ("6,311 one-page documents/sec") are self-measured. — [crates.io oxidize-pdf](https://crates.io/crates/oxidize-pdf)
- **pdf_oxide** markets itself as "The fastest Rust PDF library — 0.8ms mean, 5× faster than the industry leaders, 100% pass rate on 3,830 real-world PDFs". These are self-reported marketing claims focused on text extraction. — [crates.io pdf_oxide](https://crates.io/crates/pdf_oxide)
- **printpdf README:** "Images encoding / decoding (read support: experimental ...)". "Minifying file size (auto-subsetting fonts)" applies to *generated* documents. HTML-to-PDF "is still evolving". — [crates.io printpdf](https://crates.io/crates/printpdf)
- **pdf-rs README:** "Modifying and writing PDFs is still experimental." — [crates.io pdf](https://crates.io/crates/pdf)
- **No pure-Rust optimizer found:** crates.io searches for "pdf compress" (753 hits) and "pdf optimize" (597 hits), sorted by downloads, surfaced no dedicated PDF optimizer crate among the top results. Results were dominated by lopdf, hayro decoders, printpdf and Typst crates. — [crates.io search "pdf compress"](https://crates.io/search?q=pdf%20compress&sort=downloads)
- Very new pure-Rust PDF stacks (zpdf 0.23.0, pdfrum 0.5.3, pdfboss 2.17.0) each have under ~6k downloads. — [crates.io search "jbig2"](https://crates.io/search?q=jbig2&sort=downloads)

### Inferences
- **Production-grade pure-Rust compressor: no.** The pieces exist: lopdf for object rewriting, hayro decoders for JBIG2/JPX/CCITT, image encoders (Q3), krilla/pdf-writer for writing. A developer would have to write the optimizer logic themselves: image extraction, colour-space/ICC handling, SMask handling, downsampling, re-encoding, dedup, font-subsetting existing fonts, unused-object pruning, safe repair. That is exactly where qpdf/Ghostscript/OCRmyPDF have 10+ years of edge-case hardening.
- lopdf's encryption limits (empty-password auto-decrypt only, some algorithms not fully supported) and lack of documented repair make it risky as the *only* parser for arbitrary user PDFs. It is fine for merge/split/rotate on well-formed files, ideally with qpdf as a fallback or normalizer (`qpdf --decrypt`, `--object-streams=generate`, `--recompress-flate`).
- The hayro crates' download spikes (e.g., hayro-jpeg2000: 8.7M of 10.5M downloads in 90 days; the crate was created 2025-12-05) most likely come from being pulled in transitively (Typst, pdf_oxide, kreuzberg and others). They show adoption as a *dependency*, not standalone production use.
- PDFium is the safest permissive choice for rendering/thumbnails from Rust, but it is single-threaded per process. Per-page parallel rendering therefore needs multiple worker processes.
- MuPDF/mupdf-rs is the most capable single engine (render + edit + save), but AGPL forces either open-sourcing the entire app under AGPL or buying an Artifex licence.

### Gaps
- Exact Windows `pdfium.dll` size and per-crate fuzzing/RustSec status (e.g., panics/DoS in lopdf) were not collected.
- Whether lopdf now supports AES-256 decryption with user passwords (beyond the README statement) was not verified in code.
- krilla's PDF/A / PDF/UA feature list was not fetched (it is creation-only either way).

---

## Q3. Rust image-codec ecosystem for PDF image recompression

### Takeaway
Decoding is excellent in pure Rust (zune-jpeg, image, hayro-jpeg2000/jbig2/ccitt). **State-of-the-art lossy encoding still mostly comes from C libraries.** mozjpeg is used via bindings with awkward panic-based error handling. jpegli exists as Google's C++ library, plus a young, AGPL-licensed pure-Rust derivative. Bright spots are **oxipng** (pure-Rust lossless PNG optimizer, MIT) and a brand-new **pure-Rust JBIG2 encoder (jbig2enc-rust)**, which matters for scanned documents. Licensing traps: libimagequant is GPL-3.0 (or commercial), and jpegli-rs/zenjpeg shows AGPL on crates.io.

### Cited Findings
| Crate | Latest (date) | Total DL | ★ | License | Notes | Source |
|---|---|---|---|---|---|---|
| image | 0.25.10 (2026-03-10) | 290.7M | ~5,936 | MIT OR Apache-2.0 | General codec hub | [crates.io](https://crates.io/crates/image) |
| zune-jpeg | 0.5.15 (2026-03-26); 0.5.16-rc3 (2026-10-19) | 198.7M | zune-image ~514 | MIT OR Apache-2.0 OR Zlib | "A fast, correct and safe jpeg decoder in pure Rust" (decoder only) | [crates.io](https://crates.io/crates/zune-jpeg) |
| jpeg-encoder | 0.7.1 (2026-07-27) | 12.6M | ~37 | (MIT OR Apache-2.0) AND IJG | Baseline + progressive, chroma subsampling, optimized Huffman tables, custom quant tables, "No unsafe by default". No trellis/perceptual tuning listed | [crates.io](https://crates.io/crates/jpeg-encoder) |
| mozjpeg (bindings) | 0.10.13 (2025-02-18) | 5.49M | ~89 | IJG | Wraps C MozJPEG. "Error handling can't use Result ... needs to depend on Rust's resume_unwind (a panic)", so every call must be wrapped in `catch_unwind`. mozjpeg-sys needs nasm | [crates.io](https://crates.io/crates/mozjpeg), [mozjpeg-sys](https://crates.io/crates/mozjpeg-sys) |
| jpegli (crate) | 0.1.0 (2024-04-09) | 10.5k | — | BSD-3-Clause | Dormant binding | [crates.io](https://crates.io/crates/jpegli) |
| jpegli-rs → zenjpeg | 0.12.0 (2026-01-24) | 1.3k | ~18 | **AGPL-3.0-or-later** (crates.io record) | "Being renamed to zenjpeg"; pure Rust, `#![forbid(unsafe_code)]` by default; jpegli adaptive quantization + mozjpeg-style trellis; "XYB support is currently poor, ~5 SSIMULACRA2 behind C++" | [crates.io](https://crates.io/crates/jpegli-rs), [GitHub](https://github.com/imazen/jpegli-rs) |
| oxipng | 10.2.1 (2026-09-02) | 2.70M | ~4,365 | MIT | "Multithreaded lossless PNG/APNG compression optimizer"; Windows CLI zip 0.5 MB | [crates.io](https://crates.io/crates/oxipng), [releases](https://github.com/oxipng/oxipng/releases) |
| imagequant (libimagequant) | 4.4.1 (2025-07-13) | 1.59M | ~943 | **GPL-3.0-or-later** or commercial | RGBA → 8-bit palette (pngquant engine); "For use in closed-source software ... " needs a commercial licence | [crates.io](https://crates.io/crates/imagequant) |
| jpeg2k (OpenJPEG bindings) | 0.11.0 (2026-11-13) | 358k | — | MIT/Apache-2.0 | JPEG 2000 encode/decode via C OpenJPEG | [crates.io](https://crates.io/crates/jpeg2k) |
| openjpeg-sys | 1.0.12 (2025-04-16) | 475k | — | BSD-2-Clause | FFI | [crates.io](https://crates.io/crates/openjpeg-sys) |
| hayro-jpeg2000 / hayro-jbig2 / hayro-ccitt | 0.6.0 / 0.5.0 / 0.6.0 (2026-12-07) | 10.5M / 9.7M / 11.8M | (hayro) | Apache-2.0 OR MIT | Memory-safe pure-Rust **decoders** only | [crates.io](https://crates.io/crates/hayro-jbig2) |
| jbig2dec (bindings) | 0.3.1 (2020-12-27) | 15.5k | — | GPL-3.0 | Stale | [crates.io](https://crates.io/crates/jbig2dec) |
| **jbig2enc-rust** | 0.6.2 (2026-11-24); 7 versions | 23.9k (23.8k in 90 days) | (exprim repo) | MIT AND Apache-2.0 | Pure-Rust JBIG2 **encoder** + decoder (see below) | [crates.io](https://crates.io/crates/jbig2enc-rust) |
| imageproc | 0.27.0 (2026-06-02) | 16.4M | ~992 | MIT | Thresholding/morphology for binarization | [crates.io](https://crates.io/crates/imageproc) |
| fast_image_resize | 6.2.0 (2026-11-20) | 27.7M | — | MIT OR Apache-2.0 | SIMD resampling (downsampling) | [crates.io](https://crates.io/crates/fast_image_resize) |
| zopfli / libdeflater / flate2 | 0.8.4 / 1.27.0 / 1.1.11 | 192M / 5.5M / 965M | — | Apache-2.0 / Apache-2.0 / MIT OR Apache-2.0 | Max-ratio Deflate (pure-Rust zopfli) for Flate streams | [zopfli](https://crates.io/crates/zopfli), [libdeflater](https://crates.io/crates/libdeflater), [flate2](https://crates.io/crates/flate2) |
| lcms2 | 6.3.0 (2026-11-18) | 9.0M | — | — | Wrapper for Little CMS (ICC handling) | [crates.io](https://crates.io/crates/lcms2) |

- **jbig2enc-rust README:** "A JBIG2 encoder and decoder in pure Rust ... No C library". The encoder handles generic regions and "Symbol dictionaries and text regions: connected components, glyph matching, shared dictionaries across pages". It offers "Explicit presets ... pixel-exact symbol coding, measured maximum-compression planning (exact or bounded lossy), and the legacy fast lossy modes", plus PDF embedding (globals + page streams) and "No panics on malformed input". The project is very young (0.5.x mid-2026, 0.6.0 on 2026-11-02). — [crates.io jbig2enc-rust](https://crates.io/crates/jbig2enc-rust)
- **JBIG2 readability risk:** OCRmyPDF removed lossy JBIG2 "because of character substitution risk" (`--jbig2-lossy` is now ignored with a warning) and keeps lossless JBIG2 via the external jbig2enc. — [OCRmyPDF JBIG2 docs](https://ocrmypdf.readthedocs.io/en/latest/jbig2.html); [OCRmyPDF optimizer docs](https://ocrmypdf.readthedocs.io/en/latest/optimizer.html)
- **jpegli:** Google claims "a 35% compression ratio improvement at high quality compression settings", with API/ABI compatibility with libjpeg-turbo and MozJPEG, based on a crowdsourced rater study (Cloudinary Image Dataset '22). — [Google Open Source Blog, Apr 2024](https://opensource.googleblog.com/2024/04/introducing-jpegli-new-jpeg-coding-library.html). An independent test on the libjpeg-turbo list found the benefit "seems to depend on the image" and baseline encoding "much slower". — [libjpeg-turbo-users post](https://groups.google.com/d/msgid/libjpeg-turbo-users/2213c40a-1ac1-49cb-9f22-f39b17c84172%40virtualgl.org). google/jpegli repo ~423 ★. — [GitHub](https://github.com/google/jpegli)

### Inferences
- **Highest-quality lossy JPEG re-encoding** (mozjpeg trellis, jpegli adaptive quantization) in a Rust app today means linking C/C++ (mozjpeg-sys, or jpegli via its libjpeg-compatible API) or accepting the AGPL zenjpeg. Pure-Rust `jpeg-encoder` is safe and permissive but has no trellis or perceptual optimization, so it compresses less at equal quality. That is a direct hit on "maximum-but-readable".
- **Scans (the biggest wins):** lossless JBIG2 for bitonal pages, plus optional MRC-style splitting, is where most compression comes from. jbig2enc-rust is promising (pure Rust, explicit "pixel-exact" presets that avoid the symbol-substitution problem), but it is months old with ~24k downloads. Treat it as experimental. Validate it against jbig2enc/hayro-jbig2/pdf.js decoders before trusting it.
- **Licensing:** pngquant-quality palette reduction (libimagequant) is GPL-3.0 unless a commercial licence is bought, which matters if the app is not GPL. oxipng (MIT) plus zopfli (Apache-2.0) are safe, permissive building blocks for lossless PNG/Flate gains.
- JPEG 2000 *encoding* still needs OpenJPEG (C). JPX rarely beats a well-tuned JPEG enough to justify reader-compatibility risk in a "readable" product.

### Gaps
- No independent quality-per-byte benchmark was found comparing jpeg-encoder vs mozjpeg vs jpegli vs zenjpeg on document images (text-heavy scans).
- The exprim/jbig2enc-rust repo's star count, test corpus and fuzzing status were not retrieved. Compression ratio versus agl/jbig2enc is unverified.
- Whether zenjpeg offers a commercial licence (and the exact licence of the renamed crate) was not verified.

---

## Q4. OCR from Rust

### Takeaway
Pure-Rust OCR (**ocrs**) is explicitly an "early preview", Latin-only, with no published accuracy benchmarks. It is not yet fit to be the sole OCR engine of a reliability-first product. Production-grade OCR from Rust means (a) **Tesseract** via bindings (tesseract-rs builds it; leptess is stale) or as a CLI sidecar, or (b) **PaddleOCR/RapidOCR ONNX models via `ort`** (oar-ocr). Note that `ort` 2.0 is *still a release candidate* after years.

### Cited Findings
| Crate | Latest (date) | Total DL | ★ | License | Notes | Source |
|---|---|---|---|---|---|---|
| ocrs | 0.14.0 (2026-11-08) | 849k | ~1,932 | MIT OR Apache-2.0 | Pure-Rust OCR on the RTen engine (rten 0.28.0) | [crates.io](https://crates.io/crates/ocrs), [GitHub](https://github.com/robertknight/ocrs) |
| tesseract-rs | 0.6.1 (2026-12-03) | 140k | ~36 | MIT | Builds Tesseract + Leptonica, or links via pkg-config/vcpkg. "Optional embedded tessdata for single-binary deployment"; Windows supported | [crates.io](https://crates.io/crates/tesseract-rs) |
| tesseract (antimatter15) | 0.15.2 (2025-04-19) | 318k | ~177 | MIT | Higher-level bindings (tesseract-sys 0.6.3, 2025-06-14) | [crates.io](https://crates.io/crates/tesseract) |
| leptess | 0.14.0 (**2023-02-21**) | 331k | ~286 | MIT | Stale (repo last pushed 2024-01) | [crates.io](https://crates.io/crates/leptess) |
| ort | **2.0.0-rc.15** (2026-10-19) | 30.6M | ~2,647 | MIT OR Apache-2.0 | "A safe Rust wrapper for ONNX Runtime 1.31"; no stable 2.x | [crates.io](https://crates.io/crates/ort) |
| oar-ocr | 0.11.2 (2026-12-03) | 421k | ~224 | Apache-2.0 | PP-OCR models incl. PP-OCRv6, layout/table analysis, CPU/GPU, model auto-download | [crates.io](https://crates.io/crates/oar-ocr) |
| paddle-ocr-rs | 0.6.1 (2025-08-31) | 28k | — | Apache-2.0 | Smaller alternative | [crates.io](https://crates.io/crates/paddle-ocr-rs) |

- **ocrs README:** "ocrs is currently in an early preview. Expect more errors than commercial OCR engines." It "currently recognizes the Latin alphabet only (eg. English)". No accuracy numbers or benchmarks are published on the README. — [ocrs GitHub](https://github.com/robertknight/ocrs)
- **Upstream engine maturity (stars, 2026-12-12):** Tesseract ~77,865 ★. — [GitHub](https://github.com/tesseract-ocr/tesseract). PaddleOCR ~94,163 ★. — [GitHub](https://github.com/PaddlePaddle/PaddleOCR). RapidOCR ~8,780 ★. — [GitHub](https://github.com/RapidAI/RapidOCR). OCRmyPDF ~35,541 ★, v17.15.1 (2026-12-06), MPL-2.0. — [PyPI](https://pypi.org/project/ocrmypdf/), [GitHub](https://github.com/ocrmypdf/OCRmyPDF). Python packages: rapidocr 3.10.1 (2026-12-08), paddleocr 3.8.0 (2026-12-03). — [PyPI rapidocr](https://pypi.org/project/rapidocr/), [PyPI paddleocr](https://pypi.org/project/paddleocr/)
- NVD keyword counts: Tesseract 19 CVEs, Leptonica 15 CVEs (snapshot 2026-12-12). — [NVD API](https://services.nvd.nist.gov/rest/json/cves/2.0?keywordSearch=Tesseract)

### Inferences
- For a reliability-first product, the OCR text layer should come from a mature engine (Tesseract via CLI/bindings, or PP-OCR via ONNX Runtime). ocrs can be an optional "zero-dependency" mode later.
- The hard part of "OCR'd PDF" is not recognition alone. It is producing a correct invisible text layer (hOCR/ALTO → PDF), deskew/rotation, and preserving the original images. OCRmyPDF solves this in Python, while Rust has no equivalent end-to-end crate. A Rust implementation would have to rebuild it (Tesseract can emit a text-only PDF via its `pdf` renderer, which can be overlaid with qpdf; that is an inference and not verified here).
- Running ONNX Runtime from Rust is technically mature in practice (30M+ downloads of `ort`). The perpetual RC status is a governance/versioning risk, not necessarily a quality one.

### Gaps
- No head-to-head accuracy data (ocrs vs Tesseract vs PP-OCR) on document scans was found. Language-specific quality, e.g. for Indonesian (Latin script), is unknown for ocrs.
- Windows-distributable size of Tesseract (binaries + traineddata) was not collected.

---

## Q5. Desktop UI frameworks on Windows — measured footprints, WebView2, Tauri sidecars/updater/bundlers

### Takeaway
On Windows, **Tauri's big, reliable advantage is installer/disk size** (≈3 MB build vs ≈374 MB for Electron on the same CI). Its **RAM advantage largely disappears on Windows**, because WebView2 is Chromium-based and multi-process: one CI benchmark measured Tauri ≈313 MB vs Electron ≈282 MB (main + child processes, release). WebView2 is part of Windows 11 and present on "the vast majority" of Windows 10 devices. Tauri 2.13 has first-class sidecars (`externalBin`), MSI/NSIS bundlers and a mandatory-signature updater, which fits an "orchestrate external engines" architecture well. Rust-native GUIs (egui/Slint/iced) have no rigorous comparative footprint data.

### Cited Findings
- **Versions (2026-12-12):** Tauri **2.13.0** stable (2026-11-28; 3.0.0-alpha.6 in development), ~113,615 ★, 53.6M crate downloads. tauri-plugin-updater 2.14.1, tauri-plugin-shell 2.6.0, tauri-bundler 2.11.0, @tauri-apps/cli 2.13.0. — [crates.io tauri](https://crates.io/crates/tauri), [GitHub](https://github.com/tauri-apps/tauri), [npm @tauri-apps/cli](https://www.npmjs.com/package/@tauri-apps/cli). Electron **45.7.0**, ~124,388 ★. — [npm electron](https://www.npmjs.com/package/electron), [GitHub](https://github.com/electron/electron). egui 0.38.0 (2026-12-01, ~32,768 ★); Slint 1.19.1 (2026-11-24, ~24,947 ★, **GPL-3.0-only OR Slint royalty-free OR commercial**); iced 0.14.0 (2025-12-07, ~32,254 ★); Dioxus 0.7.10 stable (2026-07-30; 0.8.0-alpha.4), ~40,067 ★; gpui 0.3.0 (2026-12-09). — [crates.io egui](https://crates.io/crates/egui), [slint](https://crates.io/crates/slint), [iced](https://crates.io/crates/iced), [dioxus](https://crates.io/crates/dioxus), [gpui](https://crates.io/crates/gpui). Avalonia 12.2.1 (~31,924 ★); Windows App SDK (WinUI 3) 2.7.2; Flutter ~181,642 ★; PySide6 6.12.1 (2026-12-01, LGPL-3.0/GPL). — [NuGet Avalonia](https://www.nuget.org/packages/Avalonia), [NuGet Microsoft.WindowsAppSDK](https://www.nuget.org/packages/Microsoft.WindowsAppSDK), [PyPI PySide6](https://pypi.org/project/PySide6/)
- **Independent cross-framework benchmark (GitHub CI, Windows x64, empty app, README "Last Update" 12/2026):**

| Framework | Build size | Build time | RAM main+children (Debug ⇒ Release) | Free-RAM delta (Release) | Start (Release) |
|---|---|---|---|---|---|
| Electron | ≈374 MB | ≈5,879 ms | ≈363 ⇒ **≈282 MB** | ≈84 MB | ≈193 ms |
| Tauri | **≈3 MB** | ≈235,722 ms | ≈451 ⇒ **≈313 MB** | ≈181 MB | ≈658 ms |
| Wails | ≈11 MB | ≈5,790 ms | ≈506 ⇒ ≈318 MB | ≈188 MB | ≈575 ms |
| Flutter | ≈25 MB | ≈45,154 ms | ≈891 ⇒ ≈104 MB | ≈82 MB | ≈126 ms |
| NW.js | ≈585 MB | ≈9,112 ms | ≈548 ⇒ ≈367 MB | ≈137 MB | ≈674 ms |
| Neutralino | ≈2 MB | ≈212 ms | ≈573 ⇒ ≈515 MB | ≈327 MB | ? |

  The caveats are the README's own: run on GitHub CI, "there are ways to make measurements more accurate (e.g., multiple runs)", hardware unstated, compare only on the same OS/arch. — [Elanis/web-to-desktop-framework-comparison](https://github.com/Elanis/web-to-desktop-framework-comparison)
- **Better Stack (macOS only, updated Jul 20, 2026; startup = median of 10 launches):** Tauri 57 MB bundle / 311 ms / 109 MB idle (main process alone ≈36 MB); Electron 323 MB / 273 ms / 128 MB. No Windows data. — [Better Stack](https://betterstack.com/community/guides/scaling-nodejs/tauri-vs-electron-vs-deno-vs-electrobun/)
- **Hopp (macOS, Jul 7, 2025, N=1, 6 windows):** Tauri 8.6 MiB vs Electron 244 MiB bundle; ~172 MB vs ~409 MB RAM; build 1:20.94 vs 15.8 s. The author says to take it "with a grain of salt". — [DEV: gethopp](https://dev.to/gethopp/tauri-vs-electron-performance-bundle-size-and-the-real-trade-offs-1el4)
- Other blog benchmarks report conflicting numbers (idle RAM gaps from ~15% to ~75%; startup "negligible" to "3.7x faster"), mostly without methodology. — [levminer DEV post](https://dev.to/levminer/tauri-vs-electron-real-world-application-eah); [tech-insider](https://tech-insider.org/tauri-vs-electron-2026/) (marketing-grade; not relied on)
- **WebView2 on Windows:** "The Evergreen WebView2 Runtime will be included as part of the Windows 11 operating system"; "The vast majority of Windows 10 devices have the WebView2 Runtime installed already", but "a small number of Windows 10 devices don't", so apps should check and install. Evergreen binaries are hard-linked with Edge "when they are on the same version", which helps disk/memory. "The Fixed Version binaries are over 250 MB." On Windows 10, unpackaged apps using Fixed Version ≥120 need extra `icacls` steps. (Page updated 2026-10-02.) — [Microsoft Learn: WebView2 distribution](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution)
- **Tauri Windows bundling:** MSI (WiX Toolset v3; "can **only be created on Windows**") or NSIS `-setup.exe`. WebView2 install modes and the installer size they add: `downloadBootstrapper` 0 MB (default), `embedBootstrapper` ~1.8 MB, `offlineInstaller` ~127 MB, `fixedVersion` ~180 MB. NSIS installs per-user by default (no admin, `%LOCALAPPDATA%`). — [Tauri v2: Windows Installer](https://v2.tauri.app/distribute/windows-installer/)
- **Tauri sidecars:** `bundle.externalBin` lists binaries. Each needs a `-$TARGET_TRIPLE` suffix (get it with `rustc --print host-tuple`). They are spawned via the shell plugin (`app.shell().sidecar("name")`, or `Command.sidecar` in JS) with capability permissions (`shell:allow-execute`/`shell:allow-spawn`, `"sidecar": true`) and argument validators (regex). The docs cite "a `pyinstaller`-packaged API server" as a common use case. — [Tauri v2: Embedding External Binaries](https://v2.tauri.app/develop/sidecar/)
- **Tauri updater:** "Tauri's updater needs a signature to verify that the update is from a trusted source. This cannot be disabled." It works with MSI and NSIS. `installMode` is passive (default) / basicUi / quiet. "On Windows the application is automatically exited when the install step is executed". Losing the private key means no more updates for installed users. — [Tauri v2: Updater plugin](https://v2.tauri.app/plugin/updater/)
- **Rust-native GUI footprints (anecdotal only):** one developer cut a monitoring app from ~135 MB to ~30 MB RAM by moving from egui to Slint's software renderer. — [DEV](https://dev.to/trystan_sarrade/how-i-took-my-rust-gui-from-135-mb-to-30-mb-by-ditching-the-gpu-2i7d). A 2026 comparison calls iced the most "product-grade" feel of egui/iced/Slint. — [pistack](https://www.pistack.xyz/posts/2026-08-25-rust-gui-frameworks-egui-iced-slint-comparison/)
- **.NET data points:** a community Avalonia Native AOT template reports ~18 MB size, ~20 MB RAM and a ~13 MB NSIS installer. — [AvaloniaAOT template](https://github.com/lixinyang123/AvaloniaAOT). Uno Platform's .NET 10 benchmark on Windows: managed → Native AOT memory 282 → 212 MB, first frame 1,045 → 300 ms, but the AOT publish was 39% *larger* on Windows. — [Uno Platform](https://platform.uno/?p=61998)

### Inferences
- For a PDF tool, the UI is not the bottleneck. **Engine sizes dominate the installer**: Ghostscript's 64-bit installer is 65.1 MB, qpdf's zip 28.1 MB, a PDFium archive ~4 MB (Q8 has full app sizes). Tauri's few-MB shell versus Electron's ~100–370 MB is still a real distribution and trust win (smaller downloads, fewer AV heuristics on huge unpacked trees). Its RAM claims should not be used as a selling point on Windows.
- A PDF manager needs a high-quality **page viewer/thumbnail grid**. In Tauri that means either rendering via PDFium/MuPDF in Rust and streaming bitmaps to the WebView, or using pdf.js inside WebView2. The latter is the same engine Firefox uses, but it adds a second parser of untrusted input inside the UI process.
- Rust-native GUIs (egui/iced/Slint) give the smallest footprint but have weaker accessibility, text input and complex-widget support than WebView2/WPF/Qt, and the footprint evidence is anecdotal. They are best for internal tools, and riskier for a polished consumer Windows app. Slint's GPL/royalty-free/commercial licence choice needs a decision up front.
- Tauri's release build time (≈236 s on CI vs ≈6 s for Electron) is a real productivity cost for a solo developer. Incremental debug builds are much faster, but this was not measured here.

### Gaps
- No rigorous Windows-native benchmark of WPF vs WinUI 3 vs Avalonia vs PySide6 vs Tauri on the same app (installer, idle RAM, cold start) was found.
- WebView2 penetration on Windows 10 is only "vast majority" (no percentage published).

---

## Q6. Python desktop packaging on Windows (PyInstaller vs Nuitka vs Briefcase) and Python as a Tauri sidecar

### Takeaway
Python offers the most battle-tested PDF tooling (pikepdf/qpdf, OCRmyPDF, PyMuPDF), but Windows distribution is its weak point. **PyInstaller executables are regularly flagged by antivirus**, the project explicitly won't fix this, and code signing and vendor submissions are the main mitigations. One-file builds add startup overhead. Nuitka builds are slower, and size claims conflict. Python can run as a **Tauri sidecar** (officially documented pattern) or be embedded via **pytauri** (PyO3; "fairly young").

### Cited Findings
- **Versions (2026-12-12):** PyInstaller 6.22.3 (2026-09-12; GPLv2-or-later with bootloader exception), ~13,177 ★. — [PyPI](https://pypi.org/project/pyinstaller/), [GitHub](https://github.com/pyinstaller/pyinstaller). Nuitka 4.4.2 (2026-12-08), ~15,278 ★; PyPI metadata lists "GNU Affero General Public License v3". — [PyPI](https://pypi.org/project/nuitka/). Briefcase 0.4.8 (2026-12-09, BSD-3-Clause), ~3,379 ★. — [PyPI](https://pypi.org/project/briefcase/). pikepdf 10.18.4 (2026-12-05, MPL-2.0; win_amd64 wheel ~4 MB). — [PyPI](https://pypi.org/project/pikepdf/). PyMuPDF 2.2 (2026-11-25; **AGPL or Artifex commercial**; win_amd64 wheel 63.1 MB). — [PyPI](https://pypi.org/project/pymupdf/). pypdfium2 5.15.2 (2026-11-09; BSD-3/Apache-2.0; wheel 4.2 MB). — [PyPI](https://pypi.org/project/pypdfium2/)
- **AV false positives:** PyInstaller maintainers believe the shared bootloader is the trigger, since malware also uses PyInstaller. Issues are closed "either with a terse and probably sarcastic comment or no comment at all. False positives should instead be reported to the vendors". — [pyinstaller#6062](https://github.com/pyinstaller/pyinstaller/issues/6062). PyInstaller #5579/#5580 set the PE checksum, which "appeases McAfee and inconsistently fixes MS Defender". — [pyinstaller#5579](https://github.com/pyinstaller/pyinstaller/issues/5579). A real case: Defender flagged a PyInstaller release as "Trojan:Win32/Meterpreter!ml". — [tgtg#485](https://github.com/Der-Henning/tgtg/issues/485). Signing helps, and Defender reputation scoring treats never-seen binaries as suspicious. — [discuss.python.org thread](https://discuss.python.org/t/pyinstaller-false-positive/43171); [vba-edit#24](https://github.com/markuskiller/vba-edit/issues/24)
- **Startup/size:** one 2026 measurement (20-line script, Linux, Python 3.12, best of 5) found PyInstaller onefile startup 150 ms vs onedir 36 ms, i.e. "114 ms of pure overhead" for onefile. — [pistack 2026-09-10](https://www.pistack.xyz/posts/2026-09-10-python-executable-packaging-pyinstaller-nuitka-cxfreeze-comparison/). Nuitka vs PyInstaller size claims conflict: a PySide6 test repo says Nuitka is smaller but PyInstaller builds faster ([Erriez/pyside6-nuitka-test](https://github.com/Erriez/pyside6-nuitka-test)), while a handbook says Nuitka binaries are larger ([pydevtools](https://pydevtools.com/handbook/reference/nuitka.md)). Qt officially documents both PyInstaller and Nuitka deployment for PySide6. — [Qt for Python & Nuitka](https://doc.qt.io/qtforpython-6.11/deployment/deployment-nuitka.html)
- **PySide6/PyQt bundle size:** a minimal PyQt6 Windows PyInstaller build is estimated at 30–80 MB (secondary estimate). — [pythonguis FAQ](https://www.pythonguis.com/faq/packaged-installer-file-sizes/). On Linux a PySide6 onedir reached >600 MB because extension modules pull in QtQml (86.9 MB on macOS). — [pyinstaller#6447](https://github.com/pyinstaller/pyinstaller/issues/6447)
- **Python as Tauri sidecar:** the Tauri docs list a "`pyinstaller`-packaged API server" as a typical sidecar. — [Tauri sidecar docs](https://v2.tauri.app/develop/sidecar/). **pytauri** is "Tauri binding for Python through Pyo3", with "No IPC ... overhead". It can be packaged as standalone executables via tauri-cli, a `pytauri-wheel` route needs no Rust compiler, and it calls itself "a fairly young project", "difficult to maintain without incentives". ~1,438 ★, Apache-2.0, PyPI pytauri 0.8.0 (2025-09-01). — [GitHub pytauri](https://github.com/pytauri/pytauri), [PyPI](https://pypi.org/project/pytauri/)
- pyo3 (Rust↔Python bindings) is at 0.30.1 with ~334M downloads, a mature bridge if Rust code needs to call Python or the reverse. — [crates.io pyo3](https://crates.io/crates/pyo3)

### Inferences
- **For a "trustworthy" brand, AV false positives are a reliability problem, not a cosmetic one.** A Python engine needs an Authenticode-signed build, onedir mode (not onefile), and ideally submission to Microsoft before each release. A Rust/C++ sidecar avoids the PyInstaller-bootloader reputation problem, though any new unsigned binary can still trip SmartScreen.
- A Python sidecar adds roughly 30–150+ MB, depending on whether PyMuPDF/Qt/NumPy/OpenCV are pulled in (inferred from the wheel sizes above). It adds per-invocation start cost unless kept as a long-running worker process.
- Licence check for a closed-source product: PyMuPDF and Ghostscript are AGPL; pikepdf, OCRmyPDF and qpdf are MPL-2.0/Apache-2.0-friendly; PySide6 is LGPL (dynamic linking OK). Nuitka's licence on PyPI needs verification before relying on it.

### Gaps
- No rigorous Windows measurement of PyInstaller vs Nuitka vs Briefcase for a PySide6 or engine-only app (size, cold start, AV detection rate across VirusTotal engines) was found.
- No data on whether Nuitka-built binaries have lower AV false-positive rates (only blog claims).
- Whether Nuitka's licence change, if real, affects distributed compiled output is unverified.

---

## Q7. Performance and memory-safety: does Rust matter if C/C++ engines do the heavy lifting?

### Takeaway
If Ghostscript/qpdf/PDFium/Tesseract do the heavy work, **Rust's raw speed is mostly irrelevant**. Throughput is bound by the engines, and per-page parallelism comes from running several engine *processes*, which any language can orchestrate. Rust's real value is **memory safety for whatever untrusted-input parsing you write yourself**, plus a safe, low-overhead orchestrator. But the C/C++ engines remain the main attack surface. They carry the largest CVE counts (Ghostscript 201, Xpdf 184, PDFium 145, Poppler 143 by NVD keyword) and include actively exploited RCEs. So process isolation and timely engine updates matter more than the language of the shell.

### Cited Findings
- **Industry memory-safety stats:** "~70% of the vulnerabilities Microsoft assigns a CVE each year continue to be memory safety issues" (2019, ~12 years of data). — [MSRC blog](https://msrc.microsoft.com/blog/2019/07/a-proactive-approach-to-more-secure-code/); [MSRC: We need a safer systems programming language](https://www.microsoft.com/en-us/msrc/blog/2019/07/we-need-a-safer-systems-programming-language). Chromium: "Around 70% of our high severity security bugs are memory unsafety problems" (912 high/critical bugs since 2015). — [Chromium Memory Safety](https://www.chromium.org/Home/chromium-security/memory-safety/). Android: memory-safety bugs below 20% of vulnerabilities in 2025, ~1000x lower density in Rust (self-reported). — [Google](https://blog.google/security/rust-in-android-move-fast-fix-things/)
- **NVD CVE counts (API 2.0 snapshot 2026-12-12; keyword = CVE description mentions the term; CPE = product match):** Ghostscript 201 (CPE `artifex:ghostscript` 129); Xpdf 184; PDFium 145; Poppler 143 (CPE `freedesktop:poppler` 88); OpenJPEG 107; MuPDF 73 (CPE 67); jbig2dec 22; qpdf 20 (CPE 19); Tesseract 19; pdf.js 16; Leptonica 15; Apache PDFBox 9; lopdf 0. — [NVD CVE API, e.g. keywordSearch=Ghostscript](https://services.nvd.nist.gov/rest/json/cves/2.0?keywordSearch=Ghostscript). (Keyword counts include incidental mentions, CPE counts depend on NVD tagging, and many Ghostscript CVEs are PostScript sandbox-logic bugs rather than memory corruption.)
- **Exploited in the wild:** CVE-2024-29510, a Ghostscript ≤10.03.0 format-string bug in the uniprint device, lets an attacker escape `-dSAFER` and execute code. Attackers used EPS files disguised as JPGs. It was fixed in 10.03.1, and a Metasploit module exists. — [BleepingComputer](https://www.bleepingcomputer.com/news/security/rce-bug-in-widely-used-ghostscript-library-now-exploited-in-attacks/); [Codean Labs write-up](https://codeanlabs.com/2024/07/cve-2024-29510-ghostscript-format-string-exploitation/). Current Ghostscript is 10.08.0 (gs10080, 2026-09-08); the Win64 installer is 65.1 MB. — [ghostpdl-downloads releases](https://github.com/ArtifexSoftware/ghostpdl-downloads/releases)
- **Rust ≠ DoS-proof:** hayro warns "there are still many ways to trigger timeouts and OOM errors". — [hayro](https://github.com/LaurenzV/hayro). PdfCraft (pure Rust) says fuzzing "still turns up crashes and hangs on hostile files". — [PdfCraft](https://github.com/storytold/pdfcraft). The mozjpeg Rust wrapper signals libjpeg errors via panics, so with `panic=abort` "any JPEG error will abort the process". — [crates.io mozjpeg](https://crates.io/crates/mozjpeg)
- **Parallelism constraint:** PDFium "should be assumed _not_ to be thread safe", and pdfium-render serializes all calls through a mutex. — [pdfium-render](https://github.com/ajrcarey/pdfium-render)

### Inferences
- **Where Rust's performance does matter:** any work done *in-process* between engine calls. Examples are decoding and re-encoding thousands of images (zune-jpeg, fast_image_resize, mozjpeg/jpegli, oxipng are all SIMD and multithreaded), JBIG2 symbol matching, and parallel per-page pipelines using rayon. Python can match this only by delegating to C extensions (NumPy/Pillow/OpenCV), which it usually does.
- **Large PDFs:** memory blow-ups usually come from fully loading documents or decoding all images at once. Streaming page-by-page in separate worker processes (one per core, each with a memory cap) is the robust pattern in any language. Rust makes the orchestrator lean and makes crashes in engines recoverable (child-process isolation).
- **Security posture for untrusted PDFs:** a Rust shell that never parses PDFs itself, plus C/C++ engines run as sandboxed, low-privilege child processes (Ghostscript with `-dSAFER`, kept current), is materially safer than linking those engines in-process, whatever the host language. Pure-Rust parsing (hayro/lopdf) removes memory-corruption RCE classes but still needs timeouts and memory limits against DoS.
- Since qpdf has the smallest CVE history of the C++ engines here (~20) and an Apache licence, it is the natural "structural" engine. Ghostscript gives the best general-purpose "re-distill" compression but carries the largest CVE history and AGPL, so it is best treated as an optional, isolated, updatable component.

### Gaps
- No public benchmark was found comparing end-to-end compression throughput (pages/sec) of a Rust orchestrator vs a Python orchestrator calling the same engines.
- No RustSec advisory data for lopdf/pdf-rs/hayro was collected (advisories could exist for panics/DoS).
- CVE counts were not normalized by code size, usage or time period.

---

## Q8. Case studies — existing PDF apps and their stacks

### Takeaway
The most successful open-source PDF tool, **Stirling-PDF (~98.6k ★)**, has **already adopted the "Tauri shell orchestrating proven engines" pattern** for its desktop app: Tauri 2 plus a bundled jlink JRE and Java backend that drives qpdf/Ghostscript/OCR tools, shipped as a 235 MB MSI. Pure-Rust PDF apps are emerging (**PdfCraft**, ~22.9k ★ in ~2.5 months), but they are alpha and do not advertise compression. Small Tauri PDF tools exist but are hobby-scale. Mature desktop competitors (PDFsam, Java) ship ~97 MB installers.

### Cited Findings
- **Stirling-PDF:** ~98,628 ★; latest v3.5.0 (2026-11-22). Release assets include `Stirling-PDF-windows-x86_64.msi` **234.7 MB** (78.7k downloads) and an arm64 setup.exe of 217.3 MB. — [GitHub](https://github.com/Stirling-Tools/Stirling-PDF), [releases](https://github.com/Stirling-Tools/Stirling-PDF/releases). The desktop app is a Tauri 2.x client that bundles a jlink-minimized JRE plus the backend JAR. Tauri integration landed in "V2 Tauri integration (#3854)" (2025-11-05). — [DeepWiki (secondary)](https://deepwiki.com/Stirling-Tools/Stirling-PDF/2.3-configuration-system); [heise on Stirling PDF 2.0](https://heise.de/-11095732). **Compression pipeline:** Ghostscript `pdfwrite` at optimization level ≥6, then qpdf recompression, then image compression with JPEG quality stepping down per level, plus an auto mode targeting a file size (forum description of code). — [basehub forum](https://forums.basehub.com/Stirling-Tools/Stirling-PDF/1). A commit added qpdf generalized decode level, stream compression options and `QPDF_ZOPFLI` for level ≥8 ("approx 5% gain per JPEG"). — [commit 83922c4](https://git.laurivan.com/Mirrors/Stirling-PDF/commit/83922c4131814597555702a2d3ba5c9631697c80); [Stirling docs: Compress](https://docs.stirlingpdf.com/Functionality/Compress/)
- **PDFsam Basic (Java):** v6.0.11 (2026-11-19); `pdfsam-basic-6.0.11-windows-x64.msi` **96.9 MB** (264k downloads); ~4,708 ★. — [releases](https://github.com/torakiki/pdfsam/releases)
- **PdfCraft (pure Rust):** "an open-source, modern PDF reader and editor, built in pure Rust". It is **alpha**, with a self-assessed ~55% readiness for everyday work, and "Quality has not yet been benchmarked side by side". The UI crate is `pdfcraft-ui-egui`. Pages are "drawn by the `hayro` crate for now". It has built-in OCR plus optional Tesseract (non-Latin "thin or missing") and encryption "from 40-bit RC4 to AES-256". Self-reported: 963 of 983 pdf.js test files "open and render cleanly". **Compression/optimization is not mentioned.** MIT/Apache-2.0. ~22.9k ★, repo created 2026-09-30, Windows nightly zip 99.7 MB (v0.23.2-nightly, 2026-12-06). — [GitHub](https://github.com/storytold/pdfcraft), [releases](https://github.com/storytold/pdfcraft/releases)
- **Typst (~57,940 ★)** is the flagship production user of the Rust PDF *creation* stack: typst-pdf depends on krilla, and typst-library depends on hayro-syntax. — [crates.io krilla reverse deps](https://crates.io/crates/krilla/reverse_dependencies); [hayro-syntax reverse deps](https://crates.io/crates/hayro-syntax/reverse_dependencies)
- **Small Tauri PDF tools (all hobby-scale, 2026-12-12):** dash-pdf (merge/compress; 5 ★; last push 2024-04) — [GitHub](https://github.com/loan-mgt/dash-pdf). ohpdf (Rust + MuPDF; 5 ★) — [GitHub](https://github.com/asong56/ohpdf). mypdf ("React UI, thin Tauri Rust layer, Python engine"; merge/split/compress/OCR; 0 ★; on winget) — [GitHub](https://github.com/fahmiridho07/mypdf), [winget](https://winget.ragerworks.com/package/FahmiRidho.MyPDF). Tlacuilo (Tauri 2 + PyMuPDF/pikepdf/OCRmyPDF; Linux) — [GitHub](https://github.com/vicrodh/Tlacuilo). PDF-Manager (Rust + Tauri) — [GitHub](https://github.com/pbse/PDF-Manager)
- **Other references:** BentoPDF ("The Privacy First PDF Toolkit", web-based) ~16,669 ★ — [GitHub](https://github.com/alam00000/bentopdf). PDF Arranger (Python-GTK merge/split/rotate) ~6,136 ★ — [GitHub](https://github.com/pdfarranger/pdfarranger). OCRmyPDF (Python; optimizer + lossless JBIG2) ~35,541 ★ — [GitHub](https://github.com/ocrmypdf/OCRmyPDF)

### Inferences
- Stirling-PDF is the closest real-world validation of the "Tauri + external engines" architecture. It also shows the cost of a heavyweight engine runtime (JRE + Java backend ≈ 235 MB MSI). A Rust core calling qpdf/PDFium/Tesseract/Ghostscript directly should land well below that, roughly 40–120 MB depending on whether Ghostscript and OCR language data are bundled. This is an estimate from the component sizes above, not a measurement.
- Stirling's compression recipe (Ghostscript `pdfwrite` → qpdf recompress + Zopfli → per-level JPEG quality, target-size auto mode) is a proven, reusable design blueprint regardless of language.
- PdfCraft's rapid star growth shows strong interest in pure-Rust PDF apps, but its own disclaimers (alpha, unbenchmarked quality, fuzzing crashes, no compression) confirm pure Rust is not yet a reliability-first foundation for a compressor.

### Gaps
- **PDF24's stack** (Windows-native; widely believed to use Ghostscript and other engines internally) was not verified. No primary source was retrieved.
- No independent compression-quality comparison of Stirling-PDF vs PDF24 vs OCRmyPDF vs Ghostscript presets was collected (likely covered by another research track).
- Stirling-PDF's exact Windows install footprint and RAM use were not measured.

---

## Q9. Developer effort and risk for a solo developer / small team

### Takeaway
Rust raises up-front effort: the borrow checker learning curve, slow release builds (Tauri ≈4 min vs Electron ≈6 s on CI), C/C++ FFI build complexity on Windows (MSVC, nasm, libclang, vcpkg), and immature or pre-1.0 crates (ort RC, lopdf 0.x, hayro 0.x, oxidize-pdf churning through 128 versions). These are manageable if Rust's role is limited to a thin, well-tested orchestrator, with the heavy, high-risk logic in mature engines. Writing a compressor or OCR pipeline in pure Rust is the highest-risk path for a solo developer.

### Cited Findings
- State of Rust 2025: slow compile times and storage usage remain among the top non-trivial problems, and "concerns persist about the language becoming more and more complex". — [Rust Blog](https://blog.rust-lang.org/2026/03/02/2025-State-Of-Rust-Survey-results)
- Build-time measurements: Tauri release build ≈235,722 ms vs Electron ≈5,879 ms on GitHub CI (Windows x64). — [Elanis benchmark](https://github.com/Elanis/web-to-desktop-framework-comparison). On macOS: Tauri 1:20.94 vs Electron 15.8 s. — [Hopp DEV post](https://dev.to/gethopp/tauri-vs-electron-performance-bundle-size-and-the-real-trade-offs-1el4)
- FFI build friction: mozjpeg-sys "Requires nasm" — [crates.io](https://crates.io/crates/mozjpeg-sys). qpdf-rs needs a C/C++ compiler, plus clang/libclang for targets without prebuilt bindings — [crates.io qpdf](https://crates.io/crates/qpdf). tesseract-rs compiles Tesseract + Leptonica or uses pkg-config/vcpkg — [crates.io tesseract-rs](https://crates.io/crates/tesseract-rs)
- Pre-1.0 / churn signals: ort 2.0.0-rc.15 (no stable 2.x) — [crates.io](https://crates.io/crates/ort). oxidize-pdf 128 versions since 2025-07-10 — [crates.io](https://crates.io/crates/oxidize-pdf). hayro: the author is still "figuring out the right API surfaces for all crates" — [hayro](https://github.com/LaurenzV/hayro). leptess unreleased since 2023-02-21 — [crates.io](https://crates.io/crates/leptess)
- Tauri sidecar mechanics need target-triple file naming, capability permissions and argument validators. Its updater requires managing a signing key ("If the private key is lost, you can't ship updates"). Windows auto-exits the app during updates. — [Tauri sidecar](https://v2.tauri.app/develop/sidecar/); [Tauri updater](https://v2.tauri.app/plugin/updater/)
- MSI builds require Windows (WiX v3), so CI must run on Windows runners. — [Tauri Windows installer](https://v2.tauri.app/distribute/windows-installer/)

### Inferences
- **Effort ranking (rough, inferred):** Python + PySide6 (fastest to first working compressor/OCR by reusing pikepdf/OCRmyPDF) < Tauri UI + Python sidecar < Tauri + Rust orchestrating CLIs (qpdf/gs/tesseract) < Tauri + Rust with linked C/C++ libs (FFI builds) < pure Rust (must reimplement the optimizer and the OCR-to-PDF layer).
- **Risk-reduction pattern for a solo developer:**
  1. Keep the PDF "truth" in qpdf (validation, repair, normalize, linearize). Use PDFium for render/preview.
  2. Do image recompression in-process in Rust, with a golden-file regression corpus and SSIM/OCR-diff checks to enforce "readable".
  3. Run every engine as a child process with timeouts and memory caps.
  4. Ship signed builds through the Tauri updater.
- AI coding assistants are generally strong at Rust/TypeScript/Python. Rust's compiler catches more errors from AI-generated code at build time, which arguably lowers risk for a solo developer. This is opinion and not measured here.

### Gaps
- No quantitative learning-curve data (e.g., weeks-to-productivity) was found. The 2025 State of Rust compile-time and complexity percentages are only in chart images or the PDF.
- Incremental (debug) Rust build times for a Tauri app of realistic size on Windows were not measured.

---

## Q10. Verdict — ranked architecture options (reliability first, compression quality second, Windows 10/11 x64, solo/small team)

### Takeaway
**Rust is a good fit as the shell and orchestrator (Tauri 2), not yet as the PDF/compression/OCR engine.** The best-ranked architecture is a Tauri 2 app whose Rust core drives proven native engines: qpdf for structure, PDFium for rendering, Tesseract or PP-OCR for OCR, Ghostscript optionally (licence permitting). Image recompression runs in Rust using mature codecs. A pure-Rust stack ranks last for this project as of Dec 2026.

### Cited Findings
- No production-grade pure-Rust PDF optimizer exists. hayro is read-only and lopdf has encryption/repair limits. — [hayro](https://github.com/LaurenzV/hayro), [lopdf](https://github.com/J-F-Liu/lopdf)
- ocrs is an "early preview", Latin-only. — [ocrs](https://github.com/robertknight/ocrs)
- Stirling-PDF's desktop app uses Tauri + bundled engines (MSI 234.7 MB). — [Stirling-PDF releases](https://github.com/Stirling-Tools/Stirling-PDF/releases), [DeepWiki](https://deepwiki.com/Stirling-Tools/Stirling-PDF/2.3-configuration-system)
- Tauri build ≈3 MB vs Electron ≈374 MB, but Windows RAM ≈313 MB vs ≈282 MB. — [Elanis](https://github.com/Elanis/web-to-desktop-framework-comparison)
- PyInstaller AV false-positive policy. — [pyinstaller#6062](https://github.com/pyinstaller/pyinstaller/issues/6062)
- AGPL for Ghostscript/MuPDF/PyMuPDF. — [ghostscript.com/licensing](https://ghostscript.com/licensing), [MuPDF license](https://mupdf.readthedocs.io/en/1.27.0/license.html)
- Sizes: qpdf 12.4.3 (installer 13.5 MB), Ghostscript 10.08.0 (installer 65.1 MB). — [qpdf releases](https://github.com/qpdf/qpdf/releases), [Ghostscript releases](https://github.com/ArtifexSoftware/ghostpdl-downloads/releases)

### Inferences
The ranking is the researcher's synthesis of the cited findings, not a sourced claim.

1. **Tauri 2 (Rust) shell + Rust orchestration of mature native engines (recommended).**
   - **Engines:** qpdf (Apache-2.0) via CLI sidecar or qpdf-rs for merge/split/rotate/encrypt/repair/object-stream rewrite; PDFium via pdfium-render (permissive) for thumbnails/preview/rasterizing; Tesseract (Apache-2.0) CLI/tesseract-rs, or PP-OCR via ort/oar-ocr, for OCR; Ghostscript as an *optional, isolated* "re-distill" engine only if AGPL is acceptable or a commercial licence is bought.
   - **In-process Rust:** image recompression with mozjpeg/jpegli (C) or jpeg-encoder, oxipng, zopfli, fast_image_resize; jbig2enc-rust only behind a feature flag until validated.
   - **Pros:** smallest installer (estimated ~40–120 MB with engines); memory-safe orchestration; engines crash in isolated processes; signed updater; matches Stirling's proven pattern without the JRE.
   - **Cons:** Rust learning curve and build times; you must write the image-recompression and "readability guard" logic, though with a proven blueprint (Stirling/OCRmyPDF).
2. **Tauri 2 UI + Python engine sidecar (pikepdf/qpdf + OCRmyPDF-style pipeline, PyInstaller onedir or Nuitka, signed).**
   - **Pros:** fastest path to *proven* compression and OCR quality by reusing OCRmyPDF's optimizer and pikepdf; Rust stays thin.
   - **Cons:** AV false positives, a bigger install (~100–250 MB), two languages and runtimes, startup cost unless the engine runs as a long-lived worker; avoid PyMuPDF unless AGPL is acceptable.
   - Rank it #1 if time-to-market dominates.
3. **Python core + PySide6/Qt GUI (single language).**
   - **Pros:** mature, well-documented, the quickest to build for a Python-skilled solo developer; LGPL Qt.
   - **Cons:** the same packaging/AV issues as #2 plus Qt bulk (tens of MB to 100+ MB); less modern UI tooling; no memory-safety gain.
4. **.NET (WPF/WinUI 3/Avalonia) + native engines via P/Invoke/CLI.**
   - **Pros:** excellent Windows tooling and installers (MSIX); Native AOT Avalonia ~18 MB/~20 MB RAM (community data).
   - **Cons:** the .NET PDF optimization/OCR ecosystem is largely commercial or AGPL (e.g., iText); you would still shell out to qpdf/Ghostscript/Tesseract. Not evaluated in depth here.
5. **Electron + native engines.**
   - **Pros:** reliable, mature tooling, consistent Chromium.
   - **Cons:** ~100–370 MB larger footprint than Tauri for no Windows-specific benefit; Node is a weaker fit for image-heavy in-process work.
6. **Pure Rust (lopdf/hayro/krilla + jpeg-encoder/oxipng/jbig2enc-rust + ocrs, egui/iced/Slint UI).**
   - **Pros:** a single safe language with no C/C++ attack surface.
   - **Cons:** no production-grade optimizer, Latin-only preview OCR, encryption/repair gaps, alpha-stage peers (PdfCraft); the highest reliability risk for a solo developer in Dec 2026.
   - Revisit in 12–24 months as hayro, jbig2enc-rust and ocrs mature. Individual pure-Rust pieces (oxipng, zune-jpeg, hayro decoders) can already be used inside option 1.

### Gaps
- No measured end-to-end comparison (same corpus) of the options' compression ratio, visual quality, OCR accuracy, installer size and cold-start time exists. A prototype benchmark on a representative PDF corpus is the recommended next step.
- The .NET and Flutter options were not researched in depth (PDF/OCR library availability and licensing under .NET in particular).
- Commercial licence costs for Ghostscript/MuPDF are not public ("contact sales").
