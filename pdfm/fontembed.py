"""Embedded fonts without Ghostscript: stamps, and substitutes for fonts a PDF only names.

PDF/A requires every font to be embedded. Two sources of non-embedded fonts exist:
  1. our own stamps (watermark, page numbers, Bates) - now always embedded;
  2. documents that only *name* a standard font (Helvetica, Times, Courier, Arial,
     Times New Roman, Courier New) and leave it to the viewer.

Both use Liberation fonts (SIL OFL 1.1, bundled unmodified in ``fonts/``). They are
metric-compatible with Arial/Helvetica, Times New Roman/Times and Courier New/Courier,
so every glyph keeps its width and no line of text moves. Only the glyphs needed are
embedded (OFL FAQ 1.12 allows subsets in documents).

Every embedded font is a *symbolic* TrueType subset whose single (3,0) cmap maps the
document's own byte codes straight to glyphs, plus a ToUnicode map. That keeps the
original encoding exactly (StandardEncoding, WinAnsi, MacRoman, Differences) without
rewriting content streams, and is valid for PDF/A-1, -2 and -3.
"""
from __future__ import annotations

import hashlib
import io
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import pikepdf
from fontTools import agl, subset
from fontTools.encodings.StandardEncoding import StandardEncoding
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._c_m_a_p import cmap_format_4
from pikepdf import Name

FONT_DIR = Path(__file__).with_name("fonts")
FAMILY_FILE = {"sans": "LiberationSans", "serif": "LiberationSerif", "mono": "LiberationMono"}
SIMPLE = {"/Type1", "/MMType1", "/TrueType"}

# Names a viewer may meet, normalised (lower case, no spaces/dashes/commas). Order matters:
# "timesnewroman" before "times". Variants that are NOT metric-compatible are excluded.
FAMILY_PREFIX = [("helvetica", "sans"), ("arial", "sans"), ("liberationsans", "sans"), ("arimo", "sans"),
                 ("timesnewroman", "serif"), ("times", "serif"), ("liberationserif", "serif"), ("tinos", "serif"),
                 ("couriernew", "mono"), ("courier", "mono"), ("liberationmono", "mono"), ("cousine", "mono")]
NOT_COMPATIBLE = ("narrow", "condensed", "compressed", "black", "light", "thin", "medium", "semibold", "demi",
                  "rounded", "unicode", "symbol", "dingbat")


def _style(bold: bool, italic: bool) -> str:
    return {(False, False): "Regular", (True, False): "Bold", (False, True): "Italic",
            (True, True): "BoldItalic"}[(bold, italic)]


@lru_cache(maxsize=12)
def _font_bytes(family: str, bold: bool, italic: bool) -> bytes:
    return (FONT_DIR / f"{FAMILY_FILE[family]}-{_style(bold, italic)}.ttf").read_bytes()


@lru_cache(maxsize=12)
def _metrics(family: str, bold: bool, italic: bool) -> tuple[dict, int]:
    """unicode -> advance width (font units), unitsPerEm."""
    f = TTFont(io.BytesIO(_font_bytes(family, bold, italic)), lazy=True)
    hmtx = f["hmtx"].metrics
    return {u: hmtx[g][0] for u, g in f.getBestCmap().items()}, f["head"].unitsPerEm


def winansi_char(ch: str) -> str:
    """The character a stamp really shows: anything outside Windows-1252 becomes '?'."""
    try:
        ch.encode("cp1252")
        return ch
    except UnicodeEncodeError:
        return "?"


