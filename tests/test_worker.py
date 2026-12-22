"""Isolated worker processes: results, errors, cancellation, crash containment."""
import threading
import time

import pytest

from pdfm import jobs


class Collector:
    def __init__(self):
        self.done = {}
        self.cv = threading.Condition()
        self.events = []

    def __call__(self, ev):
        self.events.append(ev)
        if ev["type"] == "job" and ev["job"]["status"] in ("done", "failed", "cancelled"):
            with self.cv:
                self.done[ev["job"]["id"]] = ev["job"]
                self.cv.notify_all()

    def wait(self, jid, timeout=180):
        with self.cv:
            self.cv.wait_for(lambda: jid in self.done, timeout)
        return self.done[jid]


@pytest.fixture
def manager():
    c = Collector()
    m = jobs.JobManager(c)
    m.collector = c
    yield m
    m.shutdown()


def test_job_runs_in_worker(manager, digital_pdf, out_dir):
    jid = manager.submit("rotate", {"src": str(digital_pdf), "degrees": 90, "out_dir": str(out_dir)})
    job = manager.collector.wait(jid)
    assert job["status"] == "done", job
    assert job["report"]["output"].endswith("(diputar).pdf")


def test_password_error_is_classified_and_redacted(manager, encrypted_pdf):
    jid = manager.submit("info", {"src": str(encrypted_pdf), "password": "salah"}, lane="interactive")
    job = manager.collector.wait(jid)
    assert job["status"] == "failed" and job["error"]["code"] == "password"
    assert job["params"]["password"] == "***"


def test_thumbnails_stream(manager, digital_pdf):
    jid = manager.submit("thumbnails", {"src": str(digital_pdf), "width": 80}, lane="interactive")
    job = manager.collector.wait(jid)
    thumbs = [e for e in manager.collector.events if e["type"] == "stream" and e.get("event") == "thumb"]
    assert job["status"] == "done" and len(thumbs) == 3


def test_cancel_stops_quickly(manager, tmp_path, out_dir):
    from conftest import LINES, image_pdf, text_image
    long_scan = image_pdf(tmp_path / "long.pdf", [text_image(LINES[k:] + LINES[:k]) for k in range(5)] * 4)
    jid = manager.submit("ocr", {"src": str(long_scan), "mode": "force", "model": "best", "out_dir": str(out_dir)})
    deadline = time.time() + 60
    while manager.jobs[jid].status != "running" and time.time() < deadline:
        time.sleep(0.2)
    time.sleep(3)
    assert manager.jobs[jid].status == "running", "job finished before it could be cancelled"
    t = time.perf_counter()
    manager.cancel(jid)
    job = manager.collector.wait(jid, 60)
    assert job["status"] == "cancelled"
    assert time.perf_counter() - t < 20
    assert not list(out_dir.glob("*.pdf"))


def test_memory_cap_contains_crash(scan_pdf, out_dir):
    c = Collector()
    m = jobs.JobManager(c, memory_cap_mb=120)
    try:
        jid = m.submit("compress", {"src": str(scan_pdf), "mode": "max", "out_dir": str(out_dir)})
        job = c.wait(jid)
        assert job["status"] == "failed"
        assert job["error"]["code"] in ("crash", "memory", "internal")
    finally:
        m.shutdown()
