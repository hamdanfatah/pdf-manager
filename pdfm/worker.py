"""Worker process: runs exactly one operation, isolated from the GUI.

A crash inside native code (PDFium, qpdf, OpenCV...) or an out-of-memory
condition only kills this process; the GUI reports it and stays alive.

Protocol - UTF-8 JSON, one object per line:
  stdin   (then EOF) : {"op": "...", "params": {...}, "cancel_event": "Local\\\\pdfm-..."}
  cancellation       : the parent sets the named Win32 event ``cancel_event``
  stdout             : {"event": "progress", "f": 0.42, "msg": "..."}
                       {"event": "thumb" | "doc", ...}          (operation specific)
                       {"event": "result", "report": {...}}
                       {"event": "error", "code": "...", "message": "...", "trace": "..."}
Anything a library prints is redirected to stderr so it can never corrupt the protocol.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import traceback


def main() -> int:
    proto = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8", newline="\n")
    sys.stdout = sys.stderr
    lock = threading.Lock()

    def send(obj: dict) -> None:
        line = json.dumps(obj, ensure_ascii=False, default=str)
        with lock:
            proto.write(line + "\n")
            proto.flush()

    raw = sys.stdin.buffer.read()  # the parent writes one request and closes the pipe
    try:
        job = json.loads(raw.decode("utf-8"))
        op, params = job["op"], job.get("params") or {}
    except Exception as e:  # malformed request
        send({"event": "error", "code": "internal", "message": f"Permintaan job tidak valid: {e}", "trace": ""})
        return 2

    cancel = threading.Event()
    if job.get("cancel_event"):
        from pdfm.winjob import CancelEvent
        try:
            ev = CancelEvent(job["cancel_event"], create=False)

            def watcher() -> None:
                if ev.wait():
                    cancel.set()
            threading.Thread(target=watcher, daemon=True, name="cancel-watcher").start()
        except OSError:
            pass  # no cancellation channel; the parent can still terminate the job object

    last = {"t": 0.0, "msg": None}

    def progress(f: float, msg: str) -> None:
        now = time.monotonic()
        if msg != last["msg"] or now - last["t"] >= 0.15:
            last.update(t=now, msg=msg)
            send({"event": "progress", "f": round(max(0.0, min(1.0, float(f))), 4), "msg": msg})

    try:
        from pdfm import api
    except Exception as e:
        send({"event": "error", "code": "internal", "message": f"Gagal memuat engine: {e}",
              "trace": traceback.format_exc()[-6000:]})
        return 3
    try:
        report = api.dispatch(op, params, progress=progress, cancel=cancel, emit=send)
        send({"event": "result", "report": report})
    except BaseException as e:  # noqa: BLE001 - every failure must reach the GUI
        code, msg = api.classify_error(e)
        send({"event": "error", "code": code, "message": msg, "file": getattr(e, "file", None),
              "trace": traceback.format_exc()[-6000:]})
        if code == "internal":
            traceback.print_exc()
    return 0


if __name__ == "__main__":
    sys.exit(main())
