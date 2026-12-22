"""Operation registry: the single entry point used by the worker, the CLI and tests.

``dispatch(op, params, progress, cancel, emit)`` validates parameter names against
the operation's signature, checks that input files exist, runs the operation and
returns its JSON-serialisable report. Errors are mapped to stable codes so that
the GUI can react (e.g. ask for a password) without parsing messages.
"""
from __future__ import annotations

import base64
import inspect
import io
import os
import threading
from pathlib import Path
from typing import Callable

from . import compress, edit, engines, office, ops, pdfinfo, printing

Progress = Callable[[float, str], None]
Emit = Callable[[dict], None]


class ParamError(ValueError):
    pass


# --------------------------------------------------------------------------
# operations that are not in ops.py / compress.py
# --------------------------------------------------------------------------
def info(src, password: str | None = None, progress: Progress | None = None, cancel=None) -> dict:
    pre = pdfinfo.preflight(src, password)
    if pre.get("needs_password"):
        raise pdfinfo.PasswordRequired("PDF ini terkunci password")
    return {"operation": "info", "status": "ok", "info": pre}


def thumbnails(src, password: str | None = None, width: int = 180, progress: Progress | None = None,
               cancel=None, emit: Emit | None = None) -> dict:
    """Stream small JPEG previews of every page as ``thumb`` events."""
    import pypdfium2 as pdfium
    width = max(60, min(int(width), 600))
    doc = pdfium.PdfDocument(str(src), password=password)
    try:
        n = len(doc)
        if emit:
            emit({"event": "doc", "pages": n})
        for i in range(n):
            if cancel is not None and cancel.is_set():
                raise engines.Cancelled("dibatalkan")
            page = doc[i]
            w, h = page.get_size()
            rot = page.get_rotation()
            vw = h if rot in (90, 270) else w
            pil = page.render(scale=width / max(1.0, vw), may_draw_forms=True).to_pil().convert("RGB")
            page.close()
            buf = io.BytesIO()
            pil.save(buf, "JPEG", quality=70)
            if emit:
                emit({"event": "thumb", "page": i, "w": pil.width, "h": pil.height, "rotation": rot,
                      "data": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()})
            if progress:
                progress((i + 1) / n, f"Pratinjau halaman {i + 1}/{n}")
    finally:
        doc.close()
    return {"operation": "thumbnails", "status": "ok", "pages": n}


def image_preview(src, remove_bg: bool = False, max_px: int = 900, progress: Progress | None = None,
                  cancel=None) -> dict:
    """Preview of an image for the editor (same processing as when it is embedded)."""
    from . import edit
    im = edit.load_image(Path(src), bool(remove_bg))
    w, h = im.size
    im.thumbnail((max(64, min(int(max_px), 1600)),) * 2)
    buf = io.BytesIO()
    alpha = im.mode == "RGBA"
    if alpha:                                   # transparency needs PNG; a photo is far smaller as JPEG
        im.save(buf, "PNG", compress_level=3)
    else:
        im.convert("RGB").save(buf, "JPEG", quality=85)
    return {"operation": "image_preview", "status": "ok", "w": w, "h": h, "alpha": alpha,
            "data": f"data:image/{'png' if alpha else 'jpeg'};base64," + base64.b64encode(buf.getvalue()).decode()}


def engine_versions(progress: Progress | None = None, cancel=None) -> dict:
    v = dict(engines.versions())
    v["languages_best"] = engines.tesseract_languages("best")
    v["languages_fast"] = engines.tesseract_languages("fast")
    v["ghostscript_available"] = engines.have("ghostscript")
    return {"operation": "engine_versions", "status": "ok", "versions": v}


# --------------------------------------------------------------------------
# registry
# --------------------------------------------------------------------------
def office_status(progress: Progress | None = None, cancel=None) -> dict:
    """Which Office engines this PC has (Word, LibreOffice); the built-in PDF -> Word needs neither."""
    return office.status()


def printers(progress: Progress | None = None, cancel=None) -> dict:
    """Installed printers and the Windows default (a worker: drivers are native code)."""
    names = printing.list_printers()
    return {"operation": "printers", "status": "ok", "printers": names, "default": printing.default_printer(),
            "only": os.environ.get("PDFM_PRINT_ONLY")}


def printer_info(printer: str, paper: int = 0, progress: Progress | None = None, cancel=None) -> dict:
    return {"operation": "printer_info", "status": "ok", **printing.printer_info(printer, int(paper or 0))}


