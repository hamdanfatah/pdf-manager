"""PDF operations other than compression.

All operations follow the same contract:
  * inputs are opened read-only; outputs go to a temp file, are verified
    (qpdf --check + PDFium render) and then atomically published under a new
    name - originals are never overwritten
  * every function returns a JSON-serialisable report dict
"""
from __future__ import annotations

import io
import re
import shutil
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Callable

import pikepdf
import pypdfium2 as pdfium
from pikepdf import Name
from PIL import Image, ImageOps

from . import engines, fontembed, pdfinfo, safeio, verify
from .fontembed import text_width

Progress = Callable[[float, str], None]


class OpError(RuntimeError):
    pass


def _noop(f: float, m: str) -> None:
    pass


# ==========================================================================
# helpers
# ==========================================================================
def parse_ranges(spec: str, n_pages: int) -> list[int]:
    """'1-3, 5, 8-' -> [0,1,2,4,7,...]; supports 'last'/'akhir'. 1-based input, 0-based output."""
    spec = (spec or "").strip().lower().replace("akhir", "last").replace("terakhir", "last")
    if not spec or spec in ("all", "semua"):
        return list(range(n_pages))
    out: list[int] = []
    for part in re.split(r"[,;\s]+", spec):
        if not part:
            continue
        m = re.fullmatch(r"(\d+|last)?\s*-\s*(\d+|last)?", part)
        if m:
            a = 1 if m.group(1) is None else (n_pages if m.group(1) == "last" else int(m.group(1)))
            b = n_pages if m.group(2) is None else (n_pages if m.group(2) == "last" else int(m.group(2)))
            step = 1 if a <= b else -1
            rng = range(a, b + step, step)
        elif part == "last":
            rng = [n_pages]
        elif part.isdigit():
            rng = [int(part)]
        else:
            raise OpError(f"Rentang halaman tidak valid: '{part}'")
        for p in rng:
            if not 1 <= p <= n_pages:
                raise OpError(f"Halaman {p} di luar jangkauan (1-{n_pages})")
            out.append(p - 1)
    if not out:
        raise OpError("Tidak ada halaman yang dipilih")
    return out


def _finish(pdf: pikepdf.Pdf, final: Path, *, password: str | None = None, encrypt=None,
            check_against: Path | None = None, src_password: str | None = None, linearize: bool = False) -> Path:
    """Save to a temp sibling, verify, publish atomically. Returns published path."""
    tmp = safeio.temp_sibling(final)
    try:
        pikepdf.settings.set_flate_compression_level(9)
        pdf.save(tmp, object_stream_mode=pikepdf.ObjectStreamMode.generate, compress_streams=True,
                 encryption=encrypt if encrypt is not None else None, linearize=linearize)
        verify_output(tmp, password)
        return safeio.publish(tmp, final)
    except Exception:
        safeio.discard(tmp)
        raise


def verify_output(path: Path, password: str | None = None) -> None:
    g1 = verify.gate_structure(path, password)
    if not g1.passed:
        raise OpError(f"Output gagal verifikasi struktur: {g1.detail}")
    g2 = verify.gate_render(path, path, password, password, check_geometry=False)
    if not g2.passed:
        raise OpError(f"Output gagal verifikasi render: {g2.detail}")


def _report(op: str, inputs, outputs, t0: float, **extra) -> dict:
    outs = [str(o) for o in outputs]
    return {"operation": op, "status": "ok", "inputs": [str(i) for i in inputs], "outputs": outs,
            "output": outs[0] if len(outs) == 1 else None,
            "size_out": sum(Path(o).stat().st_size for o in outs if Path(o).exists()),
            "duration_s": round(time.perf_counter() - t0, 2), **extra}


def _guard_signed(pdf: pikepdf.Pdf, allow: bool, what: str) -> None:
    n = pdfinfo.signature_fields(pdf)
    if n and not allow:
        raise OpError(f"PDF berisi {n} tanda tangan digital; {what} akan membatalkannya. "
                      "Centang 'izinkan membatalkan tanda tangan' untuk melanjutkan.")


# ==========================================================================
# Organise
# ==========================================================================
def merge(inputs: list, out_dir=None, name: str | None = None, passwords: dict | None = None,
          bookmarks: bool = True, allow_signed: bool = False, progress: Progress = _noop, cancel=None) -> dict:
    t0 = time.perf_counter()
    inputs = [Path(p) for p in inputs]
    if len(inputs) < 2:
        raise OpError("Pilih minimal 2 file untuk digabung")
    passwords = passwords or {}
    out = pikepdf.new()
    toc = []
    for i, p in enumerate(inputs):
        if cancel is not None and cancel.is_set():
            raise engines.Cancelled("dibatalkan")
        progress(i / len(inputs), f"Menggabungkan {p.name}")
        with pdfinfo.open_pdf(p, passwords.get(str(p))) as src:
            _guard_signed(src, allow_signed, "penggabungan")
            start = len(out.pages)
            src_outline = _outline_entries(src) if bookmarks else []
            out.pages.extend(src.pages)
            if bookmarks:
                toc.append((p.stem, start, [(t, start + idx, lvl) for t, idx, lvl in src_outline]))
    if bookmarks:
        with out.open_outline() as ol:
            for title, start, children in toc:
                top = pikepdf.OutlineItem(title, start)
                stack = [(0, top)]
                for t, idx, lvl in children:
                    item = pikepdf.OutlineItem(t, idx)
                    while stack and stack[-1][0] >= lvl + 1:
                        stack.pop()
                    stack[-1][1].children.append(item)
                    stack.append((lvl + 1, item))
                ol.root.append(top)
    final = safeio.candidate_path(inputs[0], "", out_dir) if not name else \
        Path(out_dir or inputs[0].parent) / f"{safeio.clean_stem(name)}.pdf"
    if not name:
        final = final.with_name(f"{safeio.clean_stem(inputs[0].stem)} (gabungan).pdf")
    published = _finish(out, final)
    return _report("merge", inputs, [published], t0, pages=len(out.pages))


