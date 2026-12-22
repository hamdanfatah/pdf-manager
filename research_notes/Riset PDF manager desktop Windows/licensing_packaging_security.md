# Licensing, Windows Packaging/Distribution, Security and Reliability Engineering for a Windows PDF Manager (state as of 12 Dec 2026)

_Scope: Windows 10/11 x64 desktop app, solo developer, three distribution scenarios (personal/internal, free open-source, closed-source/commercial). This is research, not legal advice. "Local inspection 2026-12-12" means this researcher downloaded the official artifact on 2026-12-12 into an isolated folder and inspected it without executing it (zip listing, `Get-AuthenticodeSignature`, string scan of PE import names, `winget search/show`, PyPI JSON API, GitHub release feeds). The coordinator separately checksum-verified the qpdf 12.4.3, Ghostscript 10.08.1 and Tesseract 5.5.3 downloads._

## Q1. What license applies to each candidate component, and what versions are current?

### Takeaway
There are three groups. **Strong copyleft (AGPL-3.0)** covers Ghostscript, MuPDF/PyMuPDF, cpdf and archive-pdf-tools; the first three also sell commercial licenses. **GPL** covers pngquant/libimagequant (GPL-3.0+, commercial license available), unpaper (GPL-2.0-only) and veraPDF (GPL-3+ *or* MPL-2+). Everything else is **permissive or weak-copyleft**: qpdf, pikepdf (MPL-2.0), pypdf, OCRmyPDF (MPL-2.0), Tesseract, Leptonica, jbig2enc, PDFium/pypdfium2, pdf.js, pdfcpu, OpenJPEG, libjpeg-turbo/mozjpeg, jpegli, oxipng, Tauri, Electron, PySide6 (LGPL-3.0), LibreOffice (MPL-2.0) and pyHanko. One surprise: **archive-pdf-tools is AGPL-3.0**, not permissive.

