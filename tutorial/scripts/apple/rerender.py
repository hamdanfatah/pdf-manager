"""Re-render one frame range of the film into sub-chunks and splice them into chunks/list.txt.

Usage: python rerender.py <chunk_index> <parts>   (chunk sizes as in `render.py full ... 10`)
"""
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import render
import timeline as TL

if __name__ == "__main__":
    ci, parts = int(sys.argv[1]), int(sys.argv[2])
    _, total = TL.build()
    size = math.ceil(total / 20)
    f0, f1 = ci * size, min(total, (ci + 1) * size)
    step = math.ceil((f1 - f0) / parts)
    tmp = Path("chunks")
    jobs = [(k, a, min(f1, a + step), tmp / f"c{ci:03d}_{k}.mp4") for k, a in enumerate(range(f0, f1, step))]
    with Pool(parts) as pool:
        for k, rc, n, dt in pool.imap_unordered(render.work, jobs):
            print(f"part {k}: {n} frames in {dt:.1f}s rc={rc}", flush=True)
            if rc:
                raise SystemExit("encode failed")
    names = [f"c{i:03d}.mp4" for i in range(20) if i * size < total]
    i = names.index(f"c{ci:03d}.mp4")
    names[i:i + 1] = [j[3].name for j in jobs]
    (tmp / "list.txt").write_text("".join(f"file '{n}'\n" for n in names))
    print("list.txt now has", len(names), "entries")
