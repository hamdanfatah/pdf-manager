"""Visual toolkit for the product-film style tutorial: fonts, text layers, compositing, easing, 3D warps."""
import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1920, 1080, 30
BEAT, BAR = 15, 60                     # 120 BPM at 30 fps
FONT_FILE = r"C:\Windows\Fonts\SegUIVar.ttf"


def hexf(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


INK = hexf("F5F5F7")
GRAY = hexf("A1A1A6")
SOFT = hexf("C7C7CC")
DGRAY = hexf("6E6E73")
BLUE = hexf("2997FF")
GREEN = hexf("30D158")
TILE = hexf("161618")
G_BLUE = ["6FD6FF", "2997FF", "8C7BFF"]
G_WARM = ["FFD27A", "FF9F0A", "FF5E7E"]
G_GREEN = ["5BE38A", "30D158", "64D2FF"]
G_SILVER = ["FFFFFF", "D9D9DE", "9FA0A8"]


# ------------------------------------------------------------------ easing
def clamp01(x):
    return 0.0 if x <= 0 else 1.0 if x >= 1 else float(x)


def e_out(x, p=5):
    x = clamp01(x)
    return 1 - (1 - x) ** p


def e_in(x, p=3):
    return clamp01(x) ** p


def e_io(x):
    x = clamp01(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def e_back(x, s=1.5):
    x = clamp01(x)
    c3 = s + 1
    return 1 + c3 * (x - 1) ** 3 + s * (x - 1) ** 2


def prog(f, start, dur):
    if dur <= 0:
        return 1.0 if f >= start else 0.0
    return clamp01((f - start) / dur)


def lerp(a, b, t):
    return a + (b - a) * t


# ------------------------------------------------------------------ fonts & text
@lru_cache(maxsize=None)
def font(size, style="Semibold Display"):
    f = ImageFont.truetype(FONT_FILE, int(round(size)))
    f.set_variation_by_name(style)
    return f


def ramp(w, h, stops, x0=0.0, x1=None, diag=0.18):
    x1 = w if x1 is None else x1
    xs = (np.arange(w, dtype=np.float32) - x0) / max(1.0, x1 - x0)
    ys = np.arange(h, dtype=np.float32) / max(1, h) - 0.5
    t = np.clip(xs[None, :] + diag * ys[:, None], 0, 1)
    cols = np.stack([hexf(s) for s in stops])
    pos = np.linspace(0, 1, len(stops))
    out = np.empty((h, w, 3), np.float32)
    for c in range(3):
        out[..., c] = np.interp(t, pos, cols[:, c])
    return out


def measure(s, size, style, track=0.0):
    f = font(size, style)
    n = len(s)
    return f.getlength(s) + (track * size * (n - 1) if n > 1 else 0)


class Text:
    """One pre-rendered run of text as premultiplied float32 RGBA. Origin (x, y) = top of the ascender line."""

    def __init__(self, s, size, style="Semibold Display", color=INK, grad=None, track=0.0, gspan=None, gx=0.0):
        f = font(size, style)
        pad = int(size * 0.45) + 6
        asc, desc = f.getmetrics()
        n = len(s)
        width = measure(s, size, style, track)
        w = int(math.ceil(width)) + 2 * pad
        h = asc + desc + 2 * pad
        m = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(m)
        if track and n > 1:
            for i, ch in enumerate(s):
                d.text((pad + f.getlength(s[:i]) + track * size * i, pad), ch, font=f, fill=255)
        else:
            d.text((pad, pad), s, font=f, fill=255)
        a = np.asarray(m, np.float32) / 255.0
        if grad:
            g0, g1 = gspan if gspan else (0.0, width)
            rgb = ramp(w, h, grad, pad + (g0 - gx), pad + (g1 - gx))
        else:
            rgb = np.broadcast_to(np.asarray(color, np.float32), (h, w, 3))
        self.arr = np.empty((h, w, 4), np.float32)
        self.arr[..., :3] = rgb * a[..., None]
        self.arr[..., 3] = a
        self.pad, self.width, self.asc, self.desc, self.size = pad, width, asc, desc, size


def blit(dst, t, x, y, alpha=1.0, blur=0.0, scale=1.0, cx=None, cy=None):
    """Draw Text/array t with its text origin at (x, y). Optional scale about (cx, cy) (screen coords)."""
    arr = t.arr if hasattr(t, "arr") else t
    pad = t.pad if hasattr(t, "pad") else 0
    if alpha <= 0.002:
        return
    if blur > 0.4:
        arr = cv2.GaussianBlur(arr, (0, 0), blur)
    ox, oy = x - pad, y - pad
    if scale != 1.0:
        cx = ox + arr.shape[1] / 2 if cx is None else cx
        cy = oy + arr.shape[0] / 2 if cy is None else cy
        M = np.array([[scale, 0, cx + (ox - cx) * scale], [0, scale, cy + (oy - cy) * scale]], np.float32)
    else:
        M = np.array([[1, 0, ox], [0, 1, oy]], np.float32)
    place(dst, arr, M, alpha)


def place(dst, arr, M, alpha=1.0, interp=cv2.INTER_LINEAR):
    """Composite premultiplied RGBA `arr` (float32 or uint8) onto float32 RGB dst with affine M (2x3)."""
    h, w = arr.shape[:2]
    Hd, Wd = dst.shape[:2]
    c = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], np.float32) @ np.asarray(M, np.float32).T
    x0 = max(0, int(math.floor(c[:, 0].min())))
    y0 = max(0, int(math.floor(c[:, 1].min())))
    x1 = min(Wd, int(math.ceil(c[:, 0].max())) + 1)
    y1 = min(Hd, int(math.ceil(c[:, 1].max())) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    M2 = np.array(M, np.float32)
    M2[0, 2] -= x0
    M2[1, 2] -= y0
    out = cv2.warpAffine(arr, M2, (x1 - x0, y1 - y0), flags=interp, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    _composite(dst, out, x0, y0, x1, y1, alpha)


def place_p(dst, arr, Hm, alpha=1.0):
    """Perspective version of place (Hm: 3x3 mapping arr px -> dst px)."""
    h, w = arr.shape[:2]
    Hd, Wd = dst.shape[:2]
    c = cv2.perspectiveTransform(np.array([[[0, 0], [w, 0], [0, h], [w, h]]], np.float32), Hm)[0]
    x0 = max(0, int(math.floor(c[:, 0].min())))
    y0 = max(0, int(math.floor(c[:, 1].min())))
    x1 = min(Wd, int(math.ceil(c[:, 0].max())) + 1)
    y1 = min(Hd, int(math.ceil(c[:, 1].max())) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    T = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], np.float64)
    out = cv2.warpPerspective(arr, T @ Hm, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    _composite(dst, out, x0, y0, x1, y1, alpha)


def _composite(dst, out, x0, y0, x1, y1, alpha):
    if out.dtype == np.uint8:
        out = out.astype(np.float32) * (1.0 / 255.0)
    if alpha != 1.0:
        out *= alpha
    reg = dst[y0:y1, x0:x1]
    reg *= 1.0 - out[..., 3:4]
    reg += out[..., :3]


# ------------------------------------------------------------------ shapes
def rr_alpha(w, h, r, ss=3):
    """Anti-aliased rounded-rectangle alpha (float32 0..1)."""
    m = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], r * ss, fill=255)
    return np.asarray(m.resize((w, h), Image.LANCZOS), np.float32) / 255


