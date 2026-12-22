"""Editing a PDF: text, images and signatures, shapes, freehand ink, highlights, whiteout, notes.

Every edit is *added* on top of a page: the page's own content stream is wrapped in q/Q and left
byte for byte as it was, so nothing that was already on the page can move or change. Sticky notes
become standard /Text annotations (comments); everything else is drawn into the page and is
therefore visible and printed in every viewer.

Verification after saving (nothing is published if a gate fails):
  G1 struktur     qpdf --check
  G2 render       every page renders; page count, sizes and rotation are unchanged
  G3 area edit    pages without edits: content byte-identical to the original;
                  pages with edits: rendered before/after, every changed pixel lies inside the area
                  of an edit (each edit's box, widened by its line width and 3 px of anti-aliasing)
  G4 teks         every added text line is read back from the result inside its box

Coordinates come from the reader in *display points*: the page as PDFium shows it (CropBox, the
page's /Rotate applied), origin top-left, y down. ``display_matrix`` maps them to user space.

Text uses the bundled Liberation fonts (metric-compatible with Arial, Times New Roman and Courier
New, which the editor uses on screen), embedded as subsets with a ToUnicode map, Windows-1252
codes: every Indonesian letter and common punctuation; other characters become "?" and the editor
says so before saving.
"""
from __future__ import annotations

import io
import math
import time
import zlib
from pathlib import Path

import pikepdf
from pikepdf import Name

from . import fontembed, pdfinfo, safeio, verify
from .engines import Cancelled

ASCENT = {"sans": 0.905, "serif": 0.891, "mono": 0.833}     # hhea ascent / em of the Liberation fonts
LINE = 1.2                                                    # line height / font size (also in the editor)
KINDS = {"text", "image", "rect", "ellipse", "line", "arrow", "ink", "highlight", "underline", "strike",
         "check", "cross", "whiteout", "note"}
MAX_EDITS = 5000
MAX_IMAGE_PX = 2400


class EditError(Exception):
    pass


def _noop(*_a, **_k):
    pass


# ============================================================================ geometry
def _inherited(page_obj, key: str):
    node, depth = page_obj, 0
    while node is not None and depth < 64:
        if key in node:
            return node[key]
        node = node.get("/Parent")
        depth += 1
    return None


def page_box(page_obj) -> tuple[float, float, float, float]:
    """The visible box (CropBox clipped to MediaBox), normalised."""
    mb = [float(v) for v in (_inherited(page_obj, "/MediaBox") or [0, 0, 612, 792])]
    mb = [min(mb[0], mb[2]), min(mb[1], mb[3]), max(mb[0], mb[2]), max(mb[1], mb[3])]
    cb = _inherited(page_obj, "/CropBox")
    if cb is None:
        return tuple(mb)
    cb = [float(v) for v in cb]
    cb = [min(cb[0], cb[2]), min(cb[1], cb[3]), max(cb[0], cb[2]), max(cb[1], cb[3])]
    box = (max(mb[0], cb[0]), max(mb[1], cb[1]), min(mb[2], cb[2]), min(mb[3], cb[3]))
    return box if box[2] > box[0] and box[3] > box[1] else tuple(mb)


def page_rotation(page_obj) -> int:
    r = _inherited(page_obj, "/Rotate")
    try:
        return int(r) % 360 if r is not None else 0
    except (TypeError, ValueError):
        return 0


def display_size(page_obj) -> tuple[float, float]:
    x0, y0, x1, y1 = page_box(page_obj)
    w, h = x1 - x0, y1 - y0
    return (h, w) if page_rotation(page_obj) in (90, 270) else (w, h)


def display_matrix(box, rot: int) -> tuple:
    """[a b c d e f] mapping display points (x right, y down, origin top-left) to user space."""
    x0, y0, x1, y1 = box
    return {0: (1, 0, 0, -1, x0, y1), 90: (0, 1, 1, 0, x0, y0),
            180: (-1, 0, 0, 1, x1, y0), 270: (0, -1, -1, 0, x1, y1)}[rot]


def _apply(m, x, y):
    a, b, c, d, e, f = m
    return a * x + c * y + e, b * x + d * y + f


