"""Scene classes. Every scene renders a float32 RGB frame for a local frame index f (0 <= f < dur)."""
import math
from collections import OrderedDict
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from common import (BAR, BEAT, BLUE, DGRAY, G_BLUE, G_GREEN, G_SILVER, G_WARM, GRAY, GREEN, H, INK, SCRIM, SOFT,
                    TILE, W, Mip, Text, blit, card_layer, disc, e_back, e_in, e_io, e_out, flash, font, glow, hexf,
                    homography_3d, lerp, measure, place, prog, punch, ramp, ring, rr_alpha, spotlight)

HERE = Path(__file__).parent
SHOTS = HERE.parent / "shots"
ILLUS = HERE / "illus"
PURPLE = hexf("8C7BFF")
CYAN = hexf("64D2FF")

# ------------------------------------------------------------------ assets (lazy, small LRU caches)
_rgb, _mip, _sizes = OrderedDict(), OrderedDict(), {}


def _path(name):
    p = SHOTS / f"{name}.png"
    return p if p.exists() else ILLUS / f"{name}.png"


def rgb(name):
    if name not in _rgb:
        _rgb[name] = np.asarray(Image.open(_path(name)).convert("RGB"))
        while len(_rgb) > 6:
            _rgb.popitem(last=False)
    _rgb.move_to_end(name)
    return _rgb[name]


def size(name):
    if name not in _sizes:
        with Image.open(_path(name)) as im:
            _sizes[name] = im.size
    return _sizes[name]


def mip(name, rect=None, radius=12):
    key = (name, tuple(rect) if rect else None, radius)
    if key not in _mip:
        img = rgb(name)
        if rect:
            x0, y0, x1, y1 = (int(v) for v in rect)
            img = img[y0:y1, x0:x1]
        _mip[key] = Mip(card_layer(np.ascontiguousarray(img), radius))
        while len(_mip) > 8:
            _mip.popitem(last=False)
    _mip.move_to_end(key)
    return _mip[key]


def blank():
    return np.zeros((H, W, 3), np.float32)


# ------------------------------------------------------------------ text blocks with per-word animation
class TextBlock:
    """Wrapped text; words wrapped in *...* get the gradient. Per-word rise/blur reveal."""

    def __init__(self, text, size, style="Semibold Display", width=1600, color=INK, grad=None, track=0.0,
                 lh=1.12, align="left"):
        self.size, self.align, self.lh = size, align, size * lh
        marked = "*" in text
        toks, on = [], False
        for raw in text.split():
            g = on
            if raw.startswith("*"):
                g = on = True
                raw = raw[1:]
            if "*" in raw:
                raw = raw.replace("*", "")
                on = False
            toks.append((raw, g if marked else bool(grad)))
        space = font(size, style).getlength(" ") + track * size
        lines, cur, cw = [], [], 0.0
        for word, g in toks:
            ww = measure(word, size, style, track)
            nx = cw + (space if cur else 0.0)
            if cur and nx + ww > width:
                lines.append((cur, cw))
                cur, cw, nx = [], 0.0, 0.0
            cur.append((word, g, nx))
            cw = nx + ww
        if cur:
            lines.append((cur, cw))
        self.items, self.line_w = [], []
        for li, (ws, lw) in enumerate(lines):
            self.line_w.append(lw)
            gws = [(x, x + measure(w_, size, style, track)) for w_, g, x in ws if g]
            gspan = (min(a for a, _ in gws), max(b for _, b in gws)) if gws else None
            for w_, g, x in ws:
                self.items.append((Text(w_, size, style, color, grad if g else None, track, gspan=gspan, gx=x), x, li))
        self.n = len(lines)
        self.height = self.n * self.lh
        self.width = max(self.line_w) if self.line_w else 0.0

    def draw(self, dst, x, y, f, start=0, stagger=2, dur=16, rise=None, blur=0.0, alpha=1.0, out=None, out_dur=8,
             scale=1.0, cx=None, cy=None):
        rise = self.size * 0.35 if rise is None else rise
        for i, (t, wx, li) in enumerate(self.items):
            p = e_out(prog(f, start + i * stagger, dur))
            if p <= 0:
                break
            a = alpha * min(1.0, p * 1.5)
            dy = (1 - p) * rise
            if out is not None:
                q = e_in(prog(f, out, out_dur), 2)
                a *= 1 - q
                dy -= q * rise * 0.6
            off = self.line_w[li] / 2 if self.align == "center" else self.line_w[li] if self.align == "right" else 0
            blit(dst, t, x + wx - off, y + li * self.lh + dy, a, blur * (1 - p), scale, cx, cy)


