"""Render engine: beat-synced transitions + parallel chunked encoding.

  python render.py stills <out_dir> <t1,t2,...>     (seconds)  -> PNGs
  python render.py clip <out.mp4> <t0> <t1>                    -> short preview (no audio)
  python render.py full <out_video.mp4> [workers]              -> whole film (no audio)
"""
import bisect
import math
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import timeline as TL
from common import BEAT, FPS, H, W, e_in, e_io, e_out, flash, hblur, punch, to_u8

PRE = {"cut": 0, "flash": 0, "push": 9, "slide": 7}
POST = {"cut": 0, "flash": 10, "push": 11, "slide": 7}


class Engine:
    def __init__(self):
        self.specs, self.total = TL.build()
        self.objs = [TL.make(s) for s in self.specs]
        self.starts = [s["start"] for s in self.specs]
        rng = np.random.default_rng(7)
        self.noise = [((rng.random((H, W, 3), dtype=np.float32) - 0.5) * (1.4 / 255)) for _ in range(3)]
        self.dir, d = {}, 1
        for i, o in enumerate(self.objs):
            if o.trans == "slide":
                self.dir[i] = d
                d = -d

    def scene_frame(self, i, F):
        o = self.objs[i]
        img = o.render(F - self.starts[i])
        if o.pulse:
            img = punch(img, 1 + 0.008 * math.exp(-(F % BEAT) / 3.0))
        return img

    def frame(self, F):
        i = bisect.bisect_right(self.starts, F) - 1
        if i + 1 < len(self.objs):
            nt = self.objs[i + 1].trans
            if PRE[nt] and self.starts[i + 1] - F <= PRE[nt]:
                return self.transition(i, i + 1, F)
        if i > 0 and F - self.starts[i] < POST[self.objs[i].trans]:
            return self.transition(i - 1, i, F)
        return self.scene_frame(i, F)

    def transition(self, ia, ib, F):
        kind = self.objs[ib].trans
        p = F - self.starts[ib]
        if kind in ("cut", "flash"):
            img = self.scene_frame(ib, F)
            if kind == "flash":
                img = punch(img, 1 + 0.05 * math.exp(-p / 4.0))
                flash(img, 0.42 * math.exp(-p / 2.6))
            return img
        n = PRE[kind] + POST[kind]
        t = (p + PRE[kind]) / n
        a = self.scene_frame(ia, F)
        b = self.scene_frame(ib, F)
        if kind == "push":
            u = e_io(t)
            a = punch(a, 1 + 0.08 * e_in(t, 2))
            b = punch(b, 0.93 + 0.07 * e_out(t, 3))
            return a * (1 - u) + b * u
        d = self.dir.get(ib, 1)
        D = W * e_io(t)
        out = np.zeros_like(a)
        shift_into(out, a, int(round(-d * D)))
        shift_into(out, b, int(round(d * (W - D))))
        v = W * (e_io(min(1.0, t + 0.5 / n)) - e_io(max(0.0, t - 0.5 / n)))
        return hblur(out, v * 0.85)


def shift_into(dst, src, s):
    if s >= W or s <= -W:
        return
    if s >= 0:
        dst[:, s:] = src[:, :W - s]
    else:
        dst[:, :W + s] = src[:, -s:]


FFMPEG_V = ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-threads", "3",
            "-x264-params", "keyint=60:min-keyint=30"]


def encode(path, frames, eng):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-"] + FFMPEG_V + [str(path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for F in frames:
        p.stdin.write(to_u8(eng.frame(F), eng.noise[F % 3]).tobytes())
    p.stdin.close()
    return p.wait()


def work(args):
    ci, f0, f1, path = args
    t = time.time()
    eng = Engine()
    rc = encode(path, range(f0, f1), eng)
    return ci, rc, f1 - f0, time.time() - t


def main():
    mode = sys.argv[1]
    if mode == "stills":
        out = Path(sys.argv[2])
        out.mkdir(parents=True, exist_ok=True)
        eng = Engine()
        from PIL import Image
        for ts in sys.argv[3].split(","):
            F = int(round(float(ts) * FPS))
            t = time.time()
            img = to_u8(eng.frame(F), eng.noise[0])
            Image.fromarray(img).save(out / f"t{float(ts):07.2f}.png")
            print(ts, f"{(time.time() - t) * 1000:.0f} ms")
    elif mode == "clip":
        eng = Engine()
        f0, f1 = int(float(sys.argv[3]) * FPS), int(float(sys.argv[4]) * FPS)
        t = time.time()
        rc = encode(Path(sys.argv[2]), range(f0, f1), eng)
        print("rc", rc, f"{(f1 - f0) / (time.time() - t):.1f} fps")
    elif mode == "full":
        out = Path(sys.argv[2])
        nw = int(sys.argv[3]) if len(sys.argv) > 3 else 10
        _, total = TL.build()
        nchunks = nw * 2
        size = math.ceil(total / nchunks)
        tmp = out.parent / "chunks"
        tmp.mkdir(exist_ok=True)
        jobs = [(i, i * size, min(total, (i + 1) * size), tmp / f"c{i:03d}.mp4") for i in range(nchunks) if i * size < total]
        t = time.time()
        with Pool(nw) as pool:
            for ci, rc, n, dt in pool.imap_unordered(work, jobs):
                print(f"chunk {ci:2d}: {n} frames in {dt:5.1f}s rc={rc}", flush=True)
                if rc:
                    raise SystemExit("encode failed")
        lst = tmp / "list.txt"
        lst.write_text("".join(f"file '{j[3].name}'\n" for j in jobs))  # relative to list.txt
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                        str(out)], check=True)
        print("video done", out, f"{time.time() - t:.0f}s")


if __name__ == "__main__":
    main()