def text_width(text: str, size: float, family: str = "sans", bold: bool = False, italic: bool = False) -> float:
    widths, upm = _metrics(family, bold, italic)
    fallback = widths.get(ord("?"), upm // 2)
    return sum(widths.get(ord(winansi_char(c)), fallback) for c in text) * size / upm


# --------------------------------------------------------------------------
# Building one embedded font
# --------------------------------------------------------------------------
def _tag(data: bytes) -> str:
    d = hashlib.sha256(data).digest()
    return "".join(chr(ord("A") + b % 26) for b in d[:6])


def _to_unicode_cmap(code_uni: dict[int, str]) -> bytes:
    lines = ["/CIDInit /ProcSet findresource begin", "12 dict begin", "begincmap",
             "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
             "/CMapName /Adobe-Identity-UCS def", "/CMapType 2 def",
             "1 begincodespacerange", "<00> <FF>", "endcodespacerange"]
    items = sorted(code_uni.items())
    for i in range(0, len(items), 100):
        chunk = items[i:i + 100]
        lines.append(f"{len(chunk)} beginbfchar")
        lines += [f"<{c:02X}> <{s.encode('utf-16-be').hex().upper()}>" for c, s in chunk]
        lines.append("endbfchar")
    lines += ["endcmap", "CMapName currentdict /CMap defineresource pop", "end", "end"]
    return "\n".join(lines).encode("ascii")


@dataclass
class Built:
    font: pikepdf.Object
    glyphs: int
    bytes: int
    missing: list = field(default_factory=list)


def build_font(pdf: pikepdf.Pdf, family: str, bold: bool, italic: bool, code_uni: dict[int, str],
               widths: dict[int, float] | None = None, to_unicode: pikepdf.Object | None = None) -> Built:
    """Embed a subset of a Liberation font as a symbolic TrueType font for single-byte ``code_uni``.

    ``widths`` (PDF units, 1/1000 em) are kept exactly when given: the subset's advance widths are
    set to them so font dictionary and font program agree, as PDF/A requires.
    """
    full_w, upm = _metrics(family, bold, italic)
    usable = {c: s for c, s in code_uni.items() if len(s) == 1 and ord(s) in full_w}
    missing = sorted(c for c in code_uni if c not in usable)
    f = TTFont(io.BytesIO(_font_bytes(family, bold, italic)))
    opts = subset.Options()
    opts.layout_features = []            # positions come from the PDF, not from GSUB/GPOS/kern
    opts.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]   # keep copyright and licence records
    opts.hinting = False
    opts.notdef_outline = True
    opts.glyph_names = False
    opts.drop_tables += ["kern", "GDEF", "GSUB", "GPOS", "DSIG", "FFTM"]
    sub = subset.Subsetter(opts)
    sub.populate(unicodes={ord(s) for s in usable.values()})
    sub.subset(f)
    best = f.getBestCmap()
    gmap = {c: best[ord(s)] for c, s in usable.items() if ord(s) in best}
    hmtx = f["hmtx"].metrics
    pdf_w: dict[int, int] = {}
    for c, g in gmap.items():
        if widths and c in widths:
            w = float(widths[c])
            hmtx[g] = (int(round(w * upm / 1000)), hmtx[g][1])
            pdf_w[c] = int(round(w))
        else:
            pdf_w[c] = int(round(hmtx[g][0] * 1000 / upm))
    table = cmap_format_4(4)
    table.platformID, table.platEncID, table.language = 3, 0, 0
    table.cmap = {0xF000 + c: g for c, g in gmap.items()}
    f["cmap"].tables = [table]
    buf = io.BytesIO()
    f.save(buf)
    data = buf.getvalue()

    head, hhea, post = f["head"], f["hhea"], f["post"]
    os2 = f["OS/2"]
    k = 1000 / upm
    ps_name = f["name"].getDebugName(6) or f"{FAMILY_FILE[family]}-{_style(bold, italic)}"
    base = Name("/" + _tag(data) + "+" + ps_name)
    flags = 4 | (1 if family == "mono" else 0) | (2 if family == "serif" else 0) | (64 if italic else 0)
    stream = pikepdf.Stream(pdf, data)
    stream.Length1 = len(data)
    desc = pdf.make_indirect(pikepdf.Dictionary(
        Type=Name.FontDescriptor, FontName=base, Flags=flags,
        FontBBox=[int(head.xMin * k), int(head.yMin * k), int(head.xMax * k), int(head.yMax * k)],
        ItalicAngle=float(post.italicAngle), Ascent=int(hhea.ascent * k), Descent=int(hhea.descent * k),
        CapHeight=int(getattr(os2, "sCapHeight", hhea.ascent) * k), StemV=140 if bold else 80,
        FontFile2=pdf.make_indirect(stream)))
    first, last = (min(pdf_w), max(pdf_w)) if pdf_w else (32, 32)
    font = pikepdf.Dictionary(
        Type=Name.Font, Subtype=Name.TrueType, BaseFont=base, FirstChar=first, LastChar=last,
        Widths=[pdf_w.get(c, 0) for c in range(first, last + 1)], FontDescriptor=desc,
        ToUnicode=to_unicode if to_unicode is not None else pdf.make_indirect(
            pikepdf.Stream(pdf, _to_unicode_cmap({c: usable[c] for c in gmap}))))
    return Built(pdf.make_indirect(font), len(gmap), len(data), missing)


