"""User settings and job history, stored under %LOCALAPPDATA%\\PDF Manager.

Nothing leaves the computer: no telemetry, no network access.
Passwords are never written to disk (see ``api.redact``).
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from . import APP_NAME

DEFAULTS = {
    "out_dir_mode": "same",      # 'same' = next to the source file, 'custom' = out_dir
    "out_dir": "",
    "compress_mode": "balanced",
    "ocr_lang": "ind+eng",
    "ocr_model": "best",
    "use_ghostscript": False,
    "theme": "system",           # system | light | dark
    # reader comfort (ui/reader.js)
    "reader_paper": "normal",    # normal | sepia | night | dim
    "reader_brightness": 100,    # %, 40-100
    "reader_warmth": 0,          # %, 0-100 (less blue light)
    "reader_layout": "single",   # single | double | cover (two pages, first alone)
    "reader_fit": "width",       # width | page | custom
    "reader_zoom": 100,          # % when fit is custom
    "reader_gap": 12,            # px between pages
    "reader_ruler_h": 46,        # px, reading ruler band height
    "reader_scroll_speed": 40,   # px/s auto-scroll
    "reader_break_on": False,    # 20-20-20 reminder
    "reader_break_min": 20,      # minutes of reading between reminders
    "reader_remember": True,     # reopen documents at the last position
    "editor_signature": "",      # a drawn signature, kept only when the user ticks "remember" (JSON strokes)
    "print_printer": "",         # printer chosen last ('' = the Windows default printer)
    "print_opts": "",            # print options used last (JSON); page range and copies are not kept
}
HISTORY_LIMIT = 300
READER_DOCS_LIMIT = 300


def data_dir() -> Path:
    base = os.environ.get("PDFM_DATA") or os.path.join(
        os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local"), APP_NAME)
    p = Path(base)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


class Settings:
    def __init__(self, path: Path | None = None):
        self.path = path or data_dir() / "settings.json"
        self._lock = threading.Lock()
        self.values = dict(DEFAULTS)
        try:
            stored = json.loads(self.path.read_text(encoding="utf-8"))
            self.values.update({k: v for k, v in stored.items() if k in DEFAULTS})
        except (OSError, ValueError):
            pass

    def update(self, changes: dict) -> dict:
        with self._lock:
            for k, v in (changes or {}).items():
                if k not in DEFAULTS:
                    continue
                want = type(DEFAULTS[k])
                if want is int and isinstance(v, float) and v.is_integer():
                    v = int(v)                   # JavaScript numbers arrive as float sometimes
                if isinstance(v, want) and not (want is int and isinstance(v, bool)):
                    self.values[k] = v
            _atomic_write(self.path, json.dumps(self.values, indent=2, ensure_ascii=False))
            return dict(self.values)

    def out_dir(self) -> str | None:
        if self.values["out_dir_mode"] == "custom" and self.values["out_dir"] and Path(self.values["out_dir"]).is_dir():
            return self.values["out_dir"]
        return None


class History:
    """One JSON file per finished job; the newest ``HISTORY_LIMIT`` are kept."""

    def __init__(self, folder: Path | None = None):
        self.folder = folder or data_dir() / "history"
        self.folder.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def add(self, record: dict) -> None:
        with self._lock:
            _atomic_write(self.folder / f"{record['id']}.json", json.dumps(record, ensure_ascii=False, default=str))
            files = sorted(self.folder.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
            for old in files[HISTORY_LIMIT:]:
                try:
                    old.unlink()
                except OSError:
                    pass

    def list(self, limit: int = 100) -> list[dict]:
        out = []
        files = sorted(self.folder.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        for f in files[:limit]:
            try:
                out.append(json.loads(f.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
        return out

    def clear(self) -> int:
        n = 0
        with self._lock:
            for f in self.folder.glob("*.json"):
                try:
                    f.unlink()
                    n += 1
                except OSError:
                    pass
        return n


class ReaderStore:
    """Where each document was left, personal bookmarks and the recent list (reader.json).

    Local only, like the recent list of any viewer; the user can clear it in Settings. A document
    is keyed by its full path (case-insensitive on Windows). Nothing is written into the PDF."""

    FIELDS = {"page": int, "offset": float, "zoom": int, "fit": str, "layout": str, "rot": int}

    def __init__(self, path: Path | None = None):
        self.path = path or data_dir() / "reader.json"
        self._lock = threading.Lock()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.docs: dict = data.get("docs", {}) if isinstance(data, dict) else {}
        except (OSError, ValueError):
            self.docs = {}

    @staticmethod
    def key(path: str) -> str:
        return os.path.normcase(os.path.abspath(str(path)))

    def get(self, path: str) -> dict:
        with self._lock:
            return dict(self.docs.get(self.key(path), {}))

    def save(self, path: str, state: dict) -> dict:
        k = self.key(path)
        with self._lock:
            rec = dict(self.docs.get(k, {}))
            for f, typ in self.FIELDS.items():
                v = (state or {}).get(f)
                if isinstance(v, (int, float)) and not isinstance(v, bool) and typ in (int, float):
                    rec[f] = typ(v)
                elif isinstance(v, str) and typ is str:
                    rec[f] = v[:20]
            if isinstance((state or {}).get("bookmarks"), list):
                marks = []
                for b in state["bookmarks"][:500]:
                    if isinstance(b, dict) and isinstance(b.get("page"), int):
                        marks.append({"page": b["page"], "label": str(b.get("label") or "")[:200],
                                      "created": str(b.get("created") or now_iso())[:20]})
                rec["bookmarks"] = marks
            if isinstance((state or {}).get("pages"), int):
                rec["pages"] = state["pages"]
            rec["path"], rec["name"], rec["opened"] = str(path), Path(str(path)).name, now_iso()
            self.docs[k] = rec
            if len(self.docs) > READER_DOCS_LIMIT:
                for old in sorted(self.docs, key=lambda x: self.docs[x].get("opened", ""))[:len(self.docs) - READER_DOCS_LIMIT]:
                    del self.docs[old]
            self._write()
            return dict(rec)

    def recent(self, limit: int = 20) -> list[dict]:
        with self._lock:
            items = sorted(self.docs.values(), key=lambda r: r.get("opened", ""), reverse=True)[:limit]
        out = []
        for r in items:
            out.append({**{k: r.get(k) for k in ("path", "name", "page", "pages", "opened")},
                        "exists": Path(str(r.get("path", ""))).is_file(), "marks": len(r.get("bookmarks", []))})
        return out

    def forget(self, path: str | None = None) -> int:
        with self._lock:
            if path is None:
                n = len(self.docs)
                self.docs = {}
            else:
                n = 1 if self.docs.pop(self.key(path), None) is not None else 0
            self._write()
            return n

    def _write(self) -> None:
        _atomic_write(self.path, json.dumps({"docs": self.docs}, ensure_ascii=False))


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")