def _outline_entries(pdf: pikepdf.Pdf) -> list:
    """Flatten outline to (title, page_index, level); unresolved destinations are skipped."""
    res = []
    page_index = {pg.objgen: i for i, pg in enumerate(pdf.pages)}
    try:
        with pdf.open_outline() as ol:
            def walk(items, lvl):
                for it in items:
                    idx = _dest_page(pdf, it, page_index)
                    if idx is not None:
                        res.append((str(it.title), idx, lvl))
                    walk(it.children, lvl + 1)
            walk(ol.root, 0)
    except Exception:
        return []
    return res


def _dest_page(pdf, item, page_index) -> int | None:
    dest = item.destination
    if dest is None and item.action is not None and item.action.get("/S") == "/GoTo":
        dest = item.action.get("/D")
    if isinstance(dest, (pikepdf.String, pikepdf.Name)):
        dest = _named_dest(pdf, str(dest).lstrip("/"))
    if isinstance(dest, pikepdf.Dictionary):
        dest = dest.get("/D")
    if isinstance(dest, pikepdf.Array) and len(dest) > 0:
        target = dest[0]
        if isinstance(target, pikepdf.Dictionary):
            return page_index.get(target.objgen)
        if isinstance(target, int):
            return int(target)
    return None


def _named_dest(pdf, name):
    try:
        names = pdf.Root.get("/Names")
        if names is not None and "/Dests" in names:
            nt = pikepdf.NameTree(names.Dests)
            if name in nt:
                return nt[name]
        dests = pdf.Root.get("/Dests")
        if dests is not None:
            return dests.get("/" + name)
    except Exception:
        pass
    return None


def split(src, mode: str = "ranges", ranges: str = "", every: int = 1, max_mb: float = 10.0,
          out_dir=None, password: str | None = None, progress: Progress = _noop, cancel=None) -> dict:
    """mode: 'ranges' ("1-3,4-6" -> one file per group), 'every' (N pages per file),
    'single' (one file per page), 'bookmarks' (top-level outline), 'size' (<= max_mb per file)."""
    t0 = time.perf_counter()
    src = Path(src)
    with pdfinfo.open_pdf(src, password) as pdf:
        n = len(pdf.pages)
        groups: list[tuple[str, list[int]]] = []
        if mode == "ranges":
            for part in [p for p in re.split(r"[;,]\s*", ranges or "") if p.strip()]:
                groups.append((part.strip().replace(" ", ""), parse_ranges(part, n)))
            if not groups:
                raise OpError("Isi rentang, mis. '1-3, 4-6, 7-'")
        elif mode in ("every", "single"):
            k = 1 if mode == "single" else max(1, int(every))
            for a in range(0, n, k):
                b = min(n, a + k)
                groups.append((f"{a + 1}-{b}" if b - a > 1 else f"{a + 1}", list(range(a, b))))
        elif mode == "bookmarks":
            top = [(t, i) for t, i, lvl in _outline_entries(pdf) if lvl == 0]
            top = sorted({i: t for t, i in top}.items())
            if not top:
                raise OpError("PDF tidak punya bookmark tingkat atas untuk dijadikan titik pisah")
            starts = [i for i, _ in top]
            if starts[0] != 0:
                top.insert(0, (0, "Awal"))
                starts.insert(0, 0)
            for j, (i, t) in enumerate(top):
                end = starts[j + 1] if j + 1 < len(starts) else n
                if end > i:
                    groups.append((safeio.clean_stem(t, 60), list(range(i, end))))
        elif mode == "size":
            groups = _split_by_size(pdf, src, max_mb * 1024 * 1024, cancel)
        else:
            raise OpError(f"Mode split tidak dikenal: {mode}")
        outputs = []
        folder = Path(out_dir) if out_dir else src.parent / f"{safeio.clean_stem(src.stem)} (dipisah)"
        folder.mkdir(parents=True, exist_ok=True)
        for gi, (label, idxs) in enumerate(groups):
            if cancel is not None and cancel.is_set():
                raise engines.Cancelled("dibatalkan")
            progress(gi / len(groups), f"Menulis bagian {gi + 1}/{len(groups)}")
            part = pikepdf.new()
            for i in idxs:
                part.pages.append(pdf.pages[i])
            _copy_docinfo(pdf, part)
            final = folder / f"{safeio.clean_stem(src.stem)} - {gi + 1:03d} ({label}).pdf"
            outputs.append(_finish(part, safeio.next_free(final)))
    return _report("split", [src], outputs, t0, parts=len(outputs), folder=str(folder))


def _split_by_size(pdf, src, limit, cancel):
    groups, cur = [], []
    with tempfile.TemporaryDirectory() as td:
        probe = Path(td) / "probe.pdf"
        for i in range(len(pdf.pages)):
            if cancel is not None and cancel.is_set():
                raise engines.Cancelled("dibatalkan")
            trial = cur + [i]
            part = pikepdf.new()
            for j in trial:
                part.pages.append(pdf.pages[j])
            part.save(probe, object_stream_mode=pikepdf.ObjectStreamMode.generate)
            if probe.stat().st_size > limit and cur:
                groups.append(cur)
                cur = [i]
            else:
                cur = trial
    if cur:
        groups.append(cur)
    return [(f"{g[0] + 1}-{g[-1] + 1}" if len(g) > 1 else f"{g[0] + 1}", g) for g in groups]


def _copy_docinfo(src: pikepdf.Pdf, dst: pikepdf.Pdf) -> None:
    try:
        for k, v in src.docinfo.items():
            dst.docinfo[k] = v
    except Exception:
        pass