def _n(v: float) -> str:
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _cm(m) -> str:
    return " ".join(_n(v) for v in m) + " cm\n"


def _rgb(color: str | None) -> tuple[float, float, float] | None:
    if not color:
        return None
    c = str(color).lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        raise EditError(f"Warna tidak valid: {color}")
    return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _col(color, op: str) -> str:
    r, g, b = _rgb(color)
    return f"{_n(r)} {_n(g)} {_n(b)} {op}\n"


def edit_box(e: dict) -> tuple[float, float, float, float]:
    """Display-space bounding box (x0, y0, x1, y1) of an edit, including its line width."""
    k = e["kind"]
    lw = float(e.get("lw") or 0)
    if k in ("line", "arrow"):
        xs, ys = [e["x1"], e["x2"]], [e["y1"], e["y2"]]
        pad = lw / 2 + (max(6.0, 3 * lw) if k == "arrow" else 0)
    elif k == "ink":
        pts = [p for s in e["strokes"] for p in s]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        pad = lw / 2
    elif k in ("highlight", "underline", "strike"):
        xs = [v for r in e["rects"] for v in (r[0], r[0] + r[2])]
        ys = [v for r in e["rects"] for v in (r[1], r[1] + r[3])]
        pad = lw
    elif k == "note":
        xs, ys, pad = [e["x"], e["x"] + 24], [e["y"], e["y"] + 24], 2
    elif k == "text":                     # the text itself may run past the box the user drew
        size, fam = float(e["size"]), e.get("font", "sans")
        width = max([fontembed.text_width("".join(fontembed.winansi_char(c) for c in ln), size, fam,
                                          bool(e.get("bold")), bool(e.get("italic"))) for ln in e["lines"]] or [0])
        xs = [e["x"], e["x"] + e["w"], e["x"] + width, e["x"] + e["w"] - width]
        ys = [e["y"], e["y"] + max(e["h"], (len(e["lines"]) - 1) * LINE * size + 1.25 * size)]
        pad = 1
    else:
        xs, ys = [e["x"], e["x"] + e["w"]], [e["y"], e["y"] + e["h"]]
        pad = lw / 2
    return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad


# ============================================================================ validation
def _num(e, key, lo=-1e5, hi=1e5) -> float:
    v = e.get(key)
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or not lo <= v <= hi:
        raise EditError(f"Nilai '{key}' tidak valid pada suntingan {e.get('kind')}")
    return float(v)


def validate(edits: list, n_pages: int) -> list[dict]:
    if not isinstance(edits, list) or not edits:
        raise EditError("Tidak ada suntingan untuk disimpan")
    if len(edits) > MAX_EDITS:
        raise EditError(f"Terlalu banyak suntingan ({len(edits)}); maksimal {MAX_EDITS}")
    out = []
    for e in edits:
        if not isinstance(e, dict) or e.get("kind") not in KINDS:
            raise EditError(f"Jenis suntingan tidak dikenal: {e.get('kind') if isinstance(e, dict) else e!r}")
        e = dict(e)
        p = e.get("page")
        if not isinstance(p, int) or not 0 <= p < n_pages:
            raise EditError(f"Halaman suntingan tidak ada: {p}")
        k = e["kind"]
        if k in ("line", "arrow"):
            for key in ("x1", "y1", "x2", "y2"):
                _num(e, key)
        elif k == "ink":
            strokes = e.get("strokes")
            if not isinstance(strokes, list) or not strokes or sum(len(s) for s in strokes) > 50000:
                raise EditError("Coretan pena kosong atau terlalu panjang")
            for s in strokes:
                for pt in s:
                    if not (isinstance(pt, list) and len(pt) == 2 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in pt)):
                        raise EditError("Titik coretan pena tidak valid")
        elif k in ("highlight", "underline", "strike"):
            rects = e.get("rects")
            if not isinstance(rects, list) or not rects or len(rects) > 2000:
                raise EditError("Area sorotan kosong")
            for r in rects:
                if not (isinstance(r, list) and len(r) == 4 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in r)):
                    raise EditError("Area sorotan tidak valid")
        elif k == "note":
            _num(e, "x"), _num(e, "y")
            if not str(e.get("text") or "").strip():
                raise EditError("Catatan kosong")
            e["text"] = str(e["text"])[:20000]
        else:
            for key in ("x", "y"):
                _num(e, key)
            _num(e, "w", 0.5), _num(e, "h", 0.5)
        if k == "text":
            lines = e.get("lines")
            if not isinstance(lines, list) or not all(isinstance(s, str) for s in lines) or not "".join(lines).strip():
                raise EditError("Kotak teks kosong")
            if sum(len(s) for s in lines) > 20000:
                raise EditError("Teks terlalu panjang")
            _num(e, "size", 2, 400)
            if e.get("font", "sans") not in ASCENT:
                raise EditError("Font tidak dikenal")
        if k == "image":
            path = Path(str(e.get("path") or ""))
            if not path.is_file():
                raise EditError(f"File gambar tidak ditemukan: {path.name}")
            if path.stat().st_size > 60 * 1024 * 1024:
                raise EditError("File gambar terlalu besar (maksimal 60 MB)")
        if "lw" in e:
            _num(e, "lw", 0, 200)
        for key in ("opacity", "fill_opacity"):
            if key in e:
                _num(e, key, 0, 1)
        out.append(e)
    return out


