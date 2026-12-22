"""Built-in PDF -> Word (.docx) conversion, for PCs without Microsoft Word.

Layout reconstruction on top of pdfminer.six (MIT, already shipped as an OCRmyPDF dependency) and
python-docx (MIT). No PyMuPDF/pdf2docx: MuPDF is AGPL and corrupted scans in our own tests (D2).

What is rebuilt:
  * paragraphs from text lines (own grouping: pdfminer's boxes merge headings with the following
    paragraph and table columns into one box), with font family, size, bold/italic, colour,
    superscript/subscript, alignment, indentation, spacing and line pitch;
  * headings (by size relative to the body text) as Word heading styles, so the navigation pane works;
  * ruled tables (grid of drawn lines/thin rectangles), merged cells and cell shading;
  * pictures (original image data when it can be decoded losslessly, otherwise a 200 dpi crop of the
    rendered page) and vector charts (rendered as a picture together with their labels);
  * links (URI annotations) as Word hyperlinks;
  * repeating page headers/footers as Word headers/footers, with PAGE / NUMPAGES fields when the
    number in them follows the page number;
  * two-column pages as Word sections with two columns (full-width stretches between them as
    one-column sections), a column break where the PDF's right column starts;
  * borderless tables and label/value rows as one line with tab stops at the PDF's positions;
  * one PDF page = one Word page (page break, a page break inside a paragraph cut by the page end, or
    a new section when the page size changes).

Positions: every block's spacing is computed from a model of where Word puts it (EXACT line pitch from
the PDF, text offset inside the line box fitted per font, table rows, pictures, sections; see the
layout model above _Writer), so Word's page looks like the PDF's: in bench/office_bench.py the median
line is within 0.0-0.5 pt of its PDF position and pages match one to one.

What is not: text frames, footnotes, form fields, rotated text (kept as horizontal text); a 1.5-spaced
("multiple") paragraph right after a heading can sit ~2 pt lower than in the PDF (EXACT spacing puts
part of the extra height above the first line).
"""
from __future__ import annotations

import io
import math
import re
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Callable

import pikepdf
import pypdfium2 as pdfium
from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu, Pt, RGBColor
from pdfminer.high_level import extract_pages
from pdfminer.layout import (LAParams, LTAnno, LTChar, LTCurve, LTFigure, LTImage, LTLine, LTPage, LTRect,
                             LTTextBox, LTTextLine)

from . import engines

Progress = Callable[[float, str], None]
EMU_PER_PT = 12700
CID_RE = re.compile(r"\(cid:\d+\)")
BULLET_RE = re.compile(r"^\s*([\u2022\u25aa\u25cf\u25e6\u25a0\u2023\u2043\u2219\u00b7\-\u2013\u2014*\uf0b7\uf0a7\uf076\uf0d8"
                       r"\uf0fc\uf06e\uf071]|\(?\d{1,3}[.)]|\(?[a-zA-Z][.)])\s")
KNOWN_FONTS = {
    "arial": "Arial", "helvetica": "Arial", "liberationsans": "Arial", "arimo": "Arial",
    "timesnewroman": "Times New Roman", "times": "Times New Roman", "timesroman": "Times New Roman",
    "liberationserif": "Times New Roman", "tinos": "Times New Roman",
    "couriernew": "Courier New", "courier": "Courier New", "liberationmono": "Courier New", "cousine": "Courier New",
    "symbol": "Symbol", "zapfdingbats": "Wingdings", "wingdings": "Wingdings", "glyphlessfont": "",
}
SYMBOL_FONTS = {"Symbol", "Wingdings", "Wingdings 2", "Wingdings 3", "Webdings"}


def _noop(f: float, m: str) -> None:
    pass


# ==========================================================================
# Small data model
# ==========================================================================
@dataclass(frozen=True)
class Style:
    font: str
    size: float
    bold: bool
    italic: bool
    color: str | None          # "RRGGBB" or None for black
    vert: str = ""             # "" | "superscript" | "subscript"
    link: str | None = None


@dataclass
class Line:
    x0: float
    y0: float
    x1: float
    y1: float
    pieces: list               # [(text, Style | None, cx, cy, width)]; Style None = inferred space
    size: float
    bold: bool
    order: int
    tabs: list = field(default_factory=list)   # x of the parts after the first (merge_rows)

    @property
    def text(self) -> str:
        return "".join(t for t, *_ in self.pieces)

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2


@dataclass
class Shape:
    x0: float
    y0: float
    x1: float
    y1: float
    stroke: bool
    fill: bool
    fill_color: str | None
    kind: str                  # rect | line | curve


@dataclass
class Picture:
    x0: float
    y0: float
    x1: float
    y1: float
    data: bytes | None = None  # filled later
    source: str = ""           # "original" | "render"
    stream_objid: int | None = None
    kind: str = "image"        # image | figure


@dataclass
class Table:
    xs: list                   # column boundaries, left -> right
    ys: list                   # row boundaries, top -> bottom (descending y)
    merges: list = field(default_factory=list)      # [(r0, c0, r1, c1)]
    cells: dict = field(default_factory=dict)       # (r, c) -> [Line-like pieces lists]
    shading: dict = field(default_factory=dict)     # (r, c) -> "RRGGBB"

    @property
    def bbox(self):
        return (self.xs[0], self.ys[-1], self.xs[-1], self.ys[0])


@dataclass
class PageData:
    index: int
    width: float
    height: float
    lines: list = field(default_factory=list)
    shapes: list = field(default_factory=list)
    pictures: list = field(default_factory=list)
    tables: list = field(default_factory=list)
    links: list = field(default_factory=list)      # [(x0, y0, x1, y1, url)]
    header: list = field(default_factory=list)
    footer: list = field(default_factory=list)
    scan: bool = False


# ==========================================================================
# Fonts and colours
# ==========================================================================
def font_family(fontname: str) -> str:
    name = fontname.split("+", 1)[-1]
    base = re.split(r"[-,]", name, maxsplit=1)[0]
    base = re.sub(r"(PS)?MT$", "", base)
    base = re.sub(r"PS$", "", base)
    key = re.sub(r"[^a-z]", "", base.lower())
    for prefix in sorted(KNOWN_FONTS, key=len, reverse=True):
        if key == prefix:
            return KNOWN_FONTS[prefix]
    base = re.sub(r"(Bold|Italic|Oblique|Regular|Roman|Book)$", "", base) or base
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", base).strip()


def is_bold(fontname: str) -> bool:
    n = fontname.split("+", 1)[-1].lower()
    return bool(re.search(r"bold|black|heavy|semibold|demibold|[-,]bd\b|[-,]b$", n))


def is_italic(fontname: str) -> bool:
    n = fontname.split("+", 1)[-1].lower()
    return bool(re.search(r"italic|oblique|[-,]it$|[-,]i$", n))


def _to_rgb(cs_comps: int, color) -> tuple[float, float, float] | None:
    if color is None:
        return None
    if isinstance(color, (int, float)):
        vals = [float(color)]
    else:
        try:
            vals = [float(v) for v in color]
        except (TypeError, ValueError):
            return None
    if len(vals) == 1:
        return (vals[0],) * 3
    if len(vals) == 3:
        return tuple(vals)  # type: ignore[return-value]
    if len(vals) == 4:
        c, m, y, k = vals
        return ((1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k))
    return None


def _hex(rgb) -> str | None:
    if rgb is None:
        return None
    r, g, b = (max(0, min(255, round(v * 255))) for v in rgb)
    if r < 40 and g < 40 and b < 40:
        return None            # treat near-black as automatic black
    return f"{r:02X}{g:02X}{b:02X}"


def _char_color(ch: LTChar) -> str | None:
    gs = getattr(ch, "graphicstate", None)
    if gs is None:
        return None
    return _hex(_to_rgb(0, getattr(gs, "ncolor", None)))


# ==========================================================================
# Pass 1: read every page
# ==========================================================================
def _walk(obj, lines_out: list, shapes_out: list, pics_out: list, order: list) -> None:
    for o in obj:
        if isinstance(o, LTTextBox):
            for ln in o:
                if isinstance(ln, LTTextLine):
                    lines_out.append((order[0], ln))
                    order[0] += 1
        elif isinstance(o, LTTextLine):
            lines_out.append((order[0], o))
            order[0] += 1
        elif isinstance(o, LTImage):
            pics_out.append(o)
        elif isinstance(o, LTFigure):
            _walk(o, lines_out, shapes_out, pics_out, order)
        elif isinstance(o, LTCurve):          # LTRect and LTLine are LTCurve subclasses
            shapes_out.append(o)
        elif isinstance(o, LTChar):           # text inside figures when layout analysis skipped them
            pass