def organize(src, actions: list, out_dir=None, password: str | None = None, allow_signed: bool = False,
             suffix: str = " (diatur)", progress: Progress = _noop, cancel=None) -> dict:
    """Apply a page plan produced by the page organiser.

    ``actions`` is the *final* page list: [{"src": 1-based page or 0 for blank, "rotate": 0/90/180/270}, ...]
    This one call covers reorder, rotate, delete, duplicate, extract and insert-blank.
    """
    t0 = time.perf_counter()
    src = Path(src)
    with pdfinfo.open_pdf(src, password) as pdf:
        _guard_signed(pdf, allow_signed, "mengatur halaman")
        n = len(pdf.pages)
        out = pikepdf.new()
        _copy_docinfo(pdf, out)
        first_size = pdf.pages[0].mediabox if n else [0, 0, 595, 842]
        for k, a in enumerate(actions):
            s = int(a.get("src", 0))
            if s == 0:
                w = float(first_size[2]) - float(first_size[0])
                h = float(first_size[3]) - float(first_size[1])
                out.add_blank_page(page_size=(w, h))
            else:
                if not 1 <= s <= n:
                    raise OpError(f"Halaman {s} tidak ada")
                out.pages.append(pdf.pages[s - 1])
            rot = int(a.get("rotate", 0)) % 360
            if rot:
                out.pages[-1].rotate(rot, relative=True)
        if not len(out.pages):
            raise OpError("Dokumen hasil tidak boleh kosong")
        published = _finish(out, safeio.candidate_path(src, suffix, out_dir))
    return _report("organize", [src], [published], t0, pages=len(actions))


def rotate(src, degrees: int, pages: str = "", out_dir=None, password=None, progress=_noop, cancel=None) -> dict:
    src = Path(src)
    with pdfinfo.open_pdf(src, password) as pdf:
        sel = set(parse_ranges(pages, len(pdf.pages)))
        acts = [{"src": i + 1, "rotate": degrees if i in sel else 0} for i in range(len(pdf.pages))]
    r = organize(src, acts, out_dir, password, suffix=" (diputar)")
    r["operation"] = "rotate"
    return r


def delete_pages(src, pages: str, out_dir=None, password=None, progress=_noop, cancel=None) -> dict:
    src = Path(src)
    with pdfinfo.open_pdf(src, password) as pdf:
        n = len(pdf.pages)
        drop = set(parse_ranges(pages, n))
    acts = [{"src": i + 1} for i in range(n) if i not in drop]
    if not acts:
        raise OpError("Tidak bisa menghapus semua halaman")
    r = organize(src, acts, out_dir, password, suffix=" (halaman dihapus)")
    r["operation"] = "delete_pages"
    return r


def extract_pages(src, pages: str, out_dir=None, password=None, progress=_noop, cancel=None) -> dict:
    src = Path(src)
    with pdfinfo.open_pdf(src, password) as pdf:
        keep = parse_ranges(pages, len(pdf.pages))
    r = organize(src, [{"src": i + 1} for i in keep], out_dir, password, suffix=" (ekstrak)")
    r["operation"] = "extract_pages"
    return r


def reverse(src, out_dir=None, password=None, progress=_noop, cancel=None) -> dict:
    src = Path(src)
    with pdfinfo.open_pdf(src, password) as pdf:
        n = len(pdf.pages)
    r = organize(src, [{"src": i} for i in range(n, 0, -1)], out_dir, password, suffix=" (dibalik)")
    r["operation"] = "reverse"
    return r


# ==========================================================================
# Convert
# ==========================================================================
PAGE_SIZES = {"A4": (595.276, 841.89), "Letter": (612.0, 792.0), "Legal": (612.0, 1008.0), "F4": (609.45, 935.43)}


def images_to_pdf(inputs: list, out_dir=None, name: str | None = None, page_size: str = "auto",
                  margin_mm: float = 0.0, progress: Progress = _noop, cancel=None) -> dict:
    """Embed images without re-compression where possible (JPEG pass-through, PNG -> Flate)."""
    t0 = time.perf_counter()
    inputs = [Path(p) for p in inputs]
    if not inputs:
        raise OpError("Pilih minimal satu gambar")
    pdf = pikepdf.new()
    for i, p in enumerate(inputs):
        if cancel is not None and cancel.is_set():
            raise engines.Cancelled("dibatalkan")
        progress(i / len(inputs), f"Menambahkan {p.name}")
        with Image.open(p) as im0:
            frames = getattr(im0, "n_frames", 1)
            for f in range(frames):
                im0.seek(f)
                im = ImageOps.exif_transpose(im0.copy()) if f == 0 else im0.copy()
                _add_image_page(pdf, p, im, f, page_size, margin_mm)
    final = Path(out_dir or inputs[0].parent) / f"{safeio.clean_stem(name or inputs[0].stem + ' (gambar)')}.pdf"
    published = _finish(pdf, final)
    return _report("images_to_pdf", inputs, [published], t0, pages=len(pdf.pages))


def _add_image_page(pdf, path: Path, im: Image.Image, frame: int, page_size: str, margin_mm: float) -> None:
    dpi = im.info.get("dpi", (0, 0))[0] or 0
    dpi = dpi if 50 <= dpi <= 2400 else 150
    raw = path.read_bytes() if frame == 0 else None
    # JPEG pass-through keeps the exact original bytes (no generation loss)
    if raw is not None and raw[:3] == b"\xff\xd8\xff" and im.mode in ("RGB", "L", "CMYK") and \
            ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).size == Image.open(io.BytesIO(raw)).size:
        data, filt = raw, Name.DCTDecode
        cs = {"RGB": Name.DeviceRGB, "L": Name.DeviceGray, "CMYK": Name.DeviceCMYK}[im.mode]
        extra = {"Decode": [1, 0, 1, 0, 1, 0, 1, 0]} if im.mode == "CMYK" and "adobe" in im.info else {}
        bpc = 8
        w, h = im.size
        parms = None
    else:
        if im.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", im.size, (255, 255, 255))
            rgba = im.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[-1])
            im = bg
        elif im.mode == "1":
            im = im.convert("L")
        elif im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        from .imaging import png_flate
        data, parms, plte = png_flate(im)
        filt, bpc = Name.FlateDecode, parms["BitsPerComponent"]
        cs = Name.DeviceGray if im.mode == "L" else Name.DeviceRGB
        extra = {}
        w, h = im.size
    img = pikepdf.Stream(pdf, data, Type=Name.XObject, Subtype=Name.Image, Width=w, Height=h,
                         ColorSpace=cs, BitsPerComponent=bpc, Filter=filt, **extra)
    if parms:
        img["/DecodeParms"] = pikepdf.Dictionary({f"/{k}": v for k, v in parms.items()})
    iw, ih = w * 72.0 / dpi, h * 72.0 / dpi
    if page_size in PAGE_SIZES:
        pw, ph = PAGE_SIZES[page_size]
        if (iw > ih) != (pw > ph):
            pw, ph = ph, pw
    else:
        pw, ph = iw, ih
    m = margin_mm * 72 / 25.4
    scale = min((pw - 2 * m) / iw, (ph - 2 * m) / ih) if page_size in PAGE_SIZES else 1.0
    dw, dh = iw * scale, ih * scale
    x, y = (pw - dw) / 2, (ph - dh) / 2
    page = pdf.add_blank_page(page_size=(pw, ph))
    page.obj.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Im0=img))
    page.obj.Contents = pdf.make_stream(f"q {dw:.4f} 0 0 {dh:.4f} {x:.4f} {y:.4f} cm /Im0 Do Q".encode())


