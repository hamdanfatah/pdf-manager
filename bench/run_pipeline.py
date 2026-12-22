"""Run the app's own compression pipeline over a corpus folder, every mode, and log the decisions.

Runs in the APP venv (it imports pdfm). Output files land next to the inputs as
"<name> (<mode>).pdf"; score them afterwards with eval_pipeline.py.

Usage:  .venv\\Scripts\\python -X utf8 bench\\run_pipeline.py <folder> [lossless,balanced,max]
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pdfm import compress  # noqa: E402


def main() -> None:
    folder = Path(sys.argv[1])
    modes = (sys.argv[2] if len(sys.argv) > 2 else "lossless,balanced,max").split(",")
    for f in sorted(folder.glob("*.pdf")):
        if "(" in f.name:   # skip outputs of an earlier run
            continue
        for mode in modes:
            try:
                r = compress.compress(f, mode=mode, suffix=f" ({mode})")
            except Exception:
                traceback.print_exc()
                continue
            print(f"{f.name:28s} {mode:8s} {r['status']:7s} {r['size_in'] / 1024:8.1f} KB -> "
                  f"{r.get('size_out', 0) / 1024:8.1f} KB  x{r.get('ratio', 0):5.1f}  "
                  f"{r['duration_s']:5.1f}s  lossy={r.get('lossy')}", flush=True)
            for u in r.get("units", []):
                print("      ", u["pages"], u["kind"], "->", u["action"])
            for g in r.get("gates", []):
                print("      ", "OK  " if g["passed"] else "FAIL", g["name"], "-", g["detail"][:160])
            for w in r.get("warnings", []):
                print("       WARN", w[:220])
            if r["status"] != "ok":
                print("       REASON", r.get("reason"))


if __name__ == "__main__":
    main()
