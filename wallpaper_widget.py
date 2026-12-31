"""60 FPS Photorealistic DJ Club Booth & Alienware 17 R3 Live Desktop Wallpaper.

Steady front-on club stage (pre-rendered base plate) with native 60 FPS vector
overlays synced directly to all 11 AlienFX zones + live audio stems:
  - 6 overhead moving-head club laser beams & bar strobe washes
  - 6 bass-pulsing speaker woofer rings + 4 horn glows (synced to Pad/Bass)
  - Pro dual-deck DJ mixer: spinning jog platters, live 4-ch VU meters & crossfader
  - Left-side Alienware 17 R3: live 11-zone RGB (incl. twin front-lip strips) +
    live scrolling DJ playlist & dual waveform screen
  - Full-width 11-segment DJ booth front LED bar
"""
import ctypes
import math
import os
import sys
import time
import tkinter as tk
from ctypes import wintypes

from PIL import Image, ImageTk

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


def _hex(rgb, scale=1.0, floor=0) -> str:
    r = max(floor, min(255, int(rgb[0] * scale)))
    g = max(floor, min(255, int(rgb[1] * scale)))
    b = max(floor, min(255, int(rgb[2] * scale)))
    return f"#{r:02x}{g:02x}{b:02x}"


def _mix(c1, c2, t: float):
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _lum(c) -> float:
    return max(c[0], c[1], c[2]) / 255.0


DJ_PLAYLIST = [
    ("01", "ZETICUZ - Midnight Bass Drop",  "128", "8A"),
    ("02", "Neon Pulse - Club Anthem VIP",  "130", "9A"),
    ("03", "Alienware 17 R3 - Subwave",     "126", "7A"),
    ("04", "Laser Horizon - Manila Edit",   "132", "10A"),
    ("05", "Disco Supernova - NYE 2027",    "124", "11A"),
    ("06", "Cyber Groove - Deep Bassline",  "128", "6A"),
]