def pdf_to_images(src, fmt: str = "png", dpi: int = 150, pages: str = "", out_dir=None, password=None,
                  jpeg_quality: int = 90, progress: Progress = _noop, cancel=None) -> dict:
    t0 = time.perf_counter()
    src = Path(src)
    fmt = fmt.lower()
    if fmt not in ("png", "jpg", "jpeg", "tiff"):
        raise OpError("Format harus png, jpg, atau tiff")
    dpi = max(36, min(int(dpi), 1200))
    folder = Path(out_dir) if out_dir else src.parent / f"{safeio.clean_stem(src.stem)} (gambar)"
    folder.mkdir(parents=True, exist_ok=True)
    outputs = []
    doc = pdfium.PdfDocument(str(src), password=password)
    try:
        sel = parse_ranges(pages, len(doc))
        for k, i in enumerate(sel):
            if cancel is not None and cancel.is_set():
                raise engines.Cancelled("dibatalkan")
            progress(k / len(sel), f"Merender halaman {i + 1}")
            page = doc[i]
            pil = page.render(scale=dpi / 72.0, may_draw_forms=True).to_pil()
            page.close()
            ext = "jpg" if fmt in ("jpg", "jpeg") else fmt
            final = safeio.next_free(folder / f"{safeio.clean_stem(src.stem)} - hal {i + 1:04d}.{ext}")
            tmp = safeio.temp_sibling(final)
            if ext == "jpg":
                pil.convert("RGB").save(tmp, "JPEG", quality=int(jpeg_quality), dpi=(dpi, dpi), optimize=True)
            elif ext == "png":
                pil.save(tmp, "PNG", dpi=(dpi, dpi), optimize=False)
            else:
                pil.save(tmp, "TIFF", dpi=(dpi, dpi), compression="tiff_deflate")
            outputs.append(safeio.publish(tmp, final))
    finally:
        doc.close()
    return _report("pdf_to_images", [src], outputs, t0, folder=str(folder), dpi=dpi)


def extract_text(src, out_dir=None, password=None, pages: str = "", progress: Progress = _noop,
                 cancel=None) -> dict:
    t0 = time.perf_counter()
    src = Path(src)
    texts = verify.page_texts(src, password)
    sel = parse_ranges(pages, len(texts))
    body = "\n\n".join(f"===== Halaman {i + 1} =====\n{texts[i].strip()}" for i in sel)
    final = safeio.candidate_path(src, " (teks)", out_dir, ".txt")
    tmp = safeio.temp_sibling(final)
    tmp.write_text(body, encoding="utf-8")
    out = safeio.publish(tmp, final)
    empty = [i + 1 for i in sel if not texts[i].strip()]
    warn = [f"{len(empty)} halaman tanpa teks (kemungkinan hasil scan; jalankan OCR dulu)"] if empty else []
    return _report("extract_text", [src], [out], t0, chars=len(body), warnings=warn)


def extract_images(src, out_dir=None, password=None, min_px: int = 32, progress: Progress = _noop,
                   cancel=None) -> dict:
    t0 = time.perf_counter()
    src = Path(src)
    folder = Path(out_dir) if out_dir else src.parent / f"{safeio.clean_stem(src.stem)} (gambar asli)"
    folder.mkdir(parents=True, exist_ok=True)
    outputs, seen = [], set()
    with pdfinfo.open_pdf(src, password) as pdf:
        for pi, page in enumerate(pdf.pages):
            if cancel is not None and cancel.is_set():
                raise engines.Cancelled("dibatalkan")
            progress(pi / max(1, len(pdf.pages)), f"Halaman {pi + 1}")
            for name, raw in page.get_images().items():
                if raw.objgen in seen:
                    continue
                seen.add(raw.objgen)
                try:
                    im = pikepdf.PdfImage(raw)
                    if im.width < min_px or im.height < min_px:
                        continue
                    stem = folder / f"hal{pi + 1:04d}_{str(name).lstrip('/')}"
                    written = Path(im.extract_to(fileprefix=str(stem)))
                    outputs.append(written)
                except Exception:
                    continue
    return _report("extract_images", [src], outputs, t0, folder=str(folder), count=len(outputs))


# ==========================================================================
# Security
# ==========================================================================
def protect(src, user_password: str, owner_password: str | None = None, allow_print: bool = True,
            allow_copy: bool = False, allow_modify: bool = False, out_dir=None, password=None,
            progress: Progress = _noop, cancel=None) -> dict:
    t0 = time.perf_counter()
    src = Path(src)
    if not user_password and not owner_password:
        raise OpError("Isi password pembuka dan/atau password pemilik")
    owner = owner_password or user_password
    perms = pikepdf.Permissions(
        accessibility=True, extract=allow_copy, modify_annotation=allow_modify, modify_assembly=allow_modify,
        modify_form=allow_modify, modify_other=allow_modify, print_lowres=allow_print, print_highres=allow_print)
    with pdfinfo.open_pdf(src, password) as pdf:
        _guard_signed(pdf, False, "enkripsi")
        enc = pikepdf.Encryption(user=user_password or "", owner=owner, R=6, allow=perms, aes=True, metadata=True)
        published = _finish(pdf, safeio.candidate_path(src, " (terproteksi)", out_dir), encrypt=enc,
                            password=user_password or owner)
    return _report("protect", [src], [published], t0, encryption="AES-256 (R6)")