def _make_line(ln: LTTextLine, order: int, links: list) -> Line | None:
    pieces = []
    sizes = Counter()
    bold = Counter()
    chars = [c for c in ln if isinstance(c, LTChar)]
    if not chars:
        return None
    # baseline: the most common bottom among the dominant size
    for c in chars:
        sizes[round(c.size * 2) / 2] += 1
    dom = sizes.most_common(1)[0][0]
    base = Counter(round(c.y0, 1) for c in chars if round(c.size * 2) / 2 == dom).most_common(1)[0][0]
    for c in ln:
        if isinstance(c, LTAnno):
            t = c.get_text()
            if t == " ":
                pieces.append((" ", None, None, None, 0.0))
            continue
        if not isinstance(c, LTChar):
            continue
        t = CID_RE.sub("", c.get_text())
        if not t:
            continue
        size = round(c.size * 2) / 2
        vert = ""
        if size < dom * 0.82 and c.y0 > base + dom * 0.18:
            vert = "superscript"
        elif size < dom * 0.82 and c.y0 < base - dom * 0.08:
            vert = "subscript"
        cx, cy = (c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2
        url = next((u for (a, b, x, y, u) in links if a <= cx <= x and b <= cy <= y), None)
        st = Style(font_family(c.fontname), size if not vert else dom, is_bold(c.fontname), is_italic(c.fontname),
                   _char_color(c), vert, url)
        bold[st.bold] += len(t)
        pieces.append((t, st, cx, cy, c.x1 - c.x0))
    if not any(s for _, s, *_ in pieces):
        return None
    # y0 = bottom of the normal text, not of a subscript: pitches and Word positions follow the baseline.
    # x0/x1 = ink: Word's PDFs carry the trailing space of every line (3 pt), and a margin measured
    # with it let one more word onto Word's lines (measured: 4.4 pt too wide, lines rewrapped)
    ink = [c for c in chars if c.get_text().strip()] or chars
    return Line(min(c.x0 for c in ink), base, max(c.x1 for c in ink), ln.y1, pieces, dom,
                bold.most_common(1)[0][0], order)


def _shape(o: LTCurve) -> Shape:
    kind = "rect" if isinstance(o, LTRect) else "line" if isinstance(o, LTLine) else "curve"
    fill_color = _hex(_to_rgb(0, o.non_stroking_color)) if o.fill else None
    if o.fill and fill_color is None:
        rgb = _to_rgb(0, o.non_stroking_color)
        fill_color = "000000" if rgb is not None else None
    return Shape(o.x0, o.y0, o.x1, o.y1, bool(o.stroke), bool(o.fill), fill_color, kind)


def _page_links(pdf: pikepdf.Pdf, index: int) -> list:
    out = []
    try:
        for a in pdf.pages[index].obj.get("/Annots", []) or []:
            if a.get("/Subtype") != "/Link":
                continue
            act = a.get("/A")
            if act is None or act.get("/S") != "/URI":
                continue
            x0, y0, x1, y1 = [float(v) for v in a.Rect]
            out.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), str(act.URI)))
    except Exception:
        pass
    return out


def read_pages(src: Path, password: str | None, scan_pages: set, progress: Progress, cancel) -> list[PageData]:
    pages: list[PageData] = []
    params = LAParams(line_margin=0.3, char_margin=2.0, word_margin=0.1, boxes_flow=0.5, all_texts=True)
    with pikepdf.open(src, password=password or "") as pdf:
        n = len(pdf.pages)
        for i, lp in enumerate(extract_pages(str(src), password=password or "", laparams=params)):
            if cancel is not None and cancel.is_set():
                raise engines.Cancelled("dibatalkan")
            progress(0.1 + 0.4 * i / max(1, n), f"Membaca tata letak halaman {i + 1}/{n}")
            assert isinstance(lp, LTPage)
            pd = PageData(i, lp.width, lp.height, links=_page_links(pdf, i), scan=i in scan_pages)
            raw_lines: list = []
            shapes: list = []
            pics: list = []
            _walk(lp, raw_lines, shapes, pics, [0])
            # make coordinates relative to the page box (pdfminer reports user space)
            ox, oy = lp.x0, lp.y0
            for order, ln in raw_lines:
                line = _make_line(ln, order, pd.links)
                if line is not None:
                    pd.lines.append(line)
            pd.shapes = [_shape(s) for s in shapes]
            for im in pics:
                pd.pictures.append(Picture(im.x0, im.y0, im.x1, im.y1, stream_objid=getattr(im.stream, "objid", None)))
            if ox or oy:
                _shift(pd, -ox, -oy)
            pages.append(pd)
    return pages


def _shift(pd: PageData, dx: float, dy: float) -> None:
    for o in [*pd.lines, *pd.shapes, *pd.pictures]:
        o.x0 += dx
        o.x1 += dx
        o.y0 += dy
        o.y1 += dy
    for ln in pd.lines:
        ln.pieces = [(t, s, None if cx is None else cx + dx, None if cy is None else cy + dy, w)
                     for t, s, cx, cy, w in ln.pieces]
    pd.links = [(a + dx, b + dy, c + dx, d + dy, u) for a, b, c, d, u in pd.links]


# ==========================================================================
# Tables (ruled grids)
# ==========================================================================
def _merge_positions(vals: list[float], tol: float = 2.0) -> list[float]:
    out: list[list[float]] = []
    for v in sorted(vals):
        if out and v - out[-1][-1] <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return [sum(g) / len(g) for g in out]


def find_tables(pd: PageData) -> None:
    hs, vs = [], []          # (a0, a1, pos)
    for s in pd.shapes:
        w, h = s.x1 - s.x0, s.y1 - s.y0
        if h <= 2.5 and w > 4:
            hs.append((s.x0, s.x1, (s.y0 + s.y1) / 2))
        elif w <= 2.5 and h > 4:
            vs.append((s.y0, s.y1, (s.x0 + s.x1) / 2))
        elif s.kind == "rect" and s.stroke and w > 4 and h > 4:
            hs += [(s.x0, s.x1, s.y0), (s.x0, s.x1, s.y1)]
            vs += [(s.y0, s.y1, s.x0), (s.y0, s.y1, s.x1)]
    if len(hs) < 2 or len(vs) < 2:
        return
    tol = 2.5
    n = len(hs) + len(vs)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for i, (x0, x1, y) in enumerate(hs):
        for j, (y0, y1, x) in enumerate(vs):
            if x0 - tol <= x <= x1 + tol and y0 - tol <= y <= y1 + tol:
                parent[find(i)] = find(len(hs) + j)
    groups: dict[int, tuple[list, list]] = defaultdict(lambda: ([], []))
    for i in range(len(hs)):
        groups[find(i)][0].append(hs[i])
    for j in range(len(vs)):
        groups[find(len(hs) + j)][1].append(vs[j])
    for H, V in groups.values():
        if len(H) < 2 or len(V) < 2:
            continue
        xs = _merge_positions([x for _, _, x in V])
        ys = _merge_positions([y for _, _, y in H])[::-1]          # top -> bottom
        if len(xs) < 2 or len(ys) < 2 or (len(xs) == 2 and len(ys) == 2):
            continue           # a single framed box is a border, not a table
        if xs[-1] - xs[0] < 30 or ys[0] - ys[-1] < 10:
            continue
        t = Table(xs, ys)
        _table_merges(t, H, V)
        pd.tables.append(t)


def _covers(segs, pos, a, b, tol=2.5, need=0.6) -> bool:
    span = b - a
    if span <= 0:
        return True
    covered = 0.0
    for s0, s1, p in segs:
        if abs(p - pos) <= tol:
            covered = max(covered, min(b, s1) - max(a, s0))
    return covered >= need * span


def _table_merges(t: Table, H, V) -> None:
    rows, cols = len(t.ys) - 1, len(t.xs) - 1
    parent = {(r, c): (r, c) for r in range(rows) for c in range(cols)}

    def find(a):
        while parent[a] != a:
            a = parent[a]
        return a

    def union(a, b):
        parent[find(a)] = find(b)
    for r in range(rows):
        for c in range(cols - 1):
            if not _covers(V, t.xs[c + 1], t.ys[r + 1], t.ys[r]):
                union((r, c), (r, c + 1))
    for r in range(rows - 1):
        for c in range(cols):
            if not _covers(H, t.ys[r + 1], t.xs[c], t.xs[c + 1]):
                union((r, c), (r + 1, c))
    regions: dict = defaultdict(list)
    for cell in parent:
        regions[find(cell)].append(cell)
    for cells in regions.values():
        if len(cells) < 2:
            continue
        r0, r1 = min(r for r, _ in cells), max(r for r, _ in cells)
        c0, c1 = min(c for _, c in cells), max(c for _, c in cells)
        if len(cells) == (r1 - r0 + 1) * (c1 - c0 + 1):        # only rectangular regions can merge
            t.merges.append((r0, c0, r1, c1))


def assign_table_text(pd: PageData) -> None:
    """Move characters inside a table into its cells; drop the lines that become empty."""
    if not pd.tables:
        return
    keep = []
    for ln in pd.lines:
        rest = []
        moved = False
        for piece in ln.pieces:
            t, st, cx, cy, _ = piece
            tbl = None
            if cx is not None:
                tbl = next((tb for tb in pd.tables if tb.xs[0] <= cx <= tb.xs[-1] and tb.ys[-1] <= cy <= tb.ys[0]), None)
            if tbl is None:
                if st is None and moved:
                    continue
                rest.append(piece)
                continue
            moved = True
            c = max(0, min(len(tbl.xs) - 2, _bisect(tbl.xs, cx)))
            r = max(0, min(len(tbl.ys) - 2, _bisect_desc(tbl.ys, cy)))
            for (r0, c0, r1, c1) in tbl.merges:
                if r0 <= r <= r1 and c0 <= c <= c1:
                    r, c = r0, c0
            bucket = tbl.cells.setdefault((r, c), {})
            bucket.setdefault(ln.order, []).append(piece)
        if any(s is not None for _, s, *_ in rest) and not moved:
            keep.append(ln)
        elif any(s is not None for _, s, *_ in rest):
            xs = [cx for _, s, cx, _ in rest if s is not None]
            ln.pieces = rest
            ln.x0, ln.x1 = min(xs) - 1, max(xs) + 1
            keep.append(ln)
    pd.lines = keep
    # inter-word spaces that were split off at a cell boundary
    for tbl in pd.tables:
        for (r, c) in list(tbl.cells):
            for order, pieces in tbl.cells[(r, c)].items():
                while pieces and pieces[0][1] is None:
                    pieces.pop(0)
                while pieces and pieces[-1][1] is None:
                    pieces.pop()
        for s in pd.shapes:
            if not s.fill or not s.fill_color or s.fill_color in ("FFFFFF", "000000"):
                continue
            for r in range(len(tbl.ys) - 1):
                for c in range(len(tbl.xs) - 1):
                    x0, x1, y1, y0 = tbl.xs[c], tbl.xs[c + 1], tbl.ys[r], tbl.ys[r + 1]
                    ix = max(0.0, min(x1, s.x1) - max(x0, s.x0))
                    iy = max(0.0, min(y1, s.y1) - max(y0, s.y0))
                    if ix * iy >= 0.7 * (x1 - x0) * (y1 - y0):
                        tbl.shading[(r, c)] = s.fill_color