# ============================================================================ drawing
class _Page:
    """Collects one page's drawing commands and resources."""

    def __init__(self, pdf: pikepdf.Pdf, page: pikepdf.Page, scale: tuple[float, float]):
        self.pdf, self.page = pdf, page
        self.box = page_box(page.obj)
        self.rot = page_rotation(page.obj)
        self.M = display_matrix(self.box, self.rot)
        self.sx, self.sy = scale
        self.ops: list[str] = []
        self.gs: dict[tuple, str] = {}

    def gstate(self, alpha_stroke: float, alpha_fill: float, multiply: bool = False) -> str:
        key = (round(alpha_stroke, 3), round(alpha_fill, 3), multiply)
        if key not in self.gs:
            d = pikepdf.Dictionary(Type=Name.ExtGState, CA=key[0], ca=key[1])
            if multiply:
                d.BM = Name.Multiply
            self.gs[key] = str(self.page.add_resource(self.pdf.make_indirect(d), Name.ExtGState, prefix="PdfmGS"))
        return self.gs[key]

    def s(self, x: float, y: float) -> tuple[float, float]:       # reader display pt -> our display pt
        return x * self.sx, y * self.sy

    def local(self, e) -> tuple[float, float, str]:
        """Matrix for an edit's own box: origin at its bottom-left, y up, in points."""
        x, y = self.s(e["x"], e["y"])
        w, h = e["w"] * self.sx, e["h"] * self.sy
        return w, h, _cm(self.M) + _cm((1, 0, 0, -1, x, y + h))


def _alpha(pg: _Page, e: dict, multiply=False) -> str:
    op = float(e.get("opacity", 1))
    fo = float(e.get("fill_opacity", op))
    if op >= 0.999 and fo >= 0.999 and not multiply:
        return ""
    return f"{pg.gstate(op, fo, multiply)} gs\n"


def _ellipse(w: float, h: float, inset: float) -> str:
    k = 0.5522847498
    rx, ry = max(0.1, w / 2 - inset), max(0.1, h / 2 - inset)
    cx, cy = w / 2, h / 2
    return (f"{_n(cx + rx)} {_n(cy)} m\n"
            f"{_n(cx + rx)} {_n(cy + k * ry)} {_n(cx + k * rx)} {_n(cy + ry)} {_n(cx)} {_n(cy + ry)} c\n"
            f"{_n(cx - k * rx)} {_n(cy + ry)} {_n(cx - rx)} {_n(cy + k * ry)} {_n(cx - rx)} {_n(cy)} c\n"
            f"{_n(cx - rx)} {_n(cy - k * ry)} {_n(cx - k * rx)} {_n(cy - ry)} {_n(cx)} {_n(cy - ry)} c\n"
            f"{_n(cx + k * rx)} {_n(cy - ry)} {_n(cx + rx)} {_n(cy - k * ry)} {_n(cx + rx)} {_n(cy)} c h\n")


