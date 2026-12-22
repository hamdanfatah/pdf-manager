"""Score PDFs against the corpus ground truth (Tesseract best, 300 dpi), the same metric as run_bench.py.

Runs in the BENCH venv (bench/requirements.txt). Every PDF in <folder> whose name starts with a
corpus document name is scored: the original and each "<name> (<mode>).pdf".

Usage:  python -I eval_pipeline.py <corpus_dir_with_ground_truth.json> <folder>
"""
from __future__ import annotations

import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_bench as rb  # noqa: E402


def main() -> None:
    gt = json.loads((Path(sys.argv[1]) / "ground_truth.json").read_text(encoding="utf-8"))
    folder = Path(sys.argv[2])
    with ThreadPoolExecutor(8) as pool:
        for f in sorted(folder.glob("*.pdf")):
            stem = f.stem.split(" (")[0]
            doc = gt.get(stem + ".pdf") or gt.get(stem)
            if doc is None:
                continue
            with tempfile.TemporaryDirectory() as td:
                pngs = []
                for i, arr in enumerate(rb.render_gray(f, rb.EVAL_DPI)):
                    p = Path(td) / f"p{i}.png"
                    cv2.imwrite(str(p), arr)
                    pngs.append(p)
                texts = list(pool.map(rb.tesseract_png, pngs))
            hit = tot = 0
            missing = []
            for g, o in zip(doc["pages"], texts):
                s = rb.score_text(g, o)
                hit += s["num_hit"]
                tot += s["num_total"]
                ocr_nums = rb.num_tokens(o)
                for t in rb.num_tokens(g):
                    if t in ocr_nums:
                        ocr_nums.remove(t)
                    else:
                        missing.append(t)
            chars = sum(len(rb.norm(g)) for g in doc["pages"])
            cer = sum(rb.score_text(g, o)["cer"] * len(rb.norm(g)) for g, o in zip(doc["pages"], texts))
            print(f"{f.name:44s} CER {cer / max(1, chars):.4f}  num {hit}/{tot}  missing={missing}", flush=True)


if __name__ == "__main__":
    main()
