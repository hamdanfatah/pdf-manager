"""Open the real installer, capture Welcome + Directory pages, then terminate it before installing."""
import ctypes
import ctypes.wintypes as wt
import subprocess
import sys
import time
from pathlib import Path

ctypes.windll.shcore.SetProcessDpiAwareness(2)
from PIL import ImageGrab  # noqa: E402

u32 = ctypes.windll.user32
EXE = r"C:\Data F\pdfmanager\dist\PDF-Manager-1.0.0-setup.exe"
OUT = Path(sys.argv[1])
WNDENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def top_windows(pid):
    found = []

    def cb(h, _):
        p = wt.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u32.IsWindowVisible(h):
            found.append(h)
        return True
    u32.EnumWindows(WNDENUM(cb), 0)
    return found


def children(h):
    out = []

    def cb(c, _):
        buf = ctypes.create_unicode_buffer(64)
        u32.GetClassNameW(c, buf, 64)
        txt = ctypes.create_unicode_buffer(512)
        u32.GetWindowTextW(c, txt, 512)
        out.append((c, buf.value, txt.value, u32.GetDlgCtrlID(c), u32.IsWindowVisible(c)))
        return True
    u32.EnumChildWindows(h, WNDENUM(cb), 0)
    return out


def grab(h, name):
    u32.SetForegroundWindow(h)
    time.sleep(0.6)
    r = wt.RECT()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(h, 9, ctypes.byref(r), ctypes.sizeof(r))
    ImageGrab.grab(bbox=(r.left, r.top, r.right, r.bottom), all_screens=True).save(OUT / f"{name}.png")
    print("shot", name)


p = subprocess.Popen([EXE])
try:
    win = None
    for _ in range(60):
        time.sleep(0.5)
        ws = top_windows(p.pid)
        if ws:
            win = ws[0]
            break
    time.sleep(1.5)
    buf = ctypes.create_unicode_buffer(256)
    u32.GetWindowTextW(win, buf, 256)
    print("title:", buf.value)
    grab(win, "i1_welcome")
    nxt = u32.GetDlgItem(win, 1)
    u32.SendMessageW(nxt, 0x00F5, 0, 0)  # BM_CLICK -> directory page
    time.sleep(1.5)
    for c, cls, txt, cid, vis in children(win):
        if cls == "Edit" and vis:
            u32.SendMessageW(c, 0x000C, 0, ctypes.c_wchar_p("C:\\Users\\NamaAnda\\AppData\\Local\\Programs\\PDF Manager\\"))
            u32.SendMessageW(c, 0x00B1, -1, 0)  # EM_SETSEL: deselect
            u32.SendMessageW(u32.GetDlgItem(win, 1), 0x00F4, 1, 1)  # keep Instal as default look
            print("dir field replaced")
    time.sleep(0.5)
    grab(win, "i2_directory")
finally:
    p.kill()
    p.wait()
    print("installer terminated, rc", p.returncode)