def rr_points(x0, y0, x1, y1, r, seg=8):
    r = max(0.0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return np.array(pts, np.float32)


def card_layer(img_rgb, radius, border=0.22):
    """RGB uint8 image -> premultiplied uint8 RGBA with rounded corners and a faint border."""
    h, w = img_rgb.shape[:2]
    a = rr_alpha(w, h, radius)
    inner = cv2.erode(a, np.ones((3, 3), np.uint8))
    edge = np.clip(a - inner, 0, 1)
    rgb = img_rgb.astype(np.float32) / 255
    rgb = rgb * (1 - edge[..., None]) + border * edge[..., None]
    out = np.empty((h, w, 4), np.float32)
    out[..., :3] = rgb * a[..., None]
    out[..., 3] = a
    return (out * 255 + 0.5).astype(np.uint8)


class Mip:
    """Mipmapped premultiplied uint8 RGBA image for clean downscaling."""

    def __init__(self, rgba):
        self.levels = [(1.0, rgba)]
        s, img = 1.0, rgba
        while min(img.shape[:2]) > 120:
            s *= 0.5 ** 0.5
            img = cv2.resize(rgba, (max(1, int(rgba.shape[1] * s)), max(1, int(rgba.shape[0] * s))),
                             interpolation=cv2.INTER_AREA)
            self.levels.append((s, img))
        self.h, self.w = rgba.shape[:2]

    def pick(self, z):
        best = self.levels[0]
        for s, img in self.levels:
            if s >= z * 0.999:
                best = (s, img)
        return best

    def draw(self, dst, z, tx, ty, alpha=1.0):
        """Draw at scale z with the image origin mapped to (tx, ty)."""
        s, img = self.pick(z)
        k = z / s
        place(dst, img, np.array([[k, 0, tx], [0, k, ty]], np.float32), alpha)

    def draw_p(self, dst, Hm_full, z_est, alpha=1.0):
        s, img = self.pick(z_est)
        S = np.array([[1 / s, 0, 0], [0, 1 / s, 0], [0, 0, 1]], np.float64)
        place_p(dst, img, Hm_full @ S, alpha)


def homography_3d(w, h, cx, cy, scale, rx=0.0, ry=0.0, rz=0.0, focal=2200.0):
    """Map image (w x h) centred at screen (cx, cy) with size*scale, rotated in 3D (degrees)."""
    rx, ry, rz = (math.radians(v) for v in (rx, ry, rz))
    Rx = np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]])
    Ry = np.array([[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]])
    Rz = np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
    R = Rz @ Ry @ Rx
    src = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
    dst = []
    for x, y in src:
        p = R @ np.array([(x - w / 2) * scale, (y - h / 2) * scale, 0.0])
        zc = focal + p[2]
        dst.append([cx + focal * p[0] / zc, cy + focal * p[1] / zc])
    return cv2.getPerspectiveTransform(src, np.array(dst, np.float32)).astype(np.float64)