def _bisect(xs, v):
    for i in range(len(xs) - 1):
        if v < xs[i + 1]:
            return i
    return len(xs) - 2


def _bisect_desc(ys, v):
    for i in range(len(ys) - 1):
        if v > ys[i + 1]:
            return i
    return len(ys) - 2


# ==========================================================================
# Vector figures (charts) -> one rendered picture with their labels
# ==========================================================================
def find_figures(pd: PageData) -> None:
    in_table = lambda s: any(tb.xs[0] - 3 <= s.x0 and s.x1 <= tb.xs[-1] + 3 and tb.ys[-1] - 3 <= s.y0
                             and s.y1 <= tb.ys[0] + 3 for tb in pd.tables)
    cand = []
    for s in pd.shapes:
        w, h = s.x1 - s.x0, s.y1 - s.y0
        if in_table(s):
            continue
        if s.kind == "rect" and (w > 0.5 * pd.width or h > 0.5 * pd.height):
            continue                 # page frames and text backgrounds
        if (h <= 2.5 and w > 0.3 * pd.width) or (w <= 2.5 and h > 0.3 * pd.height):
            continue                 # rules and separators
        cand.append(s)
    if len(cand) < 6:
        return
    pad = 6.0
    n = len(cand)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for i in range(n):
        a = cand[i]
        for j in range(i + 1, n):
            b = cand[j]
            if a.x0 - pad <= b.x1 and b.x0 - pad <= a.x1 and a.y0 - pad <= b.y1 and b.y0 - pad <= a.y1:
                parent[find(i)] = find(j)
    groups = defaultdict(list)
    for i in range(n):
        groups[find(i)].append(cand[i])
    page_area = pd.width * pd.height
    for g in groups.values():
        if len(g) < 6:
            continue
        x0, y0 = min(s.x0 for s in g), min(s.y0 for s in g)
        x1, y1 = max(s.x1 for s in g), max(s.y1 for s in g)
        area = (x1 - x0) * (y1 - y0)
        if area < 0.015 * page_area or area > 0.6 * page_area:
            continue
        # labels just outside the plot area belong to the chart too
        inside = [ln for ln in pd.lines if x0 - 30 <= ln.cx <= x1 + 30 and y0 - 14 <= (ln.y0 + ln.y1) / 2 <= y1 + 14
                  and (ln.x1 - ln.x0) < (x1 - x0) + 60]
        chars = sum(len(ln.text) for ln in inside)
        if len(inside) > 30 or chars > 400:
            continue                 # mostly text: a decorated text block, not a chart
        if inside:
            x0 = min(x0, min(ln.x0 for ln in inside))
            x1 = max(x1, max(ln.x1 for ln in inside))
            y0 = min(y0, min(ln.y0 for ln in inside))
            y1 = max(y1, max(ln.y1 for ln in inside))
        ids = {id(ln) for ln in inside}
        pd.lines = [ln for ln in pd.lines if id(ln) not in ids]
        pd.pictures.append(Picture(x0 - 2, y0 - 2, x1 + 2, y1 + 2, kind="figure"))