### Cited Findings
**AGPL / commercial dual-licensed**
- **Ghostscript.** The ghostpdl repository LICENSE says the base/psi/lib/… directories "are part of GPL Ghostscript", and GitHub's license detector reports "NOASSERTION" — [ghostpdl LICENSE](https://github.com/ArtifexSoftware/ghostpdl/blob/master/LICENSE). Artifex says "Most of our products are dual-licensed under open source with the GNU AGPLv3 license... or with commercial license agreements" — [Artifex licensing](https://artifex.com/licensing). The FAQ adds that "Artifex is the exclusive licensing agent for Ghostscript" — [Ghostscript FAQ](https://ghostscript.com/faq). The latest release is **10.08.1 (GitHub release 2026-12-09)**, preceded by 10.08.1 RC1 (2026-12-04) and 10.08.0 — [ghostpdl-downloads releases](https://github.com/ArtifexSoftware/ghostpdl-downloads/releases).
- **MuPDF.** The COPYING file is GNU AGPL v3 — [mupdf COPYING](https://github.com/ArtifexSoftware/mupdf/blob/master/COPYING). The latest packaged Windows build is **1.28.5** (winget `ArtifexSoftware.mutool` 1.28.5, Scoop extras `mupdf` 1.28.5) — [Scoop Extras mupdf.json](https://github.com/ScoopInstaller/Extras/blob/master/bucket/mupdf.json). The mupdf.com/licensing URL returned 404 on 2026-12-12.
- **PyMuPDF.** "PyMuPDF and MuPDF are now available under both, open-source AGPL and commercial license agreements… Artifex [is] the exclusive commercial licensing agent for MuPDF." PyMuPDF and MuPDF major/minor versions always match — [PyMuPDF docs: About](https://pymupdf.readthedocs.io/en/latest/about.html). PyPI lists **PyMuPDF 2.2 (2026-11-25)** with the license "Dual Licensed - GNU AFFERO GPL 3.0 or Artifex Commercial License" and Python ≥3.11 — [PyPI PyMuPDF](https://pypi.org/project/PyMuPDF/). Local inspection 2026-12-12: the `pymupdf-2.2-cp311-abi3-win_amd64.whl` wheel (63 MB) contains `mupdfcpp64.dll` (26 MB) and `_mupdf.pyd` (13 MB), plus `GNU_AFFERO_GPL_3.0.txt`. MuPDF is therefore loaded in-process — [PyPI files](https://pypi.org/project/PyMuPDF/#files).
- **cpdf.** The cpdf-source LICENSE.md is GNU AGPL v3 — [cpdf-source LICENSE.md](https://github.com/johnwhitington/cpdf-source/blob/master/LICENSE.md). Coherent PDF offers "the AGPL, at no cost, or a commercial license". With a commercial license, "You are free of all restrictions of the AGPL… You keep your code private." No prices are published — [coherentpdf licensing](https://www.coherentpdf.com/licensing.html). The latest source release is Cpdf v2.9.4; winget has `CoherentGraphics.Cpdf` 2.9 — [cpdf-source releases](https://github.com/johnwhitington/cpdf-source/releases).
- **archive-pdf-tools (Internet Archive).** The LICENSE is the **GNU AFFERO GENERAL PUBLIC LICENSE v3** — [archive-pdf-tools LICENSE](https://github.com/internetarchive/archive-pdf-tools/blob/master/LICENSE). The PyPI license field is "AGPL-3.0". Version 1.5.7 (uploaded 2025-08-20) has win_amd64 wheels — [PyPI archive-pdf-tools](https://pypi.org/project/archive-pdf-tools/). There is no commercial option on record.

**GPL**
- **pngquant / libimagequant.** "…extensive changes and additions by Kornel Lesiński licensed under GPL v3 or later", with older parts under pngquant's original licenses — [pngquant COPYRIGHT](https://github.com/kornelski/pngquant/blob/main/COPYRIGHT), [libimagequant COPYRIGHT](https://github.com/ImageOptim/libimagequant/blob/main/COPYRIGHT). pngquant.org offers a "commercial license" and a "Binary for Windows" — [pngquant.org](https://pngquant.org/). Latest tags: pngquant 3.0.3 (2023) and libimagequant 4.4.1 (2025-07).
- **unpaper.** "The entire `unpaper` project is licensed under GNU GPL v2. Some of the individual files are licensed under the MIT or Apache 2.0 licenses" (SPDX GPL-2.0-only) — [unpaper README](https://github.com/unpaper/unpaper). The last release is 7.0.0, which is source-only.
- **veraPDF.** "The veraPDF PDF/A Validation Library is dual-licensed: GPLv3+, MPLv2+" — [veraPDF-library README](https://github.com/veraPDF/veraPDF-library).

**Weak copyleft (file-level)**
- **pikepdf.** MPL-2.0 (LICENSE.txt). **10.18.4 (2026-12-05)** has win_amd64/win_arm64 wheels that bundle qpdf — [pikepdf repo](https://github.com/pikepdf/pikepdf), [PyPI pikepdf](https://pypi.org/project/pikepdf/).
- **OCRmyPDF.** MPL-2.0. **17.15.1 (2026-12-06)**, pure-Python wheel, Python ≥3.11 — [OCRmyPDF LICENSE](https://github.com/ocrmypdf/OCRmyPDF/blob/main/LICENSE), [PyPI ocrmypdf](https://pypi.org/project/ocrmypdf/).
- **LibreOffice.** COPYING.MPL is Mozilla Public License 2.0 — [LibreOffice core COPYING.MPL](https://github.com/LibreOffice/core/blob/master/COPYING.MPL). winget has `TheDocumentFoundation.LibreOffice` 26.8.3.1 (local winget query 2026-12-12).
- **PySide6.** PyPI license is "LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only", version 6.12.1. By comparison, PyQt6 is GPL-3.0-only (or Riverbank commercial) — [PyPI PySide6](https://pypi.org/project/PySide6/), [PyPI PyQt6](https://pypi.org/project/PyQt6/).

**Permissive**
- **qpdf.** Apache-2.0: "qpdf is copyright (c) 2005-2021 Jay Berkenbilt, 2022-2026 Jay Berkenbilt and Manfred Holger. Licensed under the Apache License, Version 2.0". **12.4.3 (2026-12-05)** — [qpdf NOTICE.md](https://github.com/qpdf/qpdf/blob/main/NOTICE.md), [qpdf releases](https://github.com/qpdf/qpdf/releases).
- **pypdf.** BSD-3-Clause. **7.3.1 (2026-12-08)** — [PyPI pypdf](https://pypi.org/project/pypdf/), [pypdf LICENSE](https://github.com/py-pdf/pypdf/blob/main/LICENSE).
- **Tesseract.** Apache-2.0 — [tesseract LICENSE](https://github.com/tesseract-ocr/tesseract/blob/main/LICENSE). The upstream release feed shows 5.5.5, and the coordinator reports 5.5.5 released 2026-11-26.
- **Leptonica.** BSD-2-clause style ("Redistribution and use in source and binary forms…"). Version 1.87.0 — [leptonica-license.txt](https://github.com/DanBloomberg/leptonica/blob/master/leptonica-license.txt).
- **jbig2enc.** "Licensed under the Apache License, Version 2.0". COPYING also says "See also doc/PATENTS" — [jbig2enc COPYING](https://github.com/agl/jbig2enc/blob/master/COPYING).
- **PDFium.** BSD-style ("Copyright 2014 The PDFium Authors. Redistribution and use…") — [PDFium LICENSE](https://pdfium.googlesource.com/pdfium/+/refs/heads/main/LICENSE). pypdfium2's README notes that "PDFium's license as well as dependency licenses have to be shipped with binary distributions".
- **pypdfium2.** "Apache-2.0 / BSD-3-Clause". It calls itself "one of the rare Python libraries capable of PDF rendering while not being covered by strong-copyleft licenses" — [pypdfium2 README](https://github.com/pypdfium2-team/pypdfium2). **5.15.2 (2026-11-09)** has win_amd64/arm64 wheels — [PyPI pypdfium2](https://pypi.org/project/pypdfium2/). The build-script repository bblanchon/pdfium-binaries is MIT; its latest build is "PDFium 161.0.8206.0" — [pdfium-binaries](https://github.com/bblanchon/pdfium-binaries).
- **pdf.js.** Apache-2.0 — [pdf.js LICENSE](https://github.com/mozilla/pdf.js/blob/master/LICENSE).
- **pdfcpu.** Apache-2.0. v0.16.4 — [pdfcpu LICENSE.txt](https://github.com/pdfcpu/pdfcpu/blob/master/LICENSE.txt).
- **OpenJPEG.** "2-clauses BSD License". 2.5.4 — [openjpeg LICENSE](https://github.com/uclouvain/openjpeg/blob/master/LICENSE).
- **libjpeg-turbo and mozjpeg.** "covered by two compatible BSD-style open source licenses: The IJG (Independent JPEG Group) License…" plus Modified BSD; the LICENSE.md also lists zlib for parts. libjpeg-turbo is at 3.2.1 (2026-12-02). mozjpeg's last release is v4.1.5 (2023), so it is stale — [libjpeg-turbo LICENSE.md](https://github.com/libjpeg-turbo/libjpeg-turbo/blob/main/LICENSE.md), [mozjpeg LICENSE.md](https://github.com/mozilla/mozjpeg/blob/master/LICENSE.md).
- **jpegli.** BSD-3-clause text, "Copyright (c) the JPEG XL Project Authors" — [jpegli LICENSE](https://github.com/google/jpegli/blob/main/LICENSE).
- **oxipng.** MIT. v10.2.1 — [oxipng LICENSE](https://github.com/oxipng/oxipng/blob/master/LICENSE).
- **Tauri.** LICENSE.spdx declares "PackageLicenseDeclared: Apache-2.0" and "MIT" (dual). tauri v2.13.0 (2026-11-28) — [tauri LICENSE.spdx](https://github.com/tauri-apps/tauri/blob/dev/LICENSE.spdx).
- **Electron.** MIT ("Copyright (c) Electron contributors…") — [electron LICENSE](https://github.com/electron/electron/blob/main/LICENSE).
- **pyHanko.** MIT ("Copyright (c) 2020-2026 Matthias Valvekens"). 0.38.2 (2026-11-19) — [pyHanko LICENSE](https://github.com/MatthiasValvekens/pyHanko/blob/master/LICENSE), [PyPI pyhanko](https://pypi.org/project/pyhanko/).

**Build and installer tooling (licenses that matter for distribution)**
- **PyInstaller 6.22.3.** "GPLv2-or-later with a special exception which allows to use PyInstaller to build and distribute non-free programs (including commercial ones)" — [PyPI pyinstaller](https://pypi.org/project/pyinstaller/).
- **Nuitka 4.4.2.** "Nuitka is licensed under the GNU Affero General Public License v3… There is an exception to the AGPLv3 for the created binaries", which are "not bound by the AGPLv3 requirements for the user's code". Older releases (around 0.6.x) were Apache-2.0 — [Nuitka download page](https://nuitka.net/doc/download.html), [PyPI Nuitka 0.6.14](https://pypi.org/project/Nuitka/0.6.14).
- **Velopack (updater/installer).** MIT ("Copyright © 2024 Velopack Ltd."). PyPI has a `velopack` 1.2.161 package (MIT) — [velopack LICENSE](https://github.com/velopack/velopack/blob/develop/LICENSE), [PyPI velopack](https://pypi.org/project/velopack/).
- **NSIS.** "All NSIS source code, plug-ins… are licensed under the zlib/libpng license" (the bzip2 module is under the bzip2 license) — [NSIS License](https://nsis.sourceforge.io/License).
- **WiX Toolset.** From v6.0.0 it falls under an **Open Source Maintenance Fee (OSMF)**. Organizations with ≥ US$10,000 annual revenue (per the OSMF EULA) must sponsor the wixtoolset GitHub org. The source stays under MS-RL, and the fee "is not a license fee" — [FireGiant OSMF docs](https://docs.firegiant.com/wix/osmf/), [WiX v6.0.0 announcement](https://www.firegiant.com/blog/2025/4/7/wix-v600-available/). The GitHub v6.0.2 release text is blunter: "if you use this project to generate revenue, the Open Source Maintenance Fee is required" — [wix releases](https://github.com/wixtoolset/wix/releases).
- **Inno Setup.** "we request that all commercial users of Inno Setup purchase licenses, regardless of the version being used… It is not strictly required." A commercial user is a for-profit organization or individual with annual revenue above USD 5000 — [jrsoftware isorder](https://jrsoftware.org/isorder.php).

### Inferences
- **Fully permissive closed-source stack.** A closed-source build can be made entirely from permissive or weak-copyleft parts: render with PDFium/pypdfium2 or pdf.js; edit structure with qpdf/pikepdf/pypdf/pdfcpu; OCR with Tesseract+Leptonica; compress with jbig2enc, libjpeg-turbo/jpegli, OpenJPEG and oxipng; sign with pyHanko; validate with veraPDF (MPL option); build the UI with Tauri, Electron or PySide6 (LGPL). The components that would need a commercial license or open-sourcing are Ghostscript, MuPDF/PyMuPDF, cpdf, pngquant, unpaper and archive-pdf-tools.
- **archive-pdf-tools.** Its MRC compression is sometimes assumed to be permissive. It is AGPL with no known commercial option, so it is unusable in a closed product.
- **pngquant.** The Windows binary from pngquant.org is the older 2.18.0 C version (see Q3). It is still GPL-3.0+.

### Gaps
- Artifex, Coherent and pngquant do not publish commercial license prices. Artifex's page says only "contact" or "subscription".
- PySide6's LGPL obligations were taken from Qt's general LGPL page, not a PySide-specific page. The PySide6 license page fetch was truncated.
- LibreOffice is mostly MPL-2.0, but some files may carry LGPLv3+ headers. This was not verified file-by-file.
- jbig2enc's doc/PATENTS content was not reviewed. JBIG2 patent status should be checked if this matters.

## Q2. What obligations apply in each scenario (personal/internal, free open-source, closed-source/commercial), and does calling AGPL/GPL programs as separate processes avoid derivative-work status?

### Takeaway
- **Personal/internal, no distribution:** AGPL/GPL impose essentially nothing. Artifex says so explicitly for Ghostscript.
- **Free open-source app:** bundling AGPL/GPL tools is fine if you ship license texts and Corresponding Source and license your own code compatibly. Linking PyMuPDF in-process forces your app under AGPL-compatible terms.
- **Closed-source/commercial app:** the FSF's "aggregate" doctrine (separate programs talking via pipes/command-line, "at arms length") supports shipping GPL/AGPL executables alongside proprietary code. **Artifex's current FAQ is stricter:** closed-source distribution of Ghostscript requires a commercial license. Artifex has sued over Ghostscript licensing before (Artifex v. Hancom). The only low-risk options are a commercial license, not bundling Ghostscript/MuPDF at all, or letting users install them themselves.

### Cited Findings
**FSF on aggregation and separate programs** ([GPL FAQ](https://www.gnu.org/licenses/gpl-faq.html))
- #MereAggregation: "An 'aggregate' consists of a number of separate programs, distributed together on the same CD-ROM or other media."
- #MereAggregation: "pipes, sockets and command-line arguments are communication mechanisms normally used between two separate programs." The same entry warns that "If the modules are included in the same executable file, they are definitely combined in one program." It also says that if the semantics of the communication are intimate enough (exchanging complex internal data structures), the parts could be considered one program.
- #GPLInProprietarySystem: "You cannot incorporate GPL-covered software in a proprietary system" but "in many cases you can distribute the GPL-covered software alongside your proprietary system", valid only if "they are not combined in a way that would make them effectively a single program."

**FSF on private use and source obligations** ([GPL FAQ](https://www.gnu.org/licenses/gpl-faq.html))
- #GPLRequireSourcePostedPublic: "The GPL does not require you to release your modified version… You are free to make modifications and use them privately, without ever releasing them."
- #UnchangedJustBinary: "if you distribute binaries, you must distribute the complete corresponding source code too."
- #DistributeWithSourceOnInternet: "if any of them would rather get the source on physical media by mail, you are required to provide that."

**AGPL network clause**
- The FAQ says the AGPL "requires that modified versions of the software offer all users interacting with it over a computer network an opportunity to receive the source" (#UnreleasedModsAGPL). #AGPLv3InteractingRemotely concerns programs "expressly designed to accept user requests and send responses over a network" — [GPL FAQ](https://www.gnu.org/licenses/gpl-faq.html).
- AGPL §13 is triggered by "if you modify the Program": the modified version must offer Corresponding Source to "all users interacting with it remotely through a computer network (if your version supports such interaction)" — [GNU AGPL v3 text](https://www.gnu.org/licenses/agpl-3.0.html).
- AGPLv3 and GPLv3 contain provisions that allow code under the two licenses to be combined (#SeparateAffero, #v3Notwithstanding), and the compatibility matrix treats AGPLv3 like GPLv3 — [GPL FAQ](https://www.gnu.org/licenses/gpl-faq.html).

**Artifex's current position (Ghostscript FAQ)**
- "If you are going to be using Ghostscript unchanged and won't be distributing it, then you can use the AGPL release."
- A commercial license is needed "As soon as you want to distribute Ghostscript in a closed source, proprietary environment", "deploy it in a SaaS environment OR wish to receive technical support from Artifex".
- Under "Can I embed Ghostscript in my own apps?": "If you are prepared to abide by all the stringent requirements of the AGPL… you may distribute the AGPL version in your application for free". Otherwise "you may not use Ghostscript in any software that you distribute."
- Source: [Ghostscript FAQ](https://ghostscript.com/faq).

**Artifex's description of AGPL obligations (artifex.com/licensing)**
- The page lists "Full source code disclosure (including your app code)" as an AGPL condition.
- It also asks users to "mention the open-source project", "include AGPL license details in PDF metadata" and keep the producer line in PDFs created or modified with it. This is Artifex's own interpretation and is **not** text from the AGPL.
- "No report needed for internal usage" appears under subscription licensing.
- Source: [Artifex licensing](https://artifex.com/licensing).

**Older Artifex test for "aggregation" (Ghostscript 9.23 docs, 2018; possibly outdated)**
- "Normally, combining GPL Ghostscript with another piece of software creates a 'derived work'."
- It counts as aggregated only if all conditions are met. They include that the application calls Ghostscript "in a way that allows an ordinary user to substitute another program", typically via "a shell script or batch file, or a system call like 'exec'"; that the code is physically separated; and that Ghostscript is usable independently.
- Examples requiring a commercial license include "Distributing Ghostscript (or any component thereof) within your non-GNU AGPL application".
- Source: [Commprod.htm (doc labelled 9.23, 21 March 2018)](https://rsat.eead.csic.es/rsat/app_sources/ghostscript/ghostscript-9.26/doc/Commprod.htm).

**Silent install and the AGPL notice**
- On 27 Apr 2023 Artifex disabled the silent-install option of the GPL Ghostscript Windows installer, starting with **10.01.0**. The reason given was "undeniable evidence that this option has been abused": users did not know Ghostscript was installed and ran outdated vulnerable versions.
- Artifex is "no longer prepared to ship a GNU AGPL licensed binary with this option enabled by default". Its suggested alternative: "it is a trivial thing to rebuild with the option enabled."
- Sources: [Artifex blog](https://artifex.com/blog/ghostscript-10.01.0-disabling-silent-install-option), [bug 706592](https://bugs.ghostscript.com/show_bug.cgi?id=706592).

**Enforcement precedent**
- In *Artifex v. Hancom* (N.D. Cal., ruling of 25 Apr 2017 on a motion to dismiss), the court held that Artifex had plausibly pleaded that using Ghostscript without a commercial license meant accepting the GPL as a contract. The case later settled confidentially.
- This was a pleading-stage ruling, not a merits ruling — [WSGR](https://www.wsgr.com/en/insights/court-ruling-supports-contractual-and-statutory-enforcement-of-open-source-software-licenses.html), [National Law Review (15 May 2017)](https://natlawreview.com/article/important-open-source-ruling-confirms-enforceability-dual-licensing-and-breach-gpl), [LWN](https://lwn.net/Articles/724720/).

**Qt / PySide6 under LGPLv3**
- Obligations: dynamic linking makes it "possible, but not mandatory, to keep application source code proprietary"; with static linking the app "may no longer be 'work that uses the library'".
- "The user is allowed to change and re-link the library."
- The "Complete corresponding source code of the library" must be delivered "even if the library has not been modified at all" (or a written offer given).
- The app must include the LGPL text and a prominent notice. "Sufficient installation information" is required (anti-tivoization).
- Source: [Qt LGPL obligations](https://www.qt.io/licensing/open-source-lgpl-obligations).

**MPL-2.0 and Apache-2.0** (pikepdf, OCRmyPDF, LibreOffice, veraPDF-MPL; qpdf, Tesseract, pdf.js, jbig2enc)
- Obligations are file-level copyleft for MPL and notice preservation for Apache (NOTICE files). qpdf ships a NOTICE.md — [qpdf NOTICE.md](https://github.com/qpdf/qpdf/blob/main/NOTICE.md).
- PDFium binary distributions must ship PDFium's license and its dependency licenses — [pypdfium2 README](https://github.com/pypdfium2-team/pypdfium2).

### Inferences
**Scenario matrix (inferred from the sources above; not legal advice)**

| | Personal / internal use | Free open-source distribution | Closed-source / commercial distribution |
|---|---|---|---|
| **Ghostscript, mutool, cpdf** (AGPL) | No obligations. Unmodified, undistributed use is expressly OK per Artifex. §13 does not apply to an unmodified local desktop app with no remote users. | OK if the app is under an AGPL-compatible license, or at minimum the executables are shipped with license text and an offer of or link to exact Corresponding Source. Keep Ghostscript unmodified to avoid §13 questions. | FSF aggregation theory would allow shipping `gswin64c.exe`/`mutool.exe` as separate programs called through the command line. **Artifex's FAQ says closed-source distribution needs a commercial license.** Treat this as unresolved risk with a litigious licensor. Safer: (1) buy commercial licenses; (2) don't bundle, and let users install Ghostscript themselves (the installer now forces interactive AGPL acceptance) with the app detecting it; or (3) drop Ghostscript and MuPDF. |
| **PyMuPDF, archive-pdf-tools** (AGPL, in-process) | No obligations. | Fine if the whole app is AGPL/GPLv3-compatible. | Not viable without a commercial license, which only Artifex offers for PyMuPDF. Combining in the same process defeats any aggregation argument: the FSF says "same executable… definitely combined", and the Python modules share one address space. |
| **pngquant** (GPL-3+) | No obligations. | Must ship source or an offer. | Separate-process use is arguably aggregation under the FSF view. A commercial license is also available. |
| **unpaper** (GPL-2-only) | No obligations. | Must ship source or an offer. | Separate-process use is arguably aggregation under the FSF view; no commercial license exists. |
| **PySide6** (LGPL-3) | No obligations. | Fine. | Ship as dynamically loaded DLLs, keep them replaceable, include the LGPL text, the Qt source or an offer, and installation info. A PyInstaller *one-folder* build keeps the Qt DLLs visibly replaceable. Onefile/self-extracting builds make relinking harder. This is an inference, not verified. |

- **Free open-source distribution, practical checklist:**
  - Choose GPL-3.0-or-later or AGPL-3.0 for the app if any AGPL component is linked in-process.
  - Ship a THIRD-PARTY-NOTICES file with every license text (Apache NOTICE files, PDFium dependency licenses, BSD/IJG notices).
  - Host the exact source tarballs of every GPL/AGPL binary version you redistribute: Ghostscript 10.08.1 source, MuPDF 1.28.5 source, and so on.
  - Consider honoring Artifex's metadata attribution request (producer line) as a courtesy.
- **AGPL network clause.** For a purely local desktop app, §13 is not engaged unless you modify the AGPL program and it interacts with remote users. Ordinary distribution obligations still apply. If the app ever gains a server, web or cloud mode, §13 and Artifex's "SaaS requires commercial" position become relevant.
- **Licensing is decided by the stack.** If closed-source distribution is a realistic future path, designing around PDFium + qpdf/pikepdf + Tesseract from day one avoids a later rewrite. Ghostscript and MuPDF can be optional "user-supplied" plugins.

### Gaps
- No current (10.x-era) Artifex document re-states the four-condition "aggregation" test from the 2018 Commprod.htm. Whether Artifex still accepts that route is unconfirmed; ask Artifex in writing.
- Artifex's FAQ was found only for Ghostscript. A MuPDF-specific FAQ was not found because mupdf.com/licensing returned 404.
- There is no case law specifically on whether calling GPL/AGPL executables via command line from a proprietary app creates a derivative work. Hancom was a pleading-stage ruling, and the integration facts in Hancom were not verified here.

## Q3. How can each engine be obtained and bundled on Windows 10/11 x64 (installers, portable zips, package IDs, silent flags, DLL dependencies)?

### Takeaway
Everything is available on Windows. Most engines can be bundled "portable" inside an app folder, but the details differ:
- qpdf's zip ships the MSVC runtime DLLs app-local.
- Ghostscript, mutool and pngquant need the VC++ 2015+ runtime, which their zips do not ship (Ghostscript's installer includes vcredist_x64.exe).
- Tesseract is a MinGW build with about 60 DLLs.
- pdfcpu is a single static Go binary.
- jbig2enc now has official Windows builds; unpaper does not.
- **Ghostscript is not in winget and has no silent install since 10.01.0.**
- **None of the inner engine executables are Authenticode-signed.** That matters for Smart App Control and antivirus.

### Cited Findings
- **Ghostscript 10.08.1**
  - The installer `gs10081w64.exe` (65 MB, NSIS) is validly Authenticode-signed by **"Artifex Software, Inc."** with a Sectigo Public Code Signing CA R36 certificate valid until 2027-05-16.
  - Extracted with 7-Zip it contains `bin\` (gswin64c.exe 94 KB, gswin64.exe, gsdll64.dll 25 MB), `lib\` (220 files), `Resource\` (293 files), `doc\`, `iccprofiles\` and **vcredist_x64.exe**.
  - The inner `gswin64c.exe` and `gsdll64.dll` are **NotSigned**. Their import names include **vcruntime140.dll, vcruntime140_1.dll, msvcp140.dll** and api-ms-win-crt-* (UCRT).
  - Source: local inspection 2026-12-12 of [gs10081w64.exe](https://github.com/ArtifexSoftware/ghostpdl-downloads/releases/download/gs10081/gs10081w64.exe).
- **Ghostscript package managers and silent install**
  - Not in winget: "Ghostscript is not available from winget" and "does not support automated installs anymore" — [OCRmyPDF installation docs](https://ocrmypdf.readthedocs.io/en/latest/installation.html). Confirmed by local `winget show --id ArtifexSoftware.GhostScript` → "No package found" (2026-12-12).
  - Scoop main `ghostscript` 10.08.1 extracts the NSIS installer as an archive (`gs10081w64.exe#/dl.7z`) — [Scoop Main ghostscript.json](https://github.com/ScoopInstaller/Main/blob/master/bucket/ghostscript.json).
  - Chocolatey package `ghostscript` is listed by OCRmyPDF's Windows instructions — [OCRmyPDF installation docs](https://ocrmypdf.readthedocs.io/en/latest/installation.html).
  - The `/S` silent switch has been ignored since 10.01.0 — [Artifex blog](https://artifex.com/blog/ghostscript-10.01.0-disabling-silent-install-option), [bug 706592](https://bugs.ghostscript.com/show_bug.cgi?id=706592).
- **Ghostscript resource lookup.** It uses `GS_LIB` in its search order for init files, fonts and resources. With SAFER (the default), font and resource directories must be on permitted paths; paths from `-I` and `-sFONTPATH` are added to the read-permit list automatically — [Ghostscript Use docs](https://ghostscript.readthedocs.io/en/latest/Use.html).
- **qpdf 12.4.3**
  - winget `QPDF.QPDF` 12.4.3 points to the NSIS installer `qpdf-12.4.3-msvc64.exe` (Apache-2.0). Its release text says the release "includes an important, user-visible change to the Windows Installer… and a few security issues that are awaiting CVEs" — local `winget show`, [qpdf releases](https://github.com/qpdf/qpdf/releases).
  - Scoop main uses `qpdf-12.4.3-msvc64.zip` — [Scoop qpdf.json](https://github.com/ScoopInstaller/Main/blob/master/bucket/qpdf.json).
  - The zip `bin\` contains qpdf.exe, qpdf30.dll (7.4 MB), fix-qdf.exe, zlib-flate.exe **plus app-local vcruntime140.dll, vcruntime140_1.dll, msvcp140*.dll and concrt140.dll**. The .exe files are **NotSigned** (local inspection 2026-12-12).
- **Tesseract 5.5.3**
  - winget `tesseract-ocr.tesseract` 5.5.3 → `https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe` (NSIS, release date 2026-07-24). The older winget ID **`UB-Mannheim.TesseractOCR` is stale at 5.4.0.20240606**. Scoop main `tesseract` is 5.5.3.20260724. Sources: local `winget show` and [Scoop tesseract.json](https://github.com/ScoopInstaller/Main/blob/master/bucket/tesseract.json).
  - Local inspection 2026-12-12: the installer is signed by "Universität Mannheim" (issuer GEANT Code Signing CA 4), but **the signer certificate expired 2023-12-10** while the timestamp is from 2026 ("PN: Zeitstempel 2026", DFN-CERT). Windows reports "A required certificate is not within its validity period…", so the signature does not validate. The same status applies to the extracted .exe files.
  - `tesseract.exe` is a MinGW build. It imports libtesseract-5.dll, libleptonica-6.dll, libstdc++-6.dll and libgcc_s_seh-1.dll, and the folder holds about 61 DLLs (ICU 78, cairo, pango, glib, libtiff, openjp2, webp…).
- **MuPDF 1.28.5**
  - `mupdf-1.28.5-windows.zip` contains mutool.exe (46 MB), mupdf.exe, mupdf-gl.exe and COPYING.txt. All .exe files are **NotSigned**.
  - mutool imports vcruntime140.dll, vcruntime140_1.dll and msvcp140.dll, and **these runtime DLLs are not included in the zip**.
  - Source: local inspection of [mupdf-1.28.5-windows.zip](https://github.com/ArtifexSoftware/mupdf-downloads/releases/download/1.28.5/mupdf-1.28.5-windows.zip). winget ID: `ArtifexSoftware.mutool` 1.28.5.
- **pngquant.** `https://pngquant.org/pngquant-windows.zip` (Scoop main `pngquant` = **2.18.0**, GPL-3.0-or-later) contains a single pngquant.exe (743 KB). It is **NotSigned** and imports vcruntime140.dll, which is not included — local inspection; [Scoop pngquant.json](https://github.com/ScoopInstaller/Main/blob/master/bucket/pngquant.json). Chocolatey `pngquant` is used for `--optimize` 2/3 per [OCRmyPDF docs](https://ocrmypdf.readthedocs.io/en/latest/installation.html).
- **jbig2enc 0.32.** Official release assets are `jbig2enc-0.32-Windows-X64-MSVC.zip` and `jbig2enc-0.32-Windows-ARM64-MSVC.zip` — [jbig2enc 0.32 release](https://github.com/agl/jbig2enc/releases/tag/0.32). Other researchers report the same for 0.31.
- **unpaper.** The 7.0.0 release has only `unpaper-7.0.0.tar.xz`; there are no Windows binaries — [unpaper releases](https://github.com/unpaper/unpaper/releases). OCRmyPDF's Windows docs give no install method for unpaper or jbig2enc — [OCRmyPDF docs](https://ocrmypdf.readthedocs.io/en/latest/installation.html).
- **pdfcpu 0.16.4.** winget `pdfcpu.pdfcpu`; Scoop `pdfcpu_0.16.4_Windows_x86_64.zip`. A single pdfcpu.exe (17.8 MB) with no CRT DLL imports found (Go static binary), **NotSigned** — local inspection.
- **Other winget IDs** (local `winget search`, 2026-12-12):
  - oxipng: `Shssoichiro.Oxipng` 10.2.1
  - cpdf: `CoherentGraphics.Cpdf` 2.9
  - libjpeg-turbo: `libjpeg-turbo.libjpeg-turbo.VC` 3.2.1
  - LibreOffice: `TheDocumentFoundation.LibreOffice` 26.8.3.1
  - VC++ runtime: `Microsoft.VCRedist.2015+.x64` 14.52.37029.0
  - Python: `Python.Python.3.13` 3.13.17
  - No winget package was found for veraPDF, unpaper, mozjpeg or pdfium.
- **Python wheels for Windows** (PyPI JSON, 2026-12-12): PyMuPDF 2.2 (abi3 win_amd64), pikepdf 10.18.4 (win_amd64/arm64), pypdfium2 5.15.2 (win_amd64/arm64), archive-pdf-tools 1.5.7 (win_amd64 wheels). OCRmyPDF, pypdf and pyHanko are pure Python. Sources: [PyPI pymupdf](https://pypi.org/project/PyMuPDF/), [pikepdf](https://pypi.org/project/pikepdf/), [pypdfium2](https://pypi.org/project/pypdfium2/), [archive-pdf-tools](https://pypi.org/project/archive-pdf-tools/).
- **OCRmyPDF on Windows**
  - Recommended: install Tesseract (`tesseract-ocr.tesseract`), Ghostscript (manual download) and uv (`astral-sh.uv`) via winget. 32-bit Windows is not supported. OCRmyPDF "checks the Windows Registry and standard Program Files locations for Tesseract and Ghostscript"; set PATH to override.
  - Requirements: Python ≥3.11; Ghostscript ≥9.54 (optional since 17.0.0); `pikepdf[pdfa]` ≥10.15 since 17.13.0; Tesseract ≥4.1.1.
  - Source: [OCRmyPDF installation docs](https://ocrmypdf.readthedocs.io/en/latest/installation.html).
- **veraPDF.** The installer runs on any Windows/Mac/Linux machine with **Java 8 or later**. It is a zip with a batch launcher and supports unattended mode — [veraPDF docs](https://docs.verapdf.org/install/). Older docs cite Java 8–17 as the supported range; the current upper bound was not confirmed.
- **Microsoft guidance on VC++ runtime deployment**
  - "Local deployment puts the library files in the same directory as your application. You must redeploy any locally deployed libraries yourself to update them."
  - "Because Microsoft can't automatically update locally deployed Microsoft C++ libraries, we don't recommend local deployment… If you decide to use local deployment… implement your own method of automatically updating."
  - The central Redistributable (vcredist_x64.exe) can be run by the installer as a prerequisite and is serviced by Windows Update. The Universal CRT has been part of Windows since VS2015.
  - Source: [Deployment in Microsoft C++ (updated 2025-11-05)](https://learn.microsoft.com/en-us/cpp/windows/deployment-in-visual-cpp).

### Inferences
- **Bundling recipe for an app folder** (e.g., `engines\qpdf\`, `engines\gs\`, `engines\tesseract\`):
  - Copy the qpdf zip's `bin` as-is; it is self-contained.
  - Take Ghostscript's `bin` + `lib` + `Resource` + `iccprofiles` from 7-Zip extraction. Call it by absolute path with `-I`/`GS_LIB` pointing to the bundled lib/Resource dirs.
  - Copy the Tesseract folder whole and set `TESSDATA_PREFIX`; language `.traineddata` files must be obtained separately.
  - pdfcpu and jbig2enc are single executables.
  - Install the VC++ 2015+ Redistributable from the installer (preferred by Microsoft; Ghostscript's own installer does this), or place app-local runtime DLLs next to mutool/pngquant/gs and own their updates.
- **Never rely on PATH.** Always invoke bundled engines by absolute path. Otherwise a user-installed, possibly outdated or vulnerable Ghostscript on PATH could be picked up. OCRmyPDF explicitly searches the registry, Program Files and PATH, which shows the ambiguity.
- **Signing bundled helpers.** Every inner helper .exe is unsigned, and Tesseract's signature is invalid. On Windows 11 machines with Smart App Control (see Q4) these may be blocked or flagged unless they have cloud reputation. One option is to sign the bundled third-party binaries with your own certificate. Licenses permit redistribution of unmodified binaries; whether adding an Authenticode signature counts as "modification" under AGPL is a minor legal question that was not researched. A better long-term fix is to build the engines yourself in CI and sign them.
- **Pinning to old installers is not viable.** Silent Ghostscript install is gone and Artifex intends interactive AGPL acceptance. A commercial-license build (or a self-built open-source build) is the sanctioned route.

### Gaps
- Whether a Tesseract **5.5.5** Windows installer exists, and whether its signature validates, was not checked. The coordinator/other researchers report 5.5.5 (2026-11-26) fixed 28 security advisories after 5.5.3, which would make 5.5.3 outdated for security purposes.
- Chocolatey package versions could not be queried; the OData API returned empty results.
- What qpdf 12.4.3's "important, user-visible change to the Windows Installer" is was not read.
- Whether Ghostscript's portable folder works fully without registry keys was not tested, because the binaries were not executed. The coordinator reports both NSIS installers extract into portable folders that run without installation.

## Q4. What are the Windows packaging, code-signing, SmartScreen/Smart App Control, antivirus false-positive and auto-update realities in 2026?

### Takeaway
- **Signing:** sign everything. For an individual outside the US/Canada, the realistic options are an OV certificate (HSM/token-bound, now at most 460 days validity) or Microsoft Store distribution. Azure Artifact Signing (about US$9.99/month) is available to individuals only in the US and Canada.
- **EV no longer buys SmartScreen reputation** (since 2024). All new signed apps see "unrecognized app" warnings until reputation builds over weeks and hundreds of installs.
- **Store-distributed MSIX packages** are re-signed by Microsoft for free and show no SmartScreen warnings.
- **Python freezers** (especially PyInstaller onefile) are a well-documented source of Defender "Wacatac.B!ml" false positives. The main remedies are signing, submitting false-positive reports and avoiding onefile.
- **Installers:** Tauri produces NSIS/MSI. WiX v6+ now charges revenue-generating users a maintenance fee, and Inno Setup asks commercial users to pay. NSIS is zlib-licensed.

### Cited Findings
**Signing options and eligibility** ([MS Learn: Code signing options, updated 2026-11-10](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options))

| Option | Cost | SmartScreen / notes |
|---|---|---|
| Microsoft Store (MSIX) | Free | ✅ No warnings. Free developer account. |
| Microsoft Store (MSI/EXE) | Publisher must sign with a Trusted-Root-Program CA certificate | |
| **Azure Artifact Signing** (formerly Trusted Signing) | ~$9.99/month | Organizations: USA, Canada, EU, UK. **Individuals: USA and Canada only.** ⚠️ Reputation builds over time. |
| OV certificate | $150–300/year | Same as Artifact Signing for SmartScreen. |
| EV certificate | $400+/year | Same as OV **since 2024**. |
| Self-signed / no signature | Free | Strong block. |

- Microsoft re-signs Store MSIX packages, "meaning users never see a SmartScreen warning and you never need to purchase or renew a certificate."
- "As of June 2023, the CA/Browser Forum requires private keys for OV certificates to be stored on a hardware security module (HSM) or hardware token."
- "EV… previously bypassed SmartScreen entirely… That behavior was removed in 2024. EV-signed files now go through the same reputation-building process as OV certificates."
- "[SignPath Foundation](https://signpath.io) offers free code signing for qualifying open-source projects."
- Artifact Signing: "No hardware token required", CI/CD integration, identity validation takes "a few business days".

**Azure Artifact Signing pricing**
- Microsoft's page says it "Starts at $9.99/month" — [MS Learn SmartScreen page](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation).
- The official pricing page shows Basic = 5,000 signatures/month and Premium = 100,000 signatures/month, but did not render prices — [Azure pricing](https://azure.microsoft.com/en-us/pricing/details/artifact-signing/).
- Third-party sources give Basic $9.99/month and Premium $99.99/month, with overage $0.005/signature. A paid Azure subscription is required (free/trial not accepted), and billing starts when the account is created — [GDG Soft FAQ](https://www.gdgsoft.com/faq/azure-trusted-signing-cost-effective-exe-code-signing), [Klarseal comparison](https://klarseal.com/compare/azure-artifact-signing-vs-ev-code-signing/). Not verified on Microsoft's site.

**Certificate validity (CA/B Forum Ballot CSC-31)**
- The ballot passed and was adopted on 17 Nov 2025. It reduces maximum code-signing certificate validity "from 39 months to 460 days, effective March 1st, 2026" (Code Signing BRs v3.10.0) — [CA/B Forum CSC-31](https://cabforum.org/2025/11/17/ballot-csc-31-maximum-validity-reduction).
- Some CAs issue one day shorter, and SSL.com cites 458 days — [DigiCert](https://www.digicert.com/blog/understanding-the-new-code-signing-certificate-validity-change), [SSL.com](https://www.ssl.com/article/reminder-reduced-code-signing-certificate-lifecycles/).

**SmartScreen reputation** ([MS Learn: SmartScreen reputation, updated 2026-08-17](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation))
- Two signals: "Publisher reputation" and "File hash reputation".
- "Even when signed, a newly created binary could still show a SmartScreen warning until its hash or publisher certificate accumulates sufficient evidence."
- "Unsigned files must build reputation anew with every update." It "can take several weeks and hundreds of clean installs from a wide audience."
- "There is no need (or mechanism) to manually submit a file for SmartScreen reputation review for consumer endpoints." Only enterprise admins may submit via the Microsoft Security Intelligence portal.
- Advice: "Use a consistent signing identity" and "Do not modify signed files".
- **Smart App Control:** "On Windows 11 devices, the Smart App Control feature may supersede SmartScreen… Smart App Control will block execution of unsigned files unless the file has a positive reputation… [it] applies to all executable files, not just those downloaded from the Internet."
- **Reputation reset on renewal:** one developer reported (Microsoft Q&A, May 2026) that renewing an EV certificate reset SmartScreen reputation, with no supported process to transfer it — [MS Q&A](https://learn.microsoft.com/en-us/answers/questions/5900208/smartscreen-reputation-reset-following-ev-certific). This is a single report, not official guidance.

**Antivirus false positives for frozen Python apps**
- PyInstaller maintainers consider the bootloader the common factor behind detections. A PE-checksum fix was merged because "several antiviral programs raise false positives if this checksum is missing or wrong"; it "appeases McAfee and inconsistently fixes MS Defender" — [PyInstaller issue #5579](https://github.com/pyinstaller/pyinstaller/issues/5579).
- Maintainers advise reporting false positives to AV vendors rather than changing PyInstaller — [PyInstaller issue #6062](https://github.com/pyinstaller/pyinstaller/issues/6062).
- Users report Defender quarantining builds as Wacatac.B!ml, which makes them unusable without disabling Defender. Each rebuild produces a new hash, so resubmission may be needed. Submitting to Microsoft sometimes fixes it — [discuss.python.org thread](https://discuss.python.org/t/pyinstaller-false-positive/43171).
- In one case Microsoft's analyst replied the files "do not meet our criteria for detection" (i.e., declined to act) — [python-list 2021](https://mail.python.org/pipermail/python-list/2021-November/904546.html).
- A pyside6-deploy (Nuitka-based) build was flagged "Trojan:Wacatac.B!ml"; the advice was to report it to Microsoft — [Qt forum](https://forum.qt.io/topic/161256/pyside6-deploy-triggers-windows-deffender-wacatac-b-ml/2).
- Anecdotal: Nuitka builds get "drastically lower" false-positive rates than PyInstaller — [dev.to](https://dev.to/weisshufer/from-pyinstaller-to-nuitka-convert-python-to-exe-without-false-positives-19jf). Others report onefile (self-extract to temp) mode is what triggers detections — [itch.io thread](https://itch.io/post/10413058). The Nuitka manual recommends first ensuring the program works with `--mode=standalone` before `--mode=onefile` — [Nuitka manual on PyPI](https://pypi.org/project/Nuitka/).

**Installer technology**
- **Tauri v2** builds **MSI (WiX Toolset v3; can only be built on Windows; needs the VBSCRIPT optional feature)** and **NSIS setup.exe (can be cross-compiled)**.
  - The default install is per-user into `%LOCALAPPDATA%` without admin; `perMachine` needs admin.
  - WebView2 modes: downloadBootstrapper (0 MB, default), embedBootstrapper (~1.8 MB), offlineInstaller (~127 MB), fixedVersion (~180 MB). WebView2 "is distributed as part of the operating system" on Windows 10 (April 2018+) and 11.
  - Extra files go in `bundle.resources`; installer hooks can run prerequisites such as the VC++ Redistributable.
  - Source: [Tauri Windows installer docs](https://v2.tauri.app/distribute/windows-installer/).
- **MSIX limitations** ([MS Learn: Prepare to package (MSIX)](https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-prepare)):
  - The app cannot write to its install directory, and HKLM writes fail (registry is virtualized).
  - The current working directory differs from the shortcut's.
  - Drivers are unsupported, and in-process shell extensions are not allowed.
  - The installer must run silently.
  - Avoid launching utilities like cmd/PowerShell, because they are blocked on Windows 10 S.
  - VC++ runtime must be handled via VCLibs framework packages or bundled.
- **WiX OSMF** (≥ US$10k revenue) — [FireGiant OSMF](https://docs.firegiant.com/wix/osmf/). **Inno Setup** commercial users (> US$5k revenue) are requested to buy a license — [jrsoftware](https://jrsoftware.org/isorder.php). **NSIS** is zlib/libpng — [NSIS License](https://nsis.sourceforge.io/License).

**Auto-update**
- **Tauri updater**
  - "Tauri's updater needs a signature to verify that the update is from a trusted source. This cannot be disabled." Keys come from `tauri signer generate`; if the private key is lost, installed users cannot be updated.
  - "TLS is enforced in production mode". Downgrades are blocked by default.
  - On Windows the app "is automatically exited when the install step is executed". Install modes are passive (default), basicUi and quiet (quiet only works for per-user installs or an already-elevated app).
  - Source: [Tauri updater plugin](https://v2.tauri.app/plugin/updater/).
- **Velopack** (MIT) is an installer plus auto-update framework for Windows/macOS/Linux. The docs list C# and Rust client libraries, and a `velopack` package exists on PyPI — [Velopack docs](https://docs.velopack.io/), [PyPI velopack](https://pypi.org/project/velopack/).

### Inferences
- **Solo developer outside the US/Canada (the most likely case):**
  - If MSIX constraints are acceptable, the cheapest warning-free channel is the **Microsoft Store (MSIX)**. Spawning bundled engine .exe files inside the package is allowed; their temp/output must go to LocalAppData or user-chosen folders, not the install directory.
  - For direct downloads, an **OV certificate on a token or cloud HSM** (about $150–300/year, re-issued at least every ~15 months now), or **SignPath Foundation** if the app is open source.
  - Expect weeks of "Windows protected your PC" prompts in any case.
  - **US/Canada individuals** should prefer Artifact Signing (about $120/year, CI-friendly).
- **Signing cadence matters for reputation.** Sign the installer, the main exe **and** every bundled helper exe/dll with the same identity (see the Q3 finding that all engine executables are unsigned). This minimizes Smart App Control blocks on Windows 11.
- **Frozen-Python packaging:** prefer a one-folder layout (PyInstaller onedir or Nuitka standalone) wrapped in a signed NSIS/Inno/MSIX installer, rather than onefile executables. Test builds against Defender before release, and submit false positives through the Microsoft Security Intelligence portal after each release. A Tauri/Rust or .NET shell with Python as a signed sidecar is another way to reduce heuristic hits. This is inference; no comparative data was found.
- **Installer tool licensing for a commercial product:** NSIS (zlib) has no fee. Inno Setup and WiX v6+ ask revenue-earning users to pay modest fees. Tauri's MSI path uses WiX v3, which predates the OSMF, though the WiX project's stance on v3 for commercial users was not checked.

### Gaps
- Microsoft's official per-tier Artifact Signing prices could not be read because the pricing page rendered "$-". The $99.99 Premium figure comes from third parties.
- No quantitative data (e.g., detection rates across VirusTotal engines) comparing PyInstaller, Nuitka and Briefcase in 2026 was found. The evidence is anecdotal.
- MSIX App Installer auto-update, WinSparkle and Squirrel were not researched in depth.
- Whether Smart App Control is enabled by default on consumer Windows 11 installs in late 2026, and whether it can be toggled without reinstalling, was not verified.

## Q5. What security vulnerabilities affect PDF engines (2023–2026), and what are the mitigations?

### Takeaway
Ghostscript's `-dSAFER` sandbox has been the default since 9.50 but has been bypassed repeatedly to reach remote code execution: CVE-2023-36664, CVE-2024-29510, CVE-2024-33871, and in 2026 the "Upload2Shell" CVE-2026-125396. **All 2026 Ghostscript CVEs are fixed only in ≥10.08.0.** MuPDF had a heap out-of-bounds write in 2026 (CVE-2026-3308). PDFium logs a steady stream of Chrome-reported use-after-free and overflow bugs (dozens in 2026). pdf.js had arbitrary JavaScript execution (CVE-2024-4367). Poppler has 2025–2026 bugs including signature-verification and signing flaws. qpdf has a 2026 denial-of-service fixed in 12.4.3. Mitigations, in order of importance:
1. Ship current versions and update fast.
2. Run every engine out-of-process under a Windows Job Object (memory/CPU/time limits, kill-on-close), ideally in an AppContainer or low-integrity process.
3. Never use `-dNOSAFER`, and restrict Ghostscript devices.
4. Disable JavaScript and eval in viewers.
5. Avoid automatic rendering (thumbnails or previews) of untrusted files in privileged contexts.

### Cited Findings
**Ghostscript**
- The official CVE index lists the following fixed versions — [Ghostscript CVE index](https://www.ghostscript.com/releases/cve/index.html):
  - **10.08.0:** CVE-2026-148693, CVE-2026-125396, CVE-2026-110133, CVE-2026-112922, CVE-2026-103226, CVE-2026-19547, CVE-2026-39919
  - **10.06.0:** CVE-2025-59798, CVE-2025-59799, CVE-2025-59800, CVE-2025-59801
  - **10.05.0:** CVE-2025-27830 through CVE-2025-27837
  - **10.04.0:** CVE-2024-46951 through CVE-2024-46956
  - **10.03.1:** CVE-2024-29506, -29507, -29508, -29509, **-29510**, **-33869, -33870, -33871**, CVE-2023-52722
  - **10.02.1:** CVE-2023-46751; **10.02.0:** CVE-2023-43115; **10.01.2:** **CVE-2023-36664**
  - (The six-digit 2026 IDs appear exactly as published. CVE-2026-148693 returned 404 from the CVE.org API on 2026-12-12, so it may not yet be public.)
- **CVE-2023-36664:** "Artifex Ghostscript before 10.01.2 mishandles permission validation for pipe devices (with the %pipe% prefix or the | pipe character prefix)." — [CVE record](https://www.cve.org/CVERecord?id=CVE-2023-36664).
- **CVE-2024-29510:** "before 10.03.1 allows memory corruption, and SAFER sandbox bypass, via format string injection with a uniprint device" — [CVE record](https://www.cve.org/CVERecord?id=CVE-2024-29510).
  - Codean Labs: it affects 9.50–10.03.0, and the exploit zeroes `path_control_active` so that "all -dSAFER limitations would be gone instantly", giving "full RCE". Fixed 10.03.1 (2024-05-02); blog published 2024-07-02 — [Codean Labs](https://codeanlabs.com/blog/research/cve-2024-29510-ghostscript-format-string-exploitation/).
- **CVE-2024-33871:** "contrib/opvp/gdevopvp.c allows arbitrary code execution via a custom Driver library… the Driver parameter for opvp (and oprp) devices can have an arbitrary name for a dynamic library; this library is then loaded." — [CVE record](https://www.cve.org/CVERecord?id=CVE-2024-33871).
- **CVE-2025-27837 (Windows-specific):** "Access to arbitrary files can occur through a truncated path with invalid UTF-8 characters, for base/gp_mswin.c and base/winrtsup.cpp" (before 10.05.0). Ubuntu rates it CVSS 9.8 — [CVE record](https://www.cve.org/CVERecord?id=CVE-2025-27837), [Ubuntu](https://ubuntu.com/security/CVE-2025-27837).
- **CVE-2025-59798:** stack-based buffer overflow in `pdf_write_cmap` (through 10.05.1) — [CVE record](https://www.cve.org/CVERecord?id=CVE-2025-59798).
- **CVE-2026-39919:** heap-based buffer overflow in the JPEG 2000 output adapter (`base/sjpx_openjpeg.c`), triggered by a crafted PDF with a JPX image with mismatched component subsampling; before 10.08.0, published 2026-09-15 — [CVE record](https://www.cve.org/CVERecord?id=CVE-2026-39919). One news source says it is CVSS 9.8 and affects 9.21–10.07.1 — [Cybersecurity News](https://cybersecuritynews.com/critical-ghostscript-flaw/).
- **CVE-2026-125396 "Upload2Shell":**
  - "-dSAFER bypass… in the .putgstringcopy procedure in gs_fonts.ps, which calls the privileged .forceput operator without checking operand types… use-after-free across save/restore to execute arbitrary code" (published 2026-11-09) — [CVE record](https://www.cve.org/CVERecord?id=CVE-2026-125396).
  - Ostorlab: CVSS 4.0 8.5. It is triggered by PS/EPS/**PDF** with a Type 1 font, including via ImageMagick, Pillow, libvips or CUPS. Ghostscript 10.08.0 fixed it on **8 Sept 2026**. Confirmed exploitation paths include Roundcube, WordPress, MediaWiki and CUPS. No in-the-wild exploitation was known, and it was not in CISA KEV as of 21 Nov 2026 — [Ostorlab](https://blog.ostorlab.co/ghostscript-upload2shell-rce-cve-2026-125396.html).
  - Date conflict: the GitHub release entry for 10.08.0 in ghostpdl-downloads shows an "updated" timestamp of 2026-10-06 (possibly an edit date) — [ghostpdl-downloads releases](https://github.com/ArtifexSoftware/ghostpdl-downloads/releases).
- **SAFER behavior:** "Ghostscript now (as of 9.50) defaults to `SAFER` being active."
  - `-dNOSAFER` "is equivalent to -dDELAYSAFER… This mode should be used with caution."
  - Permit lists can be extended with `--permit-file-read/write/control/all`, and device choice can be limited with `--permit-devices=`.
  - Inherently unsafe device parameters can only be set on the command line.
  - Artifex has no control over contrib code, so SAFER coverage of contrib devices is not guaranteed.
  - Source: [Ghostscript Use docs](https://ghostscript.readthedocs.io/en/latest/Use.html).

**MuPDF**
- **CVE-2026-3308:** integer overflow in `pdf_load_image_imp` (pdf-image.c) in 1.27.0, leading to a heap out-of-bounds write that "could be exploited for arbitrary code execution" (published 2026-03-31) — [CVE record](https://www.cve.org/CVERecord?id=CVE-2026-3308).
  - CERT/CC VU#951662 (2026-04-02) covers versions "up to and including 1.27.0", lists the vendor as **unresponsive**, and points to PR #87 as the fix.
  - CERT/CC's advice: avoid processing untrusted PDFs, "Isolate document rendering in a sandboxed, low-privilege process", and "Disable automatic rendering or conversion of untrusted files" — [CERT/CC VU#951662](https://kb.cert.org/vuls/id/951662).
- **CVE-2026-25556:** double-free in `fz_fill_pixmap_from_display_list()` (1.23.0–1.27.0) — [CVE record](https://www.cve.org/CVERecord?id=CVE-2026-25556).

**pdf.js**
- **CVE-2024-4367:** "A type check was missing when handling fonts in PDF.js, which would allow arbitrary JavaScript execution" (Firefox < 126) — [CVE record](https://www.cve.org/CVERecord?id=CVE-2024-4367).
- Codean Labs details:
  - The bug lies in the glyph-rendering path when `isEvalSupported` is on (FontMatrix injection) and dates back to 2014.
  - It was fixed in **pdf.js 4.2.67 (2024-04-29)**.
  - Electron apps that don't sandbox properly may allow **native code execution**.
  - Workaround: "set the PDF.js setting `isEvalSupported` to `false`", and use a strict CSP that blocks eval/Function.
  - Source: [Codean Labs](https://codeanlabs.com/blog/research/cve-2024-4367-arbitrary-js-execution-in-pdf-js/).

**PDFium** (NVD keyword search, 2026-12-12)
- About 35 PDFium CVEs were published from Jan–Dec 2026, mostly use-after-free and heap/buffer overflows rated 8.8 "via a crafted PDF file", reported through Chrome releases. Examples:
  - CVE-2026-2648 (heap overflow, Chrome <145)
  - CVE-2026-6305/6306 (Chrome <147)
  - CVE-2026-87585 (double free, Windows, Chrome <153)
  - CVE-2026-121166 (type confusion, Chrome <157)
  - CVE-2026-147868 / -147964 (UAF, Chrome <159, published 2026-12-09)
  - CVE-2026-5889 ("read potentially sensitive information from encrypted PDFs via a brute-force attack")
  - Source: [NVD CVE-2026-147868](https://nvd.nist.gov/vuln/detail/CVE-2026-147868), [NVD CVE-2026-2648](https://nvd.nist.gov/vuln/detail/CVE-2026-2648).
- Most Chrome descriptions say "execute arbitrary code **inside a sandbox**". Chrome's own process sandbox contains these bugs; an app embedding PDFium in-process has no such sandbox.

**Poppler** (NVD keyword search)
- CVE-2025-43903: NSS backend "does not verify the adbe.pkcs7.sha1 signatures… resulting in potential signature forgeries" (fixed 25.04.0).
- CVE-2026-107705: stack buffer overflow in `Decrypt::revision6Hash()` for AES-256/R6 encrypted PDFs (0.42.0–26.10.0).
- CVE-2026-131845: TOCTOU in `FormWidgetSignature::signDocument()` lets "local attackers… obtain valid signatures over altered content" (through 26.11.0).
- CVE-2026-131846: heap overflow in `SplashOutputDev::iccTransform()`.
- CVE-2026-131842: pdfdetach path traversal.
- Sources: [NVD CVE-2025-43903](https://nvd.nist.gov/vuln/detail/CVE-2025-43903), [NVD CVE-2026-107705](https://nvd.nist.gov/vuln/detail/CVE-2026-107705), [NVD CVE-2026-131845](https://nvd.nist.gov/vuln/detail/CVE-2026-131845).

**qpdf**
- **CVE-2026-147285:** "qpdf before 12.4.3 contains a denial of service vulnerability in QPDF_linearization.cc that allows attackers to trigger huge memory allocations via unbounded shared object counts in hint tables" (published 2026-12-08) — [NVD CVE-2026-147285](https://nvd.nist.gov/vuln/detail/CVE-2026-147285).
- CVE-2024-24246: heap buffer overflow causing a crash in 11.9.0 — [NVD](https://nvd.nist.gov/vuln/detail/CVE-2024-24246).
- The 12.4.3 notes mention additional "security issues that are awaiting CVEs" — local `winget show QPDF.QPDF`.

**General guidance**
- OCRmyPDF: "OCRmyPDF should only be used on PDFs you trust. It is not designed to protect you against malware." Use "a Docker container or virtual machine to isolate an untrusted PDF". QPDF repairs malformed files but "offers no security guarantees". Pages are rasterized with Ghostscript "in -dSAFER mode" — [OCRmyPDF PDF security](https://ocrmypdf.readthedocs.io/en/latest/pdfsecurity.html).

**Windows isolation primitives**
- **Job Objects** ([MS Learn, updated 2025-07-16](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)):
  - Limits include working set size, process priority, end-of-job time, CPU rate and extended limits (process/job memory).
  - Child processes created with CreateProcess are automatically in the job.
  - With `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, "closing the last job object handle terminates all associated processes".
  - Nested jobs are supported since Windows 8.
- **AppContainer** isolates file, registry, network, process and window access. "Even if vulnerability in an app is exploited, the app cannot access resources beyond what is granted to the AppContainer" — [MS Learn AppContainer isolation](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation).

**Fuzzing coverage**
- OSS-Fuzz project directories exist for qpdf, ghostscript, mupdf, poppler, pikepdf, tesseract-ocr, leptonica, openjpeg, libjpeg-turbo and xpdf. None exist for pdfium, pypdf, pdf.js or pdfcpu (checked 2026-12-12) — [OSS-Fuzz projects](https://github.com/google/oss-fuzz/tree/master/projects).

### Inferences
**Recommended engine-execution architecture**
1. Run every engine (Ghostscript, mutool, qpdf, Tesseract, PDFium renderer) as a **separate worker process launched by absolute path** with a minimal environment. Never use the shell, and never pass user-controlled strings that start with `%pipe%` or `|` as filenames.
2. Assign each worker to a **Job Object** with: a per-process memory cap (e.g., 1–2 GB, configurable), `KILL_ON_JOB_CLOSE`, an active-process limit and a wall-clock timeout enforced by the parent. Kill the worker on timeout.
3. Where feasible, run workers in an **AppContainer or low-integrity token** with read access only to the input copy and write access only to a private temp directory, and **no network capability**. Copy the input into the worker's temp directory rather than granting access to the user's folders.
4. **Ghostscript:**
   - Keep SAFER (default) and never add `-dNOSAFER`.
   - Use `--permit-devices=` to allow only the devices you need (e.g., `pdfwrite`, `png16m`).
   - Avoid passing `-sDEVICE` values from users.
   - Pin to **≥10.08.1** and track the CVE index.
5. **pdf.js in Tauri/Electron:** keep it ≥4.2.67 (current releases are 5.x/6.x), set `isEvalSupported:false`, enforce a CSP without `unsafe-eval`, disable PDF JavaScript (scripting), and keep Electron's renderer sandbox and context isolation on.
6. **Don't auto-render untrusted PDFs.** For example, thumbnail generation in a file browser view is the automatic-rendering path CERT warns about.
7. **Update cadence:**
   - PDFium (Chromium cadence; about 35 CVEs in 2026) requires shipping a new pypdfium2/pdfium build every few weeks, so an auto-updater is a security feature.
   - Ghostscript, MuPDF and qpdf each had 2026 fixes.
   - Tesseract 5.5.3, the latest Windows installer found here, may be outdated relative to the 5.5.5 security fixes reported by other researchers.
8. **Signature validation.** Do not use Poppler-based signature validation as a trust oracle, given the signature-forgery CVEs. Use pyHanko's validator and present results conservatively.

### Gaps
- Exact details and CVSS of CVE-2026-110133, -112922, -103226, -19547 and -148693 were not retrieved, apart from their fix version (10.08.0).
- The coordinator states "Ghostscript 10.07.x includes security fixes". The official CVE index assigns no CVEs to 10.07.x; all 2026 CVEs are listed as fixed in 10.08.0. Possible reasons: fixes in 10.07.x were assigned CVEs later, or the release notes say more than the index.
- Tesseract 5.5.5's 28 security advisories (reported by other researchers) were not reviewed here.
- MuPDF's fixed release for CVE-2026-3308 is not stated by CERT. It is presumably ≥1.27.1, since Fedora shipped mupdf-1.27.1-10 with the fix, per a search summary that was not directly verified.
- No public data was found on AppContainer compatibility of Ghostscript, MuPDF or Tesseract binaries, i.e. whether they run correctly under AppContainer without extra capabilities. This needs a prototype.

## Q6. Which engineering practices make a PDF tool reliable and trustworthy (never corrupting or silently degrading user documents)?

### Takeaway
1. Treat every operation as "produce a new file, verify it, then publish it atomically", and never touch the original. qpdf's own `--replace-input` (temp file, overwrite on success, keep the original on warnings, leave it untouched on errors) is a good template.
2. Verify outputs on several axes: a structural check (`qpdf --check` exit codes), render every page with an independent engine, page count, text diff, and size. "Smaller" is not guaranteed, so keep the original if the output is not better.
3. Detect and gate signed, encrypted, PDF/A and XFA inputs before any rewrite. Any non-incremental rewrite invalidates signatures, and PDF/A cannot be encrypted.
4. Use real-world corpora (SafeDocs about 8 M PDFs, Govdocs1, the pdf.js test manifest, the veraPDF corpus) plus fuzzing for regression testing.

### Cited Findings
**Atomic writes and exit codes (qpdf)** ([qpdf CLI docs](https://qpdf.readthedocs.io/en/stable/cli.html))
- `--replace-input` works by "writing to infilename.~qpdf-temp#" and then "overwriting the input file with the temporary file". If there are warnings the original is kept as "infilename.~qpdf-orig"; if there are errors "the input file is left untouched".
- Exit codes: 0 means no errors or warnings, 2 means "errors were found; the file was not processed", and 3 means warnings only. `--warning-exit-0` turns warnings-only into exit 0.

**What `qpdf --check` does and does not verify** ([qpdf CLI docs](https://qpdf.readthedocs.io/en/stable/cli.html))
- `--check` checks "the file's structure as well as encryption, linearization, and encoding of stream data". Exit 0 "indicates syntactic correctness".
- Limitation: a file with no reported errors "may still have errors in stream data content or may contain constructs that don't conform to the PDF specification".
- For damaged files, other options operate "on the recovered file". Recovery "uses heuristics that don't work on all files". `--suppress-recovery` disables reconstruction.
- Encryption detection: `--is-encrypted` exits 0 if encrypted and 2 if not, and works without the password. `--requires-password` exits 0 if a password is needed, 2 if the file is not encrypted, and 3 if the supplied password is correct.
- `--remove-restrictions` "invalidates and disables any digital signatures but leaves their visual appearances intact".

**Signatures**
- The `/ByteRange` covers "all bytes in the file, except those under the /Contents key". After signing, "Further modifications would simply invalidate the signature anyway" — [pyHanko signing docs](https://docs.pyhanko.eu/en/latest/lib-guide/signing.html).
- pyHanko signs through `IncrementalPdfFileWriter` (appending an incremental update). DocMDP levels: "level 1: no modifications are allowed; level 2: form filling and signing are allowed; level 3: form filling, signing and commenting are allowed". "PyHanko will respect these settings when signing, but other software might not." — [pyHanko signature fields docs](https://docs.pyhanko.eu/en/latest/lib-guide/sig-fields.html).
- Precedent: OCRmyPDF "detects signed PDFs and leaves them unmodified unless the `--invalidate-digital-signatures` option is used". Using it invalidates signatures, though the signature may remain in the file. "Signature images offer no security" — [OCRmyPDF PDF security](https://ocrmypdf.readthedocs.io/en/latest/pdfsecurity.html).

**Encryption and PDF/A**
- OCRmyPDF "cannot remove passwords from PDFs" and points to `qpdf --decrypt --password=...`. "passwords may not be set on PDF/A files". Certificate-encrypted PDFs cannot be opened — [OCRmyPDF PDF security](https://ocrmypdf.readthedocs.io/en/latest/pdfsecurity.html).

**Size is not guaranteed to shrink**
- "Despite optimizations, OCRmyPDF might still increase the overall file size." `-O1` (default) is lossless; `-O2` and `-O3` are lossy (pngquant quantization; JBIG2 if an encoder is installed) — [OCRmyPDF optimizer docs](https://ocrmypdf.readthedocs.io/en/latest/optimizer.html).
- One user reported a 26× size increase with page images — [OCRmyPDF issue #940 (via search)](https://github.com/jbarlow83/OCRmyPDF/issues/940).

**PDF/A validation (veraPDF)**
- veraPDF is GPLv3+/MPLv2+, needs Java 8+, and supports unattended install — [veraPDF docs](https://docs.verapdf.org/install/).
- The veraPDF corpus is CC BY 4.0. It covers PDF/A-1a/1b/2a/2b/2u/3a/3b/3u/4/4e/4f, PDF/UA-1 and -2, and ISO 32000-1/-2 files, and includes "Isartor test files" (it complements the Isartor and BFO PDF/A-2 suites). "all test files are atomic" and self-documented via outlines — [veraPDF-corpus](https://github.com/veraPDF/veraPDF-corpus).

**XFA**
- Vendor sources say XFA was deprecated in PDF 2.0 (ISO 32000-2:2017), is not permitted in PDF/A, and has limited support outside Adobe (Chrome and most mobile viewers lack it) — [Datalogics on XFA deprecation](https://www.datalogics.com/xfa-form-deprecation-what-it-means-and-what-to-do). This is a vendor source; the ISO text itself was not checked.

**Test corpora**
- **SafeDocs CC-MAIN-2021-31-PDF-UNTRUNCATED:** about 7.9 M unique PDFs in 7,933 ZIPs, nearly 8 TB uncompressed. It re-fetches complete PDFs because Common Crawl truncates at 1 MB. Built by NASA JPL for DARPA SafeDocs with the PDF Association CTO; the paper is Allison et al., "Building a Wide Reach Corpus for Secure Parser Development" (LangSec 2020). It is modelled on GovDocs1 packaging — [Digital Corpora](https://digitalcorpora.org/corpora/file-corpora/cc-main-2021-31-pdf-untruncated/).
- **Govdocs1** is hosted at Digital Corpora with a statistical report — [Govdocs1](https://digitalcorpora.org/corpora/file-corpora/files/).
- **pdf.js** `test/test_manifest.json` has **1,567 test entries, 528 of them `"link": true`** (fetched from external URLs) as of 2026-12-12 — [pdf.js test manifest](https://github.com/mozilla/pdf.js/blob/master/test/test_manifest.json).
- For fuzzing, see the OSS-Fuzz coverage list in Q5 — [OSS-Fuzz projects](https://github.com/google/oss-fuzz/tree/master/projects).

**Poppler signing bugs**
- CVE-2026-131845 (TOCTOU yielding "valid signatures over altered content") shows that signing must operate on an immutable snapshot of the file — [NVD CVE-2026-131845](https://nvd.nist.gov/vuln/detail/CVE-2026-131845).

### Inferences
**A "trust pipeline" for every write operation**
1. **Pre-flight classification.** Read-only; can use qpdf `--json`, `--is-encrypted` and `--requires-password`, or pikepdf/pypdfium2.
   - Encrypted? With or without a user password? Certificate-encrypted?
   - Signed? Look for /Sig fields with /ByteRange, and for DocMDP/certification signatures.
   - PDF/A claim? Check XMP `pdfaid:part`/`conformance`.
   - XFA present? Check `/AcroForm /XFA`.
   - JavaScript or embedded files? Incremental-update count? Damaged xref (qpdf exit 2/3 on `--check`)?
2. **Policy gates.**
   - **Signed:** refuse destructive operations by default. Offer either (a) "incremental-only" operations through pyHanko-style appending, or (b) an explicit "this will invalidate N signatures" confirmation, following OCRmyPDF's model.
   - **PDF/A:** warn that the result may lose conformance unless it is re-validated with veraPDF. Never encrypt PDF/A.
   - **XFA:** warn that most open-source engines will drop or ignore dynamic XFA.
   - **Certificate-encrypted:** read-only.
3. **Write to a temp file in the same directory/volume**, so the final rename is atomic on NTFS. Never overwrite in place. Default to new filenames (`name (compressed).pdf`). If in-place replace is requested, emulate qpdf's model: keep the original as a backup until verification passes. The Win32 APIs for atomic replace (`ReplaceFileW` / `MoveFileExW` with `MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH`) were not sourced here; verify them.
4. **Post-write verification:**
   - `qpdf --check` (accept 0; treat 3 as "inspect"; reject 2).
   - Open and render **every page** with a second, independent engine (e.g., PDFium if MuPDF or Ghostscript wrote the file) at low DPI. Fail on any exception or timeout.
   - Assert the same page count and page boxes or rotation, unless the operation intends to change them.
   - Compare extracted text per page before and after, to catch font or encoding loss from Ghostscript rewrites and OCR-layer changes. Allow tolerance for OCR'd output.
   - Optionally compare a perceptual image diff of rasterized pages for "lossless" operations.
   - Run veraPDF when PDF/A is claimed.
   - **Keep the original if the output is larger or not meaningfully smaller** (OCRmyPDF documents that growth happens).
5. **Repair as an explicit, separately-verified operation.** Try a cascade (qpdf recovery, then `mutool clean`, then Ghostscript rewrite, then PDFium re-save) and show the user what changed, because recovery is heuristic ("don't work on all files"). Prefer the least-transformative repair; Ghostscript re-distills the whole file and is the most lossy.
6. **Huge files and pathological inputs.** Stream to disk rather than memory. Enforce Job Object memory caps and timeouts per engine; CVE-2026-147285 shows that a small crafted file can force huge allocations. Run page-parallel work in bounded worker pools.
7. **Regression testing.**
   - Build a local corpus: the pdf.js manifest PDFs, the veraPDF corpus (CC BY 4.0, with expected pass/fail per file), a sampled subset of SafeDocs/Govdocs1 (e.g., 10–50k files stratified by producer and size), plus signed, encrypted, XFA, PDF/A and huge-file fixtures.
   - Run every operation through the verification pipeline in CI and track crash, timeout and verification-failure rates per engine version before upgrading engines.
   - Fuzz your own glue code (e.g., Atheris for Python wrappers); upstream engines are already in OSS-Fuzz.
8. **Provenance and transparency.** Log every engine and version used, and every option. Never silently downgrade images (lossy JBIG2 or JPEG quality) without an explicit user choice; OCRmyPDF keeps lossy optimization opt-in at `-O2`/`-O3`.

### Gaps
- No primary source was found that formally enumerates "PDF tool reliability best practices". The pipeline above is synthesized from tool documentation (qpdf, OCRmyPDF, pyHanko, veraPDF) and engineering inference.
- pikepdf/qpdf documentation was not found explicitly stating that saving a signed PDF invalidates signatures. It follows from the ByteRange mechanism (pyHanko) and qpdf's statement about `--remove-restrictions`.
- Whether OCRmyPDF's optimizer keeps the original image when the optimized one is larger is not stated on its optimizer page. Treat "keep original if larger" as our own policy.
- SafeDocs corpus license and terms are deferred to Common Crawl's terms (the Digital Corpora page has a separate Terms of Use that was not read). Govdocs1's file count was not retrieved.
- The ISO 32000-2 text on XFA deprecation and the PDF Association's own guidance were not accessed; current claims rely on vendor sources.
