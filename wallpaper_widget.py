"""60 FPS Photorealistic DJ Club Booth & Detailed Alienware 17 R3 Live Desktop Wallpaper (v1.3.0).

Features:
  - Perceptual Neon Color Engine (_neon): zero muddy brown, pure glowing club neon with white-hot cores
  - Detailed Alienware 17 R3 on DJ table: individual dark keycaps with neon backlit grid & visible
    backlit key letters, glowing ALIENWARE hinge logo, Alienhead Power Button, recessed Touchpad
    with physical left/right buttons, and dual neon front-lip Tron strips
  - Twin 3-stack PA speaker towers: Left strictly synced to L-Strip, Right strictly synced to R-Strip
  - 6 overhead moving-head club laser fans + truss strobe bar
  - Spinning dual-deck DJ controller platters, live 4-ch VU meters & stereo crossfader
  - Live ZETICUZ DJ PRO laptop screen (scrolling dual waveforms, BPM & DJ playlist)
"""
import colorsys
import ctypes
import math
import os
import random
import sys
import time
import tkinter as tk
from ctypes import wintypes

from PIL import Image, ImageDraw, ImageFilter, ImageTk

u32 = ctypes.windll.user32


def _asset(rel: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(base, rel)
    if os.path.exists(p):
        return p
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), rel)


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


def _lum(c) -> float:
    return max(c[0], c[1], c[2]) / 255.0


def _neon_rgb(c, boost: float = 1.0, core_white: float = 0.0) -> tuple[int, int, int]:
    """Converts any lit hardware RGB into crisp, vivid, zero-mud nightclub neon."""
    v = max(c[0], c[1], c[2]) / 255.0
    if v < 0.05:
        return (0, 0, 0)
    h, s, _ = colorsys.rgb_to_hsv(c[0] / 255.0, c[1] / 255.0, c[2] / 255.0)
    # Lock saturation high (never muddy brown/grey) and perceptually lift luminance
    s_n = max(0.0, min(1.0, (0.94 if s > 0.15 else s) * (1.0 - core_white * 0.55)))
    v_n = min(1.0, (0.44 + 0.56 * (v ** 0.58)) * boost)
    r, g, b = colorsys.hsv_to_rgb(h, s_n, v_n)
    if core_white > 0.0:
        r = r + (1.0 - r) * core_white
        g = g + (1.0 - g) * core_white
        b = b + (1.0 - b) * core_white
    return (int(r * 255), int(g * 255), int(b * 255))


def _nhex(c, boost: float = 1.0, core_white: float = 0.0) -> str:
    r, g, b = _neon_rgb(c, boost, core_white)
    return f"#{r:02x}{g:02x}{b:02x}"


DJ_PLAYLIST = [
    ("01", "ZETICUZ - Midnight Bass Drop", "128", "8A"),
    ("02", "Neon Pulse - Club Anthem VIP", "130", "9A"),
    ("03", "Alienware 17 R3 - Subwave",    "126", "7A"),
    ("04", "Laser Horizon - Manila Edit",  "132", "10A"),
    ("05", "Disco Supernova - NYE 2027",   "124", "11A"),
    ("06", "Cyber Groove - Deep Bassline", "128", "6A"),
]

# Authentic Alienware 17 R3 keyboard rows (zone_name, row_index, text_label)
KB_LETTER_ROWS = [
    ("Macro",    ["M1", "M2", "M3", "M4"]),
    ("KB Left",  ["1 2 3 4", "Q W E R", "A S D F", "Z X C V"]),
    ("KB Mid",   ["5 6 7 8", "T Y U I", "G H J K", "B N M ,"]),
    ("KB Right", ["9 0 - =", "O P [ ]", "L ; '  ", ". /  ^ "]),
    ("Numpad",   ["7 8 9",   "4 5 6",   "1 2 3",   "0 . E"]),
]