# ------------------------------------------------------------------ backgrounds & effects
_SW, _SH = 240, 135
_GX, _GY = np.meshgrid(np.linspace(0, W, _SW, dtype=np.float32), np.linspace(0, H, _SH, dtype=np.float32))


def glow(dst, blobs):
    """Add soft colour blobs: list of (color3, cx, cy, radius, intensity)."""
    if not blobs:
        return
    acc = np.zeros((_SH, _SW, 3), np.float32)
    for col, cx, cy, r, k in blobs:
        if k <= 0.003:
            continue
        g = np.exp(-((_GX - cx) ** 2 + (_GY - cy) ** 2) / (2 * r * r)) * k
        acc += g[..., None] * np.asarray(col, np.float32)
    dst += cv2.resize(acc, (W, H), interpolation=cv2.INTER_LINEAR)


def spotlight(dst, rect, dim, radius=18, feather=26):
    """Darken everything outside screen rect (x0, y0, x1, y1) to `dim` brightness."""
    if dim >= 0.999:
        return
    q = 4
    m = np.zeros((H // q, W // q), np.float32)
    pts = rr_points(rect[0] / q, rect[1] / q, rect[2] / q, rect[3] / q, radius / q)
    cv2.fillPoly(m, [np.round(pts * 16).astype(np.int32)], 1.0, lineType=cv2.LINE_AA, shift=4)
    m = cv2.GaussianBlur(m, (0, 0), feather / q / 2)
    m = cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR)
    dst *= (dim + (1 - dim) * m)[..., None]


def ring(dst, rect, color=BLUE, alpha=1.0, radius=18, width=3.0, glow_k=0.55):
    if alpha <= 0.01:
        return
    x0, y0, x1, y1 = rect
    pad = 40
    bx0, by0 = max(0, int(x0) - pad), max(0, int(y0) - pad)
    bx1, by1 = min(W, int(x1) + pad), min(H, int(y1) + pad)
    if bx1 <= bx0 or by1 <= by0:
        return
    m = np.zeros((by1 - by0, bx1 - bx0), np.uint8)
    pts = rr_points(x0 - bx0, y0 - by0, x1 - bx0, y1 - by0, radius)
    cv2.polylines(m, [np.round(pts * 16).astype(np.int32)], True, 255, int(round(width)), cv2.LINE_AA, shift=4)
    a = m.astype(np.float32) / 255
    g = cv2.GaussianBlur(a, (0, 0), 9) * 3.0 * glow_k
    reg = dst[by0:by1, bx0:bx1]
    col = np.asarray(color, np.float32)
    reg += (g * alpha)[..., None] * col
    aa = (a * alpha)[..., None]
    reg *= 1 - aa
    reg += aa * col


def vgrad(y0, y1, a0, a1):
    """Vertical alpha ramp (H,1,1) from a0 at y0 to a1 at y1."""
    ys = np.arange(H, dtype=np.float32)
    t = np.clip((ys - y0) / max(1, y1 - y0), 0, 1)
    t = t * t * (3 - 2 * t)
    return (a0 + (a1 - a0) * t)[:, None, None]


SCRIM = 1.0 - vgrad(560, 880, 0.0, 0.93)
VIGNETTE = None


def vignette(strength=0.35):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
    return (1 - strength * np.clip(d, 0, 1) ** 2.2)[..., None].astype(np.float32)


def flash(dst, a, color=(1, 1, 1)):
    if a > 0.003:
        dst *= 1 - a
        dst += a * np.asarray(color, np.float32)


def punch(img, s):
    if abs(s - 1) < 1e-4:
        return img
    M = np.array([[s, 0, W / 2 * (1 - s)], [0, s, H / 2 * (1 - s)]], np.float32)
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def hblur(img, k):
    k = int(k)
    if k < 2:
        return img
    return cv2.blur(img, (k, 1))


def disc(radius, color):
    ss = 4
    s = int(radius * 2 + 4)
    m = Image.new("L", (s * ss, s * ss), 0)
    ImageDraw.Draw(m).ellipse([2 * ss, 2 * ss, (s - 2) * ss, (s - 2) * ss], fill=255)
    a = np.asarray(m.resize((s, s), Image.LANCZOS), np.float32) / 255
    out = np.empty((s, s, 4), np.float32)
    out[..., :3] = np.asarray(color, np.float32) * a[..., None]
    out[..., 3] = a
    return out


def to_u8(frame, noise):
    np.add(frame, noise, out=frame)
    return cv2.convertScaleAbs(frame, alpha=255.0)
