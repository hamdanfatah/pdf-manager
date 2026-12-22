"""Printing: page selection and imposition (N-up, booklet, scaling), Windows printers, GDI output.

Pipeline
  layout()      pure: page sizes + paper geometry + options -> sides (one printed face each), every
                page placed in sheet points (origin top-left of the physical paper, y down). The
                preview, the printer output and "save as PDF" all come from this one function, so
                the preview shows what is printed.
  print_pdf()   worker operation: each placement is rendered by PDFium in print mode (annotations
                with their print flag, form fields with their values) at the chosen resolution and
                sent to the printer with StretchDIBits, in bands so memory stays bounded.
  impose_pdf()  worker operation: the same layout written as a new PDF, pages kept as vectors
                (Form XObjects), e.g. a booklet for a print shop.

Why raster output (the approach of SumatraPDF and of Chrome's "print as image"): the printer gets
exactly the pixels PDFium draws on screen - transparency, blend modes, shadings and embedded fonts
cannot be misinterpreted by a printer driver. Measurements: docs/DECISIONS.md D15.

Safety: when the environment variable PDFM_PRINT_ONLY is set, this process refuses every printer
but the one it names. The tests set it to "Microsoft Print to PDF", so they can never reach a real
printer.
"""
from __future__ import annotations

import ctypes
import math
import os
import time
from collections import Counter
from ctypes import wintypes as W
from dataclasses import dataclass
from pathlib import Path

MM = 72 / 25.4
NUPS = (1, 2, 4, 6, 9, 16)
GRIDS = {1: ((1, 1),), 2: ((1, 2), (2, 1)), 4: ((2, 2),), 6: ((2, 3), (3, 2)), 9: ((3, 3),), 16: ((4, 4),)}
SCALES = ("fit", "shrink", "actual", "custom")
ORDERS = ("h", "h_rtl", "v")
ORIENTATIONS = ("auto", "portrait", "landscape")
DUPLEX = ("none", "long", "short", "manual")
DPIS = (150, 300, 600)
BAND_PIXELS = 6_000_000          # one rendered band at most (18 MB in colour)

# paper presets for "save as PDF" (and as names for sizes a printer reports), millimetres
PAPERS = {
    "A4": (210, 297), "A3": (297, 420), "A5": (148, 210), "B5": (176, 250), "F4": (215, 330),
    "Letter": (215.9, 279.4), "Legal": (215.9, 355.6),
}

DEFAULTS = {
    "pages": "",            # page range, '' = all (ops.parse_ranges syntax)
    "subset": "all",        # all | odd | even (page numbers)
    "reverse": False,       # last page first
    "nup": 1,               # pages per sheet side
    "order": "h",           # h: left to right, then down | h_rtl: right to left | v: down, then right
    "border": False,        # a thin frame around every page
    "gap_mm": 0.0,          # space between pages on one side
    "scale": "fit",         # fit | shrink (only if larger) | actual (100 %) | custom
    "custom_pct": 100.0,
    "orientation": "auto",  # auto | portrait | landscape
    "autorotate": True,     # turn a page 90 degrees when that makes it larger
    "margin_mm": 0.0,       # extra margin; never smaller than the printer's unprintable edge
    "booklet": False,       # saddle-stitch booklet: 2 pages per side, both sides, fold in the middle
    "copies": 1,
    "collate": True,
    "duplex": "none",       # none | long | short | manual
    "reverse_backs": False, # manual duplex: print the backs last sheet first
    "rotate_backs": False,  # manual duplex: turn the backs 180 degrees
    "gray": False,          # black and white (the driver is also asked for monochrome)
    "annots": True,         # comments and markup; form field values are always printed
    "dpi": 300,
    "paper": 0,             # printer paper id (DMPAPER_*), 0 = the printer's default
    "bin": 0,               # paper source, 0 = default
    "media": 0,             # media type, 0 = default
}


class PrintError(ValueError):
    pass


def _bool(v) -> bool:
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "ya")
    return bool(v)


def _num(o: dict, k: str, lo: float, hi: float, cast=float):
    try:
        v = cast(o[k])
    except (TypeError, ValueError):
        raise PrintError(f"Nilai '{k}' tidak valid: {o[k]!r}") from None
    if not (lo <= v <= hi) or (isinstance(v, float) and math.isnan(v)):
        raise PrintError(f"Nilai '{k}' harus antara {lo:g} dan {hi:g}")
    return v


def normalize(opts: dict | None) -> dict:
    """Options with defaults filled in, validated; unknown keys are an error."""
    o = dict(DEFAULTS)
    for k, v in (opts or {}).items():
        if k not in DEFAULTS:
            raise PrintError(f"Opsi cetak tidak dikenal: {k}")
        o[k] = v
    o["pages"] = str(o["pages"] or "").strip()
    for k, allowed in (("subset", ("all", "odd", "even")), ("order", ORDERS), ("scale", SCALES),
                       ("orientation", ORIENTATIONS), ("duplex", DUPLEX)):
        if o[k] not in allowed:
            raise PrintError(f"Nilai '{k}' tidak valid: {o[k]!r}")
    for k in ("reverse", "border", "autorotate", "booklet", "collate", "reverse_backs", "rotate_backs",
              "gray", "annots"):
        o[k] = _bool(o[k])
    o["nup"] = _num(o, "nup", 1, 16, int)
    if o["nup"] not in NUPS:
        raise PrintError(f"Halaman per lembar harus salah satu dari {', '.join(map(str, NUPS))}")
    o["dpi"] = _num(o, "dpi", 72, 1200, int)
    if o["dpi"] not in DPIS:
        raise PrintError(f"Resolusi harus salah satu dari {', '.join(map(str, DPIS))} dpi")
    o["gap_mm"] = _num(o, "gap_mm", 0, 50)
    o["margin_mm"] = _num(o, "margin_mm", 0, 60)
    o["custom_pct"] = _num(o, "custom_pct", 5, 500)
    o["copies"] = _num(o, "copies", 1, 999, int)
    for k in ("paper", "bin", "media"):
        o[k] = _num(o, k, 0, 2 ** 31 - 1, int)
    if o["booklet"]:
        o["nup"] = 2
        if o["duplex"] in ("none", "long"):
            # a booklet sheet is landscape and folded in the middle: it is turned over on its short edge
            o["duplex"] = "short"
    return o


# ================================================================================== layout
@dataclass
class Place:
    page: int | None             # 0-based page index; None = an empty cell (booklet padding)
    x: float                     # the page as placed (after rot), sheet points, top-left origin
    y: float
    w: float
    h: float
    rot: int                     # extra quarter turns clockwise (on top of the page's /Rotate)
    clip: tuple                  # (x0, y0, x1, y1) nothing of this page is drawn outside


@dataclass
class Side:
    w: float                     # sheet size in points, as printed (orientation applied)
    h: float
    places: list
    sheet: int                   # physical sheet number (0-based)
    back: bool                   # the back of that sheet


@dataclass
class Geometry:
    w: float                     # physical paper, points
    h: float
    margins: tuple               # unprintable edge (left, top, right, bottom), points

    def rotated(self) -> "Geometry":
        l, t, r, b = self.margins
        # Windows turns portrait 90 degrees counter-clockwise into landscape: the left edge
        # becomes the bottom one
        return Geometry(self.h, self.w, (t, r, b, l))


def geometry(geom: dict | Geometry, orientation: str) -> Geometry:
    """``geom``: {"portrait": {...}, "landscape": {...}} as the printer reports it, or one
    {"w", "h", "margins"} (portrait; landscape derived)."""
    if isinstance(geom, Geometry):
        g = geom
    elif orientation in geom:
        d = geom[orientation]
        return Geometry(float(d["w"]), float(d["h"]), tuple(float(v) for v in d.get("margins", (0, 0, 0, 0))))
    else:
        g = Geometry(float(geom["w"]), float(geom["h"]), tuple(float(v) for v in geom.get("margins", (0, 0, 0, 0))))
    if g.w > g.h:
        g = g.rotated()
    return g.rotated() if orientation == "landscape" else g


def paper_geometry(name_or_mm, margins_mm: float = 0.0) -> dict:
    """Geometry dict for a preset name ('A4') or (w_mm, h_mm), with equal margins."""
    w, h = PAPERS[name_or_mm] if isinstance(name_or_mm, str) else name_or_mm
    m = margins_mm * MM
    return {"w": w * MM, "h": h * MM, "margins": (m, m, m, m)}