# ==========================================================================
# Headers and footers that repeat on most pages
# ==========================================================================
def _hf_key(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\d+", "#", text)).strip().lower()


def _separated(pd: PageData, ln: Line, band: str) -> bool:
    """A running header/footer sits apart from the body: nothing within 1.6 line heights of it on
    the body side (repeated body lines, e.g. a form's first line, are packed against the text)."""
    gap_need = 1.6 * ln.size
    for other in pd.lines:
        if other is ln or not other.text.strip():
            continue
        if band == "header" and other.y1 <= ln.y0 and ln.y0 - other.y1 < gap_need and other.y1 > ln.y0 - 3 * ln.size:
            return False
        if band == "footer" and other.y0 >= ln.y1 and other.y0 - ln.y1 < gap_need and other.y0 < ln.y1 + 3 * ln.size:
            return False
    return True


def find_headers_footers(pages: list[PageData]) -> dict:
    """Mark repeating top/bottom lines. Returns {"header": [...], "footer": [...]} templates.

    A line counts when, on at least half of the pages (min. 2), the same text (numbers aside) sits at
    the same height (±3 pt) in the outer 10% of the page, no larger than the body text, and apart from
    the body (see _separated). Missing a real header only leaves it in the body on every page, as in
    the PDF; a false header would move body text, so the test is strict."""
    if len(pages) < 2:
        return {"header": [], "footer": []}
    body = body_font_size(pages)
    out = {}
    for band in ("header", "footer"):
        seen: dict[str, list] = defaultdict(list)
        for pd in pages:
            for ln in pd.lines:
                top = ln.y1 > pd.height * 0.9 if band == "header" else ln.y0 < pd.height * 0.1
                if top and ln.text.strip() and ln.size <= body * 1.1 and _separated(pd, ln, band):
                    seen[_hf_key(ln.text)].append((pd, ln))
        need = max(2, math.ceil(len(pages) * 0.5))
        templates = []
        # distance from the page's own top (header) or bottom (footer): pages of other sizes or
        # orientation keep their header at the same distance from the edge, not at the same y
        edge = (lambda pd, ln: pd.height - ln.y0) if band == "header" else (lambda pd, ln: ln.y0)
        for key, hits in seen.items():
            ys = Counter(round(edge(pd, ln)) for pd, ln in hits)
            y_mode = ys.most_common(1)[0][0]
            hits = [(pd, ln) for pd, ln in hits if abs(edge(pd, ln) - y_mode) <= 3]
            pages_hit = {pd.index for pd, _ in hits}
            if len(pages_hit) < need:
                continue
            for pd, ln in hits:
                getattr(pd, band).append(ln)
                pd.lines = [x for x in pd.lines if x is not ln]
            templates.append(_hf_template(hits, len(pages)))
        templates.sort(key=lambda t: -t["y"])
        out[band] = templates
    return out


def _hf_template(hits, total) -> dict:
    """Text pieces of the first occurrence; numbers that follow the page number become fields."""
    pd0, ln0 = hits[0]
    texts = {pd.index: ln.text for pd, ln in hits}
    nums_by_page = {i: [int(m) for m in re.findall(r"\d+", t)] for i, t in texts.items()}
    # only numbers standing on their own ("Halaman 3 dari 10", "- 3 -", "3/10") can be page numbers;
    # digits inside dates, codes or amounts (2024-03-28, INV-03, 1.250) never become fields
    alone = [bool(re.fullmatch(r"(^|[\s(\[/])\d+($|[\s)\]/])", text_slice))
             for text_slice in (_around(texts[pd0.index], m) for m in re.finditer(r"\d+", texts[pd0.index]))]
    fields: dict[int, str] = {}
    first = nums_by_page[pd0.index]
    for k in range(len(first)):
        if k >= len(alone) or not alone[k] or len(nums_by_page) < 2:
            continue
        offsets = {nums[k] - i for i, nums in nums_by_page.items() if len(nums) > k}
        if len(offsets) == 1:
            fields[k] = "PAGE"
    if fields:
        for k in range(len(first)):
            values = {nums[k] for nums in nums_by_page.values() if len(nums) > k}
            if k not in fields and k < len(alone) and alone[k] and values == {total}:
                fields[k] = "NUMPAGES"
    return {"line": ln0, "fields": fields, "x": ln0.x0, "cx": ln0.cx, "y": ln0.y1, "page_width": pd0.width,
            "page_height": pd0.height}


def _around(text: str, m: re.Match) -> str:
    return text[max(0, m.start() - 1):m.end() + 1] if m.start() > 0 else text[:m.end() + 1]


# ==========================================================================
# Pictures: original data or a rendered crop
# ==========================================================================
def fill_pictures(src: Path, password: str | None, pages: list[PageData], keep_scan_images: bool, cancel) -> dict:
    stats = {"original": 0, "render": 0, "scan_skipped": 0}
    doc = pdfium.PdfDocument(str(src), password=password)
    try:
        with pikepdf.open(src, password=password or "") as pdf:
            for pd in pages:
                if cancel is not None and cancel.is_set():
                    raise engines.Cancelled("dibatalkan")
                keep = []
                for pic in pd.pictures:
                    area = (pic.x1 - pic.x0) * (pic.y1 - pic.y0)
                    if area < 16:
                        continue
                    if pic.kind == "image" and area > 0.8 * pd.width * pd.height and pd.scan and not keep_scan_images:
                        stats["scan_skipped"] += 1
                        continue
                    keep.append(pic)
                pd.pictures = keep
                need_render = []
                for pic in pd.pictures:
                    if pic.kind == "image" and pic.stream_objid:
                        data = _original_image(pdf, pic.stream_objid)
                        if data:
                            pic.data, pic.source = data, "original"
                            stats["original"] += 1
                            continue
                    need_render.append(pic)
                if need_render:
                    _render_crops(doc, pd, need_render)
                    stats["render"] += len(need_render)
    finally:
        doc.close()
    return stats


def _original_image(pdf: pikepdf.Pdf, objid: int) -> bytes | None:
    try:
        obj = pdf.get_object((objid, 0))
        if "/SMask" in obj or "/Mask" in obj or obj.get("/ImageMask", False):
            return None
        filt = obj.get("/Filter")
        if isinstance(filt, pikepdf.Array) and len(filt) == 1:
            filt = filt[0]
        if filt == pikepdf.Name.DCTDecode and obj.get("/ColorSpace") in (pikepdf.Name.DeviceRGB, pikepdf.Name.DeviceGray) \
                and "/Decode" not in obj:
            return bytes(obj.read_raw_bytes())          # the original JPEG, byte for byte
        img = pikepdf.PdfImage(obj)
        pil = img.as_pil_image()
        if pil.mode not in ("RGB", "L", "1", "P", "RGBA", "LA"):
            pil = pil.convert("RGB")
        buf = io.BytesIO()
        pil.save(buf, "PNG", optimize=False)
        return buf.getvalue()
    except Exception:
        return None


def _render_crops(doc, pd: PageData, pics: list, dpi: int = 200) -> None:
    page = doc[pd.index]
    try:
        # pdfminer coordinates are relative to the MediaBox; render the MediaBox too
        mb = page.get_mediabox()
        page.set_cropbox(*mb)
        scale = dpi / 72.0
        pil = page.render(scale=scale, may_draw_forms=True, draw_annots=False).to_pil().convert("RGB")
    finally:
        page.close()
    W, Hh = pil.size
    for pic in pics:
        x0 = max(0, int(pic.x0 / pd.width * W))
        x1 = min(W, int(math.ceil(pic.x1 / pd.width * W)))
        y0 = max(0, int((pd.height - pic.y1) / pd.height * Hh))
        y1 = min(Hh, int(math.ceil((pd.height - pic.y0) / pd.height * Hh)))
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        buf = io.BytesIO()
        pil.crop((x0, y0, x1, y1)).save(buf, "PNG", optimize=False)
        pic.data, pic.source = buf.getvalue(), "render"


# ==========================================================================
# Pass 2: paragraphs and reading order
# ==========================================================================
@dataclass
class Para:
    lines: list
    kind: str = "p"             # p | h1 | h2 | h3

    @property
    def top(self):
        return max(ln.y1 for ln in self.lines)

    @property
    def bottom(self):
        return min(ln.y0 for ln in self.lines)

    @property
    def x0(self):
        return min(ln.x0 for ln in self.lines)

    @property
    def x1(self):
        return max(ln.x1 for ln in self.lines)


def _columns_right(lines: list, ln: Line) -> float:
    same = [x.x1 for x in lines if abs(x.x0 - ln.x0) < 24 or (x.x0 <= ln.cx <= x.x1)]
    return max(same) if same else ln.x1


def is_multicolumn(pd: PageData) -> bool:
    """Two (or more) text columns: many lines entirely left of the centre and many entirely right,
    and they are text-column wide (the cells of a borderless table are short: they are rows)."""
    mid = pd.width / 2
    left = [ln.x1 - ln.x0 for ln in pd.lines if ln.x1 < mid + 4]
    right = [ln.x1 - ln.x0 for ln in pd.lines if ln.x0 > mid - 4]
    n = len(pd.lines)
    if n < 8 or len(left) < 0.25 * n or len(right) < 0.25 * n:
        return False
    return statistics.median(left) >= 0.25 * pd.width and statistics.median(right) >= 0.25 * pd.width


def merge_rows(lines: list, gutter: float | None = None) -> list:
    """Lines on one baseline that stand apart (cells of a borderless table, a label and its value, a
    date flush right) become one line with a tab before each later part, left to right, so Word keeps
    them on one line at their positions instead of stacking them; never across a column gutter."""
    rows: list[list] = []
    for ln in sorted(lines, key=lambda l: (-l.y0, l.x0)):
        r = rows[-1] if rows else None
        if r and abs(r[0].y0 - ln.y0) <= 0.25 * min(r[0].size, ln.size) and abs(r[0].size - ln.size) <= 0.25 * ln.size:
            r.append(ln)
        else:
            rows.append([ln])
    out = []
    for r in rows:
        r.sort(key=lambda l: l.x0)
        groups = [[r[0]]]
        for a, b in zip(r, r[1:]):
            crosses = gutter is not None and a.x1 <= gutter <= b.x0
            if b.x0 <= a.x1 + 0.5 * a.size or crosses:
                groups.append([b])
            else:
                groups[-1].append(b)
        for g in groups:
            if len(g) == 1:
                out.append(g[0])
                continue
            pieces = list(g[0].pieces)
            for part in g[1:]:
                pieces.append(("\t", None, None, None, 0.0))
                pieces.extend(part.pieces)
            out.append(Line(g[0].x0, statistics.median(l.y0 for l in g), g[-1].x1, max(l.y1 for l in g), pieces,
                            g[0].size, g[0].bold, min(l.order for l in g), [l.x0 for l in g[1:]]))
    return out


def typical_pitch(pages: list[PageData]) -> float:
    """Baseline distance inside a paragraph, as a multiple of the font size: the 25th percentile over the
    whole document (pairs of consecutive lines also include paragraph gaps, which are larger)."""
    ratios = []
    for pd in pages:
        lines = sorted(pd.lines, key=lambda l: l.order)
        for a, b in zip(lines, lines[1:]):
            p = a.y0 - b.y0
            if 0 < p < 3 * a.size and abs(a.size - b.size) < 0.5:
                ratios.append(p / a.size)
    if not ratios:
        return 1.2
    ratios.sort()
    return max(0.9, ratios[len(ratios) // 4])


def group_paragraphs(pd: PageData, body_size: float, typical: float = 1.2, body_right: float | None = None,
                     gutter: float | None = None) -> list[Para]:
    lines = sorted(merge_rows([ln for ln in pd.lines if ln.text.strip()], gutter), key=lambda l: l.order)
    if not lines:
        return []
    multi = is_multicolumn(pd)
    paras: list[Para] = []
    cur: list[Line] = []
    for ln in lines:
        if cur:
            prev = cur[-1]
            pitch = prev.y0 - ln.y0
            # once a paragraph has its line pitch, a line at another distance starts a new one (a link
            # line 19.8 pt below a 17.0 pt paragraph was glued to it and broke its justification)
            est = statistics.median(a.y0 - b.y0 for a, b in zip(cur, cur[1:])) if len(cur) >= 2 else None
            overlap = min(prev.x1, ln.x1) - max(prev.x0, ln.x0)
            right = _columns_right(lines, prev)
            if body_right is not None and not multi:
                right = max(right, body_right)
            new = (pitch <= 0 or pitch > typical * prev.size * 1.35
                   or overlap < 0.3 * min(prev.x1 - prev.x0, ln.x1 - ln.x0) and abs(prev.x0 - ln.x0) > 2 * prev.size
                   or abs(ln.size - prev.size) > 0.15 * prev.size
                   or ln.bold != prev.bold and (len(prev.text) < 120 or len(ln.text) < 120) and
                   _all_bold(prev) != _all_bold(ln)
                   or bool(BULLET_RE.match(ln.text))
                   or bool(ln.tabs) or bool(prev.tabs)
                   or est is not None and abs(pitch - est) > max(1.0, 0.06 * est)
                   or ended_early(prev, ln, right))
            if new:
                paras.append(Para(cur))
                cur = []
        cur.append(ln)
    if cur:
        paras.append(Para(cur))
    for p in paras:
        size = Counter()
        for ln in p.lines:
            for t, st, *_ in ln.pieces:
                if st is not None:
                    size[st.size] += len(t)
        dom = size.most_common(1)[0][0] if size else body_size
        text = " ".join(ln.text for ln in p.lines).strip()
        if len(text) <= 200 and len(p.lines) <= 3:
            if dom >= body_size * 1.45:
                p.kind = "h1"
            elif dom >= body_size * 1.2:
                p.kind = "h2"
            elif dom >= body_size * 1.04 and all(_all_bold(ln) for ln in p.lines):
                p.kind = "h3"
    return paras


def first_word_width(ln: Line) -> float:
    """Width of the line's first word (up to the first space), from the character centres."""
    styled = [(t, cx) for t, s, cx, *_ in ln.pieces]
    end_cx, n = None, 0
    for t, cx in styled:
        if t.isspace():
            if n:
                break
            continue
        if cx is not None:
            end_cx = cx
        n += len(t)
    if end_cx is None:
        return 0.0
    char_w = (ln.x1 - ln.x0) / max(1, len(ln.text))
    return end_cx - ln.x0 + char_w / 2


def ended_early(prev: Line, nxt: Line, right: float) -> bool:
    """The writer broke the line on purpose: the next line's first word would have fitted after it.
    (A line wrapped by the layout engine ends where the next word no longer fitted.)"""
    if prev.text.rstrip().endswith(("-", "\u00ad")):
        return False
    space = 0.28 * prev.size
    return prev.x1 + space + first_word_width(nxt) < right - 1.0


def _all_bold(ln: Line) -> bool:
    styled = [s for _, s, *_ in ln.pieces if s is not None]
    return bool(styled) and all(s.bold for s in styled)


def body_font_size(pages: list[PageData]) -> float:
    c = Counter()
    for pd in pages:
        for ln in pd.lines:
            for t, st, *_ in ln.pieces:
                if st is not None:
                    c[st.size] += len(t)
    return c.most_common(1)[0][0] if c else 11.0


def body_font(pages: list[PageData]) -> str:
    c = Counter()
    for pd in pages:
        for ln in pd.lines:
            for t, st, *_ in ln.pieces:
                if st is not None and st.font:
                    c[st.font] += len(t)
    return c.most_common(1)[0][0] if c else "Calibri"


def ordered_blocks(pd: PageData, paras: list[Para]) -> list:
    """Paragraphs in reading order, with tables and pictures inserted where they sit on the page."""
    blocks: list = list(paras)
    others = [("table", t, t.bbox) for t in pd.tables] + [("pic", p, (p.x0, p.y0, p.x1, p.y1)) for p in pd.pictures]
    others.sort(key=lambda o: -o[2][3])
    for kind, obj, (x0, y0, x1, y1) in others:
        at = len(blocks)
        for k, b in enumerate(blocks):
            btop = b.top if isinstance(b, Para) else b[2][3]
            bx0 = b.x0 if isinstance(b, Para) else b[2][0]
            bx1 = b.x1 if isinstance(b, Para) else b[2][2]
            if btop < y1 - 1 and min(bx1, x1) - max(bx0, x0) > -40:
                at = k
                break
        blocks.insert(at, (kind, obj, (x0, y0, x1, y1)))
    return blocks


# ==========================================================================
# Writing the .docx
# ==========================================================================
def _set_run_style(run, st: Style, body_font_name: str) -> None:
    f = run.font
    name = st.font or body_font_name
    f.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), name)
    f.size = Pt(st.size)
    f.bold = st.bold
    f.italic = st.italic
    f.color.rgb = RGBColor.from_string(st.color) if st.color else RGBColor(0, 0, 0)
    if st.vert == "superscript":
        f.superscript = True
    elif st.vert == "subscript":
        f.subscript = True


def _hyperlink(paragraph, url: str):
    part = paragraph.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
                          is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), r_id)
    paragraph._p.append(h)
    return h


