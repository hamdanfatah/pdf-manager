"""Windows Job Objects: memory limit + kill-on-close for child processes.

Every external engine (qpdf, Ghostscript, Tesseract, jbig2enc, OCRmyPDF) is
started inside its own job so that a malicious or pathological PDF cannot
exhaust memory, and so that the whole process tree dies when the job handle
is closed (e.g. on timeout or cancellation).
"""
from __future__ import annotations

import ctypes
import os
import subprocess
from ctypes import wintypes as wt

IS_WINDOWS = os.name == "nt"

JobObjectExtendedLimitInformation = 9
JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION = 0x00000400
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000


class _IO_COUNTERS(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulonglong) for n in (
        "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
        "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class _BASIC_LIMIT(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", wt.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wt.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wt.DWORD),
        ("SchedulingClass", wt.DWORD),
    ]


class _EXTENDED_LIMIT(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BASIC_LIMIT),
        ("IoInfo", _IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


if IS_WINDOWS:
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.CreateJobObjectW.restype = wt.HANDLE
    _k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wt.LPCWSTR]
    _k32.SetInformationJobObject.restype = wt.BOOL
    _k32.SetInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD]
    _k32.AssignProcessToJobObject.restype = wt.BOOL
    _k32.AssignProcessToJobObject.argtypes = [wt.HANDLE, wt.HANDLE]
    _k32.CloseHandle.restype = wt.BOOL
    _k32.CloseHandle.argtypes = [wt.HANDLE]
    _k32.TerminateJobObject.restype = wt.BOOL
    _k32.TerminateJobObject.argtypes = [wt.HANDLE, wt.UINT]
    _k32.QueryInformationJobObject.restype = wt.BOOL
    _k32.QueryInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD,
                                               ctypes.POINTER(wt.DWORD)]


class Job:
    """A job object with a per-process memory cap and kill-on-close semantics."""

    def __init__(self, memory_limit_mb: int | None = None):
        self.handle = None
        if not IS_WINDOWS:
            return
        h = _k32.CreateJobObjectW(None, None)
        if not h:
            raise ctypes.WinError(ctypes.get_last_error())
        info = _EXTENDED_LIMIT()
        flags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION
        if memory_limit_mb:
            flags |= JOB_OBJECT_LIMIT_PROCESS_MEMORY
            info.ProcessMemoryLimit = int(memory_limit_mb) * 1024 * 1024
        info.BasicLimitInformation.LimitFlags = flags
        if not _k32.SetInformationJobObject(h, JobObjectExtendedLimitInformation,
                                            ctypes.byref(info), ctypes.sizeof(info)):
            err = ctypes.get_last_error()
            _k32.CloseHandle(h)
            raise ctypes.WinError(err)
        self.handle = h

    def assign(self, proc: subprocess.Popen) -> None:
        if self.handle and not _k32.AssignProcessToJobObject(self.handle, int(proc._handle)):  # noqa: SLF001
            raise ctypes.WinError(ctypes.get_last_error())

    def peak_memory_mb(self) -> float:
        if not self.handle:
            return 0.0
        info = _EXTENDED_LIMIT()
        ret = wt.DWORD()
        if _k32.QueryInformationJobObject(self.handle, JobObjectExtendedLimitInformation,
                                          ctypes.byref(info), ctypes.sizeof(info), ctypes.byref(ret)):
            return info.PeakProcessMemoryUsed / (1024 * 1024)
        return 0.0

    def terminate(self, exit_code: int = 1) -> None:
        """Kill every process in the job immediately (whole process tree)."""
        if self.handle:
            _k32.TerminateJobObject(self.handle, exit_code)

    def close(self) -> None:
        """Closing the last handle kills every process still in the job."""
        if self.handle:
            _k32.CloseHandle(self.handle)
            self.handle = None

    def __enter__(self) -> "Job":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def __del__(self) -> None:  # pragma: no cover - safety net
        try:
            self.close()
        except Exception:
            pass


class CancelEvent:
    """Named, manual-reset Win32 event used to ask a worker process to stop.

    (A blocking read on an inherited stdin pipe serialises other I/O on Windows,
    so cancellation does not travel over stdin.)"""

    SYNCHRONIZE = 0x00100000
    EVENT_MODIFY_STATE = 0x0002

    def __init__(self, name: str, create: bool):
        self.name = name
        self.handle = None
        if not IS_WINDOWS:
            return
        if create:
            self.handle = _k32.CreateEventW(None, True, False, name)
        else:
            self.handle = _k32.OpenEventW(self.SYNCHRONIZE | self.EVENT_MODIFY_STATE, False, name)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())

    def set(self) -> None:
        if self.handle:
            _k32.SetEvent(self.handle)

    def wait(self, timeout_ms: int = 0xFFFFFFFF) -> bool:
        if not self.handle:
            return False
        return _k32.WaitForSingleObject(self.handle, timeout_ms) == 0

    def close(self) -> None:
        if self.handle:
            _k32.CloseHandle(self.handle)
            self.handle = None


if IS_WINDOWS:
    _k32.CreateEventW.restype = wt.HANDLE
    _k32.CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
    _k32.OpenEventW.restype = wt.HANDLE
    _k32.OpenEventW.argtypes = [wt.DWORD, wt.BOOL, wt.LPCWSTR]
    _k32.SetEvent.restype = wt.BOOL
    _k32.SetEvent.argtypes = [wt.HANDLE]
    _k32.WaitForSingleObject.restype = wt.DWORD
    _k32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", wt.DWORD), ("dwMemoryLoad", wt.DWORD)] + [
        (n, ctypes.c_ulonglong) for n in ("ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile",
                                          "ullTotalVirtual", "ullAvailVirtual", "ullAvailExtendedVirtual")]


def total_ram_mb() -> int:
    """Installed physical memory in MB (8192 if unknown)."""
    if not IS_WINDOWS:
        return 8192
    st = _MEMORYSTATUSEX()
    st.dwLength = ctypes.sizeof(st)
    if _k32.GlobalMemoryStatusEx(ctypes.byref(st)):
        return int(st.ullTotalPhys // (1024 * 1024))
    return 8192


def worker_memory_cap_mb() -> int:
    """Per-worker memory cap: 60 % of RAM, between 2 GB and 12 GB."""
    return max(2048, min(12288, int(total_ram_mb() * 0.6)))


def contain_current_process(memory_limit_mb: int | None = None) -> Job | None:
    """Put the *current* process in a kill-on-close job (used by the worker).

    Child processes inherit the job (nested jobs are supported since Windows 8),
    so if the GUI dies and the worker's handle is closed, nothing is orphaned.
    """
    if not IS_WINDOWS:
        return None
    job = Job(memory_limit_mb)
    if not _k32.AssignProcessToJobObject(job.handle, wt.HANDLE(-1)):  # GetCurrentProcess() pseudo-handle
        job.close()
        return None
    return job
