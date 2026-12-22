# PDF manager feature inventory and open-source engine mapping (state: 12 Dec 2026, Windows 10/11 offline desktop target)

## Q1. What are the full current feature lists (and versions) of the major PDF managers and the trending open-source PDF toolkits?

### Takeaway
The free/OSS leaders are Stirling-PDF v3.5.0 (open-core, ~98.7k GitHub stars, docs tool picker of ~57 tools) and BentoPDF v2.8.12 (AGPL, ~110 tools, browser-only). PDF24 has the largest free catalog (about 126 web tools) and the closest model to the target: a free offline Windows desktop app, PDF24 Creator 11.36.1.

Commercial editors add features that web tools mostly lack:
- PDF-XChange 11.1.2.0, Foxit v2026.2 and Acrobat Pro offer preflight, PDF/A and PDF/X validation, Bates numbering, certificate signing with timestamps and LTV, accessibility checking, compare, measurement and batch actions.
- All major vendors now sell AI summarize, chat and translate features.

### Cited Findings

#### Abbreviation key (used in all tables below)
| Abbrev. | Product (version as found) | Main sources |
|---|---|---|
| St | Stirling-PDF v3.5.0 (released 2026-11-22), open-core | [GitHub](https://github.com/Stirling-Tools/Stirling-PDF), [Docs: Tools](https://docs.stirlingpdf.com/Tools/), [Docs: Desktop](https://docs.stirlingpdf.com/Desktop/), [Docker docs](https://docs.stirlingpdf.com/Server/Install/Docker/), [Pricing](https://stirling.com/pricing) |
| P24 / P24C | PDF24 Tools (web) / PDF24 Creator 11.36.1 (Windows, dated 2026-11-27) | [All tools](https://tools.pdf24.org/en/all-tools), [Creator](https://tools.pdf24.org/en/creator) |
| iLP / iLPD | iLovePDF web / iLovePDF Desktop | [Home](https://www.ilovepdf.com/), [Desktop](https://www.ilovepdf.com/desktop) |
| SP | Smallpdf (web + Windows app) | [PDF tools](https://smallpdf.com/pdf-tools) |
| Sj | Sejda web / Sejda Desktop | [Desktop](https://www.sejda.com/desktop) |
| PSB / PSV / PSE | PDFsam Basic (AGPL) / PDFsam Visual / PDFsam Enhanced | [pdfsam.org](https://pdfsam.org/) |
| AA | Adobe Acrobat Pro (subscription; Acrobat Pro 2024 perpetual 3-yr term also listed) | [Compare versions](https://www.adobe.com/acrobat/pricing/compare-versions.html), [Acrobat Pro](https://www.adobe.com/acrobat/acrobat-pro.html) |
| PX | PDF-XChange Editor / Editor Plus 11.1.2.0 | [Product page](https://www.pdf-xchange.com/product/pdf-xchange-editor) |
| PG | PDFgear 3.0.1 (Windows, 2026-10-22) | [pdfgear.com](https://www.pdfgear.com/), [PDFgear for Windows](https://pdfgear.com/pdfgear-for-windows/) |
| FX | Foxit PDF Editor v2026.2 | [Foxit PDF Editor](https://www.foxit.com/pdf-editor/) |
| BP | BentoPDF v2.8.12 (2026-11-19), AGPL-3.0 | [GitHub README](https://github.com/alam00000/bentopdf) |

#### Stirling-PDF (open-core, Java/React, v3.5.0)
- Latest release v3.5.0 (2026-11-22); 98,651 GitHub stars as of 2026-12-12 (GitHub API); GitHub description: "#1 PDF Application on GitHub that lets you edit PDFs on any device anywhere" — [GitHub](https://github.com/Stirling-Tools/Stirling-PDF)
- The project's own tool counts disagree:
  - README says "50+ PDF tools", REST APIs for nearly all tools, no-code pipelines, SSO/auditing, 40+ UI languages, and "Desktop client, browser UI, and self-hosted server" — [README](https://github.com/Stirling-Tools/Stirling-PDF)
  - Docs home says "60+ PDF operations" — [Docs](https://docs.stirlingpdf.com/)
  - Pricing page says "All 100+ PDF tools" on every plan — [Pricing](https://stirling.com/pricing)
- Docs tool picker, by category (about 57 entries; "Convert" is a single hub entry) — [Docs: Tools](https://docs.stirlingpdf.com/Tools/):
  - Quick access: PDF Text Editor, Page Editor (Multi Tool), Merge, Compare, Compress, Convert, OCR / Cleanup scans, Redact
  - Signing: Sign with Certificate, Timestamp PDF, Sign
  - Document security: Add Password, Add Watermark, Add Stamp, Sanitize, Flatten, Unlock PDF Forms, Change Permissions
  - Verification: Get ALL Info on PDF, Validate PDF Signature, Check PDF accessibility
  - Document review: Read, Change Metadata, Edit Table of Contents
  - Page formatting: Crop, Rotate, Auto Rotate, Split, Reorganize Pages, Adjust page size/scale, Add Page Numbers, Multi-Page Layout, Booklet Imposition, PDF to Single Large Page, Manage Attachments, Create Portfolio
  - Extraction: Extract Pages, Extract Images
  - Removal: Remove Pages, Remove Blank pages, Remove Annotations, Remove image, Remove Password, Remove Certificate Sign
  - Automation: Auto Form Detection, Automate, Auto Rename PDF File
  - General: Add Text, Add image, Annotate, Form Editor
  - Advanced formatting: Adjust Colors/Contrast, Repair, Detect & Split Scanned Photos, Overlay PDFs, Replace & Invert Color
  - Developer: Show Javascript
  - AI assistant: opened from the workspace, not from the tool picker
- Workspace and automation features: Processing folders, folder scanning, Pipelines, Pipeline API, REST API, MCP server, Telegram bot, and a "Processor" that classifies and routes batches — [Docs](https://docs.stirlingpdf.com/)
- Desktop app — [Docs: Desktop](https://docs.stirlingpdf.com/Desktop/):
  - Packages: Windows 10/11 x64 MSI, Windows on ARM setup .exe, macOS 12+ DMG, Linux DEB/RPM/AppImage
  - Runs "the Stirling PDF editor and most tools on your own computer, with no account needed"
  - Tools that "can't run locally" require Stirling Cloud or a self-hosted server
  - The page does not claim full offline operation
- Engines bundled in the `latest` Docker image — [Docker docs](https://docs.stirlingpdf.com/Server/Install/Docker/):
  - "LibreOffice, Tesseract, OCRmyPDF, WeasyPrint, Calibre, Ghostscript, QPDF and ImageMagick"
  - `latest-ultra-lite` has "Core PDF tools only. No OCR, Office, HTML or ebook conversions."
  - PDF→CBR is unavailable without rar
- License is open-core: MIT except directories with their own licenses, including `app/proprietary/`, `app/saas/`, `engine/`, `frontend/src/editor/proprietary/`, `frontend/src/editor/desktop/`, `frontend/src/editor/saas/`, `frontend/src/editor/cloud/` and `frontend/src/processor/` — [LICENSE](https://github.com/Stirling-Tools/Stirling-PDF/blob/main/LICENSE)
- Plans — [Pricing](https://stirling.com/pricing):
  - Free: $0, 1,000 automation credits per month, up to 5 users on your own server
  - Team: $1/user/month
  - Enterprise: SAML, audit logging, SCIM and air-gapped deployment
  - Pipelines, AI, API and MCP are credit-metered. On your own server one credit is "one per 25 pages or 5 MB". Editor tools are not metered.

#### PDF24 Tools (web) and PDF24 Creator (Windows desktop)
- Web catalog, about 126 unique entries — [All tools](https://tools.pdf24.org/en/all-tools):
  - Create (11): Create PDF, Write PDF, camera to PDF, Straighten scans, Webpage to PDF, Images to PDF, photo collage, card, Create PDF form, PDF job application, QR code
  - Invoices (6): create invoice (also visually), create electronic invoice, PDF invoice to e-invoice, XML e-invoice to PDF, Validate e-invoice
  - Edit (12): Edit, Annotate, Fill out, Make fillable, Watermark, Page numbers, Header and footer, Overlay, Crop, Change page size, Change document information, PDF info
  - Organize (15): Merge, Assemble, Split, Rearrange, Remove pages, Extract pages, Rotate, Pages per sheet, Print, Booklet, Poster, Halve pages, Bookmark PDF, Extract images, Copy from PDF
  - Optimize & repair (9): Compress, Grayscale, Invert colors, Web optimize, OCR, Repair, Rasterize, Flatten, PDF/A
  - Security & privacy: Protect, Unlock, Sign, Redact, Remove metadata, Generate password
  - View & check (6): View, Compare (processed without uploading), Search in PDFs, Check PDF/A, Verify PDF signatures, Set viewer preferences
  - Convert to PDF (31 sources): Office, ODF, images including HEIC/WebP/SVG/TIFF, Text, RTF, EPUB, PS, Markdown, PUB, UDF, OFD, EML
  - Convert from PDF (21 targets): Word, PowerPoint, Excel, images, SVG, TIFF, ODT/ODS/ODP, Text, RTF, EPUB, HTML, Markdown, PDF/A
  - Plus 9 image converters
- PDF24 Creator 11.36.1 (2026-11-27) — [Creator](https://tools.pdf24.org/en/creator):
  - Offline: "Files remain locally on your PC and are NOT uploaded to the Internet"
  - Free for private and commercial use, including companies and public authorities
  - Windows 10/11 only; x64, arm64 and x86 builds; MSI for corporate rollout; Microsoft Store; works under Citrix
  - Modules: PDF Creator (merge/split, page operations, Office/image import, follow-up actions save/print/email/fax), PDF Printer (multiple printers, auto-save, profiles, assistant), Reader, Converter, Compression, OCR, Overlay
  - File Tools: batch processing and a Windows Explorer context-menu extension
  - Output profiles: PDF, PDF/A, PDF/X, images; metadata, password, compression, resolution, watermark, page numbers, underlay/overlay, enclosures, signatures
  - Also: Screen Capture to PDF, scanner/camera import

#### iLovePDF (web + desktop)
- Web tools (33) — [iLovePDF](https://www.ilovepdf.com/):
  - Organize: Merge, Split, Remove pages, Extract pages, Organize, Scan to PDF
  - Optimize: Compress, Repair, OCR
  - Convert to PDF: JPG, Word, PowerPoint, Excel, HTML
  - Convert from PDF: JPG, Word, PowerPoint, Excel, PDF/A
  - Edit: Rotate, Page numbers, Watermark, Crop, Edit PDF, PDF Forms (new)
  - Security: Unlock, Protect, Sign, Redact, Compare
  - "PDF Intelligence": AI Summarizer, Translate PDF, PDF to Markdown (all new)
- Desktop (Windows/Mac) — [iLovePDF Desktop](https://www.ilovepdf.com/desktop):
  - Features: conversions, bulk processing, PDF/A, a reader that is "able to read large PDFs without crashing", right-click convert and compress, encryption
  - Claims to "process heavy PDF tasks offline" and "locally on your computer"
  - Free "Desktop Reader" tier listed with "All tools included, Unlimited document processing"; a Premium tier is also offered
  - MSI business installers via Sales

#### Smallpdf
- 48 tools — [Smallpdf tools](https://smallpdf.com/pdf-tools):
  - Compression and conversion: Compress, PDF Converter, OCR, PPT↔PDF, JPG↔PDF, PDF→PNG, Excel↔PDF, Word↔PDF, PDF/A
  - Editing: Edit PDF, Annotator, Form Filler
  - To-PDF converters: Pages, TXT, RTF, ODT, ODP, ODS, HWP, HTML, EPUB, ZIP, CSV
  - Viewing and page work: Reader, Crop, Redact, Watermark, Number Pages, Delete/Extract pages, Rotate, Merge, Organize, Split
  - AI: AI PDF Assistant, Chat with PDF, AI Summarizer, Translate PDF, AI Question Generator
  - Security and capture: Sign, Unlock, Protect, Flatten, PDF Scanner
  - There is a Windows app download

#### Sejda (web + desktop)
- Desktop features — [Sejda Desktop](https://www.sejda.com/desktop):
  - Merge with alternate/mix of odd and even pages
  - Split by pages, size, bookmarks or text; divide two-page scans
  - Extract pages; PDF→Word/Excel/images; images→PDF; compress
  - Edit text and fonts; images and shapes; highlight; signatures; insert, reorder or delete pages
  - Passwords and restrictions, watermarks, grayscale, crop/resize
  - Form filling, annotations, hyperlink editing, find & replace, whiteout
- The site menu also lists the following, but the page does not say which run on Desktop: Create Forms, Flatten, Redact, Unlock, PDF→PowerPoint/Text, HTML→PDF, Bates Numbering, Create Bookmarks, Edit Metadata, Extract Images, Flip, Header & Footer, N-up, Page Numbers, Rename, Repair, Remove Annotations, Deskew, OCR, Workflows — [Sejda Desktop](https://www.sejda.com/desktop)
- Free limits: 3 tasks per day; 50 MB and 200 pages per document; OCR up to 10 pages; combining up to 30 files. Desktop+Web Annual costs $63 per user per year. Perpetual licenses are no longer sold. Desktop "processes files on your computer" — [Sejda Desktop](https://www.sejda.com/desktop)

#### PDFsam (Basic / Visual / Enhanced)
- Basic — [pdfsam.org](https://pdfsam.org/), [GitHub](https://github.com/torakiki/pdfsam):
  - Free, AGPL, no internet needed; 4,707 stars
  - Merge (keeps bookmarks and interactive forms), Split by pages / bookmark level / size, Extract, Rotate, Mix
- Visual (paid, 25+ tools): visual organize, split by text, delete, crop, images→PDF, Clean (metadata/annotations), grayscale, N-up, Validate PDF/A, resize, compress, AES-256 encrypt/decrypt, extract text. It has no reader — [pdfsam.org](https://pdfsam.org/)
- Enhanced (Windows only, subscription): create PDFs from 300+ formats, edit text and images, convert to Office/images, OCR, fillable forms, AES-256 and certificate signatures, annotate and compare, watermarks/headers/footers/page numbers/links, viewer for PDF/ePub/CBR/CBZ — [pdfsam.org](https://pdfsam.org/)

#### Adobe Acrobat Pro
- Plans and Pro-only features — [Compare versions](https://www.adobe.com/acrobat/pricing/compare-versions.html):
  - US prices (annual plan, billed monthly): Standard $14.99/mo, Pro $19.99/mo, Studio $24.99/mo
  - Pro-only per the FAQ: OCR of scans, Compare PDFs, Redact, web forms and reusable e-sign templates, bulk e-sign, Action Wizard
  - Standard: edit/organize, convert to/from PDF, fill/sign/request signatures, passwords
  - Studio: AI Assistant and PDF Spaces
- Pro page: "70+ features", edit text/images, Office conversion, OCR, redaction, passwords/permissions, web forms; AI Assistant sold as an add-on — [Acrobat Pro](https://www.adobe.com/acrobat/acrobat-pro.html)
- Search-result summaries of Adobe pages (not directly fetched) — [Adobe business tiers](https://www.adobe.com/dc-shared/fragments/merch/acrobat/pricing/business-pill-tabs), [Adobe compare plans (AU)](https://www.adobe.com/au/acrobat/pricing/compare-plans.html), [Add Bates](https://helpx.adobe.com/acrobat/desktop/edit-documents/apply-bates-numbering/add-bates.html):
  - Pro converts and validates against PDF/A and PDF/X
  - Preflight profiles, reports and libraries
  - Bates numbering
- Accessibility creation and validation — [Adobe Acrobat Differences (ADA NV)](https://www.ada.nv.gov/siteassets/adanew.nv.gov/content/home/features/Adobe_Acrobat_Differences.pdf)
- PDF Optimizer "Audit space usage" — [Adobe audit space](https://helpx.adobe.com/acrobat/desktop/create-documents/optimize-pdfs/audit-space.html)
- Sanitize document — [Adobe sanitize](https://helpx.adobe.com/acrobat/desktop/protect-documents/redact-pdfs/sanitize.html)

#### PDF-XChange Editor / Editor Plus 11.1.2.0
- Platform and licensing — [PDF-XChange](https://www.pdf-xchange.com/product/pdf-xchange-editor):
  - Windows 10+; 32-bit, 64-bit and ARM64 installers; MSI/EXE/portable
  - Perpetual licenses: Editor $62, Plus $79 (one year of maintenance included)
  - "70% of features are unrestricted" in free mode: 402 features, 257 free
- Features (same source):
  - Editing: text editing, spell check, layers, page operations (crop/split/merge/extract/rotate/resize/reorder/overlay)
  - OCR: full or region OCR, batch OCR; the enhanced engine is Plus-only
  - About two dozen annotation types; measurement with scale calibration
  - Forms: creation is Plus-only; Identify Forms auto-detection; data import/export via CSV
  - Redaction including blur/pixelate, and document sanitizing
  - Bates numbering; Compare (Plus) reports insertions, deletions, replacements and style changes
  - Signatures: digital signatures, certification, timestamping, LTV
  - PDF/A and PDF/X conversion
  - Conversion to and from Office; creation from many formats; Save as Optimized
  - Automation: macros and command line
  - Bookmarks: generate, validate, export
  - Enhancement: deskew, watermarks, backgrounds
  - Accessibility checker, reading order, Tags pane
  - v11 adds an AI Assistant that needs your own OpenAI, Anthropic or Google key

#### PDFgear (Windows/Mac/online)
- Desktop features — [pdfgear.com](https://www.pdfgear.com/):
  - Edit text, images, shapes, links and form fields; annotate
  - Convert to and from Word/TXT/JPG/Excel/PPT, with batch mode
  - OCR (30+ languages), sign, extract text, AI chat
  - Described as "completely free and without signing up"
- Current Windows version: 3.0.1, released 2026-10-22 — [PDFgear for Windows](https://pdfgear.com/pdfgear-for-windows/)
- AI processing sends content to an external AI service — [Neowin](https://www.neowin.net/software/pdfgear/)

#### Foxit PDF Editor v2026.2
- Editions and prices — [Foxit PDF Editor](https://www.foxit.com/pdf-editor/):
  - "PDF Editor v2026.2 Now Available"
  - PDF Editor (desktop + web)
  - PDF Editor+ adds mobile, AI Smart Redact (PII) and eSign; $159.99 per user per year
  - Perpetual PDF Editor 14: $209.99, without AI or cloud features
- Features (same source): edit, convert, OCR, organize, bookmarks (plus AI Bookmark), measure, accessibility tools, compare, translate, AI Assistant (300 free credits per month), AES-256, Entra ID SSO, admin console
- Build 2026.2.1.72098 — [Softpedia](https://www.softpedia.com/get/Office-tools/PDF/Foxit-PhantomPDF-Business.shtml)
- Bates numbering is documented as "Pro Only" — [Foxit Bates](https://resource-cms.foxit.com/index.php/foxit-pdf-editor-for-windows/bates-numbering-pro-only)
- Preflight dialog (Profiles / Results / Standards; "Analyze" checks without fixing) — [Foxit Preflight](https://www.foxit.com/resource-hub/user-guide/foxit-pdf-editor-for-windows/the-preflight-dialog-box/)

#### BentoPDF v2.8.12 (AGPL-3.0, browser/WASM)
- About 110 unique tools: Organize 23, Edit 23, Automate 1, Convert-to 33, Convert-from 15, Secure/Optimize 16 — [README](https://github.com/alam00000/bentopdf)
- Notable tools:
  - Organize: alternate/mix, posterize, booklet, divide pages, combine to a single page, attachments add/extract/edit, reverse, add blank page
  - Edit: edit existing text ("reuses the document's embedded fonts"), create fillable forms, form filler with XFA, Bates numbering, header/footer, deskew (OpenCV), font to outline, remove blank pages, edit/import/export bookmarks, TOC from bookmarks, "permanently remove" redaction
  - Automate: visual "PDF Workflow Builder"
  - Convert to PDF: email (EML/MSG), Pages, WPD, WPS, PUB, VSD, MOBI, FB2, CBZ, XPS, JSON, XML, PSD
  - Convert from PDF: CSV/Excel/JSON tables, SVG, CBZ, OCR
  - Secure/Optimize: X.509 digital signature ("private key never leaves browser"), Validate Signature, linearize, sanitize, Fix Page Size, Page Dimensions, Remove Restrictions
- Licensing — [README](https://github.com/alam00000/bentopdf):
  - Dual license: AGPL-3.0 free, or a $79 lifetime commercial license
  - It "does not bundle AGPL-licensed processing libraries" and instead loads them from the jsDelivr CDN at runtime:
    - PyMuPDF: PDF→Text/Markdown/SVG/DOCX, image/table extraction, EPUB/MOBI/XPS, compression, deskew
    - Ghostscript: PDF/A, font-to-outline
    - CoherentPDF/cpdf: merge, split by bookmarks, TOC, JSON, attachments
- 16,672 stars; latest release v2.8.12 on 2026-11-19 — [GitHub](https://github.com/alam00000/bentopdf)

#### Other open-source PDF projects active in 2025–2026 (GitHub API, 2026-12-12)
| Project | Stars | License | Created | What it is |
|---|---|---|---|---|
| [storytold/pdfcraft](https://github.com/storytold/pdfcraft) (PdfCraft) | 22,933 | Apache-2.0 | 2026-09-30 | "open-source PDF reader and editor written from scratch in pure Rust" |
| [PDFCraftTool/pdfcraft](https://github.com/PDFCraftTool/pdfcraft) (PDFCraft) | 9,976 | AGPL-3.0 | 2026-01-03 | Browser-only privacy-focused toolkit, "90+ professional tools" |
| [KnifeLemon/Filee](https://github.com/KnifeLemon/Filee) | 35,580 | MIT | 2026-09-29 | Offline file converter, 300+ formats including PDF |
| [LaoFeng-mouse/flyingmouse-format](https://github.com/LaoFeng-mouse/flyingmouse-format) | 7,517 | not detected | 2026-08-06 | Offline Windows converter bundling FFmpeg/LibreOffice/Poppler/Tesseract |
| [wmjordan/PDFPatcher](https://github.com/wmjordan/PDFPatcher) | 12,800 | not detected | 2021-12-24 | Windows PDF toolbox: bookmarks, crop/rotate, remove restrictions, merge/extract, structure inspector, image extraction |
| [JakubMelka/PDF4QT](https://github.com/JakubMelka/PDF4QT) | 1,557 | MIT (relicensed from LGPLv3 on 2025-04-27) | — | Windows/Linux toolkit: editor, diff, page master, viewer, CLI |
| [pdfarranger/pdfarranger](https://github.com/pdfarranger/pdfarranger) | 6,136 | GPL-3.0 | — | Merge/split/rotate/crop/rearrange GUI |
| [C4illin/ConvertX](https://github.com/C4illin/ConvertX) | 19,853 | AGPL-3.0 | — | Self-hosted converter, 1000+ formats |
| [iib0011/omni-tools](https://github.com/iib0011/omni-tools) | 10,886 | MIT | — | Self-hosted multi-tool web app including PDF tools |
| [PDFMathTranslate/PDFMathTranslate](https://github.com/PDFMathTranslate/PDFMathTranslate) | 38,982 | AGPL-3.0 | 2024-09-06 | Layout-preserving PDF translation |
| [opendataloader-project/opendataloader-pdf](https://github.com/opendataloader-project/opendataloader-pdf) | 30,446 | Apache-2.0 | 2025-05-13 | PDF parser for AI-ready data |
| [opendatalab/MinerU](https://github.com/opendatalab/MinerU) / [datalab-to/marker](https://github.com/datalab-to/marker) / [docling-project/docling](https://github.com/docling-project/docling) / [microsoft/markitdown](https://github.com/microsoft/markitdown) | 85,089 / 41,236 / 71,853 / 201,012 | custom / Apache-2.0 code / MIT / MIT | — | PDF→Markdown/JSON extraction |
| [docusealco/docuseal](https://github.com/docusealco/docuseal), [documenso/documenso](https://github.com/documenso/documenso) | 19,323 / 16,071 | AGPL-3.0 | — | Open-source e-signature workflows |
| [sumatrapdfreader/sumatrapdf](https://github.com/sumatrapdfreader/sumatrapdf) | 18,184 | GPL-3.0 | — | Lightweight Windows reader |
| [embedpdf/embed-pdf-viewer](https://github.com/embedpdf/embed-pdf-viewer) | 4,725 | MIT on npm ([@embedpdf/pdfium](https://www.npmjs.com/package/@embedpdf/pdfium)) | — | PDFium-WASM viewer for JS apps |
| [mrmn2/PdfDing](https://github.com/mrmn2/PdfDing) | 1,837 | — | — | Archived on GitHub; "NOW MANAGED ON CODEBERG" |

### Inferences
- PDF24 Creator is the closest competitor in model: free, offline, Windows-only, with an MSI and an Explorer context menu. Stirling-PDF and BentoPDF are the closest OSS feature references. Stirling's desktop client code sits in non-MIT directories, and BentoPDF's heavy features depend on AGPL engines, so neither can simply be forked into a permissively licensed Windows app.
- Feature parity with the "web big three" (iLovePDF, Smallpdf, PDF24) is roughly 30–50 core tools. Many listed "tools" are format-specific variants of one converter: PDF24 counts 31 to-PDF entries and BentoPDF 33.
- Desktop and professional differentiators are: true text editing, form design, certificate signing with timestamps and LTV, compare, preflight and PDF/A validation, Bates numbering, measurement, accessibility, batch actions, and an offline-privacy guarantee.
- AI (summarize, chat, translate, Markdown) is now standard on web vendors but mostly cloud-based. An offline app would need local models or would have to leave AI out.

### Gaps
- Not found or not stated on the consulted pages:
  - PDFsam Basic version number (GitHub release API was rate-limited)
  - Sejda Desktop version number
  - iLovePDF Desktop version number
  - Exact list of which Sejda web tools exist in Desktop
- The Stirling convert format list could not be retrieved (`/Tools/Convert/` returned 404), so its exact conversion pairs are unconfirmed beyond the engine list.
- Acrobat's full tool list (helpx "explore tools" returned 403). Preflight, PDF/A/X and Bates tiering are confirmed only via search summaries of Adobe pages.
- PDFgear: claims that core tools run fully offline come from unnamed third-party summaries and are not verified.
- Which engine BentoPDF uses for in-browser Office→PDF is not stated in the README sections read.

## Q2. Categorized feature inventory: which competitors offer each feature, and which open-source engine can implement it

### Takeaway
About 150 distinct features fall into 15 categories. Most "organize", "security" and "optimize" features are fully covered by permissive engines: qpdf/pikepdf, pdfcpu, PDFBox and PDFium.

The hard categories, where open-source quality or licensing is the constraint, are:
- True text editing
- PDF→Word/PowerPoint fidelity
- Lossy compression without Ghostscript (AGPL)
- High-quality redaction (PyMuPDF is AGPL)
- PDF/A conversion (Ghostscript, or OCRmyPDF)

### Cited Findings

Legend:
- "Offered by" lists only what the consulted vendor pages list; absence does not mean the product lacks the feature. Sources per vendor are in the Q1 key table.
- OSS engines are linked to their evidence in Q5.
- "(unverified)" marks a capability not confirmed in this session's sources; these are listed under Gaps.

#### 1. Organize / page operations
| Feature | Offered by | OSS engine(s) → license | Notes |
|---|---|---|---|
| Merge (keep bookmarks/forms) | St, P24, iLP, SP, Sj, PSB, PX, PG (online), FX, BP | pdfcpu `merge` (Apache-2.0); PDFBox (Apache-2.0); cpdf (AGPL, BentoPDF); qpdf/pikepdf, pypdf (unverified) | PSB explicitly keeps bookmarks and interactive forms ([pdfsam.org](https://pdfsam.org/)). "Add bookmarks to merged PDFs" was a Stirling request ([#1804](https://github.com/Stirling-Tools/Stirling-PDF/issues/1804)). |
| Split by page ranges | St, P24, iLP, SP, Sj, PSB, PX, PG, FX, BP | pdfcpu `split`; PDFBox | — |
| Split by size | Sj, PSB, PX (batch) | pdfcpu (unverified); custom loop on qpdf/pikepdf | — |
| Split by bookmarks | Sj, PSB, BP (cpdf) | cpdf (AGPL); pdfcpu bookmarks (Apache-2.0) | — |
| Split by text occurrence | Sj, PSV | Text extraction (pdfminer.six MIT / PDFium) + page split | — |
| Halve / divide 2-up scans | P24, Sj, BP | pdfcpu `cut`/`ndown` (Apache-2.0; commands listed in README, behavior unverified) | — |
| Alternate/mix (duplex scans) | Sj, PSB, BP | pdfcpu merge "zip" mode or `collect`; pypdf (all unverified) | — |
| Rotate (fixed / custom angle / auto) | St (+Auto Rotate), P24, iLP, SP, Sj, PSB, PX, BP (custom degrees) | pdfcpu; OCRmyPDF `--rotate-pages` for auto orientation (MPL-2.0) | — |
| Reorder / organize / delete / extract | St, P24, iLP, SP, Sj, PSB/PSV, PX, FX, BP | pdfcpu; PDFBox; qpdf (unverified) | Thumbnails via PDFium (pypdfium2) or pdf.js |
| Insert blank / insert other PDF / duplicate / reverse | BP (blank, duplicate, reverse), Sj (insert), PG (add pages), PX | pdfcpu; pypdf (unverified) | — |
| Remove blank pages | St, BP | Render with pypdfium2 (BSD/Apache) + pixel threshold | — |
| N-up (pages per sheet) | St, P24, Sj, PSV, BP | pdfcpu `nup` | — |
| Booklet / imposition | St, P24, BP | pdfcpu `booklet` | — |
| Poster / tiling | P24, BP | pdfcpu `poster` | — |
| Crop (manual / auto margins) | St, P24, iLP, SP, Sj, PSV, PX, BP | pdfcpu `boxes` (page boundaries; a `crop` command is unverified); pdfCropMargins (GPL) for auto-crop | Stirling user request to crop specific pages ([#6216](https://github.com/Stirling-Tools/Stirling-PDF/issues/6216)) |
| Resize / scale / fix page size | St, P24, Sj, PSV, PX, BP | pdfcpu (resize), `zoom` | — |
| Single long page (stitch) | St, BP | PyMuPDF `show_pdf_page` (AGPL) or pdfcpu (both unverified) | — |
| Overlay / underlay / letterhead | St, P24, P24C (profiles), PX | pdfcpu `stamp`/`watermark` with a PDF source (unverified) | — |
| Portfolio | St, PX | pdfcpu `portfolio` | — |
| Page dimensions / PDF info | P24, BP, St (Get ALL Info) | pdfcpu `info` | — |

#### 2. Optimize / repair
| Feature | Offered by | OSS engine(s) | Notes |
|---|---|---|---|
| Compress (lossy, image downsampling) | St, P24, iLP, SP, Sj, PSV, AA, PX (Save as Optimized), PG, BP | Ghostscript pdfwrite (AGPL); PyMuPDF (AGPL, BentoPDF); OCRmyPDF optimizer (MPL-2.0) | GS presets: /screen 72 dpi, /ebook 150, /printer and /prepress 300 dpi; "may result in a PDF of poorer quality" ([GS docs](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)) |
| Compress (lossless / structural) | — | pdfcpu `optimize`; qpdf/pikepdf object streams (unverified) | — |
| Repair damaged PDF | St, P24, iLP, Sj, BP | pikepdf/qpdf: "automatically repairs structural damage" on open ([pikepdf](https://github.com/pikepdf/pikepdf)) | — |
| Linearize (fast web view) | P24, BP | pikepdf `save(linearize=True)` / qpdf | — |
| Grayscale | P24, Sj, PSV, PX (color conversion), BP | Ghostscript `-sColorConversionStrategy=Gray` | — |
| Invert / replace colors | St, P24, BP | Render-based, or PyMuPDF (unverified) | — |
| Rasterize | P24, PX | pypdfium2 render + img2pdf (LGPL-3.0) | — |
| Flatten forms / annotations | St, P24, SP, Sj, PX, BP | PyMuPDF / pdf-lib / qpdf (all unverified) | Stirling bug: flattened field text lost ([#2006](https://github.com/Stirling-Tools/Stirling-PDF/issues/2006)) |
| Remove annotations / images / unused objects | St, Sj, PSV (Clean), BP | pdfcpu `annotations`; pikepdf | — |
| Font to outline | BP | Ghostscript (AGPL) per BentoPDF | — |
| Audit space usage | AA | pikepdf/qpdf object inspection (custom) | — |

#### 3. Convert to PDF
| Feature | Offered by | OSS engine(s) | Notes |
|---|---|---|---|
| Word/Excel/PowerPoint → PDF | St, P24, iLP, SP, Sj (Word), PSE, AA, PX, PG, FX, BP | LibreOffice headless 26.8 (released 2026-08-26) + unoserver (MIT) | Stirling bundles LibreOffice ([Docker docs](https://docs.stirlingpdf.com/Server/Install/Docker/)). LibreOffice→PDF can emit PDF/UA, tagged and hybrid PDFs ([LO help](https://help.libreoffice.org/latest/en-US/text/shared/01/ref_pdf_export_general.html)). |
| ODF / RTF / TXT / CSV → PDF | P24, SP, BP, PX | LibreOffice | — |
| Images (JPG/PNG/TIFF/HEIC/WebP/SVG/PSD) → PDF | St, P24, iLP, SP, Sj, PSV, PX, PG, BP | img2pdf (LGPL-3.0); PyMuPDF (images input) | — |
| HTML / URL → PDF | St (WeasyPrint bundled), P24 (webpage), iLP, SP, Sj, PX | WeasyPrint (BSD) | — |
| Markdown / JSON / XML → PDF | P24 (MD), PX (MD), BP | WeasyPrint after MD→HTML | — |
| EPUB/MOBI/FB2/CBZ/XPS → PDF | St (Calibre bundled), P24 (EPUB), SP (EPUB), BP (all) | PyMuPDF opens XPS/EPUB/MOBI/FB2/CBZ ([PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html)); Calibre (license unverified) | Stirling user request: EPUB→PDF ([#3261](https://github.com/Stirling-Tools/Stirling-PDF/issues/3261)) |
| Email EML/MSG → PDF | P24 (EML), BP (EML/MSG), PX | Python email parsing + WeasyPrint (unverified) | Stirling user request ([#503](https://github.com/Stirling-Tools/Stirling-PDF/issues/503)) |
| PostScript → PDF | P24 | Ghostscript (AGPL) | — |
| Publisher/Visio/Pages/WPD/WPS/HWP/OFD/UDF → PDF | P24, SP, BP, PX | LibreOffice import filters (format coverage unverified) | — |
| Scan / camera / mobile scanner → PDF | P24, P24C (scanner), iLP, SP (mobile), St (mobile scanner), PX (scans, webcam) | Windows WIA/TWAIN + OCRmyPDF/Tesseract | — |
| Virtual PDF printer, screen capture | P24C | No OSS engine identified | — |

#### 4. Convert from PDF
| Feature | Offered by | OSS engine(s) | Notes |
|---|---|---|---|
| PDF → Word (DOCX/ODT) | P24, iLP, SP, Sj, PSE, AA, PX, PG, FX, BP (PyMuPDF) | pdf2docx (MIT, unmaintained); PyMuPDF (AGPL); LibreOffice import | Weakest OSS area (see Q5). Users report data loss and Arabic-text problems even with Smallpdf ([TrustRadius](https://www.trustradius.com/products/smallpdf), [G2](https://www.g2.com/products/smallpdf)). |
| PDF → Excel / CSV (tables) | P24, iLP, SP, Sj, PSE, AA, PX, PG, FX, BP | Camelot 2.2.0 (MIT); pdfplumber (MIT); tabula-java (MIT); PyMuPDF tables (AGPL) | — |
| PDF → PowerPoint | P24, iLP, SP, Sj, PSE, AA, PX, PG, FX | No credible OSS engine found | — |
| PDF → images (JPG/PNG/TIFF/WebP/BMP) | St, P24, iLP, SP, Sj, PSE, PX, BP | pypdfium2 (BSD-3/Apache-2.0); pdf2image (MIT, Poppler wrapper); PyMuPDF; Ghostscript | — |
| PDF → SVG | P24, BP | PyMuPDF (output SVG) | — |
| PDF → text / RTF / HTML | P24, Sj, PSV, PX, PG, BP | pdfminer.six (MIT); PyMuPDF | — |
| PDF → Markdown | P24, iLP, BP | docling (MIT), marker (code Apache-2.0, weights restricted), MinerU (custom), markitdown (MIT), OpenDataLoader (Apache-2.0), pymupdf4llm (AGPL) | Stirling user request: PDF→Markdown API ([#1568](https://github.com/Stirling-Tools/Stirling-PDF/issues/1568)) |
| PDF → EPUB / CBZ / CBR / JSON | P24 (EPUB), BP (CBZ/JSON), St (CBR needs rar) | cpdf JSON (AGPL); Calibre (unverified) | — |
| PDF → PDF/A | St (unconfirmed), P24, P24C, iLP, iLPD, SP, AA, PX, BP | Ghostscript `-dPDFA=1/2/3` (b only); OCRmyPDF (PDF/A by default) | Validate output with veraPDF |
| PDF → PDF/X | P24C (profiles), AA, PX | Ghostscript `-dPDFX` (X-1/X-3; X-4 inconsistently documented) | — |

#### 5. Edit and annotate
| Feature | Offered by | OSS engine(s) | Notes |
|---|---|---|---|
| Edit existing text (reflow / fonts) | St (PDF Text Editor), Sj, PSE, AA, PX, PG, FX, BP | No mature permissive engine. PDF4QT "editation" (MIT); BentoPDF edit-text (engine unstated) | Top user request in Stirling ([#1141](https://github.com/Stirling-Tools/Stirling-PDF/issues/1141), [#2305](https://github.com/Stirling-Tools/Stirling-PDF/issues/2305)) and BentoPDF ([#144](https://github.com/alam00000/bentopdf/issues/144)) |
| Add text / images / shapes / whiteout | St, P24, iLP, SP, Sj, PSE, AA, PX, PG, FX, BP | PyMuPDF `insert_textbox`/`insert_htmlbox`/TextWriter (AGPL); pdf-lib / @cantoo/pdf-lib (MIT); pdf.js editor (Apache-2.0) | — |
| Annotate / highlight / comment / ink / notes | St, P24, SP, Sj, PSE, AA, PX, PG, FX, BP | pdf.js editor (text, highlight, draw, image, signature, comment); PyMuPDF "Full" annotations; EmbedPDF (MIT; annotation support unverified) | — |
| Watermark (text/image) | St, P24, P24C, iLP, SP, Sj, PSE, PX, BP | pdfcpu `watermark`/`stamp` (Apache-2.0) | — |
| Page numbers / header & footer | St, P24, iLP, SP, Sj, PSE, PX, BP | pdfcpu stamp (page-number placeholders unverified); reportlab (BSD) overlay | — |
| Bates numbering | Sj, AA, PX, FX (Pro), BP | pdfcpu stamp or overlay (custom) | Legal/medical use ([Foxit](https://resource-cms.foxit.com/index.php/foxit-pdf-editor-for-windows/bates-numbering-pro-only)) |
| Stamps (incl. dynamic) | St, PSE, PX (Plus, JavaScript dynamic), BP | pdf.js image stamp; PyMuPDF | — |
| Find & replace text | Sj, PX | No OSS engine identified | — |
| Hyperlink edit | Sj, PSE | PyMuPDF links (unverified) | — |
| Measure (distance/area) | PX, FX | Viewer feature | Stirling request ([#3060](https://github.com/Stirling-Tools/Stirling-PDF/issues/3060)) |
| Color / background / contrast / scanner effect | St, BP | Render-based | — |
| Translate document | iLP, SP, FX, PX | PDFMathTranslate / BabelDOC (AGPL) | Stirling request ([#2192](https://github.com/Stirling-Tools/Stirling-PDF/issues/2192)) |

#### 6. Security and sanitization
| Feature | Offered by | OSS engine(s) | Notes |
|---|---|---|---|
| Password encrypt (AES-256) / decrypt | St, P24, P24C, iLP, iLPD, SP, Sj, PSV, PSE, AA, PX, FX, BP | pikepdf/qpdf (AES-256, AES-128, RC4); pdfcpu `encrypt`/`decrypt` | pikepdf: certificate-based encryption "not currently supported" |
| Permissions (print/copy/edit) | St, Sj, AA, PSE, PX, BP | pdfcpu `permissions`; pikepdf | — |
| Certificate (public-key) encryption | PDF4QT | pyHanko (MIT) | — |
| True redaction (remove content) | St, P24, iLP, SP, Sj, AA (Pro), PX (incl. blur/pixelate), FX (manual + AI Smart Redact), BP | PyMuPDF redaction (AGPL, unverified this session); rasterize-then-OCR fallback (pypdfium2 + OCRmyPDF) | Acrobat's Redact "permanently remove[s] text and images" ([Adobe](https://www.adobe.com/au/acrobat/roc/blog/remove-sensitive-content-and-information-by-sanitising-and-redacting.html)) |
| Sanitize (metadata, JS, embedded files, hidden layers, comments) | St, PSV (Clean), AA, PX, FX, BP | pikepdf (catalog/XMP editing); St "Show Javascript" | — |
| Remove metadata | P24, BP, PSV | pikepdf `open_metadata()` | — |
| Visual signature (draw/type/image) | St, P24, iLP, SP, Sj, AA, PX, PG, FX, BP | pdf.js signature tool (stored type/draw/image) | Firefox notes these signatures "are not legally binding" ([Mozilla](https://support.mozilla.org/kb/view-pdf-files-firefox-or-choose-another-viewer)) |
| Digital certificate signature (PFX/PEM/token) | St, PSE, PX, BP | pyHanko (MIT); PDFBox sign (Apache-2.0); endesive (MIT); DSS (LGPL-2.1); open-pdf-sign (Apache-2.0) | — |
| RFC 3161 timestamp, LTV, PAdES B-B…B-LTA | St (Timestamp), PX | pyHanko | — |
| Validate signatures | St, P24, BP, PDF4QT | pyHanko (incl. EU trusted lists, difference analysis); pdfcpu integrity check; DSS | — |
| Remove signatures | St | pdfcpu `signatures` | — |
| Request e-signatures (workflow) | AA, SP, FX (Editor+), PG (eSignGear), PX (DocuSign) | DocuSeal / Documenso (AGPL, server apps) | — |
| Password generator | P24 | — | — |

#### 7. OCR and scan cleanup
| Feature | Offered by | OSS engine(s) | Notes |
|---|---|---|---|
| Searchable PDF (text layer) | St, P24, P24C, iLP, SP, Sj, PSE, AA (Pro), PX, PG, FX, BP | OCRmyPDF 17.15.1 (MPL-2.0) + Tesseract 5.5.5 (Apache-2.0) | — |
| Language selection / multi-language | St (OCR languages), PG (30+), all OCR tools | Tesseract ">100 languages"; `-l eng+fra` | — |
| Deskew / auto-rotate / clean | St (Cleanup scans), P24 (Straighten scans), Sj, PX, BP (OpenCV) | OCRmyPDF `--deskew`, `--rotate-pages`, clean; `deskew` (MIT) | — |
| Region OCR / OCR→editable Word | PX, PG | Tesseract | — |
| Alternative OCR engines | — | PaddleOCR (Apache-2.0), RapidOCR (Apache-2.0), EasyOCR (Apache-2.0, last release 2024-09), Surya (Apache-2.0 on PyPI), tesseract.js (Apache-2.0) | — |

#### 8. Forms
| Feature | Offered by | OSS engine(s) | Notes |
|---|---|---|---|
| Fill AcroForms | St, P24, SP, Sj, AA, PX, PG, FX, BP | pdfcpu `form` (incl. JSON/CSV multifill); PDFBox; PyMuPDF; pdf.js | — |
| Fill XFA | BP (claimed) | PDF4QT (static XFA, read-only) | — |
| Create / design form fields | St (Form Editor), P24, Sj, PSE, AA, PX (Plus), PG, FX, BP, iLP (new "PDF Forms") | PyMuPDF widgets ("Create, read, update"); pdf-lib (MIT); PDFBox | Top Stirling request ([#320](https://github.com/Stirling-Tools/Stirling-PDF/issues/320), [#2157](https://github.com/Stirling-Tools/Stirling-PDF/issues/2157)) |
| Auto-detect fields | St (Auto Form Detection), PX (Identify Forms) | No OSS engine identified | — |
| Import/export form data (FDF/XFDF/CSV) | PX | pdfcpu `form` export/fill (unverified) | — |
| Flatten | See Optimize | — | — |

#### 9. Compare
| Feature | Offered by | OSS engine(s) | Notes |
|---|---|---|---|
| Visual / text compare | St, P24 (client-side), iLP, AA (Pro), PX (Plus: insertions/deletions/replacements/style), PSE, FX, BP (side by side), PDF4QT Diff | diff-pdf (GPL-2.0; CLI + GUI; Windows build); PDF4QT Diff (MIT); pypdfium2 render + image diff; text extraction + difflib | — |

#### 10. Metadata, 11. Navigation, 12. Attachments, 13. Extraction
| Feature | Offered by | OSS engine(s) | Notes |
|---|---|---|---|
| View/edit Info + XMP metadata | St, P24, Sj, PX, BP, P24C (profiles) | pikepdf (XMP ↔ DocInfo sync); pdfcpu `keywords` | — |
| Viewer preferences | P24 | pdfcpu `viewerpref` | — |
| Bookmarks: add/edit/import/export | St (Edit TOC), P24, Sj, PX (generate/validate/export), FX (+AI Bookmark), BP | pdfcpu `bookmarks`; cpdf (AGPL) | — |
| Generate TOC page / auto-outline from headings | BP (TOC from bookmarks), FX (AI Bookmark) | cpdf (AGPL); pdf.tocgen (GPL-3.0, last release 2023) | — |
| Attachments add/extract/manage | St, BP, PX, P24C (enclosures) | pdfcpu `attachments`; cpdf | — |
| Extract images | St, P24, Sj, BP | pdfcpu `extract`; PyMuPDF | — |
| Extract text / copy | P24, PSV, PG, BP | pdfminer.six; pypdfium2; PyMuPDF | — |
| Extract tables | BP (CSV/JSON/Markdown), via PDF→Excel elsewhere | Camelot; pdfplumber | — |
| Search across many PDFs | P24 | pdfminer/PDFium text index (custom) | — |

#### 14. Batch, automation, integration
| Feature | Offered by | OSS engine(s) | Notes |
|---|---|---|---|
| Multi-file batch processing | P24C (File Tools), iLPD (bulk), Sj (Pro), PX, PG (batch convert), St | All CLI engines; qpdf Job JSON API via pikepdf | — |
| Visual pipelines / action sequences | St (Automate, Pipelines), Sj (Workflows), BP (Workflow Builder), AA (Action Wizard, Pro), FX (Action Wizard, Pro per manual), PX (macros) | Custom DAG over engines | Foxit Action Wizard "Pro only" ([manual](https://cdn01.foxitsoftware.com/pub/foxit/manual/phantom/en_us/foxit-pdf-editor-user-manual-13.pdf)) |
| Watch / hot folders | St (Processing folders, folder scanning) | OS file watcher (custom) | Stirling request: auto-print from a monitored folder ([#678](https://github.com/Stirling-Tools/Stirling-PDF/issues/678)) |
| CLI / REST API / MCP | St (REST, MCP), PX (command line) | qpdf, pdfcpu, OCRmyPDF CLIs | — |
| Explorer right-click integration | P24C, iLPD | Windows shell extension (custom) | — |
| Print profiles / auto-save printer | P24C | No OSS engine identified | — |
| Auto-rename by content | St | Text extraction + rules | — |

#### 15. Viewer, accessibility, AI, other
| Feature | Offered by | OSS engine(s) | Notes |
|---|---|---|---|
| Integrated reader | St, P24C, iLPD, SP, PSE, AA, PX, PG, FX, BP; PSV has none | pdf.js 6.5.438 (Apache-2.0); PDFium (pypdfium2 / EmbedPDF MIT); MuPDF (AGPL; SumatraPDF GPL-3.0) | Stirling requests: side-by-side view ([#6140](https://github.com/Stirling-Tools/Stirling-PDF/issues/6140)), remember last page ([#5520](https://github.com/Stirling-Tools/Stirling-PDF/issues/5520)), pinch-zoom ([#6308](https://github.com/Stirling-Tools/Stirling-PDF/issues/6308)) |
| Accessibility check / tags / reading order | St (Check accessibility), AA, PX, FX | veraPDF PDF/UA validation; LibreOffice tagged / PDF/UA export | — |
| Text-to-speech / audiobook | PDF4QT | — | — |
| AI summarize / chat / Q&A | iLP, SP, AA (Studio / add-on), PX (BYO key), PG (cloud), FX (credits), St (credit-metered) | Local LLM (gap) | — |
| E-invoice (create / convert / validate) | P24 | No OSS engine identified | — |
| Create from scratch / templates / QR | P24 | reportlab (BSD), fpdf2 (LGPL-3.0), pdfme (MIT) | — |

### Inferences
- A permissive "core" (qpdf/pikepdf, pdfcpu, PDFium via pypdfium2, pdf.js, PDFBox, pyHanko, OCRmyPDF/Tesseract, veraPDF-MPL, LibreOffice, WeasyPrint, Camelot) can cover about 85–90% of the inventory without AGPL.
- AGPL engines (PyMuPDF, Ghostscript, cpdf) mainly buy three things: better lossy compression, PDF/A-via-pdfwrite, and convenient redaction, DOCX and Markdown. If the app is not itself AGPL, these are the decisions with licensing weight.
- Features where every OSS option is "best-effort" should be labelled as such in the UI, with preview and compare-before-save:
  - PDF→Word/PowerPoint
  - Existing-text editing
  - Find & replace
  - Auto form detection
  - XFA
- "Fill forms", "Create forms" and "Edit text" are the top three community requests in both Stirling-PDF and BentoPDF trackers (see Q3). They deserve early investment despite their difficulty.

### Gaps
- Not verified in this session (believed present in project docs): qpdf/pikepdf merge/split/overlay/flatten/object-stream compression; pypdf merge/outline/form-fill; PyMuPDF redaction (`apply_redactions`), encryption, incremental save and embedded files (the about-page table cells were blank); pdfplumber table capabilities; img2pdf lossless embedding; pdfcpu split-by-size and overlay; Calibre and Poppler licenses.
- No open-source PDF→PowerPoint converter of credible quality was found.
- No open-source virtual-printer, auto-form-detection or e-invoice (ZUGFeRD/Factur-X) library was researched.

## Q3. Which features are most used or most demanded?

### Takeaway
The consistent top tier across vendor data, keyword volume and user requests is:
- Compress
- Merge
- PDF→Word
- e-Sign
- Edit
- Split
- Image↔PDF

On open-source trackers the most-requested capabilities are fillable forms (create and fill) and true text editing, followed by mobile/desktop packaging, translation and PDF→Markdown.

### Cited Findings
- **Smallpdf (vendor-reported):**
  - "Top-used features include compression (34%), e-sign (19%), and PDF to Word conversion (16%)" — [Smallpdf PDF statistics](https://smallpdf.com/pdf-statistics). The page is titled "PDF Statistics & Usage in 2025"; the method is not stated.
  - The same page cites 1.7 billion lifetime users and 40M+ monthly users — [Smallpdf PDF statistics](https://smallpdf.com/pdf-statistics). G2's listing says "over 500 million users" — [G2](https://www.g2.com/products/smallpdf). The two vendor figures are inconsistent.
  - Smallpdf's home page highlights six "most popular tools": PDF to Word, Merge PDF, JPG to PDF, eSign PDF, Edit PDF, Compress PDF — [TechRadar](https://www.techradar.com/reviews/smallpdf). The current tools page's top navigation features Compress, Convert, Merge, Edit, Sign and AI PDF — [Smallpdf tools](https://smallpdf.com/pdf-tools).
- **Search volume (Ahrefs estimates):**
  - "pdf to word" ≈ 4.0M searches/month — [Ahrefs: pdf.io](https://ahrefs.com/websites/pdf.io) (undated)
  - "merge pdf" ≈ 1.7M/month and "compress pdf" ≈ 1.6M/month — [Ahrefs: pdf24.org](https://ahrefs.com/websites/pdf24.org) (June 2025 snapshot)
  - Region and date basis are unclear; treat as indicative.
- **PDF24:** the "Frequently used" block shows Merge, Split, Compress, Edit, Sign, Create PDF, PDF Converter, Images to PDF, PDF to Images — [PDF24 all tools](https://tools.pdf24.org/en/all-tools). This may be a default list rather than measured usage.
- **iLovePDF scale (16 Oct 2026):** 860 million unique visitors a year, "20 million+ users every day", among the top 25 most-visited sites, 26 languages. No tool-level breakdown is published — [iLovePDF 15 years](https://www.ilovepdf.com/blog/ilovepdf-15-years-anniversary-milestones).
- **Review-site signals:**
  - 74% of iLovePDF reviewers on GetApp cite PDF editing as a use case — [GetApp](https://www.getapp.com/collaboration-software/a/ilovepdf/reviews/)
  - Capterra reports 96% positive reviews (of 207) for iLovePDF's merge — [Capterra](https://www.capterra.com/p/173963/iLovePDF/)
  - These are small, self-selected samples.
- **Stirling-PDF GitHub issues by 👍 reactions (all states, as of 2026-12-12)** — [GitHub search](https://github.com/Stirling-Tools/Stirling-PDF/issues?q=is%3Aissue+sort%3Areactions-%2B1-desc):

| Rank | Issue | 👍 | State |
|---|---|---|---|
| 1 | [#320](https://github.com/Stirling-Tools/Stirling-PDF/issues/320) Add form entries to PDF | 57 | closed |
| 2 | [#1141](https://github.com/Stirling-Tools/Stirling-PDF/issues/1141) Edit PDF text directly | 46 | closed |
| 3 | [#2974](https://github.com/Stirling-Tools/Stirling-PDF/issues/2974) Option to disable "Upgrade to Pro" | 32 | closed |
| 4 | [#2157](https://github.com/Stirling-Tools/Stirling-PDF/issues/2157) Add fillable form fields | 28 | closed |
| 5 | [#3283](https://github.com/Stirling-Tools/Stirling-PDF/issues/3283) Tracking pixel sends data even when users opt out | 21 | closed |
| 6 | [#153](https://github.com/Stirling-Tools/Stirling-PDF/issues/153) Flatpak version | 21 | closed |
| 7 | [#5520](https://github.com/Stirling-Tools/Stirling-PDF/issues/5520) Remember last page read | 16 | open |
| 8 | [#258](https://github.com/Stirling-Tools/Stirling-PDF/issues/258) Edit PDF (add text / color box) | 12 | closed |
| 9 | [#1568](https://github.com/Stirling-Tools/Stirling-PDF/issues/1568) PDF to Markdown API | 12 | closed |
| 10 | [#2192](https://github.com/Stirling-Tools/Stirling-PDF/issues/2192) PDF translating | 12 | open |
| 11 | [#265](https://github.com/Stirling-Tools/Stirling-PDF/issues/265) Type into fillable PDF | 11 | closed |
| 12 | [#5354](https://github.com/Stirling-Tools/Stirling-PDF/issues/5354) Android/iOS apps | 11 | closed |
| — | Others | — | — |

  The remaining requests:
  - [#2305](https://github.com/Stirling-Tools/Stirling-PDF/issues/2305) Edit text, 10
  - [#1804](https://github.com/Stirling-Tools/Stirling-PDF/issues/1804) Bookmarks on merge, 9
  - [#6140](https://github.com/Stirling-Tools/Stirling-PDF/issues/6140) Side-by-side PDFs, 9, open
  - [#503](https://github.com/Stirling-Tools/Stirling-PDF/issues/503) EML/MSG to PDF, 8
  - [#151](https://github.com/Stirling-Tools/Stirling-PDF/issues/151) Save signature images, 8
  - [#5257](https://github.com/Stirling-Tools/Stirling-PDF/issues/5257) Easier text insertion, 8, open
  - [#678](https://github.com/Stirling-Tools/Stirling-PDF/issues/678) Auto-print from monitored folder, 8, open
  - [#5511](https://github.com/Stirling-Tools/Stirling-PDF/issues/5511) Portable version, 7, open
  - [#3569](https://github.com/Stirling-Tools/Stirling-PDF/issues/3569) Fill forms, 7
  - [#397](https://github.com/Stirling-Tools/Stirling-PDF/issues/397) Multi-page layout, 6
  - [#3060](https://github.com/Stirling-Tools/Stirling-PDF/issues/3060) Measure, 6
  - [#6216](https://github.com/Stirling-Tools/Stirling-PDF/issues/6216) Crop specific pages, 6
  - [#3379](https://github.com/Stirling-Tools/Stirling-PDF/issues/3379) MCP support, 6
  - [#3687](https://github.com/Stirling-Tools/Stirling-PDF/issues/3687) Chocolatey package, 6
- **Stirling-PDF most-discussed issues (by comment count):**
  - [#2487](https://github.com/Stirling-Tools/Stirling-PDF/issues/2487) "Installation freezes Windows 10" (104 comments)
  - [#5603](https://github.com/Stirling-Tools/Stirling-PDF/issues/5603) "Session Expires after awhile on Windows App" (64)
  - [#5083](https://github.com/Stirling-Tools/Stirling-PDF/issues/5083) Windows App login failure (43)
  - [#3261](https://github.com/Stirling-Tools/Stirling-PDF/issues/3261) EPUB→PDF request (35)
  - [#3030](https://github.com/Stirling-Tools/Stirling-PDF/issues/3030) LibreOffice/unoconvert crash (34)
  - [#5389](https://github.com/Stirling-Tools/Stirling-PDF/issues/5389) "OCR not possible" (30)
  - [#3117](https://github.com/Stirling-Tools/Stirling-PDF/issues/3117) "Compress PDF doesnt work" (29)
- **BentoPDF issues by 👍** — [GitHub](https://github.com/alam00000/bentopdf/issues):
  - [#399](https://github.com/alam00000/bentopdf/issues/399) "urgent security notice" (33)
  - [#329](https://github.com/alam00000/bentopdf/issues/329) remove branding banner (17)
  - [#153](https://github.com/alam00000/bentopdf/issues/153) "Desktop App" request (14, open)
  - [#144](https://github.com/alam00000/bentopdf/issues/144) "Edit existing text in PDFs" (10)
  - [#70](https://github.com/alam00000/bentopdf/issues/70) login/OIDC (8)

### Inferences
- **Proposed demand tiers (synthesis):**
  - Tier 1, must be excellent and fast: Compress, Merge, Split, PDF→Word, Image↔PDF, Sign (visual), Edit/add text, Fill forms.
  - Tier 2: OCR, organize/rotate/delete/extract pages, Protect/Unlock, Office→PDF, PDF→Excel/PPT/JPG, watermark, page numbers, crop, form creation.
  - Tier 3, professional differentiators: compare, true redaction, PDF/A conversion and validation, repair, metadata, bookmarks/TOC, Bates, attachments, certificate signatures, batch pipelines and watch folders.
  - Emerging: AI summarize/translate, PDF→Markdown.
- Requests for a Windows desktop app are a signal: Stirling's portable version, Chocolatey package and Windows-app issues, and BentoPDF's "Desktop App" request. Windows install and login reliability problems dominated Stirling's most-commented issues, which suggests a lightweight, login-free, portable/MSI Windows app fills a gap.
- Privacy and trust items rank high even in OSS: a telemetry complaint (#3283, 21 👍) and "disable Upgrade to Pro" (#2974, 32 👍). An offline app with no telemetry by default and no upsell nags is a differentiator.

### Gaps
- No independent, audited per-tool usage shares were found for iLovePDF, PDF24 or Smallpdf; the Smallpdf percentages are self-reported.
- Similarweb top-page data and Google Trends could not be accessed.
- Ahrefs volumes are undated or from June 2025 and of unclear region.
- No Statista data was found.

## Q4. Which reliability and trust features do professional tools include?

### Takeaway
Professional editors add verification layers: preflight with profiles and fixups, PDF/A and PDF/X/UA validation, space audits before compression, sanitize-plus-redact, signature validation, and incremental saving to protect signatures.

Web tools mainly compete on retention promises: deletion after 1–2 hours, plus ISO 27001. Offline desktop processing removes upload risk entirely, and PDF24 Creator, Sejda Desktop and iLovePDF Desktop all market it as a privacy feature.

Engine-level traps a trustworthy app must surface:
- Ghostscript rewrites drop links, form widgets and structure.
- Non-incremental saves invalidate signatures.
- Visual-only "signatures" (e.g., pdf.js/Firefox) are not legally binding.

### Cited Findings
- **Preflight:**
  - Acrobat Pro offers preflight profiles, reports and libraries for print production — [Adobe compare plans (AU)](https://www.adobe.com/au/acrobat/pricing/compare-plans.html) (via search summary)
  - Foxit's Preflight dialog has Profiles, Results and Standards tabs; profiles contain checks and/or fixups; "Analyze" runs the inspection "without fixing errors" — [Foxit Preflight](https://www.foxit.com/resource-hub/user-guide/foxit-pdf-editor-for-windows/the-preflight-dialog-box/)
- **Standards validation:**
  - Acrobat Pro converts and validates PDF/A and PDF/X — [Adobe business tiers](https://www.adobe.com/dc-shared/fragments/merch/acrobat/pricing/business-pill-tabs) (via search summary)
  - PDFsam Visual "Validate PDF/A" — [pdfsam.org](https://pdfsam.org/)
  - PDF24 "Check PDF/A" and "Validate e-invoice" — [PDF24](https://tools.pdf24.org/en/all-tools)
  - iLovePDF Desktop markets PDF/A ("Validate PDF/A" heading) — [iLovePDF Desktop](https://www.ilovepdf.com/desktop)
  - Open-source reference: veraPDF, "Industry Supported PDF/A and PDF/UA Validation", dual GPLv3+/MPLv2+, v1.30.4 (2026-11-10) — [veraPDF](https://github.com/veraPDF/veraPDF-library)
  - PDFBox Preflight validates only PDF/A-1b — [PDFBox](https://pdfbox.apache.org/)
- **Repair:**
  - Offered by PDF24, iLovePDF, Stirling-PDF, BentoPDF and Sejda's site menu (see Q1)
  - pikepdf/qpdf "silently fixes many types of PDF damage on open" — [pikepdf](https://github.com/pikepdf/pikepdf)
- **Compression transparency:**
  - Acrobat's "Audit space usage" lists each element's size in bytes and as a share of the file, recommended before optimizing — [Adobe audit space](https://helpx.adobe.com/acrobat/desktop/create-documents/optimize-pdfs/audit-space.html)
  - Ghostscript warns its presets "involve altering the input… may result in a PDF of poorer quality"
  - pdfwrite creates a new file whose "insides… are not the same as the original": "comments are not preserved", Link and Widget annotations are not preserved, and structure pdfmarks are ignored. For preserving content it suggests "a different tool" such as MuPDF — [Ghostscript docs](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)
- **Sanitize and redact:**
  - Acrobat's Sanitize removes hidden metadata, comments, hidden layers and more. Adobe advises making a copy first and saving to make removal permanent — [Adobe sanitize](https://helpx.adobe.com/acrobat/desktop/protect-documents/redact-pdfs/sanitize.html)
  - The Redact tool "can permanently remove text and images" — [Adobe AU blog](https://www.adobe.com/au/acrobat/roc/blog/remove-sensitive-content-and-information-by-sanitising-and-redacting.html)
  - Sanitizing can inflate size: a forum user reported 13 MB → 53 MB — [Adobe community](https://community.adobe.com/t5/acrobat-discussions/why-does-remove-hidden-information-and-sanitize-document-cause-file-size-to-increase-2-10x/td-p/8760689)
  - Adobe's KB workaround ("Do not remove overlapping content") may leave hidden information — [Adobe KB](https://helpx.adobe.com/acrobat/kb/prevent-file-size-increase-after-sanitizing-pdf.html)
  - Foxit adds AI "Smart Redact" PII detection in Editor+ — [Foxit](https://www.foxit.com/pdf-editor/)
  - PDF-XChange lists redaction code sets, blur/pixelate and document sanitizing — [PDF-XChange](https://www.pdf-xchange.com/product/pdf-xchange-editor)
- **Signed and encrypted PDFs:**
  - Non-incremental saving "potentially modifies the original bytes of the PDF, which will invalidate the signatures" — [PDFNet group](https://groups.google.com/g/pdfnet-sdk/c/iRjSK4U8vaA)
  - Incremental updates allow adding signatures without invalidating earlier ones, but adding new fields after signing can invalidate them — [MESCIUS docs](https://developer.mescius.com/document-solutions/dot-net-pdf-api/docs/online/Features/IncrementalUpdate)
  - pdf.js form save invalidated a signature that Acrobat preserved — [pdf.js #14816](https://www.github.com/mozilla/pdf.js/issues/14816)
  - PDFBox: adding a field during `saveIncremental` invalidated prior signatures — [PDFBOX-5585](https://issues.apache.org/jira/browse/PDFBOX-5585)
  - pyHanko performs "all modifications… using incremental updates" and offers difference analysis on post-signing updates — [pyHanko](https://github.com/MatthiasValvekens/pyHanko)
  - pdfcpu can "validate signature integrity, report signature evidence, and remove signatures" — [pdfcpu](https://github.com/pdfcpu/pdfcpu)
  - Firefox/pdf.js signatures "are not legally binding e-signatures"; they are annotations — [Mozilla support](https://support.mozilla.org/kb/view-pdf-files-firefox-or-choose-another-viewer)
- **Accessibility:**
  - PDF-XChange has an accessibility checker, reading order, alt text and Tags pane — [PDF-XChange](https://www.pdf-xchange.com/product/pdf-xchange-editor)
  - Stirling-PDF has "Check PDF accessibility" — [Stirling docs](https://docs.stirlingpdf.com/Tools/)
  - Acrobat validates against accessibility standards — [ADA NV](https://www.ada.nv.gov/siteassets/adanew.nv.gov/content/home/features/Adobe_Acrobat_Differences.pdf)
  - LibreOffice can export PDF/UA (ISO 14289), which auto-enables tagged PDF — [LibreOffice help](https://help.libreoffice.org/latest/en-US/text/shared/01/ref_pdf_export_general.html)
- **OCR integrity:**
  - OCRmyPDF inserts OCR "as a 'lossless' operation without disrupting any other content"
  - It "validates input and output files" and produces PDF/A by default — [OCRmyPDF](https://github.com/ocrmypdf/OCRmyPDF)
- **Web-tool retention and privacy:**

| Service | Stated retention | Notes | Sources |
|---|---|---|---|
| iLovePDF | Uploads auto-deleted after 2 hours | ISO 27001 badge on home page | [iLovePDF blog footer](https://www.ilovepdf.com/blog/ilovepdf-15-years-anniversary-milestones), [iLovePDF](https://www.ilovepdf.com/) |
| Smallpdf | Free-tool files deleted after 1 hour; eSign files kept 14 days | A signing post says 2 hours (inconsistent); TLS; ISO 27001, GDPR/CCPA claims | [Smallpdf is-safe](https://smallpdf.com/blog/is-smallpdf-safe), [Smallpdf signing](https://smallpdf.com/blog/how-long-does-smallpdf-store-my-pdf-after-signing) |
| PDF24 web | Auto-deleted after 1 hour; manual immediate deletion possible | — | [PDF24 FAQ](https://tools.pdf24.org/en/faq), [PDF24 help](https://help.pdf24.org/en/questions/question/how-long-uploaded-files-stay-your-server/) |
| Sejda web | Policy: files "permanently deleted after upload or processing", no backups; share links deleted after 7 days | Third parties cite a 2-hour window | [Sejda privacy](https://uploads.sejda.com/privacy), [DEV review](https://dev.to/privyfiles/we-reviewed-10-pdf-tools-heres-what-happens-to-your-files-3nb3) |

- **Offline/local processing as a marketed trust feature:**
  - PDF24 Creator: "Files remain locally on your PC" — [PDF24 Creator](https://tools.pdf24.org/en/creator)
  - Sejda Desktop processes locally — [Sejda Desktop](https://www.sejda.com/desktop)
  - iLovePDF Desktop processes "locally on your computer" — [iLovePDF Desktop](https://www.ilovepdf.com/desktop)
  - BentoPDF: "Your files are never uploaded", but it loads WASM engines from jsDelivr by default, and air-gapped setups need configuration — [BentoPDF](https://github.com/alam00000/bentopdf)
  - Stirling Desktop: some tools need the cloud or a server — [Stirling Desktop](https://docs.stirlingpdf.com/Desktop/); air-gapped deployment is Enterprise-only — [Stirling pricing](https://stirling.com/pricing)
- **AI features usually break the offline guarantee:**
  - PDFgear AI sends content to an external AI service — [Neowin](https://www.neowin.net/software/pdfgear/)
  - The PDF-XChange AI Assistant requires the user's own OpenAI, Anthropic or Google key — [PDF-XChange](https://www.pdf-xchange.com/product/pdf-xchange-editor)
- **Vendor compliance claims:** Foxit cites SOC 2 Type 2, HIPAA-ready, GDPR, Section 508/VPAT and 21 CFR Part 11 — [Foxit](https://www.foxit.com/pdf-editor/)

### Inferences
- Trust checklist for an offline Windows app, derived from the above:
  - Never write in place: output to a new file or folder by default, with a naming pattern.
  - Before/after size and visual preview for compression, plus a warning when the engine rewrites the file (Ghostscript) and may drop links, forms, tags or signatures.
  - Detect signed PDFs on open and warn that edits invalidate signatures. Use incremental saves when only adding signatures or annotations (pyHanko does this; PyMuPDF incremental save is unverified).
  - Redaction = remove content (not overlay), followed by sanitize and a verification pass that re-extracts text from redacted areas.
  - veraPDF validation report after PDF/A conversion.
  - Per-job log and report for batches, including failures, skipped encrypted files and output paths.
  - No telemetry by default, no runtime CDN or network calls (all engines bundled), and a clear "nothing leaves this PC" statement.
  - Repair-on-open via qpdf with a notice when the file was repaired.
- Rendering-based features (deskew, blank-page detection, compare) need deterministic, versioned engines to make results reproducible. Pin engine versions inside the installer.

### Gaps
- No source evidence was gathered for:
  - Undo/history implementations
  - "Never overwrite originals" defaults in PDFsam, PDF24 or Stirling
  - Before/after size display in iLovePDF, Smallpdf or PDF24 compressors
  - Batch log/report formats in Acrobat Action Wizard or PDF-XChange
- Acrobat's preflight, PDF/A/X and Bates details come from search summaries of Adobe pages; helpx returned 403 to direct fetches.
- The Sejda 2-hour figure is from third parties and tool pages, not the policy text.
- No independent audits of any vendor's deletion claims were found.

## Q5. Which open-source library or engine can implement each feature, under what license, and with what quality limits?

### Takeaway
A permissive stack covers almost everything:
- Structure: qpdf/pikepdf, pdfcpu, PDFBox
- Rendering and text: PDFium via pypdfium2, pdf.js
- OCR: OCRmyPDF + Tesseract
- Validation: veraPDF
- Signatures: pyHanko
- Office: LibreOffice
- HTML: WeasyPrint
- Tables: Camelot / pdfplumber

AGPL engines carry the remaining heavy lifting: PyMuPDF/MuPDF, Ghostscript, cpdf, mupdf.js and BentoPDF itself. Biggest quality gaps:
- PDF→Word: pdf2docx is now unmaintained.
- PDF→PowerPoint: no credible OSS option.
- In-place text editing.

### Cited Findings

#### Core library table (versions and licenses checked on GitHub/PyPI/npm, 2026-12-12)
| Engine | Latest version (date) | License | Feature coverage (sourced) | Limits / notes | Source |
|---|---|---|---|---|---|
| qpdf (C++) | v12.4.3 (2026-12-05) | Apache-2.0 | Engine under pikepdf: repair, linearize, encryption, Job JSON API | Not checked this session: no incremental-save support | [GitHub](https://github.com/qpdf/qpdf) |
| pikepdf (Python) | 10.18.4 (2026-12-05) | MPL-2.0 | Repair on open; XMP + DocInfo metadata; AES-256/AES-128/RC4 encryption; linearize; qpdf Job API | "Digital signature-based encryption is not currently supported" | [GitHub](https://github.com/pikepdf/pikepdf), [PyPI](https://pypi.org/project/pikepdf/) |
| pypdf (pure Python) | 7.3.1 (2026-12-08) | BSD-3-Clause | Not checked this session | — | [PyPI](https://pypi.org/project/pypdf/) |
| PyMuPDF / MuPDF | 2.2 (2026-11-25) | AGPL-3.0 or Artifex commercial | Opens PDF/XPS/EPUB/MOBI/FB2/CBZ/SVG/TXT/MD/images; rendering; text/Markdown/table/vector extraction; text insertion; Tesseract OCR API; full annotations; form create/read/update; outputs PDF/MD/JSON/TXT/SVG/images | Office inputs are converted to HTML, so "the original page separation has gone"; faithful Office layout requires the commercial PyMuPDF Office. Vendor benchmark: copying 7,031 pages took 3.05 s vs pikepdf 33.57 s. | [PyMuPDF about](https://pymupdf.readthedocs.io/en/latest/about.html), [PyPI](https://pypi.org/project/pymupdf/) |
| pymupdf4llm | 2.2 | AGPL-3.0 | PDF→Markdown for LLMs | — | [GitHub](https://github.com/pymupdf/pymupdf4llm) |
| pypdfium2 (PDFium) | 5.15.2 (2026-11-09) | BSD-3-Clause / Apache-2.0 (+ dependency licenses) | Rendering and text (Chrome's PDF engine) | Capability details not checked this session | [PyPI](https://pypi.org/project/pypdfium2/) |
| Ghostscript | 10.07.1 (2026-05-19, security maintenance); 10.06.0 (2025-09) | AGPL or commercial | Compression presets; PDF/A-1b/2b/3b only; PDF/X (1/3; 4 inconsistently documented); grayscale; PS→PDF | Rewrites the file, drops comments/links/widgets/structure; recurring CVEs (e.g., pdfwrite font overflow) | [GS docs](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html), [GS 10.07.1 News](https://ghostscript.readthedocs.io/en/gs10.07.1/News.html), [GS releases](https://ghostscript.com/releases) |
| LibreOffice (headless) | 26.8 (2026-08-26) | GitHub mirror reports GPL-3.0; project licensing not verified this session | Office/ODF→PDF; PDF/UA, tagged and hybrid PDF; PDF forms; JPEG/lossless compression; watermark | Run as a separate process; PDF import (via Draw) is not true editing | [Phoronix](https://www.phoronix.com/news/LibreOffice-26.8), [LO PDF export help](https://help.libreoffice.org/latest/en-US/text/shared/01/ref_pdf_export_general.html), [GitHub mirror](https://github.com/LibreOffice/core) |
| unoserver | 3.7 (2026-06-10) | MIT | Persistent LibreOffice conversion server | — | [PyPI](https://pypi.org/project/unoserver/) |
| pdf2docx | 0.5.13 (2026-05-01) | MIT (relicensed) | PDF→DOCX; table extraction | "no longer actively maintained by Artifex"; community PRs only | [GitHub](https://github.com/ArtifexSoftware/pdf2docx) |
| OCRmyPDF | 17.15.1 (2026-12-06) | MPL-2.0 | Searchable PDF/A by default; lossless OCR insertion; image optimization; deskew/clean; `--rotate-pages`; validates I/O; multi-language | Needs Tesseract and language packs | [GitHub](https://github.com/ocrmypdf/OCRmyPDF) |
| Tesseract | 5.5.5 (2026-11-26) | Apache-2.0 | OCR in >100 languages | — | [GitHub](https://github.com/tesseract-ocr/tesseract), [OCRmyPDF README](https://github.com/ocrmypdf/OCRmyPDF) |
| veraPDF | library v1.30.4 (2026-11-10) | GPLv3+ / MPLv2+ dual | PDF/A and PDF/UA validation | Validation, not conversion | [GitHub](https://github.com/veraPDF/veraPDF-library) |
| pyHanko (+certvalidator) | 0.38.2 (2026-11-19) / 0.33.1 | MIT | Signature fields; visible/invisible signing; PAdES B-B/B-T/B-LT/B-LTA; RFC 3161 TSA; PKCS#11; multiple signatures via incremental updates; validation incl. AdES and EU trusted lists; PDF 2.0 encryption incl. ISO/TS 32003/32004 | — | [GitHub](https://github.com/MatthiasValvekens/pyHanko), [PyPI](https://pypi.org/project/pyhanko/) |
| Camelot | 2.2.0 (2026-11-21) | MIT | Five parsers: lattice, stream, network, hybrid, ML (Table Transformer); `[ocr]` extra for scanned PDFs | Built-in parsers need a text-based PDF | [GitHub](https://github.com/camelot-dev/camelot) |
| pdfplumber | 0.11.11 (2026-11-21) | MIT | Not checked this session | — | [GitHub](https://github.com/jsvine/pdfplumber) |
| tabula-java / tabula-py | 2.11.0 (py) | MIT | Table extraction | Java last pushed 2025-03-19 | [GitHub](https://github.com/tabulapdf/tabula-java), [PyPI](https://pypi.org/project/tabula-py/) |
| img2pdf | 0.6.3 (2025-11-05) | LGPL-3.0 | Image→PDF (lossless claim not checked this session) | — | [PyPI](https://pypi.org/project/img2pdf/) |
| pdf.js | v6.5.438 (2026-11-01) | Apache-2.0 | Viewer + editor: text, highlight, draw, image, signature, comment | Cannot change existing words; form save can break signatures | [GitHub](https://github.com/mozilla/pdf.js), [Mozilla support](https://support.mozilla.org/kb/view-pdf-files-firefox-or-choose-another-viewer), [#14816](https://www.github.com/mozilla/pdf.js/issues/14816) |
| pdfcpu (Go CLI/lib) | v0.16.4 (2026-10-27) | Apache-2.0 | Validate, optimize, split, trim, merge; images/fonts/metadata; encrypt/decrypt/permissions; resize/rotate; stamps/watermarks; signature integrity/removal; attachments/portfolio; bookmarks, booklet, nup/ndown, poster, cut, form, viewerpref, zoom, certificates | No OCR, no rendering | [GitHub](https://github.com/pdfcpu/pdfcpu) |
| Apache PDFBox (Java) | 3.0.8 (2026-07-11); 2.0.37 (2026-07-15) | Apache-2.0 | Text extraction, split/merge, forms, signing, printing, creation, render to image, Preflight (PDF/A-1b) | Incremental-save signature bug reported ([PDFBOX-5585](https://issues.apache.org/jira/browse/PDFBOX-5585)) | [PDFBox](https://pdfbox.apache.org/) |
| cpdf / coherentpdf | npm 2.5.5 | AGPL-3.0-or-later | Merge, split by bookmarks, TOC, JSON, attachments (per BentoPDF) | — | [npm](https://www.npmjs.com/package/coherentpdf), [GitHub](https://github.com/coherentgraphics/cpdf-binaries), [BentoPDF](https://github.com/alam00000/bentopdf) |
| mupdf.js / ghostscript-wasm | 1.28.6 / 0.0.2 | AGPL | WASM builds | — | [npm mupdf](https://www.npmjs.com/package/mupdf), [npm ghostscript-wasm](https://www.npmjs.com/package/@jspawn/ghostscript-wasm) |
| qpdf-wasm | 0.3.1 | ISC (wrapper; qpdf Apache-2.0) | qpdf in WASM | — | [npm](https://www.npmjs.com/package/@neslinesli93/qpdf-wasm) |
| pdf-lib / @cantoo/pdf-lib | 1.17.1 / 2.11.1 | MIT | JS create/modify PDFs | Upstream last pushed 2024-07-17; the Cantoo fork is maintained | [GitHub](https://github.com/Hopding/pdf-lib), [npm](https://www.npmjs.com/package/@cantoo/pdf-lib) |
| EmbedPDF (PDFium WASM) | 2.15.1 | MIT on npm | JS viewer and engine | — | [npm](https://www.npmjs.com/package/@embedpdf/pdfium) |
| tesseract.js | 7.0.0 | Apache-2.0 | OCR in JS/WASM | — | [npm](https://www.npmjs.com/package/tesseract.js) |
| diff-pdf | — | GPL-2.0 | Visual compare (CLI exit code, `--output-diff` highlighted PDF, GUI) | Windows binaries available | [GitHub](https://github.com/vslavik/diff-pdf) |
| PDF4QT (C++/Qt) | — | MIT (since 2025-04-27) | Encryption, color management, OCG, signature validation, annotations, form filling, editing, attachments, optimization, CLI, structure inspector, compare, static XFA (read-only), digital signing, public-key encryption, Tesseract OCR, TTS | Windows/Linux; ships an MSI via WiX | [GitHub](https://github.com/JakubMelka/PDF4QT) |
| docling | 2.158.0 (2026-12-10) | MIT | Document→Markdown/JSON for AI | — | [GitHub](https://github.com/docling-project/docling) |
| marker | 2.2.1 (2026-11-27) | Code Apache-2.0; weights "modified AI Pubs Open Rail-M" | PDF→Markdown/JSON; tables, forms, equations; CPU `fast` mode 23.6 pg/s (vendor benchmark) | Weights free only for research, personal use and startups under $5M funding/revenue | [GitHub](https://github.com/datalab-to/marker) |
| MinerU | 4.4.4 (2026-12-11) | LicenseRef-MinerU-Open-Source-License (custom) | PDF/scans/Office/EPUB/OFD→Markdown/JSON; OCR; tables; formulas | Non-standard license; review before bundling | [PyPI](https://pypi.org/project/mineru/), [GitHub](https://github.com/opendatalab/MinerU) |
| markitdown | 0.1.10 (2026-12-03) | MIT | Files/Office→Markdown | — | [GitHub](https://github.com/microsoft/markitdown) |
| OpenDataLoader PDF | 2.6.0 (2026-12-10) | Apache-2.0 | PDF parser for AI-ready data | — | [GitHub](https://github.com/opendataloader-project/opendataloader-pdf) |
| pdfminer.six | 20260107 | MIT | Text extraction | — | [PyPI](https://pypi.org/project/pdfminer.six/) |
| pdf2image | 1.17.1 | MIT | Poppler wrapper for rendering | Poppler license not verified | [PyPI](https://pypi.org/project/pdf2image/) |
| WeasyPrint | 70.0 (2026-09-08) | BSD | HTML/CSS→PDF (bundled by Stirling) | — | [PyPI](https://pypi.org/project/weasyprint/), [Stirling Docker](https://docs.stirlingpdf.com/Server/Install/Docker/) |
| reportlab / fpdf2 / borb | 5.1.3 / 2.9.0 / 3.0.9 | BSD / LGPL-3.0 / AGPL-3.0+ | PDF generation (overlays, page numbers, Bates stamps) | — | [reportlab](https://pypi.org/project/reportlab/), [fpdf2](https://pypi.org/project/fpdf2/), [borb](https://pypi.org/project/borb/) |
| endesive / DSS / open-pdf-sign / jsignpdf | 3.0.4 / — / — / — | MIT / LGPL-2.1 / Apache-2.0 / not detected | Signing: DSS creates, extends and validates AdES; open-pdf-sign is a CLI; jsignpdf is a JavaFX desktop signer | — | [endesive](https://pypi.org/project/endesive/), [DSS](https://github.com/esig/dss), [open-pdf-sign](https://github.com/open-pdf-sign/open-pdf-sign), [jsignpdf](https://github.com/intoolswetrust/jsignpdf) |
| PaddleOCR / RapidOCR / EasyOCR / Surya | 3.8.0 / 3.10.1 / 1.7.2 (2024-09) / 0.24.1 | Apache-2.0 (all, per PyPI) | Alternative OCR; Surya: "OCR, layout analysis, reading order, table recognition in 90+ languages" | EasyOCR is stale | [PaddleOCR](https://pypi.org/project/paddleocr/), [RapidOCR](https://pypi.org/project/rapidocr/), [EasyOCR](https://pypi.org/project/easyocr/), [Surya](https://github.com/datalab-to/surya) |
| deskew / pdfCropMargins / pdf.tocgen / pdfly / pdf-diff | 1.6.1 / 2.2.1 / 1.3.4 (2023) / 0.7.1 / 0.9.3 | MIT / GPL / GPL-3.0+ / BSD-3 / CC0 | Deskew; auto-crop margins; TOC from headings; CLI utilities; text diff | — | [deskew](https://pypi.org/project/deskew/), [pdfCropMargins](https://pypi.org/project/pdfCropMargins/), [pdf.tocgen](https://github.com/Krasjet/pdf.tocgen), [pdfly](https://pypi.org/project/pdfly/), [pdf-diff](https://pypi.org/project/pdf-diff/) |
| PDFMathTranslate / pdf2zh / BabelDOC | 1.9.11 / 0.8.2 | AGPL-3.0 | Layout-preserving translation (needs an LLM or translation backend) | — | [GitHub](https://github.com/PDFMathTranslate/PDFMathTranslate), [BabelDOC](https://pypi.org/project/babeldoc/) |
| unpaper / jbig2enc | — | Not detected by GitHub | Scan cleanup / JBIG2 compression (used around OCR pipelines) | unpaper last pushed 2024-07-11 | [unpaper](https://github.com/unpaper/unpaper), [jbig2enc](https://github.com/agl/jbig2enc) |

#### Reference implementations: who uses which engine
- Stirling-PDF bundles LibreOffice, Tesseract, OCRmyPDF, WeasyPrint, Calibre, Ghostscript, QPDF and ImageMagick — [Stirling Docker docs](https://docs.stirlingpdf.com/Server/Install/Docker/)
- BentoPDF delegates to PyMuPDF, Ghostscript and CPDF (all AGPL), with OpenCV for deskew — [BentoPDF README](https://github.com/alam00000/bentopdf)
- PDF4QT uses Qt (LGPL), OpenSSL (Apache-2.0), FreeType, OpenJPEG and Tesseract/Leptonica (optional) — [PDF4QT](https://github.com/JakubMelka/PDF4QT)

#### Quality limitations noted by sources
- **PDF→Word:**
  - pdf2docx's maintainer (Artifex) has stopped development — [pdf2docx](https://github.com/ArtifexSoftware/pdf2docx)
  - PyMuPDF's own docs say saved output from Office-style conversions cannot be expected to be a "faithful representation of the original layout" without the commercial PyMuPDF Office — [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html)
  - Even commercial web tools get complaints about data loss and Arabic text — [TrustRadius](https://www.trustradius.com/products/smallpdf), [G2](https://www.g2.com/products/smallpdf)
- **Compression via Ghostscript** loses non-marking content, comments, links, widgets and structure, and presets degrade quality — [Ghostscript docs](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)
- **PDF/A via Ghostscript** is limited to PDF/A-1b, 2b and 3b. It needs `ColorConversionStrategy`, an ICC profile and `PDFA_def.ps` — [Ghostscript docs](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html)
- **Table extraction:** Camelot's heuristic parsers fail on image-only PDFs unless the ML+OCR extras are installed — [Camelot](https://github.com/camelot-dev/camelot)
- **ML Markdown converters:** marker's model weights are not free for larger commercial use — [marker](https://github.com/datalab-to/marker); MinerU uses a custom license — [PyPI](https://pypi.org/project/mineru/)
- **Ghostscript maintenance:** releases are frequently security-driven (10.07.1 "addresses a number of potential security issues"), so bundling it requires a patch cadence — [GS News](https://ghostscript.readthedocs.io/en/gs10.07.1/News.html)

### Inferences
- **Suggested default stack for a permissively licensed Windows app:**
  - qpdf/pikepdf: structure, repair, encryption, linearize, metadata
  - pdfcpu (single Go binary): imposition, N-up, booklet, poster, stamps, watermarks, attachments, bookmarks, form fill, signature-integrity checks
  - PDFium (pypdfium2) or pdf.js/EmbedPDF: rendering, thumbnails, viewer, annotation UI
  - OCRmyPDF + Tesseract: OCR
  - veraPDF: PDF/A and PDF/UA validation (MPL option)
  - pyHanko: signing and validation
  - LibreOffice + unoserver: Office→PDF
  - WeasyPrint: HTML/Markdown→PDF
  - Camelot/pdfplumber: tables
  - img2pdf: images
  - docling/markitdown/OpenDataLoader: PDF→Markdown
- **Optional AGPL add-on pack, separately downloadable and documented:**
  - Ghostscript: lossy compression, PDF/A, PDF/X, grayscale
  - PyMuPDF: high-quality redaction, PDF→DOCX/SVG, faster rendering and extraction
  - This keeps the core permissive and lets users opt in. Legal review is needed on whether calling AGPL binaries as separate processes creates obligations for the main app.
- **Python vs. single-binary trade-off on Windows:** most engines are Python wheels (pikepdf, pypdfium2, OCRmyPDF, pyHanko). A Python sidecar (embedded interpreter) plus native CLIs (qpdf, pdfcpu, Tesseract, LibreOffice, veraPDF/Java) is the pragmatic packaging. LibreOffice and veraPDF (Java) dominate installer size.
- **Where OSS falls short of professional tools:** PDF→PowerPoint, find & replace, editing existing text with reflow, automatic form-field detection, and measurement are app-level work rather than library calls.

### Gaps
- Not verified this session:
  - pypdf, pypdfium2, pdfplumber and img2pdf capability details
  - PyMuPDF redaction, encryption and incremental-save support (about-page cells blank)
  - qpdf flatten/overlay/object-stream flags
  - LibreOffice's PDF/A export versions (not on the fetched help page) and its authoritative license (the GitHub mirror reports GPL-3.0)
  - Calibre, Poppler, Pandoc and pngquant licenses
- OCRmyPDF's Windows prerequisites (whether Ghostscript is still required for PDF/A output in v17) were not checked. This matters for avoiding AGPL.
- No benchmark comparing PDF→DOCX fidelity across pdf2docx, LibreOffice and commercial engines was found.
- No .NET-native options were researched (e.g., PDFsharp, PdfPig, MuPDF.NET).
- The current release versions of PDFsam Basic, PDF Arranger and diff-pdf could not be retrieved (GitHub API rate limit).
