"""Job manager (GUI side): queues operations and runs each one in its own worker process.

Two lanes:
  * ``batch``       - long operations (compress, OCR, merge...), run one at a time
                      because they already use every CPU core internally;
  * ``interactive`` - quick look-ups (info, thumbnails, metadata) that must answer
                      immediately even while a long batch job is running.

Every worker is placed in a Windows Job Object with a memory cap and
kill-on-close, so cancelling or closing the app never leaves orphans.
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import api, engines, winjob
from .settings import History, data_dir, now_iso

CREATE_NO_WINDOW = 0x08000000
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
CANCEL_GRACE_S = 15


def worker_command() -> list[str]:
    root = str(Path(__file__).resolve().parent.parent)
    exe = engines.python_module_cmd("pdfm")[0]  # python.exe even when the GUI runs on pythonw.exe
    code = f"import sys; sys.path.insert(0, {root!r}); from pdfm.worker import main; sys.exit(main())"
    return [exe, "-I", "-X", "utf8", "-c", code]


@dataclass
class Job:
    op: str
    params: dict
    title: str = ""
    lane: str = "batch"
    group: str = ""                       # GUI tool that created the job
    id: str = field(default_factory=lambda: time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6])
    status: str = "queued"                # queued | running | done | failed | cancelled
    progress: float = 0.0
    message: str = "Menunggu giliran"
    report: dict | None = None
    error: dict | None = None
    created: str = field(default_factory=now_iso)
    started: str | None = None
    finished: str | None = None
    duration_s: float | None = None
    _cancel_requested: bool = False
    _proc: subprocess.Popen | None = None
    _cancel_event: winjob.CancelEvent | None = None
    _job_obj: winjob.Job | None = None

    def public(self) -> dict:
        return {"id": self.id, "op": self.op, "title": self.title, "lane": self.lane, "group": self.group,
                "status": self.status, "progress": self.progress, "message": self.message,
                "report": self.report, "error": self.error, "created": self.created, "started": self.started,
                "finished": self.finished, "duration_s": self.duration_s, "params": api.redact(self.params)}


class JobManager:
    def __init__(self, on_event: Callable[[dict], None], history: History | None = None,
                 memory_cap_mb: int | None = None):
        self.on_event = on_event
        self.history = history or History()
        self.memory_cap_mb = memory_cap_mb or winjob.worker_memory_cap_mb()
        self.jobs: dict[str, Job] = {}
        self._queue: queue.Queue[Job | None] = queue.Queue()
        self._lock = threading.Lock()
        self._closing = False
        self._log_dir = data_dir() / "logs"
        self._log_dir.mkdir(parents=True, exist_ok=True)
        self._batch_thread = threading.Thread(target=self._batch_loop, daemon=True, name="batch-lane")
        self._batch_thread.start()

    # ------------------------------------------------------------------ public
    def submit(self, op: str, params: dict, title: str = "", lane: str = "batch", group: str = "") -> str:
        if op not in api.OPERATIONS:
            raise api.ParamError(f"Operasi tidak dikenal: {op}")
        job = Job(op=op, params=dict(params or {}), title=title or op, lane=lane, group=group)
        with self._lock:
            self.jobs[job.id] = job
        self._notify(job)
        if lane == "interactive":
            threading.Thread(target=self._run, args=(job,), daemon=True, name=f"job-{job.id}").start()
        else:
            self._queue.put(job)
        return job.id

    def cancel(self, job_id: str) -> bool:
        job = self.jobs.get(job_id)
        if job is None or job.status not in ("queued", "running"):
            return False
        job._cancel_requested = True
        if job.status == "queued":
            self._finish(job, "cancelled", message="Dibatalkan sebelum mulai")
            return True
        proc = job._proc
        if proc is not None and proc.poll() is None:
            job.message = "Membatalkan..."
            self._notify(job)
            if job._cancel_event is not None:
                job._cancel_event.set()

            def hard_kill():
                time.sleep(CANCEL_GRACE_S)
                if job.status == "running" and job._proc is proc:
                    if job._job_obj is not None:
                        job._job_obj.terminate()  # whole tree, incl. engines
                    elif proc.poll() is None:
                        proc.kill()
            threading.Thread(target=hard_kill, daemon=True).start()
        return True

    def cancel_all(self) -> None:
        for j in list(self.jobs.values()):
            self.cancel(j.id)

    def active(self) -> list[dict]:
        return [j.public() for j in self.jobs.values() if j.status in ("queued", "running")]

    def busy(self) -> bool:
        return any(j.status in ("queued", "running") and j.lane == "batch" for j in self.jobs.values())

    def shutdown(self) -> None:
        self._closing = True
        self.cancel_all()
        self._queue.put(None)

    # ---------------------------------------------------------------- internals
    def _notify(self, job: Job, extra: dict | None = None) -> None:
        try:
            if extra is not None:
                self.on_event({"type": "stream", "job": job.id, "group": job.group, **extra})
            else:
                self.on_event({"type": "job", "job": job.public()})
        except Exception:
            pass

    def _batch_loop(self) -> None:
        while True:
            job = self._queue.get()
            if job is None:
                return
            if job.status != "queued":
                continue
            self._run(job)

    def _run(self, job: Job) -> None:
        if self._closing or job._cancel_requested:
            self._finish(job, "cancelled", message="Dibatalkan")
            return
        job.status, job.started, job.message, job.progress = "running", now_iso(), "Memulai...", 0.0
        self._notify(job)
        t0 = time.perf_counter()
        log_path = self._log_dir / f"worker-{job.id}.log"
        result = error = None
        job_obj = None
        ev_name = f"Local\\pdfm-cancel-{job.id}-{uuid.uuid4().hex}"
        try:
            job._cancel_event = winjob.CancelEvent(ev_name, create=True)
        except OSError:
            job._cancel_event, ev_name = None, ""
        try:
            with open(log_path, "wb") as log:
                proc = subprocess.Popen(worker_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
                                        creationflags=CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS,
                                        cwd=str(data_dir()))
                job._proc = proc
                try:
                    job_obj = winjob.Job(self.memory_cap_mb)
                    job_obj.assign(proc)
                except OSError:
                    job_obj = None  # isolation unavailable: still run, the cap is a safety net
                job._job_obj = job_obj
                request = json.dumps({"op": job.op, "params": job.params, "cancel_event": ev_name},
                                     ensure_ascii=False)
                proc.stdin.write(request.encode("utf-8"))
                proc.stdin.close()
                if job._cancel_requested and job._cancel_event is not None:
                    job._cancel_event.set()
                for raw in proc.stdout:
                    try:
                        ev = json.loads(raw.decode("utf-8"))
                    except ValueError:
                        continue
                    kind = ev.get("event")
                    if kind == "progress":
                        job.progress, job.message = ev.get("f", job.progress), ev.get("msg", job.message)
                        self._notify(job)
                    elif kind == "result":
                        result = ev.get("report")
                    elif kind == "error":
                        error = ev
                    else:
                        self._notify(job, ev)
                proc.wait()
            peak = job_obj.peak_memory_mb() if job_obj else 0
        except Exception as e:  # could not even start the worker
            error = {"code": "internal", "message": f"Gagal menjalankan proses pekerja: {e}", "trace": ""}
            peak = 0
        finally:
            job._job_obj = None
            if job_obj:
                job_obj.close()
            if job._cancel_event is not None:
                job._cancel_event.close()
                job._cancel_event = None
            job._proc = None
        job.duration_s = round(time.perf_counter() - t0, 2)

        if result is not None:
            st = result.get("status", "ok")
            status = "done" if st in ("ok", "no_gain", "refused") else "failed"
            self._finish(job, status, report=result, message=_summary(result))
            _cleanup_log(log_path)
        elif error is not None:
            status = "cancelled" if error.get("code") == "cancelled" or job._cancel_requested else "failed"
            self._finish(job, status, error={k: error.get(k) for k in ("code", "message", "file", "trace")},
                         message=error.get("message", ""))
            if error.get("code") != "internal":
                _cleanup_log(log_path)
        else:
            if job._cancel_requested:
                self._finish(job, "cancelled", message="Dibatalkan")
                _cleanup_log(log_path)
            else:
                code = proc.returncode if "proc" in locals() else None
                hint = " Batas memori kemungkinan terlampaui." if peak and peak > 0.9 * self.memory_cap_mb else ""
                msg = (f"Proses pekerja berhenti tak terduga (exit {code}). File mungkin rusak atau terlalu "
                       f"berat.{hint} File asli tidak diubah.")
                self._finish(job, "failed", error={"code": "crash", "message": msg, "trace": _tail(log_path)},
                             message=msg)

    def _finish(self, job: Job, status: str, report: dict | None = None, error: dict | None = None,
                message: str = "") -> None:
        job.status, job.finished = status, now_iso()
        job.report, job.error = report, error
        job.progress = 1.0 if status == "done" else job.progress
        job.message = message or job.message
        self._notify(job)
        if job.lane == "batch":
            rec = job.public()
            if rec.get("error"):
                rec["error"] = {k: v for k, v in rec["error"].items() if k != "trace"}
            try:
                self.history.add(rec)
            except OSError:
                pass


def _summary(report: dict) -> str:
    st = report.get("status")
    if st == "refused":
        return report.get("reason", "Ditolak")
    if st == "no_gain":
        return "Sudah optimal: hasil tidak lebih kecil secara berarti, tidak ada file baru."
    if "size_in" in report and "size_out" in report:
        return (f"{_fmt(report['size_in'])} → {_fmt(report['size_out'])} "
                f"(hemat {str(report.get('saved_pct', 0)).replace('.', ',')}%)")
    outs = report.get("outputs") or []
    if len(outs) > 1:
        return f"{len(outs)} file dibuat"
    return "Selesai"


def _fmt(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1024
    return str(n)


def _tail(path: Path, n: int = 4000) -> str:
    try:
        data = path.read_bytes()[-n:]
        return data.decode("utf-8", errors="replace")
    except OSError:
        return ""


def _cleanup_log(path: Path) -> None:
    try:
        if path.exists() and path.stat().st_size < 64 * 1024:
            path.unlink()
    except OSError:
        pass