def _paint(e: dict) -> tuple[str, str]:
    """(colour/line setup, painting operator) for stroke and/or fill."""
    stroke, fill = e.get("stroke"), e.get("fill")
    lw = float(e.get("lw") or 0)
    setup = ""
    if stroke and lw > 0:
        setup += _col(stroke, "RG") + f"{_n(lw)} w\n"
    if fill:
        setup += _col(fill, "rg")
    if stroke and lw > 0 and fill:
        return setup, "B"
    if fill:
        return setup, "f"
    if stroke and lw > 0:
        return setup, "S"
    return setup, "n"


def _smooth(points: list) -> str:
    """Polyline through the points, smoothed with quadratic midpoints (as drawn on screen)."""
    if len(points) == 1:
        x, y = points[0]
        return f"{_n(x)} {_n(y)} m {_n(x + 0.01)} {_n(y)} l\n"
    out = [f"{_n(points[0][0])} {_n(points[0][1])} m"]
    if len(points) == 2:
        out.append(f"{_n(points[1][0])} {_n(points[1][1])} l")
        return "\n".join(out) + "\n"
    prev = points[0]
    for i in range(1, len(points) - 1):
        cx, cy = points[i]
        mx, my = (cx + points[i + 1][0]) / 2, (cy + points[i + 1][1]) / 2
        # quadratic (prev_mid -> c -> mid) as a cubic
        px, py = prev
        c1 = (px + 2 / 3 * (cx - px), py + 2 / 3 * (cy - py))
        c2 = (mx + 2 / 3 * (cx - mx), my + 2 / 3 * (cy - my))
        out.append(f"{_n(c1[0])} {_n(c1[1])} {_n(c2[0])} {_n(c2[1])} {_n(mx)} {_n(my)} c")
        prev = (mx, my)
    out.append(f"{_n(points[-1][0])} {_n(points[-1][1])} l")
    return "\n".join(out) + "\n"


