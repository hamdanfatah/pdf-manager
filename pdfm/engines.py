"""Locate bundled engines and run them safely.

Engines are portable, version-pinned binaries in ``<app>/engines`` (see
scripts/fetch_engines.ps1). They are executed:
  * by absolute path, never through a shell,
  * with a minimal environment and a private TEMP directory,
  * inside a Windows Job Object (memory cap, kill-on-close),
  * with a hard timeout.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .winjob import Job

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000 if os.name == "nt" else 0


def app_root() -> Path:
    env = os.environ.get("PDFM_ROOT")
    if env:
        return Path(env)
    return Path(__file__).resolve().parent.parent


def engines_dir() -> Path:
    env = os.environ.get("PDFM_ENGINES")
    return Path(env) if env else app_root() / "engines"


@dataclass(frozen=True)
class EngineInfo:
    name: str
    path: Path
    license: str
    required: bool

    @property
    def available(self) -> bool:
        return self.path.is_file()


def _e(*parts: str) -> Path:
    return engines_dir().joinpath(*parts)


ENGINES = {
    "qpdf": lambda: EngineInfo("qpdf", _e("qpdf", "bin", "qpdf.exe"), "Apache-2.0", True),
    "tesseract": lambda: EngineInfo("tesseract", _e("tesseract", "tesseract.exe"), "Apache-2.0", True),
    "jbig2": lambda: EngineInfo("jbig2", _e("jbig2enc", "jbig2.exe"), "Apache-2.0", True),
    "ghostscript": lambda: EngineInfo("ghostscript", _e("ghostscript", "bin", "gswin64c.exe"), "AGPL-3.0", False),
}


def engine(name: str) -> EngineInfo:
    return ENGINES[name]()


def have(name: str) -> bool:
    return engine(name).available


def tessdata_dir(model: str = "best") -> Path:
    """Directory with ``*.traineddata``. ``model`` is 'fast' or 'best'."""
    return _e("tesseract", f"tessdata_{model}")


def tesseract_languages(model: str = "best") -> list[str]:
    d = tessdata_dir(model)
    return sorted(p.stem for p in d.glob("*.traineddata")) if d.is_dir() else []


class EngineError(RuntimeError):
    def __init__(self, name: str, code: int, stderr: str):
        super().__init__(f"{name} gagal (exit {code}): {stderr.strip()[-1200:]}")
        self.name, self.code, self.stderr = name, code, stderr


class EngineTimeout(RuntimeError):
    pass


class Cancelled(RuntimeError):
    pass


def _minimal_env(extra_path: list[Path] | None = None, extra: dict | None = None, tmp: str | None = None) -> dict:
    keep = ("SYSTEMROOT", "WINDIR", "COMSPEC", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
            "LOCALAPPDATA", "APPDATA", "USERPROFILE", "PATHEXT")
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    sysroot = os.environ.get("SYSTEMROOT", r"C:\Windows")
    paths = [str(p) for p in (extra_path or [])] + [os.path.join(sysroot, "System32"), sysroot]
    env["PATH"] = os.pathsep.join(paths)
    if tmp:
        env["TEMP"] = env["TMP"] = tmp
    if extra:
        env.update({k: str(v) for k, v in extra.items()})
    return env


def run(name_or_path, args: list, *, timeout: float = 600, memory_mb: int | None = 4096,
        extra_path: list[Path] | None = None, extra_env: dict | None = None,
        cancel: threading.Event | None = None, ok_codes=(0,), input_bytes: bytes | None = None,
        cwd: str | None = None) -> subprocess.CompletedProcess:
    """Run an engine with isolation. Raises EngineError/EngineTimeout/Cancelled."""
    if isinstance(name_or_path, str) and name_or_path in ENGINES:
        info = engine(name_or_path)
        if not info.available:
            raise FileNotFoundError(f"Engine '{info.name}' tidak ditemukan di {info.path}")
        exe, label = info.path, info.name
    else:
        exe, label = Path(name_or_path), Path(name_or_path).name
    with tempfile.TemporaryDirectory(prefix="pdfm-eng-") as tmp:
        env = _minimal_env([exe.parent, *(extra_path or [])], extra_env, tmp)
        cmd = [str(exe), *[str(a) for a in args]]
        job = Job(memory_mb)
        try:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE if input_bytes is not None else subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=cwd or tmp,
                                    creationflags=CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS)
            job.assign(proc)
            out, err = _communicate(proc, input_bytes, timeout, cancel, label)
        finally:
            job.close()  # kills any leftover child process
    cp = subprocess.CompletedProcess(cmd, proc.returncode, out, err)
    if proc.returncode not in ok_codes:
        raise EngineError(label, proc.returncode, err.decode("utf-8", errors="replace"))
    return cp


def _communicate(proc, input_bytes, timeout, cancel, label):
    """communicate() in slices so cancellation is honoured promptly."""
    import time
    deadline = time.monotonic() + timeout
    first = True
    while True:
        try:
            out, err = proc.communicate(input=input_bytes if first else None, timeout=0.5)
            return out, err
        except subprocess.TimeoutExpired:
            first = False
            if cancel is not None and cancel.is_set():
                proc.kill()
                proc.communicate()
                raise Cancelled(f"{label} dibatalkan")
            if time.monotonic() > deadline:
                proc.kill()
                proc.communicate()
                raise EngineTimeout(f"{label} melebihi batas waktu {timeout:.0f} detik")


def python_module_cmd(module: str) -> list[str]:
    """Command prefix to run a Python module in an isolated interpreter."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":  # GUI interpreter has no console streams
        alt = exe.with_name("python.exe")
        if alt.is_file():
            exe = alt
    return [str(exe), "-I", "-m", module]


@lru_cache(maxsize=None)
def versions() -> dict:
    """Engine versions for provenance records and the About dialog."""
    out = {}

    def first_line(name, args):
        try:
            cp = run(name, args, timeout=30, ok_codes=(0, 1))
            txt = (cp.stdout or cp.stderr).decode("utf-8", errors="replace").strip()
            return txt.splitlines()[0] if txt else "?"
        except Exception as e:  # engine missing or broken
            return f"tidak tersedia ({type(e).__name__})"

    out["qpdf"] = first_line("qpdf", ["--version"])
    out["tesseract"] = first_line("tesseract", ["--version"])
    out["jbig2enc"] = first_line("jbig2", ["--version"])
    out["ghostscript"] = first_line("ghostscript", ["--version"]) if have("ghostscript") else "tidak terpasang"
    try:
        import pikepdf
        import pypdfium2
        out["pikepdf"] = pikepdf.__version__
        out["libqpdf"] = pikepdf.__libqpdf_version__
        from pypdfium2 import version as pv
        out["pypdfium2"] = str(pv.PYPDFIUM_INFO)
        out["pdfium"] = str(pv.PDFIUM_INFO).split("@")[0]
    except Exception:
        pass
    try:
        import ocrmypdf
        out["ocrmypdf"] = ocrmypdf.__version__
    except Exception:
        out["ocrmypdf"] = "tidak tersedia"
    return out
