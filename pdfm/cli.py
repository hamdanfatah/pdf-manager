"""Command line interface.

    pdfm compress laporan.pdf --mode max
    pdfm merge a.pdf b.pdf c.pdf --name gabungan
    pdfm split buku.pdf --mode bookmarks
    pdfm ocr scan.pdf --lang ind+eng --pdfa true
    pdfm info file.pdf
    pdfm ops                       (list operations and their parameters)

Positional files become ``src`` (one file) or ``inputs`` (operations that take
several). Every other parameter is ``--name value``; booleans accept
true/false/ya/tidak, lists/dicts accept JSON.
"""
from __future__ import annotations

import json
import sys
import threading

from . import api, __version__

MULTI = {"merge", "images_to_pdf"}


def _coerce(value: str, default):
    if isinstance(default, bool):
        v = value.strip().lower()
        if v in ("1", "true", "ya", "yes", "y", "on"):
            return True
        if v in ("0", "false", "tidak", "no", "n", "off"):
            return False
        raise api.ParamError(f"Nilai boolean tidak valid: {value}")
    if isinstance(default, int):
        return int(value)
    if isinstance(default, float):
        return float(value)
    if isinstance(default, (list, dict)) or (default is None and value[:1] in "[{"):
        return json.loads(value)
    return value


def parse(argv: list[str]) -> tuple[str, dict]:
    op, rest = argv[0], argv[1:]
    if op not in api.OPERATIONS:
        raise api.ParamError(f"Operasi tidak dikenal: {op}. Jalankan 'pdfm ops' untuk daftar operasi.")
    sig = api.signature(op)
    params: dict = {}
    files: list[str] = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a.startswith("--"):
            key = a[2:].replace("-", "_")
            if "=" in key:
                key, val = key.split("=", 1)
            else:
                if i + 1 >= len(rest):
                    raise api.ParamError(f"Nilai untuk --{key} belum diisi")
                val = rest[i + 1]
                i += 1
            if key not in sig:
                raise api.ParamError(f"Parameter tidak dikenal untuk {op}: --{key}")
            params[key] = _coerce(val, sig[key])
        else:
            files.append(a)
        i += 1
    if files:
        if op in MULTI:
            params["inputs"] = files
        elif len(files) == 1:
            params["src"] = files[0]
        else:
            raise api.ParamError(f"{op} hanya menerima satu file")
    return op, params


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    if argv[0] in ("--version", "version"):
        print(f"PDF Manager {__version__}")
        return 0
    if argv[0] == "ops":
        for name in api.OPERATIONS:
            sig = ", ".join(f"{k}={v!r}" for k, v in api.signature(name).items())
            print(f"{name}: {sig}")
        return 0
    try:
        op, params = parse(argv)
    except (api.ParamError, ValueError) as e:
        print(f"Kesalahan: {e}", file=sys.stderr)
        return 2

    def progress(f: float, msg: str) -> None:
        print(f"\r[{f * 100:5.1f}%] {msg[:100]:<100}", end="", file=sys.stderr, flush=True)

    cancel = threading.Event()
    try:
        report = api.dispatch(op, params, progress=progress, cancel=cancel)
    except KeyboardInterrupt:
        cancel.set()
        print("\nDibatalkan.", file=sys.stderr)
        return 130
    except BaseException as e:  # noqa: BLE001
        code, msg = api.classify_error(e)
        print(f"\nGagal ({code}): {msg}", file=sys.stderr)
        return 1
    print(file=sys.stderr)
    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    return 0 if report.get("status") in ("ok", "no_gain") else 1


if __name__ == "__main__":
    sys.exit(main())
