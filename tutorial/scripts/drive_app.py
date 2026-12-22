"""Run the real PDF Manager GUI, drive it through its own JS functions and capture screenshots.

Usage: python drive_app.py <demo_dir> <shots_dir>
Uses PDFM_DATA (set by caller) so the user's real settings/history are untouched.
"""
import ctypes
import ctypes.wintypes as wt
import json
import sys
import threading
import time
import traceback
from pathlib import Path

ctypes.windll.shcore.SetProcessDpiAwareness(2)
sys.path.insert(0, r"C:\Data F\pdfmanager")

import webview  # noqa: E402
from PIL import ImageGrab  # noqa: E402

from pdfm import APP_NAME, __version__  # noqa: E402
from pdfm.gui import Bridge, build_html, UI_DIR  # noqa: E402

DEMO = Path(sys.argv[1])
SHOTS = Path(sys.argv[2])
SHOTS.mkdir(parents=True, exist_ok=True)
REPORT = DEMO / "Laporan Tahunan 2026 (scan).pdf"
MERGE = [DEMO / "1. Surat Undangan.pdf", DEMO / "2. Lampiran A.pdf", DEMO / "3. Lampiran B.pdf"]
TITLE = f"{APP_NAME} {__version__}"
u32 = ctypes.windll.user32
dwm = ctypes.windll.dwmapi
meta = {}


def hwnd():
    return u32.FindWindowW(None, TITLE)


def bounds(h):
    r = wt.RECT()
    dwm.DwmGetWindowAttribute(h, 9, ctypes.byref(r), ctypes.sizeof(r))  # DWMWA_EXTENDED_FRAME_BOUNDS
    pt = wt.POINT(0, 0)
    u32.ClientToScreen(h, ctypes.byref(pt))
    return (r.left, r.top, r.right, r.bottom), (pt.x - r.left, pt.y - r.top)


