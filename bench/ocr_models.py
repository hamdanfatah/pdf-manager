"""Compare Tesseract tessdata_fast vs tessdata_best (ind+eng) on the scan corpus.

Measures CER/WER against ground truth, number-token recall, and seconds/page
(single-threaded, OMP_THREAD_LIMIT=1), answering report open question #5.

Usage: python -I ocr_models.py <corpus_dir>
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2
import pypdfium2 as pdfium

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_bench import TESS, ENG, norm, score_text  # noqa: E402


def main() -> None:
    corpus = Path(sys.argv[1])
    gt = json.loads((corpus / "ground_truth.json").read_text(encoding="utf-8"))
    env = os.environ.copy()
    env["OMP_THREAD_LIMIT"] = "1"
    rows = []
    with tempfile.TemporaryDirectory() as td:
        pages = []
        for name, doc in gt.items():
            if doc["kind"] != "scan":
                continue
            pdf = pdfium.PdfDocument(str(corpus / name))
            for i in range(len(pdf)):
                arr = pdf[i].render(scale=300 / 72, grayscale=True).to_numpy()
                png = Path(td) / f"{Path(name).stem}_{i}.png"
                cv2.imwrite(str(png), arr[..., 0] if arr.ndim == 3 else arr)
                pages.append((name, png, doc["pages"][i]))
            pdf.close()
        for model in ("fast", "best"):
            tot_chars = tot_err = 0.0
            nums_hit = nums_tot = 0
            t0 = time.perf_counter()
            for name, png, text in pages:
                r = subprocess.run([str(TESS), str(png), "stdout", "-l", "ind+eng", "--tessdata-dir",
                                    str(ENG / "tesseract" / f"tessdata_{model}")],
                                   capture_output=True, env=env, creationflags=0x08000000)
                s = score_text(text, r.stdout.decode("utf-8", errors="replace"))
                n = len(norm(text))
                tot_chars += n
                tot_err += s["cer"] * n
                nums_hit += s["num_hit"]
                nums_tot += s["num_total"]
            dt = time.perf_counter() - t0
            rows.append({"model": model, "pages": len(pages), "cer": tot_err / tot_chars,
                         "num_recall": f"{nums_hit}/{nums_tot}", "sec_per_page": dt / len(pages)})
    for r in rows:
        print(f"{r['model']:5s} pages={r['pages']}  CER={r['cer']:.4f}  numbers={r['num_recall']}  "
              f"{r['sec_per_page']:.2f} s/page (1 thread)")


if __name__ == "__main__":
    main()