def _draw(pg: _Page, e: dict, fonts: dict, images: dict) -> str:
    k = e["kind"]
    if k == "text":
        w, h, frame = pg.local(e)
        fam, bold, italic = e.get("font", "sans"), bool(e.get("bold")), bool(e.get("italic"))
        size = float(e["size"])
        name = fonts[(fam, bold, italic)]
        align = e.get("align", "left")
        body = f"BT /{name} {_n(size)} Tf\n" + _col(e.get("color") or "#000000", "rg")
        for i, line in enumerate(e["lines"]):
            text = "".join(fontembed.winansi_char(c) for c in line.rstrip("\r"))
            if not text:
                continue
            lw_ = fontembed.text_width(text, size, fam, bold, italic)
            tx = {"center": (w - lw_) / 2, "right": w - lw_}.get(align, 0.0)
            ty = h - ASCENT[fam] * size - i * LINE * size
            body += f"1 0 0 1 {_n(tx)} {_n(ty)} Tm <{text.encode('cp1252').hex()}> Tj\n"
        return "q\n" + frame + _alpha(pg, e) + body + "ET\nQ\n"
    if k == "image":
        w, h, frame = pg.local(e)
        return "q\n" + frame + _alpha(pg, e) + f"{_n(w)} 0 0 {_n(h)} 0 0 cm /{images[id(e)]} Do\nQ\n"
    if k in ("rect", "whiteout"):
        w, h, frame = pg.local(e)
        if k == "whiteout":
            e = {**e, "fill": e.get("fill") or "#ffffff", "stroke": None, "lw": 0}
        setup, op = _paint(e)
        inset = float(e.get("lw") or 0) / 2 if e.get("stroke") else 0
        return ("q\n" + frame + _alpha(pg, e) + setup +
                f"{_n(inset)} {_n(inset)} {_n(max(0.1, w - 2 * inset))} {_n(max(0.1, h - 2 * inset))} re {op}\nQ\n")
    if k == "ellipse":
        w, h, frame = pg.local(e)
        setup, op = _paint(e)
        inset = float(e.get("lw") or 0) / 2 if e.get("stroke") else 0
        return "q\n" + frame + _alpha(pg, e) + setup + _ellipse(w, h, inset) + op + "\nQ\n"
    if k in ("check", "cross"):
        w, h, frame = pg.local(e)
        lw = float(e.get("lw") or max(1.0, min(w, h) / 9))
        st = _col(e.get("stroke") or "#000000", "RG") + f"{_n(lw)} w 1 J 1 j\n"
        if k == "check":
            path = f"{_n(0.12 * w)} {_n(0.52 * h)} m {_n(0.40 * w)} {_n(0.18 * h)} l {_n(0.90 * w)} {_n(0.86 * h)} l S\n"
        else:
            path = (f"{_n(0.15 * w)} {_n(0.15 * h)} m {_n(0.85 * w)} {_n(0.85 * h)} l S\n"
                    f"{_n(0.15 * w)} {_n(0.85 * h)} m {_n(0.85 * w)} {_n(0.15 * h)} l S\n")
        return "q\n" + frame + _alpha(pg, e) + st + path + "Q\n"
    # the rest is drawn directly in display coordinates (y down)
    head = "q\n" + _cm(pg.M)
    if k in ("line", "arrow"):
        x1, y1 = pg.s(e["x1"], e["y1"])
        x2, y2 = pg.s(e["x2"], e["y2"])
        lw = float(e.get("lw") or 1)
        col = e.get("stroke") or "#000000"
        out = head + _alpha(pg, e) + _col(col, "RG") + _col(col, "rg") + f"{_n(lw)} w 1 J 1 j\n"
        if k == "arrow":
            ang = math.atan2(y2 - y1, x2 - x1)
            size = max(6.0, 3 * lw)
            bx, by = x2 - size * math.cos(ang), y2 - size * math.sin(ang)
            out += f"{_n(x1)} {_n(y1)} m {_n(bx)} {_n(by)} l S\n"
            p1 = (x2 - size * math.cos(ang - 0.45), y2 - size * math.sin(ang - 0.45))
            p2 = (x2 - size * math.cos(ang + 0.45), y2 - size * math.sin(ang + 0.45))
            out += f"{_n(x2)} {_n(y2)} m {_n(p1[0])} {_n(p1[1])} l {_n(p2[0])} {_n(p2[1])} l h f\n"
        else:
            out += f"{_n(x1)} {_n(y1)} m {_n(x2)} {_n(y2)} l S\n"
        return out + "Q\n"
    if k == "ink":
        lw = float(e.get("lw") or 2)
        out = head + _alpha(pg, e) + _col(e.get("stroke") or "#000000", "RG") + f"{_n(lw)} w 1 J 1 j\n"
        for s in e["strokes"]:
            out += _smooth([pg.s(x, y) for x, y in s]) + "S\n"
        return out + "Q\n"
    if k == "highlight":
        e2 = {**e, "opacity": e.get("opacity", 1), "fill_opacity": e.get("opacity", 1)}
        out = head + _alpha(pg, e2, multiply=True) + _col(e.get("color") or "#ffd400", "rg")
        for x, y, w, h in e["rects"]:
            (x, y), w, h = pg.s(x, y), w * pg.sx, h * pg.sy
            out += f"{_n(x)} {_n(y)} {_n(w)} {_n(h)} re f\n"
        return out + "Q\n"
    if k in ("underline", "strike"):
        col = e.get("color") or ("#d32f2f" if k == "strike" else "#1565c0")
        out = head + _alpha(pg, e) + _col(col, "RG")
        for x, y, w, h in e["rects"]:
            (x, y), w, h = pg.s(x, y), w * pg.sx, h * pg.sy
            lw = float(e.get("lw") or max(0.6, h / 14))
            yy = y + h - lw / 2 if k == "underline" else y + h * 0.55
            out += f"{_n(lw)} w {_n(x)} {_n(yy)} m {_n(x + w)} {_n(yy)} l S\n"
        return out + "Q\n"
    raise EditError(f"Jenis suntingan tidak dikenal: {k}")