def _emit_pieces(paragraph, pieces: list, body_font_name: str) -> None:
    """Runs from (text, Style) pieces; inferred spaces take the style of the text before them."""
    runs: list[list] = []
    last: Style | None = None
    prev_space = False
    for t, st, *_ in pieces:
        if st is None:
            st = last
            if st is None:
                continue
        elif st.font in SYMBOL_FONTS and not any(0xF000 <= ord(ch) <= 0xF0FF for ch in t):
            # the PDF gave the real character (U+2022 for a Symbol bullet); Word reads Symbol/Wingdings
            # text by code (U+F0xx), so a Unicode bullet in Symbol shows another glyph
            st = replace(st, font="")
        # justified text often carries a real space glyph *and* an inferred one: keep a single space
        if t == " " and prev_space:
            continue
        prev_space = t.endswith(" ")
        if runs and runs[-1][0] == st:
            runs[-1][1].append(t)
        else:
            runs.append([st, [t]])
        last = st
    link_el, link_url = None, None
    for st, parts in runs:
        text = "".join(parts)
        if st.link:
            if link_url != st.link:
                link_el, link_url = _hyperlink(paragraph, st.link), st.link
            r = paragraph.add_run(text)
            link_el.append(r._element)
            _set_run_style(r, st, body_font_name)
            r.font.underline = True
            if not st.color:
                r.font.color.rgb = RGBColor(0x05, 0x63, 0xC1)
        else:
            link_el, link_url = None, None
            r = paragraph.add_run(text)
            _set_run_style(r, st, body_font_name)


def _join_lines(lines: list) -> list:
    pieces: list = []
    for k, ln in enumerate(lines):
        lp = list(ln.pieces)
        while lp and lp[-1][1] is None:
            lp.pop()
        while lp and lp[0][1] is None:
            lp.pop(0)
        if not lp:
            continue
        if pieces:
            prev_text = pieces[-1][0]
            if prev_text.endswith("\u00ad"):
                t, st, cx, cy, w = pieces[-1]
                pieces[-1] = (t[:-1], st, cx, cy, w)
            elif not prev_text.endswith("-") and not prev_text.endswith(" "):
                pieces.append((" ", None, None, None, 0.0))
        pieces.extend(lp)
    return pieces


def line_pitch(para: Para, typical: float) -> float:
    """Baseline-to-baseline distance of the paragraph: measured when it has several lines, otherwise the
    document's typical pitch for its font size."""
    lines = para.lines
    pitches = [a.y0 - b.y0 for a, b in zip(lines, lines[1:]) if a.y0 > b.y0]
    if pitches:
        if len(pitches) == len(lines) - 1 and max(pitches) - min(pitches) < 0.1 * lines[0].size:
            # evenly spaced: the mean over the whole paragraph; one line's box jitters by +-0.1 pt and a
            # median of those drifts by up to 0.08 pt a line (measured: +0.7 pt after nine lines)
            return (lines[0].y0 - lines[-1].y0) / (len(lines) - 1)
        return statistics.median(pitches)
    return typical * max(ln.size for ln in lines)


# Where Word puts text inside an EXACT line box of height L: the bottom of the glyph box (pdfminer's
# y0) sits 0.2 * (L - c * size) + b above the box bottom. Word gives a fifth of any extra height to
# the space below the text. (c, b) fitted per font on 6 measurements each (11 and 16 pt, L = 1.15 to
# 2.2 x size, Word 16): residuals <= 0.1 pt, except one Calibri point (0.24 pt).
WORD_TEXT_OFFSET = {"Arial": (1.0, -0.29), "Times New Roman": (1.1, -0.05), "Cambria": (1.19, 0.13),
                    "Calibri": (1.34, 0.17), "Calibri Light": (1.34, 0.17)}
WORD_TEXT_OFFSET_DEFAULT = (1.15, -0.05)
# Word's single line height (hhea ascender + descender + line gap) as a multiple of the font size
NATURAL_LINE = {"Calibri": 1.22, "Calibri Light": 1.22, "Cambria": 1.17, "Segoe UI": 1.33, "Verdana": 1.22,
                "Tahoma": 1.21, "Courier New": 1.13, "Georgia": 1.14}


def word_offset(pitch: float, size: float, font: str) -> float:
    c, b = WORD_TEXT_OFFSET.get(font, WORD_TEXT_OFFSET_DEFAULT)
    return 0.2 * (pitch - c * size) + b


def _para_font(lines: list, body_font_name: str) -> str:
    for ln in lines:
        for _, st, *_ in ln.pieces:
            if st is not None and st.font:
                return st.font
    return body_font_name


def _set_pitch(pf, pitch: float, size: float) -> None:
    pf.line_spacing = Pt(round(pitch * 20) / 20)          # Word stores twentieths of a point
    # EXACT reproduces the PDF; below 0.9 x the font size Word would clip the glyph tops
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY if pitch >= 0.9 * size else WD_LINE_SPACING.AT_LEAST


def _para_format(p, para: Para, col_left: float, col_right: float, ref: float, pitch: float,
                 font: str = "") -> float:
    """Alignment, indents and vertical spacing of one paragraph. `ref` is where the block before it ends
    in Word (the bottom of its last line box, or the top of the column). Returns where this one ends."""
    pf = p.paragraph_format
    lines = para.lines
    width = max(1.0, col_right - col_left)
    first, rest = lines[0], lines[1:]
    left = min(ln.x0 for ln in (rest or lines))
    centers = [abs(ln.cx - (col_left + col_right) / 2) for ln in lines]
    align = WD_ALIGN_PARAGRAPH.LEFT
    if lines[0].tabs:
        pass                              # parts at tab stops: only left alignment keeps them in place
    elif all(c < 4 for c in centers) and any((ln.x1 - ln.x0) < 0.9 * width for ln in lines):
        align = WD_ALIGN_PARAGRAPH.CENTER
    elif len(lines) >= 2 and all(abs(ln.x1 - col_right) < 3 for ln in lines[:-1]) and \
            all(abs(ln.x0 - left) < 3 for ln in rest[:-1] or rest):
        align = WD_ALIGN_PARAGRAPH.JUSTIFY
    elif all(abs(ln.x1 - col_right) < 3 for ln in lines) and left > col_left + 0.2 * width:
        align = WD_ALIGN_PARAGRAPH.RIGHT
    pf.alignment = align
    if align in (WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.JUSTIFY):
        ind = left - col_left
        if abs(ind) > 1:
            pf.left_indent = Pt(round(ind, 1))
        if rest and abs(first.x0 - left) > 2:
            pf.first_line_indent = Pt(round(first.x0 - left, 1))
    _set_pitch(pf, pitch, max(ln.size for ln in lines))
    off = word_offset(pitch, first.size, font)
    sb = max(0.0, min(500.0, round(ref - first.y0 - pitch + off, 1)))
    pf.space_before = Pt(sb)
    pf.space_after = Pt(0)
    return ref - sb - pitch * len(lines)


def _add_field(paragraph, instr: str, style: Style, body_font_name: str) -> None:
    def r_with(child):
        run = paragraph.add_run()
        _set_run_style(run, style, body_font_name)
        run._element.append(child)
        return run
    b = OxmlElement("w:fldChar")
    b.set(qn("w:fldCharType"), "begin")
    r_with(b)
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    r_with(it)
    s = OxmlElement("w:fldChar")
    s.set(qn("w:fldCharType"), "separate")
    r_with(s)
    run = paragraph.add_run("1")
    _set_run_style(run, style, body_font_name)
    e = OxmlElement("w:fldChar")
    e.set(qn("w:fldCharType"), "end")
    r_with(e)


def _write_hf(part, templates: list, body_font_name: str, margins: tuple, typical: float) -> None:
    """Header or footer lines at the PDF's horizontal position, EXACT pitch, and the PDF's distance
    between lines (the section's header/footer distance places the first/last line)."""
    left, right, page_w = margins
    first = True
    prev_y0 = None
    for tpl in templates:
        p = part.paragraphs[0] if first and part.paragraphs else part.add_paragraph()
        first = False
        ln = tpl["line"]
        pf = p.paragraph_format
        pitch = typical * ln.size
        _set_pitch(pf, pitch, ln.size)
        pf.space_after = Pt(0)
        off = word_offset(pitch, ln.size, _para_font([ln], body_font_name))
        pf.space_before = Pt(max(0.0, round(prev_y0 - ln.y0 - pitch + off, 1))) if prev_y0 is not None else Pt(0)
        prev_y0 = ln.y0
        center = (left + page_w - right) / 2
        if abs(ln.cx - center) < 8:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif ln.x1 > page_w - right - 8 and ln.x0 > center:
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        else:
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            if abs(ln.x0 - left) > 1:
                pf.left_indent = Pt(round(ln.x0 - left, 1))
        num_k = 0
        pieces = [(t, s) for t, s, *_ in ln.pieces]
        buf: list = []
        last_style = next((s for _, s in pieces if s is not None), None)
        text = "".join(t for t, _ in pieces)
        # split text on numbers so field numbers can be swapped in
        pos = 0
        for m in re.finditer(r"\d+", text):
            if m.start() > pos:
                buf.append(("text", text[pos:m.start()]))
            buf.append(("num", m.group()))
            pos = m.end()
        if pos < len(text):
            buf.append(("text", text[pos:]))
        for kind, val in buf:
            if kind == "num" and num_k in tpl["fields"]:
                _add_field(p, tpl["fields"][num_k], last_style, body_font_name)
            else:
                r = p.add_run(val)
                _set_run_style(r, last_style, body_font_name)
            if kind == "num":
                num_k += 1


