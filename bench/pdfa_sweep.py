"""PDF/A conversion success with and without Ghostscript over every PDF under the given folders.

Runs in the APP venv (it imports pdfm). Pass 1 hides Ghostscript from the app, so only the
internal OCRmyPDF backend is used. Every file that fails is retried with Ghostscript visible,
to show how many conversions Ghostscript actually rescues. Nothing is written next to the
inputs: each conversion runs in its own temporary folder.

Skipped: files under a folder named "sec" (encrypted samples) and earlier PDF/A outputs.

Usage:  .venv\\Scripts\\python -X utf8 bench\\pdfa_sweep.py <folder> [<folder> ...] [--levels 2,1]
"""
from __future__ import annotations

import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pdfm import engines, ops  # noqa: E402


def run(f: Path, level: str) -> tuple:
    with tempfile.TemporaryDirectory() as d:
        t = time.perf_counter()
        try:
            r = ops.to_pdfa(f, level=level, out_dir=d)
            return ("ok", r.get("pdfa_backend"), round(time.perf_counter() - t, 1), "")
        except Exception as e:  # noqa: BLE001 - every failure is a result here
            return ("GAGAL", None, round(time.perf_counter() - t, 1), str(e)[:300])


def main() -> None:
    args = sys.argv[1:]
    levels = ["2", "1"]
    if "--levels" in args:
        i = args.index("--levels")
        levels = args[i + 1].split(",")
        del args[i:i + 2]
    files = sorted({p for a in args for p in Path(a).rglob("*.pdf")
                    if "sec" not in p.parts and "PDF-A" not in p.name})
    print(f"{len(files)} file sampel")

    real_have = engines.have
    for level in levels:
        engines.have = lambda name: False if name == "ghostscript" else real_have(name)
        try:
            with ThreadPoolExecutor(4) as ex:
                res = dict(zip(files, ex.map(lambda f: run(f, level), files)))
        finally:
            engines.have = real_have
        fails = [f for f, r in res.items() if r[0] != "ok"]
        print(f"\nPDF/A-{level}b tanpa Ghostscript: {len(files) - len(fails)}/{len(files)} berhasil")
        for f in fails:
            print(f"   GAGAL {f}: {res[f][3]}")
        if fails and real_have("ghostscript"):
            rescued = 0
            for f in fails:
                r = run(f, level)
                rescued += r[0] == "ok"
                print(f"   dengan Ghostscript -> {r[0]} {r[2]} s {r[3]}  [{f.name}]")
            print(f"   Ghostscript menyelamatkan {rescued}/{len(fails)}")


if __name__ == "__main__":
    main()