def stamp_font(pdf: pikepdf.Pdf, texts: list[str], family: str = "sans") -> Built:
    """One embedded font for all stamp texts of an operation (codes = Windows-1252 bytes)."""
    chars = {winansi_char(c) for t in texts for c in t} | {"?"}
    code_uni = {c.encode("cp1252")[0]: c for c in chars}
    return build_font(pdf, family, False, False, code_uni)


# --------------------------------------------------------------------------
# Substituting fonts a document only names
# --------------------------------------------------------------------------
def classify(basefont: str, descriptor) -> tuple[str, bool, bool] | None:
    """(family, bold, italic) when a metric-compatible Liberation font exists, else None."""
    name = re.sub(r"[\s_\-,]", "", basefont.lstrip("/").split("+", 1)[-1]).lower()
    if any(x in name for x in NOT_COMPATIBLE):
        return None
    family = next((fam for prefix, fam in FAMILY_PREFIX if name.startswith(prefix)), None)
    if family is None:
        return None
    bold = "bold" in name
    italic = "italic" in name or "oblique" in name
    if descriptor is not None:
        try:
            bold = bold or float(descriptor.get("/FontWeight", 400)) >= 600 or bool(int(descriptor.get("/Flags", 0)) & 0x40000)
            italic = italic or float(descriptor.get("/ItalicAngle", 0)) != 0
        except (TypeError, ValueError):
            pass
    return family, bold, italic


def _base_table(name: str) -> dict[int, str]:
    """code -> Unicode character for the three standard base encodings."""
    if name == "/WinAnsiEncoding":
        out = {}
        for c in range(256):
            try:
                out[c] = bytes([c]).decode("cp1252")
            except UnicodeDecodeError:
                pass
        return out
    if name == "/MacRomanEncoding":
        return {c: bytes([c]).decode("mac_roman") for c in range(32, 256)}
    out = {}
    for c, g in enumerate(StandardEncoding):   # also the default base encoding of non-symbolic fonts
        u = agl.toUnicode(g) if g != ".notdef" else ""
        if u:
            out[c] = u
    return out


def effective_encoding(font) -> dict[int, str]:
    """code -> Unicode the way a viewer resolves a non-embedded simple font (base encoding + Differences)."""
    enc = font.get("/Encoding")
    if isinstance(enc, pikepdf.Name):
        table = _base_table(str(enc))
    elif isinstance(enc, pikepdf.Dictionary):
        table = _base_table(str(enc.get("/BaseEncoding", "/StandardEncoding")))
        code = 0
        for item in enc.get("/Differences", []):
            if isinstance(item, pikepdf.Name):
                u = agl.toUnicode(str(item)[1:])
                if u:
                    table[code] = u
                else:
                    table.pop(code, None)
                code += 1
            else:
                code = int(item)
    else:
        table = _base_table("/StandardEncoding")
    # keep everything but control characters (no-break space and soft hyphen are real glyphs)
    return {c: u for c, u in table.items()
            if c >= 32 and u and not all(unicodedata.category(ch) == "Cc" for ch in u)}


def _is_embedded(font) -> bool:
    d = font.get("/FontDescriptor")
    return d is not None and any(k in d for k in ("/FontFile", "/FontFile2", "/FontFile3"))


def _font_slots(pdf: pikepdf.Pdf):
    """(font resource dictionary, key) for every font reachable from a resource dictionary.

    Resource dictionaries live on pages, page-tree nodes, form XObjects, annotation appearances,
    Type 3 fonts, patterns and /AcroForm /DR - all of them hang off some indirect object, so one
    pass over the file's indirect objects finds them all.
    """
    for obj in list(pdf.objects):
        if isinstance(obj, pikepdf.Stream):
            d = obj.stream_dict
        elif isinstance(obj, pikepdf.Dictionary):
            d = obj
        else:
            continue
        for res in (d.get("/Resources"), d.get("/DR"), d if "/Font" in d and "/Type" not in d else None):
            if not isinstance(res, pikepdf.Dictionary):
                continue
            fonts = res.get("/Font")
            if isinstance(fonts, pikepdf.Dictionary):
                for key in list(fonts.keys()):
                    if isinstance(fonts[key], pikepdf.Dictionary):
                        yield fonts, key