def unprotect(src, password: str, out_dir=None, progress: Progress = _noop, cancel=None) -> dict:
    t0 = time.perf_counter()
    src = Path(src)
    with pdfinfo.open_pdf(src, password) as pdf:
        if not pdf.is_encrypted:
            raise OpError("PDF ini tidak terenkripsi")
        published = _finish(pdf, safeio.candidate_path(src, " (tanpa password)", out_dir))
    return _report("unprotect", [src], [published], t0)


def get_metadata(src, password=None) -> dict:
    with pdfinfo.open_pdf(src, password) as pdf:
        info = {str(k)[1:]: str(v) for k, v in pdf.docinfo.items()} if "/Info" in pdf.trailer else {}
        return {"operation": "get_metadata", "status": "ok", "metadata": info,
                "has_xmp": "/Metadata" in pdf.Root}


def set_metadata(src, fields: dict, remove_all: bool = False, out_dir=None, password=None,
                 progress: Progress = _noop, cancel=None) -> dict:
    """Edit Title/Author/Subject/Keywords/Creator/Producer; ``remove_all`` strips Info and XMP."""
    t0 = time.perf_counter()
    src = Path(src)
    allowed = {"Title", "Author", "Subject", "Keywords", "Creator", "Producer"}
    with pdfinfo.open_pdf(src, password) as pdf:
        _guard_signed(pdf, False, "mengubah metadata")
        if remove_all:
            if "/Info" in pdf.trailer:
                del pdf.trailer["/Info"]
            if "/Metadata" in pdf.Root:
                del pdf.Root["/Metadata"]
        else:
            with pdf.open_metadata(set_pikepdf_as_editor=False) as meta:
                for k, v in (fields or {}).items():
                    if k not in allowed:
                        continue
                    xmp_key = {"Title": "dc:title", "Author": "dc:creator", "Subject": "dc:description",
                               "Keywords": "pdf:Keywords", "Creator": "xmp:CreatorTool",
                               "Producer": "pdf:Producer"}[k]
                    if v:
                        meta[xmp_key] = [v] if k == "Author" else v
                    elif xmp_key in meta:
                        del meta[xmp_key]
            for k, v in (fields or {}).items():
                if k in allowed:
                    if v:
                        pdf.docinfo[f"/{k}"] = v
                    elif f"/{k}" in pdf.docinfo:
                        del pdf.docinfo[f"/{k}"]
        enc = True if pdf.is_encrypted else None
        published = _finish(pdf, safeio.candidate_path(src, " (metadata)", out_dir), encrypt=enc, password=password)
    return _report("set_metadata", [src], [published], t0)


def sanitize(src, remove_js: bool = True, remove_attachments: bool = True, remove_metadata: bool = True,
             remove_links: bool = False, remove_annotations: bool = False, out_dir=None, password=None,
             progress: Progress = _noop, cancel=None) -> dict:
    t0 = time.perf_counter()
    src = Path(src)
    removed: dict = {}
    with pdfinfo.open_pdf(src, password) as pdf:
        _guard_signed(pdf, False, "sanitasi")
        root = pdf.Root
        if remove_js:
            n = 0
            names = root.get("/Names")
            if names is not None and "/JavaScript" in names:
                del names["/JavaScript"]
                n += 1
            for key in ("/OpenAction", "/AA"):
                if key in root:
                    del root[key]
                    n += 1
            for page in pdf.pages:
                if "/AA" in page.obj:
                    del page.obj["/AA"]
                    n += 1
                for annot in page.obj.get("/Annots", []) or []:
                    for key in ("/A", "/AA"):
                        a = annot.get(key)
                        if a is not None and (key == "/AA" or a.get("/S") in ("/JavaScript", "/Launch",
                                                                             "/SubmitForm", "/ImportData")):
                            del annot[key]
                            n += 1
            af = root.get("/AcroForm")
            if af is not None and "/XFA" in af:
                del af["/XFA"]
                n += 1
            removed["javascript_actions"] = n
        if remove_attachments:
            removed["attachments"] = len(pdf.attachments)
            for k in list(pdf.attachments.keys()):
                del pdf.attachments[k]
            for page in pdf.pages:
                annots = page.obj.get("/Annots")
                if annots is not None:
                    keep = [a for a in annots if a.get("/Subtype") != "/FileAttachment"]
                    page.obj.Annots = pikepdf.Array(keep)
        if remove_links or remove_annotations:
            cnt = 0
            for page in pdf.pages:
                annots = page.obj.get("/Annots")
                if annots is None:
                    continue
                keep = []
                for a in annots:
                    st = a.get("/Subtype")
                    if (remove_annotations and st not in ("/Widget",)) or (remove_links and st == "/Link"):
                        cnt += 1
                        continue
                    keep.append(a)
                page.obj.Annots = pikepdf.Array(keep)
            removed["annotations"] = cnt
        if remove_metadata:
            if "/Info" in pdf.trailer:
                del pdf.trailer["/Info"]
            if "/Metadata" in root:
                del root["/Metadata"]
            removed["metadata"] = True
        published = _finish(pdf, safeio.candidate_path(src, " (bersih)", out_dir))
    return _report("sanitize", [src], [published], t0, removed=removed)


