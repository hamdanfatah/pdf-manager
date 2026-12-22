"""Image helpers for structure-preserving compression.

Everything here is permissively licensed (NumPy/OpenCV/Pillow + jbig2enc CLI).
Parameters come from the local benchmark (docs/BENCHMARK.md):
  * Sauvola binarization at native resolution, window = dpi/4, k = 0.2, R = 127.5
  * JBIG2 *generic* (lossless) coding only - symbol/pattern-matching mode is
    never used because it can substitute characters (Xerox 2013)
"""
from __future__ import annotations

import io
import struct
import tempfile
import zlib
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from . import engines


# --------------------------------------------------------------------------
# Binarization
# --------------------------------------------------------------------------
def sauvola_ink(gray: np.ndarray, dpi: float, k: float = 0.2, r: float = 127.5) -> np.ndarray:
    """Sauvola local threshold. Returns bool array, True = ink (dark)."""
    window = max(15, int(dpi / 4) | 1)
    g = gray.astype(np.float64)
    mean = cv2.boxFilter(g, -1, (window, window), borderType=cv2.BORDER_REFLECT)
    sqmean = cv2.boxFilter(g * g, -1, (window, window), borderType=cv2.BORDER_REFLECT)
    std = np.sqrt(np.maximum(sqmean - mean * mean, 0))
    thr = mean * (1 + k * (std / r - 1))
    ink = g < thr
    n, labels, stats, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8)
    if n > 1:
        small = stats[:, cv2.CC_STAT_AREA] <= 2  # isolated speckles only cost bytes
        small[0] = False
        ink[small[labels]] = False
    return ink