class WallpaperWidget:
    """True 60 FPS DJ Booth & Detailed Alienware 17 R3 Live Wallpaper hosted behind desktop icons."""

    def __init__(self, root, sim, get_state, fps: int = 60):
        self.root = root
        self.sim = sim
        self.get_state = get_state
        self.fps = max(30, min(60, int(fps)))
        self.win = None
        self.canvas = None
        self._running = False
        self._bg_photo = None
        self._t0 = 0.0
        self._platter_l = 0.0
        self._platter_r = 0.0
        self._wave_scroll = 0.0
        self._track_idx = 0
        self._last_track_t = 0.0
        self._last_tick = 0.0
        self.measured_fps = 0.0
        self._fps_n = 0
        self._fps_t0 = 0.0
        self._items = {}

    @property
    def active(self) -> bool:
        return self._running

    def start(self, preview_size: tuple[int, int] | None = None):
        if self._running:
            return
        self._running = True
        if preview_size is not None:
            sw, sh = preview_size
        else:
            sw, sh = u32.GetSystemMetrics(0), u32.GetSystemMetrics(1)
        self.sw, self.sh = sw, sh

        self.win = tk.Toplevel(self.root)
        if preview_size is None:
            self.win.overrideredirect(True)
            self.win.geometry(f"{sw}x{sh}+0+0")
        else:
            self.win.title("ZETICUZ DJ Stage Live Wallpaper Preview (60 FPS)")
            self.win.geometry(f"{sw}x{sh}+60+60")
        self.win.configure(bg="#05060A")

        self.canvas = tk.Canvas(self.win, width=sw, height=sh, bg="#05060A", highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.win.update_idletasks()

        if preview_size is None:
            try:
                hwnd = u32.GetParent(self.win.winfo_id()) or self.win.winfo_id()
                ww = _find_workerw()
                if ww:
                    u32.SetParent(hwnd, ww)
                    u32.SetWindowPos(hwnd, 0, 0, 0, sw, sh, 0x0004 | 0x0010)
                else:
                    u32.SetWindowPos(hwnd, 1, 0, 0, sw, sh, 0x0010)
            except Exception:
                pass

        self._build_scene(sw, sh)
        self._t0 = time.perf_counter()
        self._last_tick = self._t0
        self._last_track_t = self._t0
        self._fps_t0 = self._t0
        self._fps_n = 0
        self._tick()

    def stop(self):
        self._running = False
        try:
            if self.win:
                self.win.destroy()
        except Exception:
            pass
        self.win = None
        self.canvas = None
        self._items.clear()

    def _build_scene(self, w: int, h: int):
        c = self.canvas
        c.delete("all")
        self._items.clear()

        def X(nx): return nx * w
        def Y(ny): return ny * h

        # 1. Pre-rendered photorealistic steady DJ booth stage plate (+ ZETICUZ wall crest)
        stage_p = _asset(os.path.join("assets", "dj_booth_stage.jpg"))
        if os.path.exists(stage_p):
            bg = Image.open(stage_p).convert("RGBA").resize((w, h), Image.LANCZOS)
        else:
            bg = Image.new("RGBA", (w, h), (10, 12, 18, 255))

        logo_p = _asset(os.path.join("assets", "ze_logo.png"))
        if os.path.exists(logo_p):
            try:
                lg = Image.open(logo_p).convert("RGBA")
                lh = int(h * 0.16)
                lw = int(lg.width * lh / lg.height)
                lg = lg.resize((lw, lh), Image.LANCZOS)
                a = lg.split()[3].point(lambda v: int(v * 0.48))
                lg.putalpha(a)
                bg.alpha_composite(lg, (int(w * 0.50 - lw / 2), int(h * 0.34)))
            except Exception:
                pass

        # Front DJ Booth Table "ZETICUZ" Logo (exact red-boxed lower panel below the neon LED bar!)
        wm_p = _asset(os.path.join("assets", "zeticuz_wordmark.png"))
        if os.path.exists(wm_p):
            try:
                from PIL import ImageEnhance
                wm = Image.open(wm_p).convert("RGBA")
                th = int(h * 0.088)
                tw = int(wm.width * th / wm.height)
                wm_r = wm.resize((tw, th), Image.LANCZOS)
                # Sleek dark-brushed silver look so the live overhead neon light reflection pops realistically!
                wm_dark = ImageEnhance.Brightness(wm_r).enhance(0.78)
                a_wm = wm_dark.split()[3].point(lambda v: int(v * 0.88))
                wm_dark.putalpha(a_wm)
                bg.alpha_composite(wm_dark, (int(w * 0.50 - tw / 2), int(h * 0.865)))
            except Exception:
                pass

        self._bg_photo = ImageTk.PhotoImage(bg.convert("RGB"))
        c.create_image(0, 0, anchor="nw", image=self._bg_photo)

        # Live Overhead Neon Glow Reflection right ABOVE the ZETICUZ table logo letters (7 synced zones!)
        self._items["logo_refl_top"] = []
        self._items["logo_refl_rim"] = []
        self._items["logo_txt_hi"] = []
        lx0, lx1 = 0.34, 0.66
        n_seg = 7
        sw_l = (lx1 - lx0) / n_seg
        for i in range(n_seg):
            rx0 = X(lx0 + i * sw_l)
            rx1 = X(lx0 + (i + 1) * sw_l + 0.001)
            # Soft upper light wash falling down from the table LED bar onto the top of ZETICUZ
            top_gl = c.create_line(rx0, Y(0.848), rx1, Y(0.848), fill="", width=max(4, int(h * 0.007)), capstyle="round")
            # Crisp specular neon highlight catching the top edge of the ZETICUZ letters
            rim_gl = c.create_line(rx0, Y(0.866), rx1, Y(0.866), fill="", width=max(2, int(h * 0.0032)), capstyle="round")
            self._items["logo_refl_top"].append(top_gl)
            self._items["logo_refl_rim"].append(rim_gl)


        # 2. Overhead truss neon bar strobe lines (outer glow + bright inner core)
        self._items["truss_l_gl"] = c.create_line(X(0.165), Y(0.124), X(0.495), Y(0.124), fill="", width=max(6, int(h * 0.009)), capstyle="round")
        self._items["truss_l_co"] = c.create_line(X(0.165), Y(0.124), X(0.495), Y(0.124), fill="", width=max(2, int(h * 0.003)), capstyle="round")
        self._items["truss_r_gl"] = c.create_line(X(0.505), Y(0.124), X(0.835), Y(0.124), fill="", width=max(6, int(h * 0.009)), capstyle="round")
        self._items["truss_r_co"] = c.create_line(X(0.505), Y(0.124), X(0.835), Y(0.124), fill="", width=max(2, int(h * 0.003)), capstyle="round")

        # 2b. Realistic Small Rising Club Smoke / CO2 Fog Plumes from Below (pre-rendered soft RGBA sprites -> 60 FPS!)
        self._smoke_photos = []
        self._items["smokes"] = []
        for sz, alpha_max, tint in ((int(w * 0.13), 46, (185, 205, 235)), (int(w * 0.10), 40, (215, 190, 230)), (int(w * 0.15), 36, (175, 215, 225))):
            sp = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sp)
            sd.ellipse((sz * 0.22, sz * 0.28, sz * 0.78, sz * 0.78), fill=(*tint, alpha_max))
            sd.ellipse((sz * 0.34, sz * 0.20, sz * 0.72, sz * 0.68), fill=(*tint, int(alpha_max * 0.85)))
            sp = sp.filter(ImageFilter.GaussianBlur(max(4, sz * 0.14)))
            self._smoke_photos.append(ImageTk.PhotoImage(sp))

        # 6 small rising fog puffs drifting up from behind the lower DJ booth & speaker edges
        smoke_starts = [0.20, 0.31, 0.45, 0.56, 0.69, 0.80]
        for si, sx_n in enumerate(smoke_starts):
            ph = self._smoke_photos[si % len(self._smoke_photos)]
            sy_n = 0.74 - (si % 3) * 0.09
            sid = c.create_image(X(sx_n), Y(sy_n), image=ph)
            self._items["smokes"].append({
                "id": sid, "x": sx_n, "y": sy_n,
                "vy": random.uniform(0.022, 0.042),
                "vx": random.uniform(-0.010, 0.010),
                "phase": random.uniform(0.0, 6.28),
                "base_x": sx_n,
            })

        # 3. 6 Overhead moving-head club laser fans (open dual neon rays + white-hot core + glowing lens)
        fixtures = [
            (0.228, 0.258), (0.330, 0.258), (0.433, 0.258),
            (0.567, 0.258), (0.670, 0.258), (0.772, 0.258),
        ]
        self._items["fixtures"] = fixtures
        self._items["beam_fans"] = []
        self._items["beam_cores"] = []
        self._items["beam_lens"] = []
        lr = max(5, int(w * 0.0085))
        for fx, fy in fixtures:
            px, py = X(fx), Y(fy)
            fan = c.create_line(px - 18, Y(0.68), px, py, px + 18, Y(0.68), fill="#00E5FF", width=max(2, int(w * 0.0022)))
            core = c.create_line(px, py, px, Y(0.68), fill="#FFFFFF", width=max(2, int(w * 0.0026)))
            lens = c.create_oval(px - lr, py - lr, px + lr, py + lr, fill="#00E5FF", outline="#FFFFFF", width=2)
            self._items["beam_fans"].append(fan)
            self._items["beam_cores"].append(core)
            self._items["beam_lens"].append(lens)

        # 4. 6 Club PA Speaker Woofer Neon Rings (outer halo + crisp neon rim + white-hot inner accent + center cap)
        woofers = [
            (0.086, 0.322, 0.052, 0.093, "L"),
            (0.086, 0.646, 0.052, 0.093, "L"),
            (0.086, 0.892, 0.052, 0.093, "L"),
            (0.914, 0.322, 0.052, 0.093, "R"),
            (0.914, 0.646, 0.052, 0.093, "R"),
            (0.914, 0.892, 0.052, 0.093, "R"),
        ]
        self._items["woofers"] = woofers
        self._items["spk_outer"] = []
        self._items["spk_core"] = []
        self._items["spk_cap"] = []
        for cx, cy, rx, ry, _ in woofers:
            o = c.create_oval(X(cx - rx), Y(cy - ry), X(cx + rx), Y(cy + ry), outline="#00FFA3", width=max(5, int(w * 0.0052)))
            co = c.create_oval(X(cx - rx * 0.96), Y(cy - ry * 0.96), X(cx + rx * 0.96), Y(cy + ry * 0.96), outline="#FFFFFF", width=max(1, int(w * 0.0016)))
            cap = c.create_oval(X(cx - rx * 0.28), Y(cy - ry * 0.28), X(cx + rx * 0.28), Y(cy + ry * 0.28), outline="#00FFA3", width=max(2, int(w * 0.0022)))
            self._items["spk_outer"].append(o)
            self._items["spk_core"].append(co)
            self._items["spk_cap"].append(cap)

        horns = [(0.086, 0.190), (0.086, 0.515), (0.914, 0.190), (0.914, 0.515)]
        self._items["horns"] = []
        for hx, hy in horns:
            self._items["horns"].append(
                c.create_rectangle(X(hx - 0.022), Y(hy - 0.022), X(hx + 0.022), Y(hy + 0.022), outline="#00E5FF", width=2)
            )

        # 5. DJ Booth Front Horizontal Neon LED Light Bar (11 synced neon segments + bright white-tinted inner tube)
        self._items["table_bar"] = []
        self._items["table_core"] = []
        bx0, bx1 = 0.186, 0.814
        seg_w = (bx1 - bx0) / 11.0
        for i in range(11):
            x0 = X(bx0 + i * seg_w)
            x1 = X(bx0 + (i + 1) * seg_w + 0.001)
            bar = c.create_rectangle(x0, Y(0.794), x1, Y(0.811), fill="#00FFA3", outline="")
            co = c.create_rectangle(x0, Y(0.799), x1, Y(0.805), fill="#FFFFFF", outline="")
            self._items["table_bar"].append(bar)
            self._items["table_core"].append(co)

        # 6. Spinning Dual-Deck DJ Controller & 4-Channel Mixer
        self._items["platters"] = []
        for pcx, pcy, side in ((0.499, 0.673, "L"), (0.701, 0.673, "R")):
            rx, ry = X(0.032), Y(0.0155)
            cx, cy = X(pcx), Y(pcy)
            ring = c.create_oval(cx - rx, cy - ry, cx + rx, cy + ry, outline="#00E5FF", width=max(3, int(w * 0.0028)))
            inner = c.create_oval(cx - rx * 0.52, cy - ry * 0.52, cx + rx * 0.52, cy + ry * 0.52, fill="#0D1118", outline="#FFFFFF", width=1)
            spokes = [c.create_line(cx, cy, cx + rx, cy, fill="#00FFA3", width=max(1, int(w * 0.0018))) for _ in range(6)]
            needle = c.create_line(cx, cy, cx + rx * 0.94, cy, fill="#FFFFFF", width=max(2, int(w * 0.0024)))
            self._items["platters"].append((cx, cy, rx, ry, ring, inner, spokes, needle, side))

        self._items["vu_leds"] = []
        for ch_i in range(4):
            vx = X(0.570 + ch_i * 0.0185)
            col_leds = []
            for seg in range(5):
                vy = Y(0.684 - seg * 0.0068)
                col_leds.append(c.create_rectangle(vx - 3, vy - 2, vx + 3, vy + 2, fill="#0F172A", outline=""))
            self._items["vu_leds"].append(col_leds)

        self._items["mixer_pads"] = [
            c.create_rectangle(X(px_n), Y(0.689), X(px_n + 0.007), Y(0.696), fill="#FF2A55", outline="")
            for px_n in (0.458, 0.466, 0.558, 0.578, 0.618, 0.638, 0.732, 0.742)
        ]
        self._items["xfader"] = c.create_rectangle(X(0.596), Y(0.691), X(0.604), Y(0.698), fill="#FFFFFF", outline="#00E5FF", width=1)

        # 7. DETAILED ALIENWARE 17 R3 ON LEFT SIDE OF DJ TABLE (Matching User's Exact Photo!)
        # 7a. Authentic VirtualDJ / Serato Mixing Software Screen (Dual Virtual Decks + Center Waveforms + Crate Sidebar + Playlist!)
        sx0, sy0, sx1, sy1 = X(0.255), Y(0.526), X(0.391), Y(0.656)
        sw_s, sh_s = sx1 - sx0, sy1 - sy0
        c.create_rectangle(sx0, sy0, sx1, sy1, fill="#081020", outline="#1E3A5F", width=1)
        # Top toolbar bar
        c.create_rectangle(sx0, sy0, sx1, sy0 + sh_s * 0.12, fill="#0F1C34", outline="")
        self._items["dj_hdr"] = c.create_text(
            sx0 + 4, sy0 + sh_s * 0.06, anchor="w", text="ZETICUZ DJ · 128 BPM · SYNC",
            fill="#38BDF8", font=("Consolas", max(5, int(sh_s * 0.075)), "bold")
        )
        # Left & Right Virtual Spinning Deck Platter Circles (exact Serato/VirtualDJ white/blue deck wheels!)
        dr = sh_s * 0.145
        dl_x, dl_y = sx0 + sw_s * 0.15, sy0 + sh_s * 0.31
        dr_x, dr_y = sx0 + sw_s * 0.85, sy0 + sh_s * 0.31
        c.create_oval(dl_x - dr, dl_y - dr, dl_x + dr, dl_y + dr, fill="#DCE8F8", outline="#38BDF8", width=2)
        c.create_oval(dl_x - dr * 0.32, dl_y - dr * 0.32, dl_x + dr * 0.32, dl_y + dr * 0.32, fill="#0F172A", outline="#38BDF8", width=1)
        c.create_oval(dr_x - dr, dr_y - dr, dr_x + dr, dr_y + dr, fill="#DCE8F8", outline="#F43F5E", width=2)
        c.create_oval(dr_x - dr * 0.32, dr_y - dr * 0.32, dr_x + dr * 0.32, dr_y + dr * 0.32, fill="#0F172A", outline="#F43F5E", width=1)
        self._items["vdeck_l"] = (dl_x, dl_y, dr, c.create_line(dl_x, dl_y, dl_x + dr * 0.9, dl_y, fill="#0284C7", width=2))
        self._items["vdeck_r"] = (dr_x, dr_y, dr, c.create_line(dr_x, dr_y, dr_x + dr * 0.9, dr_y, fill="#E11D48", width=2))
        # Mini green vertical level meters next to virtual decks
        self._items["scr_vu_l"] = c.create_rectangle(sx0 + sw_s * 0.28, sy0 + sh_s * 0.20, sx0 + sw_s * 0.30, sy0 + sh_s * 0.44, fill="#22C55E", outline="")
        self._items["scr_vu_r"] = c.create_rectangle(sx0 + sw_s * 0.70, sy0 + sh_s * 0.20, sx0 + sw_s * 0.72, sy0 + sh_s * 0.44, fill="#22C55E", outline="")

        # Center Scrolling Dual Waveforms between the two virtual decks + mini EQ/FX mixer tools below
        self._items["wf_a"] = []
        self._items["wf_b"] = []
        n_wf = 14
        wf_x0 = sx0 + sw_s * 0.32
        wf_w = (sw_s * 0.36) / n_wf
        wy_a = sy0 + sh_s * 0.23
        wy_b = sy0 + sh_s * 0.35
        for i in range(n_wf):
            wx0 = wf_x0 + i * wf_w
            wx1 = wx0 + max(1.5, wf_w * 0.72)
            self._items["wf_a"].append(c.create_rectangle(wx0, wy_a - 2, wx1, wy_a + 2, fill="#00E5FF", outline=""))
            self._items["wf_b"].append(c.create_rectangle(wx0, wy_b - 2, wx1, wy_b + 2, fill="#4ADE80", outline=""))
        c.create_line(sx0 + sw_s * 0.50, sy0 + sh_s * 0.14, sx0 + sw_s * 0.50, sy0 + sh_s * 0.44, fill="#FFFFFF", width=1)
        # Mini mixer tool indicator bar (CUE / LOOP / FX / SYNC pills)
        for bi, bcol in enumerate(("#38BDF8", "#22C55E", "#FACC15", "#F43F5E")):
            bx = sx0 + sw_s * (0.34 + bi * 0.085)
            c.create_rectangle(bx, sy0 + sh_s * 0.44, bx + sw_s * 0.065, sy0 + sh_s * 0.48, fill=bcol, outline="")

        # Bottom Half: Left Crate Tree Sidebar + Right Multi-Column Track Browser (with bright blue active row!)
        py0 = sy0 + sh_s * 0.51
        split_x = sx0 + sw_s * 0.24
        c.create_rectangle(sx0 + 2, py0, split_x - 1, sy1 - 2, fill="#0B1528", outline="#1E3A5F", width=1)
        f_cr = ("Consolas", max(4, int(sh_s * 0.055)))
        for ci, cname in enumerate(("CRATES", "> NYE 2027", "> DISCO", "> TRAP", "> CLUB", "> BASS")):
            c.create_text(sx0 + 4, py0 + 5 + ci * ((sy1 - py0 - 6) / 6.0), anchor="w", text=cname,
                          fill="#38BDF8" if ci == 0 else "#64748B", font=f_cr)

        row_h = (sy1 - py0 - 3) / len(DJ_PLAYLIST)
        self._items["pl_rows"] = []
        self._items["pl_txts"] = []
        f_pl = ("Consolas", max(4, int(row_h * 0.62)))
        for idx, (num, title, bpm, key) in enumerate(DJ_PLAYLIST):
            ry0 = py0 + idx * row_h
            ry1 = ry0 + row_h - 1
            bg_r = c.create_rectangle(split_x + 1, ry0, sx1 - 2, ry1, fill="#0D1930" if idx % 2 == 0 else "#091224", outline="")
            tx = c.create_text(split_x + 4, (ry0 + ry1) * 0.5, anchor="w", text=f"{title[:13]} {bpm} {key}", fill="#94A3B8", font=f_pl)
            self._items["pl_rows"].append(bg_r)
            self._items["pl_txts"].append(tx)

        # 7b. Glowing ALIENWARE Hinge Logo + Alienhead Power Button (with dark bezel & bright neon ring)
        self._items["lap_logo"] = c.create_text(
            X(0.323), Y(0.672), text="ALIENWARE", fill="#FF2A55",
            font=("Consolas", max(7, int(w * 0.0062)), "bold")
        )
        pr = max(3.5, int(w * 0.0038))
        self._items["lap_power"] = c.create_oval(
            X(0.329) - pr, Y(0.688) - pr * 0.85, X(0.329) + pr, Y(0.688) + pr * 0.85,
            fill="#0A0E14", outline="#00FFA3", width=2
        )

        # 7c. DETAILED ALIENWARE 17 R3 KEYBOARD: Matte-black recessed tray + glowing per-zone keycap grid & VISIBLE backlit letters!
        c.create_polygon(
            X(0.261), Y(0.697), X(0.413), Y(0.691), X(0.422), Y(0.713), X(0.268), Y(0.720),
            fill="#090C11", outline="#1F2937", width=1
        )
        # Zone x-spans along the slanted keyboard deck (Macro, KB Left, KB Mid, KB Right, Numpad)
        kb_spans = [
            ("Macro",    0.265, 0.281),
            ("KB Left",  0.284, 0.317),
            ("KB Mid",   0.320, 0.353),
            ("KB Right", 0.356, 0.384),
            ("Numpad",   0.387, 0.411),
        ]
        self._items["lap_kb_bg"] = {}
        self._items["lap_kb_txt"] = {}
        f_kb = ("Consolas", max(5, int(h * 0.0062)), "bold")
        for (zname, x0_n, x1_n), (_, rows) in zip(kb_spans, KB_LETTER_ROWS):
            # Subtle under-key glow outline
            # Slight perspective skew: top is shifted left, bottom shifted right by +0.005
            y_top = 0.697 - (x0_n - 0.265) * 0.036
            y_bot = y_top + 0.019
            box = c.create_polygon(
                X(x0_n), Y(y_top), X(x1_n), Y(y_top - 0.001),
                X(x1_n + 0.005), Y(y_bot - 0.001), X(x0_n + 0.005), Y(y_bot),
                fill="#0C1118", outline="#00FFA3", width=1
            )
            self._items["lap_kb_bg"][zname] = box
            # Visible glowing backlit keycap letters (4 crisp rows per zone!)
            t_ids = []
            for ri, row_str in enumerate(rows):
                frac = (ri + 0.5) / 4.0
                rx = (x0_n + x1_n) * 0.5 + frac * 0.005
                ry = y_top + frac * (y_bot - y_top)
                tid = c.create_text(X(rx), Y(ry), text=row_str, fill="#00FFA3", font=f_kb)
                t_ids.append(tid)
            self._items["lap_kb_txt"][zname] = t_ids

        # 7d. Realistic Recessed Touchpad (dark matte pad + neon perimeter + left/right click button divider!)
        self._items["lap_pad"] = c.create_polygon(
            X(0.317), Y(0.719), X(0.357), Y(0.717), X(0.360), Y(0.729), X(0.319), Y(0.731),
            fill="#10151E", outline="#FF007F", width=2
        )
        c.create_line(X(0.319), Y(0.727), X(0.359), Y(0.725), fill="#06080D", width=1)
        c.create_line(X(0.339), Y(0.726), X(0.339), Y(0.730), fill="#06080D", width=1)

        # 7e. Exact Alienware 17 R3 Dual Front-Lip Tron Strips (outer neon glow + white-hot core!)
        lw_gl = max(5, int(h * 0.0075))
        lw_co = max(2, int(h * 0.0026))
        self._items["lap_ls_gl"] = c.create_line(X(0.270), Y(0.737), X(0.334), Y(0.733), fill="#00E5FF", width=lw_gl, capstyle="round")
        self._items["lap_ls_co"] = c.create_line(X(0.270), Y(0.737), X(0.334), Y(0.733), fill="#FFFFFF", width=lw_co, capstyle="round")
        self._items["lap_rs_gl"] = c.create_line(X(0.355), Y(0.731), X(0.427), Y(0.722), fill="#00E5FF", width=lw_gl, capstyle="round")
        self._items["lap_rs_co"] = c.create_line(X(0.355), Y(0.731), X(0.427), Y(0.722), fill="#FFFFFF", width=lw_co, capstyle="round")

    def _tick(self):
        if not self._running or not self.win or not self.canvas:
            return
        now = time.perf_counter()
        dt = max(0.005, min(0.05, now - self._last_tick))
        self._last_tick = now
        t = now - self._t0

        try:
            self._update_frame(t, dt)
        except Exception:
            pass

        self._fps_n += 1
        if now - self._fps_t0 >= 1.0:
            self.measured_fps = self._fps_n / (now - self._fps_t0)
            self._fps_n = 0
            self._fps_t0 = now

        elapsed_ms = (time.perf_counter() - now) * 1000.0
        delay_ms = max(4, int(round((1000.0 / self.fps) - elapsed_ms)))
        self.win.after(delay_ms, self._tick)

    def _update_frame(self, t: float, dt: float):
        c = self.canvas
        w, h = self.sw, self.sh
        st = self.get_state()
        cols: dict = st.get("colors", {})
        bars: list = st.get("bars", [0.0] * 16)
        stems: dict = st.get("stems", {})

        kick = float(stems.get("kick", st.get("bass", 0.0)))
        kick_on = float(stems.get("kick_onset", 0.0))
        bass = float(stems.get("bass", kick))
        vocal = float(stems.get("vocal", 0.0))
        snare = float(stems.get("snare", 0.0))
        snare_on = float(stems.get("snare_onset", 0.0))
        hihat = float(stems.get("hihat", 0.0))
        bpm = int(stems.get("bpm", 120))
        pan = float(stems.get("pan", 0.0))
        sec = stems.get("section", "GROOVE")

        c_ls  = cols.get("L-Strip",  (0, 0, 0))
        c_mac = cols.get("Macro",    (0, 0, 0))
        c_kl  = cols.get("KB Left",  (0, 0, 0))
        c_km  = cols.get("KB Mid",   (0, 0, 0))
        c_pad = cols.get("Pad",      (0, 0, 0))
        c_pwr = cols.get("Power",    (0, 0, 0))
        c_log = cols.get("Logo",     (0, 0, 0))
        c_lid = cols.get("Lid",      (0, 0, 0))
        c_kr  = cols.get("KB Right", (0, 0, 0))
        c_num = cols.get("Numpad",   (0, 0, 0))
        c_rs  = cols.get("R-Strip",  (0, 0, 0))
        zone_list = [c_ls, c_mac, c_kl, c_km, c_pad, c_pwr, c_log, c_lid, c_kr, c_num, c_rs]

        # 1. Overhead Truss Neon Bar Flashes (Left=L-Strip, Right=R-Strip)
        for side_c, gl_k, co_k in ((c_ls, "truss_l_gl", "truss_l_co"), (c_rs, "truss_r_gl", "truss_r_co")):
            if _lum(side_c) > 0.06:
                c.itemconfigure(self._items[gl_k], fill=_nhex(side_c, 1.0))
                c.itemconfigure(self._items[co_k], fill=_nhex(side_c, 1.0, core_white=0.55))
            else:
                c.itemconfigure(self._items[gl_k], fill="")
                c.itemconfigure(self._items[co_k], fill="")

        # 2. 6 Overhead Moving-Head Club Laser Fans (crisp neon + white-hot core)
        beam_zones = [c_ls, c_kl, c_pwr, c_log, c_kr, c_rs]
        spd = (bpm / 120.0) * (1.55 if sec == "DROP" else 1.0)
        for i, (fx, fy) in enumerate(self._items["fixtures"]):
            bc = beam_zones[i]
            lum = _lum(bc)
            px, py = fx * w, fy * h
            base_ang = 0.36 if i < 3 else -0.36
            sweep = math.sin(t * 1.45 * spd + i * 0.95) * (0.46 if sec == "DROP" else 0.32)
            ang = base_ang + sweep
            beam_len = h * 0.44
            tx = px + math.sin(ang) * beam_len
            ty = py + math.cos(ang) * beam_len
            spread = w * (0.022 + 0.018 * max(kick_on, snare_on, lum * 0.5))
            if lum > 0.06:
                c.coords(self._items["beam_fans"][i], tx - spread, ty, px, py, tx + spread, ty)
                c.coords(self._items["beam_cores"][i], px, py, tx, ty)
                c.itemconfigure(self._items["beam_fans"][i], fill=_nhex(bc, 1.0))
                c.itemconfigure(self._items["beam_cores"][i], fill=_nhex(bc, 1.0, core_white=0.65))
                c.itemconfigure(self._items["beam_lens"][i], fill=_nhex(bc, 1.0, core_white=0.35), outline="#FFFFFF")
            else:
                c.itemconfigure(self._items["beam_fans"][i], fill="")
                c.itemconfigure(self._items["beam_cores"][i], fill="")
                c.itemconfigure(self._items["beam_lens"][i], fill="#141923", outline="#1F2937")

        # 3. 6 Speaker Woofer Neon Rings (Left = L-Strip, Right = R-Strip — pure vibrant neon!)
        bass_punch = min(1.0, max(kick_on * 0.95, kick * 0.85, bass * 0.75))
        for idx, (cx, cy, rx, ry, side) in enumerate(self._items["woofers"]):
            spk_col = c_ls if side == "L" else c_rs
            spk_lum = _lum(spk_col)
            side_punch = bass_punch * min(1.0, spk_lum * 1.4)
            bass_scale = 1.0 + 0.075 * side_punch
            r_x = rx * w * bass_scale
            r_y = ry * h * bass_scale
            x_c, y_c = cx * w, cy * h
            c.coords(self._items["spk_outer"][idx], x_c - r_x, y_c - r_y, x_c + r_x, y_c + r_y)
            c.coords(self._items["spk_core"][idx], x_c - r_x * 0.96, y_c - r_y * 0.96, x_c + r_x * 0.96, y_c + r_y * 0.96)
            c.coords(self._items["spk_cap"][idx], x_c - r_x * (0.26 + 0.06 * side_punch), y_c - r_y * (0.26 + 0.06 * side_punch),
                     x_c + r_x * (0.26 + 0.06 * side_punch), y_c + r_y * (0.26 + 0.06 * side_punch))
            if spk_lum > 0.05:
                c.itemconfigure(self._items["spk_outer"][idx], outline=_nhex(spk_col, 1.0),
                                width=max(4, int(w * (0.0044 + 0.0026 * side_punch))))
                c.itemconfigure(self._items["spk_core"][idx], outline=_nhex(spk_col, 1.0, core_white=0.60))
                c.itemconfigure(self._items["spk_cap"][idx], outline=_nhex(spk_col, 1.0, core_white=0.25))
            else:
                c.itemconfigure(self._items["spk_outer"][idx], outline="#151C26", width=2)
                c.itemconfigure(self._items["spk_core"][idx], outline="")
                c.itemconfigure(self._items["spk_cap"][idx], outline="")

        for hi, h_id in enumerate(self._items["horns"]):
            hc = c_ls if hi < 2 else c_rs
            c.itemconfigure(h_id, outline=_nhex(hc, 1.0) if _lum(hc) > 0.06 else "#111827")

        # 4. Full-Width 11-Segment DJ Booth Front Neon LED Tube + Overhead Glow Reflection on ZETICUZ Table Logo!
        for i, zc in enumerate(zone_list):
            if _lum(zc) > 0.05:
                c.itemconfigure(self._items["table_bar"][i], fill=_nhex(zc, 1.0))
                c.itemconfigure(self._items["table_core"][i], fill=_nhex(zc, 1.0, core_white=0.55))
            else:
                c.itemconfigure(self._items["table_bar"][i], fill="#0E141D")
                c.itemconfigure(self._items["table_core"][i], fill="")

        # Reflect the middle 7 zones (KB Left -> KB Mid -> Pad -> Power -> Logo -> KB Right -> Numpad) down onto top of ZETICUZ logo!
        refl_zones = [c_kl, c_km, c_pad, c_pwr, c_log, c_kr, c_num]
        for i, rzc in enumerate(refl_zones):
            if _lum(rzc) > 0.05:
                c.itemconfigure(self._items["logo_refl_top"][i], fill=_nhex(rzc, 0.52))
                c.itemconfigure(self._items["logo_refl_rim"][i], fill=_nhex(rzc, 0.92, core_white=0.38))
            else:
                c.itemconfigure(self._items["logo_refl_top"][i], fill="")
                c.itemconfigure(self._items["logo_refl_rim"][i], fill="")


        # 5. Spinning Dual-Deck DJ Controller Platters + 4-Channel Live VU Meters
        spin_rate = (2.2 + 1.4 * (bpm / 120.0)) * (1.0 if sec != "SILENT" else 0.25)
        self._platter_l = (self._platter_l + dt * spin_rate) % (2.0 * math.pi)
        self._platter_r = (self._platter_r - dt * spin_rate * 0.94) % (2.0 * math.pi)
        for cx, cy, rx, ry, ring, inner, spokes, needle, side in self._items["platters"]:
            ang0 = self._platter_l if side == "L" else self._platter_r
            pc = c_kl if side == "L" else c_kr
            p_hex = _nhex(pc, 1.0) if _lum(pc) > 0.06 else "#1E293B"
            c.itemconfigure(ring, outline=p_hex)
            c.itemconfigure(inner, outline=_nhex(c_pad, 1.0) if _lum(c_pad) > 0.06 else "#334155")
            for si, sp in enumerate(spokes):
                a = ang0 + si * (math.pi / 3.0)
                c.coords(sp, cx + math.cos(a) * rx * 0.56, cy + math.sin(a) * ry * 0.56,
                         cx + math.cos(a) * rx * 0.94, cy + math.sin(a) * ry * 0.94)
                c.itemconfigure(sp, fill=p_hex)
            c.coords(needle, cx, cy, cx + math.cos(ang0) * rx * 0.95, cy + math.sin(ang0) * ry * 0.95)
            c.itemconfigure(needle, fill="#FFFFFF" if _lum(pc) > 0.06 else "#64748B")

        ch_lvls = [min(1.0, max(kick, kick_on)), bass, vocal, min(1.0, max(snare, snare_on))]
        vu_cols = ["#00FFA3", "#00FFA3", "#FACC15", "#F97316", "#FF2A55"]
        for ci, lvl in enumerate(ch_lvls):
            lit_n = int(round(lvl * 5.0))
            for seg, lid in enumerate(self._items["vu_leds"][ci]):
                c.itemconfigure(lid, fill=vu_cols[seg] if seg < lit_n else "#111827")

        for pi, pid in enumerate(self._items["mixer_pads"]):
            pc = zone_list[(pi * 2) % 11]
            c.itemconfigure(pid, fill=_nhex(pc, 1.0) if _lum(pc) > 0.06 else "#1B2432")
        xf_x = (0.600 + max(-1.0, min(1.0, pan)) * 0.022) * w
        c.coords(self._items["xfader"], xf_x - 4, 0.691 * h, xf_x + 4, 0.698 * h)
        c.itemconfigure(self._items["xfader"], outline=_nhex(c_pad, 1.0) if _lum(c_pad) > 0.06 else "#475569")

        # 6. Detailed Alienware 17 R3: Backlit Keycap Letters, Logo, Power, Touchpad & Neon Front-Lip Strips!
        c.itemconfigure(self._items["lap_logo"], fill=_nhex(c_log, 1.0, core_white=0.25) if _lum(c_log) > 0.05 else "#263244")
        c.itemconfigure(self._items["lap_power"],
                        fill=_nhex(c_pwr, 0.65) if _lum(c_pwr) > 0.05 else "#0A0E14",
                        outline=_nhex(c_pwr, 1.0, core_white=0.45) if _lum(c_pwr) > 0.05 else "#1E293B")

        for zname, box_id in self._items["lap_kb_bg"].items():
            zc = cols.get(zname, (0, 0, 0))
            if _lum(zc) > 0.05:
                neon_b = _nhex(zc, 1.0)
                neon_txt = _nhex(zc, 1.0, core_white=0.48)
                # Subtle dark-tinted key bed so bright backlit keycap letters pop crisply!
                r_d, g_d, b_d = _neon_rgb(zc, 0.22)
                c.itemconfigure(box_id, fill=f"#{max(10,r_d):02x}{max(12,g_d):02x}{max(18,b_d):02x}", outline=neon_b)
                for tid in self._items["lap_kb_txt"][zname]:
                    c.itemconfigure(tid, fill=neon_txt)
            else:
                c.itemconfigure(box_id, fill="#0B0F15", outline="#1B2432")
                for tid in self._items["lap_kb_txt"][zname]:
                    c.itemconfigure(tid, fill="#2A3444")

        if _lum(c_pad) > 0.05:
            rp, gp, bp = _neon_rgb(c_pad, 0.30)
            c.itemconfigure(self._items["lap_pad"], fill=f"#{max(12,rp):02x}{max(14,gp):02x}{max(20,bp):02x}",
                            outline=_nhex(c_pad, 1.0, core_white=0.30))
        else:
            c.itemconfigure(self._items["lap_pad"], fill="#0E131B", outline="#1E293B")

        for side_c, gl_k, co_k in ((c_ls, "lap_ls_gl", "lap_ls_co"), (c_rs, "lap_rs_gl", "lap_rs_co")):
            if _lum(side_c) > 0.05:
                c.itemconfigure(self._items[gl_k], fill=_nhex(side_c, 1.0))
                c.itemconfigure(self._items[co_k], fill=_nhex(side_c, 1.0, core_white=0.60))
            else:
                c.itemconfigure(self._items[gl_k], fill="#111827")
                c.itemconfigure(self._items[co_k], fill="")

        # Animate Realistic Small Rising Club Smoke Puffs from Below!
        smoke_boost = 1.0 + 1.35 * max(kick_on, bass * 0.6)
        for sm in self._items.get("smokes", []):
            sm["y"] -= sm["vy"] * smoke_boost * dt
            sm["x"] += (sm["vx"] + math.sin(t * 0.9 + sm["phase"]) * 0.008) * dt
            if sm["y"] < 0.44:
                sm["y"] = random.uniform(0.73, 0.78)
                sm["x"] = sm["base_x"] + random.uniform(-0.04, 0.04)
                sm["vy"] = random.uniform(0.022, 0.044)
            c.coords(sm["id"], sm["x"] * w, sm["y"] * h)

        # Laptop VirtualDJ / Serato Mixing Software Screen
        c.itemconfigure(self._items["dj_hdr"], text=f"ZETICUZ DJ · {bpm} BPM · {sec}",
                        fill=_nhex(c_pwr, 1.0, core_white=0.30) if _lum(c_pwr) > 0.12 else "#38BDF8")
        # Spin virtual deck needles + bounce screen VU bars
        dl_x, dl_y, dr_v, nl_id = self._items["vdeck_l"]
        dr_x, dr_y, _, nr_id = self._items["vdeck_r"]
        c.coords(nl_id, dl_x, dl_y, dl_x + math.cos(self._platter_l) * dr_v * 0.9, dl_y + math.sin(self._platter_l) * dr_v * 0.9)
        c.coords(nr_id, dr_x, dr_y, dr_x + math.cos(self._platter_r) * dr_v * 0.9, dr_y + math.sin(self._platter_r) * dr_v * 0.9)
        sh_s = (0.656 - 0.526) * h
        sy0 = 0.526 * h
        sx0_s = 0.255 * w
        sw_s = (0.391 - 0.255) * w
        vu_bot = sy0 + sh_s * 0.44
        vu_h = sh_s * 0.24
        c.coords(self._items["scr_vu_l"], sx0_s + sw_s * 0.28, vu_bot - vu_h * max(0.12, kick), sx0_s + sw_s * 0.30, vu_bot)
        c.coords(self._items["scr_vu_r"], sx0_s + sw_s * 0.70, vu_bot - vu_h * max(0.12, snare), sx0_s + sw_s * 0.72, vu_bot)

        self._wave_scroll = (self._wave_scroll + dt * (6.0 + bpm / 30.0)) % 16.0
        wy_a = sy0 + sh_s * 0.23
        wy_b = sy0 + sh_s * 0.35
        max_amp = sh_s * 0.055
        col_a = _nhex(c_kl, 1.0) if _lum(c_kl) > 0.06 else "#1E293B"
        col_b = _nhex(c_kr, 1.0) if _lum(c_kr) > 0.06 else "#1E293B"
        for i in range(len(self._items["wf_a"])):
            bi = int((i + self._wave_scroll) % 16)
            bv = bars[bi] if bi < len(bars) else 0.2
            ha = max(1.5, max_amp * (0.18 + 0.82 * bv))
            hb = max(1.5, max_amp * (0.18 + 0.82 * bars[(15 - bi) % 16]))
            x0, _, x1, _ = c.coords(self._items["wf_a"][i])
            c.coords(self._items["wf_a"][i], x0, wy_a - ha, x1, wy_a + ha)
            c.itemconfigure(self._items["wf_a"][i], fill=col_a)
            c.coords(self._items["wf_b"][i], x0, wy_b - hb, x1, wy_b + hb)
            c.itemconfigure(self._items["wf_b"][i], fill=col_b)

        if t - self._last_track_t > 12.0:
            self._last_track_t = t
            self._track_idx = (self._track_idx + 1) % len(DJ_PLAYLIST)
        for idx, (bg_r, tx) in enumerate(zip(self._items["pl_rows"], self._items["pl_txts"])):
            if idx == self._track_idx:
                c.itemconfigure(bg_r, fill="#1D4ED8")
                c.itemconfigure(tx, fill="#FFFFFF")
            else:
                c.itemconfigure(bg_r, fill="#0D1420" if idx % 2 == 0 else "#090E17")
                c.itemconfigure(tx, fill="#64748B")