# ============================================================================ resources
def load_image(path: Path, remove_bg: bool = False, threshold: int = 225):
    """Pillow image ready for embedding: upright (EXIF), at most MAX_IMAGE_PX, RGBA when transparent.
    remove_bg: a scanned signature on paper - near-white becomes transparent, with a soft edge."""
    from PIL import Image, ImageOps
    import numpy as np
    with Image.open(path) as src:
        im = ImageOps.exif_transpose(src)
        im.load()
    if max(im.size) > MAX_IMAGE_PX:
        im.thumbnail((MAX_IMAGE_PX, MAX_IMAGE_PX), Image.LANCZOS)
    has_alpha = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
    im = im.convert("RGBA") if has_alpha or remove_bg else im.convert("RGB")
    if remove_bg:
        arr = np.asarray(im).astype(np.float32)
        lum = arr[..., :3] @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
        lo, hi = threshold - 40, threshold
        a = np.clip((hi - lum) / max(1, hi - lo), 0, 1) * 255
        arr[..., 3] = np.minimum(arr[..., 3], a)
        im = Image.fromarray(arr.astype(np.uint8), "RGBA")
    return im


def _image_xobject(pdf: pikepdf.Pdf, e: dict) -> pikepdf.Object:
    im = load_image(Path(e["path"]), bool(e.get("remove_bg")))
    w, h = im.size
    if im.mode == "RGBA":
        rgb = im.convert("RGB").tobytes()
        alpha = im.getchannel("A").tobytes()
        smask = pikepdf.Stream(pdf, zlib.compress(alpha, 9), Type=Name.XObject, Subtype=Name.Image, Width=w, Height=h,
                               ColorSpace=Name.DeviceGray, BitsPerComponent=8, Filter=Name.FlateDecode)
        x = pikepdf.Stream(pdf, zlib.compress(rgb, 9), Type=Name.XObject, Subtype=Name.Image, Width=w, Height=h,
                           ColorSpace=Name.DeviceRGB, BitsPerComponent=8, Filter=Name.FlateDecode,
                           SMask=pdf.make_indirect(smask))
    else:
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=92, subsampling=0)
        x = pikepdf.Stream(pdf, buf.getvalue(), Type=Name.XObject, Subtype=Name.Image, Width=w, Height=h,
                           ColorSpace=Name.DeviceRGB, BitsPerComponent=8, Filter=Name.DCTDecode)
    return pdf.make_indirect(x)


def _note(pdf: pikepdf.Pdf, pg: _Page, e: dict) -> None:
    x, y = pg.s(e["x"], e["y"])
    corners = [_apply(pg.M, px, py) for px, py in ((x, y), (x + 24, y + 24))]
    xs, ys = [c[0] for c in corners], [c[1] for c in corners]
    r, g, b = _rgb(e.get("color") or "#ffd400")
    annot = pdf.make_indirect(pikepdf.Dictionary(
        Type=Name.Annot, Subtype=Name.Text, Rect=[min(xs), min(ys), max(xs), max(ys)],
        Contents=pikepdf.String(e["text"]), Name=Name.Comment, C=[r, g, b], F=24, Open=False,
        M=pikepdf.String(time.strftime("D:%Y%m%d%H%M%S"))))
    if "/Annots" not in pg.page.obj:
        pg.page.obj.Annots = pdf.make_indirect(pikepdf.Array())
    pg.page.obj.Annots.append(annot)