def select_pages(n: int, o: dict) -> list[int]:
    from .ops import parse_ranges
    idx = parse_ranges(o["pages"], n)
    if o["subset"] == "odd":
        idx = [i for i in idx if i % 2 == 0]
    elif o["subset"] == "even":
        idx = [i for i in idx if i % 2 == 1]
    if o["reverse"]:
        idx = idx[::-1]
    if not idx:
        raise PrintError("Tidak ada halaman yang cocok dengan pilihan halaman ini")
    return idx


def _content(g: Geometry, o: dict) -> tuple:
    m = o["margin_mm"] * MM
    l, t, r, b = (max(v, m) for v in g.margins)
    return l, t, g.w - r, g.h - b


def _fit(size, cw: float, ch: float, autorotate: bool) -> tuple[float, int]:
    """(scale, rot) that shows the page largest in a cw x ch cell; rot 3 = 90 degrees counter-
    clockwise, the way Windows turns portrait into landscape."""
    pw, ph = size
    s0 = min(cw / pw, ch / ph)
    if autorotate:
        s1 = min(cw / ph, ch / pw)
        if s1 > s0 * 1.0001:
            return s1, 3
    return s0, 0


def _cells(box: tuple, cols: int, rows: int, gap: float) -> list[tuple]:
    x0, y0, x1, y1 = box
    cw = max(1e-6, (x1 - x0 - gap * (cols - 1)) / cols)
    ch = max(1e-6, (y1 - y0 - gap * (rows - 1)) / rows)
    return [(x0 + c * (cw + gap), y0 + r * (ch + gap), x0 + c * (cw + gap) + cw, y0 + r * (ch + gap) + ch)
            for r in range(rows) for c in range(cols)]


def _place(page: int | None, size, cell: tuple, o: dict, paper: Geometry, single: bool) -> Place:
    x0, y0, x1, y1 = cell
    if page is None:
        return Place(None, x0, y0, x1 - x0, y1 - y0, 0, cell)
    fit, rot = _fit(size, x1 - x0, y1 - y0, o["autorotate"])
    dw, dh = (size[1], size[0]) if rot % 2 else size
    s = {"fit": fit, "shrink": min(1.0, fit), "actual": 1.0, "custom": o["custom_pct"] / 100}[o["scale"]]
    w, h = dw * s, dh * s
    # 'actual' and 'custom' on a single page are centred on the paper, so 100 % really is 1:1
    cx0, cy0, cx1, cy1 = (0, 0, paper.w, paper.h) if single and o["scale"] in ("actual", "custom") else cell
    clip = (0, 0, paper.w, paper.h) if single else cell
    return Place(page, cx0 + (cx1 - cx0 - w) / 2, cy0 + (cy1 - cy0 - h) / 2, w, h, rot, clip)


def _orientation_of(size) -> str:
    return "landscape" if size[0] > size[1] * 1.001 else "portrait"


def choose(rep, geom, o: dict) -> tuple[str, tuple]:
    """Sheet orientation and grid (cols, rows) that show the representative page largest.
    Ties: no page turned, then the page's own orientation, then portrait."""
    cands = ("portrait", "landscape") if o["orientation"] == "auto" else (o["orientation"],)
    best = None
    for orient in cands:
        g = geometry(geom, orient)
        x0, y0, x1, y1 = _content(g, o)
        gap = o["gap_mm"] * MM
        for cols, rows in GRIDS[o["nup"]]:
            cw = (x1 - x0 - gap * (cols - 1)) / cols
            ch = (y1 - y0 - gap * (rows - 1)) / rows
            if cw <= 0 or ch <= 0:
                continue
            s, rot = _fit(rep, cw, ch, o["autorotate"])
            key = (round(s, 4), -(rot % 2), orient == _orientation_of(rep), orient == "portrait")
            if best is None or key > best[0]:
                best = (key, orient, (cols, rows))
    if best is None:
        raise PrintError("Margin terlalu besar untuk ukuran kertas ini")
    return best[1], best[2]