def pill(label, size=32, icon=None, bg=(0.11, 0.11, 0.12), fg=SOFT, padx=30, h=None):
    """Rounded pill with optional check icon -> premultiplied float32 RGBA."""
    ss = 2
    f = font(size * ss, "Semibold Text")
    tw = f.getlength(label)
    ih = int(h or size * 2.1)
    icon_w = int(size * 1.3) if icon else 0
    w = int(tw / ss + padx * 2 + icon_w)
    im = Image.new("RGBA", (w * ss, ih * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * ss - 1, ih * ss - 1], ih * ss // 2, fill=tuple(int(c * 255) for c in bg) + (255,))
    x = padx * ss
    if icon == "check":
        r = int(size * 0.5 * ss)
        cy = ih * ss // 2
        d.ellipse([x, cy - r, x + 2 * r, cy + r], fill=(48, 209, 88, 255))
        d.line([x + r * 0.55, cy + r * 0.02, x + r * 0.9, cy + r * 0.38, x + r * 1.5, cy - r * 0.38],
               fill=(255, 255, 255, 255), width=int(size * 0.14 * ss), joint="curve")
        x += icon_w * ss
    asc, desc = f.getmetrics()
    d.text((x, (ih * ss - (asc + desc)) / 2), label, font=f, fill=tuple(int(c * 255) for c in fg) + (255,))
    a = np.asarray(im.resize((w, ih), Image.LANCZOS), np.float32) / 255
    out = a.copy()
    out[..., :3] *= a[..., 3:4]
    return out


def app_icon(sz=170):
    a = rr_alpha(sz, sz, int(sz * 0.23))
    rgbv = ramp(sz, sz, ["5AC8FA", "2997FF", "7D5CFF"], 0, sz, diag=0.9)
    hi = np.linspace(0.16, 0.0, sz, dtype=np.float32)[:, None, None]
    rgbv = np.clip(rgbv + hi, 0, 1)
    t = Text("PDF", int(sz * 0.34), "Bold Display", (1, 1, 1), track=-0.01)
    base = rgbv.copy()
    blit(base, t, (sz - t.width) / 2, (sz - (t.asc + t.desc)) / 2 - sz * 0.01)
    out = np.empty((sz, sz, 4), np.float32)
    out[..., :3] = base * a[..., None]
    out[..., 3] = a
    return out


def center_x(t):
    return W / 2 - t.width / 2


# ------------------------------------------------------------------ base
class Scene:
    trans = "push"
    pulse = False

    def __init__(self, dur):
        self.dur = dur

    def clampf(self, f):
        return min(max(f, 0), self.dur - 1)


# ------------------------------------------------------------------ hook (music only)
class Intro(Scene):
    trans = "cut"

    def __init__(self, dur):
        super().__init__(dur)
        self.word = Text("Perkenalkan.", 108, "Semibold Display", INK, track=-0.012)

    def render(self, f):
        f = self.clampf(f)
        out = blank()
        grow = prog(f, 0, self.dur)
        beat = math.exp(-(f % BEAT) / 5.0) if f >= 30 else 0.0
        k = 0.10 + 0.30 * e_in(grow, 2) + 0.05 * beat
        glow(out, [(BLUE, 960, 560, 240 + 160 * grow, k), (PURPLE, 980, 600, 420, k * 0.45),
                   (CYAN, 900, 500, 160, k * 0.35)])
        p = e_out(prog(f, 30, 28))
        q = e_in(prog(f, 102, 18), 2)
        t = self.word
        blit(out, t, center_x(t), 540 - (t.asc + t.desc) / 2 - 8, p * (1 - q), blur=12 * (1 - p) + 14 * q,
             scale=1.0 + 0.04 * prog(f, 30, 90) + 0.12 * q, cx=960, cy=540)
        flash(out, 0.85 * e_in(prog(f, 112, 8), 3))
        return out


class Reveal(Scene):
    trans = "flash"
    pulse = True

    def __init__(self, dur, img="04_compress_done"):
        super().__init__(dur)
        self.img = img
        self.title = TextBlock("*PDF Manager*", 132, "Bold Display", grad=G_BLUE, track=-0.02, align="center")
        self.tag = TextBlock("Semua urusan PDF. Satu aplikasi.", 44, "Semibold Display", color=GRAY, align="center")

    def render(self, f):
        f = self.clampf(f)
        out = blank()
        p = e_out(prog(f, 0, 44), 4)
        glow(out, [(BLUE, 960, 700, 640, 0.30 * p), (PURPLE, 1280, 560, 420, 0.16 * p), (CYAN, 640, 760, 380, 0.12 * p)])
        w, h = size(self.img)
        drift = prog(f, 44, self.dur - 44)
        rx = lerp(40, 9, p) - 3 * drift
        ry = lerp(-30, -7, p) + 5 * drift
        sc = lerp(0.36, 0.53, p) + 0.015 * drift
        cy = lerp(860, 690, p)
        Hm = homography_3d(w, h, 960, cy, sc, rx, ry, lerp(-4, 0, p))
        mip(self.img).draw_p(out, Hm, sc, min(1.0, prog(f, 0, 8)))
        self.title.draw(out, 960, 82, f, start=12, stagger=3, dur=20, rise=30, blur=14)
        self.tag.draw(out, 960, 262, f, start=40, stagger=2, dur=16, rise=18)
        return out


class Montage(Scene):
    trans = "cut"
    pulse = True
    ITEMS = [("Kompres.", "04_compress_done", (1088, 278, 1865, 690)),
             ("Gabung.", "06_merge_ready", (398, 430, 1015, 640)),
             ("Pisah.", "08_split", (398, 560, 1015, 930)),
             ("Atur.", "09_organize", (362, 320, 1901, 700)),
             ("OCR.", "11_ocr_done", (1088, 240, 1865, 460)),
             ("PDF/A.", "10_ocr_ready", (398, 880, 1000, 1110)),
             ("Kunci.", "12_protect", (398, 586, 1000, 1124)),
             ("Stempel.", "13_watermark", (398, 586, 1000, 1161))]
    GRADS = [G_BLUE, G_SILVER, G_WARM, G_BLUE, G_GREEN, G_SILVER, G_BLUE, G_WARM]

    def __init__(self, dur):
        super().__init__(dur)
        self.cut = dur // len(self.ITEMS)
        self.words = [Text(wd, 200, "Bold Display", grad=g, track=-0.03) for (wd, _, _), g in zip(self.ITEMS, self.GRADS)]
        self.bgs = {}

    def bg(self, i):
        if i not in self.bgs:
            _, name, (x0, y0, x1, y1) = self.ITEMS[i]
            crop = rgb(name)[y0:y1, x0:x1]
            BW, BH = 2112, 1188
            s = max(BW / crop.shape[1], BH / crop.shape[0])
            big = cv2.resize(crop, (int(crop.shape[1] * s) + 2, int(crop.shape[0] * s) + 2), interpolation=cv2.INTER_CUBIC)
            oy, ox = (big.shape[0] - BH) // 2, (big.shape[1] - BW) // 2
            big = big[oy:oy + BH, ox:ox + BW]
            big = cv2.GaussianBlur(big, (0, 0), 18)
            # light UI screenshots made a mid-grey ground (silver words read poorly): darker,
            # plus an extra soft dark pool behind the word
            self.bgs[i] = (big.astype(np.float32) * (0.22 / 255) * Montage.pool()).astype(np.float32)
            if len(self.bgs) > 3:
                self.bgs.pop(next(iter(self.bgs)))
        return self.bgs[i]

    _pool = None

    @staticmethod
    def pool():
        if Montage._pool is None:
            yy, xx = np.mgrid[0:1188, 0:2112].astype(np.float32)
            g = np.exp(-(((xx - 1056) / 620) ** 2 + ((yy - 594) / 300) ** 2))
            Montage._pool = (1 - 0.55 * g)[..., None].astype(np.float32)
        return Montage._pool

    def render(self, f):
        f = self.clampf(f)
        i = min(len(self.ITEMS) - 1, f // self.cut)
        lf = f - i * self.cut
        b = self.bg(i)
        s = lerp(1.04, 0.935, e_out(lf / self.cut, 3))
        M = np.array([[s, 0, 960 - 1056 * s], [0, s, 540 - 594 * s]], np.float32)
        out = cv2.warpAffine(b, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        glow(out, [(BLUE, 960, 540, 520, 0.10)])
        t = self.words[i]
        p = e_out(prog(lf, 0, 9), 4)
        blit(out, t, center_x(t), 540 - (t.asc + t.desc) / 2 - 10, min(1.0, prog(lf, 0, 3) + 0.2),
             blur=10 * (1 - p), scale=1.22 - 0.22 * p, cx=960, cy=540)
        flash(out, 0.30 * math.exp(-lf / 2.5))
        return out


class Numbers(Scene):
    trans = "flash"
    pulse = True

    def __init__(self, dur):
        super().__init__(dur)
        self.before = Text("5,8 MB", 60, "Semibold Display", GRAY, track=-0.01)
        self.times = TextBlock("*11× lebih kecil.*", 92, "Bold Display", grad=G_WARM, track=-0.02, align="center")
        self.sub = TextBlock("Teks dan angka tetap terbaca.", 42, "Semibold Display", color=GRAY, align="center")
        self.cache = {}

    def num(self, v):
        s = f"{int(round(v)):,}".replace(",", ".") + " KB"
        if s not in self.cache:
            self.cache[s] = Text(s, 230, "Bold Display", grad=G_BLUE, track=-0.035)
        return self.cache[s]

    def render(self, f):
        f = self.clampf(f)
        out = blank()
        glow(out, [(BLUE, 960, 470, 520, 0.16), (PURPLE, 1300, 360, 380, 0.08)])
        pb = e_out(prog(f, 0, 14))
        t = self.before
        x = center_x(t)
        blit(out, t, x, 210 + (1 - pb) * 20, pb * 0.95, blur=(1 - pb) * 8)
        st = e_io(prog(f, 18, 12))
        if st > 0:
            yy = 210 + t.asc * 0.62
            out[int(yy) - 2:int(yy) + 2, int(x):int(x + t.width * st)] = GRAY * 0.95
        v = lerp(5939, 522, e_out(prog(f, 10, 46), 4))
        n = self.num(v)
        pn = e_out(prog(f, 6, 14))
        blit(out, n, center_x(n), 312 + (1 - pn) * 40, pn, blur=(1 - pn) * 12)
        self.times.draw(out, 960, 640, f, start=60, stagger=3, dur=18, rise=26, blur=10)
        self.sub.draw(out, 960, 780, f, start=90, stagger=2, dur=16, rise=16)
        return out


class Verify(Scene):
    trans = "push"
    pulse = True
    LABELS = ["Struktur", "Tampilan", "Teks", "OCR & angka", "Link & bookmark"]

    def __init__(self, dur):
        super().__init__(dur)
        self.head = TextBlock("Diperiksa *otomatis.*", 104, "Semibold Display", grad=G_GREEN, track=-0.015, align="center")
        self.chips = [pill(lb, 34, "check") for lb in self.LABELS]
        gap = 22
        total = sum(c.shape[1] for c in self.chips) + gap * (len(self.chips) - 1)
        x = (W - total) / 2
        self.pos = []
        for c in self.chips:
            self.pos.append(x)
            x += c.shape[1] + gap
        self.ok = TextBlock("*5/5 lolos.*", 96, "Bold Display", grad=G_GREEN, track=-0.02, align="center")

    def render(self, f):
        f = self.clampf(f)
        out = blank()
        glow(out, [(GREEN, 960, 560, 520, 0.08), (BLUE, 1200, 420, 420, 0.10)])
        self.head.draw(out, 960, 250, f, start=0, stagger=3, dur=20, rise=30, blur=12)
        for i, (c, x) in enumerate(zip(self.chips, self.pos)):
            st = 15 * (i + 1)
            p = prog(f, st, 12)
            if p <= 0:
                continue
            s = 0.55 + 0.45 * e_back(p, 2.2)
            cy = 520 + c.shape[0] / 2
            M = np.array([[s, 0, x + c.shape[1] / 2 * (1 - s)], [0, s, cy - c.shape[0] / 2 * s]], np.float32)
            place(out, c, M, min(1.0, p * 2.5))
        self.ok.draw(out, 960, 660, f, start=90, stagger=2, dur=16, rise=24, blur=8)
        return out


class Offline(Scene):
    trans = "push"
    pulse = True

    def __init__(self, dur):
        super().__init__(dur)
        self.head = TextBlock("Semua di *komputer Anda.*", 112, "Semibold Display", grad=G_BLUE, track=-0.018,
                              align="center", width=1700)
        self.sub = TextBlock("Tanpa internet. File asli tidak pernah ditimpa.", 44, "Semibold Display", color=GRAY,
                             align="center", width=1600)

    def render(self, f):
        f = self.clampf(f)
        out = blank()
        a = f / 50.0
        glow(out, [(BLUE, 960 + 320 * math.cos(a), 560 + 120 * math.sin(a), 420, 0.14),
                   (PURPLE, 960 - 300 * math.cos(a * 0.8), 520 - 90 * math.sin(a * 0.8), 360, 0.10)])
        self.head.draw(out, 960, 380, f, start=0, stagger=3, dur=20, rise=32, blur=12)
        self.sub.draw(out, 960, 560, f, start=60, stagger=2, dur=16, rise=18)
        return out


class Lockup(Scene):
    trans = "flash"

    def __init__(self, dur, title="PDF Manager", sub="Tutorial", chips=("Kegunaan", "Cara memasang", "Cara memakai")):
        super().__init__(dur)
        self.icon = app_icon(168)
        self.title = TextBlock(title, 124, "Semibold Display", color=INK, track=-0.02, align="center")
        self.sub = TextBlock(f"*{sub}*", 60, "Semibold Display", grad=G_BLUE, align="center")
        self.chips = [pill(c, 30) for c in chips]
        gap = 18
        total = sum(c.shape[1] for c in self.chips) + gap * (len(self.chips) - 1)
        x = (W - total) / 2
        self.pos = []
        for c in self.chips:
            self.pos.append(x)
            x += c.shape[1] + gap

    def render(self, f):
        f = self.clampf(f)
        out = blank()
        glow(out, [(BLUE, 960, 380, 420, 0.20 * e_out(prog(f, 0, 30))), (PURPLE, 1180, 520, 380, 0.08)])
        p = prog(f, 0, 22)
        s = 0.55 + 0.45 * e_back(p, 1.8)
        ic = self.icon
        M = np.array([[s, 0, 960 - ic.shape[1] / 2 * s], [0, s, 300 - ic.shape[0] / 2 * s]], np.float32)
        place(out, ic, M, min(1.0, p * 2))
        self.title.draw(out, 960, 410, f, start=8, stagger=3, dur=20, rise=26, blur=12)
        self.sub.draw(out, 960, 590, f, start=22, stagger=2, dur=16, rise=18, blur=6)
        for i, (c, x) in enumerate(zip(self.chips, self.pos)):
            q = e_out(prog(f, 30 + 15 * i, 14))
            if q > 0:
                place(out, c, np.array([[1, 0, x], [0, 1, 720 + (1 - q) * 20]], np.float32), q)
        z = 1 + 0.03 * prog(f, 0, self.dur)
        return punch(out, z)


class Outro(Scene):
    trans = "flash"
    pulse = True

    def __init__(self, dur, hit):
        super().__init__(dur)
        self.hit = hit
        self.icon = app_icon(150)
        self.head = TextBlock("Selamat *mencoba.*", 120, "Semibold Display", grad=G_BLUE, track=-0.02, align="center")
        self.sub = TextBlock("Ada pertanyaan? Hubungi orang yang mengirimkan aplikasi ini kepada Anda.", 36,
                             "Regular", color=GRAY, align="center", width=1400)
        self.name = TextBlock("PDF Manager", 46, "Semibold Display", color=INK, align="center")

    def render(self, f):
        f = self.clampf(f)
        out = blank()
        after = f >= self.hit
        k = 0.16 + (0.5 * math.exp(-(f - self.hit) / 14.0) if after else 0)
        glow(out, [(BLUE, 960, 520, 560, k), (PURPLE, 1300, 380, 420, k * 0.6), (CYAN, 620, 700, 380, k * 0.5)])
        p = prog(f, 0, 20)
        s = 0.6 + 0.4 * e_back(p, 1.6)
        ic = self.icon
        M = np.array([[s, 0, 960 - ic.shape[1] / 2 * s], [0, s, 250 - ic.shape[0] / 2 * s]], np.float32)
        place(out, ic, M, min(1.0, p * 2))
        self.name.draw(out, 960, 345, f, start=6, stagger=2, dur=14, rise=12)
        self.head.draw(out, 960, 440, f, start=10, stagger=3, dur=20, rise=30, blur=12)
        self.sub.draw(out, 960, 640, f, start=30, stagger=1, dur=16, rise=14)
        if after:
            flash(out, 0.55 * math.exp(-(f - self.hit) / 3.0))
            out = punch(out, 1 + 0.05 * math.exp(-(f - self.hit) / 5.0))
        out *= 1 - e_in(prog(f, self.dur - 45, 45), 2)
        return out


# ------------------------------------------------------------------ chapter card
class Chapter(Scene):
    trans = "flash"
    pulse = True

    def __init__(self, dur, num, title, sub):
        super().__init__(dur)
        self.num = Text(f"{num:02d}", 600, "Bold Display", INK, track=-0.04)
        self.eb = Text(f"BAGIAN {num}", 28, "Semibold Text", BLUE, track=0.16)
        self.title = Text(title, 156, "Bold Display", grad=G_SILVER, track=-0.025)
        self.sub = TextBlock(sub, 40, "Regular", color=GRAY, align="center", width=1500)

    def render(self, f):
        f = self.clampf(f)
        out = blank()
        b = 0.16 + 0.45 * math.exp(-f / 12.0)
        glow(out, [(BLUE, 960, 560, 700, b * 0.55), (PURPLE, 660, 380, 520, b * 0.30), (CYAN, 1280, 720, 420, b * 0.25)])
        n = self.num
        blit(out, n, center_x(n), 540 - (n.asc + n.desc) / 2 - 30, 0.075 * e_out(prog(f, 0, 20)),
             scale=1.0 + 0.08 * prog(f, 0, self.dur), cx=960, cy=540)
        blit(out, self.eb, center_x(self.eb), 352, e_out(prog(f, 4, 14)))
        p = e_out(prog(f, 0, 24))
        t = self.title
        blit(out, t, center_x(t), 400 + (1 - p) * 26, p, blur=(1 - p) * 16, scale=1.07 - 0.07 * p, cx=960, cy=500)
        self.sub.draw(out, 960, 626, f, start=15, stagger=2, dur=16, rise=16)
        return out


# ------------------------------------------------------------------ hero slide (text + floating 3D card)
class Hero(Scene):
    trans = "push"

    def __init__(self, dur, eyebrow, headline, body, img, rect=None, layout="left"):
        super().__init__(dur)
        self.layout, self.img, self.rect = layout, img, rect
        self.eb = Text(eyebrow.upper(), 24, "Semibold Text", BLUE, track=0.1)
        if layout == "center":
            self.head = TextBlock(headline, 92, "Semibold Display", width=1600, grad=G_BLUE, track=-0.015, lh=1.06,
                                  align="center")
            self.body = TextBlock(body, 36, "Regular", width=1250, color=GRAY, align="center", lh=1.3)
            self.box = (960, 800, 1500, 760)
        else:
            self.head = TextBlock(headline, 88, "Semibold Display", width=760, grad=G_BLUE, track=-0.015, lh=1.06)
            self.body = TextBlock(body, 34, "Regular", width=720, color=GRAY, lh=1.38)
            self.box = (1390, 545, 820, 780) if layout == "left" else (530, 545, 820, 780)
        if rect:
            self.vw, self.vh = rect[2] - rect[0], rect[3] - rect[1]
        else:
            self.vw, self.vh = size(img)
        self.vs = min(self.box[2] / self.vw, self.box[3] / self.vh, 1.3)

    def render(self, f):
        f = self.clampf(f)
        out = blank()
        cx, cy = self.box[0], self.box[1]
        p = e_out(prog(f, 0, 30), 4)
        glow(out, [(BLUE, cx, cy + 40, 460, 0.18 * p), (PURPLE, cx + 200, cy - 160, 330, 0.10 * p),
                   (CYAN, cx - 220, cy + 160, 260, 0.06 * p)])
        T = prog(f, 0, self.dur)
        if self.layout == "center":
            rx, ry = lerp(24, 9, p) - 3 * T, lerp(-7, 7, T)
        else:
            sgn = -1 if self.layout == "left" else 1
            rx, ry = 4 - 2 * T, sgn * (lerp(22, 9, p) - 4 * T)
        sc = self.vs * lerp(0.88, 1.0, p)
        Hm = homography_3d(self.vw, self.vh, cx, cy + 7 * math.sin(f / 38.0), sc, rx, ry)
        mip(self.img, self.rect, 16).draw_p(out, Hm, sc, min(1.0, prog(f, 0, 10)))
        if self.layout == "center":
            blit(out, self.eb, center_x(self.eb), 92, e_out(prog(f, 2, 14)))
            self.head.draw(out, 960, 128, f, start=4, stagger=3, dur=18, rise=26, blur=10)
            self.body.draw(out, 960, 134 + self.head.height + 18, f, start=16, stagger=1, dur=16, rise=14)
        else:
            x = 150 if self.layout == "left" else 1010
            total = 30 + 22 + self.head.height + 30 + self.body.height
            y = 540 - total / 2
            blit(out, self.eb, x, y, e_out(prog(f, 2, 14)))
            self.head.draw(out, x, y + 52, f, start=4, stagger=3, dur=18, rise=26, blur=10)
            self.body.draw(out, x, y + 52 + self.head.height + 30, f, start=16, stagger=1, dur=16, rise=14)
        return out


# ------------------------------------------------------------------ bento grid
class Bento(Scene):
    trans = "push"

    def __init__(self, dur, eyebrow, headline, tiles, steps):
        super().__init__(dur)
        self.steps = steps
        self.eb = Text(eyebrow.upper(), 24, "Semibold Text", BLUE, track=0.1)
        self.head = TextBlock(headline, 96, "Semibold Display", width=1600, grad=G_BLUE, track=-0.015, align="center")
        tw, th, gap = 800, 300, 36
        x0 = (W - 2 * tw - gap) / 2
        y0 = 330
        self.pos = [(x0 + (i % 2) * (tw + gap), y0 + (i // 2) * (th + gap)) for i in range(len(tiles))]
        self.tiles = [self.make_tile(big, small, tw, th) for big, small in tiles]

    @staticmethod
    def make_tile(big, small, tw, th):
        a = rr_alpha(tw, th, 34)
        base = np.empty((th, tw, 3), np.float32)
        base[:] = TILE
        g = np.linspace(0.035, 0.0, th, dtype=np.float32)[:, None, None]
        base += g
        tb = TextBlock(big, 62, "Semibold Display", width=tw - 100, grad=G_BLUE, track=-0.015)
        for t, wx, li in tb.items:
            blit(base, t, 50 + wx, 58 + li * tb.lh)
        sb = TextBlock(small, 29, "Regular", width=tw - 100, color=GRAY, lh=1.35)
        for t, wx, li in sb.items:
            blit(base, t, 50 + wx, 70 + tb.height + 10 + li * sb.lh)
        out = np.empty((th, tw, 4), np.float32)
        out[..., :3] = base * a[..., None]
        out[..., 3] = a
        return out

    def render(self, f):
        f = self.clampf(f)
        out = blank()
        glow(out, [(BLUE, 960, 640, 700, 0.10), (PURPLE, 1400, 300, 420, 0.07)])
        k = max(i for i, s in enumerate(self.steps) if s["start"] <= f)
        blit(out, self.eb, center_x(self.eb), 96, e_out(prog(f, 2, 14)))
        self.head.draw(out, 960, 132, f, start=4, stagger=3, dur=18, rise=26, blur=10)
        for i, (tile, (x, y)) in enumerate(zip(self.tiles, self.pos)):
            st = self.steps[i + 1]["start"] if i + 1 < len(self.steps) else None
            if st is None:
                continue
            p = e_out(prog(f, st, 18))
            if p <= 0:
                continue
            nxt = self.steps[i + 2]["start"] if i + 2 < len(self.steps) else None
            dim = 1 - 0.45 * prog(f, nxt, 10) if nxt is not None else 1.0
            s = 0.93 + 0.07 * p
            th, tw = tile.shape[:2]
            cxx, cyy = x + tw / 2, y + th / 2 + (1 - p) * 30
            place(out, tile, np.array([[s, 0, cxx - tw / 2 * s], [0, s, cyy - th / 2 * s]], np.float32), p * dim)
            if k == i + 1:
                pulse_k = math.exp(-max(0, f - st - 8) / 7.0)
                ring(out, (cxx - tw / 2 * s, cyy - th / 2 * s, cxx + tw / 2 * s, cyy + th / 2 * s), BLUE,
                     alpha=p, radius=34 * s, width=3, glow_k=0.4 + 0.8 * pulse_k)
        return out


# ------------------------------------------------------------------ tutorial shot with camera + spotlight
AX, AY = 960, 398
_DIAG = None


def diag():
    global _DIAG
    if _DIAG is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        _DIAG = xx + 0.6 * yy
    return _DIAG


class Shot(Scene):
    trans = "slide"

    def __init__(self, dur, eyebrow, title, steps, wipe=None):
        super().__init__(dur)
        self.steps, self.wipe = steps, wipe
        self.eb = Text(eyebrow.upper(), 23, "Semibold Text", BLUE, track=0.1)
        self.title = TextBlock(title, 58, "Semibold Display", width=1650, track=-0.01)
        self.bodies = [TextBlock(s["text"], 31, "Regular", width=1120, color=SOFT, lh=1.36) for s in steps]
        self.stats = []
        for s in steps:
            st = s.get("stat")
            self.stats.append((Text(st[0], 124, "Bold Display", grad=G_BLUE, track=-0.025),
                               Text(st[1], 25, "Semibold Text", GRAY)) if st else None)
        self.dot_on, self.dot_off = disc(5, BLUE), disc(5, (0.30, 0.30, 0.33))
        self.ov = self.overview(steps[0]["img"])
        self.cams = [self.cam_for(s) for s in steps]

    @staticmethod
    def overview(name):
        w, h = size(name)
        z = min(1600 / w, 650 / h)
        return (w / 2, h / 2, z)

    def cam_for(self, s):
        w, h = size(s["img"])
        ov = self.overview(s["img"])
        r = s.get("rect")
        if not r:
            return ov
        zmax = 1.7 if w < 1000 else 1.22
        rw, rh = r[2] - r[0], r[3] - r[1]
        z = min(1560 / (rw + 220), 560 / (rh + 150), zmax)
        z = max(z, ov[2])
        cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        m = 60 / z
        if w * z > W:
            cx = min(max(cx, AX / z - m), w - (W - AX) / z + m)
        else:
            cx = w / 2
        if h * z > 780:
            cy = min(max(cy, AY / z - m), h - (780 - AY) / z + m)
        else:
            cy = h / 2
        return (cx, cy, z)

    def cam_at(self, f):
        k = max(i for i, s in enumerate(self.steps) if s["start"] <= f)
        s = self.steps[k]
        delay, mdur = (4, 34) if k == 0 else (0, 26)
        if k == 0:
            prev = (self.ov[0], self.ov[1], self.ov[2] * 0.93)
        else:
            pc = self.cams[k - 1]
            prev = (pc[0], pc[1], pc[2] * 1.02)
        cur = self.cams[k]
        p = e_io(prog(f, s["start"] + delay, mdur))
        cx = lerp(prev[0], cur[0], p)
        cy = lerp(prev[1], cur[1], p)
        z = math.exp(lerp(math.log(prev[2]), math.log(cur[2]), p))
        z *= 1 + 0.02 * prog(f, s["start"] + delay + mdur, max(1, s["dur"] - delay - mdur))
        return k, p, delay, mdur, cx, cy, z

    def render(self, f):
        f = self.clampf(f)
        out = blank()
        k, p, delay, mdur, cx, cy, z = self.cam_at(f)
        s = self.steps[k]
        glow(out, [(BLUE, 960, 420, 600, 0.11), (PURPLE, 1380, 240, 440, 0.07)])
        tx, ty = AX - cx * z, AY - cy * z
        name = s["img"]
        pname = self.steps[k - 1]["img"] if k > 0 else name
        if pname != name and f < s["start"] + 12:
            mip(pname).draw(out, z, tx, ty)
            mip(name).draw(out, z, tx, ty, e_io(prog(f, s["start"], 12)))
        else:
            mip(name).draw(out, z, tx, ty)
        if self.wipe and k == self.wipe[0]:
            q = prog(f, s["start"] + 22, 28)
            if q > 0:
                other = blank()
                glow(other, [(BLUE, 960, 420, 600, 0.11), (PURPLE, 1380, 240, 440, 0.07)])
                mip(self.wipe[1]).draw(other, z, tx, ty)
                edge = lerp(-400, W + 0.6 * H + 400, e_io(q))
                d = diag()
                m = np.clip((edge - d) / 140 + 0.5, 0, 1)[..., None]
                out = out * (1 - m) + other * m
                if q < 1:
                    out += (np.exp(-((d - edge) / 22) ** 2) * 0.55)[..., None]
        # spotlight + ring
        rc = s.get("rect")
        rp = self.steps[k - 1].get("rect") if k > 0 else None
        if k == 0:
            rect, inten = rc, e_out(prog(f, 16, 22)) if rc else 0.0
        elif rc and rp:
            rect, inten = tuple(lerp(a, b, p) for a, b in zip(rp, rc)), 1.0
        elif rc:
            rect, inten = rc, p
        elif rp:
            rect, inten = rp, 1 - p
        else:
            rect, inten = None, 0.0
        if rect and inten > 0.01:
            sr = (rect[0] * z + tx - 10, rect[1] * z + ty - 10, rect[2] * z + tx + 10, rect[3] * z + ty + 10)
            spotlight(out, sr, lerp(1.0, 0.30, inten))
            arrive = s["start"] + delay + mdur
            pk = math.exp(-(f - arrive) / 7.0) if f >= arrive - 2 else 0.0
            ring(out, sr, BLUE, alpha=inten, glow_k=0.45 + 0.9 * min(1.0, pk))
        # captions
        out *= SCRIM
        a0 = e_out(prog(f, 3, 14))
        blit(out, self.eb, 120, 790, a0)
        n = len(self.steps)
        if n > 1:
            x = 120 + self.eb.width + 28
            for i in range(n):
                blit(out, self.dot_on if i == k else self.dot_off, x + i * 20, 796, a0)
        self.title.draw(out, 120, 816, f, start=5, stagger=2, dur=18, rise=22, blur=6)
        if k > 0 and f < s["start"] + 8:
            self.bodies[k - 1].draw(out, 120, 902, f, start=-999, out=s["start"], out_dur=7)
            if self.stats[k - 1]:
                big, small = self.stats[k - 1]
                q = 1 - prog(f, s["start"], 7)
                blit(out, big, 1800 - big.width, 786, q)
                blit(out, small, 1800 - small.width, 786 + big.asc + big.desc - 6, q)
        self.bodies[k].draw(out, 120, 902, f, start=s["start"] + (12 if k == 0 else 6), stagger=1, dur=14, rise=14)
        if self.stats[k]:
            big, small = self.stats[k]
            pa = e_out(prog(f, s["start"] + 12, 18))
            blit(out, big, 1800 - big.width, 786 + (1 - pa) * 30, pa, blur=(1 - pa) * 8)
            blit(out, small, 1800 - small.width, 786 + big.asc + big.desc - 6 + (1 - pa) * 20, pa)
        return out