# ============================================================================ operation
def edit_pdf(src, edits: list, out_dir=None, password: str | None = None, allow_signed: bool = False,
             progress=_noop, cancel=None) -> dict:
    t0 = time.perf_counter()
    src = Path(src)
    with pdfinfo.open_pdf(src, password) as pdf:
        n = len(pdf.pages)
        edits = validate(edits, n)
        signed = pdfinfo.signature_fields(pdf)
        if signed and not allow_signed:
            raise EditError(f"PDF berisi {signed} tanda tangan digital; menyunting akan membatalkannya. "
                            "Centang 'izinkan membatalkan tanda tangan' bila memang ingin melanjutkan.")
        progress(0.05, "Menyiapkan font dan gambar")
        # one embedded font per (family, bold, italic), with every character used
        chars: dict[tuple, set] = {}
        for e in edits:
            if e["kind"] == "text":
                key = (e.get("font", "sans"), bool(e.get("bold")), bool(e.get("italic")))
                chars.setdefault(key, set()).update(fontembed.winansi_char(c) for line in e["lines"] for c in line)
        built = {}
        for key, cs in chars.items():
            cs = {c for c in cs if c not in "\r\n"} | {"?", " "}
            built[key] = fontembed.build_font(pdf, *key, {c.encode("cp1252")[0]: c for c in cs}).font
        by_page: dict[int, list] = {}
        for e in edits:
            by_page.setdefault(e["page"], []).append(e)
        replaced = sum(1 for e in edits if e["kind"] == "text"
                       for line in e["lines"] for c in line if fontembed.winansi_char(c) != c and c not in "\r\n")
        for done, (pi, items) in enumerate(sorted(by_page.items())):
            if cancel is not None and cancel.is_set():
                raise Cancelled("dibatalkan")
            page = pdf.pages[pi]
            dw, dh = display_size(page.obj)
            view = items[0].get("view") or [dw, dh]
            try:
                scale = (dw / float(view[0]), dh / float(view[1]))
            except (TypeError, ValueError, ZeroDivisionError):
                scale = (1.0, 1.0)
            pg = _Page(pdf, page, scale)
            fonts = {key: str(page.add_resource(f, Name.Font, prefix="PdfmF")).lstrip("/")
                     for key, f in built.items()
                     if any(e["kind"] == "text" and (e.get("font", "sans"), bool(e.get("bold")), bool(e.get("italic"))) == key for e in items)}
            images = {}
            for e in items:
                if e["kind"] == "image":
                    images[id(e)] = str(page.add_resource(_image_xobject(pdf, e), Name.XObject, prefix="PdfmIm")).lstrip("/")
            body = ""
            for e in items:
                if e["kind"] == "note":
                    _note(pdf, pg, e)
                else:
                    body += _draw(pg, e, fonts, images)
            if body:
                # the original content is isolated in q/Q so its graphics state cannot leak into ours
                page.contents_add(pikepdf.Stream(pdf, b"q\n"), prepend=True)
                page.contents_add(pikepdf.Stream(pdf, b"\nQ\n" + body.encode("ascii")), prepend=False)
            progress(0.1 + 0.4 * (done + 1) / len(by_page), f"Halaman {pi + 1} disunting")
        enc = True if pdf.is_encrypted else None
        final = safeio.candidate_path(src, " (diedit)", out_dir)
        tmp = safeio.temp_sibling(final)
        try:
            pikepdf.settings.set_flate_compression_level(9)
            pdf.save(tmp, object_stream_mode=pikepdf.ObjectStreamMode.generate, compress_streams=True, encryption=enc)
            progress(0.6, "Memverifikasi hasil")
            gates = verify_edits(src, tmp, edits, password, by_page, n)
            failed = [g for g in gates if not g.passed]
            if failed:
                raise EditError("Hasil suntingan gagal verifikasi: " + "; ".join(f"{g.name}: {g.detail}" for g in failed))
            published = safeio.publish(tmp, final)
        except Exception:
            safeio.discard(tmp)
            raise
    warnings = []
    if replaced:
        warnings.append(f"{replaced} karakter di luar huruf Latin/Windows-1252 ditulis sebagai '?'.")
    if any(e["kind"] == "whiteout" for e in edits):
        warnings.append("Penutup putih hanya menutupi tampilan: teks di bawahnya masih bisa disalin atau dicari. "
                        "Jangan dipakai untuk menyembunyikan data rahasia.")
    return {"operation": "edit_pdf", "status": "ok", "inputs": [str(src)], "outputs": [str(published)],
            "output": str(published), "size_out": published.stat().st_size, "pages": n,
            "pages_edited": [p + 1 for p in sorted(by_page)], "edits": len(edits),
            "notes": sum(1 for e in edits if e["kind"] == "note"), "gates": [g.to_json() for g in gates],
            "warnings": warnings, "duration_s": round(time.perf_counter() - t0, 2)}


# ============================================================================ verification
def _page_content(pdf: pikepdf.Pdf, i: int) -> bytes:
    c = pdf.pages[i].obj.get("/Contents")
    if c is None:
        return b""
    if isinstance(c, pikepdf.Array):
        return b"\n".join(s.read_bytes() for s in c)
    return c.read_bytes()


