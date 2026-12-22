# Offline OCR engines for a Windows desktop PDF manager, and how compression limits OCR readability (state as of 12 Dec 2026)

_Notation: items marked **[S]** come from a search-engine result summary. The primary page was not opened or could not be fetched (403/404/paywall), so treat them as lower confidence. Everything else was read from the primary page or document. "Vendor" marks numbers published by the project that makes the engine, as opposed to independent benchmarks._

---

## 1. Tesseract 5.x: current version, model variants, Indonesian/English support, Windows builds, page segmentation modes, benchmarks and speed

### Takeaway
Tesseract **5.5.5 (26 Nov 2026)** is the current release. There is no 6.x. It is still the simplest Apache-2.0, CPU-only engine with ready-made **`ind` + `eng`** models (tessdata_fast: 1.1 MB + 3.9 MB). However, the official models date from **2017**. Independent tests show it competes with the best engines only on clean pages and is unusually sensitive to noise and blur. Releases 5.5.3 to 5.5.5 fixed **28 security advisories** from crafted images or models. A PDF manager that opens untrusted files should therefore ship 5.5.5, not the older 5.5.3 that UB Mannheim's Windows installer currently offers.

### Cited Findings
**Releases and dates**
- Releases page, newest first: 5.5.5 (26 Nov), 5.5.4 (28 Oct), 5.5.3 (24 Jul), 5.5.2 (26 Dec), 5.5.1 (25 May), 5.5.0 (10 Nov), 5.4.1 (11 Jun), 5.4.0 (06 Jun). No 6.x release exists. GitHub shows no year for the newest items, but UB Mannheim dates 5.5.3 to **2026-07-24**, so 5.5.4 and 5.5.5 are Oct and Nov 2026 and 5.5.2 is 26 Dec 2025. — [Tesseract releases](https://github.com/tesseract-ocr/tesseract/releases); [UB Mannheim wiki](https://github.com/UB-Mannheim/tesseract/wiki)
- **5.5.5**:
  - Fixes 9 security advisories, plus crashes, endless loops and timeouts caused by crafted images or model files.
  - Layout analysis finds more text, for example inside scan borders and at image edges.
  - PDF output gets a valid ToUnicode CMap, including for the glyphless font.
  - More SIMD functions for the LSTM on ARM64 and x86_64. A stats performance fix, and functionsavx2.cpp is compiled with AVX2.
  - New options, off by default: `textord_auto_columns=1` (column-by-column recognition) and `lstm_font_attributes=1` (bold/italic/underline estimation).
  - Hardening includes a per-page blob-classification budget to bound timeouts.
  - Source: [5.5.5 release](https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.5)
- **5.5.4**: fixes 17 security advisories. On Windows it fixes building the training tools with VS2022 and exports `GetDetector()` from the DLL. **5.5.3**: fixes 2 advisories, adds memory-safety fixes for .traineddata deserialization, and improves the Windows installer. **5.5.0**: removes TensorFlow support and adds symbolic values for `--oem` and `--psm`. **5.4.0**: adds an improved PDF renderer and a PAGE XML renderer. — [Tesseract releases](https://github.com/tesseract-ocr/tesseract/releases)

**Windows builds (UB Mannheim)**
- Latest installer: `tesseract-ocr-w64-setup-5.5.3.20260724.exe` (5.5.3, 2026-07-24). The history lists 5.5.3, then 5.5.0 (2024-11-11), then 5.4.0 (2024-06-06), and so on. — [UB Mannheim wiki](https://github.com/UB-Mannheim/tesseract/wiki)
- The installer is 64-bit only; the 32-bit installer "is no longer provided" (2023). Builds use MSYS packages since 2023-04-01. — [UB Mannheim wiki](https://github.com/UB-Mannheim/tesseract/wiki)
- Caveats: the uninstaller deletes the entire installation directory, and the PATH option is disabled. The wiki does not say which tessdata variant is bundled. — [UB Mannheim wiki](https://github.com/UB-Mannheim/tesseract/wiki)

**Model variants (official documentation; no numeric trade-offs published)**

| Repo | Model type | Speed / accuracy | Legacy `--oem 0` | Fine-tuning |
|---|---|---|---|---|
| **tessdata_fast** | 8-bit integer LSTM, smaller network | Fastest, least accurate | No | No |
| **tessdata_best** | Float LSTM | Slowest, most accurate on Google's eval data | No | Yes (the only base for fine-tuning) |
| **tessdata** | Legacy + integer LSTM converted from best | Faster than best, slightly less accurate | Yes | No |

- The docs say "Most users will want tessdata_fast". The current model set is dated **15 Sep 2017** (tagged 4.0.0). — [Tesseract Data Files](https://tesseract-ocr.github.io/tessdoc/Data-Files.html)
- **Indonesian is supported** as code `ind` (`ind.traineddata`). — [Tesseract Data Files](https://tesseract-ocr.github.io/tessdoc/Data-Files.html)
- Model file sizes, measured by HTTP HEAD on the main branch on 2026-12-12:

  | Language | tessdata_fast | tessdata_best | tessdata |
  |---|---|---|---|
  | `eng` | 3.9 MB (4,113,088 B) | 14.7 MB (15,400,601 B) | 22.4 MB (23,466,654 B) |
  | `ind` | 1.1 MB (1,122,661 B) | 7.9 MB (8,253,606 B) | 7.9 MB (8,279,230 B) |

  Sources: [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast), [tessdata_best](https://github.com/tesseract-ocr/tessdata_best), [tessdata](https://github.com/tesseract-ocr/tessdata)
- **[S]** A Towards Data Science test reportedly found tessdata_best "up to 4 times slower than tessdata". On its direct-match measure (not CER), tessdata_fast was "marginally better". The article returned 403, so this is unverified. — [TDS article](https://towardsdatascience.com/googles-tesseract-ocr-how-good-is-it-on-documents-d71d4bf7640)

**Page segmentation modes (`--psm`)**
- 0 = orientation and script detection (OSD) only
- 1 = automatic with OSD
- 2 = automatic, no OSD or OCR
- **3 = fully automatic, no OSD (default)**
- 4 = single column of variable-size text
- 5 = single uniform block of vertical text
- 6 = single uniform block
- 7 = single line
- 8 = single word
- 9 = word in a circle
- 10 = single character
- 11 = sparse text
- 12 = sparse text with OSD
- 13 = raw line

Source: [ImproveQuality](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html)

**Official quality guidance**
- "Tesseract works best on images which have a DPI of at least 300 dpi". — [ImproveQuality](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html)
- Binarization uses Otsu internally. "Tesseract 5.0.0 added two new Leptonica based binarization methods: Adaptive Otsu and Sauvola" (see the `thresholding_*` parameters). — [ImproveQuality](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html)
- Add a border of about 10 px. Skew "reduces significantly" line-segmentation quality. Use dark text on a light background for 4.x. — [ImproveQuality](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html)

**Speed and threading**
- "Tesseract 4 also uses up to four CPU threads while processing a page". `OMP_THREAD_LIMIT=1` disables multithreading, which helps when processing pages in parallel. Use the "fast" integer models for speed. `-c tessedit_do_invert=0` "brings extra speed". — [Tesseract FAQ](https://tesseract-ocr.github.io/tessdoc/FAQ.html)
- Google's 2016–17 tests (old, possibly Hindi). Units are unstated, probably seconds. — [4.0 Accuracy and Performance](https://tesseract-ocr.github.io/tessdoc/tess4/4.0-Accuracy-and-Performance.html)
  - Big test: char errors 13.9 (3.04 legacy) vs 7.6 (4.0 LSTM). Wall time 3.0 vs 1.5.
  - Single page on an HP Z420, LSTM real/user time: OpenMP+AVX 1.8/3.8; no OpenMP + AVX 2.7/2.4; no SIMD 4.6/4.1.

**Independent accuracy benchmark**
- Hegghammer (J. Computational Social Science 2022) tested Tesseract 4.1.1 at default settings, with no preprocessing, on 322 English book scans at 300 DPI. Word error rate (WER) on clean pages: Tesseract **2.6%** (colour) / **2.3%** (binary), Amazon Textract 2.0% / 1.7%, Google Document AI 1.3% / 1.3%. "Only on noise-free documents in English could Tesseract compete." Tesseract was "significantly more sensitive to noise". — [Hegghammer 2022](https://link.springer.com/10.1007/s42001-021-00149-1) ([PDF](https://ora.ox.ac.uk/objects/uuid:0f922084-1e7a-425a-92b0-7cbc7aba7626/files/spz50gz40h))

### Inferences
- **Suggested default:** bundle tessdata_fast `ind` + `eng` (about 5 MB total) and run `-l ind+eng`. Offer tessdata_best (about 22.6 MB for both) as an optional "high accuracy" download. Without published CER numbers, decide between them with an in-house test set of Indonesian and English pages.
- **On an 8-core laptop:** run one Tesseract process per page with `OMP_THREAD_LIMIT=1`. Parallel processes scale better than Tesseract's internal four-thread mode, as the FAQ's threading advice implies.
- **Security:** UB Mannheim's installer lags (5.5.3, while 5.5.4 and 5.5.5 add 26 more advisory fixes). The app should build or vendor its own 5.5.5 binaries and DLLs rather than depend on a user-installed copy.
- **Preprocessing matters more for Tesseract than for newer engines.** The models are from 2017, and Tesseract degrades sharply with noise (Hegghammer). Deskew, denoise and adaptive (Sauvola) thresholding should be part of the pipeline.

### Gaps
- No official or independent CER/WER for the `ind` models, and no published accuracy gap between fast and best (TDS figures unverified).
- No authoritative per-page CPU timing for Tesseract 5.5.x on a current laptop. Blog figures conflict, ranging from about 0.07 to 0.8 s/page **[S]** ([search: imagetotable](https://imagetotable.ai/references/ocr-latency-benchmark), [tildalice](https://tildalice.io/paddleocr-vs-easyocr-benchmark/)).
- The year of 5.5.5 is inferred from release ordering, because GitHub shows only "26 Nov".

---

## 2. Alternatives: PaddleOCR / RapidOCR / EasyOCR / docTR / Surya / ocrs / Windows OCR / VLM-based OCR. Accuracy, CPU feasibility, size, Indonesian support, license, Windows packaging

### Takeaway
On a CPU-only Windows laptop, the realistic choice is between **Tesseract 5.5.x** and **PaddleOCR's PP-OCR models (PP-OCRv5 Latin, which covers Indonesian, or the new PP-OCRv6 small/tiny from Jun 2026) run through RapidOCR/ONNX Runtime or OpenVINO**. All of these are Apache-2.0. The newest small vision-language OCR models (VLMs) now top the document benchmarks (**PaddleOCR-VL-1.8, 0.9B params: 97.43 on OmniDocBench v1.6**). However, they are built for GPUs, and the CPU or Apple-silicon data points are about 30–40 s/page. Windows' new AI OCR API runs **only on NPU devices**. Surya's weights carry a commercial-use restriction.

### Cited Findings
**PaddleOCR (Apache-2.0)**
- Recent releases:
  - 2026-12-03: **PaddleOCR-VL-1.8 (0.9B)**, reporting 97.44% on OmniDocBench v1.6.
  - 2026-06-11: **PaddleOCR 3.7.0 with PP-OCRv6**.
  - 2026-05-28: 3.6.0 with PaddleOCR-VL-1.6.
  - 2026-01-29: 3.4.0 with PaddleOCR-VL-1.5.
  - 2025-10-16: 3.3.0, the first PaddleOCR-VL, plus a PP-OCRv5 multilingual recognition model.
  - Source: [PaddleOCR GitHub](https://github.com/PaddlePaddle/PaddleOCR)
- **PP-OCRv6**: tiers from 1.5M to 34.5M params (tiny / small / medium). Medium and small cover **50 languages in one model**: Simplified and Traditional Chinese, English, Japanese and **46 Latin-script languages**. Tiny covers 49 (no Japanese). The page does not name the Latin languages, so Indonesian is not confirmed. — [PP-OCRv6 docs](https://www.paddleocr.ai/latest/en/version3.x/algorithm/PP-OCRv6/PP-OCRv6.html)
- PP-OCRv6 accuracy on the in-house benchmark (vendor):

  | Model | Detection Hmean (%) | Recognition W-Avg (%) |
  |---|---|---|
  | v6 medium | 86.2 | 83.2 |
  | v6 small | 84.1 | 81.3 |
  | v6 tiny | 80.6 | 73.5 |
  | v5_server | 81.6 | 78.1 |
  | v5_mobile | 75.2 | 73.7 |

  The vendor also claims v6 medium beats VLMs on recognition W-Avg: 83.2 vs Qwen3-VL-235B 74.9, Gemini-3.1-Pro 71.4 and GPT-5.5 64.2. — [PP-OCRv6 docs](https://www.paddleocr.ai/latest/en/version3.x/algorithm/PP-OCRv6/PP-OCRv6.html)
- **PP-OCRv6 CPU speed** (vendor). Intel Xeon 8350C, seconds per image, 200 general and document images, including I/O and pre/post-processing:

  | Backend | v6 medium | v6 small | v6 tiny | v5_server |
  |---|---|---|---|---|
  | PaddlePaddle | 2.05 | 0.79 | 0.32 | 2.04 |
  | OpenVINO | 1.40 | 0.59 | 0.20 | 7.30 |
  | ONNX Runtime | 3.31 | 0.61 | 0.22 | 6.36 |

  Source: [PP-OCRv6 docs](https://www.paddleocr.ai/latest/en/version3.x/algorithm/PP-OCRv6/PP-OCRv6.html)
- **PP-OCRv5 Latin recognition model (`latin_PP-OCRv5_mobile_rec`)** lists **Indonesian (`id`)** and Malay among its languages. Reported Latin accuracy is 84.7 on 3,111 Latin text images (vendor). **[S]** — [PP-OCRv5 multilingual docs](https://www.paddleocr.ai/latest/en/version3.x/algorithm/PP-OCRv5/PP-OCRv5_multi_languages.html)
- **PaddleOCR-VL CPU feasibility:**
  - **[S]** The PaddleX 3.3 docs stated "PaddleOCR-VL currently does not support CPU or Arm architecture" (possibly outdated). — [PaddleX 3.3 PaddleOCR-VL](https://paddlepaddle.github.io/PaddleX/3.3/en/pipeline_usage/tutorials/ocr_pipelines/PaddleOCR-VL.html)
  - **[S]** One community run without GPU acceleration on Apple Silicon took **32.65 s/page**. — [ThakiCloud test](https://thakicloud.github.io/en/research/paddleocr-vl-09b-multilingual-document-parsing/)
  - **[S]** Official GGUF (llama.cpp) builds exist. — [PaddleOCR-VL-1.5-GGUF](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.5-GGUF/blob/main/README.md)

**RapidOCR (Apache-2.0)**
- Packages PaddleOCR models converted to ONNX; the converted models are redistributed under Apache-2.0.
- Inference engines: ONNX Runtime, OpenVINO, MNN, PaddlePaddle, TensorRT, PyTorch.
- The main repo is Python only; the C++, Java and C# components moved to separate repositories. Runs on Windows, Linux and macOS. — [RapidOCR GitHub](https://github.com/RapidAI/RapidOCR)
- Latest release **rapidocr 3.10.1 (8 Dec 2026)**; Python 3.8–3.13. Language coverage is not stated on PyPI. — [PyPI rapidocr](https://pypi.org/project/rapidocr/)
- OCRmyPDF **17.14.0 (8 Nov 2026)** added RapidOCR as an optional engine ("PaddleOCR's PP-OCR models via ONNX Runtime"). Non-Tesseract engines no longer require Tesseract to be installed. — [OCRmyPDF releases](https://github.com/ocrmypdf/OCRmyPDF/releases)
- PyMuPDF4LLM ships `rapidocr_api`, `paddleocr_api`, `tesseract_api` and hybrid plugins. `rapidtess_api` (RapidOCR detection + Tesseract recognition) is chosen first when available. — [PyMuPDF4LLM OCR plugins](https://pymupdf.readthedocs.io/en/latest/pymupdf4llm/ocr-plugins.html)

**EasyOCR (Apache-2.0)**
- Latest **1.7.2, 24 Sep 2024**; "80+ supported languages"; PyTorch; can run on CPU (`gpu=False`).
- The README does not list Indonesian explicitly. Maintenance looks slow: 476 open issues, and issues are auto-closed after six months "due to limited resources". — [EasyOCR GitHub](https://github.com/JaidedAI/EasyOCR)

**docTR (Apache-2.0)**
- v1.2.0 per its PyPI badge; "powered by PyTorch". The README gives no benchmarks or language list. — [docTR GitHub](https://github.com/mindee/doctr)

**Surya (Datalab)**
- Now **Surya 2.5**, a VLM of about 689M params; 90+ languages.
- Code is Apache-2.0. **Weights use a modified AI Pubs Open Rail-M license**: free for research, personal use and startups under $5M funding/revenue; other commercial use needs a paid license.
- CPU and Apple Silicon run via llama.cpp, NVIDIA GPUs via vLLM.
- Speed: on an M4 Max (Metal), about 0.19–0.20 pages/s at 96 DPI (median about **39 s/page**); on an H100, 4.52 pages/s.
- Peak RSS 4.3–4.8 GB. olmOCR-bench 83.7%.
- Source: [Surya GitHub](https://github.com/datalab-to/surya)

**ocrs (Rust)**
- MIT/Apache-2.0. "Currently in an early preview", **Latin alphabet only**, "Expect more errors than commercial OCR engines".
- Models are PyTorch-trained and exported to ONNX, run with the RTen engine; targets many platforms, including WebAssembly. — [ocrs GitHub](https://github.com/robertknight/ocrs)

**Windows built-in OCR**
- Legacy **Windows.Media.Ocr**: the available languages are whatever OCR language packs are installed on the device (`OcrEngine.AvailableRecognizerLanguages`). — [MS Learn: AvailableRecognizerLanguages](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr.ocrengine.availablerecognizerlanguages?view=winrt-22621)
- OCR packs are Features on Demand named like `Language.OCR~~~fr-FR~0.0.1.0` and depend on the Basic pack of the same language. On Windows 11, standard users can add them from Settings. — [MS Learn: Language FODs](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/features-on-demand-language-fod)
- **Windows AI APIs TextRecognizer** (Windows App SDK, `Microsoft.Windows.AI.Imaging`):
  - These APIs "run exclusively on devices with a neural processing unit (NPU), making them faster and more accurate than the legacy Windows.Media.Ocr.OcrEngine APIs".
  - Returns lines, words, polygon boxes and per-word `MatchConfidence`.
  - `EnsureReadyAsync` installs the model if needed.
  - Doc updated 2026-12-07. — [MS Learn: Text recognition](https://learn.microsoft.com/en-us/windows/ai/apis/text-recognition)

**VLM-based OCR and benchmarks**
- **olmOCR (AI2)**:
  - v0.4.0 (21 Oct 2025) ships olmOCR-2-7B-1025-FP8. The toolkit is Apache-2.0.
  - **Requires an NVIDIA GPU with at least 12 GB of GPU RAM** (tested on RTX 4090, L40S, A100, H100) and 30 GB of disk.
  - Claims less than $200 per million pages. — [olmOCR GitHub](https://github.com/allenai/olmocr)
- **olmOCR-Bench, overall score** (from the olmOCR README; mapping of category columns was inferred from flattened text):

  | System | Overall | Old scans | Base |
  |---|---|---|---|
  | Chandra OCR 0.1.0 | 83.1 | 50.4 | 99.9 |
  | Infinity-Parser 7B | 82.5 | | |
  | olmOCR v0.4.0 | 82.4 | 47.7 | 99.7 |
  | PaddleOCR-VL | 80.0 | 37.8 | |
  | Marker 1.10.1 | 76.1 | | |
  | DeepSeek-OCR | 75.7 | 33.3 | |
  | MinerU 2.5.4 | 75.2 | | |
  | Mistral OCR API | 72.0 | 29.3 | |
  | Nanonets-OCR2-3B | 69.5 | | |

  Blank cells were not extracted. Source: [olmOCR GitHub](https://github.com/allenai/olmocr)
- **OmniDocBench end-to-end leaderboard (v1.6_full)**: overall score and text edit distance (lower is better):

  | Model | Params | Overall | Text edit |
  |---|---|---|---|
  | PaddleOCR-VL-1.8 | 0.9B | 97.43 | 0.0259 |
  | Ki-OCR | 1.3B | 97.27 | |
  | GLM-OCR | 0.9B | 95.22 | 0.044 |
  | PaddleOCR-VL-1.5 | 0.9B | 94.93 | |
  | MinerU-2.5 | 1.2B | 93.04 | |
  | Gemini 3 Pro | n/a | 92.91 | |
  | dots.ocr | 3B | 90.77 | |
  | DeepSeek-OCR 2 | 3B | 90.25 | |
  | HunyuanOCR | 1B | 89.95 | |
  | GPT-5.2 | n/a | 86.59 | |
  | MinerU-Pipeline | n/a | 86.47 | |
  | olmOCR | 7B | 85.74 | 0.139 |
  | Mistral OCR | n/a | 85.66 | |
  | Marker | n/a | 78.44 | 0.157 |

  Blank cells were not extracted.
  - **Tesseract is not on the end-to-end leaderboard**; it appears only in the older v1.0 text-OCR tables.
  - Leaderboard news: v1.5 (2025-09-25), v1.6 (2026-04-10), v1.7 (2026-04-30), PaddleOCR-VL-1.8 added 2026-12-07.
  - Source: [OmniDocBench GitHub](https://github.com/opendatalab/OmniDocBench); paper (CVPR 2025): [arXiv 2412.07626](https://arxiv.org/abs/2412.07626)
- Cloud engines (Textract, Document AI) beat Tesseract substantially on noisy pages. — [Hegghammer 2022](https://link.springer.com/10.1007/s42001-021-00149-1)

### Inferences
- **Recommended architecture: two engines.**
  - Default: Tesseract 5.5.5 (fast `ind+eng`). It is small, gives word boxes for the text layer, and needs no Python.
  - Higher accuracy or robustness for noisy scans: RapidOCR with PP-OCRv5 Latin, or PP-OCRv6 small, on ONNX Runtime or OpenVINO. Vendor CPU timings are about 0.6 s/image for v6 small on a server Xeon. That suggests about 1 s/page on a Ryzen laptop, which still needs local measurement.
  - Both are Apache-2.0 and both are already integrated in OCRmyPDF 17.14+ and PyMuPDF4LLM.
- **The "5.2× CPU speedup" headline is backend-specific.** With the native Paddle backend, v6 medium (2.05 s) is no faster than v5_server (2.04 s). The 5.2× figure compares OpenVINO runs (1.40 vs 7.30 s).
- **VLM OCR (PaddleOCR-VL, GLM-OCR, dots.ocr, DeepSeek-OCR, olmOCR, Surya 2.5) should be at most an optional GPU-only mode.**
  - At roughly 30–40 s/page without CUDA, a 100-page scan would take about an hour.
  - olmOCR is explicitly GPU-only (≥12 GB VRAM).
  - These models mostly emit Markdown or structured text, not word-level boxes, so aligning an invisible text layer is harder than with detection+recognition engines like Tesseract or PP-OCR.
  - OmniDocBench measures whole-document parsing (layout, tables, formulas), not just the plain-text accuracy that matters for searchability.
- **olmOCR-Bench "Old scans" scores are only 29–50 even for the best VLMs**, while "Base" (clean) is about 99+. Clean printed text is essentially solved; degraded scans are not.
- **Avoid Surya weights in a commercial product** unless licensed. Avoid relying on Windows AI TextRecognizer, which needs an NPU (Copilot+ class PCs). Windows.Media.Ocr is a zero-footprint fallback only if the user has the right language pack installed.

### Gaps
- No independent benchmark comparing Tesseract 5.5 vs PP-OCRv5/v6 (RapidOCR) on the same consumer CPU with document CER; vendor numbers only.
- Whether PP-OCRv6's 46 Latin languages include Indonesian is not stated on the page found.
- Whether a Windows OCR language pack for Indonesian (`id-ID`) exists is **unconfirmed**. A local check on Windows 11 build 26300 found only en-GB/en-US installed and `OcrEngine.MaxImageDimension = 10000`. Listing the downloadable packs (`Get-WindowsCapability -Name Language.OCR*`) requires elevation.
- Licenses of DeepSeek-OCR, dots.ocr, GOT-OCR 2.0 and GLM-OCR weights were not verified. No CPU-only llama.cpp timings for PaddleOCR-VL were found.
- EasyOCR's Indonesian support is not confirmed on the README (there is a separate language list on jaided.ai).

---

## 3. How image degradation (DPI/x-height, JPEG, downsampling, binarization, lossy JBIG2, noise) affects OCR accuracy, with data

### Takeaway
The most solid quantitative limits:
- Keep **x-height ≥ ~20 px** (about 300 dpi for 10-pt text). Tesseract accuracy "drops off" below 10 pt at 300 dpi, has "very little chance" below **10 px** x-height (about 150 dpi for 10-pt text), and drops text as noise below **~8 px**. LSTM also degrades **above ~30 px** x-height.
- Going from **300 to 200 dpi raised errors 50–200%** in ISRI's binary-image test; 400 dpi gave little or no gain.
- **Bitonal conversion of aged documents** cut accuracy from **98.3% (grayscale or colour) to 77.1%**.
- **Blur and salt-and-pepper noise** raised Tesseract WER from 2.6% to **24.8%** and **70.2%**.
- **No controlled JPEG-quality vs CER curve for document OCR was found**; it must be measured in-house.
- Lossy **JBIG2 pattern matching can silently swap characters** (6↔8).

### Cited Findings
**Resolution, x-height and point size**
- "Accuracy drops off below 10pt x 300dpi, rapidly below 8pt x 300dpi … At 10pt x 300dpi x-heights are typically about 20 pixels … Below an x-height of 10 pixels, you have very little chance of accurate results, and below about 8 pixels, most of the text will be 'noise removed'." — [Tesseract FAQ-Old](https://github.com/tesseract-ocr/tessdoc/blob/main/tess3/FAQ-Old.md)
- "Using LSTM there seems also to be a maximum x-height somewhere around 30 px. Above that, Tesseract doesn't produce accurate results. The legacy engine seems to be less prone to this." — [Tesseract FAQ-Old](https://github.com/tesseract-ocr/tessdoc/blob/main/tess3/FAQ-Old.md)
- A 2018 user test with Tesseract 4.0.0 found the error rate "most strongly correlated to the height of a capital letter in pixels, regardless of dpi or point size", with an optimum (later posts say about 30–32 px capital height). This is anecdotal and font-dependent. — [tesseract-ocr Google Group thread](https://groups.google.com/g/tesseract-ocr/c/Wdh_JJwnw94)
- **ISRI Fourth Annual Test of OCR Accuracy (Rice, Jenkins, Nartker, 1995)**, using binary images made with a global threshold of 127:
  - "Decreasing the resolution from 300 to 200 dpi caused a substantial increase in the number of errors: approximately a **50%** increase for the Business Letter and DOE Samples, and a **75%** increase for the Magazine and English Newspaper Samples. The number of errors jumped by **200%** for the Spanish Newspaper Sample."
  - Going to 400 dpi: "The higher resolution provided little or no advantage."
  - Fine-mode fax (204×196 dpi) produced 5–15% fewer errors than 200 dpi scans, because the fax images were "darker" with fewer broken characters.
  - Grayscale input improved accuracy.
  - Source: [ISRI 1995 report (PDF)](https://raw.githubusercontent.com/tesseract-ocr/docs/master/AT-1995.pdf)
- **[S]** A survey says modern feature-based OCR requires at least 200 dpi and works better at 300 dpi or more. It also says JPEG is generally not recommended for OCR because its artifacts hurt machine vision. — [arXiv 1412.4183](https://arxiv.org/pdf/1412.4183)
- An end-to-end model trained for ultra-low-resolution text reached a mean character-level accuracy of **99.7% at 60 dpi** and 99.9% at 75 dpi on about 1,000 pages. It is a specialized model, not a general engine. — [arXiv 2105.04515](https://arxiv.org/abs/2105.04515)

**Scan mode and binarization**
- **US GPO study (Booth & Gelb, rev. June 2006)** on older, discolored documents scanned at 400 dpi (colour/gray) or 600 dpi (bitonal), with a commercial engine:
  - Accuracy was **bitonal 77.12%, grayscale 98.26%, colour 98.27%**.
  - Threshold adjustment, paper-colour removal and **downsampling (to 300 and 200 dpi) "reduced the usable quality"**, with significantly lower accuracy than the control. Contrast and unsharp mask neither helped nor hurt.
  - Required minimum accuracy: 99%.
  - Source: [GPO white paper (PDF)](https://www.govinfo.gov/media/WhitePaper-OptimizingOCRAccuracy.pdf)
- **Australian Newspapers Digitisation Program, scanning from microfilm (Holley 2009):** bitonal 93.8% vs greyscale 94%, "no significant improvement". Recommends "300 dpi or above" and lossless TIFF. — [Holley, D-Lib 2009](https://www.dlib.org/dlib/march09/holley/03holley.html)
- Tesseract 5 offers Otsu (default), Adaptive Otsu and Sauvola binarization. — [ImproveQuality](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html)

**Noise and blur (independent, Tesseract 4.1.1, 300 DPI book scans)**
- Word error rate (%) by condition (Hegghammer 2022). In the source the columns are Document AI / Textract / Tesseract; the table below puts Tesseract first.

  | Condition | Tesseract | Textract | Document AI |
  |---|---|---|---|
  | Clean colour | 2.6 | 2.0 | 1.3 |
  | Clean binary | 2.3 | 1.7 | 1.3 |
  | Colour + blur | **24.8** | 13.4 | 3.8 |
  | Colour + weak ink | 10.6 | 6.2 | 2.3 |
  | Colour + salt & pepper | **70.2** | 3.8 | 1.3 |
  | Colour + watermark | 25.2 | 2.6 | 1.8 |
  | Binary + blur | **61.8** | 67.6 | 51.7 |
  | Binary + salt & pepper | 12.9 | 2.7 | 1.6 |

  "All engines struggled with blur." Source: [Hegghammer 2022 (PDF)](https://ora.ox.ac.uk/objects/uuid:0f922084-1e7a-425a-92b0-7cbc7aba7626/files/spz50gz40h)

**JPEG and JPEG 2000**
- **Library of Congress / NDNP lossy JPEG 2000** on 8-bit gray newspaper images, judged visually rather than by OCR:
  - 4:1 and 6:1 were "visually lossless".
  - 8:1 and 10.67:1 quality was "judged preferable"; NDNP adopted 8:1 (about 1 bit per pixel).
  - 16:1 was "acceptable" but could make extended reading uncomfortable; 32:1 was "useable for some purposes".
  - "Scan quality is a more important factor … than compression quality at this level."
  - The British Newspaper Archive scans at 400 dpi in 24-bit colour and uses lossy JPEG 2000 for both archival and production masters.
  - Source: [Buckley, LoC 2013 (PDF)](https://www.digitizationguidelines.gov/still-image/documents/JP2LossyCompression.pdf)
- **[S]** Schlarb & Neudecker (IS&T Archiving 2012, pp. 250–254) proposed a heuristic to detect the influence of lossy JP2 compression on OCR without ground truth. Each TIFF is encoded to JP2 at each compression setting, decoded, OCR'd, and the result compared to the OCR of the original TIFF. Their numeric results were not retrieved. — [IS&T Archiving 2012](https://library.imaging.org/archiving/articles/9/1/art00055)
- **[S]** A license-plate OCR study at 8 JPEG quality levels (1–75) notes "JPEG and resizing may hurt OCR". This is not document text. — [arXiv 1701.04210](https://arxiv.org/pdf/1701.04210)
- A 2026 study predicts OCR accuracy from 12 no-reference image-quality features (SmartDoc-QA; Tesseract/ABBYY labels plus Keras OCR/PaddleOCR labels). The best model (XGBoost) reached a Pearson correlation of 0.9139 and RMSE 0.0684. — [Krithika et al., Frontiers in Signal Processing, 9 Apr 2026](https://www.frontiersin.org/journals/signal-processing/articles/10.3389/frsip.2026.1779355/full)

**Lossy JBIG2**
- Pattern matching and substitution can make similar glyphs identical. In Xerox WorkCentre scans (Kriesel, 2013), "6" and "8" were swapped and a dimension of 21.11 m became 14.13 m. Xerox shipped a patch in Aug 2013 that disabled pattern matching. **[S]** — [Wikipedia: JBIG2](https://en.wikipedia.org/wiki/JBIG2); [ITPro](https://www.itpro.com/security/20364/xerox-rushes-patch-photocopying-number-flaw)
- **[S]** The episode led German and Swiss government institutions to recommend against using JBIG2. — [JPEG XL paper, arXiv 2506.05987](https://arxiv.org/pdf/2506.05987)

**The rasterizer can degrade OCR input too**
- OCRmyPDF 17.15.1 (6 Dec 2026) fixed the pypdfium rasterizer blurring and dithering 1-bit scanned pages, "which had broken thin strokes". 17.14.2 made RapidOCR downscale large pages with a Lanczos filter to keep thin characters such as "<". — [OCRmyPDF releases](https://github.com/ocrmypdf/OCRmyPDF/releases)

### Inferences
- **Rule of thumb from the FAQ.** At 10 pt and 300 dpi the x-height is about 20 px, so x-height in px ≈ point size × dpi / 150.
  - 10-pt body text: 300 dpi → 20 px (safe); 200 dpi → 13 px (marginal); 150 dpi → 10 px (the "very little chance" floor); 100 dpi → 7 px (fails).
  - 8-pt footnotes: 200 dpi → 11 px; 150 dpi → 8 px (text is "noise removed").
  - So, for documents that must stay OCR-able: **do not downsample text-bearing images below 200 dpi** (and below about 250–300 dpi if small print matters); 150 dpi is a hard floor only for body text of 10 pt or larger.
  - These thresholds were written for Tesseract 3/LSTM era models; PP-OCR and VLMs may tolerate less. Verify per engine.
- **For OCR, rasterize so that x-height is about 20–30 px.** Feeding LSTM 600 dpi renderings of large type can exceed the ~30 px maximum.
- **Never binarize after blur or downsampling.** Binary + blur was catastrophic for every engine (52–68% WER). Bitonal output is acceptable only from sharp, high-contrast sources at ≥300 dpi (Hegghammer clean-binary WER 2.3%; Holley 93.8 vs 94). Avoid it for aged, stained or coloured originals (GPO: 77% vs 98%).
- **Do not use lossy JBIG2 (pattern matching and substitution) on pages with numbers or legal content.** If it is used, a digit-level OCR diff between the original and compressed page (see section 5) is mandatory, because substitutions look like valid glyphs and are invisible to the eye and to confidence scores.
- **For JPEG, no published threshold exists.** The app should calibrate on its own corpus with a sweep, for example:
  - JPEG quality 95/85/75/60/50/40/30, at 300/200/150 dpi, in grayscale and colour.
  - Use the verification metric in section 5, and choose the most aggressive setting whose CER delta stays within tolerance on, say, the 95th percentile of pages.
- **Robust option: OCR first, then compress.** Build the text layer from the full-quality image, then compress the image. Searchability is then independent of image compression. The compressed image must still be checked if the PDF may need re-OCR or human reading.

### Gaps
- No controlled study (with numbers) of CER or WER vs JPEG quality factor for document OCR was found for Tesseract 5, PP-OCR or VLMs; JPEG 2000 OCR numbers (Schlarb & Neudecker) were not retrieved.
- No modern DPI sweep (300/200/150) for Tesseract 5 or PP-OCRv5/v6 was found; ISRI's data come from 1995 engines on binary images.
- No study quantifying OCR errors caused by lossy JBIG2 was found, only the documented substitution mechanism.
- No Indonesian-specific degradation data.

---

## 4. Producing a searchable PDF text layer: OCRmyPDF renderers (hocr vs sandwich vs fpdf2), invisible text, PDF/A, keeping existing text; how Tesseract's PDF output works

### Takeaway
Tesseract writes invisible text itself: text render mode **3 ("invisible ink")** in a **GlyphLessFont**, with horizontal scaling (`Tz`) to fit word boxes, and a **text-only** mode for overlaying. **OCRmyPDF 17.15.1 (6 Dec 2026, MPL-2.0, Python ≥3.11)** now defaults to a new **fpdf2 renderer**, introduced in 17.0.0 (30 Jan 2026); the hOCR renderer is deprecated and the sandwich renderer is kept for testing. A single `--mode` option covers skip, redo and force. PDF/A can be produced **without Ghostscript** (pikepdf/internal backend), and an optional RapidOCR engine is available.

### Cited Findings
**Tesseract's PDF output**
- `TessPDFRenderer(outputbase, datadir, textonly)` emits `"BT\n3 Tr"` ("Begin text object, use invisible ink"), uses `/BaseFont /GlyphLessFont`, and applies `Tz` horizontal stretch per word. In text-only mode the page image is omitted. — [pdfrenderer.cpp](https://github.com/tesseract-ocr/tesseract/blob/main/src/api/pdfrenderer.cpp)
- 5.4.0 introduced an "improved PDF renderer". 5.5.5 gives the glyphless PDF font a valid ToUnicode CMap. — [Tesseract releases](https://github.com/tesseract-ocr/tesseract/releases)

**OCRmyPDF versions** (all dates from PyPI)
- Latest **17.15.1 (Dec 6, 2026)**; license **MPL-2.0**; requires Python ≥3.11. — [PyPI ocrmypdf](https://pypi.org/project/ocrmypdf/#history)
- 17.0.0: Jan 30, 2026. 17.13.0: Sep 28, 2026. 17.14.0: Nov 8, 2026. 17.15.0: Dec 5, 2026. — [PyPI ocrmypdf](https://pypi.org/project/ocrmypdf/#history)
- 16.0.0 and 16.0.1.post1 (Dec 2023) were yanked, the latter because it "produces OCR that is illegible in many PDF viewers". — [PyPI ocrmypdf](https://pypi.org/project/ocrmypdf/#history)

**OCRmyPDF renderers**
- `--pdf-renderer auto` selects **fpdf2**, which "replaced the legacy hOCR renderer in version 17.0.0". "The fpdf2 renderer is the recommended choice for all installations." — [OCRmyPDF Advanced](https://ocrmypdf.readthedocs.io/en/latest/advanced.html)
  - fpdf2 supports right-to-left scripts, aligns text with OCR bounding boxes, handles CJK double-width characters, and takes OcrElement trees directly. It may be slightly slower.
  - **sandwich** uses Tesseract's text-only PDF. Some viewers (PDF.js, macOS Preview) may run words together, and there is no RTL support. It is "retained for testing".
  - **hocr/hocrdebug** are deprecated and redirect to fpdf2.
  - The text-only layer is "sandwiched (overlaid)" onto the original or rasterized page.

**OCRmyPDF `--mode`** (added in 17.0.0)

| Mode | Legacy flag | Behaviour |
|---|---|---|
| `default` | none | Errors if text is found (exit code 6 `already_done_ocr`) |
| `force` | `--force-ocr` | Rasterizes everything, keeps hyperlinks |
| `force-ocr-no-links` | none | Like `force`, also discards hyperlinks |
| `skip` | `--skip-text` | Pages with text are copied untouched |
| `redo` | `--redo-ocr` | Strips invisible OCR text and re-OCRs with visible text masked |

Source: [OCRmyPDF Advanced](https://ocrmypdf.readthedocs.io/en/latest/advanced.html)

**PDF/A**
- Default `--output-type auto` (since 17.0.0) tries "speculative" PDF/A conversion with pikepdf and falls back to Ghostscript. `--pdfa-backend auto|internal|ghostscript`.
- pikepdf's validator is "deliberately conservative" and "not a replacement for veraPDF".
- PDF/A requires all fonts embedded. Under `auto`, forms produce a regular PDF.
- Structure trees (tagged PDF) are lost when pages are rasterized or re-OCRed, and Ghostscript 10.x discards them.
- Source: [OCRmyPDF Advanced](https://ocrmypdf.readthedocs.io/en/latest/advanced.html)
- Release notes:
  - 17.13.0 validates with pikepdf instead of veraPDF and supports Ghostscript-free PDF/A-1b.
  - 17.12.0 warns about Ghostscript bugs: garbled copied text with 9.56–10.04.x, and lost ligature letters with 10.05.0–10.06.x.
  - 17.11.0 and 17.13.0 fixed Windows issues (registry warnings, PROGRAMFILES crash, process workers).
  - 17.15.0 made pypdfium2 the default rasterizer.
  - Source: [OCRmyPDF releases](https://github.com/ocrmypdf/OCRmyPDF/releases)

**Limits and timeouts**
- Tesseract timeout defaults to 180 s per page; on timeout the page is inserted without OCR.
- `--tesseract-downsample-large-images` handles Tesseract's 32,767-px limit.
- `--skip-big N` skips images above N megapixels (a 300 dpi Letter page is about 8.4 MP).
- **No OCR-confidence or page-quality check is described.**
- Source: [OCRmyPDF Advanced](https://ocrmypdf.readthedocs.io/en/latest/advanced.html)

### Inferences
- **For a Windows desktop app:** either embed Python ≥3.11 plus OCRmyPDF (MPL-2.0 is file-level copyleft; get a legal check), or reimplement the core yourself. The DIY route is: run Tesseract or RapidOCR per page → get word boxes (hOCR/TSV/ALTO) → write render-mode-3 text with a glyphless font and `Tz` scaling via a PDF library. This is what Tesseract's renderer and OCRmyPDF's fpdf2 renderer do.
- **Prefer the fpdf2-style per-word placement** over a sandwich overlay, for correct word spacing in PDF.js and Preview. Pin and test OCRmyPDF versions: the fpdf2 renderer is new (Jan 2026) and has had fixes (for example 17.14.0, text sizing on rising lines), and the 16.0.0/16.0.1 yank shows renderer regressions do happen.
- **The Ghostscript-free PDF/A path** (`--pdfa-backend internal`) reduces dependencies on Windows. Ghostscript licensing and compression are covered by other researchers. If Ghostscript is used, avoid the versions OCRmyPDF flags (9.56–10.06.x).

### Gaps
- No independent evaluation of fpdf2 vs sandwich text-layer alignment and copy/paste fidelity was found.
- The OCRmyPDF docs do not document the exact algorithm or threshold for deciding that a page "seems to have text".

---

## 5. Automatically verifying OCR readability after compression (CER/WER, confidence, thresholds, published QA practice)

### Takeaway
No published standard defines an acceptable "CER delta" after compression. Established practice offers two options:
1. Ground-truth CER/WER with tools such as dinglehopper.
2. **Ground-truth-free comparison of OCR output from the original image vs the compressed image**, as Schlarb & Neudecker did for lossy JPEG 2000.

OCR confidence scores are only a weak, document-dependent proxy. Practice-based targets are **99%** character accuracy (GPO) and **98–99% = "good"** (Holley). Gating on an **absolute CER increase of at most about 0.5–1.0 percentage point**, plus **zero changed numbers**, relative to the original's OCR is a reasonable, conservative engineering rule. That rule is an inference, not a published standard.

### Cited Findings
**Tools**
- **dinglehopper** (OCR-D, Apache-2.0):
  - Computes CER and WER between ground truth and OCR.
  - Reads ALTO, PAGE XML and plain text.
  - Writes `report.html` / `report.json`, with `--differences` for character- and word-level diffs.
  - CLI: `dinglehopper GT OCR`; batch mode and `dinglehopper-summarize`; `pip install dinglehopper`.
  - Source: [dinglehopper GitHub](https://github.com/qurator-spk/dinglehopper)
- **jiwer** (Apache-2.0): `jiwer.wer`, `jiwer.cer`, `mer`, `wil`, `wip`, `process_words`. Minimum edit distance is computed with RapidFuzz (C++). — [jiwer GitHub](https://github.com/jitsi/jiwer)
- **RapidFuzz** `Levenshtein`: `distance`, `normalized_distance`, `similarity`, `editops`, `opcodes`. Weights are (insertion, deletion, substitution), default (1,1,1). — [RapidFuzz docs](https://rapidfuzz.github.io/RapidFuzz/Usage/distance/Levenshtein.html)

**Compare-original-vs-compressed precedent**
- **[S]** Schlarb & Neudecker (2012): encode TIFF → JP2 at each compression setting → decode → OCR → compare against the OCR of the original TIFF, as a heuristic in the absence of ground truth. — [IS&T Archiving 2012](https://library.imaging.org/archiving/articles/9/1/art00055)

**Published accuracy targets**
- GPO: "A minimum OCR accuracy rate of 99% was established as a requirement by the Meeting of the Experts on Digital Preservation". — [GPO white paper (PDF)](https://www.govinfo.gov/media/WhitePaper-OptimizingOCRAccuracy.pdf)
- Holley 2009, for historic newspapers:
  - Bands: **Good 98–99%**, **Average 90–98%**, **Poor <90%**.
  - There was no consensus on whether these bands refer to character or word accuracy, or to page or article level.
  - "The question of what is acceptable has not been answered". Contractors corrected titles and the first four lines to 99.5%. — [Holley, D-Lib 2009](https://www.dlib.org/dlib/march09/holley/03holley.html)
- **Downstream tolerance** (Hegghammer): text classification held up to about **20% OCR word error**, then "plummets". Named-entity recognition was the most error-sensitive. "All the tests showed some accuracy deterioration even at very low OCR error rates." — [Hegghammer 2022 (PDF)](https://ora.ox.ac.uk/objects/uuid:0f922084-1e7a-425a-92b0-7cbc7aba7626/files/spz50gz40h)

**Confidence as a proxy**
- Holley: "The OCR software doesn't _know_ whether any character is correct or not." Raw character confidence on a 45-page sample ranged from 71% to 98.02%. — [Holley, D-Lib 2009](https://www.dlib.org/dlib/march09/holley/03holley.html)
- **[S]** An NLP4DH 2023 paper notes that low confidence can accompany accurate output and high confidence inaccurate output. It found "no threshold of the confidence value that achieves a word accuracy rate of higher than about 95%". — [NLP4DH 2023](https://aclanthology.org/2023.nlp4dh-1.20.pdf)
- **[S]** A UMass 2009 paper: thresholding confidence "even at very high values, still produces some errors". — [UMass CS 2009-031](https://web.cs.umass.edu/publication/docs/2009/UM-CS-2009-031.pdf)
- Adding OCR confidence scores improves post-OCR error detection (ConfBERT). — [Hemmer et al., arXiv 2409.04117 (Sep 2024)](https://arxiv.org/abs/2409.04117)
- Windows AI TextRecognizer exposes per-word `MatchConfidence`; Microsoft's sample colours words below 0.33 red and below 0.67 yellow. — [MS Learn: Text recognition](https://learn.microsoft.com/en-us/windows/ai/apis/text-recognition)
- OCR accuracy can be predicted from no-reference image-quality features (Pearson correlation 0.91 on SmartDoc-QA), which allows a cheap pre-check before running OCR. — [Krithika et al., 2026](https://www.frontiersin.org/journals/signal-processing/articles/10.3389/frsip.2026.1779355/full)

### Inferences
**Proposed automatable check, per page** (an engineering synthesis of the sources above):
1. **Reference.** Render the original page image at a fixed DPI (300, so x-height is about 20 px) and run OCR with a fixed engine, model and settings to get `ref`. For pages that are born-digital (see section 6), use the extracted text layer as `ref` and expect it to be unchanged after compression.
2. **Candidate.** Render the compressed page the same way and OCR it to get `hyp`. **Important:** if the page carries an existing invisible OCR layer, that layer survives compression even if the image becomes unreadable. Comparing text layers is therefore insufficient; the compressed **image** must be re-OCR'd. Invisible render-mode-3 text does not appear in renders, so a normal render is fine.
3. **Normalize both texts:**
   - Unicode NFC/NFKC; collapse whitespace.
   - Optionally undo end-of-line hyphenation.
   - Map ligatures and quotes.
   - Keep case and digits.
4. **Metrics:**
   - CER = Levenshtein(ref, hyp) / len(ref) (RapidFuzz); WER via jiwer.
   - **Numeric-token diff**: extract every number and date with a regex and require an exact multiset match, to catch JBIG2-style 6↔8 swaps.
   - Mean word confidence and the share of words below a confidence cut, before vs after.
5. **Suggested gates, to calibrate on your own corpus:**
   - ΔCER ≤ 0.5 percentage points (strict, for legal or financial documents) or ≤ 1.0 pp (general), **and** ΔWER ≤ 2 pp.
   - Zero numeric-token changes.
   - Low-confidence word share not increased by more than a few points.
   - Fail → retry with gentler settings (higher DPI or JPEG quality, lossless JBIG2, grayscale instead of bitonal), or keep the original image for that page.
6. **Noise floor.** OCR is not perfectly stable under tiny pixel changes. Measure the baseline ΔCER by re-encoding the original losslessly or re-rendering it at a different DPI, and set gates above that floor.

**Rationale and caveats**
- Relative ΔCER measures *damage caused by compression*, not absolute accuracy. A page with 10% baseline CER can still pass. For an absolute target, sample pages for ground truth and use dinglehopper, aiming for ≥98–99% character accuracy per GPO/Holley.
- **Confidence alone should not gate decisions** (NLP4DH 2023, UMass 2009, Holley). Use it as a secondary signal and to pick which pages to check with the full OCR comparison when checking every page is too slow.
- **Speed budget.** Two OCR passes per page roughly doubles compression time. Sampling (e.g., the first N pages plus random pages, plus every page that has small fonts or digits) or a no-reference image-quality-assessment pre-screen (Frontiers 2026) can cut cost.

### Gaps
- No published standard or study defining an acceptable CER/WER *delta* for compression QA in digitization was found.
- No numeric results from Schlarb & Neudecker were retrieved.
- No quantified correlation between Tesseract LSTM word confidence and true word accuracy was found (only qualitative or mixed evidence).

---

## 6. Detecting whether a page is born-digital (real text) or an image that needs OCR

### Takeaway
Use layered heuristics, the same idea behind OCRmyPDF `skip`/`redo` and PyMuPDF4LLM's `analyze_page`:
- Extract text and split it into **visible text** vs **invisible render-mode-3 text**. Invisible text in a GlyphLessFont means an earlier OCR layer.
- Treat **garbled text** (more than 10% U+FFFD or other illegible characters) as needing OCR.
- Check whether **images or vector shapes contain text**.
- Default: skip pages with real text, redo only invisible OCR layers, and force-rasterize only when the text is corrupt.

### Cited Findings
**OCRmyPDF behaviour**
- By default it exits with code 6 if a page "seems to have text".
- `skip` copies text pages without OCR.
- `redo` classifies visible vs invisible text, removes the invisible OCR text, masks visible text and re-OCRs. "OCRmyPDF cannot distinguish this type of OCR text from real text" when text is drawn and then painted over.
- `force` rasterizes everything; it is useful for damaged character maps and for removing redacted content.
- A `/StructTreeRoot` (tagged PDF) is treated as a sign OCR may be unnecessary unless `--tagged-pdf-mode ignore` is set.
- Source: [OCRmyPDF Advanced](https://ocrmypdf.readthedocs.io/en/latest/advanced.html)
- 17.14.0: visible text inside mixed text objects is no longer removed by `--redo-ocr`/`--mode strip`. 17.11.0: stripping removes OCRmyPDF's own text layers. — [OCRmyPDF releases](https://github.com/ocrmypdf/OCRmyPDF/releases)

**PyMuPDF4LLM `analyze_page(page)`**
- Returns `needs_ocr` and a `reason`:
  - `chars_bad`: more than **10%** illegible characters, i.e. Unicode replacement characters (U+FFFD).
  - `ocr_spans`: existing invisible OCR text in render mode 3.
  - `vec_text`: vector graphics that simulate text.
  - `img_text`: images judged to contain text, by image area, joins, variance and edge energy.
- `force_ocr=True` overrides the analysis.
- Source: [PyMuPDF4LLM OCR plugins](https://pymupdf.readthedocs.io/en/latest/pymupdf4llm/ocr-plugins.html)

**Other heuristics**
- **[S]** PyMuPDF FAQ: if a page has almost no extractable text, treat it as needing OCR (`get_textpage_ocr()`). — [PyMuPDF FAQ](https://pymupdf.readthedocs.io/en/latest/faq/)
- **[S]** The Rust pdf_oxide classifier counts render-mode-3 text and treats a good invisible OCR layer as usable native text. — [pdf_oxide source](https://docs.rs/crate/pdf_oxide/0.3.65/source/src/ocr/mod.rs)
- **[S]** Flagging a page for OCR just because it contains images misfires on mixed pages. — [bswen blog, 2026-03-16](https://docs.bswen.com/blog/2026-03-16-ocr-vs-text-pdf-python)
- Tesseract-generated layers are recognizable: render mode `3 Tr` and the `GlyphLessFont` base font. — [pdfrenderer.cpp](https://github.com/tesseract-ocr/tesseract/blob/main/src/api/pdfrenderer.cpp)

### Inferences
**Per-page decision tree for the app**
1. Extract spans with font, render mode and bounding box (PyMuPDF `get_texttrace`/`get_text("dict")` or pdfium).
2. If there is visible text with good Unicode (U+FFFD below 10%) covering the page's text regions → **born-digital**. Do not OCR. Compression of such pages leaves the text untouched, so verify by extracted-text equality.
3. If there is only invisible render-mode-3 text, or a GlyphLessFont → **existing OCR layer**. Keep it (`skip`), or offer redo if its quality is poor. Always re-OCR the *image* after compression to verify readability (section 5).
4. If there is no text, or `chars_bad`, and a large image covers the page or `img_text` → **needs OCR**.
5. Mixed pages (real text plus scanned figures or stamps): OCR only the image regions, or use redo-style masking.

**Store the classification per page** so the compression step can apply different strategies: lossless or text-preserving for born-digital pages, OCR-verified lossy for scans.

### Gaps
- OCRmyPDF's exact "has text" heuristic and thresholds are not documented in the pages reviewed.
- PyMuPDF4LLM publishes only the 10% `chars_bad` threshold; the image, vector and coverage thresholds are not published.
- No benchmark of born-digital vs scanned page-classification accuracy across these tools was found.