class WallpaperWidget:
    """True 60 FPS DJ Booth & Alienware 17 R3 Live Wallpaper hosted behind desktop icons."""

    def __init__(self, root, sim, get_state, fps: int = 60):
        self.root = root
        self.sim = sim  # kept for signature compatibility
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

        # 1. Pre-rendered photorealistic steady DJ booth stage plate (+ subtle ZETICUZ wall crest)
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
                a = lg.split()[3].point(lambda v: int(v * 0.44))
                lg.putalpha(a)
                bg.alpha_composite(lg, (int(w * 0.50 - lw / 2), int(h * 0.34)))
            except Exception:
                pass

        self._bg_photo = ImageTk.PhotoImage(bg.convert("RGB"))
        c.create_image(0, 0, anchor="nw", image=self._bg_photo)

        # 2. Surrounding bar strobe washes (top & side ambient flashes on beat)
        self._items["bar_wash_l"] = c.create_line(
            X(0.165), Y(0.124), X(0.495), Y(0.124), fill="", width=max(4, int(h * 0.008))
        )
        self._items["bar_wash_r"] = c.create_line(
            X(0.505), Y(0.124), X(0.835), Y(0.124), fill="", width=max(4, int(h * 0.008))
        )

        # 3. 6 Overhead moving-head club laser / spot beams (wide soft cone + bright core ray + lens glow)
        fixtures = [
            (0.228, 0.258), (0.330, 0.258), (0.433, 0.258),
            (0.567, 0.258), (0.670, 0.258), (0.772, 0.258),
        ]
        self._items["fixtures"] = fixtures
        self._items["beam_cones"] = []
        self._items["beam_cores"] = []
        self._items["beam_lens"] = []
        lr = max(4, int(w * 0.0085))
        for fx, fy in fixtures:
            px, py = X(fx), Y(fy)
            cone = c.create_line(px - 18, Y(0.68), px, py, px + 18, Y(0.68), fill="#00E5FF", width=max(2, int(w * 0.0018)))
            core = c.create_line(px, py, px, Y(0.75), fill="#FFFFFF", width=max(2, int(w * 0.0022)))
            lens = c.create_oval(px - lr, py - lr, px + lr, py + lr, fill="#00E5FF", outline="#FFFFFF", width=1)
            self._items["beam_cones"].append(cone)
            self._items["beam_cores"].append(core)
            self._items["beam_lens"].append(lens)

        # 4. 6 Club PA Speaker Woofer Bass Rings + 6 Inner Pulse Rings + 4 Horn Glows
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
        self._items["spk_inner"] = []
        self._items["spk_cap"] = []
        for cx, cy, rx, ry, _ in woofers:
            o = c.create_oval(X(cx - rx), Y(cy - ry), X(cx + rx), Y(cy + ry), outline="#00FFA3", width=max(3, int(w * 0.0038)))
            inn = c.create_oval(X(cx - rx * 0.86), Y(cy - ry * 0.86), X(cx + rx * 0.86), Y(cy + ry * 0.86), outline="#FFFFFF", width=max(1, int(w * 0.0014)))
            cap = c.create_oval(X(cx - rx * 0.28), Y(cy - ry * 0.28), X(cx + rx * 0.28), Y(cy + ry * 0.28), outline="#00FFA3", width=max(2, int(w * 0.0018)))
            self._items["spk_outer"].append(o)
            self._items["spk_inner"].append(inn)
            self._items["spk_cap"].append(cap)

        horns = [(0.086, 0.190), (0.086, 0.515), (0.914, 0.190), (0.914, 0.515)]
        self._items["horns"] = []
        for hx, hy in horns:
            self._items["horns"].append(
                c.create_rectangle(X(hx - 0.022), Y(hy - 0.022), X(hx + 0.022), Y(hy + 0.022), outline="#00E5FF", width=2)
            )

        # 5. DJ Booth Front Horizontal Neon LED Light Bar (11 synced segments + soft outer glow)
        self._items["table_bar"] = []
        self._items["table_glow"] = []
        bx0, bx1 = 0.186, 0.814
        seg_w = (bx1 - bx0) / 11.0
        for i in range(11):
            x0 = X(bx0 + i * seg_w)
            x1 = X(bx0 + (i + 1) * seg_w + 0.001)
            gl = c.create_rectangle(x0, Y(0.790), x1, Y(0.816), fill="#00E5FF", outline="")
            bar = c.create_rectangle(x0, Y(0.797), x1, Y(0.808), fill="#00FFA3", outline="")
            self._items["table_glow"].append(gl)
            self._items["table_bar"].append(bar)

        # 6. Spinning Dual-Deck DJ Controller & 4-Channel Mixer (Center-Right of Table)
        self._items["platters"] = []
        for pcx, pcy, side in ((0.499, 0.673, "L"), (0.701, 0.673, "R")):
            rx, ry = X(0.032), Y(0.0155)
            cx, cy = X(pcx), Y(pcy)
            ring = c.create_oval(cx - rx, cy - ry, cx + rx, cy + ry, outline="#00E5FF", width=max(2, int(w * 0.0024)))
            inner = c.create_oval(cx - rx * 0.52, cy - ry * 0.52, cx + rx * 0.52, cy + ry * 0.52, fill="#0D1118", outline="#FFFFFF", width=1)
            spokes = []
            for s in range(6):
                sp = c.create_line(cx, cy, cx + rx, cy, fill="#00FFA3", width=max(1, int(w * 0.0016)))
                spokes.append(sp)
            needle = c.create_line(cx, cy, cx + rx * 0.92, cy, fill="#FFFFFF", width=max(2, int(w * 0.0022)))
            self._items["platters"].append((cx, cy, rx, ry, ring, inner, spokes, needle, side))

        # 4-Channel Center Mixer: Live 4x5 LED VU Meters + 8 Cue Pads + Crossfader
        self._items["vu_leds"] = []
        for ch_i in range(4):
            vx = X(0.570 + ch_i * 0.0185)
            col_leds = []
            for seg in range(5):
                vy = Y(0.684 - seg * 0.0068)
                led = c.create_rectangle(vx - 3, vy - 2, vx + 3, vy + 2, fill="#0F172A", outline="")
                col_leds.append(led)
            self._items["vu_leds"].append(col_leds)

        self._items["mixer_pads"] = []
        for px_n in (0.458, 0.466, 0.558, 0.578, 0.618, 0.638, 0.732, 0.742):
            self._items["mixer_pads"].append(
                c.create_rectangle(X(px_n), Y(0.689), X(px_n + 0.007), Y(0.696), fill="#FF2A55", outline="")
            )
        self._items["xfader"] = c.create_rectangle(X(0.596), Y(0.691), X(0.604), Y(0.698), fill="#FFFFFF", outline="#00E5FF", width=1)

        # 7. Left-Side Alienware 17 R3 Laptop (Live 11-Zone RGB + DJ Playlist Screen!)
        sx0, sy0, sx1, sy1 = X(0.255), Y(0.526), X(0.391), Y(0.656)
        sw_s, sh_s = sx1 - sx0, sy1 - sy0
        c.create_rectangle(sx0, sy0, sx1, sy1, fill="#070A10", outline="#1E293B", width=1)
        c.create_rectangle(sx0, sy0, sx1, sy0 + sh_s * 0.14, fill="#111827", outline="")
        self._items["dj_hdr"] = c.create_text(
            sx0 + 5, sy0 + sh_s * 0.07, anchor="w", text="ZETICUZ DJ PRO · 124 BPM",
            fill="#F43F5E", font=("Consolas", max(6, int(sh_s * 0.085)), "bold")
        )
        # Deck A + Deck B Scrolling Waveforms
        self._items["wf_a"] = []
        self._items["wf_b"] = []
        n_wf = 22
        wf_w = (sw_s - 8) / n_wf
        wy_a = sy0 + sh_s * 0.25
        wy_b = sy0 + sh_s * 0.40
        for i in range(n_wf):
            wx0 = sx0 + 4 + i * wf_w
            wx1 = wx0 + max(1.5, wf_w * 0.72)
            self._items["wf_a"].append(c.create_rectangle(wx0, wy_a - 2, wx1, wy_a + 2, fill="#00E5FF", outline=""))
            self._items["wf_b"].append(c.create_rectangle(wx0, wy_b - 2, wx1, wy_b + 2, fill="#FF2A85", outline=""))
        c.create_line(sx0 + sw_s * 0.5, sy0 + sh_s * 0.16, sx0 + sw_s * 0.5, sy0 + sh_s * 0.48, fill="#FFFFFF", width=1)

        # DJ Track Playlist table (lower half of laptop screen)
        py0 = sy0 + sh_s * 0.51
        row_h = (sy1 - py0 - 3) / len(DJ_PLAYLIST)
        self._items["pl_rows"] = []
        self._items["pl_txts"] = []
        f_pl = ("Consolas", max(5, int(row_h * 0.68)))
        for idx, (num, title, bpm, key) in enumerate(DJ_PLAYLIST):
            ry0 = py0 + idx * row_h
            ry1 = ry0 + row_h - 1
            bg_r = c.create_rectangle(sx0 + 3, ry0, sx1 - 3, ry1, fill="#0D1420" if idx % 2 == 0 else "#090E17", outline="")
            short_t = f"{num} {title[:18]}  {bpm}"
            tx = c.create_text(sx0 + 6, (ry0 + ry1) * 0.5, anchor="w", text=short_t, fill="#94A3B8", font=f_pl)
            self._items["pl_rows"].append(bg_r)
            self._items["pl_txts"].append(tx)

        # Alienware 17 R3 Physical 11-Zone Hardware RGB Overlays (Matching Image 3!)
        self._items["lap_logo"] = c.create_text(
            X(0.323), Y(0.672), text="ALIENWARE", fill="#FF2A55",
            font=("Consolas", max(6, int(w * 0.0055)), "bold")
        )
        pr = max(3, int(w * 0.0038))
        self._items["lap_power"] = c.create_oval(
            X(0.329) - pr, Y(0.688) - pr * 0.8, X(0.329) + pr, Y(0.688) + pr * 0.8,
            fill="#00FFA3", outline="#FFFFFF", width=1
        )
        kb_defs = [
            ("Macro",    [(0.264, 0.700), (0.281, 0.699), (0.287, 0.716), (0.269, 0.717)]),
            ("KB Left",  [(0.283, 0.699), (0.317, 0.697), (0.322, 0.714), (0.289, 0.716)]),
            ("KB Mid",   [(0.319, 0.697), (0.353, 0.695), (0.358, 0.712), (0.324, 0.714)]),
            ("KB Right", [(0.355, 0.695), (0.384, 0.694), (0.391, 0.710), (0.360, 0.712)]),
            ("Numpad",   [(0.386, 0.694), (0.409, 0.693), (0.418, 0.708), (0.393, 0.710)]),
        ]
        self._items["lap_kb"] = {}
        for zname, pts in kb_defs:
            flat = [coord for (px, py) in pts for coord in (X(px), Y(py))]
            self._items["lap_kb"][zname] = c.create_polygon(*flat, fill="#00FFA3", outline="")

        self._items["lap_pad"] = c.create_polygon(
            X(0.318), Y(0.718), X(0.356), Y(0.716), X(0.360), Y(0.728), X(0.320), Y(0.730),
            fill="#00FFA3", outline="#FFFFFF", width=1
        )
        lw_lip = max(3, int(h * 0.0055))
        self._items["lap_lstrip"] = c.create_line(X(0.270), Y(0.736), X(0.333), Y(0.732), fill="#00E5FF", width=lw_lip, capstyle="round")
        self._items["lap_rstrip"] = c.create_line(X(0.356), Y(0.730), X(0.427), Y(0.721), fill="#00E5FF", width=lw_lip, capstyle="round")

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

        c_ls  = cols.get("L-Strip",  (0, 229, 255))
        c_mac = cols.get("Macro",    (0, 255, 163))
        c_kl  = cols.get("KB Left",  (0, 229, 255))
        c_km  = cols.get("KB Mid",   (139, 92, 246))
        c_pad = cols.get("Pad",      (255, 0, 127))
        c_pwr = cols.get("Power",    (0, 255, 163))
        c_log = cols.get("Logo",     (255, 42, 85))
        c_lid = cols.get("Lid",      (255, 42, 85))
        c_kr  = cols.get("KB Right", (255, 0, 170))
        c_num = cols.get("Numpad",   (255, 0, 127))
        c_rs  = cols.get("R-Strip",  (255, 0, 170))
        zone_list = [c_ls, c_mac, c_kl, c_km, c_pad, c_pwr, c_log, c_lid, c_kr, c_num, c_rs]

        # 1. Surrounding bar strobe washes
        l_lum = _lum(c_ls)
        r_lum = _lum(c_rs)
        if l_lum > 0.25 and (kick_on > 0.25 or snare_on > 0.25 or l_lum > 0.55):
            c.itemconfigure(self._items["bar_wash_l"], fill=_hex(c_ls, 0.45 + 0.35 * max(kick_on, snare_on)))
        else:
            c.itemconfigure(self._items["bar_wash_l"], fill="")
        if r_lum > 0.25 and (kick_on > 0.25 or snare_on > 0.25 or r_lum > 0.55):
            c.itemconfigure(self._items["bar_wash_r"], fill=_hex(c_rs, 0.45 + 0.35 * max(kick_on, snare_on)))
        else:
            c.itemconfigure(self._items["bar_wash_r"], fill="")

        # 2. 6 Overhead Moving-Head Club Laser Beams
        beam_zones = [c_ls, c_kl, c_pwr, c_log, c_kr, c_rs]
        spd = (bpm / 120.0) * (1.55 if sec == "DROP" else 1.0)
        for i, (fx, fy) in enumerate(self._items["fixtures"]):
            bc = beam_zones[i]
            lum = _lum(bc)
            px, py = fx * w, fy * h
            base_ang = 0.38 if i < 3 else -0.38
            sweep = math.sin(t * 1.45 * spd + i * 0.95) * (0.48 if sec == "DROP" else 0.34)
            ang = base_ang + sweep
            beam_len = h * 0.44
            tx = px + math.sin(ang) * beam_len
            ty = py + math.cos(ang) * beam_len
            spread = w * (0.022 + 0.018 * max(kick_on, snare_on, lum * 0.5))
            if lum > 0.08:
                c.coords(self._items["beam_cones"][i], tx - spread, ty, px, py, tx + spread, ty)
                c.coords(self._items["beam_cores"][i], px, py, tx, ty)
                c.itemconfigure(self._items["beam_cones"][i], fill=_hex(bc, 0.90))
                c.itemconfigure(self._items["beam_cores"][i], fill=_hex(_mix(bc, (255, 255, 255), 0.55)))
                c.itemconfigure(self._items["beam_lens"][i], fill=_hex(bc, 1.0), outline="#FFFFFF")
            else:
                c.itemconfigure(self._items["beam_cones"][i], fill="")
                c.itemconfigure(self._items["beam_cores"][i], fill="")
                c.itemconfigure(self._items["beam_lens"][i], fill="#141923", outline="#1F2937")

        # 3. 6 Speaker Woofer Neon Rings — Left tower strictly follows L-Strip (lower-left), Right tower strictly follows R-Strip (lower-right)!
        bass_punch = min(1.0, max(kick_on * 0.95, kick * 0.85, bass * 0.75))
        for idx, (cx, cy, rx, ry, side) in enumerate(self._items["woofers"]):
            spk_col = c_ls if side == "L" else c_rs
            spk_lum = _lum(spk_col)
            side_punch = bass_punch * min(1.0, spk_lum * 1.35)
            bass_scale = 1.0 + 0.075 * side_punch
            r_x = rx * w * bass_scale
            r_y = ry * h * bass_scale
            x_c, y_c = cx * w, cy * h
            c.coords(self._items["spk_outer"][idx], x_c - r_x, y_c - r_y, x_c + r_x, y_c + r_y)
            c.coords(self._items["spk_inner"][idx], x_c - r_x * 0.84, y_c - r_y * 0.84, x_c + r_x * 0.84, y_c + r_y * 0.84)
            c.coords(self._items["spk_cap"][idx], x_c - r_x * (0.26 + 0.06 * side_punch), y_c - r_y * (0.26 + 0.06 * side_punch),
                     x_c + r_x * (0.26 + 0.06 * side_punch), y_c + r_y * (0.26 + 0.06 * side_punch))
            if spk_lum > 0.05:
                c.itemconfigure(self._items["spk_outer"][idx], outline=_hex(spk_col, 0.82 + 0.22 * side_punch),
                                width=max(3, int(w * (0.0034 + 0.0024 * side_punch))))
                c.itemconfigure(self._items["spk_inner"][idx], outline=_hex(_mix(spk_col, (255, 255, 255), 0.45 * side_punch)))
                c.itemconfigure(self._items["spk_cap"][idx], outline=_hex(spk_col, 0.90))
            else:
                c.itemconfigure(self._items["spk_outer"][idx], outline="#151C26", width=2)
                c.itemconfigure(self._items["spk_inner"][idx], outline="")
                c.itemconfigure(self._items["spk_cap"][idx], outline="")

        for hi, h_id in enumerate(self._items["horns"]):
            hc = c_ls if hi < 2 else c_rs
            c.itemconfigure(h_id, outline=_hex(hc, 0.55 + 0.45 * hihat) if _lum(hc) > 0.08 else "#111827")

        # 4. Full-Width 11-Segment DJ Booth Front Neon LED Light Bar
        for i, zc in enumerate(zone_list):
            if _lum(zc) > 0.04:
                c.itemconfigure(self._items["table_bar"][i], fill=_hex(_mix(zc, (255, 255, 255), 0.22)))
                c.itemconfigure(self._items["table_glow"][i], fill=_hex(zc, 0.72))
            else:
                c.itemconfigure(self._items["table_bar"][i], fill="#0E141D")
                c.itemconfigure(self._items["table_glow"][i], fill="")

        # 5. Spinning Dual-Deck DJ Controller Platters + 4-Channel Live VU Meters
        spin_rate = (2.1 + 1.4 * (bpm / 120.0)) * (1.0 if sec != "SILENT" else 0.25)
        self._platter_l = (self._platter_l + dt * spin_rate) % (2.0 * math.pi)
        self._platter_r = (self._platter_r - dt * spin_rate * 0.94) % (2.0 * math.pi)
        for cx, cy, rx, ry, ring, inner, spokes, needle, side in self._items["platters"]:
            ang0 = self._platter_l if side == "L" else self._platter_r
            pc = c_kl if side == "L" else c_kr
            p_hex = _hex(pc, 1.0) if _lum(pc) > 0.06 else "#1E293B"
            c.itemconfigure(ring, outline=p_hex)
            c.itemconfigure(inner, outline=_hex(c_pad, 0.9) if _lum(c_pad) > 0.06 else "#334155")
            for si, sp in enumerate(spokes):
                a = ang0 + si * (math.pi / 3.0)
                x0 = cx + math.cos(a) * rx * 0.56
                y0 = cy + math.sin(a) * ry * 0.56
                x1 = cx + math.cos(a) * rx * 0.94
                y1 = cy + math.sin(a) * ry * 0.94
                c.coords(sp, x0, y0, x1, y1)
                c.itemconfigure(sp, fill=p_hex)
            nx = cx + math.cos(ang0) * rx * 0.95
            ny = cy + math.sin(ang0) * ry * 0.95
            c.coords(needle, cx, cy, nx, ny)
            c.itemconfigure(needle, fill="#FFFFFF" if _lum(pc) > 0.06 else "#64748B")

        ch_lvls = [min(1.0, max(kick, kick_on)), bass, vocal, min(1.0, max(snare, snare_on))]
        vu_cols = ["#00FFA3", "#00FFA3", "#FACC15", "#F97316", "#FF2A55"]
        for ci, lvl in enumerate(ch_lvls):
            lit_n = int(round(lvl * 5.0))
            for seg, lid in enumerate(self._items["vu_leds"][ci]):
                c.itemconfigure(lid, fill=vu_cols[seg] if seg < lit_n else "#111827")

        for pi, pid in enumerate(self._items["mixer_pads"]):
            pc = zone_list[(pi * 2) % 11]
            c.itemconfigure(pid, fill=_hex(pc, 1.0) if _lum(pc) > 0.08 else "#1B2432")
        xf_x = (0.600 + max(-1.0, min(1.0, pan)) * 0.022) * w
        c.coords(self._items["xfader"], xf_x - 4, 0.691 * h, xf_x + 4, 0.698 * h)
        c.itemconfigure(self._items["xfader"], outline=_hex(c_pad, 1.0))

        # 6. Left-Side Alienware 17 R3: Live 11-Zone Hardware RGB + Live DJ Playlist & Waveforms!
        c.itemconfigure(self._items["lap_logo"], fill=_hex(c_log, 1.0) if _lum(c_log) > 0.05 else "#263244")
        c.itemconfigure(self._items["lap_power"], fill=_hex(c_pwr, 1.0) if _lum(c_pwr) > 0.05 else "#1E293B")
        for zname, pid in self._items["lap_kb"].items():
            zc = cols.get(zname, (0, 255, 163))
            c.itemconfigure(pid, fill=_hex(zc, 1.0) if _lum(zc) > 0.05 else "")
        c.itemconfigure(self._items["lap_pad"],
                        fill=_hex(c_pad, 1.0) if _lum(c_pad) > 0.05 else "",
                        outline=_hex(c_pad, 1.0) if _lum(c_pad) > 0.05 else "#1E293B")
        c.itemconfigure(self._items["lap_lstrip"], fill=_hex(c_ls, 1.0) if _lum(c_ls) > 0.05 else "#111827")
        c.itemconfigure(self._items["lap_rstrip"], fill=_hex(c_rs, 1.0) if _lum(c_rs) > 0.05 else "#111827")

        c.itemconfigure(self._items["dj_hdr"], text=f"ZETICUZ DJ PRO · {bpm} BPM · {sec}",
                        fill=_hex(c_pwr, 1.0) if _lum(c_pwr) > 0.2 else "#F43F5E")
        self._wave_scroll = (self._wave_scroll + dt * (6.0 + bpm / 30.0)) % 16.0
        sh_s = (0.656 - 0.526) * h
        sy0 = 0.526 * h
        wy_a = sy0 + sh_s * 0.25
        wy_b = sy0 + sh_s * 0.40
        max_amp = sh_s * 0.068
        n_wf = len(self._items["wf_a"])
        col_a = _hex(c_kl, 1.0) if _lum(c_kl) > 0.06 else "#1E293B"
        col_b = _hex(c_kr, 1.0) if _lum(c_kr) > 0.06 else "#1E293B"
        for i in range(n_wf):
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
                c.itemconfigure(bg_r, fill=_hex(c_pad, 0.35) if _lum(c_pad) > 0.15 else "#1E293B")
                c.itemconfigure(tx, fill="#FFFFFF")
            else:
                c.itemconfigure(bg_r, fill="#0D1420" if idx % 2 == 0 else "#090E17")
                c.itemconfigure(tx, fill="#64748B")
