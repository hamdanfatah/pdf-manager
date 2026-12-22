"""Word <-> PDF conversion.

Engines:
  * ``word``     - Microsoft Word through COM automation (``word_automation.ps1`` run by Windows
                   PowerShell). Best fidelity; needs Office on the PC.
  * ``libreoffice`` - ``soffice --headless --convert-to pdf`` when LibreOffice is installed
                   (Word -> PDF only).
  * ``builtin``  - PDF -> Word only: our own layout reconstruction (``pdf2docx.py``: pdfminer.six
                   layout analysis + python-docx). Always available.

Whatever the engine, the result is verified before it is published:
  * Word -> PDF : qpdf --check + PDFium render (G1/G2), then the text Word reports for the document
                  must be found in the PDF (token coverage, numbers checked separately);
  * PDF -> Word : the .docx must be a valid package that python-docx can open, and the text of the
                  PDF (PDFium) must be found in the .docx (token coverage + numbers).

Word runs outside our Job Objects (DCOM starts it), so this module tracks the Word process it
created and terminates it on timeout, cancellation or a hidden dialog. Word only ever sees a
copy of the input with a unique name in a private temp folder: the user's file is never opened
by Word, and Word's "this file caused a serious error last time" memory can never block a
later conversion of the same file.
"""
from __future__ import annotations

import ctypes
import json
import os
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time
import unicodedata
import winreg
from collections import Counter
from ctypes import wintypes
from pathlib import Path
from typing import Callable

from . import engines, pdfinfo, safeio, verify, winjob

Progress = Callable[[float, str], None]

WORD_INPUTS = {".docx", ".doc", ".docm", ".dotx", ".dotm", ".rtf", ".odt"}
CREATE_NO_WINDOW = 0x08000000
SCRIPT = Path(__file__).with_name("word_automation.ps1")


class OfficeError(RuntimeError):
    pass


class PasswordRequired(OfficeError, pdfinfo.PasswordRequired):
    """Same error code as a locked PDF, so the GUI asks for the password (api.classify_error)."""

    def __init__(self, message: str = "", file: str | None = None):
        OfficeError.__init__(self, message)
        self.file = file


def _noop(f: float, m: str) -> None:
    pass


# ==========================================================================
# Engine discovery
# ==========================================================================
def word_info() -> dict | None:
    """{'progid', 'version', 'exe'} when Microsoft Word is registered for automation, else None."""
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CurVer") as k:
            progid = winreg.QueryValue(k, None)
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID") as k:
            clsid = winreg.QueryValue(k, None)
    except OSError:
        return None
    exe = ""
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, rf"CLSID\{clsid}\LocalServer32") as k:
            exe = winreg.QueryValue(k, None)
    except OSError:
        pass
    m = re.search(r'"?([^"]+?WINWORD\.EXE)', exe or "", re.I)
    if m and not Path(m.group(1)).is_file():
        return None            # stale registration left by an uninstalled Office
    major = progid.rsplit(".", 1)[-1]
    return {"progid": progid, "version": f"{major}.0" if major.isdigit() else "", "exe": m.group(1) if m else ""}


def libreoffice_path() -> Path | None:
    cands = []
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(root, r"SOFTWARE\LibreOffice\UNO\InstallPath") as k:
                cands.append(Path(winreg.QueryValue(k, None)) / "soffice.exe")
        except OSError:
            pass
    for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            cands.append(Path(base) / "LibreOffice" / "program" / "soffice.exe")
            cands.append(Path(base) / "Programs" / "LibreOffice" / "program" / "soffice.exe")
    return next((p for p in cands if p.is_file()), None)


def status() -> dict:
    w = word_info()
    lo = libreoffice_path()
    return {"word": bool(w), "word_version": (w or {}).get("version", ""), "libreoffice": str(lo) if lo else ""}


# ==========================================================================
# Windows helpers: Word's hidden dialogs and processes
# ==========================================================================
_user32 = ctypes.WinDLL("user32", use_last_error=True)
_EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
DIALOG_CLASSES = {"NUIDialog", "#32770", "bosa_sdm_msword"}


def _class_name(hwnd) -> str:
    buf = ctypes.create_unicode_buffer(256)
    _user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def visible_dialogs(pids: set[int]) -> list[int]:
    """Visible dialog windows owned by the given processes."""
    found: list[int] = []

    def cb(hwnd, _):
        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and _user32.IsWindowVisible(hwnd) and _class_name(hwnd) in DIALOG_CLASSES:
            found.append(int(hwnd))
        return True
    _user32.EnumWindows(_EnumProc(cb), 0)
    return found