def verify_edits(src: Path, out: Path, edits: list, password, by_page: dict, n: int) -> list:
    import numpy as np
    import pypdfium2 as pdfium
    gates = [verify.gate_structure(out, password)]
    gates.append(verify.gate_render(src, out, password, password))
    # G3: untouched pages byte-identical, edited pages changed only inside the edits
    with pikepdf.open(src, password=password or "") as a, pikepdf.open(out, password=password or "") as b:
        same = [i for i in range(n) if i not in by_page and _page_content(a, i) == _page_content(b, i)]
        diff_pages = [i + 1 for i in range(n) if i not in by_page and i not in same]
        boxes = {i: (page_box(b.pages[i].obj), page_rotation(b.pages[i].obj)) for i in by_page}
    outside_total, worst = 0, None
    dpi = 72
    with verify._PDFIUM_LOCK:
        da = pdfium.PdfDocument(str(src), password=password)
        db = pdfium.PdfDocument(str(out), password=password)
        try:
            for pi, items in by_page.items():
                pa, pb = da[pi], db[pi]
                ia = np.asarray(pa.render(scale=dpi / 72).to_pil().convert("L"), dtype=np.int16)
                ib = np.asarray(pb.render(scale=dpi / 72).to_pil().convert("L"), dtype=np.int16)
                if ia.shape != ib.shape:
                    outside_total += ia.size
                    continue
                allowed = np.zeros(ia.shape, dtype=bool)
                vw, vh = pb.get_size()
                for e in items:
                    view = e.get("view") or [vw, vh]
                    sx, sy = vw / float(view[0]), vh / float(view[1])
                    x0, y0, x1, y1 = edit_box(e)
                    px = ia.shape[1] / vw
                    pad = 3
                    c0 = max(0, int(math.floor(x0 * sx * px)) - pad)
                    r0 = max(0, int(math.floor(y0 * sy * px)) - pad)
                    c1 = min(ia.shape[1], int(math.ceil(x1 * sx * px)) + pad)
                    r1 = min(ia.shape[0], int(math.ceil(y1 * sy * px)) + pad)
                    allowed[r0:r1, c0:c1] = True
                changed = np.abs(ia - ib) > 24
                outside = int((changed & ~allowed).sum())
                outside_total += outside
                if outside and (worst is None or outside > worst[1]):
                    worst = (pi + 1, outside)
                pa.close(), pb.close()
            # G4: added text reads back inside its box
            missing = []
            for e in edits:
                if e["kind"] != "text":
                    continue
                pg = db[e["page"]]
                tp = pg.get_textpage()
                vw, vh = pg.get_size()
                view = e.get("view") or [vw, vh]
                sx, sy = vw / float(view[0]), vh / float(view[1])
                M = display_matrix(*boxes[e["page"]])
                x0, y0, x1, y1 = e["x"] * sx - 2, e["y"] * sy - 2, (e["x"] + e["w"]) * sx + 2, (e["y"] + e["h"]) * sy + 2
                pts = [_apply(M, px, py) for px, py in ((x0, y0), (x1, y1))]
                got = tp.get_text_bounded(min(p[0] for p in pts), min(p[1] for p in pts),
                                          max(p[0] for p in pts), max(p[1] for p in pts))
                want = "".join("".join(fontembed.winansi_char(c) for c in line) for line in e["lines"])
                if "".join(want.split()) not in "".join(got.split()):
                    missing.append(want[:40])
                tp.close()
                pg.close()
        finally:
            da.close()
            db.close()
    if diff_pages:
        gates.append(verify.Gate("G3 area edit", False, f"Halaman yang tidak disunting ikut berubah: {diff_pages[:10]}"))
    elif outside_total:
        gates.append(verify.Gate("G3 area edit", False, f"{outside_total} piksel berubah di luar area suntingan "
                                 f"(terbanyak di halaman {worst[0]})" if worst else "Ukuran halaman berubah"))
    else:
        gates.append(verify.Gate("G3 area edit", True,
                                 f"{len(by_page)} halaman disunting, perubahan hanya di area suntingan; "
                                 f"{len(same)} halaman lain identik byte per byte"))
    n_text = sum(1 for e in edits if e["kind"] == "text")
    if n_text:
        gates.append(verify.Gate("G4 teks", not missing,
                                 f"{n_text - len(missing)}/{n_text} kotak teks terbaca dari PDF hasil" +
                                 (f"; tidak terbaca: {missing[:3]}" if missing else "")))
    return gates
