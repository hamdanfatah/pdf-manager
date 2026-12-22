"""Reader back end: one persistent render process per open document.

Why a separate process: PDFium is native code and a malformed file can crash it. The GUI only
talks to the render process through a pipe, so a crash costs one page request (the process is
restarted and the document re-opened) and never the window. The process sits in a Job Object with
a memory cap, like every other worker.

Why it stays alive: opening a document, parsing its cross-reference table and loading fonts is
done once; afterwards a page at 1200 px takes ~20 ms to render and ~18 ms to encode
(bench: docs/DECISIONS.md D14).

Image format: JPEG quality 92 without chroma subsampling. Measured on a text page at 1200 px:
PSNR 44.2 dB, SSIM 0.9975 against the lossless render, 18 ms to encode; PNG took 69 ms and was
larger (730 vs 632 KB), lossless WebP 104 ms. Scans: 15 ms vs 108-276 ms.

Protocol (UTF-8 JSON lines):
  parent -> render : {"id": 7, "op": "render", ...}
  render -> parent : {"id": 7, "ok": true, "result": {...}} | {"id": 7, "ok": false, "error": {...}}
All coordinates sent to the page are fractions (0..1) of the displayed page, so the GUI can lay
them over the page at any zoom without asking again.
"""
from __future__ import annotations

import base64
import ctypes
import io
import json
import math
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

IN_MEMORY_MAX = 256 * 1024 * 1024     # smaller files are read into memory: the file stays free to move/rename
MAX_PIXELS = 16_000_000               # one rendered page at most (an A4 page at 2000 px is 5.7 MP)
MAX_WIDTH = 4000
DEVICE = 10000                        # virtual device size for coordinate conversion (0.01 % precision)


# =============================================================================== render process
class _Doc:
    def __init__(self, path: str, password: str | None):
        import pypdfium2 as pdfium
        self.path = path
        size = os.path.getsize(path)
        src = Path(path).read_bytes() if size <= IN_MEMORY_MAX else path
        self.pdf = pdfium.PdfDocument(src, password=password or None)
        try:
            self.pdf.init_forms()        # form fields are drawn with their current values
        except Exception:                # noqa: BLE001 - a broken AcroForm must not block reading
            pass
        self.n = len(self.pdf)
        self._page: tuple[int, object, object] | None = None   # (index, page, textpage) last used

    def page(self, i: int):
        if not 0 <= i < self.n:
            raise ValueError(f"Halaman {i + 1} tidak ada (dokumen {self.n} halaman)")
        if self._page and self._page[0] == i:
            return self._page[1]
        self._drop()
        pg = self.pdf[i]
        self._page = (i, pg, None)
        return pg

    def textpage(self, i: int):
        pg = self.page(i)
        if self._page[2] is None:
            self._page = (i, pg, pg.get_textpage())
        return self._page[2]

    def _drop(self):
        if self._page:
            _, pg, tp = self._page
            if tp is not None:
                tp.close()
            pg.close()
            self._page = None

    def close(self):
        self._drop()
        self.pdf.close()


def _info(doc: _Doc) -> dict:
    import pypdfium2.raw as pr
    pdf = doc.pdf
    sizes = []
    for i in range(doc.n):
        w, h = pdf.get_page_size(i)                  # already turned by the page's /Rotate
        sizes.append([round(w, 2), round(h, 2)])
    labels = None
    try:
        if pdf.get_page_label(0) or (doc.n > 1 and pdf.get_page_label(1)):
            labels = [pdf.get_page_label(i) or str(i + 1) for i in range(doc.n)]
    except Exception:                                # noqa: BLE001
        labels = None
    outline = []
    try:
        for item in pdf.get_toc(max_depth=16):
            dest = item.get_dest()
            idx = dest.get_index() if dest else None
            count = int(item.get_count() or 0)          # negative: the entry is shown collapsed
            outline.append({"t": item.get_title() or "", "l": int(item.level),
                            "p": int(idx) if idx is not None else -1, "k": abs(count), "c": count < 0})
            if len(outline) >= 5000:
                break
    except Exception:                                # noqa: BLE001 - a broken outline is just not shown
        outline = []
    perms = int(pr.FPDF_GetDocPermissions(pdf)) & 0xFFFFFFFF
    meta = {}
    try:
        meta = {k: v for k, v in pdf.get_metadata_dict(skip_empty=True).items() if k in ("Title", "Author", "Subject")}
    except Exception:                                # noqa: BLE001
        pass
    st = os.stat(doc.path)
    return {"pages": doc.n, "sizes": sizes, "labels": labels, "outline": outline, "meta": meta,
            "can_print": bool(perms & 0x4), "can_copy": bool(perms & 0x10), "can_modify": bool(perms & 0x8), "form": pdf.get_formtype() != 0,
            "size": st.st_size, "mtime": st.st_mtime}


