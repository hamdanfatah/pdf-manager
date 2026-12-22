"""Desktop GUI: pywebview (Microsoft Edge WebView2) + the HTML/CSS/JS in ../ui.

The page is injected as a string (no local web server, no file:// access) and a
Content-Security-Policy forbids every network request. The page talks to Python
only through ``Bridge`` (``window.pywebview.api.*``); all PDF work happens in
isolated worker processes managed by ``JobManager``.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

from . import APP_NAME, __version__, engines
from .jobs import JobManager
from .settings import History, ReaderStore, Settings, data_dir

UI_DIR = Path(__file__).resolve().parent.parent / "ui"
OPENABLE = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".txt", ".json", ".docx", ".doc", ".rtf", ".odt"}
PDF_TYPES = ("Dokumen PDF (*.pdf)",)
IMAGE_TYPES = ("Gambar (*.jpg;*.jpeg;*.png;*.tif;*.tiff;*.bmp;*.gif;*.webp)",)
WORD_TYPES = ("Dokumen Word (*.docx;*.doc;*.docm;*.dotx;*.dotm;*.rtf;*.odt)",)


def build_html() -> str:
    """index.html with every local stylesheet and script inlined (the page has no file access)."""
    import re
    html = (UI_DIR / "index.html").read_text(encoding="utf-8")

    def css(m):
        return "<style>\n" + (UI_DIR / m.group(1)).read_text(encoding="utf-8") + "\n</style>"

    def js(m):
        return "<script>\n" + (UI_DIR / m.group(1)).read_text(encoding="utf-8") + "\n</script>"
    html = re.sub(r'<link rel="stylesheet" href="([\w.-]+\.css)">', css, html)
    html = re.sub(r'<script src="([\w.-]+\.js)"></script>', js, html)
    return html


def _office_status() -> dict:
    """Word / LibreOffice presence (registry lookups only; never starts Word)."""
    try:
        from . import office
        return office.status()
    except Exception:  # noqa: BLE001 - the GUI must start even if this lookup fails
        return {"word": False, "word_version": "", "libreoffice": ""}


class Bridge:
    """Methods callable from JavaScript. Attributes start with '_' so pywebview does not expose them."""

    def __init__(self, open_path: str | None = None) -> None:
        from .render import Reader
        self._window = None
        self._settings = Settings()
        self._history = History()
        self._jobs = JobManager(self._push, self._history)
        self._push_lock = threading.Lock()
        self._reader = Reader()
        self._rstore = ReaderStore()
        self._open_path = open_path
        self._unsaved = False

    # ------------------------------------------------------------ plumbing
    def _push(self, event: dict) -> None:
        if self._window is None:
            return
        payload = json.dumps(event, ensure_ascii=True, default=str)
        with self._push_lock:
            try:
                self._window.evaluate_js(f"window.PDFM && PDFM.onEvent({payload})")
            except Exception:
                pass

    # ------------------------------------------------------------ JS API
    def init(self) -> dict:
        return {
            "app": APP_NAME, "version": __version__,
            "settings": self._settings.values,
            "ghostscript": engines.have("ghostscript"),
            "languages": {m: engines.tesseract_languages(m) for m in ("best", "fast")},
            "engines_ok": all(engines.have(n) for n in ("qpdf", "tesseract", "jbig2")),
            "missing_engines": [n for n in ("qpdf", "tesseract", "jbig2") if not engines.have(n)],
            "data_dir": str(data_dir()),
            "active": self._jobs.active(),
            "office": _office_status(),
            "open": self._open_path,
        }

    def pick_files(self, kind: str = "pdf", multiple: bool = True) -> list[str]:
        import webview
        types = {"image": IMAGE_TYPES, "word": WORD_TYPES}.get(kind, PDF_TYPES)
        res = self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=bool(multiple),
                                              file_types=types)
        return [str(p) for p in (res or [])]

    def pick_folder(self) -> str | None:
        import webview
        res = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return str(res[0]) if res else None

    def pick_save(self, name: str = "dokumen.pdf", folder: str = "") -> str | None:
        """Save-as dialog (Windows asks before replacing a file); None when cancelled."""
        import webview
        res = self._window.create_file_dialog(webview.FileDialog.SAVE, directory=str(folder or ""),
                                              save_filename=str(name or "dokumen.pdf"), file_types=PDF_TYPES)
        if isinstance(res, (list, tuple)):
            res = res[0] if res else None
        if not res:
            return None
        path = Path(str(res))
        return str(path if path.suffix.lower() == ".pdf" else path.with_suffix(".pdf"))

    def stat(self, paths: list) -> list[dict]:
        out = []
        for p in paths or []:
            path = Path(str(p))
            try:
                st = path.stat()
                out.append({"path": str(path), "name": path.name, "size": st.st_size, "exists": path.is_file(),
                            "ext": path.suffix.lower()})
            except OSError:
                out.append({"path": str(path), "name": path.name, "size": 0, "exists": False,
                            "ext": path.suffix.lower()})
        return out

    def submit(self, op: str, params: dict, title: str = "", lane: str = "batch", group: str = "") -> str:
        params = dict(params or {})
        if "out_dir" in params and not params["out_dir"]:
            custom = self._settings.out_dir()
            if custom:
                params["out_dir"] = custom
            else:
                del params["out_dir"]
        return self._jobs.submit(op, params, title=title, lane=lane, group=group)

    def cancel(self, job_id: str) -> bool:
        return self._jobs.cancel(job_id)

    def update_settings(self, changes: dict) -> dict:
        return self._settings.update(changes)

    def history(self, limit: int = 100) -> list[dict]:
        return self._history.list(int(limit))

    def clear_history(self) -> int:
        return self._history.clear()

    def open_path(self, path: str) -> bool:
        p = Path(str(path))
        if p.is_dir() or (p.is_file() and p.suffix.lower() in OPENABLE):
            os.startfile(str(p))  # noqa: S606 - only folders and document/image types
            return True
        return False

    def reveal(self, path: str) -> bool:
        p = Path(str(path))
        if p.exists():
            subprocess.Popen(["explorer.exe", "/select,", str(p)])
            return True
        if p.parent.is_dir():
            os.startfile(str(p.parent))
            return True
        return False

    def open_data_dir(self) -> bool:
        os.startfile(str(data_dir()))
        return True

    # ------------------------------------------------------------ reader
    def view_open(self, path: str, password: str | None = None) -> dict:
        from .render import RenderError
        try:
            info = self._reader.open(str(path), password or None)
        except RenderError as e:
            return {"ok": False, "code": e.code, "message": str(e)}
        state = self._rstore.get(str(path))
        if not self._settings.values.get("reader_remember", True):
            state = {"bookmarks": state.get("bookmarks", [])}
        return {"ok": True, **info, "path": str(path), "name": Path(str(path)).name, "state": state}

    def view_call(self, doc: str, op: str, params: dict | None = None) -> dict:
        from .render import RenderError
        try:
            return {"ok": True, **self._reader.call(str(doc), str(op), params or {})}
        except RenderError as e:
            return {"ok": False, "code": e.code, "message": str(e)}

    def view_close(self, doc: str) -> bool:
        return self._reader.close(str(doc))

    def view_save(self, path: str, state: dict) -> dict:
        return self._rstore.save(str(path), state or {})

    def view_recent(self, limit: int = 20) -> list[dict]:
        return self._rstore.recent(int(limit))

    def view_forget(self, path: str | None = None) -> int:
        return self._rstore.forget(path)

    def set_unsaved(self, flag: bool) -> bool:
        """The editor has changes that are not in any file yet; closing the window asks first."""
        self._unsaved = bool(flag)
        return True

    def fullscreen(self) -> bool:
        self._window.toggle_fullscreen()
        return True

    def open_url(self, url: str) -> bool:
        """Links inside a PDF: only web and mail addresses, after the page asked the user."""
        import webbrowser
        from urllib.parse import urlparse
        u = str(url or "").strip()
        if urlparse(u).scheme.lower() not in ("http", "https", "mailto") or len(u) > 4000:
            return False
        webbrowser.open(u)
        return True

    # ------------------------------------------------------------ window events
    def _on_drop(self, event: dict) -> None:
        files = (event.get("dataTransfer") or {}).get("files") or []
        paths = [f.get("pywebviewFullPath") for f in files if f.get("pywebviewFullPath")]
        if paths:
            self._push({"type": "drop", "paths": paths})

    def _bind(self) -> None:
        from webview.dom import DOMEventHandler
        doc = self._window.dom.document
        doc.events.dragover += DOMEventHandler(lambda e: None, prevent_default=True, debounce=200)
        doc.events.drop += DOMEventHandler(self._on_drop, prevent_default=True)

    def _on_closing(self) -> bool:
        if self._unsaved and not self._window.create_confirmation_dialog(
                "Suntingan belum disimpan",
                "Ada suntingan PDF yang belum disimpan ke file baru. Keluar sekarang akan membuangnya "
                "(file asli tidak berubah). Keluar?"):
            return False
        if self._jobs.busy():
            ok = self._window.create_confirmation_dialog(
                "Proses masih berjalan",
                "Masih ada pekerjaan yang berjalan atau mengantre. Keluar sekarang akan membatalkannya "
                "(file asli tidak berubah). Keluar?")
            if not ok:
                return False
        self._jobs.shutdown()
        self._reader.shutdown()
        return True


def main(open_path: str | None = None) -> int:
    import webview
    bridge = Bridge(open_path)
    window = webview.create_window(
        f"{APP_NAME} {__version__}", html=build_html(), js_api=bridge, width=1280, height=840,
        min_size=(980, 640), background_color="#F6F7F9", text_select=True)
    bridge._window = window
    window.events.loaded += bridge._bind
    window.events.closing += bridge._on_closing
    debug = os.environ.get("PDFM_DEBUG") == "1"
    icon = UI_DIR / "pdfmanager.ico"   # window and taskbar icon (otherwise pythonw's)
    webview.start(gui="edgechromium", debug=debug, private_mode=True,
                  storage_path=str(data_dir() / "webview"), icon=str(icon) if icon.is_file() else None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