class Driver:
    def __init__(self, window):
        self.w = window

    def js(self, code):
        return self.w.evaluate_js(code)

    def wait(self, cond, timeout=240, step=0.5):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                if self.js(cond):
                    return True
            except Exception:
                pass
            time.sleep(step)
        raise TimeoutError(cond)

    def shot(self, name, hl=(), settle=0.8):
        time.sleep(settle)
        h = hwnd()
        u32.SetForegroundWindow(h)
        time.sleep(0.3)
        box, origin = bounds(h)
        dpr = self.js("window.devicePixelRatio")
        rects = []
        for sel in hl:
            r = self.js(f"(() => {{ const e = document.querySelector({json.dumps(sel)}); if (!e) return null;"
                        f" const b = e.getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; }})()")
            if r:
                rects.append({"sel": sel, "rect": [origin[0] + r[0] * dpr, origin[1] + r[1] * dpr, r[2] * dpr, r[3] * dpr]})
        ImageGrab.grab(bbox=box, all_screens=True).save(SHOTS / f"{name}.png")
        meta[name] = {"size": [box[2] - box[0], box[3] - box[1]], "highlights": rects}
        (SHOTS / "meta.json").write_text(json.dumps(meta, indent=1))
        print("shot", name, flush=True)

    def drop(self, paths):
        self.js(f"__T.onDrop({json.dumps([str(p) for p in paths])})")

    def show(self, view):
        self.js(f"__T.show({json.dumps(view)})")
        time.sleep(0.4)

    def job_done(self, group, n=1):
        return (f"[...__T.S.jobs.values()].filter(j => j.group === {json.dumps(group)} && "
                f"['done','failed','cancelled'].includes(j.status)).length >= {n}")

    def run(self):
        w = self.w
        self.wait("window.pywebview && window.pywebview.api && __T.S.info !== null")
        time.sleep(1.5)
        # --- 1. home / compress
        self.shot("01_home", hl=["#nav", "#dz"])
        self.drop([REPORT])
        self.wait("__T.S.inputs.compress && __T.S.inputs.compress.length === 1")
        self.js("document.querySelector('#main').scrollTop = 0")
        self.shot("02_compress_ready", hl=["#files", "#form", "#run"])
        self.js("document.querySelector('#run').click()")
        self.wait("[...__T.S.jobs.values()].some(j => j.group === 'compress' && j.status === 'running')", 30, 0.2)
        time.sleep(2.0)
        self.shot("03_compress_running", hl=[".job"], settle=0.2)
        self.wait(self.job_done("compress"), 600)
        self.shot("04_compress_done", hl=[".job"])
        self.js("const b=[...document.querySelectorAll('[data-act=report]')][0]; b && b.click()")
        time.sleep(0.6)
        self.js("const r=document.querySelector('.results'); r && (r.scrollTop = 0)")
        self.shot("05_compress_report", hl=[".job"])
        # --- 2. merge
        self.show("merge")
        self.drop(MERGE)
        self.wait("__T.S.inputs.merge && __T.S.inputs.merge.length === 3")
        self.shot("06_merge_ready", hl=["#files", "#run"])
        self.js("document.querySelector('#run').click()")
        self.wait(self.job_done("merge"), 120)
        self.shot("07_merge_done", hl=[".job"])
        # --- 3. split (options only)
        self.show("split")
        self.drop([REPORT])
        self.wait("__T.S.inputs.split && __T.S.inputs.split.length === 1")
        self.shot("08_split", hl=["#form"])
        # --- 4. organize
        self.show("organize")
        self.drop([REPORT])
        self.wait("__T.S.org && __T.S.org.pages.length === 4 && Object.keys(__T.S.org.thumbs).length === 4", 120)
        time.sleep(1)
        self.js("document.querySelectorAll('#org-grid .tile')[2].click()")
        self.shot("09_organize", hl=["#org-bar", "#org-grid"])
        # --- 5. OCR
        self.show("ocr")
        self.drop([REPORT])
        self.wait("__T.S.inputs.ocr && __T.S.inputs.ocr.length === 1")
        self.shot("10_ocr_ready", hl=["#form", "#run"])
        self.js("document.querySelector('#run').click()")
        self.wait(self.job_done("ocr"), 900)
        self.shot("11_ocr_done", hl=[".job"])
        # --- 6. security
        self.show("protect")
        self.drop([MERGE[0]])
        self.wait("__T.S.inputs.protect && __T.S.inputs.protect.length === 1")
        for k in ("user_password", "user_password2"):
            self.js(f"(() => {{ const i = document.getElementById('f-{k}'); i.value = 'contoh123'; i.dispatchEvent(new Event('input')); }})()")
        self.shot("12_protect", hl=["#form"])
        # --- 7. stamps
        self.show("watermark")
        self.drop([REPORT])
        self.wait("__T.S.inputs.watermark && __T.S.inputs.watermark.length === 1")
        self.shot("13_watermark", hl=["#form"])
        self.show("page_numbers")
        self.drop([REPORT])
        self.wait("__T.S.inputs.page_numbers && __T.S.inputs.page_numbers.length === 1")
        self.shot("14_page_numbers", hl=["#form"])
        # --- 8. info
        self.show("info")
        self.drop([REPORT])
        self.wait("__T.S.infoView !== null && document.querySelector('#info-out') && "
                  "!document.querySelector('#info-out').textContent.includes('Menganalisis')", 180)
        self.shot("15_info", hl=["#info-out"])
        # --- 9. history & settings
        self.show("history")
        time.sleep(1)
        self.shot("16_history")
        self.show("settings")
        time.sleep(2.5)
        self.js(r"""document.querySelectorAll('dd.mono').forEach(d => { if (d.textContent.includes('PDF Manager') || d.textContent.includes(':\\')) d.textContent = '%LOCALAPPDATA%\\PDF Manager'; })""")
        self.shot("17_settings", hl=["#od-pick", "#s-theme"])
        # dark theme
        self.js("__T.call('update_settings', {theme: 'dark'}).then(s => { __T.S.settings = s; __T.applyTheme(); })")
        time.sleep(0.8)
        self.show("compress")
        self.shot("18_dark")
        print("ALL DONE", flush=True)


def demo_html():
    html = build_html()
    i = html.rindex("})();")
    hook = "window.__T = { get S() { return S; }, show, onDrop, call, applyTheme };\n"
    return html[:i] + hook + html[i:]


def main():
    bridge = Bridge()
    window = webview.create_window(TITLE, html=demo_html(), js_api=bridge, width=1280, height=780,
                                   x=40, y=40, min_size=(980, 640), background_color="#F6F7F9",
                                   on_top=True, text_select=True)
    bridge._window = window
    window.events.loaded += bridge._bind

    def go():
        try:
            Driver(window).run()
        except Exception:
            traceback.print_exc()
        finally:
            bridge._jobs.shutdown()
            window.destroy()

    def start():
        threading.Thread(target=go, daemon=True).start()

    webview.start(start, gui="edgechromium", private_mode=True, icon=str(UI_DIR / "pdfmanager.ico"))


if __name__ == "__main__":
    main()