def _display(doc: _Doc, i: int, rot: int) -> tuple[float, float]:
    w, h = doc.pdf.get_page_size(i)
    return (w, h) if rot % 2 == 0 else (h, w)


def _mapper(page, rot: int, dw: float, dh: float):
    """page space (pt) -> fraction of the displayed page, for the view rotation rot (quarter turns)."""
    import pypdfium2.raw as pr
    sx, sy = DEVICE, max(1, round(DEVICE * dh / dw))
    dx, dy = ctypes.c_int(), ctypes.c_int()

    def m(x: float, y: float) -> tuple[float, float]:
        pr.FPDF_PageToDevice(page, 0, 0, sx, sy, rot % 4, x, y, dx, dy)
        return dx.value / sx, dy.value / sy
    return m


def _rect(m, l, b, r, t) -> list[float]:
    pts = [m(l, b), m(r, b), m(l, t), m(r, t)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [round(min(xs), 5), round(min(ys), 5), round(max(xs) - min(xs), 5), round(max(ys) - min(ys), 5)]


def op_render(doc: _Doc, page: int, width: int, rot: int = 0, quality: int = 92, thumb: bool = False) -> dict:
    pg = doc.page(page)
    dw, dh = _display(doc, page, rot)
    width = max(16, min(int(width), MAX_WIDTH))
    scale = width / dw
    scale = min(scale, math.sqrt(MAX_PIXELS / max(1.0, dw * dh)))
    pil = pg.render(scale=scale, rotation=(rot % 4) * 90, may_draw_forms=True).to_pil().convert("RGB")
    buf = io.BytesIO()
    if thumb:
        pil.save(buf, "JPEG", quality=75)
    else:
        pil.save(buf, "JPEG", quality=max(60, min(int(quality), 95)), subsampling=0)
    return {"page": page, "w": pil.width, "h": pil.height,
            "data": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")}


def op_text(doc: _Doc, page: int, rot: int = 0) -> dict:
    """Text runs for the selectable layer: [x, y, w, h, angle_deg, text, newline_after].

    (x, y) is the run's start at the top of its glyphs, w its length and h its height (fractions of the
    displayed page), angle the direction it reads on screen. The direction comes from the text matrix of
    the run's first character, so text drawn rotated on a rotated page (it reads upright) is handled."""
    import pypdfium2.raw as pr
    pg = doc.page(page)
    tp = doc.textpage(page)
    raw = tp.raw
    dw, dh = _display(doc, page, rot)
    m = _mapper(pg, rot, dw, dh)
    n = tp.count_rects()
    mat = pr.FS_MATRIX()
    runs = []
    prev_line = None
    for k in range(n):
        l, b, r, t = tp.get_rect(k)
        text = tp.get_text_bounded(l, b, r, t).replace("\r", "").replace("\n", " ")
        if not text.strip():
            continue
        dx, dy = 1.0, 0.0                                # page-space reading direction of the run
        ci = pr.FPDFText_GetCharIndexAtPos(raw, (l + r) / 2, (b + t) / 2, max(1.0, (r - l) / 2), max(1.0, (t - b) / 2))
        if ci >= 0 and pr.FPDFText_GetMatrix(raw, ci, mat):
            ln = math.hypot(mat.a, mat.b)
            if ln > 0:
                dx, dy = mat.a / ln, mat.b / ln
        ux, uy = -dy, dx                                 # glyph "up"
        corners = [(l, b), (r, b), (l, t), (r, t)]
        along = [cx * dx + cy * dy for cx, cy in corners]
        up = [cx * ux + cy * uy for cx, cy in corners]
        a0, a1, u0, u1 = min(along), max(along), min(up), max(up)
        # baseline start / end and top-left corner of the run, back in page coordinates
        pt = lambda a_, u_: (a_ * dx + u_ * ux, a_ * dy + u_ * uy)
        p0, p1, p2 = m(*pt(a0, u0)), m(*pt(a1, u0)), m(*pt(a0, u1))
        ang = math.degrees(math.atan2((p1[1] - p0[1]) * dh, (p1[0] - p0[0]) * dw))
        length = math.hypot((p1[0] - p0[0]) * dw, (p1[1] - p0[1]) * dh)
        height = math.hypot((p2[0] - p0[0]) * dw, (p2[1] - p0[1]) * dh)
        run = [round(p2[0], 5), round(p2[1], 5), round(length / dw, 5), round(height / dh, 5), round(ang, 1), text, 0]
        line = (round(dx, 2), round(dy, 2), u0, u1 - u0)
        if prev_line is not None and runs and (line[:2] != prev_line[:2] or abs(line[2] - prev_line[2]) > 0.5 * max(1.0, prev_line[3])):
            runs[-1][6] = 1                              # the next run is on another line: a line break when copying
        runs.append(run)
        prev_line = line
    return {"page": page, "runs": runs}


def op_text_at(doc: _Doc, page: int, x: float, y: float, rot: int = 0) -> dict:
    """The text segment under a point (fractions of the displayed page) with its font size, style and
    colour as PDFium reads them: what the editor needs to lay an editable copy over the original.

    A segment is the run of characters on the same baseline, in the same size, without a gap wider than
    1.5 em (a gap that wide is a column or table-cell boundary, not a space between words)."""
    import pypdfium2.raw as pr
    pg = doc.page(page)
    tp = doc.textpage(page)
    dw, dh = _display(doc, page, rot)
    m = _mapper(pg, rot, dw, dh)
    sx, sy = DEVICE, max(1, round(DEVICE * dh / dw))
    px, py = ctypes.c_double(), ctypes.c_double()
    pr.FPDF_DeviceToPage(pg, 0, 0, sx, sy, rot % 4, int(x * sx), int(y * sy), px, py)
    raw = tp.raw
    n = pr.FPDFText_CountChars(raw)
    idx = pr.FPDFText_GetCharIndexAtPos(raw, px.value, py.value, 3.0, 3.0)
    if idx < 0 or idx >= n:
        return {"page": page, "found": False}

    ox, oy = ctypes.c_double(), ctypes.c_double()
    box = pr.FS_RECTF()

    mat = pr.FS_MATRIX()

    def char(k):
        u = pr.FPDFText_GetUnicode(raw, k)
        pr.FPDFText_GetCharOrigin(raw, k, ox, oy)
        pr.FPDFText_GetLooseCharBox(raw, k, box)
        size = pr.FPDFText_GetFontSize(raw, k)          # the Tf size: text drawn as "1 Tf 18 0 0 18 Tm" says 1
        d = (1.0, 0.0)
        if pr.FPDFText_GetMatrix(raw, k, mat):          # text matrix x CTM: (a, b) runs along the baseline,
            size *= math.hypot(mat.c, mat.d)            # and its vertical scale makes the real size
            ln_ = math.hypot(mat.a, mat.b)
            if ln_ > 0:
                d = (mat.a / ln_, mat.b / ln_)
        return {"u": u, "size": size, "dir": d,
                "o": (ox.value, oy.value), "box": (box.left, box.bottom, box.right, box.top)}

    seed = char(idx)
    if seed["u"] in (10, 13) or seed["size"] <= 0:
        return {"page": page, "found": False}
    dx, dy = seed["dir"]
    size = seed["size"]

    def along(c):
        return (c["o"][0] - seed["o"][0]) * dx + (c["o"][1] - seed["o"][1]) * dy

    def same_line(c):
        if c["u"] in (10, 13) or c["size"] <= 0:
            return False
        perp = -(c["o"][0] - seed["o"][0]) * dy + (c["o"][1] - seed["o"][1]) * dx
        return abs(perp) < 0.3 * size and abs(c["size"] - size) <= 0.15 * size

    def extent(c):                          # the character box projected on the baseline direction
        xs = [c["box"][0], c["box"][2]]
        ys = [c["box"][1], c["box"][3]]
        proj = [(xx - seed["o"][0]) * dx + (yy - seed["o"][1]) * dy for xx in xs for yy in ys]
        return min(proj), max(proj)

    chars = {idx: seed}
    lo = hi = idx
    k = idx - 1
    while k >= 0 and idx - k < 4000:
        c = char(k)
        if not same_line(c) or extent(chars[lo])[0] - extent(c)[1] > 1.5 * size or along(c) > along(chars[lo]) + 0.1:
            break
        chars[k] = c
        lo = k
        k -= 1
    k = idx + 1
    while k < n and k - idx < 4000:
        c = char(k)
        if not same_line(c) or extent(c)[0] - extent(chars[hi])[1] > 1.5 * size or along(c) < along(chars[hi]) - 0.1:
            break
        chars[k] = c
        hi = k
        k += 1
    while hi > lo and chr(chars[hi]["u"]).isspace():
        hi -= 1
    while lo < hi and chr(chars[lo]["u"]).isspace():
        lo += 1
    text = tp.get_text_range(lo, hi - lo + 1).replace("\r", "").replace("\n", " ")
    ls = [chars[k]["box"] for k in range(lo, hi + 1) if not chr(chars[k]["u"]).isspace()] or [seed["box"]]
    rect = _rect(m, min(b[0] for b in ls), min(b[1] for b in ls), max(b[2] for b in ls), max(b[3] for b in ls))
    first = chars[lo]
    base = m(*first["o"])
    tip = m(first["o"][0] + dx * size, first["o"][1] + dy * size)
    disp_ang = math.degrees(math.atan2((tip[1] - base[1]) * dh, (tip[0] - base[0]) * dw))
    # font: name, descriptor flags (1 fixed pitch, 2 serif, 64 italic, 262144 force bold) and weight
    flags = ctypes.c_int(0)
    ln = pr.FPDFText_GetFontInfo(raw, idx, None, 0, ctypes.byref(flags))
    buf = ctypes.create_string_buffer(max(1, ln))
    pr.FPDFText_GetFontInfo(raw, idx, buf, ln, ctypes.byref(flags))
    name = buf.value.decode("latin-1", "replace")
    low = name.lower()
    weight = pr.FPDFText_GetFontWeight(raw, idx)
    if flags.value & 1 or any(s in low for s in ("courier", "mono", "consol")):
        family = "mono"
    elif flags.value & 2 or any(s in low for s in ("times", "serif", "roman", "georgia", "garamond", "cambria", "book")):
        family = "serif"
    else:
        family = "sans"
    if "sans" in low:
        family = "sans"
    bold = weight >= 600 or bool(flags.value & 262144) or any(s in low for s in ("bold", "black", "heavy", "semibold"))
    italic = bool(flags.value & 64) or "italic" in low or "oblique" in low
    r, g, b, a = (ctypes.c_uint() for _ in range(4))
    color = "#000000"
    if pr.FPDFText_GetFillColor(raw, idx, r, g, b, a):
        color = "#%02x%02x%02x" % (r.value & 255, g.value & 255, b.value & 255)
    # the size on the displayed page (a page-space size times the display scale, which is 1 for points)
    return {"page": page, "found": True, "text": text, "rect": rect, "base": [round(base[0], 5), round(base[1], 5)],
            "size": round(size, 2), "family": family, "bold": bold, "italic": italic, "color": color,
            "angle": round(disp_ang, 1), "font": name[:80]}


def op_links(doc: _Doc, page: int, rot: int = 0) -> dict:
    import pypdfium2.raw as pr
    pg = doc.page(page)
    dw, dh = _display(doc, page, rot)
    m = _mapper(pg, rot, dw, dh)
    out = []
    pos, link = ctypes.c_int(0), pr.FPDF_LINK()
    rect = pr.FS_RECTF()
    while pr.FPDFLink_Enumerate(pg, ctypes.byref(pos), ctypes.byref(link)) and len(out) < 2000:
        if not pr.FPDFLink_GetAnnotRect(link, ctypes.byref(rect)):
            continue
        item = {"r": _rect(m, rect.left, rect.bottom, rect.right, rect.top)}
        dest = pr.FPDFLink_GetDest(doc.pdf, link)
        action = pr.FPDFLink_GetAction(link)
        if not dest and action:
            kind = pr.FPDFAction_GetType(action)
            if kind == pr.PDFACTION_GOTO:
                dest = pr.FPDFAction_GetDest(doc.pdf, action)
            elif kind == pr.PDFACTION_URI:
                n = pr.FPDFAction_GetURIPath(doc.pdf, action, None, 0)
                if n > 0:
                    buf = ctypes.create_string_buffer(n)
                    pr.FPDFAction_GetURIPath(doc.pdf, action, buf, n)
                    item["uri"] = buf.value.decode("ascii", "replace")
            # launch / remote / JavaScript actions are never followed
        if dest:
            idx = pr.FPDFDest_GetDestPageIndex(doc.pdf, dest)
            if idx >= 0:
                item["page"] = int(idx)
        if "uri" in item or "page" in item:
            out.append(item)
    # plain-text web addresses that are not real links ("www.example.org" printed on the page)
    try:
        tp = doc.textpage(page)
        wl = pr.FPDFLink_LoadWebLinks(tp)
        if wl:
            try:
                for k in range(min(pr.FPDFLink_CountWebLinks(wl), 500)):
                    n = pr.FPDFLink_GetURL(wl, k, None, 0)
                    if n <= 1:
                        continue
                    buf = (ctypes.c_ushort * n)()
                    pr.FPDFLink_GetURL(wl, k, buf, n)
                    url = bytes(buf).decode("utf-16-le", "replace").rstrip("\x00")
                    l, t, r, b = ctypes.c_double(), ctypes.c_double(), ctypes.c_double(), ctypes.c_double()
                    for j in range(pr.FPDFLink_CountRects(wl, k)):
                        if pr.FPDFLink_GetRect(wl, k, j, l, t, r, b):
                            box = _rect(m, l.value, b.value, r.value, t.value)
                            if not any(_overlap(box, o["r"]) for o in out):   # already a real link there
                                out.append({"r": box, "uri": url, "text": 1})
            finally:
                pr.FPDFLink_CloseWebLinks(wl)
    except Exception:                                    # noqa: BLE001 - optional nicety
        pass
    return {"page": page, "links": out}


def _overlap(a: list, b: list) -> bool:
    ix = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    iy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return ix > 0 and iy > 0 and ix * iy >= 0.5 * min(a[2] * a[3], b[2] * b[3])


def op_search(doc: _Doc, query: str, start: int = 0, case: bool = False, word: bool = False,
              rot: int = 0, budget_ms: int = 250, limit: int = 2000) -> dict:
    """Search pages from ``start`` for at most ``budget_ms``; the GUI asks again from ``next``."""
    q = str(query or "")
    if not q.strip():
        return {"hits": [], "next": None}
    deadline = time.monotonic() + budget_ms / 1000
    hits = []
    i = max(0, int(start))
    while i < doc.n:
        pg = doc.page(i)
        tp = doc.textpage(i)
        dw, dh = _display(doc, i, rot)
        m = _mapper(pg, rot, dw, dh)
        searcher = tp.search(q, match_case=bool(case), match_whole_word=bool(word))
        try:
            while True:
                r = searcher.get_next()
                if not r:
                    break
                idx, cnt = r
                rects = [_rect(m, *tp.get_rect(k)) for k in range(tp.count_rects(idx, cnt))]
                before = tp.get_text_range(max(0, idx - 40), min(40, idx))
                after = tp.get_text_range(idx + cnt, 60)
                b = " ".join(before.split()) + (" " if before[-1:].isspace() else "")
                a = (" " if after[:1].isspace() else "") + " ".join(after.split())
                hits.append({"page": i, "rects": rects, "before": b,
                             "match": " ".join(tp.get_text_range(idx, cnt).split()), "after": a})
                if len(hits) >= limit:
                    return {"hits": hits, "next": i + 1 if i + 1 < doc.n else None, "truncated": True}
        finally:
            searcher.close()
        i += 1
        if time.monotonic() > deadline:
            break
    return {"hits": hits, "next": i if i < doc.n else None}


def op_page_text(doc: _Doc, page: int) -> dict:
    tp = doc.textpage(page)
    return {"page": page, "text": tp.get_text_range()}


def op_sheet(doc: _Doc, geometry: dict, options: dict | None = None, side: int = 0, width: int = 800,
             quality: int = 85) -> dict:
    """Print preview: one side of the print layout, drawn with the printer's own code path
    (printing.compose_side), the printer's unprintable edge shaded."""
    from . import printing
    o = printing.normalize(options)
    sizes = [tuple(doc.pdf.get_page_size(i)) for i in range(doc.n)]
    lay = printing.layout(sizes, o, geometry)
    sides = lay["sides"]
    k = max(0, min(int(side), len(sides) - 1))
    sd = sides[k]
    width = max(64, min(int(width), 2000))
    scale = min(width / sd.w, math.sqrt(MAX_PIXELS / max(1.0, sd.w * sd.h)))
    doc._drop()                                   # the cached page handle is not shared with the composer
    img = printing.compose_side(doc.pdf, sd, scale, o, tuple(lay["margins"]), shade=True)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=max(60, min(int(quality), 95)))
    return {"sides": len(sides), "sheets": lay["sheets"], "side": k, "sheet": sd.sheet, "back": sd.back,
            "pages": [p.page + 1 for p in sd.places if p.page is not None], "blank": sum(p.page is None for p in sd.places),
            "selected": len(lay["pages"]), "orientation": lay["orientation"], "grid": lay["grid"],
            "paper": [round(v, 2) for v in lay["paper"]], "margins": [round(v, 2) for v in lay["margins"]],
            "w": img.width, "h": img.height,
            "data": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")}


OPS = {"render": op_render, "text": op_text, "text_at": op_text_at, "links": op_links, "search": op_search,
       "page_text": op_page_text, "sheet": op_sheet}


def serve() -> int:
    """Render process main loop (stdin/stdout JSON lines)."""
    proto = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8", newline="\n")
    sys.stdout = sys.stderr                             # a library print can never corrupt the protocol

    def send(obj: dict) -> None:
        proto.write(json.dumps(obj, ensure_ascii=True) + "\n")
        proto.flush()

    doc: _Doc | None = None
    for raw in sys.stdin.buffer:
        try:
            req = json.loads(raw.decode("utf-8"))
        except ValueError:
            continue
        rid, op = req.pop("id", None), req.pop("op", "")
        try:
            if op == "open":
                if doc is not None:
                    doc.close()
                doc = _Doc(req["path"], req.get("password"))
                result = _info(doc)
            elif op == "close":
                if doc is not None:
                    doc.close()
                send({"id": rid, "ok": True, "result": {}})
                return 0
            elif op in OPS:
                if doc is None:
                    raise RuntimeError("Belum ada dokumen yang dibuka")
                result = OPS[op](doc, **req)
            else:
                raise ValueError(f"Perintah render tidak dikenal: {op}")
            send({"id": rid, "ok": True, "result": result})
        except Exception as e:                           # noqa: BLE001 - every failure is answered
            send({"id": rid, "ok": False, "error": _classify(e)})
    return 0


def _classify(e: Exception) -> dict:
    name = type(e).__name__
    msg = str(e)
    low = msg.lower()
    if "password" in low or "incorrect password" in low:
        return {"code": "password", "message": "Dokumen ini terkunci password (atau password salah)."}
    if name in ("PrintError", "OpError"):              # a choice the user can correct (page range...)
        return {"code": "user", "message": msg}
    if isinstance(e, FileNotFoundError):
        return {"code": "missing", "message": "File tidak ditemukan. Mungkin sudah dipindah atau dihapus."}
    if isinstance(e, PermissionError):
        return {"code": "access", "message": "File tidak bisa dibaca (dipakai program lain atau tidak ada izin)."}
    if "data format" in low or "file format" in low or "not a pdf" in low or "pdfiumerror" in name.lower():
        return {"code": "corrupt", "message": f"File bukan PDF atau rusak: {msg}"}
    return {"code": "internal", "message": f"{name}: {msg}"}


# =============================================================================== GUI side
class RenderError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _command() -> list[str]:
    from . import engines
    root = str(Path(__file__).resolve().parent.parent)
    exe = engines.python_module_cmd("pdfm")[0]
    code = f"import sys; sys.path.insert(0, {root!r}); from pdfm.render import serve; sys.exit(serve())"
    return [exe, "-I", "-X", "utf8", "-c", code]


class _Process:
    CREATE_NO_WINDOW = 0x08000000

    def __init__(self, memory_cap_mb: int):
        from . import winjob
        self.proc = subprocess.Popen(_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, creationflags=self.CREATE_NO_WINDOW)
        self.job = None
        try:
            self.job = winjob.Job(memory_cap_mb)
            self.job.assign(self.proc)
        except OSError:
            self.job = None
        self.lock = threading.Lock()
        self.pending: dict[int, list] = {}           # id -> [Event, answer]
        self.seq = 0
        threading.Thread(target=self._read, daemon=True, name="render-reader").start()

    def _read(self):
        for raw in self.proc.stdout:
            try:
                ans = json.loads(raw.decode("utf-8"))
            except ValueError:
                continue
            slot = self.pending.pop(ans.get("id"), None)
            if slot:
                slot[1] = ans
                slot[0].set()
        for slot in list(self.pending.values()):     # the process died: wake every waiter
            slot[0].set()
        self.pending.clear()

    def alive(self) -> bool:
        return self.proc.poll() is None

    def request(self, op: str, params: dict, timeout: float) -> dict:
        ev = threading.Event()
        slot = [ev, None]
        with self.lock:
            self.seq += 1
            rid = self.seq
            self.pending[rid] = slot
            try:
                self.proc.stdin.write((json.dumps({"id": rid, "op": op, **params}, ensure_ascii=True) + "\n").encode())
                self.proc.stdin.flush()
            except OSError:
                self.pending.pop(rid, None)
                raise RenderError("crash", "Mesin render berhenti")
        if not ev.wait(timeout):
            self.pending.pop(rid, None)
            self.kill()                              # stuck on a pathological page: start fresh next time
            raise RenderError("timeout", f"Halaman terlalu berat untuk dirender dalam {timeout:.0f} detik")
        ans = slot[1]
        if ans is None:
            raise RenderError("crash", "Mesin render berhenti saat memproses permintaan ini")
        if not ans.get("ok"):
            err = ans.get("error") or {}
            raise RenderError(err.get("code", "internal"), err.get("message", "Gagal"))
        return ans["result"]

    def kill(self):
        try:
            if self.job is not None:
                self.job.terminate()
            elif self.alive():
                self.proc.kill()
        except OSError:
            pass

    def close(self):
        try:
            if self.alive():
                self.request("close", {}, 5)
        except RenderError:
            pass
        self.kill()
        if self.job is not None:
            self.job.close()


class Reader:
    """All documents open in the reader. Thread-safe: pywebview calls the bridge from many threads."""
    MAX_OPEN = 4
    MAX_RESTARTS = 3

    def __init__(self, memory_cap_mb: int | None = None):
        from . import winjob
        self.cap = memory_cap_mb or min(4096, winjob.worker_memory_cap_mb())
        self.docs: dict[str, dict] = {}
        self.lock = threading.Lock()

    def open(self, path: str, password: str | None = None) -> dict:
        path = str(Path(path))
        if not Path(path).is_file():
            raise RenderError("missing", "File tidak ditemukan. Mungkin sudah dipindah atau dihapus.")
        proc = _Process(self.cap)
        try:
            info = proc.request("open", {"path": path, "password": password}, 120)
        except RenderError:
            proc.close()
            raise
        doc_id = uuid.uuid4().hex[:12]
        with self.lock:
            self.docs[doc_id] = {"proc": proc, "path": path, "password": password, "used": time.monotonic(),
                                 "restarts": 0, "info": info}
            while len(self.docs) > self.MAX_OPEN:                 # least recently used goes first
                old = min(self.docs, key=lambda k: self.docs[k]["used"])
                self.docs.pop(old)["proc"].close()
        return {"doc": doc_id, **info}

    def call(self, doc_id: str, op: str, params: dict | None = None, timeout: float = 60) -> dict:
        if op not in OPS:
            raise RenderError("internal", f"Perintah tidak dikenal: {op}")
        with self.lock:
            d = self.docs.get(doc_id)
            if d is None:
                raise RenderError("closed", "Dokumen sudah ditutup")
            d["used"] = time.monotonic()
            proc = d["proc"]
            if not proc.alive():
                proc = self._restart(d)
        try:
            return proc.request(op, dict(params or {}), timeout)
        except RenderError as e:
            if e.code not in ("crash", "timeout"):
                raise
            with self.lock:
                if self.docs.get(doc_id) is not d:
                    raise
                if not d["proc"].alive():
                    self._restart(d)                 # the next request gets a fresh process
            raise

    def _restart(self, d: dict) -> _Process:
        if d["restarts"] >= self.MAX_RESTARTS:
            raise RenderError("crash", "Dokumen ini berulang kali membuat mesin render berhenti. "
                                       "Coba 'Perbaiki PDF' lalu buka hasilnya.")
        d["restarts"] += 1
        d["proc"].close()
        proc = _Process(self.cap)
        proc.request("open", {"path": d["path"], "password": d["password"]}, 120)
        d["proc"] = proc
        return proc

    def close(self, doc_id: str) -> bool:
        with self.lock:
            d = self.docs.pop(doc_id, None)
        if d:
            d["proc"].close()
        return bool(d)

    def shutdown(self) -> None:
        with self.lock:
            docs, self.docs = list(self.docs.values()), {}
        for d in docs:
            d["proc"].close()