# ==========================================================================
# Repair
# ==========================================================================
def repair(src, out_dir=None, password=None, progress: Progress = _noop, cancel=None) -> dict:
    """Rebuild the file with qpdf (reconstructs xref, fixes streams) then verify."""
    t0 = time.perf_counter()
    src = Path(src)
    before = verify.gate_structure(src, password)
    final = safeio.candidate_path(src, " (diperbaiki)", out_dir)
    tmp = safeio.temp_sibling(final)
    args = ["--object-streams=generate", "--compress-streams=y", "--decode-level=generalized"]
    if password:
        args.append(f"--password={password}")
    try:
        engines.run("qpdf", [*args, src, tmp], ok_codes=(0, 3), timeout=1800, cancel=cancel)
        verify_output(tmp, password)
        out = safeio.publish(tmp, final)
    except Exception:
        safeio.discard(tmp)
        raise
    after = verify.gate_structure(out, password)
    return _report("repair", [src], [out], t0, before=before.detail, after=after.detail)


# ==========================================================================
# Stamping: watermark, page numbers, header/footer
# ==========================================================================
def _visual_box(page: pikepdf.Page):
    box = page.cropbox if "/CropBox" in page.obj else page.mediabox
    llx, lly, urx, ury = [float(v) for v in box]
    rot = int(page.obj.get("/Rotate", 0)) % 360
    w, h = urx - llx, ury - lly
    if rot == 90:
        cm = (0, 1, -1, 0, llx + w, lly)
        vw, vh = h, w
    elif rot == 180:
        cm = (-1, 0, 0, -1, llx + w, lly + h)
        vw, vh = w, h
    elif rot == 270:
        cm = (0, -1, 1, 0, llx, lly + h)
        vw, vh = h, w
    else:
        cm = (1, 0, 0, 1, llx, lly)
        vw, vh = w, h
    return cm, vw, vh


def _pdf_text(s: str) -> str:
    b = s.encode("cp1252", errors="replace")
    return "(" + b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)").decode("latin-1") + ")"


def _stamp(pdf: pikepdf.Pdf, page: pikepdf.Page, ops: str, opacity: float, font: pikepdf.Object) -> None:
    """``font`` is one embedded font shared by every page of the operation (fontembed.stamp_font),
    so stamped files stay PDF/A-convertible without Ghostscript."""
    gs = pikepdf.Dictionary(Type=Name.ExtGState, ca=float(opacity), CA=float(opacity))
    fname = page.add_resource(font, Name.Font, prefix="PdfmF")
    gname = page.add_resource(gs, Name.ExtGState, prefix="PdfmG")
    cm, _, _ = _visual_box(page)
    body = f"q {' '.join(f'{v:.4f}' for v in cm)} cm {gname} gs BT {fname} " + ops + " ET Q"
    page.contents_add(pdf.make_stream(b"q"), prepend=True)
    page.contents_add(pdf.make_stream(b"Q " + body.encode("latin-1")), prepend=False)


def _rgb(hexcolor: str) -> str:
    h = (hexcolor or "#000000").lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return f"{r:.3f} {g:.3f} {b:.3f} rg"


def watermark(src, text: str, font_size: float = 48, opacity: float = 0.15, angle: float = 45,
              color: str = "#808080", pages: str = "", out_dir=None, password=None,
              progress: Progress = _noop, cancel=None) -> dict:
    import math
    t0 = time.perf_counter()
    src = Path(src)
    if not text.strip():
        raise OpError("Teks watermark kosong")
    with pdfinfo.open_pdf(src, password) as pdf:
        _guard_signed(pdf, False, "watermark")
        sel = set(parse_ranges(pages, len(pdf.pages)))
        font = fontembed.stamp_font(pdf, [text]).font
        for i, page in enumerate(pdf.pages):
            if i not in sel:
                continue
            _, vw, vh = _visual_box(page)
            tw = text_width(text, font_size)
            a = math.radians(angle)
            c, s = math.cos(a), math.sin(a)
            # centre the rotated text box on the visual page centre
            x = vw / 2 - (c * tw / 2 - s * font_size * 0.35)
            y = vh / 2 - (s * tw / 2 + c * font_size * 0.35)
            ops = (f"{font_size:.2f} Tf {_rgb(color)} {c:.5f} {s:.5f} {-s:.5f} {c:.5f} {x:.3f} {y:.3f} Tm "
                   f"{_pdf_text(text)} Tj")
            _stamp(pdf, page, ops, opacity, font)
        enc = True if pdf.is_encrypted else None
        published = _finish(pdf, safeio.candidate_path(src, " (watermark)", out_dir), encrypt=enc,
                            password=password)
    return _report("watermark", [src], [published], t0)


def page_numbers(src, fmt: str = "Halaman {n} dari {total}", position: str = "bottom-center",
                 font_size: float = 10, start: int = 1, margin_mm: float = 10, pages: str = "",
                 color: str = "#000000", out_dir=None, password=None, progress: Progress = _noop,
                 cancel=None) -> dict:
    """position: top|bottom - left|center|right. Also usable for headers/footers and Bates numbers,
    e.g. fmt='ABC{n:06d}' with start=1."""
    t0 = time.perf_counter()
    src = Path(src)
    with pdfinfo.open_pdf(src, password) as pdf:
        _guard_signed(pdf, False, "penomoran halaman")
        sel = parse_ranges(pages, len(pdf.pages))
        total = len(sel)
        m = margin_mm * 72 / 25.4
        labels = []
        for k, i in enumerate(sel):
            try:
                labels.append(fmt.format(n=start + k, total=total + start - 1, page=i + 1))
            except (KeyError, ValueError, IndexError) as e:
                raise OpError(f"Format nomor tidak valid: {e}")
        font = fontembed.stamp_font(pdf, labels).font
        for i, label in zip(sel, labels):
            page = pdf.pages[i]
            _, vw, vh = _visual_box(page)
            tw = text_width(label, font_size)
            vert, _, horiz = position.partition("-")
            x = {"left": m, "right": vw - m - tw}.get(horiz, (vw - tw) / 2)
            y = vh - m - font_size if vert == "top" else m
            ops = f"{font_size:.2f} Tf {_rgb(color)} 1 0 0 1 {x:.3f} {y:.3f} Tm {_pdf_text(label)} Tj"
            _stamp(pdf, page, ops, 1.0, font)
        enc = True if pdf.is_encrypted else None
        published = _finish(pdf, safeio.candidate_path(src, " (bernomor)", out_dir), encrypt=enc,
                            password=password)
    return _report("page_numbers", [src], [published], t0)