# --------------------------------------------------------------------------
# Page content analysis (decides whether bitonal output is faithful)
# --------------------------------------------------------------------------
def analyze_scan(rgb_or_gray: np.ndarray) -> dict:
    """Detect colour content (stamps, signatures, highlights) and photos.

    * colour: fraction of pixels whose Lab chroma exceeds 25 (paper tint and
      JPEG fringes stay well below that)
    * picture: fraction of flat mid-tone area at ~1/4 resolution - text
      strokes are high-variance, photos/shading are flat mid-tones
    """
    img = rgb_or_gray
    if img.ndim == 3:
        small = cv2.resize(img, (max(1, img.shape[1] // 4), max(1, img.shape[0] // 4)), interpolation=cv2.INTER_AREA)
        lab = cv2.cvtColor(small, cv2.COLOR_RGB2LAB).astype(np.float32)
        chroma = np.hypot(lab[..., 1] - 128.0, lab[..., 2] - 128.0)
        color_frac = float(np.mean(chroma > 25.0))
        gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    else:
        gray = cv2.resize(img, (max(1, img.shape[1] // 4), max(1, img.shape[0] // 4)), interpolation=cv2.INTER_AREA)
        color_frac = 0.0
    g = gray.astype(np.float32)
    ink_lvl, paper_lvl = np.percentile(g, 2), np.percentile(g, 98)
    mean = cv2.blur(g, (5, 5))
    sq = cv2.blur(g * g, (5, 5))
    std = np.sqrt(np.maximum(sq - mean * mean, 0))
    mid = (g > ink_lvl + 40) & (g < paper_lvl - 40)
    picture_frac = float(np.mean(mid & (std < 6.0)))
    return {"color_frac": round(color_frac, 5), "picture_frac": round(picture_frac, 5),
            "paper": float(paper_lvl), "ink": float(ink_lvl),
            # calibrated on the corpus: pure text pages measure 0.0000 on both
            "has_color": color_frac > 0.002, "has_picture": picture_frac > 0.002}


# --------------------------------------------------------------------------
# Encoders
# --------------------------------------------------------------------------
def encode_jpeg(arr: np.ndarray, quality: int, subsampling: int = 2) -> bytes:
    """Baseline JPEG via Pillow/libjpeg-turbo. subsampling 0 = 4:4:4, 2 = 4:2:0."""
    buf = io.BytesIO()
    im = Image.fromarray(arr)
    kw = {"quality": int(quality), "optimize": True, "progressive": False}
    if im.mode == "RGB":
        kw["subsampling"] = subsampling
    im.save(buf, "JPEG", **kw)
    return buf.getvalue()


def png_flate(im: Image.Image) -> tuple[bytes, dict, bytes | None]:
    """Encode losslessly as PNG and reuse its IDAT zlib stream as FlateDecode data.

    Returns (data, decode_parms, palette_rgb_bytes_or_None). PNG rows carry
    per-row filter bytes, which PDF expresses as /Predictor 15.
    """
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    data = buf.getvalue()
    pos, idat, plte = 8, [], None
    bit_depth = 8
    color_type = 0
    while pos < len(data):
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + length]
        if ctype == b"IHDR":
            bit_depth, color_type = chunk[8], chunk[9]
        elif ctype == b"PLTE":
            plte = chunk
        elif ctype == b"IDAT":
            idat.append(chunk)
        pos += 12 + length
    colors = {0: 1, 2: 3, 3: 1}.get(color_type)
    if colors is None:
        raise ValueError("PNG colour type not supported for PDF embedding")
    parms = {"Predictor": 15, "Colors": colors, "BitsPerComponent": bit_depth, "Columns": im.width}
    return b"".join(idat), parms, plte


def flate(raw: bytes) -> bytes:
    return zlib.compress(raw, 9)


def jbig2_generic(ink: np.ndarray, cancel=None) -> bytes:
    """Lossless JBIG2 generic-region stream (PDF-ready, no globals)."""
    with tempfile.TemporaryDirectory(prefix="pdfm-jb2-") as td:
        png = Path(td) / "mask.png"
        cv2.imwrite(str(png), np.where(ink, 0, 255).astype(np.uint8))
        cp = engines.run("jbig2", ["-p", png], timeout=300, memory_mb=2048, cancel=cancel)
        if not cp.stdout:
            raise RuntimeError("jbig2enc tidak menghasilkan data")
        return cp.stdout


# --------------------------------------------------------------------------
# MRC (mixed raster content) layers
# --------------------------------------------------------------------------
def picture_mask(rgb: np.ndarray, factor: int = 4) -> np.ndarray:
    """Full-resolution bool mask of photo-like regions (kept out of the text mask)."""
    h, w = rgb.shape[:2]
    small = cv2.resize(rgb, (max(1, w // factor), max(1, h // factor)), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY).astype(np.float32) if small.ndim == 3 else small.astype(np.float32)
    ink_lvl, paper_lvl = np.percentile(g, 2), np.percentile(g, 98)
    mean = cv2.blur(g, (5, 5))
    std = np.sqrt(np.maximum(cv2.blur(g * g, (5, 5)) - mean * mean, 0))
    flat_mid = ((g > ink_lvl + 40) & (g < paper_lvl - 40) & (std < 6.0)).astype(np.uint8)
    if small.ndim == 3:
        lab = cv2.cvtColor(small, cv2.COLOR_RGB2LAB).astype(np.float32)
        chroma = np.hypot(lab[..., 1] - 128, lab[..., 2] - 128)
        flat_mid |= ((chroma > 25) & (std < 10)).astype(np.uint8)
    # keep only sizeable blobs, then grow them to cover object edges
    n, labels, stats, _ = cv2.connectedComponentsWithStats(flat_mid, connectivity=8)
    keep = np.zeros(n, bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= 150
    region = keep[labels].astype(np.uint8)
    region = cv2.morphologyEx(region, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    region = cv2.dilate(region, np.ones((5, 5), np.uint8))
    return cv2.resize(region, (w, h), interpolation=cv2.INTER_NEAREST).astype(bool)


def mrc_layers(rgb: np.ndarray, dpi: float, factor: int):
    """Split a page into ink mask (full res), background and foreground colour (low res)."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    ink = sauvola_ink(gray, dpi)
    ink &= ~picture_mask(rgb)
    h, w = ink.shape
    sw, sh = max(1, w // factor), max(1, h // factor)
    small = cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA)
    ink_small = cv2.resize(ink.astype(np.uint8) * 255, (sw, sh), interpolation=cv2.INTER_AREA) > 0
    hole = cv2.dilate(ink_small.astype(np.uint8), np.ones((3, 3), np.uint8))
    bg = cv2.inpaint(small, hole, 3, cv2.INPAINT_TELEA)
    inkf = ink.astype(np.float32)
    col_sum = cv2.resize(rgb.astype(np.float32) * inkf[..., None], (sw, sh), interpolation=cv2.INTER_AREA)
    cov = cv2.resize(inkf, (sw, sh), interpolation=cv2.INTER_AREA)
    fg = np.zeros_like(small)
    has = cov > 1e-3
    fg[has] = (col_sum[has] / cov[has][:, None]).clip(0, 255).astype(np.uint8)
    if has.any() and (~has).any():
        fg = cv2.inpaint(fg, (~has).astype(np.uint8), 3, cv2.INPAINT_TELEA)
    return ink, bg, fg


# --------------------------------------------------------------------------
# Similarity
# --------------------------------------------------------------------------
def ssim(a: np.ndarray, b: np.ndarray) -> float:
    """Mean SSIM (Gaussian 11x11, sigma 1.5) of two uint8 grayscale images."""
    if a.shape != b.shape:
        b = cv2.resize(b, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_AREA)
    x, y = a.astype(np.float64), b.astype(np.float64)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    mu_x = cv2.GaussianBlur(x, (11, 11), 1.5)
    mu_y = cv2.GaussianBlur(y, (11, 11), 1.5)
    sxx = cv2.GaussianBlur(x * x, (11, 11), 1.5) - mu_x ** 2
    syy = cv2.GaussianBlur(y * y, (11, 11), 1.5) - mu_y ** 2
    sxy = cv2.GaussianBlur(x * y, (11, 11), 1.5) - mu_x * mu_y
    m = ((2 * mu_x * mu_y + c1) * (2 * sxy + c2)) / ((mu_x ** 2 + mu_y ** 2 + c1) * (sxx + syy + c2))
    return float(m.mean())
