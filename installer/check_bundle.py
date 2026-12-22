"""Static check of a built bundle: every DLL that any .exe/.dll/.pyd imports must be shipped
in the bundle or be part of Windows itself.

This catches the classic "works on my machine" failure: a binary that needs a file which this
PC happens to have (for example msvcp140.dll from a Visual C++ Redistributable installed by
another program) but a colleague's fresh Windows does not. Tests on this machine cannot catch
it, because the loader finds the file in System32 here.

A DLL counts as shipped when it sits where the Windows loader or the package will look:
  * next to the importing file;
  * for files of the Python runtime and its packages: in the bundled Python folder, which is
    the application directory of every Python process (engines are separate processes and
    only see their own folder);
  * for files in site-packages: anywhere in the same top-level package, or in a "*.libs"
    folder (delvewheel-style vendored libraries).
A DLL counts as part of Windows when System32 has it and its ProductName is the Windows
operating system or the .NET Framework that ships with Windows 10/11. API sets
(api-ms-win-*, ext-ms-*) are resolved by the loader and always count as Windows.

Usage:  .venv\\Scripts\\python installer\\check_bundle.py <bundle folder>
Exit code 0 when everything resolves, 1 otherwise.
"""
from __future__ import annotations

import os
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import pefile

SYSTEM32 = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32"
# propsys.dll (Windows Property System, used by the stdlib _wmi module) carries the product
# name "Windows Search" but ships with every Windows 10/11.
OS_PRODUCTS = ("Operating System", ".NET Framework", "Windows® Search")


def imports(path: Path) -> set[str]:
    pe = pefile.PE(str(path), fast_load=True)
    try:
        pe.parse_data_directories(directories=[
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"]])
        names = set()
        for attr in ("DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT"):
            for entry in getattr(pe, attr, []) or []:
                names.add(entry.dll.decode("ascii", errors="replace").lower())
        return names
    finally:
        pe.close()


@lru_cache(maxsize=None)
def product_name(path: Path) -> str:
    pe = pefile.PE(str(path), fast_load=True)
    try:
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
        for info in getattr(pe, "FileInfo", None) or []:
            for entry in info:
                if getattr(entry, "Key", b"") != b"StringFileInfo":
                    continue
                for table in entry.StringTable:
                    value = table.entries.get(b"ProductName")
                    if value:
                        return value.decode("utf-8", errors="replace")
        return ""
    finally:
        pe.close()


def windows_component(name: str) -> bool:
    if name.startswith(("api-ms-win-", "ext-ms-")):
        return True
    path = SYSTEM32 / name
    return path.is_file() and any(p in product_name(path) for p in OS_PRODUCTS)


def main() -> int:
    root = Path(sys.argv[1]).resolve()
    py_dir = root / "python"
    site = py_dir / "Lib" / "site-packages"
    pes = [p for p in root.rglob("*") if p.suffix.lower() in (".exe", ".dll", ".pyd") and p.is_file()]
    where: dict[str, list[Path]] = defaultdict(list)
    for p in pes:
        where[p.name.lower()].append(p.parent)

    def shipped(importer: Path, name: str) -> bool:
        for d in where.get(name, []):
            if d == importer.parent:
                return True
            if d == py_dir and py_dir in importer.parents:
                return True
            if site in importer.parents and site in d.parents:
                top_imp = importer.relative_to(site).parts[0]
                top_dll = d.relative_to(site).parts[0]
                if top_dll == top_imp or top_dll.endswith(".libs"):
                    return True
        return False

    problems, n_imports, not_pe = [], 0, []
    from_windows: set[str] = set()
    for p in sorted(pes):
        try:
            names = imports(p)
        except pefile.PEFormatError:
            not_pe.append(p)           # e.g. a data file that happens to end in .dll
            continue
        for name in sorted(names):
            n_imports += 1
            if shipped(p, name):
                continue
            if windows_component(name):
                from_windows.add(name)
                continue
            reason = "tidak ada di bundle maupun di Windows"
            if (SYSTEM32 / name).is_file():
                reason = f"hanya ada di System32 mesin ini ({product_name(SYSTEM32 / name) or 'tanpa ProductName'})"
            problems.append(f"{p.relative_to(root)} -> {name}: {reason}")

    print(f"{len(pes)} file PE diperiksa, {n_imports} impor DLL")
    print(f"DLL dari Windows yang dipakai ({len(from_windows)}): {', '.join(sorted(n for n in from_windows if not n.startswith(('api-ms-', 'ext-ms-'))))}")
    for p in not_pe:
        print(f"bukan file PE (diabaikan): {p.relative_to(root)}")
    if problems:
        print(f"\n{len(problems)} impor TIDAK terpenuhi di Windows yang bersih:")
        for line in problems:
            print("  " + line)
        return 1
    print("Semua impor DLL terpenuhi oleh bundle atau oleh Windows.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