def _margins(pages: list[PageData], typical: float) -> dict:
    """Word page margins chosen so that every page's content fits its text area: left and top from
    the outermost content of any page (a page that starts lower or further in gets a spacer or an
    indent instead); right from the longest body lines plus 1.5 pt - a line that filled the width in
    the PDF still fits, and no further word does (the shortest word plus a space is wider); bottom
    three body lines below the lowest content. Every page ends with an explicit break, so the bottom
    margin never decides where a page ends; the slack only keeps a page whose text came out a little
    taller in Word from spilling onto an extra page (measured: 3 -> 4 pages without it)."""
    slack = 3 * typical * body_font_size(pages)
    lefts, rights, tops, bottoms = [], [], [], []
    for pd in pages:
        xs0 = [ln.x0 for ln in pd.lines] + [p.x0 for p in pd.pictures] + [t.xs[0] for t in pd.tables]
        # the top of a Word line box is one pitch above its bottom
        ys1 = [ln.y0 + typical * ln.size for ln in pd.lines] + [p.y1 for p in pd.pictures] + [t.ys[0] for t in pd.tables]
        ys0 = [ln.y0 for ln in pd.lines] + [p.y0 for p in pd.pictures] + [t.ys[-1] for t in pd.tables]
        if xs0:
            lefts.append(min(xs0))
            tops.append(pd.height - max(ys1))
            bottoms.append(min(ys0))
        x1s = sorted(ln.x1 for ln in pd.lines)
        if x1s:
            p95 = x1s[int(0.95 * (len(x1s) - 1))]
            rights.append(pd.width - max(x for x in x1s if x <= p95 + 0.02 * pd.width))
    clamp = lambda v: max(6.0, min(144.0, v))
    return {"left": clamp(min(lefts)) if lefts else 72.0,
            "right": clamp(min(rights) - 1.5) if rights else 72.0,
            "top": clamp(min(tops)) if tops else 72.0,
            "bottom": max(6.0, min(144.0, min(bottoms) - 2.0 - slack)) if bottoms else 72.0}


# --------------------------------------------------------------------------
# Two-column pages
# --------------------------------------------------------------------------
@dataclass
class Region:
    """A stretch of a page with one Word column layout: one block list per column."""
    cols: list                 # [(left, right)] per column
    blocks: list


def column_geometry(pd: PageData) -> tuple | None:
    """(right edge of the left column, left edge of the right column) of a two-column page."""
    if not is_multicolumn(pd):
        return None
    mid = pd.width / 2
    left = sorted(ln.x1 for ln in pd.lines if ln.x1 < mid + 4)
    right = sorted(ln.x0 for ln in pd.lines if ln.x0 > mid - 4)
    p = left[int(0.9 * (len(left) - 1))]
    lx1 = max(x for x in left if x <= p + 3)
    q = right[int(0.1 * (len(right) - 1))]
    rx0 = min(x for x in right if x >= q - 3)
    return (lx1, rx0) if rx0 - lx1 >= 6 else None


def doc_columns(pages: list[PageData]) -> dict:
    """Column geometry per page index. Pages of a two-column document share one geometry (one Word
    section) unless theirs differs by more than 12 pt; a page without its own two-column layout gets
    the document's, so its blocks can still sit in the left or right column."""
    own = {pd.index: column_geometry(pd) for pd in pages}
    by_width: dict[int, list] = defaultdict(list)
    for pd in pages:
        if own[pd.index]:
            by_width[round(pd.width)].append(own[pd.index])
    med = {w: (statistics.median(g[0] for g in gs), statistics.median(g[1] for g in gs)) for w, gs in by_width.items()}
    out = {}
    for pd in pages:
        g, m = own[pd.index], med.get(round(pd.width))
        out[pd.index] = m if (g is None or (m and abs(g[0] - m[0]) <= 12 and abs(g[1] - m[1]) <= 12)) else g
    return out


def _box(b) -> tuple:
    return (b.x0, b.bottom, b.x1, b.top) if isinstance(b, Para) else b[2]


def page_regions(pd: PageData, paras: list, col_left: float, col_right: float, geom: tuple | None) -> list[Region]:
    """Split a page into full-width and two-column stretches, top to bottom. A block wholly left of the
    gutter goes in the left column, wholly right of it in the right one, anything crossing it is full
    width; within a column the blocks keep their top-to-bottom order."""
    blocks = ordered_blocks(pd, paras)
    one = [(col_left, col_right)]
    if geom is None:
        return [Region(one, [blocks])] if blocks else []
    lx1, rx0 = geom
    g = (lx1 + rx0) / 2
    two = [(col_left, min(lx1 + 1.5, g)), (rx0, col_right)]
    regions: list[Region] = []
    for b in sorted(blocks, key=lambda b: -_box(b)[3]):
        x0, _, x1, _ = _box(b)
        side = 0 if x1 <= g else 1 if x0 >= g else None
        cols = one if side is None else two
        if not regions or regions[-1].cols is not cols:
            regions.append(Region(cols, [[] for _ in cols]))
        regions[-1].blocks[side or 0].append(b)
    # a two-column stretch holding only single lines on the left (a heading, a date) is one-column text:
    # each line fits in either width, and it saves two section breaks
    for r in regions:
        if r.cols is two and not r.blocks[1] and all(isinstance(b, Para) and len(b.lines) == 1 for b in r.blocks[0]):
            r.cols, r.blocks = one, [r.blocks[0]]
    merged: list[Region] = []
    for r in regions:
        if merged and merged[-1].cols is one and r.cols is one:
            merged[-1].blocks[0].extend(r.blocks[0])
        else:
            merged.append(r)
    return merged


# --------------------------------------------------------------------------
# Small XML helpers python-docx has no API for
# --------------------------------------------------------------------------
def _tw(pt: float) -> str:
    return str(int(round(pt * 20)))


def _set_compat_mode(doc, mode: str) -> None:
    compat = doc.settings.element.find(qn("w:compat"))
    if compat is None:
        return
    for cs in compat.findall(qn("w:compatSetting")):
        if cs.get(qn("w:name")) == "compatibilityMode":
            cs.set(qn("w:val"), mode)


def _plain_fonts(doc, name: str) -> None:
    """Explicit fonts instead of theme fonts in the defaults and the styles used, so Word shows the
    PDF's font and not Calibri/Cambria from the template theme."""
    targets = [doc.styles.element.find(f"{qn('w:docDefaults')}/{qn('w:rPrDefault')}/{qn('w:rPr')}")]
    for sname in ("Normal", "Heading 1", "Heading 2", "Heading 3", "Header", "Footer", "Table Grid"):
        try:
            targets.append(doc.styles[sname].element.get_or_add_rPr())
        except KeyError:
            continue
    for rpr in targets:
        if rpr is None:
            continue
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rpr.insert(0, rf)
        for a in [a for a in rf.attrib if a.endswith("Theme")]:
            del rf.attrib[a]
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(a), name)


def _mark_size(p, half_points: int) -> None:
    """Font size of the paragraph mark (its line height when the paragraph is otherwise empty)."""
    ppr = p._p.get_or_add_pPr()
    rpr = ppr.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        ppr.append(rpr)
    for tag in ("w:sz", "w:szCs"):
        e = OxmlElement(tag)
        e.set(qn("w:val"), str(half_points))
        rpr.append(e)


def _set_columns(section, cols: list, text_left: float, text_right: float) -> None:
    sp = section._sectPr
    el = sp.find(qn("w:cols"))
    if el is None:
        el = OxmlElement("w:cols")
        grid = sp.find(qn("w:docGrid"))
        if grid is not None:
            grid.addprevious(el)
        else:
            sp.append(el)
    for child in list(el):
        el.remove(child)
    el.attrib.clear()
    if len(cols) < 2:
        el.set(qn("w:space"), "720")
        return
    (_, r0), (l1, _) = cols
    w1 = r0 - text_left
    space = max(6.0, l1 - r0)
    w2 = max(36.0, (text_right - text_left) - w1 - space)
    el.set(qn("w:num"), "2")
    el.set(qn("w:space"), _tw(space))
    el.set(qn("w:equalWidth"), "0")
    for w, s in ((w1, space), (w2, None)):
        c = OxmlElement("w:col")
        c.set(qn("w:w"), _tw(w))
        if s is not None:
            c.set(qn("w:space"), _tw(s))
        el.append(c)


def _table_indent(table, ind_pt: float) -> None:
    if abs(ind_pt) <= 0.5:
        return
    tblPr = table._tbl.tblPr
    el = OxmlElement("w:tblInd")
    el.set(qn("w:w"), _tw(ind_pt))
    el.set(qn("w:type"), "dxa")
    for tag in ("w:tblBorders", "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook", "w:tblCaption",
                "w:tblDescription", "w:tblPrChange"):
        nxt = tblPr.find(qn(tag))
        if nxt is not None:
            nxt.addprevious(el)
            return
    tblPr.append(el)


