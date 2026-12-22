"""Pre-flight analysis (gate G0): what is in this PDF and what must be protected.

* document features that change routing: encryption, digital signatures,
  AcroForm/XFA, tagged structure, PDF/A claim, links, outlines, attachments
* image inventory with *effective DPI* (tracked through the content-stream CTM)
* per-page classification: born-digital text / scan / scan with OCR layer / mixed
* a space audit (images, fonts, content, other) like Acrobat's "Audit space usage"
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from pathlib import Path

import pikepdf
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_raw

Matrix = tuple[float, float, float, float, float, float]
IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def mat_mul(m: Matrix, n: Matrix) -> Matrix:
    """PDF matrix product m x n (apply m first, then n)."""
    a, b, c, d, e, f = m
    A, B, C, D, E, F = n
    return (a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D, e * A + f * C + E, e * B + f * D + F)


class PasswordRequired(Exception):
    def __init__(self, message: str = "", file: str | None = None):
        super().__init__(message)
        self.file = file


def open_pdf(path: str | Path, password: str | None = None, **kw) -> pikepdf.Pdf:
    try:
        return pikepdf.open(path, password=password or "", **kw)
    except pikepdf.PasswordError as e:
        raise PasswordRequired(str(e), file=str(path)) from e


# --------------------------------------------------------------------------
# Image inventory with effective DPI
# --------------------------------------------------------------------------
@dataclass
class ImageInfo:
    objgen: tuple
    width: int
    height: int
    bpc: int
    colorspace: str
    filters: list
    raw_size: int
    has_smask: bool
    is_mask: bool
    min_dpi: float | None = None
    pages: set = field(default_factory=set)
    placements: int = 0

    def to_json(self) -> dict:
        d = asdict(self)
        d["objgen"] = list(self.objgen)
        d["pages"] = sorted(self.pages)
        return d


def _cs_name(cs) -> str:
    if cs is None:
        return "none"
    if isinstance(cs, pikepdf.Name):
        return str(cs)[1:]
    if isinstance(cs, pikepdf.Array) and len(cs) > 0:
        head = str(cs[0])[1:]
        if head == "ICCBased":
            try:
                return f"ICCBased/{int(cs[1].get('/N', 0))}"
            except Exception:
                return "ICCBased"
        return head
    return str(cs)


def _filters(obj) -> list:
    f = obj.get("/Filter")
    if f is None:
        return []
    if isinstance(f, pikepdf.Array):
        return [str(x)[1:] for x in f]
    return [str(f)[1:]]


def _image_info(xo) -> ImageInfo:
    raw = 0
    try:
        raw = len(xo.read_raw_bytes())
    except Exception:
        pass
    return ImageInfo(
        objgen=xo.objgen, width=int(xo.get("/Width", 0)), height=int(xo.get("/Height", 0)),
        bpc=int(xo.get("/BitsPerComponent", 1 if xo.get("/ImageMask") else 8)),
        colorspace=_cs_name(xo.get("/ColorSpace")), filters=_filters(xo), raw_size=raw,
        has_smask="/SMask" in xo, is_mask=bool(xo.get("/ImageMask", False)))


def _walk(resources, stream_owner, ctm: Matrix, page_no: int, acc: dict, depth: int, visiting: set) -> None:
    try:
        instructions = pikepdf.parse_content_stream(stream_owner)
    except Exception:
        return
    xobjs = resources.get("/XObject") if resources is not None else None
    stack: list[Matrix] = []
    for inst in instructions:
        if isinstance(inst, pikepdf.ContentStreamInlineImage):
            continue
        op = str(inst.operator)
        if op == "q":
            stack.append(ctm)
        elif op == "Q":
            if stack:
                ctm = stack.pop()
        elif op == "cm" and len(inst.operands) == 6:
            try:
                ctm = mat_mul(tuple(float(x) for x in inst.operands), ctm)
            except Exception:
                pass
        elif op == "Do" and xobjs is not None and inst.operands:
            xo = xobjs.get(inst.operands[0])
            if not isinstance(xo, pikepdf.Stream):
                continue
            sub = xo.get("/Subtype")
            if sub == "/Image":
                key = xo.objgen
                info = acc.get(key)
                if info is None:
                    info = acc[key] = _image_info(xo)
                a, b, c, d = ctm[:4]
                w_pt, h_pt = math.hypot(a, b), math.hypot(c, d)
                if w_pt > 0.01 and h_pt > 0.01 and info.width and info.height:
                    dpi = min(info.width / (w_pt / 72.0), info.height / (h_pt / 72.0))
                    info.min_dpi = dpi if info.min_dpi is None else min(info.min_dpi, dpi)
                info.pages.add(page_no)
                info.placements += 1
            elif sub == "/Form" and depth < 12 and xo.objgen not in visiting:
                try:
                    fm = tuple(float(x) for x in xo.get("/Matrix", list(IDENTITY)))
                except Exception:
                    fm = IDENTITY
                res = xo.get("/Resources", resources)
                visiting.add(xo.objgen)
                _walk(res, xo, mat_mul(fm, ctm), page_no, acc, depth + 1, visiting)
                visiting.discard(xo.objgen)


def image_inventory(pdf: pikepdf.Pdf) -> dict:
    """Map objgen -> ImageInfo for every image drawn by page content (incl. nested forms)."""
    acc: dict = {}
    for i, page in enumerate(pdf.pages):
        try:
            _walk(page.obj.get("/Resources"), page, IDENTITY, i + 1, acc, 0, set())
        except Exception:
            continue
    return acc


# --------------------------------------------------------------------------
# Document features
# --------------------------------------------------------------------------
def _iter_fields(fields, depth=0):
    if fields is None or depth > 30:
        return
    for f in fields:
        try:
            yield f
            kids = f.get("/Kids")
            if kids is not None:
                yield from _iter_fields(kids, depth + 1)
        except Exception:
            continue


def signature_fields(pdf: pikepdf.Pdf) -> int:
    af = pdf.Root.get("/AcroForm")
    if af is None:
        return 0
    n = 0
    for f in _iter_fields(af.get("/Fields")):
        if f.get("/FT") == "/Sig" and f.get("/V") is not None:
            n += 1
    return n


def _count_outlines(pdf: pikepdf.Pdf) -> int:
    try:
        with pdf.open_outline() as ol:
            def cnt(items):
                return sum(1 + cnt(it.children) for it in items)
            return cnt(ol.root)
    except Exception:
        return 0


def _pdfa_claim(pdf: pikepdf.Pdf) -> str:
    try:
        meta = pdf.open_metadata()
        part = meta.get("pdfaid:part")
        conf = meta.get("pdfaid:conformance") or ""
        return f"PDF/A-{part}{conf.lower()}" if part else ""
    except Exception:
        return ""


def _has_javascript(pdf: pikepdf.Pdf) -> bool:
    root = pdf.Root
    names = root.get("/Names")
    if names is not None and "/JavaScript" in names:
        return True
    oa = root.get("/OpenAction")
    if isinstance(oa, pikepdf.Dictionary) and oa.get("/S") == "/JavaScript":
        return True
    if "/AA" in root:
        return True
    for page in pdf.pages:
        for annot in page.obj.get("/Annots", []) or []:
            try:
                a = annot.get("/A")
                if a is not None and a.get("/S") == "/JavaScript":
                    return True
            except Exception:
                continue
    return False


def _embedded_files(pdf: pikepdf.Pdf) -> int:
    try:
        return len(pdf.attachments)
    except Exception:
        return 0


def count_annots(pdf: pikepdf.Pdf) -> tuple[int, int]:
    links = total = 0
    for page in pdf.pages:
        for annot in page.obj.get("/Annots", []) or []:
            try:
                total += 1
                if annot.get("/Subtype") == "/Link":
                    links += 1
            except Exception:
                continue
    return links, total


def form_fields(pdf: pikepdf.Pdf) -> tuple[int, bool]:
    af = pdf.Root.get("/AcroForm")
    if af is None:
        return 0, False
    n = sum(1 for f in _iter_fields(af.get("/Fields")) if "/FT" in f)
    return n, "/XFA" in af


def space_audit(pdf: pikepdf.Pdf) -> dict:
    font_files, content = set(), set()
    for page in pdf.pages:
        c = page.obj.get("/Contents")
        if isinstance(c, pikepdf.Array):
            content.update(x.objgen for x in c if isinstance(x, pikepdf.Stream))
        elif isinstance(c, pikepdf.Stream):
            content.add(c.objgen)
    out = {"images": 0, "fonts": 0, "content": 0, "forms_xobjects": 0, "metadata": 0, "attachments": 0, "other": 0}
    streams = []
    for obj in pdf.objects:
        if isinstance(obj, pikepdf.Dictionary) and obj.get("/Type") == "/FontDescriptor":
            for k in ("/FontFile", "/FontFile2", "/FontFile3"):
                ff = obj.get(k)
                if isinstance(ff, pikepdf.Stream):
                    font_files.add(ff.objgen)
        if isinstance(obj, pikepdf.Stream):
            streams.append(obj)
    for s in streams:
        try:
            n = len(s.read_raw_bytes())
        except Exception:
            continue
        og = s.objgen
        if s.get("/Subtype") == "/Image":
            out["images"] += n
        elif og in font_files:
            out["fonts"] += n
        elif og in content:
            out["content"] += n
        elif s.get("/Subtype") == "/Form":
            out["forms_xobjects"] += n
        elif s.get("/Type") == "/Metadata":
            out["metadata"] += n
        elif s.get("/Type") == "/EmbeddedFile":
            out["attachments"] += n
        else:
            out["other"] += n
    return out


# --------------------------------------------------------------------------
# Page classification (pdfium)
# --------------------------------------------------------------------------
def classify_pages(path: str | Path, password: str | None = None) -> list[dict]:
    """Per page: visible/invisible text objects, chars, image coverage, class."""
    res = []
    doc = pdfium.PdfDocument(str(path), password=password)
    try:
        for i in range(len(doc)):
            page = doc[i]
            w, h = page.get_size()
            area = max(1.0, w * h)
            vis = inv = 0
            cover = 0.0
            for obj in page.get_objects(filter=(pdfium_raw.FPDF_PAGEOBJ_TEXT, pdfium_raw.FPDF_PAGEOBJ_IMAGE),
                                        max_depth=4):
                if obj.type == pdfium_raw.FPDF_PAGEOBJ_TEXT:
                    mode = pdfium_raw.FPDFTextObj_GetTextRenderMode(obj.raw)
                    if mode == pdfium_raw.FPDF_TEXTRENDERMODE_INVISIBLE:
                        inv += 1
                    else:
                        vis += 1
                else:
                    l, b, r, t = obj.get_bounds()
                    cw = max(0.0, min(r, w) - max(l, 0.0))
                    ch = max(0.0, min(t, h) - max(b, 0.0))
                    cover = max(cover, cw * ch / area)
            tp = page.get_textpage()
            text = tp.get_text_range()
            n = len(text)
            bad = text.count("�")
            tp.close()
            if vis == 0 and cover >= 0.80:
                kind = "scan_ocr" if inv > 0 else "scan"
            elif vis > 0 and cover >= 0.30:
                kind = "mixed"
            elif vis > 0:
                kind = "text"
            elif cover > 0:
                kind = "image"
            else:
                kind = "empty"
            res.append({"page": i + 1, "kind": kind, "visible_text_objs": vis, "invisible_text_objs": inv,
                        "chars": n, "garbled": (bad / n) > 0.10 if n else False,
                        "image_cover": round(cover, 3), "width_pt": round(w, 2), "height_pt": round(h, 2)})
            page.close()
    finally:
        doc.close()
    return res


# --------------------------------------------------------------------------
# Full pre-flight
# --------------------------------------------------------------------------
def preflight(path: str | Path, password: str | None = None, with_pages: bool = True) -> dict:
    path = Path(path)
    out: dict = {"file": str(path), "size": path.stat().st_size}
    try:
        pdf = open_pdf(path, password)
    except PasswordRequired:
        out["needs_password"] = True
        return out
    with pdf:
        links, annots = count_annots(pdf)
        fields, xfa = form_fields(pdf)
        enc = None
        if pdf.is_encrypted:
            e = pdf.encryption
            enc = {"method": str(getattr(e, "stream_method", "")).split(".")[-1], "bits": getattr(e, "bits", None), "R": getattr(e, "R", None)}
        info = pdf.docinfo if "/Info" in pdf.trailer else {}
        out.update({
            "needs_password": False,
            "pages": len(pdf.pages),
            "pdf_version": pdf.pdf_version,
            "encrypted": pdf.is_encrypted,
            "encryption": enc,
            "user_password_used": bool(password),
            "signed": signature_fields(pdf),
            "form_fields": fields,
            "xfa": xfa,
            "tagged": "/StructTreeRoot" in pdf.Root,
            "pdfa": _pdfa_claim(pdf),
            "outlines": _count_outlines(pdf),
            "links": links,
            "annotations": annots,
            "attachments": _embedded_files(pdf),
            "javascript": _has_javascript(pdf),
            "linearized": pdf.is_linearized,
            "title": str(info.get("/Title", "")) if info else "",
            "producer": str(info.get("/Producer", "")) if info else "",
            "space": space_audit(pdf),
        })
        imgs = image_inventory(pdf)
        out["images"] = {"count": len(imgs), "bytes": sum(i.raw_size for i in imgs.values()),
                         "max_dpi": round(max((i.min_dpi or 0) for i in imgs.values()), 1) if imgs else 0}
    if with_pages:
        try:
            out["page_classes"] = classify_pages(path, password)
        except Exception as e:  # pdfium could not load it -> still report
            out["page_classes_error"] = str(e)
    return out