OPERATIONS: dict[str, Callable] = {
    "compress": compress.compress,
    "merge": ops.merge,
    "split": ops.split,
    "organize": ops.organize,
    "rotate": ops.rotate,
    "delete_pages": ops.delete_pages,
    "extract_pages": ops.extract_pages,
    "reverse": ops.reverse,
    "images_to_pdf": ops.images_to_pdf,
    "pdf_to_images": ops.pdf_to_images,
    "extract_text": ops.extract_text,
    "extract_images": ops.extract_images,
    "protect": ops.protect,
    "unprotect": ops.unprotect,
    "get_metadata": ops.get_metadata,
    "set_metadata": ops.set_metadata,
    "sanitize": ops.sanitize,
    "repair": ops.repair,
    "watermark": ops.watermark,
    "page_numbers": ops.page_numbers,
    "ocr": ops.ocr,
    "to_pdfa": ops.to_pdfa,
    "info": info,
    "thumbnails": thumbnails,
    "engine_versions": engine_versions,
    "pdf_to_word": office.pdf_to_word,
    "word_to_pdf": office.word_to_pdf,
    "office_status": office_status,
    "edit_pdf": edit.edit_pdf,
    "image_preview": image_preview,
    "printers": printers,
    "printer_info": printer_info,
    "print_pdf": printing.print_pdf,
    "impose_pdf": printing.impose_pdf,
}

# parameters that hold input paths (validated to exist) and secrets (never logged)
INPUT_KEYS = ("src", "inputs")
SECRET_KEYS = ("password", "passwords", "user_password", "owner_password")
_INTERNAL = {"progress", "cancel", "emit"}


def signature(op: str) -> dict:
    fn = OPERATIONS[op]
    return {name: (None if p.default is inspect.Parameter.empty else p.default)
            for name, p in inspect.signature(fn).parameters.items() if name not in _INTERNAL}


def redact(params: dict) -> dict:
    """Copy of ``params`` safe to store or log."""
    out = {}
    for k, v in params.items():
        if k in SECRET_KEYS:
            out[k] = "***" if v else v
        else:
            out[k] = v
    return out


def _check_inputs(params: dict) -> None:
    paths = []
    if "src" in params:
        paths.append(params["src"])
    if "inputs" in params:
        if not isinstance(params["inputs"], list):
            raise ParamError("'inputs' harus berupa daftar file")
        paths.extend(params["inputs"])
    for p in paths:
        if not isinstance(p, (str, Path)) or not str(p).strip():
            raise ParamError("Path file tidak valid")
        if not Path(p).is_file():
            raise ParamError(f"File tidak ditemukan: {p}")


def dispatch(op: str, params: dict, progress: Progress | None = None, cancel: threading.Event | None = None,
             emit: Emit | None = None) -> dict:
    if op not in OPERATIONS:
        raise ParamError(f"Operasi tidak dikenal: {op}")
    fn = OPERATIONS[op]
    sig = inspect.signature(fn).parameters
    unknown = set(params) - (set(sig) - _INTERNAL)
    if unknown:
        raise ParamError(f"Parameter tidak dikenal untuk {op}: {', '.join(sorted(unknown))}")
    missing = [n for n, p in sig.items() if p.default is inspect.Parameter.empty and n not in params
               and n not in _INTERNAL]
    if missing:
        raise ParamError(f"Parameter wajib belum diisi untuk {op}: {', '.join(missing)}")
    _check_inputs(params)
    kwargs = dict(params)
    if "progress" in sig and progress is not None:
        kwargs["progress"] = progress
    if "cancel" in sig:
        kwargs["cancel"] = cancel
    if "emit" in sig:
        kwargs["emit"] = emit
    return fn(**kwargs)


def classify_error(exc: BaseException) -> tuple[str, str]:
    """(code, user message) for an exception raised by an operation."""
    if isinstance(exc, pdfinfo.PasswordRequired):
        name = Path(exc.file).name if getattr(exc, "file", None) else "PDF ini"
        return "password", f"{name} terkunci password (atau password salah)."
    if isinstance(exc, engines.Cancelled):
        return "cancelled", "Dibatalkan."
    if isinstance(exc, engines.EngineTimeout):
        return "timeout", str(exc)
    if isinstance(exc, (ops.OpError, compress.CompressError, ParamError, office.OfficeError, edit.EditError,
                        printing.PrintError)):
        return "user", str(exc)
    if isinstance(exc, MemoryError):
        return "memory", "Memori tidak cukup untuk memproses file ini."
    if isinstance(exc, FileNotFoundError):
        return "user", f"File tidak ditemukan: {exc}"
    if isinstance(exc, PermissionError):
        return "user", f"Akses ditolak (file sedang dibuka program lain?): {exc}"
    if isinstance(exc, engines.EngineError):
        return "engine", str(exc)
    name = type(exc).__name__
    if "Password" in name or (name == "PdfiumError" and "password" in str(exc).lower()):
        return "password", "PDF ini terkunci password (atau password salah)."
    return "internal", f"{name}: {exc}"