def _order(k: int, cols: int, rows: int, order: str) -> int:
    """Cell index (row-major) of the k-th page on a side."""
    if order == "v":
        return (k % rows) * cols + k // rows
    if order == "h_rtl":
        return (k // cols) * cols + (cols - 1 - k % cols)
    return k


def booklet_sequence(pages: list) -> list[tuple]:
    """Saddle-stitch order: [(left, right) of side 0 (front of sheet 0), side 1 (its back), ...];
    padded with None to a multiple of four pages."""
    n4 = -(-len(pages) // 4) * 4
    seq = list(pages) + [None] * (n4 - len(pages))
    out = []
    for i in range(n4 // 4):
        out.append((seq[n4 - 1 - 2 * i], seq[2 * i]))
        out.append((seq[2 * i + 1], seq[n4 - 2 - 2 * i]))
    return out


def layout(sizes: list, opts: dict | None, geom) -> dict:
    """``sizes``: displayed size (w, h) in points of every page of the document (the page's
    /Rotate applied, as PDFium reports it). Returns {orientation, grid, pages, sides, sheets}."""
    o = normalize(opts)
    if not sizes:
        raise PrintError("Dokumen tidak punya halaman")
    pages = select_pages(len(sizes), o)
    sides: list[Side] = []
    if o["booklet"]:
        orient, grid = "landscape", (2, 1)
        g = geometry(geom, orient)
        x0, y0, x1, y1 = _content(g, o)
        half, gap = g.w / 2, o["gap_mm"] * MM / 2
        cells = [(x0, y0, half - gap, y1), (half + gap, y0, x1, y1)]
        for i, pair in enumerate(booklet_sequence(pages)):
            places = [_place(p, sizes[p] if p is not None else None, cell, o, g, False)
                      for p, cell in zip(pair, cells)]
            sides.append(Side(g.w, g.h, places, i // 2, bool(i % 2)))
    else:
        rep = Counter((round(sizes[i][0]), round(sizes[i][1])) for i in pages).most_common(1)[0][0]
        rep = next(sizes[i] for i in pages if (round(sizes[i][0]), round(sizes[i][1])) == rep)
        orient, grid = choose(rep, geom, o)
        g = geometry(geom, orient)
        cols, rows = grid
        n = o["nup"]
        cells = _cells(_content(g, o), cols, rows, o["gap_mm"] * MM)
        duplex = o["duplex"] != "none"
        for si in range(0, len(pages), n):
            chunk = pages[si:si + n]
            places = [_place(p, sizes[p], cells[_order(k, cols, rows, o["order"])], o, g, n == 1)
                      for k, p in enumerate(chunk)]
            i = len(sides)
            sides.append(Side(g.w, g.h, places, i // 2 if duplex else i, duplex and i % 2 == 1))
    sheets = (sides[-1].sheet + 1) if sides else 0
    return {"orientation": orient, "grid": list(grid), "pages": pages, "sides": sides, "sheets": sheets,
            "paper": [g.w, g.h], "margins": list(g.margins), "options": o}


def plan(n_sides: int, o: dict, driver_copies: bool, side_pass: str = "all") -> list[list]:
    """Print jobs, each a list of side indices (None = a blank side), for the copies the driver
    does not make itself. A collated copy never starts on the back of the previous one: with
    duplex and an odd number of sides every copy is its own job."""
    copies = 1 if driver_copies else o["copies"]
    sides = list(range(n_sides))
    if o["duplex"] == "manual":
        fronts, backs = sides[0::2], sides[1::2]
        if side_pass == "front":
            seq = fronts
            per = [[s] for s in seq]
        elif side_pass == "back":
            backs = backs + [None] * (len(fronts) - len(backs))
            per = [[s] for s in backs]
        else:
            raise PrintError("Cetak bolak-balik manual dikerjakan dalam dua tahap (depan, lalu belakang)")
        if o["collate"]:
            out = [s for _ in range(copies) for grp in per for s in grp]
        else:
            out = [s for grp in per for _ in range(copies) for s in grp]
        if side_pass == "back":
            if o["reverse_backs"]:
                # the last sheet comes back first: when it has no back a blank side feeds it through
                out = out[::-1]
            else:
                while out and out[-1] is None:        # sheets after the last back stay as they are
                    out.pop()
        return [out] if out else []
    if side_pass != "all":
        raise PrintError("Tahap cetak hanya dipakai untuk bolak-balik manual")
    duplex = o["duplex"] != "none" or o["booklet"]
    if not duplex:
        if o["collate"] or copies == 1:
            return [sides * copies]
        return [[s for s in sides for _ in range(copies)]]
    if o["collate"] or copies == 1:
        if n_sides % 2 == 0 or copies == 1:
            return [sides * copies]
        return [list(sides) for _ in range(copies)]
    sheets = [sides[i:i + 2] + [None] * (2 - len(sides[i:i + 2])) for i in range(0, n_sides, 2)]
    out = [s for sh in sheets for _ in range(copies) for s in sh]
    while out and out[-1] is None:
        out.pop()
    return [out]


# ============================================================================ Windows printing API
DM_ORIENTATION, DM_PAPERSIZE, DM_COPIES, DM_DEFAULTSOURCE = 0x1, 0x2, 0x100, 0x200
DM_PRINTQUALITY, DM_COLOR, DM_DUPLEX, DM_YRESOLUTION, DM_COLLATE = 0x400, 0x800, 0x1000, 0x2000, 0x8000
DM_MEDIATYPE = 0x2000000
DM_OUT_BUFFER, DM_IN_PROMPT, DM_IN_BUFFER = 2, 4, 8
DMORIENT_PORTRAIT, DMORIENT_LANDSCAPE = 1, 2
DMCOLOR_MONOCHROME, DMCOLOR_COLOR = 1, 2
DMDUP_SIMPLEX, DMDUP_VERTICAL, DMDUP_HORIZONTAL = 1, 2, 3       # vertical = long edge, horizontal = short
DC_BINS, DC_DUPLEX, DC_PAPERS, DC_PAPERSIZE, DC_BINNAMES = 6, 7, 2, 3, 12
DC_ENUMRESOLUTIONS, DC_PAPERNAMES, DC_ORIENTATION, DC_COPIES, DC_COLLATE = 13, 16, 17, 18, 22
DC_COLORDEVICE, DC_MEDIATYPENAMES, DC_MEDIATYPES = 32, 34, 35
HORZRES, VERTRES, LOGPIXELSX, LOGPIXELSY = 8, 10, 88, 90
PHYSICALWIDTH, PHYSICALHEIGHT, PHYSICALOFFSETX, PHYSICALOFFSETY = 110, 111, 112, 113
PRINTER_ENUM_LOCAL, PRINTER_ENUM_CONNECTIONS = 2, 4
PRINTER_ATTRIBUTE_WORK_OFFLINE = 0x400
ERROR_CANCELLED = 1223
STATUS_TEXT = {0x1: "dijeda", 0x2: "galat", 0x8: "kertas macet", 0x10: "kertas habis", 0x40: "masalah kertas",
               0x80: "offline", 0x400000: "pintu terbuka", 0x40000: "tinta/toner habis", 0x20000: "tinta/toner hampir habis",
               0x100000: "butuh perhatian", 0x1000: "tidak tersedia"}


class DEVMODEW(ctypes.Structure):
    _fields_ = [("dmDeviceName", W.WCHAR * 32), ("dmSpecVersion", W.WORD), ("dmDriverVersion", W.WORD),
                ("dmSize", W.WORD), ("dmDriverExtra", W.WORD), ("dmFields", W.DWORD),
                ("dmOrientation", ctypes.c_short), ("dmPaperSize", ctypes.c_short), ("dmPaperLength", ctypes.c_short),
                ("dmPaperWidth", ctypes.c_short), ("dmScale", ctypes.c_short), ("dmCopies", ctypes.c_short),
                ("dmDefaultSource", ctypes.c_short), ("dmPrintQuality", ctypes.c_short),
                ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short), ("dmYResolution", ctypes.c_short),
                ("dmTTOption", ctypes.c_short), ("dmCollate", ctypes.c_short), ("dmFormName", W.WCHAR * 32),
                ("dmLogPixels", W.WORD), ("dmBitsPerPel", W.DWORD), ("dmPelsWidth", W.DWORD),
                ("dmPelsHeight", W.DWORD), ("dmNup", W.DWORD), ("dmDisplayFrequency", W.DWORD),
                ("dmICMMethod", W.DWORD), ("dmICMIntent", W.DWORD), ("dmMediaType", W.DWORD),
                ("dmDitherType", W.DWORD), ("dmReserved1", W.DWORD), ("dmReserved2", W.DWORD),
                ("dmPanningWidth", W.DWORD), ("dmPanningHeight", W.DWORD)]


class PRINTER_INFO_2(ctypes.Structure):
    _fields_ = [("pServerName", W.LPWSTR), ("pPrinterName", W.LPWSTR), ("pShareName", W.LPWSTR),
                ("pPortName", W.LPWSTR), ("pDriverName", W.LPWSTR), ("pComment", W.LPWSTR),
                ("pLocation", W.LPWSTR), ("pDevMode", ctypes.c_void_p), ("pSepFile", W.LPWSTR),
                ("pPrintProcessor", W.LPWSTR), ("pDatatype", W.LPWSTR), ("pParameters", W.LPWSTR),
                ("pSecurityDescriptor", ctypes.c_void_p), ("Attributes", W.DWORD), ("Priority", W.DWORD),
                ("DefaultPriority", W.DWORD), ("StartTime", W.DWORD), ("UntilTime", W.DWORD),
                ("Status", W.DWORD), ("cJobs", W.DWORD), ("AveragePPM", W.DWORD)]


class PRINTER_INFO_4(ctypes.Structure):
    _fields_ = [("pPrinterName", W.LPWSTR), ("pServerName", W.LPWSTR), ("Attributes", W.DWORD)]


class DOCINFOW(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_int), ("lpszDocName", W.LPCWSTR), ("lpszOutput", W.LPCWSTR),
                ("lpszDatatype", W.LPCWSTR), ("fwType", W.DWORD)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", W.DWORD), ("biWidth", W.LONG), ("biHeight", W.LONG), ("biPlanes", W.WORD),
                ("biBitCount", W.WORD), ("biCompression", W.DWORD), ("biSizeImage", W.DWORD),
                ("biXPelsPerMeter", W.LONG), ("biYPelsPerMeter", W.LONG), ("biClrUsed", W.DWORD),
                ("biClrImportant", W.DWORD)]


class BITMAPINFO256(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", W.DWORD * 256)]


_api = None


def _win():
    """winspool / gdi32 with argument types (64-bit handles must not be truncated)."""
    global _api
    if _api is not None:
        return _api
    if os.name != "nt":
        raise PrintError("Mencetak hanya tersedia di Windows")
    ws = ctypes.WinDLL("winspool.drv", use_last_error=True)
    gdi = ctypes.WinDLL("gdi32", use_last_error=True)
    P, H, I = ctypes.c_void_p, W.HANDLE, ctypes.c_int
    sig = {
        (ws, "EnumPrintersW"): ([W.DWORD, W.LPWSTR, W.DWORD, P, W.DWORD, ctypes.POINTER(W.DWORD), ctypes.POINTER(W.DWORD)], W.BOOL),
        (ws, "GetDefaultPrinterW"): ([W.LPWSTR, ctypes.POINTER(W.DWORD)], W.BOOL),
        (ws, "OpenPrinterW"): ([W.LPWSTR, ctypes.POINTER(H), P], W.BOOL),
        (ws, "ClosePrinter"): ([H], W.BOOL),
        (ws, "GetPrinterW"): ([H, W.DWORD, P, W.DWORD, ctypes.POINTER(W.DWORD)], W.BOOL),
        (ws, "DocumentPropertiesW"): ([W.HWND, H, W.LPWSTR, P, P, W.DWORD], W.LONG),
        (ws, "DeviceCapabilitiesW"): ([W.LPCWSTR, W.LPCWSTR, W.WORD, P, P], I),
        (gdi, "CreateDCW"): ([W.LPCWSTR, W.LPCWSTR, W.LPCWSTR, P], W.HDC),
        (gdi, "CreateICW"): ([W.LPCWSTR, W.LPCWSTR, W.LPCWSTR, P], W.HDC),
        (gdi, "DeleteDC"): ([W.HDC], W.BOOL),
        (gdi, "GetDeviceCaps"): ([W.HDC, I], I),
        (gdi, "StartDocW"): ([W.HDC, ctypes.POINTER(DOCINFOW)], I),
        (gdi, "StartPage"): ([W.HDC], I),
        (gdi, "EndPage"): ([W.HDC], I),
        (gdi, "EndDoc"): ([W.HDC], I),
        (gdi, "AbortDoc"): ([W.HDC], I),
        (gdi, "SetStretchBltMode"): ([W.HDC, I], I),
        (gdi, "StretchDIBits"): ([W.HDC, I, I, I, I, I, I, I, I, P, P, W.UINT, W.DWORD], I),
        (gdi, "CreatePen"): ([I, I, W.COLORREF], W.HGDIOBJ),
        (gdi, "SelectObject"): ([W.HDC, W.HGDIOBJ], W.HGDIOBJ),
        (gdi, "GetStockObject"): ([I], W.HGDIOBJ),
        (gdi, "DeleteObject"): ([W.HGDIOBJ], W.BOOL),
        (gdi, "Rectangle"): ([W.HDC, I, I, I, I], W.BOOL),
    }
    for (lib, name), (args, res) in sig.items():
        f = getattr(lib, name)
        f.argtypes, f.restype = args, res
    _api = (ws, gdi)
    return _api


def _err(what: str) -> PrintError:
    code = ctypes.get_last_error()
    msg = ctypes.FormatError(code).strip() if code else "tidak diketahui"
    e = PrintError(f"{what}: {msg} (kode {code})")
    e.code = code
    return e


def guard(printer: str) -> None:
    """Refuse every printer but PDFM_PRINT_ONLY when that is set (tests, demonstrations)."""
    only = os.environ.get("PDFM_PRINT_ONLY")
    if only is not None and printer != only:
        raise PrintError(f"Pencetakan dibatasi ke '{only}' (PDFM_PRINT_ONLY); '{printer}' ditolak")


def default_printer() -> str:
    ws, _ = _win()
    n = W.DWORD(0)
    ws.GetDefaultPrinterW(None, ctypes.byref(n))
    if not n.value:
        return ""
    buf = ctypes.create_unicode_buffer(n.value)
    return buf.value if ws.GetDefaultPrinterW(buf, ctypes.byref(n)) else ""


def list_printers() -> list[str]:
    ws, _ = _win()
    flags = PRINTER_ENUM_LOCAL | PRINTER_ENUM_CONNECTIONS
    need, count = W.DWORD(0), W.DWORD(0)
    ws.EnumPrintersW(flags, None, 4, None, 0, ctypes.byref(need), ctypes.byref(count))
    if not need.value:
        return []
    buf = ctypes.create_string_buffer(need.value)
    if not ws.EnumPrintersW(flags, None, 4, buf, need, ctypes.byref(need), ctypes.byref(count)):
        raise _err("Daftar printer tidak bisa dibaca")
    arr = ctypes.cast(buf, ctypes.POINTER(PRINTER_INFO_4 * count.value)).contents
    return [p.pPrinterName for p in arr if p.pPrinterName]


class _Printer:
    def __init__(self, name: str):
        ws, _ = _win()
        self.name = name
        self.h = W.HANDLE()
        if not ws.OpenPrinterW(name, ctypes.byref(self.h), None):
            raise _err(f"Printer '{name}' tidak bisa dibuka")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        _win()[0].ClosePrinter(self.h)

    def info2(self) -> dict:
        ws, _ = _win()
        need = W.DWORD(0)
        ws.GetPrinterW(self.h, 2, None, 0, ctypes.byref(need))
        buf = ctypes.create_string_buffer(max(need.value, ctypes.sizeof(PRINTER_INFO_2)))
        if not ws.GetPrinterW(self.h, 2, buf, need, ctypes.byref(need)):
            raise _err("Status printer tidak bisa dibaca")
        p = PRINTER_INFO_2.from_buffer(buf)
        return {"port": p.pPortName or "", "driver": p.pDriverName or "", "status": int(p.Status),
                "attributes": int(p.Attributes), "jobs": int(p.cJobs), "location": p.pLocation or "",
                "comment": p.pComment or ""}

    def devmode(self, base: bytes | None = None, **fields) -> ctypes.Array:
        """The driver's DEVMODE (default, or ``base``) with ``fields`` set and merged by the driver."""
        ws, _ = _win()
        size = ws.DocumentPropertiesW(None, self.h, self.name, None, None, 0)
        if size <= 0:
            raise _err("Pengaturan printer tidak bisa dibaca")
        buf = ctypes.create_string_buffer(size)
        if ws.DocumentPropertiesW(None, self.h, self.name, buf, None, DM_OUT_BUFFER) < 0:
            raise _err("Pengaturan printer tidak bisa dibaca")
        if base and len(base) == size:
            ctypes.memmove(buf, base, size)
        dm = DEVMODEW.from_buffer(buf)
        for k, (flag, v) in fields.items():
            setattr(dm, k, v)
            dm.dmFields |= flag
        if fields and ws.DocumentPropertiesW(None, self.h, self.name, buf, buf, DM_IN_BUFFER | DM_OUT_BUFFER) < 0:
            raise _err("Pengaturan printer ditolak driver")
        return buf


def _caps(name: str, port: str, cap: int, item: int = 0, ctype=None, devmode=None) -> list:
    ws, _ = _win()
    n = ws.DeviceCapabilitiesW(name, port, cap, None, devmode)
    if not item:
        return [n]
    if n <= 0:
        return []
    buf = ctypes.create_string_buffer(n * item)
    n = ws.DeviceCapabilitiesW(name, port, cap, buf, devmode)
    if n <= 0:
        return []
    raw = buf.raw
    if ctype == "str":
        chars = item // 2
        return [raw[i * item:(i + 1) * item].decode("utf-16-le").split("\0", 1)[0] for i in range(n)]
    arr = (ctype * (n * (item // ctypes.sizeof(ctype)))).from_buffer_copy(raw[:n * item])
    return list(arr)


def dc_geometry(hdc) -> dict:
    _, gdi = _win()
    c = lambda i: gdi.GetDeviceCaps(hdc, i)  # noqa: E731
    dx, dy = c(LOGPIXELSX), c(LOGPIXELSY)
    pw, ph, ox, oy, hr, vr = c(PHYSICALWIDTH), c(PHYSICALHEIGHT), c(PHYSICALOFFSETX), c(PHYSICALOFFSETY), c(HORZRES), c(VERTRES)
    if not (dx and dy and pw and ph):
        raise PrintError("Driver printer tidak melaporkan ukuran kertas")
    k = lambda v, d: v * 72.0 / d  # noqa: E731
    return {"w": k(pw, dx), "h": k(ph, dy),
            "margins": (k(ox, dx), k(oy, dy), k(max(0, pw - ox - hr), dx), k(max(0, ph - oy - vr), dy)),
            "dpi": [dx, dy], "offset": [ox, oy], "printable": [hr, vr]}


def _orient_fields(o: dict, orientation: str, copies: int = 1, collate: bool = False, duplex: str = "none") -> dict:
    f = {"dmOrientation": (DM_ORIENTATION, DMORIENT_LANDSCAPE if orientation == "landscape" else DMORIENT_PORTRAIT),
         "dmColor": (DM_COLOR, DMCOLOR_MONOCHROME if o["gray"] else DMCOLOR_COLOR),
         "dmCopies": (DM_COPIES, copies), "dmCollate": (DM_COLLATE, 1 if collate else 0)}
    if o["paper"]:
        f["dmPaperSize"] = (DM_PAPERSIZE, o["paper"])
    if o["bin"]:
        f["dmDefaultSource"] = (DM_DEFAULTSOURCE, o["bin"])
    if o["media"]:
        f["dmMediaType"] = (DM_MEDIATYPE, o["media"])
    f["dmDuplex"] = (DM_DUPLEX, {"long": DMDUP_VERTICAL, "short": DMDUP_HORIZONTAL}.get(duplex, DMDUP_SIMPLEX))
    return f


def to_file_port(port: str) -> bool:
    return port.upper().rstrip() in ("PORTPROMPT:", "FILE:") or port.lower().endswith((".pdf", ".xps", ".prn"))


def printer_info(printer: str, paper: int = 0) -> dict:
    """Capabilities of one printer and the geometry of ``paper`` (0 = its default) in both
    orientations, as the driver reports it."""
    guard_list = os.environ.get("PDFM_PRINT_ONLY")
    _, gdi = _win()
    with _Printer(printer) as pr:
        i2 = pr.info2()
        port = i2["port"]
        dm = pr.devmode()
        d = DEVMODEW.from_buffer(dm)
        defaults = {"paper": int(d.dmPaperSize), "orientation": "landscape" if d.dmOrientation == DMORIENT_LANDSCAPE else "portrait",
                    "color": d.dmColor != DMCOLOR_MONOCHROME, "duplex": int(d.dmDuplex), "bin": int(d.dmDefaultSource),
                    "media": int(d.dmMediaType), "copies": int(d.dmCopies) or 1}
        ids = _caps(printer, port, DC_PAPERS, 2, W.WORD)
        names = _caps(printer, port, DC_PAPERNAMES, 128, "str")
        sizes = _caps(printer, port, DC_PAPERSIZE, 8, W.LONG)
        papers = []
        for k, pid in enumerate(ids):
            if k < len(names) and 2 * k + 1 < len(sizes):
                papers.append({"id": int(pid), "name": names[k], "w_mm": sizes[2 * k] / 10, "h_mm": sizes[2 * k + 1] / 10})
        bins = [{"id": int(b), "name": n} for b, n in zip(_caps(printer, port, DC_BINS, 2, W.WORD),
                                                          _caps(printer, port, DC_BINNAMES, 48, "str"))]
        media = [{"id": int(m), "name": n} for m, n in zip(_caps(printer, port, DC_MEDIATYPES, 4, W.DWORD),
                                                           _caps(printer, port, DC_MEDIATYPENAMES, 128, "str"))]
        res = _caps(printer, port, DC_ENUMRESOLUTIONS, 8, W.LONG)
        resolutions = sorted({(res[i], res[i + 1]) for i in range(0, len(res) - 1, 2)})
        pid = int(paper) or defaults["paper"]
        geom = {}
        for orient in ("portrait", "landscape"):
            fields = {"dmOrientation": (DM_ORIENTATION, DMORIENT_LANDSCAPE if orient == "landscape" else DMORIENT_PORTRAIT)}
            if pid:
                fields["dmPaperSize"] = (DM_PAPERSIZE, pid)
            ic = gdi.CreateICW("WINSPOOL", printer, None, pr.devmode(**fields))
            if not ic:
                raise _err("Ukuran kertas tidak bisa dibaca dari driver")
            try:
                geom[orient] = dc_geometry(ic)
            finally:
                gdi.DeleteDC(ic)
    status = [t for bit, t in STATUS_TEXT.items() if i2["status"] & bit]
    if i2["attributes"] & PRINTER_ATTRIBUTE_WORK_OFFLINE and "offline" not in status:
        status.append("offline")
    return {"name": printer, "port": port, "driver": i2["driver"], "to_file": to_file_port(port),
            "state": status, "jobs": i2["jobs"], "papers": papers, "bins": bins, "media": media,
            "duplex": _caps(printer, port, DC_DUPLEX)[0] == 1, "color": _caps(printer, port, DC_COLORDEVICE)[0] == 1,
            "copies": max(1, _caps(printer, port, DC_COPIES)[0]), "collate": _caps(printer, port, DC_COLLATE)[0] == 1,
            "resolutions": [list(r) for r in resolutions], "defaults": defaults, "paper": pid,
            "geometry": geom, "allowed": guard_list is None or guard_list == printer}


# ============================================================================== rendering
def open_document(src, password: str | None = None):
    """pypdfium2 document with its form environment (field values are printed)."""
    import pypdfium2 as pdfium
    from .pdfinfo import PasswordRequired
    try:
        pdf = pdfium.PdfDocument(str(src), password=password or None)
    except pdfium.PdfiumError as e:
        if "password" in str(e).lower():
            raise PasswordRequired("PDF ini terkunci password") from None
        raise
    try:
        pdf.init_forms()
    except Exception:          # noqa: BLE001 - a broken AcroForm must not block printing
        pass
    return pdf


def can_print(pdf) -> bool:
    import pypdfium2.raw as pr
    return bool(int(pr.FPDF_GetDocPermissions(pdf)) & 0x4)


def render_band(pdf, page, sx: int, sy: int, w: int, h: int, fw: int, fh: int, rot: int, annots: bool):
    """Pixels [sx, sx+w) x [sy, sy+h) of the page drawn at fw x fh pixels (rot applied), in print
    mode: annotations according to their print flag, form fields with their values.
    Returns (array h x stride bytes, BGR, rows padded to 4 bytes as a DIB needs them)."""
    import numpy as np
    import pypdfium2.raw as pr
    bmp = pr.FPDFBitmap_CreateEx(w, h, pr.FPDFBitmap_BGR, None, 0)
    if not bmp:
        raise MemoryError("bitmap")
    try:
        pr.FPDFBitmap_FillRect(bmp, 0, 0, w, h, 0xFFFFFFFF)
        flags = pr.FPDF_PRINTING | (pr.FPDF_ANNOT if annots else 0)
        pr.FPDF_RenderPageBitmap(bmp, page.raw, -sx, -sy, fw, fh, rot % 4, flags)
        if pdf.formenv:
            pr.FPDF_FFLDraw(pdf.formenv, bmp, page.raw, -sx, -sy, fw, fh, rot % 4, flags)
        stride = pr.FPDFBitmap_GetStride(bmp)
        ptr = ctypes.cast(pr.FPDFBitmap_GetBuffer(bmp), ctypes.POINTER(ctypes.c_uint8))
        arr = np.ctypeslib.as_array(ptr, shape=(h, stride)).copy()
    finally:
        pr.FPDFBitmap_Destroy(bmp)
    return arr


def _bmi(w: int, h: int, gray: bool) -> BITMAPINFO256:
    bmi = BITMAPINFO256()
    hd = bmi.bmiHeader
    hd.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    hd.biWidth, hd.biHeight, hd.biPlanes = w, -h, 1            # negative: rows top-down
    hd.biBitCount = 8 if gray else 24
    if gray:
        hd.biClrUsed = 256
        for i in range(256):
            bmi.bmiColors[i] = i | (i << 8) | (i << 16)
    return bmi


def _intersect(*rects):
    x0 = max(r[0] for r in rects)
    y0 = max(r[1] for r in rects)
    x1 = min(r[2] for r in rects)
    y1 = min(r[3] for r in rects)
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def turned(p: Place, sw: float, sh: float) -> Place:
    """The placement turned 180 degrees on a sw x sh sheet."""
    c = p.clip
    return Place(p.page, sw - p.x - p.w, sh - p.y - p.h, p.w, p.h, (p.rot + 2) % 4,
                 (sw - c[2], sh - c[3], sw - c[0], sh - c[1]))


SUB_ROWS = 64                    # rows per piece sent to the printer


def _send(hdc, arr, w: int, gray: bool, X, Y) -> int:
    """Sends a rendered band in pieces of SUB_ROWS rows, each cut to its non-white part: white is
    the paper, so nothing is lost, and a piece without colour goes as 8-bit grey (a third of the
    bytes). The printed pixels are exactly the rendered ones. X, Y: band pixel -> device pixel.
    Returns the pixels sent."""
    import numpy as np
    _, gdi = _win()
    h = arr.shape[0]
    img = arr[:, :w * 3].reshape(h, w, 3)
    sent = 0
    for r0 in range(0, h, SUB_ROWS):
        sub = img[r0:r0 + SUB_ROWS]
        ink = (sub != 255).any(axis=2)
        cols = np.flatnonzero(ink.any(axis=0))
        if not cols.size:
            continue
        rows = np.flatnonzero(ink.any(axis=1))
        a0, a1, b0, b1 = int(rows[0]), int(rows[-1]) + 1, int(cols[0]), int(cols[-1]) + 1
        piece = sub[a0:a1, b0:b1]
        pw, ph = b1 - b0, a1 - a0
        mono = gray or bool((piece[..., 0] == piece[..., 1]).all() and (piece[..., 1] == piece[..., 2]).all())
        if mono:
            if gray:
                p16 = piece.astype(np.uint16)
                g = ((p16[..., 0] * 29 + p16[..., 1] * 150 + p16[..., 2] * 77 + 128) >> 8).astype(np.uint8)
            else:
                g = piece[..., 0]
            dib = np.full((ph, (pw + 3) & ~3), 255, np.uint8)
            dib[:, :pw] = g
        else:
            dib = np.full((ph, (pw * 3 + 3) & ~3), 255, np.uint8)
            dib[:, :pw * 3] = piece.reshape(ph, pw * 3)
        bmi = _bmi(pw, ph, mono)
        x0, y0 = X(b0), Y(r0 + a0)
        n = gdi.StretchDIBits(hdc, x0, y0, X(b1) - x0, Y(r0 + a1) - y0, 0, 0, pw, ph,
                              dib.ctypes.data_as(ctypes.c_void_p), ctypes.byref(bmi), 0, 0x00CC0020)
        if n == 0:
            raise _err("Driver printer menolak gambar halaman")
        sent += pw * ph
    return sent


def render_factor(device_dpi: int, wanted: int) -> int:
    """Printer pixels per rendered pixel: the whole number that renders at the wanted resolution
    or finer (600 dpi printer, 300 wanted -> 2; 720 -> 2, i.e. 360 dpi; 300 -> 1)."""
    return max(1, int(device_dpi) // max(1, int(wanted)))


def _draw_side(hdc, g: dict, side: Side, pdf, o: dict, cancel, turn: bool = False) -> int:
    """Draws one side on the printer page; returns the pixels sent."""
    _, gdi = _win()
    (dx, dy), (ox, oy), (hr, vr) = g["dpi"], g["offset"], g["printable"]
    fx, fy = render_factor(dx, o["dpi"]), render_factor(dy, o["dpi"])
    printable = (ox * 72 / dx, oy * 72 / dy, (ox + hr) * 72 / dx, (oy + vr) * 72 / dy)
    sent = 0
    frames = []
    for p in side.places:
        if p.page is None:
            continue
        if turn:
            p = turned(p, side.w, side.h)
        # every rendered pixel becomes exactly fx x fy printer pixels: no piece is resampled
        fw, fh = max(1, round(p.w * dx / fx / 72)), max(1, round(p.h * dy / fy / 72))
        kx, ky = fw / p.w, fh / p.h
        X0, Y0 = round(p.x * dx / 72) - ox, round(p.y * dy / 72) - oy
        X = lambda px, X0=X0: X0 + px * fx  # noqa: E731
        Y = lambda py, Y0=Y0: Y0 + py * fy  # noqa: E731
        frames.append((X(0), Y(0), X(fw), Y(fh)))
        vis = _intersect((p.x, p.y, p.x + p.w, p.y + p.h), p.clip, printable)
        if vis is None:
            continue
        rx0, rx1 = max(0, math.floor((vis[0] - p.x) * kx)), min(fw, math.ceil((vis[2] - p.x) * kx))
        ry0, ry1 = max(0, math.floor((vis[1] - p.y) * ky)), min(fh, math.ceil((vis[3] - p.y) * ky))
        if rx1 <= rx0 or ry1 <= ry0:
            continue
        w = rx1 - rx0
        band = max(16, BAND_PIXELS // w)
        page = pdf[p.page]
        try:
            for y0 in range(ry0, ry1, band):
                if cancel is not None and cancel.is_set():
                    from .engines import Cancelled
                    raise Cancelled("dibatalkan")
                h = min(ry1, y0 + band) - y0
                arr = render_band(pdf, page, rx0, y0, w, h, fw, fh, p.rot, o["annots"])
                sent += _send(hdc, arr, w, o["gray"], lambda c, X=X, rx0=rx0: X(rx0 + c),
                              lambda r, Y=Y, y0=y0: Y(y0 + r))
                del arr
        finally:
            page.close()
    if o["border"] and frames:
        pen = gdi.CreatePen(6, max(1, round(0.5 * dx / 72)), 0)        # PS_INSIDEFRAME: inside the page edge
        old_pen = gdi.SelectObject(hdc, pen)
        old_brush = gdi.SelectObject(hdc, gdi.GetStockObject(5))      # NULL_BRUSH
        for x0, y0, x1, y1 in frames:
            gdi.Rectangle(hdc, x0, y0, x1, y1)
        gdi.SelectObject(hdc, old_brush)
        gdi.SelectObject(hdc, old_pen)
        gdi.DeleteObject(pen)
    return sent


def _geometries(pr: _Printer, o: dict) -> dict:
    _, gdi = _win()
    out = {}
    for orient in ("portrait", "landscape"):
        ic = gdi.CreateICW("WINSPOOL", pr.name, None, pr.devmode(**_orient_fields(o, orient)))
        if not ic:
            raise _err("Ukuran kertas tidak bisa dibaca dari driver")
        try:
            out[orient] = dc_geometry(ic)
        finally:
            gdi.DeleteDC(ic)
    return out


def _wait_output(path: Path, expect_pages: int, timeout: float, cancel) -> int:
    """A print-to-file driver writes the file after the job left the spooler: wait until it is a
    complete PDF (size stable, opens, page count read). Returns its page count (-1 not a PDF)."""
    import pikepdf
    t_end = time.monotonic() + timeout
    last = -1
    while time.monotonic() < t_end:
        if cancel is not None and cancel.is_set():
            break
        try:
            size = path.stat().st_size
        except OSError:
            size = -1
        if size > 0 and size == last:
            if path.read_bytes()[:5] != b"%PDF-":
                return -1
            try:
                with pikepdf.open(path) as out:
                    return len(out.pages)
            except Exception:          # noqa: BLE001 - still being written
                pass
        last = size
        time.sleep(0.4)
    raise PrintError(f"File hasil belum selesai ditulis setelah {timeout:.0f} detik: {path}")


def _noop(*_a, **_k):
    pass


def print_pdf(src, printer: str, options: dict | None = None, password: str | None = None, output: str | None = None,
              side_pass: str = "all", allow_restricted: bool = False, progress=_noop, cancel=None) -> dict:
    """Prints ``src`` on ``printer`` with ``options`` (see DEFAULTS). ``output``: the file a print-
    to-file printer (Microsoft Print to PDF...) writes. ``side_pass`` front/back: the two passes of
    manual duplex."""
    from .engines import Cancelled
    t0 = time.perf_counter()
    guard(printer)
    o = normalize(options)
    _, gdi = _win()
    src = Path(src)
    out_path = Path(output) if output else None
    if out_path is not None:
        from .safeio import same_file
        if out_path.suffix.lower() != ".pdf" and printer.lower().find("pdf") >= 0:
            out_path = out_path.with_suffix(".pdf")
        if out_path.exists() and same_file(out_path, src):
            raise PrintError("File hasil tidak boleh menimpa file aslinya")
    progress(0.02, "Menyiapkan printer")
    pdf = open_document(src, password)
    try:
        if not can_print(pdf) and not allow_restricted:
            raise PrintError("Pemilik dokumen tidak mengizinkan PDF ini dicetak.")
        sizes = [tuple(pdf.get_page_size(i)) for i in range(len(pdf))]
        with _Printer(printer) as pr:
            i2 = pr.info2()
            to_file = to_file_port(i2["port"])
            if to_file and out_path is None:
                raise PrintError("Printer ini menyimpan ke file: pilih lokasi file hasil dulu")
            if to_file and o["duplex"] == "manual":
                raise PrintError("Bolak-balik manual hanya untuk printer kertas")
            # a file has no sides to turn: it holds front, back, front... in order
            hw_duplex = o["duplex"] in ("long", "short") and not to_file
            if hw_duplex and _caps(printer, i2["port"], DC_DUPLEX)[0] != 1:
                raise PrintError("Printer ini tidak bisa mencetak bolak-balik sendiri; pilih bolak-balik manual")
            driver_copies = False
            if o["copies"] > 1 and not to_file and o["duplex"] != "manual":
                max_copies = max(1, _caps(printer, i2["port"], DC_COPIES)[0])
                collate_ok = _caps(printer, i2["port"], DC_COLLATE)[0] == 1
                driver_copies = max_copies >= o["copies"] and (collate_ok or not o["collate"])
            orient = layout(sizes, o, _geometries(pr, o))["orientation"]
            dm = pr.devmode(**_orient_fields(o, orient, o["copies"] if driver_copies else 1,
                                             o["collate"], o["duplex"] if hw_duplex else "none"))
        hdc = gdi.CreateDCW("WINSPOOL", printer, None, dm)
        if not hdc:
            raise _err(f"Printer '{printer}' tidak bisa disiapkan")
        try:
            g = dc_geometry(hdc)
            lay = layout(sizes, dict(o, orientation=orient), {orient: g})
            sides = lay["sides"]
            jobs = plan(len(sides), o, driver_copies, side_pass)
            if to_file and len(jobs) > 1:
                jobs = [[s for j in jobs for s in j]]          # one file, every copy in it
            total = sum(len(j) for j in jobs)
            if not total:
                raise PrintError("Tidak ada sisi yang perlu dicetak pada tahap ini")
            gdi.SetStretchBltMode(hdc, 3)                      # COLORONCOLOR: whole pixels, no blending
            done, pixels = 0, 0
            name = (src.name if len(jobs) == 1 else None)
            for ji, job in enumerate(jobs):
                di = DOCINFOW(ctypes.sizeof(DOCINFOW), name or f"{src.name} ({ji + 1}/{len(jobs)})",
                              str(out_path) if out_path else None, None, 0)
                if gdi.StartDocW(hdc, ctypes.byref(di)) <= 0:
                    e = _err("Pekerjaan cetak tidak bisa dimulai")
                    if getattr(e, "code", 0) == ERROR_CANCELLED:
                        raise Cancelled("dibatalkan")
                    raise e
                try:
                    for si in job:
                        if cancel is not None and cancel.is_set():
                            raise Cancelled("dibatalkan")
                        if gdi.StartPage(hdc) <= 0:
                            raise _err("Halaman cetak tidak bisa dimulai")
                        if si is not None:
                            side = sides[si]
                            turn = o["duplex"] == "manual" and o["rotate_backs"] and side_pass == "back"
                            pixels += _draw_side(hdc, g, side, pdf, o, cancel, turn)
                        if gdi.EndPage(hdc) <= 0:
                            raise _err("Halaman cetak ditolak printer")
                        done += 1
                        progress(0.05 + 0.85 * done / total, f"Mengirim sisi {done} dari {total} ke printer")
                    if gdi.EndDoc(hdc) <= 0:
                        raise _err("Pekerjaan cetak gagal diselesaikan")
                except BaseException:
                    gdi.AbortDoc(hdc)
                    raise
        finally:
            gdi.DeleteDC(hdc)
    finally:
        pdf.close()
    report = {"operation": "print_pdf", "status": "ok", "inputs": [str(src)], "printer": printer,
              "side_pass": side_pass, "sides_sent": total, "sheets": lay["sheets"], "pages": len(lay["pages"]),
              "orientation": orient, "grid": lay["grid"], "jobs": len(jobs),
              "copies": o["copies"], "copies_by": "driver" if driver_copies else "aplikasi",
              "dpi": round(g["dpi"][0] / render_factor(g["dpi"][0], o["dpi"])), "device_dpi": g["dpi"], "paper_pt": [round(g["w"], 2), round(g["h"], 2)],
              "megapixels": round(pixels / 1e6, 1), "outputs": [], "gates": [], "warnings": []}
    if o["duplex"] == "manual" and side_pass == "front":
        backs = len(plan(len(sides), o, driver_copies, "back")[0]) if len(sides) > 1 else 0
        report["backs_pending"] = backs
    if out_path is not None:
        progress(0.92, "Menunggu file hasil ditulis")
        got = _wait_output(out_path, total, 180, cancel)
        from .verify import Gate
        ok = got == total
        report["gates"].append(Gate("C1 file hasil", ok, f"{got} halaman di file hasil, {total} sisi dikirim").to_json())
        report["outputs"] = [str(out_path)]
        report["output"] = str(out_path)
        report["size_out"] = out_path.stat().st_size
        if not ok:
            raise PrintError(f"File hasil berisi {got} halaman, seharusnya {total}")
    else:
        report["warnings"].append("Terkirim ke antrean printer. Hasil fisik tergantung printer (kertas, tinta, kondisi online).")
    report["duration_s"] = round(time.perf_counter() - t0, 2)
    return report


def compose_side(pdf, side: Side, scale: float, o: dict, margins=(0, 0, 0, 0), shade: bool = False):
    """The side as a PIL image, ``scale`` pixels per point, drawn with the printer's code path
    (render_band); nothing outside the printable area (``margins``), which ``shade`` greys."""
    import numpy as np
    from PIL import Image, ImageDraw
    W_, H_ = max(1, round(side.w * scale)), max(1, round(side.h * scale))
    canvas = Image.new("RGB", (W_, H_), "white")
    l, t, r, b = margins
    printable = (l, t, side.w - r, side.h - b)
    frames = []
    for p in side.places:
        if p.page is None:
            continue
        fw, fh = max(1, round(p.w * scale)), max(1, round(p.h * scale))
        X0, Y0 = round(p.x * scale), round(p.y * scale)
        frames.append((X0, Y0, X0 + fw, Y0 + fh))
        vis = _intersect((p.x, p.y, p.x + p.w, p.y + p.h), p.clip, printable, (0, 0, side.w, side.h))
        if vis is None:
            continue
        rx0, rx1 = max(0, math.floor((vis[0] - p.x) * scale)), min(fw, math.ceil((vis[2] - p.x) * scale))
        ry0, ry1 = max(0, math.floor((vis[1] - p.y) * scale)), min(fh, math.ceil((vis[3] - p.y) * scale))
        if rx1 <= rx0 or ry1 <= ry0:
            continue
        page = pdf[p.page]
        try:
            arr = render_band(pdf, page, rx0, ry0, rx1 - rx0, ry1 - ry0, fw, fh, p.rot, o["annots"])
        finally:
            page.close()
        w = rx1 - rx0
        rgb = arr[:, :w * 3].reshape(arr.shape[0], w, 3)[..., ::-1]
        canvas.paste(Image.fromarray(np.ascontiguousarray(rgb)), (X0 + rx0, Y0 + ry0))
    d = ImageDraw.Draw(canvas)
    if o["border"]:
        lw = max(1, round(0.5 * scale))
        for x0, y0, x1, y1 in frames:
            d.rectangle((x0, y0, x1 - 1, y1 - 1), outline=(0, 0, 0), width=lw)
    if shade and any(margins):
        px = [round(v * scale) for v in printable]
        grey = (226, 226, 226)
        for box in ((0, 0, W_, px[1]), (0, px[3], W_, H_), (0, px[1], px[0], px[3]), (px[2], px[1], W_, px[3])):
            if box[2] > box[0] and box[3] > box[1]:
                d.rectangle((box[0], box[1], box[2] - 1, box[3] - 1), fill=grey)
    if o["gray"]:
        g = np.asarray(canvas, dtype=np.uint16)
        lum = ((g[..., 2] * 29 + g[..., 1] * 150 + g[..., 0] * 77 + 128) >> 8).astype(np.uint8)
        canvas = Image.fromarray(lum).convert("RGB")
    return canvas


# ============================================================================ save the layout as PDF
def _form_matrix(box: tuple, turns: int, s: float, X0: float, Y0: float) -> list[float]:
    """[a b c d e f] that draws the page box turned ``turns`` quarter turns clockwise, scaled by
    ``s``, with its lower-left corner at (X0, Y0) of the sheet (PDF space, y up)."""
    bx0, by0, bx1, by1 = box
    bw, bh = bx1 - bx0, by1 - by0
    t = turns % 4
    if t == 0:
        return [s, 0, 0, s, X0 - s * bx0, Y0 - s * by0]
    if t == 1:
        return [0, -s, s, 0, X0 - s * by0, Y0 + s * (bw + bx0)]
    if t == 2:
        return [-s, 0, 0, -s, X0 + s * (bw + bx0), Y0 + s * (bh + by0)]
    return [0, s, -s, 0, X0 + s * (bh + by0), Y0 - s * bx0]


def _fmt(v: float) -> str:
    return f"{v:.5f}".rstrip("0").rstrip(".") or "0"


def impose_pdf(src, options: dict | None = None, paper: str = "A4", paper_mm: list | None = None,
               password: str | None = None, allow_restricted: bool = False, out_dir=None,
               progress=_noop, cancel=None) -> dict:
    """The print layout (pages per sheet, booklet, scaling, page choice) as a new PDF. Pages stay
    vectors (Form XObjects): text stays sharp and searchable. Annotations that print are flattened
    into the page first (form fields always, comments when options.annots), as a printer shows them.
    Copies and duplex are printer matters and do not apply here."""
    import numpy as np
    import pikepdf
    from . import safeio, verify
    from .edit import page_box, page_rotation
    from .engines import Cancelled
    t0 = time.perf_counter()
    src = Path(src)
    o = normalize(options)
    geom = paper_geometry(tuple(paper_mm) if paper_mm else paper, 0.0)
    doc = open_document(src, password)
    try:
        if not can_print(doc) and not allow_restricted:
            raise PrintError("Pemilik dokumen tidak mengizinkan PDF ini dicetak.")
        sizes = [tuple(doc.get_page_size(i)) for i in range(len(doc))]
        lay = layout(sizes, o, geom)
    finally:
        doc.close()
    sides = lay["sides"]
    o_file = dict(o, gray=False)              # a PDF keeps its colours; grey is a printer setting
    progress(0.05, "Menyiapkan halaman")
    with pikepdf.open(src, password=password or "") as pdf, pikepdf.new() as out:
        # what a printer shows: printable annotations become page content
        for page in pdf.pages:
            annots = page.obj.get("/Annots")
            if annots is not None and not o["annots"]:
                keep = [a for a in annots if a.get("/Subtype") == pikepdf.Name.Widget]
                page.obj.Annots = pdf.make_indirect(pikepdf.Array(keep))
        if "/AcroForm" in pdf.Root:
            try:
                pdf.generate_appearance_streams()
            except Exception:              # noqa: BLE001 - fields keep the appearance they have
                pass
        pdf.flatten_annotations(mode="print")
        forms: dict[int, tuple] = {}
        for k, side in enumerate(sides):
            if cancel is not None and cancel.is_set():
                raise Cancelled("dibatalkan")
            body, xobjs = [], {}
            for p in side.places:
                if p.page is None:
                    continue
                if p.page not in forms:
                    pg = pdf.pages[p.page]
                    fx = pg.as_form_xobject(handle_transformations=False)
                    box = page_box(pg.obj)
                    fx.BBox = pikepdf.Array(list(box))
                    if "/Matrix" in fx:
                        del fx["/Matrix"]
                    forms[p.page] = (out.copy_foreign(fx), box, page_rotation(pg.obj) // 90)
                fx, box, prot = forms[p.page]
                name = f"/P{len(xobjs)}"
                xobjs[name] = fx
                turns = prot + p.rot
                bw, bh = box[2] - box[0], box[3] - box[1]
                disp_w = bh if turns % 2 else bw
                s = p.w / disp_w
                X0, Y0 = p.x, side.h - p.y - p.h
                cx0, cy0, cx1, cy1 = p.clip
                m = _form_matrix(box, turns, s, X0, Y0)
                body.append(f"q {_fmt(cx0)} {_fmt(side.h - cy1)} {_fmt(cx1 - cx0)} {_fmt(cy1 - cy0)} re W n "
                            f"{' '.join(_fmt(v) for v in m)} cm {name} Do Q")
                if o["border"]:
                    lw = 0.5
                    body.append(f"q 0 G {lw} w {_fmt(X0 + lw / 2)} {_fmt(Y0 + lw / 2)} {_fmt(p.w - lw)} "
                                f"{_fmt(p.h - lw)} re S Q")
            page = out.add_blank_page(page_size=(side.w, side.h))
            page.obj.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(xobjs))
            page.obj.Contents = out.make_stream("\n".join(body).encode("ascii"))
            progress(0.05 + 0.45 * (k + 1) / len(sides), f"Lembar {k + 1} dari {len(sides)} disusun")
        suffix = " (buklet)" if o["booklet"] else (f" ({o['nup']} per lembar)" if o["nup"] > 1 else " (tata letak cetak)")
        final = safeio.next_free(safeio.candidate_path(src, suffix, out_dir))
        tmp = safeio.temp_sibling(final)
        enc = pikepdf.Encryption(user=password, owner=password, R=6) if password else None
        try:
            out.save(tmp, object_stream_mode=pikepdf.ObjectStreamMode.generate, compress_streams=True, encryption=enc or False)
        except Exception:
            safeio.discard(tmp)
            raise
    try:
        progress(0.55, "Memverifikasi hasil")
        gates = [verify.gate_structure(tmp, password)]
        gates.append(_gate_impose(src, tmp, password, lay, o_file, cancel))
        failed = [g for g in gates if not g.passed]
        if failed:
            raise PrintError("Hasil gagal verifikasi: " + "; ".join(f"{g.name}: {g.detail}" for g in failed))
        published = safeio.publish(tmp, final)
    except BaseException:
        safeio.discard(tmp)
        raise
    warnings = []
    if password:
        warnings.append("File hasil dikunci dengan password yang sama dengan file asli.")
    ignored = [t for k, t in (("gray", "hitam putih"), ("copies", "jumlah salinan"), ("duplex", "bolak-balik"))
               if (o[k] if k != "duplex" else o[k] != "none" and not o["booklet"]) and (k != "copies" or o[k] > 1)]
    if ignored:
        warnings.append(f"Pengaturan {', '.join(ignored)} hanya berlaku saat mencetak ke printer, tidak untuk file PDF ini.")
    return {"operation": "impose_pdf", "status": "ok", "inputs": [str(src)], "outputs": [str(published)],
            "output": str(published), "size_out": published.stat().st_size, "sides": len(sides),
            "sheets": lay["sheets"], "pages": len(lay["pages"]), "orientation": lay["orientation"],
            "grid": lay["grid"], "paper_pt": [round(v, 2) for v in lay["paper"]],
            "gates": [g.to_json() for g in gates], "warnings": warnings,
            "duration_s": round(time.perf_counter() - t0, 2)}


IMPOSE_DPI = 100           # gate resolution; with a 9 x 9 blur, threshold 0.5 % (calibration: DECISIONS D15)
IMPOSE_BLUR = 9
IMPOSE_MAX_PCT = 0.5


def _gate_impose(src: Path, out: Path, password, lay: dict, o: dict, cancel):
    """C2 tampilan: every sheet of the new PDF, rendered, against the same sheet composed from the
    original pages with the printer's code path (compose_side). A wrong page, turn or scale shows
    as large areas of different pixels; anti-aliasing only as thin edges, which the blur removes.
    Calibrated on 7 layouts: correct ones at most 0.001 %, a page turned 180 degrees at least
    1.86 %."""
    import numpy as np
    import cv2
    from .verify import Gate, _PDFIUM_LOCK
    sides = lay["sides"]
    worst = (0.0, -1)
    with _PDFIUM_LOCK:
        a = open_document(src, password)
        b = open_document(out, password)
        try:
            if len(b) != len(sides):
                return Gate("C2 tampilan", False, f"{len(b)} halaman, seharusnya {len(sides)}")
            for k, side in enumerate(sides):
                if cancel is not None and cancel.is_set():
                    from .engines import Cancelled
                    raise Cancelled("dibatalkan")
                w, h = b.get_page_size(k)
                if abs(w - side.w) > 0.5 or abs(h - side.h) > 0.5:
                    return Gate("C2 tampilan", False, f"Lembar {k + 1}: ukuran {w:.1f} x {h:.1f} pt, seharusnya "
                                f"{side.w:.1f} x {side.h:.1f}")
                exp = np.asarray(compose_side(a, side, IMPOSE_DPI / 72, o).convert("L"), dtype=np.float32)
                pg = b[k]
                got = np.asarray(render_page(b, pg, exp.shape[1], exp.shape[0]), dtype=np.float32)
                pg.close()
                d = np.abs(cv2.blur(exp, (IMPOSE_BLUR, IMPOSE_BLUR)) - cv2.blur(got, (IMPOSE_BLUR, IMPOSE_BLUR)))
                bad = float((d > 40).mean() * 100)
                if bad > worst[0]:
                    worst = (bad, k)
        finally:
            a.close()
            b.close()
    ok = worst[0] <= IMPOSE_MAX_PCT
    where = f" (terbesar di lembar {worst[1] + 1})" if worst[1] >= 0 else ""
    return Gate("C2 tampilan", ok, f"{len(sides)} lembar sesuai pratinjau cetak; selisih area "
                f"{worst[0]:.2f}%{where}", {"worst_pct": round(worst[0], 3)})


def render_page(pdf, page, w: int, h: int):
    """Whole page as 8-bit grey at w x h pixels (print mode, no annotations: they are flattened)."""
    import numpy as np
    arr = render_band(pdf, page, 0, 0, w, h, w, h, 0, False)
    bgr = arr[:, :w * 3].reshape(h, w, 3).astype(np.uint16)
    return ((bgr[..., 0] * 29 + bgr[..., 1] * 150 + bgr[..., 2] * 77 + 128) >> 8).astype(np.uint8)
