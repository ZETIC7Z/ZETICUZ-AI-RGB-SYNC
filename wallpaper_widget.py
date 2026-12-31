"""Desktop wallpaper widget: live 3D laptop simulator (ZETICUZ branded) rendered behind desktop icons."""
import ctypes
import threading
import time
import tkinter as tk
from ctypes import wintypes

from PIL import ImageTk

u32 = ctypes.windll.user32


def _find_workerw() -> int:
    progman = u32.FindWindowW("Progman", None)
    res = wintypes.DWORD()
    u32.SendMessageTimeoutW(progman, 0x052C, 0, 0, 0, 1000, ctypes.byref(res))
    out = []

    def cb(h, l):
        if u32.FindWindowExW(h, 0, "SHELLDLL_DefView", None):
            w = u32.FindWindowExW(0, h, "WorkerW", None)
            if w:
                out.append(w)
        return True
    u32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(cb), 0)
    return out[0] if out else 0


class WallpaperWidget:
    def __init__(self, root, sim, get_state, fps=18):
        self.root, self.sim, self.get_state, self.fps = root, sim, get_state, fps
        self.win = None
        self.label = None
        self._running = False
        self._img = None
        self._frame = None
        self._lock = threading.Lock()

    @property
    def active(self):
        return self._running

    def start(self):
        if self._running:
            return
        self._running = True
        sw, sh = u32.GetSystemMetrics(0), u32.GetSystemMetrics(1)
        self.size = (sw, sh)
        self.win = tk.Toplevel(self.root)
        self.win.overrideredirect(True)
        self.win.geometry(f"{sw}x{sh}+0+0")
        self.win.configure(bg="#05060A")
        self.label = tk.Label(self.win, bg="#05060A", bd=0)
        self.label.pack(fill="both", expand=True)
        self.win.update_idletasks()
        try:
            hwnd = u32.GetParent(self.win.winfo_id()) or self.win.winfo_id()
            ww = _find_workerw()
            if ww:
                u32.SetParent(hwnd, ww)
                u32.SetWindowPos(hwnd, 0, 0, 0, sw, sh, 0x0004 | 0x0010)
            else:
                u32.SetWindowPos(hwnd, 1, 0, 0, sw, sh, 0x0010)  # HWND_BOTTOM
        except Exception:
            pass
        threading.Thread(target=self._render_loop, daemon=True).start()
        self._tick()

    def stop(self):
        self._running = False
        try:
            if self.win:
                self.win.destroy()
        except Exception:
            pass
        self.win = None

    def _render_loop(self):
        t0 = time.perf_counter()
        sw, sh = self.size
        rw = 960 if sw >= 960 else sw
        rh = int(rw * sh / sw)
        while self._running:
            ts = time.perf_counter()
            try:
                st = self.get_state()
                im = self.sim.render(rw, rh, st["colors"], t=ts - t0, bars=st["bars"], bass=st["bass"], wall=True)
                if (rw, rh) != (sw, sh):
                    im = im.resize((sw, sh))
                with self._lock:
                    self._frame = im
            except Exception:
                pass
            time.sleep(max(0.005, 1.0 / self.fps - (time.perf_counter() - ts)))

    def _tick(self):
        if not self._running or not self.win:
            return
        with self._lock:
            fr, self._frame = self._frame, None
        if fr is not None:
            self._img = ImageTk.PhotoImage(fr)
            self.label.configure(image=self._img)
        self.win.after(40, self._tick)