# ==========================================================================
# OCR and PDF/A via OCRmyPDF (MPL-2.0) - no Ghostscript needed
# ==========================================================================
def _ocrmypdf_env(model: str, ghostscript: bool = False) -> tuple[list, dict]:
    extra_path = [engines.engine("tesseract").path.parent, engines.engine("jbig2").path.parent]
    if ghostscript and engines.have("ghostscript"):
        extra_path.append(engines.engine("ghostscript").path.parent)
    return extra_path, {"TESSDATA_PREFIX": str(engines.tessdata_dir(model)), "PYTHONIOENCODING": "utf-8"}


# ISO 32000-2 Table 29 - document catalog keys. Anything else in the catalog is
# non-standard and makes OCRmyPDF's internal PDF/A validator refuse the file.
CATALOG_KEYS = {"/Type", "/Version", "/Extensions", "/Pages", "/PageLabels", "/Names", "/Dests",
                "/ViewerPreferences", "/PageLayout", "/PageMode", "/Outlines", "/Threads", "/OpenAction",
                "/AA", "/URI", "/AcroForm", "/Metadata", "/StructTreeRoot", "/MarkInfo", "/Lang",
                "/SpiderInfo", "/OutputIntents", "/PieceInfo", "/OCProperties", "/Perms", "/Legal",
                "/Requirements", "/Collection", "/NeedsRendering", "/DSS", "/AF", "/DPartRoot"}


def _pdfa_prepare(src: Path, workdir: Path) -> tuple[Path, dict]:
    """Working copy of ``src`` that PDF/A can accept without Ghostscript.

    - non-standard catalog keys are removed (viewers ignore them anyway);
    - fonts the document only names (Helvetica, Times, Courier, Arial, ...) get an embedded,
      metric-compatible Liberation subset (fontembed.embed_missing), because PDF/A requires
      every font to be embedded.
    """
    notes: dict = {}
    with pikepdf.open(src) as pdf:
        bad = [str(k) for k in pdf.Root.keys() if str(k) not in CATALOG_KEYS]
        for k in bad:
            del pdf.Root[k]
        # /OpenAction only sets the page/zoom shown on opening. PDF/A allows a plain destination, but the
        # internal validator cannot check actions and refuses the file, so the working copy drops it.
        opened = pdf.Root.get("/OpenAction")
        if opened is not None:
            kind = str(opened.get("/S", "action")).lstrip("/") if isinstance(opened, pikepdf.Dictionary) \
                else "tujuan halaman"
            notes["open_action_removed"] = kind
            del pdf.Root.OpenAction
        fonts = fontembed.embed_missing(pdf)
        if fonts["skipped"]:
            notes["fonts_not_embeddable"] = fonts["skipped"]
        if not bad and not fonts["embedded"] and opened is None:
            return src, notes
        out = workdir / "pdfa_input.pdf"
        pdf.save(out)
    if bad:
        notes["catalog_keys_removed"] = bad
    if fonts["embedded"]:
        notes.update(fonts_embedded=fonts["embedded"], font_pages=fonts["pages"], font_bytes=fonts["bytes"])
    return out, notes


def _verify_substitution(src: Path, out: Path, notes: dict, progress: Progress, cancel) -> str | None:
    """Readability check (same G4 as compression: two OCR models + SSIM) for pages whose look may have
    changed: pages using a substituted font, or every page when Ghostscript rewrote the file."""
    if notes.get("pdfa_backend") == "ghostscript":
        pages = list(range(len(verify.page_texts(src))))
    else:
        pages = notes.get("font_pages") or []
    if not pages:
        return None
    from .compress import PageVerifier
    progress(0.8, f"Memeriksa keterbacaan {len(pages)} halaman setelah penggantian font")
    # numeric_values: substituted glyphs stay crisp vectors, so the risk is a wrong mapping (changed digits
    # or separators), not degraded letters inside codes - see verify.numeric_values
    v = PageVerifier(src, None, "ind+eng", "fast", 0.01, 0.97, cancel, tokens=verify.numeric_values)
    gate = v.gate({p + 1: r for p, r in v.check(out, pages).items()})
    if not gate.passed:
        raise OpError(f"Hasil ditolak karena tampilan teks berubah: {gate.detail}")
    return gate.detail


def _ocrmypdf(src: Path, tmp: Path, args: list, *, model: str, pdfa: bool, timeout: float, cancel) -> dict:
    """Run OCRmyPDF in an isolated child process.

    For PDF/A the permissive internal backend is tried first; if its validator cannot
    confirm conformance and Ghostscript (optional, AGPL) is installed, retry with it.
    Returns notes for the report."""
    notes: dict = {}
    cmd = engines.python_module_cmd("ocrmypdf")
    with tempfile.TemporaryDirectory(prefix="pdfm-ocr-") as td:
        inp = src
        if pdfa:
            inp, prep = _pdfa_prepare(src, Path(td))
            notes.update(prep)
        backends = ["internal", "ghostscript"] if pdfa and engines.have("ghostscript") else \
            (["internal"] if pdfa else [None])
        last_err = ""
        for backend in backends:
            a = list(args) + (["--pdfa-backend", backend] if backend else [])
            extra_path, env = _ocrmypdf_env(model, ghostscript=backend == "ghostscript")
            safeio.discard(tmp)
            cp = engines.run(cmd[0], [*cmd[1:], *a, inp, tmp], timeout=timeout, memory_mb=8192,
                             extra_path=extra_path, extra_env=env, cancel=cancel, ok_codes=(0, 6, 10))
            err = cp.stderr.decode("utf-8", errors="replace")
            if cp.returncode == 0 and tmp.exists():
                if backend:
                    notes["pdfa_backend"] = backend
                return notes
            last_err = err
            if cp.returncode != 10:
                break
        lines = [ln for ln in last_err.strip().splitlines() if ln.strip()]
        if "PdfaConversionFailedError" in last_err:
            detail = next((ln.strip() for ln in lines if "[" in ln and "]" in ln), lines[-1] if lines else "")
            skipped = notes.get("fonts_not_embeddable") or {}
            fonts = (f" Font tanpa pengganti yang setara: {', '.join(list(skipped)[:5])}." if skipped else "")
            if "PDF/A-1" in detail and any(k in detail for k in ("/CA", "/ca", "/SMask", "ransparen")):
                raise OpError("Konversi PDF/A-1 gagal: PDF/A-1 tidak mengizinkan transparansi, misalnya "
                              "watermark semi-transparan atau gambar dengan latar transparan. Pilih PDF/A-2 "
                              f"atau PDF/A-3, yang mengizinkannya. ({detail})")
            raise OpError("Konversi PDF/A gagal: struktur PDF ini tidak bisa dipastikan sesuai PDF/A "
                          f"({detail}).{fonts} " + ("" if engines.have("ghostscript") else
                                                    "Pasang Ghostscript (opsional) untuk konversi yang lebih agresif."))
        if "PriorOcrFoundError" in last_err or cp.returncode == 6:
            raise OpError("PDF sudah berisi teks. Pilih mode 'redo' (ulang OCR) atau 'force'.")
        raise OpError(f"OCRmyPDF tidak menghasilkan file: {lines[-1] if lines else 'tanpa pesan'}")