def embed_missing(pdf: pikepdf.Pdf) -> dict:
    """Embed a metric-compatible substitute for every simple font the document only names.

    Returns {"embedded": {original name: substitute}, "skipped": {name: reason}, "bytes": n}.
    """
    report = {"embedded": {}, "skipped": {}, "bytes": 0, "pages": []}
    new_ids: set = set()
    cache: dict = {}        # identical (font, encoding, widths) -> one embedded program
    done: dict = {}         # indirect font objgen -> replacement, so shared fonts are converted once
    for fonts, key in list(_font_slots(pdf)):
        font = fonts[key]
        if font.is_indirect and font.objgen in done:
            fonts[key] = done[font.objgen]
            continue
        sub_type = str(font.get("/Subtype", ""))
        name = str(font.get("/BaseFont", "/?")).lstrip("/")
        if sub_type not in SIMPLE:
            if sub_type == "/Type0" and not _type0_embedded(font):
                report["skipped"][name] = "font komposit (CJK/Unicode) tanpa program font"
            continue
        if _is_embedded(font):
            continue
        desc = font.get("/FontDescriptor")
        kind = classify(name, desc)
        if kind is None:
            report["skipped"][name] = "tidak ada pengganti dengan metrik yang sama"
            continue
        flags = int(desc.get("/Flags", 32)) if desc is not None else 32
        if flags & 4 and not flags & 32 and "/Encoding" not in font:
            report["skipped"][name] = "font simbolik tanpa encoding"
            continue
        code_uni = effective_encoding(font)
        widths = None
        if "/Widths" in font and "/FirstChar" in font:
            first = int(font.FirstChar)
            widths = {first + i: float(w) for i, w in enumerate(font.Widths)}
        ck = (kind, tuple(sorted(code_uni.items())), tuple(sorted((widths or {}).items())))
        if ck not in cache:
            cache[ck] = build_font(pdf, *kind, code_uni, widths)
            report["bytes"] += cache[ck].bytes
        new = cache[ck].font
        if font.get("/ToUnicode") is not None:      # the document's own text mapping wins
            copy = pikepdf.Dictionary({k: v for k, v in new.items()})
            copy.ToUnicode = font.ToUnicode
            new = pdf.make_indirect(copy)
        if font.is_indirect:
            done[font.objgen] = new
        fonts[key] = new
        new_ids.add(new.objgen)
        report["embedded"][name] = str(new.BaseFont).lstrip("/").split("+", 1)[-1]
    if new_ids:
        report["pages"] = pages_using(pdf, new_ids)
    return report


def _resources(page_obj):
    node, depth = page_obj, 0
    while node is not None and depth < 64:      # /Resources may be inherited from the page tree
        if "/Resources" in node:
            return node.Resources
        node, depth = node.get("/Parent"), depth + 1
    return None


def _uses(res, ids: set, seen: set, depth: int) -> bool:
    if not isinstance(res, pikepdf.Dictionary) or depth > 12:
        return False
    fonts = res.get("/Font")
    if isinstance(fonts, pikepdf.Dictionary) and any(
            f.is_indirect and f.objgen in ids for f in fonts.values() if isinstance(f, pikepdf.Dictionary)):
        return True
    xobjs = res.get("/XObject")
    if isinstance(xobjs, pikepdf.Dictionary):
        for xo in xobjs.values():
            if isinstance(xo, pikepdf.Stream) and xo.get("/Subtype") == Name.Form and xo.objgen not in seen:
                seen.add(xo.objgen)
                if _uses(xo.get("/Resources"), ids, seen, depth + 1):
                    return True
    return False


def pages_using(pdf: pikepdf.Pdf, ids: set) -> list[int]:
    """0-based pages whose content, forms or annotation appearances use one of the fonts ``ids``."""
    out = []
    for i, page in enumerate(pdf.pages):
        seen: set = set()
        hit = _uses(_resources(page.obj), ids, seen, 0)
        for annot in ([] if hit else page.obj.get("/Annots", [])):
            ap = annot.get("/AP") if isinstance(annot, pikepdf.Dictionary) else None
            normal = ap.get("/N") if isinstance(ap, pikepdf.Dictionary) else None
            streams = [normal] if isinstance(normal, pikepdf.Stream) else (
                list(normal.values()) if isinstance(normal, pikepdf.Dictionary) else [])
            if any(isinstance(s, pikepdf.Stream) and _uses(s.get("/Resources"), ids, seen, 1) for s in streams):
                hit = True
                break
        if hit:
            out.append(i)
    return out


def _type0_embedded(font) -> bool:
    try:
        return all(_is_embedded(d) for d in font.DescendantFonts)
    except (AttributeError, TypeError):
        return False