# --------------------------------------------------------------------------
# The writer
# --------------------------------------------------------------------------
# Layout model, measured with Word 16 (calibration in docs/DECISIONS.md, D13):
#  * EXACT line spacing L: each line box ends L below the previous one; the first one ends
#    space_before + L below the end of the block before it (measured: within 0.2 pt);
#  * an inline picture in a paragraph whose mark is 1 pt makes that paragraph exactly as tall as the
#    picture (measured: 50.0 pt for a 50 pt picture);
#  * a table starts right where the block before it ends; in compatibility mode 15 its left border
#    sits on the margin plus tblInd (mode 14, python-docx's template default, puts it 5.7 pt outside);
#  * a continuous section break adds no height; a column-break paragraph of 1 pt starts the right
#    column 1 pt below the top of the stretch;
#  * mode 15 drops space_before when page_break_before starts the page (kept at the start of the
#    document and after a new-page section break), so such a gap becomes a spacer paragraph.
COMPAT_MODE = "15"
HEADING_STYLES = {"h1": "Heading 1", "h2": "Heading 2", "h3": "Heading 3"}


class _Writer:
    """Appends blocks to the document while tracking where Word will put them (see the layout model):
    every block's spacing is computed from where the previous one ends in Word, not in the PDF, so
    small differences do not add up down the page."""

    def __init__(self, doc, font_name: str, typical: float, m: dict, hf: dict, stats: Counter):
        self.doc, self.font, self.typical, self.m, self.hf, self.stats = doc, font_name, typical, m, hf, stats
        self.key = None              # (page size, columns) of the open section
        self.pending_break = False   # the next element must start a new page
        self.last_p = None           # (paragraph, Para, column right): may continue on the next page
        self.after_table = False     # the last body element is a table

    def _take_break(self) -> bool:
        b, self.pending_break = self.pending_break, False
        return b

    def spacer(self, height: float, page_break: bool = False):
        self.after_table = False
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = Pt(max(0.7, round(height, 1)))
        pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        if page_break:
            pf.page_break_before = True
        self.last_p = None
        return p

    # -- sections --------------------------------------------------------
    def _break_section(self, start) -> None:
        """End the open section at the last paragraph (no extra empty paragraph, which could spill
        onto a page of its own) and open a new one with the same properties."""
        body = self.doc.element.body
        sentinel = body.get_or_add_sectPr()
        last = sentinel.getprevious()
        if last is None or last.tag != qn("w:p") or last.find(f"{qn('w:pPr')}/{qn('w:sectPr')}") is not None:
            last = self.spacer(0.7)._p
        last.set_sectPr(sentinel.clone())
        for ref in sentinel.xpath("w:headerReference|w:footerReference"):
            sentinel.remove(ref)
        self.doc.sections[-1].start_type = start

    def section(self, pd: PageData, cols: list, page_start: bool) -> None:
        key = (round(pd.width), round(pd.height), tuple((round(a, 1), round(b, 1)) for a, b in cols))
        if key == self.key:
            return
        first = self.key is None
        if not first:
            self._break_section(WD_SECTION.NEW_PAGE if page_start else WD_SECTION.CONTINUOUS)
            if page_start:
                self.pending_break = False
                self.last_p = None
        sec = self.doc.sections[-1]
        m = self.m
        sec.page_width, sec.page_height = Emu(int(pd.width * EMU_PER_PT)), Emu(int(pd.height * EMU_PER_PT))
        sec.orientation = WD_ORIENT.LANDSCAPE if pd.width > pd.height else WD_ORIENT.PORTRAIT
        sec.left_margin, sec.right_margin = Pt(m["left"]), Pt(m["right"])
        sec.top_margin, sec.bottom_margin = Pt(m["top"]), Pt(m["bottom"])
        head, foot = self.hf.get("header"), self.hf.get("footer")
        # header/footer at the height they had in the PDF: the header's first line box starts at the
        # header distance, the footer's last one ends at the footer distance
        if head:
            h0 = head[0]["line"]
            L = self.typical * h0.size
            off = word_offset(L, h0.size, _para_font([h0], self.font))
            # from the top of the page the template came from: other page sizes keep that distance
            sec.header_distance = Pt(round(max(6.0, head[0]["page_height"] - h0.y0 - L + off), 1))
        else:
            sec.header_distance = Pt(max(12.0, min(m["top"] - 12, 36.0)))
        if foot:
            f1 = foot[-1]["line"]
            off = word_offset(self.typical * f1.size, f1.size, _para_font([f1], self.font))
            sec.footer_distance = Pt(round(max(6.0, f1.y0 - off), 1))
        else:
            sec.footer_distance = Pt(max(12.0, min(m["bottom"] - 12, 36.0)))
        _set_columns(sec, cols, m["left"], pd.width - m["right"])
        if first:
            if head:
                _write_hf(sec.header, head, self.font, (m["left"], m["right"], pd.width), self.typical)
            if foot:
                _write_hf(sec.footer, foot, self.font, (m["left"], m["right"], pd.width), self.typical)
        self.key = key
        self.stats["sections"] += 1
        if len(cols) > 1:
            self.stats["column_sections"] += 1

    # -- blocks ----------------------------------------------------------
    def para(self, b: Para, cl: float, cr: float, ref: float) -> float:
        pitch = line_pitch(b, self.typical)
        font = _para_font(b.lines, self.font)
        if len(b.lines) == 1:
            # one line: the font's single line height, so its box does not reach far below the text
            # (Word puts a fifth of any extra height there: a 14 pt title at the document's 1.72 pitch
            # pushed the next paragraph 3.8 pt down), and no taller than the room above it, or
            # space_before would go negative (list items 15.9 pt apart were moved 4.7 pt each)
            c, bb = WORD_TEXT_OFFSET.get(font, WORD_TEXT_OFFSET_DEFAULT)
            size = b.lines[0].size
            fit = (ref - b.lines[0].y0 + bb - 0.2 * c * size) / 0.8
            pitch = max(0.95 * size, min(NATURAL_LINE.get(font, 1.15) * size, fit))
        if self.pending_break and _continues(self.last_p, b):
            # a paragraph cut by the page break stays one Word paragraph; a page break inside it at the
            # PDF's cut keeps every page's lines on that page, whatever the bottom margin
            p, first_part, _ = self.last_p
            p.add_run().add_break(WD_BREAK.PAGE)
            _emit_pieces(p, _join_lines(b.lines), self.font)
            self.pending_break = False
            self.last_p = (p, b, cr)
            self.stats["joined_across_pages"] += 1
            # the paragraph keeps the pitch of its first part
            return ref - line_pitch(first_part, self.typical) * len(b.lines)
        brk = self._take_break()
        gap = ref - b.lines[0].y0 - pitch + word_offset(pitch, b.lines[0].size, font)
        if brk and gap >= 1:
            self.spacer(gap, page_break=True)
            self.stats["spacers"] += 1
            ref, brk = ref - gap, False
        style = HEADING_STYLES.get(b.kind)
        self.after_table = False
        p = self.doc.add_paragraph(style=style) if style else self.doc.add_paragraph()
        _emit_pieces(p, _join_lines(b.lines), self.font)
        bottom = _para_format(p, b, cl, cr, ref, pitch, font)
        for x in b.lines[0].tabs:         # tab stops count from the column's left edge
            p.paragraph_format.tab_stops.add_tab_stop(Pt(round(x - cl, 1)))
        if brk:
            p.paragraph_format.page_break_before = True
        if style:
            p.paragraph_format.keep_with_next = True
            self.stats["headings"] += 1
        self.stats["paragraphs"] += 1
        self.last_p = None if style else (p, b, cr)
        return bottom

    def picture(self, obj: Picture, box: tuple, cl: float, cr: float, page_w: float, ref: float) -> float:
        x0, y0, x1, y1 = box
        if obj.data is None:
            return ref
        brk = self._take_break()
        if brk and ref - y1 >= 1:
            self.spacer(ref - y1, page_break=True)
            self.stats["spacers"] += 1
            ref, brk = y1, False
        width = max(1.0, min(x1 - x0, page_w - max(0.0, x0)))
        height = (y1 - y0) * width / max(1e-6, x1 - x0)
        p = self.doc.add_paragraph()
        run = p.add_run()
        try:
            run.add_picture(io.BytesIO(obj.data), width=Emu(int(width * EMU_PER_PT)), height=Emu(int(height * EMU_PER_PT)))
        except Exception:
            p._p.getparent().remove(p._p)
            self.stats["pictures_failed"] += 1
            self.pending_break = brk
            return ref
        self.after_table = False
        run.font.size = Pt(1)
        _mark_size(p, 2)
        pf = p.paragraph_format
        pf.line_spacing = 1.0
        pf.space_after = Pt(0)
        if abs((x0 + x1) / 2 - (cl + cr) / 2) < 12 and width < cr - cl - 4:
            pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif abs(x0 - cl) > 1:
            pf.left_indent = Pt(round(x0 - cl, 1))
        sb = max(0.0, min(500.0, round(ref - y1, 1)))
        pf.space_before = Pt(sb)
        if brk:
            pf.page_break_before = True
        self.stats["figures" if obj.kind == "figure" else "pictures"] += 1
        self.last_p = None
        return ref - sb - height

    def table(self, t: Table, cl: float, ref: float) -> float:
        brk = self._take_break()
        gap = ref - (t.ys[0] + TABLE_BORDER / 2)
        # two tables in a row would merge into one: a paragraph between them is required anyway
        if brk or gap >= 1 or self.after_table:
            h = gap if gap >= 1 else 0.7
            self.spacer(h, page_break=brk)
            ref -= h
        _write_table(self.doc, t, self.font, cl, self.typical)
        self.stats["tables"] += 1
        self.last_p = None
        self.after_table = True
        return ref - (t.ys[0] - t.ys[-1]) - TABLE_BORDER

    def column_break(self) -> None:
        p = self.spacer(1.0, page_break=self._take_break())
        p.add_run().add_break(WD_BREAK.COLUMN)

    def block(self, b, cl: float, cr: float, pd: PageData, ref: float) -> float:
        if isinstance(b, Para):
            return self.para(b, cl, cr, ref)
        kind, obj, box = b
        if kind == "table":
            return self.table(obj, cl, ref)
        return self.picture(obj, box, cl, cr, pd.width, ref)

    # -- pages -----------------------------------------------------------
    def page(self, pi: int, pd: PageData, paras: list, geom: tuple | None) -> None:
        cl, cr = self.m["left"], pd.width - self.m["right"]
        regions = page_regions(pd, paras, cl, cr, geom)
        if pi > 0:
            self.pending_break = True
        if not regions:                          # empty PDF page: an empty Word page
            self.section(pd, [(cl, cr)], True)
            self.spacer(0.7, page_break=self._take_break())
            return
        ref = pd.height - self.m["top"]
        for ri, reg in enumerate(regions):
            self.section(pd, reg.cols, page_start=ri == 0)
            if len(reg.cols) == 1:
                for b in reg.blocks[0]:
                    ref = self.block(b, *reg.cols[0], pd, ref)
                continue
            self.stats["two_column_regions"] += 1
            cref = ref
            for b in reg.blocks[0]:
                cref = self.block(b, *reg.cols[0], pd, cref)
            bottoms = [cref]
            # without a column break before a continuous section break Word would balance the columns
            if reg.blocks[1] or ri < len(regions) - 1:
                self.column_break()
                cref = ref - 1.0
                for b in reg.blocks[1]:
                    cref = self.block(b, *reg.cols[1], pd, cref)
                bottoms.append(cref)
            ref = min(bottoms)