def ocr(src, lang: str = "ind+eng", mode: str = "skip", pdfa: bool = False, deskew: bool = False,
        rotate_pages: bool = False, model: str = "best", out_dir=None, password=None,
        allow_signed: bool = False, progress: Progress = _noop, cancel=None) -> dict:
    """Searchable PDF. mode: skip (only pages without text) | redo (replace old OCR) | force (rasterise)."""
    t0 = time.perf_counter()
    src = Path(src)
    if password:
        raise OpError("Buka proteksi password terlebih dahulu sebelum OCR")
    langs = engines.tesseract_languages(model)
    for l in lang.split("+"):
        if l not in langs:
            raise OpError(f"Bahasa OCR '{l}' tidak tersedia (tersedia: {', '.join(langs)})")
    final = safeio.candidate_path(src, " (OCR)", out_dir)
    tmp = safeio.temp_sibling(final)
    import os
    args = ["--mode", mode, "-l", lang, "--rasterizer", "pypdfium", "--output-type", "pdfa-2" if pdfa else "pdf",
            "-O", "1", "-j", str(max(1, (os.cpu_count() or 2) - 1)), "--tesseract-timeout", "300"]
    if deskew:
        args.append("--deskew")
    if rotate_pages:
        args.append("--rotate-pages")
    if allow_signed:
        args.append("--invalidate-digital-signatures")
    progress(0.05, "OCR berjalan (Tesseract)")
    try:
        notes = _ocrmypdf(src, tmp, args, model=model, pdfa=pdfa, timeout=4 * 3600, cancel=cancel)
        verify_output(tmp)
        g3 = verify.gate_render(src, tmp, check_geometry=True)
        if not g3.passed:
            raise OpError(g3.detail)
        check = _verify_substitution(src, tmp, notes, progress, cancel) if pdfa else None
        if check:
            notes["readability"] = check
        out = safeio.publish(tmp, final)
    except engines.EngineError as e:
        safeio.discard(tmp)
        msg = e.stderr
        if "DigitalSignatureError" in msg or "digital signature" in msg.lower():
            raise OpError("PDF bertanda tangan digital; OCR akan membatalkan tanda tangan.") from e
        if "PriorOcrFoundError" in msg or "page already has text" in msg:
            raise OpError("PDF sudah berisi teks. Pilih mode 'redo' (ulang OCR) atau 'force'.") from e
        if "EncryptedPdfError" in msg:
            raise OpError("PDF terenkripsi; buka proteksi dulu.") from e
        raise OpError(f"OCR gagal: {msg.strip().splitlines()[-1] if msg.strip() else e}") from e
    except Exception:
        safeio.discard(tmp)
        raise
    texts = verify.page_texts(out)
    notes.pop("font_pages", None)
    return _report("ocr", [src], [out], t0, chars=sum(len(t) for t in texts),
                   pages_with_text=sum(1 for t in texts if t.strip()), pages=len(texts), pdfa=pdfa, **notes)


def to_pdfa(src, level: str = "2", out_dir=None, password=None, progress: Progress = _noop, cancel=None) -> dict:
    t0 = time.perf_counter()
    src = Path(src)
    if password:
        raise OpError("PDF/A tidak boleh terenkripsi; buka proteksi dulu")
    final = safeio.candidate_path(src, f" (PDF-A{level})", out_dir)
    tmp = safeio.temp_sibling(final)
    if level not in ("1", "2", "3"):
        raise OpError("Level PDF/A harus 1, 2, atau 3")
    args = ["--ocr-engine", "none", "--output-type", f"pdfa-{level}", "--rasterizer", "pypdfium", "-O", "0",
            "--mode", "skip"]
    try:
        notes = _ocrmypdf(src, tmp, args, model="fast", pdfa=True, timeout=3600, cancel=cancel)
        verify_output(tmp)
        g = verify.gate_render(src, tmp, check_geometry=True)
        if not g.passed:
            raise OpError(g.detail)
        gt = verify.gate_text(src, tmp)
        if not gt.passed:
            raise OpError(f"Teks berubah setelah konversi PDF/A: {gt.detail}")
        check = _verify_substitution(src, tmp, notes, progress, cancel)
        if check:
            notes["readability"] = check
        out = safeio.publish(tmp, final)
    except engines.EngineError as e:
        safeio.discard(tmp)
        raise OpError(f"Konversi PDF/A gagal: {e.stderr.strip().splitlines()[-1] if e.stderr.strip() else e}") from e
    except Exception:
        safeio.discard(tmp)
        raise
    notes.pop("font_pages", None)
    return _report("to_pdfa", [src], [out], t0, level=level, **notes,
                   note="Kesesuaian PDF/A diperiksa validator OCRmyPDF/pikepdf; validasi formal veraPDF "
                        "belum disertakan.")