def dialog_text(hwnd: int) -> str:
    """Text of a (DirectUI) dialog through UI Automation; '' when it cannot be read."""
    ps = (f"Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes;"
          f"$e=[System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]{int(hwnd)});"
          "$a=$e.FindAll([System.Windows.Automation.TreeScope]::Descendants,"
          "[System.Windows.Automation.Condition]::TrueCondition);"
          "foreach($x in $a){if($x.Current.ControlType.ProgrammaticName -eq 'ControlType.Text'){$x.Current.Name}}")
    try:
        cp = subprocess.run([_powershell(), "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True,
                            timeout=20, creationflags=CREATE_NO_WINDOW)
        return " ".join(cp.stdout.decode("utf-8", "replace").split())[:400]
    except (OSError, subprocess.SubprocessError):
        return ""


def _kill(pids) -> None:
    for pid in pids or []:
        try:
            subprocess.run(["taskkill", "/PID", str(int(pid)), "/F", "/T"], capture_output=True, timeout=20,
                           creationflags=CREATE_NO_WINDOW)
        except (OSError, subprocess.SubprocessError):
            pass


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]


def _processes() -> dict[int, tuple[str, int]]:
    """pid -> (exe name in lower case, parent pid), from a Toolhelp snapshot."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)              # TH32CS_SNAPPROCESS
    if not snap or snap == wintypes.HANDLE(-1).value:
        return {}
    out: dict[int, tuple[str, int]] = {}
    try:
        e = _PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out[int(e.th32ProcessID)] = (e.szExeFile.lower(), int(e.th32ParentProcessID))
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return out


def com_word_pids() -> set[int]:
    """Word processes started by COM (parent: the DCOM launcher, svchost.exe). A Word the user opened
    has explorer.exe (or another program) as parent and is never in this set."""
    procs = _processes()
    return {pid for pid, (exe, ppid) in procs.items()
            if exe == "winword.exe" and procs.get(ppid, ("", 0))[0] == "svchost.exe"}


class _WordLock:
    """One Word automation at a time, across all PDF Manager processes (named mutex): two jobs never
    drive Word together, and a COM Word that appears while we hold the lock is ours to clean up."""
    NAME = "Local\\PDFManager-WordAutomation"

    def __init__(self, cancel=None, progress: Progress = _noop):
        self.cancel, self.progress, self.h = cancel, progress, None

    def __enter__(self):
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.restype = wintypes.HANDLE
        k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        self.k32 = k32
        self.h = k32.CreateMutexW(None, False, self.NAME)
        if not self.h:
            return self                                       # no lock available: run unserialised
        told = False
        while True:
            r = k32.WaitForSingleObject(self.h, 250)
            if r in (0, 0x80):                               # WAIT_OBJECT_0, WAIT_ABANDONED (previous holder died)
                return self
            if self.cancel is not None and self.cancel.is_set():
                k32.CloseHandle(wintypes.HANDLE(self.h))
                self.h = None
                raise engines.Cancelled("dibatalkan")
            if not told:
                self.progress(0.05, "Menunggu konversi Word lain selesai")
                told = True

    def __exit__(self, *exc):
        if self.h:
            self.k32.ReleaseMutex(wintypes.HANDLE(self.h))
            self.k32.CloseHandle(wintypes.HANDLE(self.h))
        return False


def _alive(pid: int) -> bool:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    h = k32.OpenProcess(0x1000, False, int(pid))      # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        code = wintypes.DWORD()
        return bool(k32.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259   # STILL_ACTIVE
    finally:
        k32.CloseHandle(h)


def _powershell() -> str:
    root = os.environ.get("SYSTEMROOT", r"C:\Windows")
    p = Path(root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return str(p) if p.is_file() else "powershell.exe"


class _PdfWarningSuppressed:
    """Word asks "Word will now convert your PDF to an editable Word document..." before reflowing a
    PDF, even with DisplayAlerts off; hidden, that question blocks automation forever. Word's own
    per-user switch DisableConvertPdfWarning turns it off. It is set only for the conversion and the
    previous state is restored afterwards (also when the conversion fails)."""

    NAME = "DisableConvertPdfWarning"

    def __init__(self, version: str):
        self.key = rf"Software\Microsoft\Office\{version or '16.0'}\Word\Options"
        self.prior: tuple | None = None
        self.changed = False

    def __enter__(self):
        try:
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, self.key, 0,
                                    winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as k:
                try:
                    self.prior = winreg.QueryValueEx(k, self.NAME)
                except FileNotFoundError:
                    self.prior = None
                if self.prior is None or self.prior[0] != 1:
                    winreg.SetValueEx(k, self.NAME, 0, winreg.REG_DWORD, 1)
                    self.changed = True
        except OSError:
            pass
        return self

    def __exit__(self, *exc):
        if not self.changed:
            return False
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.key, 0, winreg.KEY_SET_VALUE) as k:
                if self.prior is None:
                    winreg.DeleteValue(k, self.NAME)
                else:
                    winreg.SetValueEx(k, self.NAME, 0, self.prior[1], self.prior[0])
        except OSError:
            pass
        return False


# ==========================================================================
# Running Word
# ==========================================================================
# 0x800A1520 (Word error 5408): measured with Word 16 for a protected .docx opened without a password
# and with a wrong one (tests/test_office.py makes such a file with Word itself)
PASSWORD_HRESULTS = {-2146822880}


def run_word(request: dict, *, timeout: float = 600, cancel: threading.Event | None = None,
             progress: Progress = _noop) -> dict:
    """Run one Word automation request; returns the collected events. Raises OfficeError."""
    info = word_info()
    if not info:
        raise OfficeError("Microsoft Word tidak terpasang di komputer ini.")
    with _WordLock(cancel, progress):
        return _run_word_locked(request, timeout, cancel, progress)


def _run_word_locked(request: dict, timeout: float, cancel, progress: Progress) -> dict:
    before = com_word_pids()
    events: dict = {}
    lines: queue.Queue = queue.Queue()
    proc = subprocess.Popen([_powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                             "-File", str(SCRIPT)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, creationflags=CREATE_NO_WINDOW)
    job = None
    try:
        job = winjob.Job(2048)
        job.assign(proc)
    except OSError:
        job = None
    word_pids: set[int] = set()
    stderr_buf: list[bytes] = []

    def pump():
        for raw in proc.stdout:
            lines.put(raw)
        lines.put(None)

    def drain_err():
        stderr_buf.append(proc.stderr.read())
    threading.Thread(target=pump, daemon=True).start()
    threading.Thread(target=drain_err, daemon=True).start()
    proc.stdin.write(json.dumps(request, ensure_ascii=True).encode("ascii"))
    proc.stdin.close()
    deadline = time.monotonic() + timeout
    next_dialog_check = time.monotonic() + 2.0
    dialog_seen: dict[int, float] = {}
    failure: str | None = None
    try:
        finished = False
        while not finished:
            try:
                raw = lines.get(timeout=0.25)
            except queue.Empty:
                raw = b""
            if raw is None:
                finished = True
            elif raw:
                try:
                    ev = json.loads(raw.decode("utf-8", "replace"))
                except ValueError:
                    continue
                kind = ev.get("event")
                events[kind] = ev
                if kind == "started":
                    word_pids = {int(p) for p in (ev.get("pids") or [])}
                    progress(0.25, f"Microsoft Word {ev.get('version', '')} dibuka")
                elif kind == "opened":
                    progress(0.45, f"Dokumen dibuka di Word ({ev.get('pages', '?')} halaman), menyimpan…")
                elif kind == "saved":
                    progress(0.7, "Word selesai menyimpan")
            now = time.monotonic()
            if cancel is not None and cancel.is_set():
                failure = "cancelled"
                break
            if now > deadline:
                failure = f"Microsoft Word tidak selesai dalam {timeout:.0f} detik."
                break
            if word_pids and now >= next_dialog_check:
                next_dialog_check = now + 1.0
                for hwnd in visible_dialogs(word_pids):
                    first = dialog_seen.setdefault(hwnd, now)
                    if now - first >= 4.0:       # a short-lived progress window is not a question
                        text = dialog_text(hwnd)
                        failure = ("Microsoft Word menampilkan dialog yang tidak bisa dijawab otomatis"
                                   + (f": \"{text}\"" if text else ".") + " Konversi dihentikan; file asli aman.")
                        break
                if failure:
                    break
        if failure is None:
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                failure = "PowerShell tidak berhenti setelah Word selesai."
    finally:
        if failure is not None:
            try:
                proc.kill()
            except OSError:
                pass
            # also a Word that COM started before the script could report it (cancel/timeout early on)
            _kill(word_pids | (com_word_pids() - before))
        else:
            # Quit was requested; make sure no invisible Word of ours lingers
            ours = word_pids | (com_word_pids() - before)
            t_end = time.monotonic() + 15
            while ours and any(_alive(p) for p in ours) and time.monotonic() < t_end:
                time.sleep(0.2)
            _kill([p for p in ours if _alive(p)])
        if job is not None:
            job.close()
    if failure == "cancelled":
        raise engines.Cancelled("dibatalkan")
    if failure:
        raise OfficeError(failure)
    err = events.get("error")
    if err:
        msg = err.get("message") or "kesalahan tidak diketahui"
        if int(err.get("hresult") or 0) in PASSWORD_HRESULTS or "password" in msg.lower() or "kata sandi" in msg.lower():
            raise PasswordRequired(f"Dokumen terkunci password (atau password salah): {msg}")
        raise OfficeError(f"Microsoft Word gagal: {msg}")
    if "saved" not in events:
        tail = b"".join(stderr_buf).decode("utf-8", "replace").strip().splitlines()
        raise OfficeError(f"Microsoft Word berhenti tanpa menyimpan (exit {proc.returncode})"
                          + (f": {tail[-1]}" if tail else ""))
    return events


# ==========================================================================
# Verification: is the text of the source in the result?
# ==========================================================================
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MC_NS = "http://schemas.openxmlformats.org/markup-compatibility/2006"
WORD_RE = re.compile(r"\w+")


def _roman(n: int) -> str:
    vals = [(1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"), (40, "xl"),
            (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]
    out = ""
    for v, r in vals:
        while n >= v:
            out, n = out + r, n - v
    return out


def _letters(n: int) -> str:
    return chr(ord("a") + (n - 1) % 26) * ((n - 1) // 26 + 1)


NUM_FORMATS = {"decimal": str, "decimalZero": lambda n: f"{n:02d}", "lowerLetter": _letters,
               "upperLetter": lambda n: _letters(n).upper(), "lowerRoman": _roman,
               "upperRoman": lambda n: _roman(n).upper()}


class _Numbering:
    """List labels ("1.", "2.1", "a)") that Word draws from numbering.xml, not from the text.

    Word's PDF reflow turns "1. Ringkasan" into a numbered heading: the "1." then lives in the list
    definition, and a text-only comparison would wrongly report it missing."""

    def __init__(self, numbering_xml: bytes | None, styles_xml: bytes | None):
        from lxml import etree
        w = lambda n: f"{{{W_NS}}}{n}"
        val = lambda el: el.get(w("val")) if el is not None else None
        self.abstract: dict[str, dict[int, tuple]] = {}
        self.nums: dict[str, tuple[str, dict]] = {}
        self.style_num: dict[str, tuple[str, int]] = {}
        self.counters: dict[str, list[int]] = {}
        if numbering_xml:
            root = etree.fromstring(numbering_xml)
            for an in root.iter(w("abstractNum")):
                levels = {}
                for lvl in an.iter(w("lvl")):
                    ilvl = int(lvl.get(w("ilvl"), "0"))
                    levels[ilvl] = (int(val(lvl.find(w("start"))) or 1), val(lvl.find(w("numFmt"))) or "decimal",
                                    val(lvl.find(w("lvlText"))) or "")
                self.abstract[an.get(w("abstractNumId"))] = levels
            for num in root.iter(w("num")):
                overrides = {}
                for ov in num.iter(w("lvlOverride")):
                    so = ov.find(w("startOverride"))
                    if so is not None:
                        overrides[int(ov.get(w("ilvl"), "0"))] = int(val(so) or 1)
                self.nums[num.get(w("numId"))] = (val(num.find(w("abstractNumId"))), overrides)
        if styles_xml:
            root = etree.fromstring(styles_xml)
            for st in root.iter(w("style")):
                np_ = st.find(f"{w('pPr')}/{w('numPr')}")
                if np_ is not None:
                    self.style_num[st.get(w("styleId"))] = (val(np_.find(w("numId"))),
                                                            int(val(np_.find(w("ilvl"))) or 0))

    def label(self, p) -> str:
        w = lambda n: f"{{{W_NS}}}{n}"
        ppr = p.find(w("pPr"))
        num_id, ilvl = None, 0
        if ppr is not None:
            np_ = ppr.find(w("numPr"))
            if np_ is not None:
                el = np_.find(w("numId"))
                num_id = el.get(w("val")) if el is not None else None
                el = np_.find(w("ilvl"))
                ilvl = int(el.get(w("val"))) if el is not None else 0
            elif ppr.find(w("pStyle")) is not None:
                num_id, ilvl = self.style_num.get(ppr.find(w("pStyle")).get(w("val")), (None, 0))
        if not num_id or num_id == "0" or num_id not in self.nums:
            return ""
        abstract_id, overrides = self.nums[num_id]
        levels = self.abstract.get(abstract_id, {})
        if ilvl not in levels:
            return ""
        cnt = self.counters.setdefault(num_id, [0] * 9)
        if cnt[ilvl] == 0:
            cnt[ilvl] = overrides.get(ilvl, levels[ilvl][0])
        else:
            cnt[ilvl] += 1
        for deeper in range(ilvl + 1, 9):
            cnt[deeper] = 0
        start, fmt, text = levels[ilvl]
        if fmt not in NUM_FORMATS:
            return ""                      # bullets and "none" have no number
        for k in range(9):
            if f"%{k + 1}" in text:
                f = levels.get(k, (1, "decimal", ""))[1]
                n = cnt[k] or levels.get(k, (1,))[0]
                text = text.replace(f"%{k + 1}", NUM_FORMATS.get(f, str)(n))
        return text + " "


def _xml_text(data: bytes, numbering: _Numbering | None = None) -> tuple[str, bool]:
    """Visible text of one WordprocessingML part, and whether it contains a PAGE field."""
    from lxml import etree
    root = etree.fromstring(data)
    for fb in list(root.iter(f"{{{MC_NS}}}Fallback")):      # VML copy of every text box: count it once
        fb.getparent().remove(fb)
    out: list[str] = []
    page_field = False
    t, tab, br, cr, p = (f"{{{W_NS}}}{n}" for n in ("t", "tab", "br", "cr", "p"))
    instr, simple = f"{{{W_NS}}}instrText", f"{{{W_NS}}}fldSimple"
    for el in root.iter():
        tag = el.tag
        if tag == t:
            out.append(el.text or "")
        elif tag in (tab, br, cr):
            out.append(" ")
        elif tag == p:
            out.append("\n")
            if numbering is not None:
                out.append(numbering.label(el))
        elif tag == instr and re.search(r"\b(PAGE|NUMPAGES|SECTIONPAGES)\b", el.text or ""):
            page_field = True
        elif tag == simple and re.search(r"\b(PAGE|NUMPAGES)\b", el.get(f"{{{W_NS}}}instr", "")):
            page_field = True
    return "".join(out), page_field


def docx_text(path: Path, pages: int = 1) -> dict:
    """Text of a .docx: body (+ notes) once, headers/footers once per page (they repeat on every page)."""
    import zipfile
    body, hf, page_field = [], [], False
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "word/document.xml" not in names:
            raise OfficeError("File .docx tidak berisi word/document.xml")
        numbering = _Numbering(z.read("word/numbering.xml") if "word/numbering.xml" in names else None,
                               z.read("word/styles.xml") if "word/styles.xml" in names else None)
        for name in names:
            if not name.startswith("word/") or not name.endswith(".xml"):
                continue
            base = name[5:]
            if base == "document.xml":
                body.append(_xml_text(z.read(name), numbering)[0])
            elif base in ("footnotes.xml", "endnotes.xml"):
                body.append(_xml_text(z.read(name))[0])
            elif re.fullmatch(r"(header|footer)\d*\.xml", base):
                text, pf = _xml_text(z.read(name))
                hf.append(text)
                page_field = page_field or pf
    return {"body": "\n".join(body), "hf": "\n".join(hf), "page_field": page_field, "pages": pages}


def _tokens(s: str) -> list[str]:
    s = verify.normalize_text(unicodedata.normalize("NFKC", s))
    return [w.casefold() for w in WORD_RE.findall(s)]


def coverage(ref: str, cand: str, *, cand_repeat: str = "", repeat: int = 1, page_numbers: int = 0) -> dict:
    """How much of ``ref`` is found in ``cand``: words (multiset) and numbers (verify.numeric_values).

    ``cand_repeat`` counts ``repeat`` times (headers/footers shown on every page); ``page_numbers`` > 0
    adds the numbers 1..N (a PAGE field shows a different number on every page)."""
    rw, cw = Counter(_tokens(ref)), Counter(_tokens(cand))
    for w, n in Counter(_tokens(cand_repeat)).items():
        cw[w] += n * max(1, repeat)
    rn = Counter(verify.numeric_values(verify.normalize_text(ref)))
    cn = Counter(verify.numeric_values(verify.normalize_text(cand)))
    for v, n in Counter(verify.numeric_values(verify.normalize_text(cand_repeat))).items():
        cn[v] += n * max(1, repeat)
    for k in range(1, page_numbers + 1):
        cw[str(k)] += 2
        cn[str(k)] += 2
    total = sum(rw.values())
    found = sum(min(n, cw[w]) for w, n in rw.items())
    missing_w = rw - cw
    missing_n = rn - cn
    return {"words": total, "found": found, "coverage": (found / total) if total else 1.0,
            "missing_words": [w for w, _ in missing_w.most_common(12)],
            "missing_numbers": sorted(missing_n.elements())[:20], "numbers": sum(rn.values()),
            "numbers_missing": sum(missing_n.values())}


COVERAGE_MIN = 0.98


def gate_coverage(name: str, cov: dict, ref_label: str, cand_label: str) -> verify.Gate:
    pct = verify.id_decimal(cov["coverage"] * 100, 2)
    if cov["words"] == 0:
        return verify.Gate(name, True, f"{ref_label} tidak berisi teks", cov)
    ok = cov["coverage"] >= COVERAGE_MIN and cov["numbers_missing"] == 0
    detail = (f"{pct}% kata {ref_label} ditemukan di {cand_label} ({cov['found']:,}/{cov['words']:,}); "
              f"angka {cov['numbers'] - cov['numbers_missing']:,}/{cov['numbers']:,} utuh").replace(",", ".")
    if cov["numbers_missing"]:
        detail += f"; angka tidak ditemukan: {', '.join(cov['missing_numbers'][:8])}"
    if cov["coverage"] < COVERAGE_MIN and cov["missing_words"]:
        detail += f"; contoh kata hilang: {', '.join(cov['missing_words'][:6])}"
    return verify.Gate(name, ok, detail, cov)


# ==========================================================================
# Operations
# ==========================================================================
def _copy_plain(src: Path, dst: Path) -> None:
    """Copy file *contents* only: no alternate data streams (Mark of the Web), no timestamps."""
    with open(src, "rb") as a, open(dst, "wb") as b:
        shutil.copyfileobj(a, b, 1024 * 1024)


def _decrypt_office(src: Path, dst: Path, password: str | None) -> str:
    """Working copy of a Word document; a password-protected one is decrypted here, so Word or LibreOffice
    only ever get a plain file and never the password.

    Why not let Word open it with the password: in a measurement (Word 16) every Word that had opened an
    encrypted .docx never finished exiting after Quit: a dead WINWORD.EXE holding ~60 MB and ~900
    handles that nothing can terminate (4 of 4 runs; also with a bare PowerShell script, where Quit
    itself hung), while plain documents never did (0 of 10). Decrypting (msoffcrypto-tool: agile/standard OOXML, .doc RC4
    and CryptoAPI) also answers a wrong password in under a second instead of after starting Word.

    Returns "plain" (not encrypted), "decrypted", or "word" (an encryption msoffcrypto cannot read:
    the encrypted copy is passed on and Word has to open it with the password)."""
    import msoffcrypto
    from msoffcrypto import exceptions as mexc
    with open(src, "rb") as f:
        try:
            office_file = msoffcrypto.OfficeFile(f)
            encrypted = office_file.is_encrypted()
        except Exception:                  # .rtf, .odt, or a format msoffcrypto does not know: no Office encryption
            encrypted = False
        if not encrypted:
            f.seek(0)
            with open(dst, "wb") as b:
                shutil.copyfileobj(f, b, 1024 * 1024)
            return "plain"
        if not password:
            raise PasswordRequired("Dokumen terkunci password. Masukkan password untuk membukanya.")
        try:
            office_file.load_key(password=password, verify_password=True)
        except mexc.InvalidKeyError:
            raise PasswordRequired("Password salah untuk dokumen ini.") from None
        except (mexc.DecryptionError, mexc.FileFormatError, NotImplementedError, ValueError):
            _copy_plain(src, dst)
            return "word"
        try:
            with open(dst, "wb") as b:
                office_file.decrypt(b)
        except mexc.InvalidKeyError:
            raise PasswordRequired("Password salah untuk dokumen ini.") from None
        except (mexc.DecryptionError, mexc.FileFormatError, NotImplementedError, ValueError):
            _copy_plain(src, dst)
            return "word"
    return "decrypted"


def _publish_copy(tmp: Path, final: Path) -> Path:
    staged = safeio.temp_sibling(final)
    try:
        _copy_plain(tmp, staged)
        return safeio.publish(staged, final)
    except Exception:
        safeio.discard(staged)
        raise


def _choose(engine: str, direction: str) -> str:
    w, lo = word_info(), libreoffice_path()
    if engine == "auto":
        if direction == "to_word":
            # built-in by default: in bench/office_bench.py it kept layout better than Word's own PDF reflow
            # on every document (SSIM 0.92-0.99 vs 0.82-0.89), never lost text (Word lost 2.9% of a
            # scan), and took 0.5-8 s instead of 8-17 s; Word stays selectable (docs/DECISIONS.md D13)
            return "builtin"
        if w:
            return "word"
        if lo:
            return "libreoffice"
        raise OfficeError("Konversi Word → PDF membutuhkan Microsoft Word atau LibreOffice di komputer ini; "
                          "keduanya tidak ditemukan.")
    if engine == "word" and not w:
        raise OfficeError("Microsoft Word tidak terpasang di komputer ini. Pilih konverter bawaan.")
    if engine == "libreoffice" and (direction != "to_pdf" or not lo):
        raise OfficeError("LibreOffice tidak ditemukan." if not lo else "LibreOffice hanya dipakai untuk Word → PDF.")
    if engine == "builtin" and direction == "to_pdf":
        raise OfficeError("Konverter bawaan hanya untuk PDF → Word.")
    if engine not in ("word", "libreoffice", "builtin"):
        raise OfficeError(f"Engine tidak dikenal: {engine}")
    return engine


ENGINE_LABEL = {"word": "Microsoft Word", "libreoffice": "LibreOffice", "builtin": "Konverter bawaan PDF Manager"}


def pdf_to_word(src, engine: str = "auto", ocr: str = "auto", lang: str = "ind+eng", keep_scan_images: bool = False,
                out_dir=None, password: str | None = None, progress: Progress = _noop, cancel=None) -> dict:
    """PDF -> .docx. engine: auto (= builtin, see _choose) | word (Word's own PDF reflow) | builtin.
    ocr: auto (scanned pages without text are OCR'd first) | off."""
    import pikepdf
    from docx import Document
    from . import ops, pdfinfo
    t0 = time.perf_counter()
    src = Path(src)
    eng = _choose(engine, "to_word")
    warnings: list[str] = []
    gates: list[verify.Gate] = []
    notes: dict = {}
    with tempfile.TemporaryDirectory(prefix="pdfm-office-") as td:
        work = Path(td) / f"pdfm-{os.urandom(6).hex()}.pdf"
        progress(0.02, "Menyiapkan salinan kerja")
        with pdfinfo.open_pdf(src, password) as pdf:
            n_pages = len(pdf.pages)
            if pdf.is_encrypted:
                pdf.save(work)              # decrypted private copy: Word/OCR never need the password
            else:
                _copy_plain(src, work)
        classes = pdfinfo.classify_pages(work)
        scans = [c["page"] - 1 for c in classes if c["kind"] == "scan"]
        scanned_with_text = [c["page"] - 1 for c in classes if c["kind"] == "scan_ocr"]
        ocr_pages: list[int] = []
        if scans and ocr == "auto":
            progress(0.05, f"OCR {len(scans)} halaman hasil scan (Tesseract)…")
            ocr_out = Path(td) / f"pdfm-{os.urandom(6).hex()}.pdf"
            args = ["--mode", "skip", "-l", lang, "--rasterizer", "pypdfium", "--output-type", "pdf", "-O", "0",
                    "-j", str(max(1, (os.cpu_count() or 2) - 1)), "--tesseract-timeout", "300"]
            ops._ocrmypdf(work, ocr_out, args, model="best", pdfa=False, timeout=4 * 3600, cancel=cancel)
            work, ocr_pages = ocr_out, scans
            notes["ocr_pages"] = len(scans)
        elif scans:
            warnings.append(f"{len(scans)} halaman hasil scan tidak punya teks; tanpa OCR halaman itu hanya menjadi gambar.")
        text_scans = set(ocr_pages) | set(scanned_with_text)   # their full-page picture is the text itself
        out = Path(td) / "hasil.docx"
        if eng == "word":
            progress(0.1, "Membuka Microsoft Word…")
            with _PdfWarningSuppressed((word_info() or {}).get("version", "")):
                ev = run_word({"mode": "todocx", "input": str(work), "output": str(out), "text_out": None,
                               "password": None, "pdfa": False, "markup": False, "bookmarks": True},
                              timeout=max(300, 20 * n_pages), cancel=cancel, progress=progress)
            notes["word_version"] = ev.get("started", {}).get("version")
            if ocr_pages:
                notes["note"] = "Halaman hasil scan dikonversi Word dari lapisan teks OCR."
        else:
            stats = pdf2docx_convert(work, out, text_scans, keep_scan_images, progress, cancel)
            notes["layout"] = stats
            if stats.get("pictures_scan_skipped"):
                notes["note"] = (f"{stats['pictures_scan_skipped']} gambar scan halaman penuh diganti teks hasil OCR "
                                 "(centang 'Sertakan gambar scan' untuk menyimpannya juga).")
        if not out.is_file() or out.stat().st_size == 0:
            raise OfficeError("Konversi tidak menghasilkan file .docx")
        progress(0.85, "Memverifikasi hasil")
        try:
            Document(str(out))
            gates.append(verify.Gate("G1 paket .docx", True, "File .docx valid dan bisa dibuka python-docx"))
        except Exception as e:
            raise OfficeError(f"File .docx hasil konversi rusak: {e}") from e
        ref = "\n".join(verify.page_texts(work))
        dt = docx_text(out, n_pages)
        cov = coverage(ref, dt["body"], cand_repeat=dt["hf"], repeat=n_pages,
                       page_numbers=n_pages if dt["page_field"] else 0)
        g = gate_coverage("G2 teks lengkap", cov, "PDF", "Word")
        gates.append(g)
        if not g.passed:
            warnings.append("Sebagian teks PDF tidak ditemukan di file Word: " + g.detail)
        final = safeio.candidate_path(src, "", out_dir, ".docx")
        published = _publish_copy(out, final)
    return {"operation": "pdf_to_word", "status": "ok", "inputs": [str(src)], "outputs": [str(published)],
            "output": str(published), "size_out": published.stat().st_size, "engine": ENGINE_LABEL[eng],
            "pages": n_pages, "gates": [x.to_json() for x in gates], "warnings": warnings,
            "coverage": round(cov["coverage"], 5), "duration_s": round(time.perf_counter() - t0, 2), **notes}


def pdf2docx_convert(src: Path, out: Path, scan_pages: set, keep_scan_images: bool, progress, cancel) -> dict:
    from . import pdf2docx
    return pdf2docx.convert(src, out, scan_pages=scan_pages, keep_scan_images=keep_scan_images,
                            progress=progress, cancel=cancel)


def word_to_pdf(src, engine: str = "auto", pdfa: bool = False, markup: bool = False, bookmarks: bool = True,
                out_dir=None, password: str | None = None, progress: Progress = _noop, cancel=None) -> dict:
    """.docx/.doc/.rtf/.odt -> PDF with Microsoft Word (or LibreOffice when Word is absent)."""
    from . import ops, pdfinfo
    t0 = time.perf_counter()
    src = Path(src)
    if src.suffix.lower() not in WORD_INPUTS:
        raise OfficeError(f"Format {src.suffix or '(tanpa ekstensi)'} tidak didukung. Pilih .docx, .doc, .rtf, atau .odt.")
    eng = _choose(engine, "to_pdf")
    warnings: list[str] = []
    gates: list[verify.Gate] = []
    notes: dict = {}
    with tempfile.TemporaryDirectory(prefix="pdfm-office-") as td:
        work = Path(td) / f"pdfm-{os.urandom(6).hex()}{src.suffix.lower()}"
        protection = _decrypt_office(src, work, password)
        if protection == "decrypted":
            notes["decrypted"] = True
        elif protection == "word" and eng != "word":
            raise OfficeError("Enkripsi dokumen ini hanya bisa dibuka oleh Microsoft Word.")
        out = Path(td) / "hasil.pdf"
        ref_text = ""
        if eng == "word":
            progress(0.05, "Membuka Microsoft Word…")
            text_out = Path(td) / "teks.txt"
            ev = run_word({"mode": "topdf", "input": str(work), "output": str(out), "text_out": str(text_out),
                           "password": (password or None) if protection == "word" else None,
                           "pdfa": bool(pdfa), "markup": bool(markup),
                           "bookmarks": bool(bookmarks)}, timeout=900, cancel=cancel, progress=progress)
            notes["word_version"] = ev.get("started", {}).get("version")
            notes["word_pages"] = ev.get("opened", {}).get("pages")
            if text_out.is_file():
                ref_text = text_out.read_text(encoding="utf-8", errors="replace")
        else:
            progress(0.1, "Mengonversi dengan LibreOffice…")
            _run_libreoffice(work, Path(td), cancel)
            produced = Path(td) / (work.stem + ".pdf")
            if produced.is_file():
                produced.replace(out)
            if pdfa:
                warnings.append("PDF/A hanya dibuat oleh engine Microsoft Word; hasil LibreOffice berupa PDF biasa.")
            if work.suffix == ".docx":
                try:
                    ref_text = docx_text(work)["body"]
                except Exception:
                    ref_text = ""
        if not out.is_file() or out.stat().st_size == 0:
            raise OfficeError("Konversi tidak menghasilkan PDF")
        progress(0.85, "Memverifikasi PDF")
        g1 = verify.gate_structure(out)
        gates.append(g1)
        if not g1.passed:
            raise OfficeError(f"PDF hasil konversi gagal verifikasi struktur: {g1.detail}")
        g2 = verify.gate_render(out, out, check_geometry=False)
        gates.append(g2)
        if not g2.passed:
            raise OfficeError(f"PDF hasil konversi tidak bisa dirender: {g2.detail}")
        pdf_text = "\n".join(verify.page_texts(out))
        if ref_text:
            cov = coverage(ref_text, pdf_text)
            g3 = gate_coverage("G3 teks lengkap", cov, "dokumen Word", "PDF")
            gates.append(g3)
            notes["coverage"] = round(cov["coverage"], 5)
            if not g3.passed:
                warnings.append("Sebagian teks dokumen tidak ditemukan di PDF (teks tersembunyi atau lacak perubahan "
                                "yang dihapus juga dihitung): " + g3.detail)
        with pdfinfo.open_pdf(out) as pdf:
            n_pages = len(pdf.pages)
            if pdfa:
                notes["pdfa_claim"] = pdfinfo._pdfa_claim(pdf) or "tidak ada"
        final = safeio.candidate_path(src, "", out_dir, ".pdf")
        published = _publish_copy(out, final)
    return {"operation": "word_to_pdf", "status": "ok", "inputs": [str(src)], "outputs": [str(published)],
            "output": str(published), "size_out": published.stat().st_size, "engine": ENGINE_LABEL[eng],
            "pages": n_pages, "gates": [x.to_json() for x in gates], "warnings": warnings,
            "duration_s": round(time.perf_counter() - t0, 2), **notes}


def _run_libreoffice(src: Path, outdir: Path, cancel) -> None:
    """soffice --headless with a private, throw-away profile (does not touch a running LibreOffice)."""
    exe = libreoffice_path()
    if exe is None:
        raise OfficeError("LibreOffice tidak ditemukan")
    profile = (outdir / "lo-profile").as_uri()
    args = ["--headless", "--norestore", "--nologo", "--nodefault", "--nolockcheck", "--nofirststartwizard",
            f"-env:UserInstallation={profile}", "--convert-to", "pdf", "--outdir", str(outdir), str(src)]
    try:
        engines.run(exe, args, timeout=900, memory_mb=4096, cancel=cancel, extra_path=[exe.parent],
                    extra_env={"USERPROFILE": os.environ.get("USERPROFILE", "")})
    except engines.EngineError as e:
        raise OfficeError(f"LibreOffice gagal: {e.stderr.strip()[-300:]}") from e