def build_docx(pages: list[PageData], hf: dict, out: Path, title: str = "") -> dict:
    doc = Document()
    _set_compat_mode(doc, COMPAT_MODE)
    body_size = body_font_size(pages)
    font_name = body_font(pages)
    _plain_fonts(doc, font_name)
    normal = doc.styles["Normal"]
    normal.font.size = Pt(body_size)
    npf = normal.paragraph_format
    npf.space_after = Pt(0)
    npf.space_before = Pt(0)
    npf.line_spacing = 1.0
    npf.widow_control = False        # the PDF decided where pages break; Word must not move lines
    if title:
        doc.core_properties.title = title
    typical = typical_pitch(pages)
    m = _margins(pages, typical)
    # one multi-column page makes the whole document column-based: a last page that fills only the
    # left column must still measure line ends against that column, not the page margin
    multi_doc = any(is_multicolumn(pd) for pd in pages)
    geoms = doc_columns(pages)
    stats = Counter()
    w = _Writer(doc, font_name, typical, m, hf, stats)
    for pi, pd in enumerate(pages):
        g = geoms.get(pd.index)
        paras = group_paragraphs(pd, body_size, typical, None if multi_doc else pd.width - m["right"],
                                 None if g is None else (g[0] + g[1]) / 2)
        w.page(pi, pd, paras, geoms.get(pd.index))
    if w.after_table:                    # Word needs a paragraph after the last table
        w.spacer(0.7)
    doc.save(out)
    return dict(stats)


def _continues(last, para: Para) -> bool:
    """The previous page ended inside this paragraph: its last line runs to the right edge, the new
    page starts with the same text style, no bullet, and not with a capital after a full stop."""
    if last is None or para.kind != "p":
        return False
    _, prev, col_right = last
    a, b = prev.lines[-1], para.lines[0]
    if abs(a.size - b.size) > 0.5 or a.bold != b.bold or BULLET_RE.match(b.text):
        return False
    tail = a.text.rstrip()
    if not tail or ended_early(a, b, col_right):
        return False
    if tail[-1] in ".!?:;" and b.text.lstrip()[:1].isupper():
        return False
    return abs(a.x0 - min(ln.x0 for ln in prev.lines)) < 2 * a.size or len(prev.lines) == 1


CELL_PAD = 5.4      # left/right cell margin of the "Table Grid" style (108 twips)
TABLE_BORDER = 0.5  # its border width (sz 4 = 4/8 pt)


def _write_table(doc, t: Table, font_name: str, col_left: float, typical: float) -> None:
    rows, cols = len(t.ys) - 1, len(t.xs) - 1
    table = doc.add_table(rows=rows, cols=cols)
    table.style = "Table Grid"
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    _table_indent(table, t.xs[0] - col_left)
    widths = [t.xs[c + 1] - t.xs[c] for c in range(cols)]
    for r in range(rows):
        row = table.rows[r]
        # Word adds the 0.5 pt border to the row height (measured: every row 0.48 pt taller)
        row.height = Pt(round(t.ys[r] - t.ys[r + 1] - TABLE_BORDER, 1))
        row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
        for c in range(cols):
            table.cell(r, c).width = Pt(widths[c])
    for (r0, c0, r1, c1) in t.merges:
        try:
            table.cell(r0, c0).merge(table.cell(r1, c1))
        except Exception:
            pass
    spans = {(r0, c0): (r1, c1) for (r0, c0, r1, c1) in t.merges}
    for (r, c), by_line in t.cells.items():
        r1, c1 = spans.get((r, c), (r, c))
        _fill_cell(table.cell(r, c), by_line, font_name, typical,
                   top=t.ys[r], bottom=t.ys[r1 + 1], left=t.xs[c], right=t.xs[c1 + 1])
    for (r, c), color in t.shading.items():
        tcpr = table.cell(r, c)._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), color)
        tcpr.append(shd)


def _fill_cell(cell, by_line: dict, font_name: str, typical: float, top: float, bottom: float,
               left: float, right: float) -> None:
    """Cell text with the PDF's vertical position, line pitch and alignment; never taller than the
    PDF row, so rows keep their height."""
    lines = []
    for order in sorted(by_line):
        pieces = by_line[order]
        styled = [p for p in pieces if p[1] is not None]
        if not styled:
            continue
        size = max(p[1].size for p in styled)
        cy = statistics.median(p[3] for p in styled)
        ink = [(p[2] - p[4] / 2, p[2] + p[4] / 2) for p in styled if p[2] is not None and p[0].strip()]
        if not ink:
            continue
        lines.append({"pieces": pieces, "size": size, "y0": cy - size / 2,
                      "x0": min(a for a, _ in ink), "x1": max(b for _, b in ink)})
    if not lines:
        return
    groups = [[lines[0]]]
    for a, b in zip(lines, lines[1:]):
        if a["y0"] - b["y0"] > 1.6 * a["size"]:
            groups.append([b])
        else:
            groups[-1].append(b)
    ref = top - TABLE_BORDER / 2             # below the top border (ys are border centres)
    for gi, g in enumerate(groups):
        para = cell.paragraphs[0] if gi == 0 else cell.add_paragraph()
        for k, ln in enumerate(g):
            if k:
                para.add_run(" ")
            _emit_pieces(para, ln["pieces"], font_name)
        size = max(ln["size"] for ln in g)
        pitches = [a["y0"] - b["y0"] for a, b in zip(g, g[1:]) if a["y0"] > b["y0"]]
        cfont = next((p[1].font for p in g[0]["pieces"] if p[1] is not None and p[1].font), font_name)
        if pitches:
            pitch = statistics.median(pitches)
        else:
            # one line: a line box that ends where the text ends in the PDF; rows are often tighter than
            # the body text's pitch, and a taller line would grow every row (measured: +2.7 pt a row)
            own = ref - g[0]["y0"]
            own += word_offset(own, size, cfont)
            pitch = own if 0.95 * size <= own <= 1.5 * size else min(typical * size, max(0.95 * size, own))
        pf = para.paragraph_format
        _set_pitch(pf, pitch, size)
        need = pitch * len(g)
        off = word_offset(pitch, g[0]["size"], cfont)
        sb = max(0.0, round(min(ref - g[0]["y0"] - pitch + off, ref - bottom - need - 1.0), 1))
        pf.space_before = Pt(sb)
        pf.space_after = Pt(0)
        ref -= sb + need
        gl = min(ln["x0"] for ln in g) - left - CELL_PAD
        gr = right - CELL_PAD - max(ln["x1"] for ln in g)
        if gl > 2 and abs(gl - gr) < max(2.0, 0.15 * (gl + gr)):
            pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif gr < 2.5 and gl > 6:
            pf.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        elif gl > 1.5:
            pf.left_indent = Pt(round(gl, 1))


# ==========================================================================
# Entry point
# ==========================================================================
def convert(src: Path, out: Path, password: str | None = None, scan_pages: set | None = None,
            keep_scan_images: bool = False, progress: Progress = _noop, cancel=None) -> dict:
    pages = read_pages(src, password, scan_pages or set(), progress, cancel)
    progress(0.55, "Mengenali tabel, grafik, header dan footer")
    for pd in pages:
        find_tables(pd)
        assign_table_text(pd)
        find_figures(pd)
    hf = find_headers_footers(pages)
    progress(0.6, "Mengambil gambar")
    pic_stats = fill_pictures(src, password, pages, keep_scan_images, cancel)
    progress(0.75, "Menulis dokumen Word")
    title = ""
    try:
        with pikepdf.open(src, password=password or "") as pdf:
            title = str(pdf.docinfo.get("/Title", "")) if "/Info" in pdf.trailer else ""
    except Exception:
        pass
    stats = build_docx(pages, hf, out, title)
    stats.update({f"pictures_{k}": v for k, v in pic_stats.items() if v})
    stats["header_lines"] = len(hf.get("header", []))
    stats["footer_lines"] = len(hf.get("footer", []))
    stats["pages"] = len(pages)
    return stats
