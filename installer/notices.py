"""Write THIRD-PARTY-NOTICES.txt into a built bundle: every component that ships, its version,
its license, and where the full license text sits inside the installed folder.

The Python package list is read from the bundle itself (the *.dist-info folders pip wrote), so it
always matches what is shipped.

Usage:  python installer\\notices.py <bundle folder> <python version>
"""
from __future__ import annotations

import email.parser
import sys
from pathlib import Path

ENGINES = [
    ("qpdf", "12.4.3", "Apache-2.0", "engines\\qpdf\\COPYRIGHT.txt",
     "https://github.com/qpdf/qpdf"),
    ("Microsoft Visual C++ runtime (salinan dari distribusi qpdf, juga untuk jbig2enc)", "14.52",
     "Microsoft Visual C++ Redistributable", "engines\\qpdf\\bin\\*140*.dll, engines\\jbig2enc\\*140*.dll", "https://learn.microsoft.com/cpp/windows/redistributing-visual-cpp-files"),
    ("Tesseract OCR (build UB Mannheim)", "5.5.3", "Apache-2.0", "engines\\tesseract\\LICENSE",
     "https://github.com/tesseract-ocr/tesseract"),
    ("Model Tesseract tessdata_best / tessdata_fast / osd", "4.1", "Apache-2.0", "engines\\tesseract\\LICENSE",
     "https://github.com/tesseract-ocr/tessdata_best"),
    ("jbig2enc", "0.32", "Apache-2.0", "engines\\jbig2enc\\COPYING", "https://github.com/agl/jbig2enc"),
    ("Liberation Fonts", "2.1.5", "SIL Open Font License 1.1", "pdfm\\fonts\\LICENSE",
     "https://github.com/liberationfonts/liberation-fonts"),
]

# Libraries inside the Tesseract build (MSYS2 mingw-w64 packages). Licenses as published by
# each upstream project; the source of every package is available from MSYS2.
TESSERACT_LIBS = [
    ("Leptonica", "BSD-2-Clause"), ("libarchive", "BSD-2-Clause"), ("libb2 (BLAKE2)", "CC0-1.0"),
    ("Brotli", "MIT"), ("bzip2", "bzip2-1.0.6"), ("cairo", "LGPL-2.1 atau MPL-1.1"),
    ("curl / libcurl", "curl"), ("libdatrie", "LGPL-2.1-or-later"), ("libdeflate", "MIT"),
    ("Expat", "MIT"), ("libffi", "MIT"), ("Fontconfig", "HPND / MIT"),
    ("FreeType", "FTL atau GPL-2.0"), ("GNU FriBidi", "LGPL-2.1-or-later"),
    ("GCC runtime (libgcc, libstdc++)", "GPL-3.0 dengan GCC Runtime Library Exception"),
    ("GIFLIB", "MIT"), ("GLib / GIO / GObject / GModule", "LGPL-2.1-or-later"),
    ("Graphite2", "LGPL-2.1-or-later atau MPL-2.0"), ("HarfBuzz", "MIT"),
    ("GNU libiconv", "LGPL-2.1-or-later"), ("ICU", "Unicode-3.0"),
    ("GNU libidn2", "LGPL-3.0-or-later atau GPL-2.0-or-later"), ("gettext libintl", "LGPL-2.1-or-later"),
    ("JBIG-KIT (libjbig)", "GPL-2.0-or-later"), ("libjpeg-turbo", "IJG / BSD-3-Clause / Zlib"),
    ("LERC", "Apache-2.0"), ("LZ4", "BSD-2-Clause"), ("XZ Utils (liblzma)", "0BSD"),
    ("OpenJPEG", "BSD-2-Clause"), ("Pango", "LGPL-2.1-or-later"), ("PCRE2", "BSD-3-Clause"),
    ("pixman", "MIT"), ("libpng", "libpng-2.0"), ("libpsl", "MIT"),
    ("libwebp / libsharpyuv", "BSD-3-Clause"), ("libssh2", "BSD-3-Clause"),
    ("libthai", "LGPL-2.1-or-later"), ("LibTIFF", "libtiff"),
    ("GNU libunistring", "LGPL-3.0-or-later atau GPL-2.0-or-later"),
    ("winpthreads", "MIT / BSD-3-Clause"), ("Zstandard", "BSD-3-Clause"), ("zlib", "Zlib"),
]


def package_rows(site: Path) -> list[tuple[str, str, str, str]]:
    rows = []
    for meta in sorted(site.glob("*.dist-info/METADATA")):
        msg = email.parser.Parser().parsestr(meta.read_text(encoding="utf-8", errors="replace"), headersonly=True)
        lic = msg.get("License-Expression") or ""
        if not lic:
            classifiers = [c.split("::")[-1].strip() for c in msg.get_all("Classifier") or []
                           if c.startswith("License ::")]
            raw = (msg.get("License") or "").strip()
            lic = "; ".join(classifiers) or (raw.splitlines()[0][:60] if raw else "lihat folder dist-info")
        folder = meta.parent.relative_to(site.parent.parent.parent)
        rows.append((msg["Name"], msg["Version"], lic, f"{folder}"))
    return rows


def main() -> None:
    root, py_version = Path(sys.argv[1]), sys.argv[2]
    site = root / "python" / "Lib" / "site-packages"
    out = ["PDF Manager - komponen pihak ketiga",
           "=" * 38, "",
           "PDF Manager menyertakan perangkat lunak berikut. Setiap komponen tetap memakai lisensinya",
           "sendiri; teks lengkap lisensinya ada di lokasi yang disebut, relatif terhadap folder instalasi.",
           "Ghostscript TIDAK disertakan.", "",
           "Python", "------",
           f"CPython {py_version} (paket embeddable resmi python.org) - Python Software Foundation License",
           "  teks lisensi: python\\LICENSE.txt   sumber: https://www.python.org/", "",
           "Engine dan font", "---------------"]
    for name, ver, lic, where, src in ENGINES:
        out += [f"{name} {ver} - {lic}", f"  teks lisensi: {where}   sumber: {src}"]
    out += ["", "Pustaka di dalam build Tesseract (engines\\tesseract\\*.dll)",
            "-" * 58,
            "Paket MSYS2 mingw-w64, tidak diubah. Lisensi menurut proyek hulu masing-masing; kode sumber",
            "setiap paket tersedia di https://packages.msys2.org/ dan dari proyek hulunya.",
            "Tesseract berjalan sebagai proses terpisah; PDF Manager tidak menautkan pustaka ini."]
    out += [f"  {name} - {lic}" for name, lic in TESSERACT_LIBS]
    rows = package_rows(site)
    out += ["", f"Paket Python ({len(rows)}, di python\\Lib\\site-packages)", "-" * 50,
            "Teks lisensi tiap paket ada di folder *.dist-info miliknya (biasanya subfolder licenses)."]
    width = max(len(f"{n} {v}") for n, v, _, _ in rows)
    out += [f"  {f'{n} {v}':<{width}}  {lic}" for n, v, lic, _ in rows]
    (root / "THIRD-PARTY-NOTICES.txt").write_text("\r\n".join(out) + "\r\n", encoding="utf-8-sig")
    print(f"THIRD-PARTY-NOTICES.txt: {len(ENGINES)} engine/font, {len(TESSERACT_LIBS)} pustaka Tesseract, "
          f"{len(rows)} paket Python")


if __name__ == "__main__":
    main()
