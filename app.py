import colorsys
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import colorchooser
import winreg
from pathlib import Path

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageTk
import pystray

from effects import (
    ALIENWARE_17R3_ZONES,
    MOTION_MODES,
    MUSIC_STYLES,
    PRESET_BY_ID,
    PRESET_CATEGORIES,
    PRESETS,
    TYPING_STYLES,
    register_custom_presets,
)
from hid_engine import AlienFXEngine, GlobalInputHook
import eq_apo
from sim3d import Sim3D
from wallpaper_widget import WallpaperWidget

APP_NAME = "ZETICUZ AI RGB SYNC"
APP_VERSION = "1.3.1"
IPC_PORT = 47829

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
    RES_DIR = Path(getattr(sys, "_MEIPASS", BASE_DIR))
else:
    BASE_DIR = Path(__file__).resolve().parent
    RES_DIR = BASE_DIR


def asset_path(rel: str) -> Path:
    p = RES_DIR / rel
    if p.exists():
        return p
    return BASE_DIR / rel

DATA_DIR = Path(os.environ.get("APPDATA", str(BASE_DIR))) / "ZETICUZ AI RGB SYNC"
try:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    DATA_DIR = BASE_DIR
CONFIG_PATH = DATA_DIR / "config.json"
_OLD_CFG = BASE_DIR / "config.json"
if not CONFIG_PATH.exists() and _OLD_CFG.exists() and _OLD_CFG != CONFIG_PATH:
    try:
        shutil.copy(_OLD_CFG, CONFIG_PATH)
    except Exception:
        pass

QUICK_SWATCHES = [
    "#00FFA3", "#00E5FF", "#3B82F6", "#8B5CF6",
    "#EC4899", "#FF003C", "#F97316", "#FACC15",
    "#4ADE80", "#10B981", "#EF4444", "#FFFFFF",
]

BG_ROOT = "#06080A"
BG_PANEL = "#0B0F13"
BG_CARD = "#0F151A"
BORDER_DIM = "#19232B"
ACCENT_EMERALD = "#00FFA3"
ACCENT_CYAN = "#00E5FF"


def rgb_to_hex(rgb: tuple[int, int, int] | list[int]) -> str:
    return f"#{max(0,min(255,int(rgb[0]))):02x}{max(0,min(255,int(rgb[1]))):02x}{max(0,min(255,int(rgb[2]))):02x}"


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.strip().lstrip("#")
    if len(h) == 6:
        try:
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        except ValueError:
            pass
    return (0, 255, 163)


def load_config() -> dict:
    defaults = {
        "preset_id": "music_sync",
        "motion_override": "default",
        "music_style": "cinematic_lava",
        "typing_style": "ripple",
        "speed": 1.0,
        "brightness": 1.0,
        "spread": 1.0,
        "contrast_gamma": 1.15,
        "reverse": False,
        "lights_on": True,
        "zone_overrides": {},
        "audio_sensitivity": 1.5,
        "ambilight_saturation": 1.45,
        "idle_dim_minutes": 0,
        "battery_saver_dim": False,
        "auto_profiles_enabled": False,
        "app_profiles": {},
        "custom_presets": [],
        "typing_base": [8, 35, 30],
        "typing_ripple": [0, 255, 163],
        "hotkey_mode": "ctrl_f12",
        "show_hud_toast": True,
        "eq_enabled": False,
        "eq_preset": "Disco Club Blast",
        "eq_preamp": -6.0,
        "eq_gains": [6, 6, 4, 1, -1, 0, 2, 4, 5, 3],
        "wallpaper_enabled": False,
    }
    try:
        if CONFIG_PATH.exists():
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            defaults.update(data)
    except Exception:
        pass
    return defaults


def save_config(cfg: dict):
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    except Exception:
        pass


def get_autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ
        ) as k:
            winreg.QueryValueEx(k, "AlienRGBStudio")
            return True
    except Exception:
        return False


def set_autostart(enabled: bool):
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as k:
            if enabled:
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}" --minimized'
                else:
                    cmd = f'"{sys.executable}" "{Path(__file__).resolve()}" --minimized'
                winreg.SetValueEx(k, "AlienRGBStudio", 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(k, "AlienRGBStudio")
                except FileNotFoundError:
                    pass
    except Exception:
        pass


def make_tray_icon_image() -> Image.Image:
    p = asset_path("assets/ze_logo.png")
    if p.exists():
        try:
            return Image.open(p).convert("RGBA").resize((64, 64), Image.LANCZOS)
        except Exception:
            pass
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(10, 10, 14, 255), outline=(225, 29, 72, 255), width=3)
    return img


class SpectreVisualizerCanvas(tk.Canvas):
    """Real-time 16-bar Spectre FFT + 5-Instrument SuperFlux Stem Telemetry."""

    def __init__(self, parent, width: int = 455, height: int = 185):
        super().__init__(parent, width=width, height=height, bg="#070A0D", highlightthickness=1, highlightbackground=BORDER_DIM)
        self.height_px = height
        self.peaks = [0.04] * 16
        self.bar_ids = []
        self.peak_ids = []
        self.stem_pills = []
        self.beat_ring = None
        self._last_w = 0
        self._init_done = False
        self._ensure_items(width, height)

    def _ensure_items(self, w: int, h: int):
        self.delete("all")
        self._last_w = w
        for gy in range(52, h, 26):
            self.create_line(0, gy, w, gy, fill="#0F171E", width=1)

        self.stem_pills.clear()
        stem_defs = [
            ("KICK",  "#00FFA3"),
            ("BASS",  "#00C3FF"),
            ("VOCAL", "#E879F9"),
            ("SNARE", "#FACC15"),
            ("HIHAT", "#38BDF8"),
        ]
        px = 10
        for name, hex_c in stem_defs:
            box = self.create_rectangle(px, 7, px + 54, 24, fill="#0D141A", outline="#1B2A34", width=1)
            txt = self.create_text(px + 27, 15, text=name, fill="#64748B", font=("Consolas", 8, "bold"))
            self.stem_pills.append((box, txt, hex_c))
            px += 59

        # Dedicated Row 2 for AI Flow + Section + BPM + Speaker (100% zero overlap with stem pills!)
        self.beat_ring = self.create_text(
            12, 35, text="FLOW: LAVA METABALLS · GROOVE · 120 BPM", anchor="w", fill="#38BDF8", font=("Consolas", 8, "bold")
        )

        self.bar_ids.clear()
        self.peak_ids.clear()
        pad_x = 12
        usable_w = max(160, w - pad_x * 2)
        slot = usable_w / 16.0
        bar_w = max(6, slot * 0.68)
        for i in range(16):
            x0 = pad_x + i * slot + (slot - bar_w) / 2
            x1 = x0 + bar_w
            hue = i / 16.0 * 0.55 + 0.42
            r, g, b = colorsys.hsv_to_rgb(hue % 1.0, 0.95, 1.0)
            col = rgb_to_hex((int(r * 255), int(g * 255), int(b * 255)))
            bid = self.create_rectangle(x0, h - 14, x1, h - 10, fill=col, outline="")
            pid = self.create_rectangle(x0, h - 18, x1, h - 15, fill="#FFFFFF", outline="")
            self.bar_ids.append((bid, x0, x1))
            self.peak_ids.append((pid, x0, x1))
        self._init_done = True

    def update_bars(self, bars_16: list[float], beat: float, dev_name: str, stems: dict | None = None, flow_name: str = "LAVA METABALLS"):
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 50:
            w = self._last_w or 455
        if h < 40:
            h = self.height_px
        if not self._init_done or len(self.bar_ids) != 16 or abs(w - self._last_w) > 10:
            self._ensure_items(w, h)
        base_y = h - 10
        max_h = h - 56
        for i in range(16):
            val = min(1.0, max(0.03, bars_16[i]))
            if val >= self.peaks[i]:
                self.peaks[i] = val
            else:
                self.peaks[i] = max(val, self.peaks[i] - 0.028)

            bid, x0, x1 = self.bar_ids[i]
            top_y = base_y - val * max_h
            self.coords(bid, x0, top_y, x1, base_y)

            pid, _, _ = self.peak_ids[i]
            py = base_y - self.peaks[i] * max_h - 3
            self.coords(pid, x0, py, x1, py + 2)

        if stems:
            vals = [
                max(stems["kick_onset"], stems["kick"] * 0.8),
                stems["bass"],
                stems["vocal"],
                max(stems["snare_onset"], stems["snare"] * 0.75),
                max(stems["hihat_onset"], stems["hihat"] * 0.75),
            ]
            for (box, txt, hex_c), v in zip(self.stem_pills, vals):
                if v > 0.32:
                    r, g, b = hex_to_rgb(hex_c)
                    bg = rgb_to_hex((int(r * 0.34), int(g * 0.34), int(b * 0.34)))
                    self.itemconfigure(box, fill=bg, outline=hex_c, width=2 if v > 0.68 else 1)
                    self.itemconfigure(txt, fill="#FFFFFF")
                else:
                    self.itemconfigure(box, fill="#0D141A", outline="#1B2A34", width=1)
                    self.itemconfigure(txt, fill="#64748B")
            sec = stems.get("section", "GROOVE")
            bpm = stems.get("bpm", 120)
            sec_col = "#FF2A85" if sec == "DROP" else (ACCENT_EMERALD if sec == "GROOVE" else "#38BDF8")
            self.itemconfigure(
                self.beat_ring,
                text=f"AI FLOW: {flow_name} · {sec} · {bpm} BPM // {dev_name[:22]}",
                fill=sec_col,
            )


class MiniStageSimulatorCanvas(tk.Canvas):
    """Live 30-FPS virtual Alienware 17 R3 11-zone stage (including Alienhead Power Button!)."""

    def __init__(self, parent, width: int = 290, height: int = 185):
        super().__init__(parent, width=width, height=height, bg="#070A0D", highlightthickness=1, highlightbackground=BORDER_DIM)
        self.zone_polys: dict[str, int] = {}
        self._build_stage()

    def _build_stage(self):
        self.create_text(145, 12, text="LIVE 11-ZONE STAGE (INCL. POWER BTN)", fill="#64748B", font=("Consolas", 8, "bold"))
        self.create_polygon(62, 22, 228, 22, 238, 78, 52, 78, fill="#0E151B", outline="#1F2E3A", width=1)
        self.zone_polys["Lid"] = self.create_polygon(
            145, 30, 155, 38, 151, 53, 145, 58, 139, 53, 135, 38, fill="#0A0F14", outline="#263845", width=1
        )
        self.zone_polys["Logo"] = self.create_rectangle(112, 71, 178, 76, fill="#0A0F14", outline="#1F2E3A")

        self.create_polygon(52, 80, 238, 80, 268, 168, 22, 168, fill="#0D1318", outline="#1F2E3A", width=1)
        # Alienhead Power Button centered on upper keyboard deck!
        self.zone_polys["Power"] = self.create_polygon(
            145, 82, 152, 86, 150, 94, 145, 97, 140, 94, 138, 86, fill="#0A0F14", outline="#38BDF8", width=1
        )
        self.create_text(168, 89, text="PWR", fill="#64748B", font=("Consolas", 7, "bold"))

        self.zone_polys["L-Strip"]  = self.create_polygon(48, 88, 54, 88, 29, 164, 23, 164, fill="#0A0F14", outline="")
        self.zone_polys["R-Strip"]  = self.create_polygon(236, 88, 242, 88, 267, 164, 261, 164, fill="#0A0F14", outline="")
        self.zone_polys["Macro"]    = self.create_polygon(58, 100, 74, 100, 64, 140, 44, 140, fill="#0A0F14", outline="#151F28")
        self.zone_polys["KB Left"]  = self.create_polygon(77, 100, 118, 100, 112, 140, 67, 140, fill="#0A0F14", outline="#151F28")
        self.zone_polys["KB Mid"]   = self.create_polygon(121, 100, 167, 100, 166, 140, 115, 140, fill="#0A0F14", outline="#151F28")
        self.zone_polys["KB Right"] = self.create_polygon(170, 100, 208, 100, 213, 140, 169, 140, fill="#0A0F14", outline="#151F28")
        self.zone_polys["Numpad"]   = self.create_polygon(211, 100, 234, 100, 247, 140, 216, 140, fill="#0A0F14", outline="#151F28")
        self.zone_polys["Pad"]      = self.create_polygon(116, 144, 174, 144, 178, 163, 112, 163, fill="#0A0F14", outline="#263845")

        self.create_text(22, 176, text="HAT", anchor="w", fill="#38BDF8", font=("Consolas", 7, "bold"))
        self.create_text(82, 176, text="LAVA/BASS", fill="#00C3FF", font=("Consolas", 7, "bold"))
        self.create_text(145, 176, text="FLOW/VOCAL", fill="#E879F9", font=("Consolas", 7, "bold"))
        self.create_text(212, 176, text="SNARE", fill="#FACC15", font=("Consolas", 7, "bold"))
        self.create_text(268, 176, text="HAT", anchor="e", fill="#38BDF8", font=("Consolas", 7, "bold"))

    def update_stage(self, zones: list[dict], colors: list[tuple[int, int, int]]):
        for z, (r, g, b) in zip(zones, colors):
            pid = self.zone_polys.get(z["label"])
            if pid is not None:
                dr, dg, db = max(10, r), max(15, g), max(20, b)
                hi = max(r, g, b) > 90
                self.itemconfigure(pid, fill=rgb_to_hex((dr, dg, db)), outline="#FFFFFF" if hi else "#1A2630")


class Laptop3DCanvas(tk.Canvas):
    """Interactive 3D-styled Alienware 17 R3 laptop & lid visualizer with clickable RGB zones."""

    def __init__(self, parent, on_zone_click):
        super().__init__(parent, width=510, height=255, bg="#080B0E", highlightthickness=0, cursor="hand2")
        self.on_zone_click = on_zone_click
        self.selected_label = "KB Mid"
        self.zone_items: dict[str, int] = {}
        self._draw_chassis()

    def _draw_chassis(self):
        for x in range(0, 540, 26):
            self.create_line(x, 0, x, 270, fill="#0E151B", width=1)
        for y in range(0, 270, 26):
            self.create_line(0, y, 540, y, fill="#0E151B", width=1)

        self.create_polygon(90, 14, 420, 14, 440, 118, 70, 118, fill="#11181F", outline="#23323D", width=2)
        self.create_polygon(104, 22, 406, 22, 420, 104, 90, 104, fill="#070A0D", outline="#19242C", width=1)
        self.create_text(255, 38, text="ALIENWARE 17 R3 // ZETICUZ AI RGB SYNC", fill="#26404D", font=("Consolas", 9, "bold"))

        self.zone_items["Lid"] = self.create_polygon(
            255, 48, 272, 60, 266, 84, 255, 91, 244, 84, 238, 60,
            fill=ACCENT_EMERALD, outline="#FFFFFF", width=1, tags=("zone_Lid",)
        )
        self.zone_items["Logo"] = self.create_rectangle(
            195, 108, 315, 115, fill=ACCENT_EMERALD, outline="#080B0E", width=1, tags=("zone_Logo",)
        )

        self.create_polygon(70, 116, 440, 116, 490, 238, 20, 238, fill="#10161C", outline="#243440", width=2)
        # Clickable Alienhead Power Button centered above keyboard deck!
        self.zone_items["Power"] = self.create_polygon(
            255, 118, 267, 123, 263, 133, 255, 136, 247, 133, 243, 123,
            fill=ACCENT_EMERALD, outline="#FFFFFF", width=1, tags=("zone_Power",)
        )
        self.create_text(287, 127, text="POWER", fill="#94A3B8", font=("Consolas", 7, "bold"))

        self.zone_items["L-Strip"] = self.create_polygon(
            65, 126, 75, 126, 31, 232, 21, 232, fill=ACCENT_EMERALD, outline="#080B0E", width=1, tags=("zone_L-Strip",)
        )
        self.zone_items["R-Strip"] = self.create_polygon(
            435, 126, 445, 126, 489, 232, 479, 232, fill=ACCENT_EMERALD, outline="#080B0E", width=1, tags=("zone_R-Strip",)
        )

        self.create_polygon(82, 138, 428, 138, 456, 196, 54, 196, fill="#080B0E", outline="#1B262F", width=1)
        self.zone_items["Macro"]    = self.create_polygon(86, 141, 113, 141, 96, 193, 62, 193, fill=ACCENT_EMERALD, outline="#080B0E", width=2, tags=("zone_Macro",))
        self.zone_items["KB Left"]  = self.create_polygon(117, 141, 194, 141, 184, 193, 100, 193, fill=ACCENT_EMERALD, outline="#080B0E", width=2, tags=("zone_KB Left",))
        self.zone_items["KB Mid"]   = self.create_polygon(198, 141, 278, 141, 276, 193, 188, 193, fill=ACCENT_EMERALD, outline="#080B0E", width=2, tags=("zone_KB Mid",))
        self.zone_items["KB Right"] = self.create_polygon(282, 141, 358, 141, 366, 193, 280, 193, fill=ACCENT_EMERALD, outline="#080B0E", width=2, tags=("zone_KB Right",))
        self.zone_items["Numpad"]   = self.create_polygon(362, 141, 424, 141, 450, 193, 370, 193, fill=ACCENT_EMERALD, outline="#080B0E", width=2, tags=("zone_Numpad",))

        self.create_text(89, 167, text="M", fill="#06080A", font=("Segoe UI", 8, "bold"))
        self.create_text(148, 167, text="KB LEFT", fill="#06080A", font=("Segoe UI", 8, "bold"))
        self.create_text(235, 167, text="KB MID", fill="#06080A", font=("Segoe UI", 8, "bold"))
        self.create_text(322, 167, text="KB RIGHT", fill="#06080A", font=("Segoe UI", 8, "bold"))
        self.create_text(403, 167, text="NUMPAD", fill="#06080A", font=("Segoe UI", 7, "bold"))

        self.zone_items["Pad"] = self.create_polygon(
            190, 202, 320, 202, 328, 232, 182, 232, fill=ACCENT_EMERALD, outline="#FFFFFF", width=1, tags=("zone_Pad",)
        )
        self.create_text(255, 214, text="TOUCHPAD", fill="#06080A", font=("Segoe UI", 7, "bold"))
        self.create_text(255, 246, text="Click any zone on the 3D laptop to lock a manual color", fill="#64748B", font=("Segoe UI", 9))

        for zlabel in self.zone_items:
            self.tag_bind(f"zone_{zlabel}", "<Button-1>", lambda e, lbl=zlabel: self.on_zone_click(lbl))

    def update_colors(self, zones: list[dict], colors: list[tuple[int, int, int]], selected_label: str, overrides: dict):
        self.selected_label = selected_label
        for z, col in zip(zones, colors):
            lbl = z["label"]
            item = self.zone_items.get(lbl)
            if item is not None:
                hx = rgb_to_hex(col)
                is_sel = (lbl == selected_label)
                is_ov = (lbl in overrides)
                outline = "#FFFFFF" if is_sel else (ACCENT_EMERALD if is_ov else "#080B0E")
                width = 3 if is_sel else (2 if is_ov else 1)
                self.itemconfigure(item, fill=hx, outline=outline, width=width)



def _pt_in_poly(x, y, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-9) + xi:
            inside = not inside
        j = i
    return inside


class Laptop3DCanvas(tk.Canvas):
    """Steady, zero-lag Alienware 17 R3 11-zone interactive chassis matching exact hardware light positions."""
    W, H = 520, 290

    def __init__(self, parent, on_zone_click):
        super().__init__(parent, width=self.W, height=self.H, bg="#070A0F", highlightthickness=0, cursor="hand2")
        self.on_zone_click = on_zone_click
        self.selected_label = "KB Mid"
        self.zone_items: dict[str, int] = {}
        self.extra = None
        self._logo_img = None
        self._draw_steady_17r3()

    def _draw_steady_17r3(self):
        # Subtle studio grid
        for x in range(0, 560, 26):
            self.create_line(x, 0, x, 310, fill="#0D131A", width=1)
        for y in range(0, 310, 26):
            self.create_line(0, y, 560, y, fill="#0D131A", width=1)

        # --- Angular Chamfered Alienware 17 R3 Lid & Display Bezel (Steady!) ---
        self.create_polygon(
            96, 12, 260, 6, 424, 12, 434, 126, 86, 126,
            fill="#141922", outline="#2A3444", width=2
        )
        # Inner matte display screen
        self.create_polygon(
            106, 20, 414, 20, 420, 108, 100, 108,
            fill="#070A10", outline="#1D2634", width=1
        )
        # ZETICUZ Logo centered on screen
        lp = asset_path("assets/ze_logo.png")
        if lp.exists():
            try:
                im = Image.open(lp).convert("RGBA").resize((46, 46), Image.LANCZOS)
                self._logo_img = ImageTk.PhotoImage(im)
                self.create_image(260, 52, image=self._logo_img)
            except Exception:
                pass
        self.create_text(260, 86, text="ZETICUZ  AI RGB SYNC", fill="#CBD5E1", font=("Consolas", 9, "bold"))
        self.create_text(260, 99, text="ALIENWARE 17 R3 · 11 HARDWARE ZONES", fill="#475569", font=("Consolas", 7, "bold"))

        # Clickable Lid Alienhead badge (top-center bevel)
        self.zone_items["Lid"] = self.create_polygon(
            260, 9, 270, 14, 267, 23, 260, 26, 253, 23, 250, 14,
            fill=ACCENT_EMERALD, outline="#FFFFFF", width=1, tags=("zone_Lid",)
        )

        # Clickable ALIENWARE Hinge Logo (exact lower bezel position!)
        self.zone_items["Logo"] = self.create_rectangle(
            210, 112, 310, 121, fill=ACCENT_EMERALD, outline="#070A0F", width=1, tags=("zone_Logo",)
        )
        self.create_text(260, 116, text="ALIENWARE", fill="#06080A", font=("Consolas", 7, "bold"), tags=("zone_Logo",))

        # --- Lower Matte-Black Deck (Exact Alienware 17 R3 Silhouette!) ---
        self.create_polygon(
            84, 128, 436, 128, 492, 258, 28, 258,
            fill="#121720", outline="#283344", width=2
        )
        # Front tapered chassis lip
        self.create_polygon(
            28, 258, 492, 258, 482, 272, 38, 272,
            fill="#0B0E14", outline="#202A38", width=1
        )

        # Clickable Alienhead Power Button (centered above keyboard deck!)
        self.zone_items["Power"] = self.create_polygon(
            260, 131, 271, 136, 268, 145, 260, 148, 252, 145, 249, 136,
            fill=ACCENT_EMERALD, outline="#FFFFFF", width=1, tags=("zone_Power",)
        )
        self.create_text(294, 139, text="POWER", fill="#94A3B8", font=("Consolas", 7, "bold"))

        # Recessed Keyboard Well
        self.create_polygon(
            84, 151, 436, 151, 460, 207, 60, 207,
            fill="#070A0F", outline="#1E2836", width=1
        )

        # 5 Clickable Keyboard Zones (Macro, KB Left, KB Mid, KB Right, Numpad)
        self.zone_items["Macro"]    = self.create_polygon(88, 154, 116, 154, 102, 204, 66, 204, fill=ACCENT_EMERALD, outline="#070A0F", width=2, tags=("zone_Macro",))
        self.zone_items["KB Left"]  = self.create_polygon(120, 154, 198, 154, 190, 204, 106, 204, fill=ACCENT_EMERALD, outline="#070A0F", width=2, tags=("zone_KB Left",))
        self.zone_items["KB Mid"]   = self.create_polygon(202, 154, 282, 154, 280, 204, 194, 204, fill=ACCENT_EMERALD, outline="#070A0F", width=2, tags=("zone_KB Mid",))
        self.zone_items["KB Right"] = self.create_polygon(286, 154, 362, 154, 370, 204, 284, 204, fill=ACCENT_EMERALD, outline="#070A0F", width=2, tags=("zone_KB Right",))
        self.zone_items["Numpad"]   = self.create_polygon(366, 154, 432, 154, 454, 204, 374, 204, fill=ACCENT_EMERALD, outline="#070A0F", width=2, tags=("zone_Numpad",))

        # Detailed visible backlit keycap rows matching actual Alienware 17 R3 keyboard!
        self.kb_txt_items: dict[str, list[int]] = {}
        kb_rows_ui = [
            ("Macro",    92,  ["M1", "M2", "M3", "M4"]),
            ("KB Left",  152, ["1 2 3 4", "Q W E R", "A S D F", "Z X C V"]),
            ("KB Mid",   238, ["5 6 7 8", "T Y U I", "G H J K", "B N M ,"]),
            ("KB Right", 324, ["9 0 - =", "O P [ ]", "L ; ' ", ". /  ^"]),
            ("Numpad",   406, ["7 8 9",   "4 5 6",   "1 2 3",   "0 . E"]),
        ]
        for zlbl, cx_k, rows_k in kb_rows_ui:
            tids = []
            for ri, rtxt in enumerate(rows_k):
                tids.append(self.create_text(
                    cx_k, 160 + ri * 12, text=rtxt, fill="#FFFFFF",
                    font=("Consolas", 7, "bold"), tags=(f"zone_{zlbl}",)
                ))
            self.kb_txt_items[zlbl] = tids

        # Realistic Recessed Touchpad with physical left/right mouse buttons (exact Alienware 17 R3!)
        self.zone_items["Pad"] = self.create_polygon(
            194, 212, 326, 212, 331, 240, 189, 240,
            fill="#10151E", outline=ACCENT_EMERALD, width=2, tags=("zone_Pad",)
        )
        self.create_polygon(189, 242, 259, 242, 259, 251, 187, 251, fill="#0D1118", outline="#263244", width=1, tags=("zone_Pad",))
        self.create_polygon(261, 242, 331, 242, 333, 251, 261, 251, fill="#0D1118", outline="#263244", width=1, tags=("zone_Pad",))
        self.create_text(260, 226, text="TOUCHPAD · BASS", fill="#CBD5E1", font=("Consolas", 7, "bold"), tags=("zone_Pad",))

        # Exact Alienware 17 R3 Twin Front-Lip Tron Strips (L-Strip left front, R-Strip right front!)
        self.zone_items["L-Strip"] = self.create_polygon(
            42, 262, 202, 262, 206, 269, 46, 269,
            fill=ACCENT_CYAN, outline="#070A0F", width=1, tags=("zone_L-Strip",)
        )
        self.zone_items["R-Strip"] = self.create_polygon(
            318, 262, 478, 262, 474, 269, 314, 269,
            fill=ACCENT_CYAN, outline="#070A0F", width=1, tags=("zone_R-Strip",)
        )
        self.create_text(124, 281, text="LOWER LEFT STRIP", fill="#64748B", font=("Consolas", 7, "bold"))
        self.create_text(396, 281, text="LOWER RIGHT STRIP", fill="#64748B", font=("Consolas", 7, "bold"))

        for zlabel in self.zone_items:
            self.tag_bind(f"zone_{zlabel}", "<Button-1>", lambda e, lbl=zlabel: self.on_zone_click(lbl))

    def update_colors(self, zones, colors, selected_label, overrides):
        self.selected_label = selected_label
        from wallpaper_widget import _neon_rgb, _nhex, _lum
        for z, col in zip(zones, colors):
            lbl = z["label"]
            item = self.zone_items.get(lbl)
            if item is not None:
                lit = _lum(col) > 0.05
                hx = _nhex(col, 1.0) if lit else "#0C1017"
                is_sel = (lbl == selected_label)
                is_ov = (lbl in overrides)
                if lbl in self.kb_txt_items:
                    rd, gd, bd = _neon_rgb(col, 0.24) if lit else (12, 16, 23)
                    fill_c = f"#{max(10,rd):02x}{max(12,gd):02x}{max(18,bd):02x}"
                    txt_c = _nhex(col, 1.0, core_white=0.45) if lit else "#334155"
                    out_c = "#FFFFFF" if is_sel else ("#F43F5E" if is_ov else (hx if lit else "#1E293B"))
                    self.itemconfigure(item, fill=fill_c, outline=out_c, width=3 if is_sel else 2)
                    for tid in self.kb_txt_items[lbl]:
                        self.itemconfigure(tid, fill=txt_c)
                elif lbl == "Pad":
                    rd, gd, bd = _neon_rgb(col, 0.28) if lit else (14, 19, 27)
                    out_c = "#FFFFFF" if is_sel else ("#F43F5E" if is_ov else (hx if lit else "#1E293B"))
                    self.itemconfigure(item, fill=f"#{max(12,rd):02x}{max(14,gd):02x}{max(20,bd):02x}", outline=out_c, width=3 if is_sel else 2)
                else:
                    outline = "#FFFFFF" if is_sel else ("#F43F5E" if is_ov else "#070A0F")
                    self.itemconfigure(item, fill=hx, outline=outline, width=3 if is_sel else (2 if is_ov else 1))

class AlienRGBSpectreApp(ctk.CTk):
    def __init__(self, start_minimized: bool = False):
        super().__init__()
        try:
            import ctypes as _ct
            _ct.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ZETICUZ.AIRGBSync.1.0")
        except Exception:
            pass
        ctk.set_appearance_mode("dark")
        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.geometry("1060x770")
        self.minsize(980, 710)
        self.configure(fg_color=BG_ROOT)
        self._apply_window_icon()

        self.cfg = load_config()
        register_custom_presets(self.cfg.get("custom_presets", []))

        self.engine = AlienFXEngine()
        self.engine.preset_id = self.cfg["preset_id"] if self.cfg["preset_id"] in PRESET_BY_ID else "music_sync"
        self.engine.motion_override = self.cfg["motion_override"]
        self.engine.music_style = self.cfg.get("music_style", "cinematic_lava")
        self.engine.typing_style = self.cfg.get("typing_style", "ripple")
        self.engine.speed = float(self.cfg["speed"])
        self.engine.brightness = float(self.cfg["brightness"])
        self.engine.spread = float(self.cfg["spread"])
        self.engine.contrast_gamma = float(self.cfg.get("contrast_gamma", 1.15))
        self.engine.reverse = bool(self.cfg["reverse"])
        self.engine.lights_on = bool(self.cfg["lights_on"])
        self.engine.zone_overrides = dict(self.cfg.get("zone_overrides", {}))
        self.engine.audio.sensitivity = float(self.cfg.get("audio_sensitivity", 1.5))
        self.engine.audio.device_offsets = dict(self.cfg.get("sync_offsets", {}))
        self._sync_sig = None
        self.engine.ambilight.saturation = float(self.cfg.get("ambilight_saturation", 1.45))
        self.engine.idle_dim_minutes = int(self.cfg.get("idle_dim_minutes", 0))
        self.engine.battery_saver_dim = bool(self.cfg.get("battery_saver_dim", False))
        self.engine.auto_profiles_enabled = bool(self.cfg.get("auto_profiles_enabled", False))
        self.engine.app_profiles = dict(self.cfg.get("app_profiles", {}))
        self.engine.typing_base = tuple(self.cfg.get("typing_base", [8, 35, 30]))
        self.engine.typing_ripple = tuple(self.cfg.get("typing_ripple", [0, 255, 163]))

        if self.engine.preset_id == "music_sync" or self.engine.motion_override == "music_sync":
            self.engine.motion_override = "default"
            self.engine.audio.enabled = True
        self.engine.connect()
        self.engine.start()

        self.input_hook = GlobalInputHook(
            on_key_zone=self.engine.trigger_key_zone,
            on_cycle_hotkey=lambda: self.after(0, self.cycle_next_preset),
            on_toggle_lights=lambda: self.after(0, lambda: self.toggle_lights(show_toast=True)),
            on_music_hotkey=lambda: self.after(0, lambda: self.select_preset("music_sync", show_toast=True)),
        )
        self.input_hook.hotkey_mode = self.cfg.get("hotkey_mode", "ctrl_f12")
        self._sync_typing_hook_state()
        self.input_hook.start()

        self.card_frames: dict[str, ctk.CTkFrame] = {}
        self.music_style_cards: dict[str, ctk.CTkFrame] = {}
        self.cat_btns: dict[str, ctk.CTkButton] = {}
        self.zone_swatches: list[ctk.CTkFrame] = []
        self.ambi_swatches: list[ctk.CTkFrame] = []
        self.zone_btn_map: dict[str, ctk.CTkButton] = {}
        self.nav_btns: dict[str, ctk.CTkButton] = {}
        self.pages: dict[str, ctk.CTkFrame] = {}

        self.active_category = "all"
        self.search_query = ""
        self.selected_zone_label = "KB Mid"
        self.active_page = "presets"
        self.custom_colors = ["#00FFA3", "#00E5FF", "#FF007F"]
        self.custom_sw_btns: list[ctk.CTkButton] = []
        self.tray_icon = None
        self._toast_win = None

        self._build_ui()
        self._switch_page("visualizer" if self.engine.preset_id == "music_sync" else "presets")
        self._highlight_active_card()
        self._highlight_music_style_card()
        self._refresh_zone_editor_panel()
        self._refresh_app_rules_list()
        self._start_ipc_server()
        self._setup_tray()
        self.laptop_canvas.extra = lambda: (list(self.engine.audio.bars_16), float(self.engine.audio.kick))
        self.wall = WallpaperWidget(self, Sim3D(str(asset_path("assets/ze_logo.png"))), self._wall_state)
        if self.cfg.get("wallpaper_enabled"):
            self.after(1500, self._set_wallpaper_widget_on)
        if self.cfg.get("eq_enabled"):
            threading.Thread(target=lambda: eq_apo.apply(float(self.cfg["eq_preamp"]), list(self.cfg["eq_gains"]), True), daemon=True).start()
        self.protocol("WM_DELETE_WINDOW", self.hide_to_tray)

        if start_minimized:
            self.after(50, self.withdraw)

        self.after(45, self._tick_ui)

    def _apply_window_icon(self):
        try:
            ico = asset_path("icon.ico")
            if ico.exists():
                self.iconbitmap(str(ico))
        except Exception:
            pass
        try:
            png = asset_path("assets/ze_logo.png")
            if png.exists():
                from PIL import ImageTk
                self._icon_photo = ImageTk.PhotoImage(Image.open(png).convert("RGBA").resize((64, 64), Image.LANCZOS))
                self.wm_iconphoto(True, self._icon_photo)
        except Exception:
            pass

    def _sync_typing_hook_state(self):
        self.input_hook.enable_typing = (
            self.engine.preset_id == "reactive_typing" or self.engine.motion_override == "reactive_type"
        )

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=0, minsize=222)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ==============================================================
        # LEFT SIDEBAR (SPECTRE TOOLBOX v5.0)
        # ==============================================================
        sidebar = ctk.CTkFrame(self, width=222, fg_color=BG_PANEL, corner_radius=0, border_width=1, border_color=BORDER_DIM)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        brand = ctk.CTkFrame(sidebar, fg_color="#0D1016", corner_radius=10, border_width=1, border_color="#3D1623")
        brand.pack(fill="x", padx=12, pady=(10, 6))
        lock_p = asset_path("assets/zeticuz_lockup.png")
        if lock_p.exists():
            lock_im = Image.open(lock_p).convert("RGBA")
            self._brand_ctk_img = ctk.CTkImage(light_image=lock_im, dark_image=lock_im, size=(154, 44))
            ctk.CTkLabel(brand, text="", image=self._brand_ctk_img).pack(anchor="center", padx=10, pady=(7, 2))
        else:
            ctk.CTkLabel(brand, text="ZETICUZ", font=("Consolas", 18, "bold"), text_color="#FF2A55").pack(anchor="w", padx=12, pady=(8, 0))
        ctk.CTkLabel(brand, text=f"AI RGB SYNC · 17 R3 v{APP_VERSION}", font=("Consolas", 9, "bold"), text_color="#F43F5E").pack(anchor="center", padx=8, pady=(0, 6))

        st_col = ACCENT_EMERALD if self.engine.connected else "#F87171"
        self.hid_fps_lbl = ctk.CTkLabel(
            sidebar,
            text="● HID: ONLINE (11 ZONES)" if self.engine.connected else "● HID: OFFLINE",
            font=("Consolas", 10, "bold"),
            text_color=st_col,
        )
        self.hid_fps_lbl.pack(anchor="w", padx=16, pady=(0, 2))

        self.sys_mini_lbl = ctk.CTkLabel(sidebar, text="CPU: --%  ·  RAM: --%", font=("Consolas", 9), text_color="#64748B")
        self.sys_mini_lbl.pack(anchor="w", padx=16, pady=(0, 10))

        self.nav_presets_btn_key = "presets"
        nav_items = [
            ("presets",    f"  Effects & Presets ({len(PRESETS)})"),
            ("studio",     "  3D Zone & Creator"),
            ("visualizer", "  5-Instrument Music AI"),
            ("ambilight",  "  Screen Sync & Telemetry"),
            ("settings",   "  Typing, Hotkeys & Audio"),
            ("eq",         "  Pro EQ & Wallpaper"),
        ]
        for key, label in nav_items:
            b = ctk.CTkButton(
                sidebar, text=label, height=31, corner_radius=8, anchor="w",
                font=("Segoe UI", 12, "bold"), fg_color="transparent", hover_color="#141F26",
                text_color="#CBD5E1", command=lambda k=key: self._switch_page(k)
            )
            b.pack(fill="x", padx=12, pady=2)
            self.nav_btns[key] = b

        ctk.CTkFrame(sidebar, fg_color="transparent").pack(fill="both", expand=True)

        qbox = ctk.CTkFrame(sidebar, fg_color=BG_CARD, corner_radius=10, border_width=1, border_color=BORDER_DIM)
        qbox.pack(fill="x", padx=12, pady=(6, 10))

        self.sidebar_preset_lbl = ctk.CTkLabel(
            qbox, text="5-Instrument Music AI", font=("Segoe UI", 12, "bold"), text_color=ACCENT_EMERALD, wraplength=180
        )
        self.sidebar_preset_lbl.pack(anchor="w", padx=10, pady=(8, 4))

        self.power_btn = ctk.CTkButton(
            qbox,
            text="LIGHTS: ON" if self.engine.lights_on else "LIGHTS: OFF",
            height=32, corner_radius=8, font=("Segoe UI", 11, "bold"),
            fg_color="#059669" if self.engine.lights_on else "#27272A",
            hover_color="#10B981" if self.engine.lights_on else "#3F3F46",
            command=self.toggle_lights,
        )
        self.power_btn.pack(fill="x", padx=10, pady=3)

        ctk.CTkButton(
            qbox, text="Next Preset  (Ctrl+F12)", height=28, corner_radius=8,
            font=("Segoe UI", 10, "bold"), fg_color="#142029", hover_color="#1D313F",
            border_width=1, border_color="#233947", command=self.cycle_next_preset
        ).pack(fill="x", padx=10, pady=(3, 8))

        self.autostart_var = ctk.BooleanVar(value=get_autostart_enabled())
        ctk.CTkCheckBox(
            sidebar, text="Auto-start on boot", variable=self.autostart_var,
            font=("Segoe UI", 11), text_color="#94A3B8", fg_color="#10B981",
            command=lambda: set_autostart(self.autostart_var.get())
        ).pack(anchor="w", padx=14, pady=(0, 8))

        row_foot = ctk.CTkFrame(sidebar, fg_color="transparent")
        row_foot.pack(fill="x", padx=12, pady=(0, 8))
        ctk.CTkButton(
            row_foot, text="Tray", width=88, height=26, corner_radius=7, font=("Segoe UI", 10),
            fg_color="#162028", hover_color="#1F2E38", command=self.hide_to_tray
        ).pack(side="left", expand=True, fill="x", padx=(0, 4))
        ctk.CTkButton(
            row_foot, text="Quit", width=88, height=26, corner_radius=7, font=("Segoe UI", 10),
            fg_color="#261619", hover_color="#991B1B", command=self.quit_app
        ).pack(side="right", expand=True, fill="x", padx=(4, 0))

        # ==============================================================
        # RIGHT MAIN CONTENT AREA
        # ==============================================================
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=0, column=1, sticky="nsew", padx=12, pady=12)
        main.grid_rowconfigure(1, weight=1)
        main.grid_columnconfigure(0, weight=1)

        viz_box = ctk.CTkFrame(main, fg_color=BG_PANEL, corner_radius=12, border_width=1, border_color=BORDER_DIM)
        viz_box.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        viz_top = ctk.CTkFrame(viz_box, fg_color="transparent")
        viz_top.pack(fill="x", padx=12, pady=(7, 3))
        ctk.CTkLabel(viz_top, text="LIVE 11-ZONE HARDWARE TELEMETRY (INCL. POWER BTN)", font=("Consolas", 10, "bold"), text_color="#64748B").pack(side="left")
        self.active_theme_lbl = ctk.CTkLabel(viz_top, text="", font=("Consolas", 10, "bold"), text_color=ACCENT_CYAN)
        self.active_theme_lbl.pack(side="right")

        strip = ctk.CTkFrame(viz_box, fg_color="transparent")
        strip.pack(fill="x", padx=10, pady=(0, 8))
        for idx, z in enumerate(self.engine.zones):
            strip.grid_columnconfigure(idx, weight=1, uniform="zone")
            col_f = ctk.CTkFrame(strip, fg_color="transparent", width=10)
            col_f.grid(row=0, column=idx, sticky="ew", padx=2)
            bar = ctk.CTkFrame(col_f, height=13, width=10, corner_radius=4, fg_color=ACCENT_EMERALD)
            bar.pack(fill="x")
            ctk.CTkLabel(col_f, text=z["label"], font=("Segoe UI", 9), text_color="#64748B").pack(pady=(2, 0))
            self.zone_swatches.append(bar)

        self.page_host = ctk.CTkFrame(main, fg_color=BG_PANEL, corner_radius=12, border_width=1, border_color=BORDER_DIM)
        self.page_host.grid(row=1, column=0, sticky="nsew")
        self.page_host.grid_rowconfigure(0, weight=1)
        self.page_host.grid_columnconfigure(0, weight=1)

        for key in ("presets", "studio", "visualizer", "ambilight", "settings", "eq"):
            f = ctk.CTkFrame(self.page_host, fg_color="transparent")
            f.grid(row=0, column=0, sticky="nsew")
            self.pages[key] = f

        self._build_presets_page(self.pages["presets"])
        self._build_studio_page(self.pages["studio"])
        self._build_visualizer_page(self.pages["visualizer"])
        self._build_ambilight_page(self.pages["ambilight"])
        self._build_settings_page(self.pages["settings"])
        self._build_eq_page(self.pages["eq"])

    def _switch_page(self, key: str):
        self.active_page = key
        self.pages[key].tkraise()
        if key == "visualizer":
            with self.engine._lock:
                self.engine.always_listen_audio = True
                self.engine.audio.enabled = True
        else:
            with self.engine._lock:
                self.engine.always_listen_audio = False
        for k, b in self.nav_btns.items():
            if k == key:
                b.configure(fg_color="#11222B", text_color=ACCENT_EMERALD, border_width=1, border_color="#1E414C")
            else:
                b.configure(fg_color="transparent", text_color="#CBD5E1", border_width=0)

    # ------------------------------------------------------------------
    # PAGE 1: EFFECTS & PRESETS (36+ BESPOKE SHADERS + FILTERS)
    # ------------------------------------------------------------------
    def _build_presets_page(self, parent):
        motion_bar = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=10, border_width=1, border_color=BORDER_DIM)
        motion_bar.pack(fill="x", padx=10, pady=(10, 6))

        row1 = ctk.CTkFrame(motion_bar, fg_color="transparent")
        row1.pack(fill="x", padx=12, pady=(8, 4))

        ctk.CTkLabel(row1, text="Motion Shader:", font=("Segoe UI", 11, "bold"), text_color="#E2E8F0").pack(side="left")

        motion_labels = [lbl for _, lbl in MOTION_MODES]
        self._motion_key_by_label = {lbl: key for key, lbl in MOTION_MODES}
        self._motion_label_by_key = {key: lbl for key, lbl in MOTION_MODES}

        self.motion_menu = ctk.CTkOptionMenu(
            row1, values=motion_labels, width=215, height=28,
            fg_color="#141E26", button_color="#059669", button_hover_color="#10B981",
            dropdown_fg_color=BG_PANEL, command=self.on_motion_change
        )
        self.motion_menu.set(self._motion_label_by_key.get(self.engine.motion_override, "Preset Signature Motion"))
        self.motion_menu.pack(side="left", padx=(8, 12))

        self.reverse_var = ctk.BooleanVar(value=self.engine.reverse)
        ctk.CTkSwitch(
            row1, text="Reverse Flow", variable=self.reverse_var,
            font=("Segoe UI", 11), progress_color=ACCENT_EMERALD, command=self.on_reverse_toggle
        ).pack(side="left", padx=6)

        # Search box on top right
        self.search_entry = ctk.CTkEntry(
            row1, width=185, height=28, placeholder_text="Search 36+ effects...",
            fg_color="#0B1014", border_color="#1F2E3A"
        )
        self.search_entry.pack(side="right")
        self.search_entry.bind("<KeyRelease>", self._on_search_change)

        row2 = ctk.CTkFrame(motion_bar, fg_color="transparent")
        row2.pack(fill="x", padx=12, pady=(2, 8))
        for i in range(4):
            row2.grid_columnconfigure(i, weight=1, uniform="sl")

        f_spd = ctk.CTkFrame(row2, fg_color="transparent")
        f_spd.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.speed_lbl = ctk.CTkLabel(f_spd, text=f"Speed: {self.engine.speed:.1f}x", font=("Segoe UI", 10, "bold"), text_color="#94A3B8")
        self.speed_lbl.pack(anchor="w")
        s_spd = ctk.CTkSlider(f_spd, from_=0.2, to=3.0, number_of_steps=28, progress_color=ACCENT_EMERALD, button_color=ACCENT_EMERALD, command=self.on_speed_change)
        s_spd.set(self.engine.speed)
        s_spd.pack(fill="x")

        f_bri = ctk.CTkFrame(row2, fg_color="transparent")
        f_bri.grid(row=0, column=1, sticky="ew", padx=6)
        self.bri_lbl = ctk.CTkLabel(f_bri, text=f"Brightness: {int(self.engine.brightness*100)}%", font=("Segoe UI", 10, "bold"), text_color="#94A3B8")
        self.bri_lbl.pack(anchor="w")
        s_bri = ctk.CTkSlider(f_bri, from_=0.1, to=1.0, number_of_steps=18, progress_color=ACCENT_EMERALD, button_color=ACCENT_EMERALD, command=self.on_brightness_change)
        s_bri.set(self.engine.brightness)
        s_bri.pack(fill="x")

        f_spr = ctk.CTkFrame(row2, fg_color="transparent")
        f_spr.grid(row=0, column=2, sticky="ew", padx=6)
        self.spread_lbl = ctk.CTkLabel(f_spr, text=f"Wave Scale: {self.engine.spread:.1f}x", font=("Segoe UI", 10, "bold"), text_color="#94A3B8")
        self.spread_lbl.pack(anchor="w")
        s_spr = ctk.CTkSlider(f_spr, from_=0.4, to=2.5, number_of_steps=21, progress_color=ACCENT_CYAN, button_color=ACCENT_CYAN, command=self.on_spread_change)
        s_spr.set(self.engine.spread)
        s_spr.pack(fill="x")

        f_con = ctk.CTkFrame(row2, fg_color="transparent")
        f_con.grid(row=0, column=3, sticky="ew", padx=(6, 0))
        self.contrast_lbl = ctk.CTkLabel(f_con, text=f"Dark Contrast: {self.engine.contrast_gamma:.1f}x", font=("Segoe UI", 10, "bold"), text_color="#94A3B8")
        self.contrast_lbl.pack(anchor="w")
        s_con = ctk.CTkSlider(f_con, from_=1.0, to=2.4, number_of_steps=14, progress_color="#A855F7", button_color="#A855F7", command=self.on_contrast_change)
        s_con.set(self.engine.contrast_gamma)
        s_con.pack(fill="x")

        # Category Filter Bar
        cat_bar = ctk.CTkFrame(parent, fg_color="transparent")
        cat_bar.pack(fill="x", padx=10, pady=(0, 4))
        cats_ext = list(PRESET_CATEGORIES) + [("custom", "Custom Saved")]
        for ckey, clbl in cats_ext:
            b = ctk.CTkButton(
                cat_bar, text=clbl, height=26, width=90, corner_radius=7,
                font=("Segoe UI", 11, "bold"),
                fg_color="#059669" if ckey == "all" else "#131C23",
                hover_color="#10B981",
                command=lambda k=ckey: self._set_category_filter(k)
            )
            b.pack(side="left", padx=(0, 6))
            self.cat_btns[ckey] = b

        self.presets_scroll = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        self.presets_scroll.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.presets_scroll.grid_columnconfigure(0, weight=1, uniform="pcol")
        self.presets_scroll.grid_columnconfigure(1, weight=1, uniform="pcol")
        self._rebuild_preset_cards()

    def _rebuild_preset_cards(self):
        for child in self.presets_scroll.winfo_children():
            child.destroy()
        self.card_frames.clear()

        filtered = []
        q = self.search_query.strip().lower()
        for p in PRESETS:
            if self.active_category != "all" and p.get("cat", "signature") != self.active_category:
                continue
            if q and (q not in p["name"].lower() and q not in p["subtitle"].lower()):
                continue
            filtered.append(p)

        for idx, preset in enumerate(filtered):
            r = idx // 2
            c = idx % 2
            card = ctk.CTkFrame(
                self.presets_scroll, fg_color=BG_CARD, corner_radius=10, border_width=2, border_color=BORDER_DIM, cursor="hand2"
            )
            card.grid(row=r, column=c, sticky="nsew", padx=5, pady=4)

            sw_row = ctk.CTkFrame(card, fg_color="transparent", height=7)
            sw_row.pack(fill="x", padx=10, pady=(8, 4))
            for s_idx, hx in enumerate(preset["swatches"]):
                sw_row.grid_columnconfigure(s_idx, weight=1, uniform="sw")
                seg = ctk.CTkFrame(sw_row, height=6, width=10, corner_radius=3, fg_color=hx)
                seg.grid(row=0, column=s_idx, sticky="ew", padx=1)
                seg.bind("<Button-1>", lambda e, pid=preset["id"]: self.select_preset(pid))

            head_r = ctk.CTkFrame(card, fg_color="transparent")
            head_r.pack(fill="x", padx=11)
            t_lbl = ctk.CTkLabel(head_r, text=preset["name"], font=("Segoe UI", 13, "bold"), text_color="#F1F5F9", anchor="w")
            t_lbl.pack(side="left")
            if preset.get("cat") == "custom":
                del_b = ctk.CTkButton(
                    head_r, text="✕", width=22, height=20, corner_radius=5, fg_color="#2A1619", hover_color="#991B1B",
                    font=("Segoe UI", 10), command=lambda pid=preset["id"]: self._delete_custom_preset(pid)
                )
                del_b.pack(side="right")

            s_lbl = ctk.CTkLabel(card, text=preset["subtitle"], font=("Segoe UI", 10), text_color="#64748B", anchor="w")
            s_lbl.pack(fill="x", padx=11, pady=(0, 8))

            for w in (card, sw_row, head_r, t_lbl, s_lbl):
                w.bind("<Button-1>", lambda e, pid=preset["id"]: self.select_preset(pid))
            self.card_frames[preset["id"]] = card

        self._highlight_active_card()

    def _set_category_filter(self, cat_key: str):
        self.active_category = cat_key
        for k, b in self.cat_btns.items():
            b.configure(fg_color="#059669" if k == cat_key else "#131C23")
        self._rebuild_preset_cards()

    def _on_search_change(self, _event=None):
        self.search_query = self.search_entry.get()
        self._rebuild_preset_cards()

    # ------------------------------------------------------------------
    # PAGE 2: 3D LAPTOP ZONE STUDIO + CUSTOM EFFECT CREATOR
    # ------------------------------------------------------------------
    def _build_studio_page(self, parent):
        outer = ctk.CTkFrame(parent, fg_color="transparent")
        outer.pack(fill="both", expand=True, padx=10, pady=10)
        outer.grid_columnconfigure(0, weight=1)
        outer.grid_columnconfigure(1, weight=0, minsize=255)
        outer.grid_rowconfigure(0, weight=1)
        outer.grid_rowconfigure(1, weight=0)

        left_col = ctk.CTkFrame(outer, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_DIM)
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 10), pady=(0, 8))

        self.laptop_canvas = Laptop3DCanvas(left_col, on_zone_click=self.select_zone_for_edit)
        self.laptop_canvas.pack(fill="both", expand=True, padx=6, pady=6)

        z_pills = ctk.CTkFrame(left_col, fg_color="transparent")
        z_pills.pack(fill="x", padx=8, pady=(0, 8))
        for idx, z in enumerate(self.engine.zones):
            r = idx // 6
            c = idx % 6
            z_pills.grid_columnconfigure(c, weight=1, uniform="zp")
            btn = ctk.CTkButton(
                z_pills, text=z["label"], height=24, corner_radius=6, font=("Segoe UI", 10, "bold"),
                fg_color="#141E26", hover_color="#059669",
                command=lambda lbl=z["label"]: self.select_zone_for_edit(lbl)
            )
            btn.grid(row=r, column=c, sticky="ew", padx=2, pady=2)
            self.zone_btn_map[z["label"]] = btn

        right_col = ctk.CTkFrame(outer, width=255, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_DIM)
        right_col.grid(row=0, column=1, rowspan=2, sticky="ns")
        right_col.grid_propagate(False)

        self.zone_title_lbl = ctk.CTkLabel(right_col, text="Zone: KB Mid", font=("Segoe UI", 14, "bold"), text_color=ACCENT_EMERALD)
        self.zone_title_lbl.pack(anchor="w", padx=12, pady=(10, 2))
        self.zone_mode_lbl = ctk.CTkLabel(right_col, text="Mode: Following Effect", font=("Segoe UI", 11), text_color="#94A3B8")
        self.zone_mode_lbl.pack(anchor="w", padx=12, pady=(0, 6))

        self.zone_preview_box = ctk.CTkFrame(right_col, height=26, corner_radius=8, fg_color=ACCENT_EMERALD)
        self.zone_preview_box.pack(fill="x", padx=12, pady=(0, 8))

        self.r_slider = self._make_rgb_slider(right_col, "Red", "#EF4444")
        self.g_slider = self._make_rgb_slider(right_col, "Green", "#22C55E")
        self.b_slider = self._make_rgb_slider(right_col, "Blue", "#3B82F6")

        sw_grid = ctk.CTkFrame(right_col, fg_color="transparent")
        sw_grid.pack(fill="x", padx=12, pady=(6, 6))
        for i, hx in enumerate(QUICK_SWATCHES):
            sw_grid.grid_columnconfigure(i % 4, weight=1, uniform="qsw")
            b = ctk.CTkButton(
                sw_grid, text="", width=42, height=20, corner_radius=5, fg_color=hx, hover_color=hx,
                command=lambda h=hx: self._apply_swatch_to_selected_zone(h)
            )
            b.grid(row=i // 4, column=i % 4, padx=2, pady=2)

        ctk.CTkButton(
            right_col, text="Lock Color on Selected Zone", height=28, corner_radius=8,
            font=("Segoe UI", 11, "bold"), fg_color="#059669", hover_color="#10B981",
            command=self._lock_current_rgb_to_zone
        ).pack(fill="x", padx=12, pady=2)

        ctk.CTkButton(
            right_col, text="Apply to Keyboard Only", height=26, corner_radius=8,
            font=("Segoe UI", 10), fg_color="#122638", hover_color="#193752",
            command=lambda: self._apply_rgb_to_group(["Macro", "KB Left", "KB Mid", "KB Right", "Numpad"])
        ).pack(fill="x", padx=12, pady=2)

        ctk.CTkButton(
            right_col, text="Apply to Lid + Logo + Power", height=26, corner_radius=8,
            font=("Segoe UI", 10), fg_color="#122638", hover_color="#193752",
            command=lambda: self._apply_rgb_to_group(["Lid", "Logo", "Power"])
        ).pack(fill="x", padx=12, pady=2)

        ctk.CTkButton(
            right_col, text="Apply to Side Strips + Pad", height=26, corner_radius=8,
            font=("Segoe UI", 10), fg_color="#122638", hover_color="#193752",
            command=lambda: self._apply_rgb_to_group(["L-Strip", "R-Strip", "Pad"])
        ).pack(fill="x", padx=12, pady=2)

        ctk.CTkButton(
            right_col, text="Zone -> Follow Global Effect", height=26, corner_radius=8,
            font=("Segoe UI", 10), fg_color="#16222B", hover_color="#1E313E",
            command=self._clear_selected_zone_override
        ).pack(fill="x", padx=12, pady=2)

        ctk.CTkButton(
            right_col, text="Reset All Zones to Effect", height=26, corner_radius=8,
            font=("Segoe UI", 10), fg_color="#2A1619", hover_color="#991B1B",
            command=self._reset_all_zone_overrides
        ).pack(fill="x", padx=12, pady=(4, 8))

        # Bottom Left: Custom Animated Preset Creator!
        creator = ctk.CTkFrame(outer, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_DIM)
        creator.grid(row=1, column=0, sticky="ew", padx=(0, 10))

        c_top = ctk.CTkFrame(creator, fg_color="transparent")
        c_top.pack(fill="x", padx=12, pady=(8, 4))
        ctk.CTkLabel(c_top, text="CUSTOM EFFECT DESIGNER (CREATE & SAVE YOUR OWN THEME)", font=("Consolas", 10, "bold"), text_color=ACCENT_CYAN).pack(side="left")

        c_row = ctk.CTkFrame(creator, fg_color="transparent")
        c_row.pack(fill="x", padx=12, pady=(0, 10))

        self.custom_name_entry = ctk.CTkEntry(c_row, width=145, height=28, placeholder_text="My Custom Theme", fg_color="#0A0F14")
        self.custom_name_entry.pack(side="left", padx=(0, 8))

        self.custom_sw_btns.clear()
        for ci in range(3):
            b = ctk.CTkButton(
                c_row, text=f"C{ci+1}", width=38, height=28, corner_radius=6,
                fg_color=self.custom_colors[ci], hover_color=self.custom_colors[ci],
                text_color="#000000", font=("Segoe UI", 10, "bold"),
                command=lambda idx=ci: self._pick_custom_color(idx)
            )
            b.pack(side="left", padx=2)
            self.custom_sw_btns.append(b)

        shader_choices = [lbl for key, lbl in MOTION_MODES if key not in ("default", "music_sync", "screen_ambilight", "sys_telemetry")]
        self.custom_shader_menu = ctk.CTkOptionMenu(
            c_row, values=shader_choices, width=165, height=28, fg_color="#141E26", button_color="#0E7490"
        )
        self.custom_shader_menu.set("DNA Double-Helix Weave")
        self.custom_shader_menu.pack(side="left", padx=8)

        ctk.CTkButton(
            c_row, text="+ Save Preset", width=105, height=28, corner_radius=8,
            font=("Segoe UI", 11, "bold"), fg_color="#059669", hover_color="#10B981",
            command=self._save_custom_preset
        ).pack(side="right")

    def _pick_custom_color(self, idx: int):
        res = colorchooser.askcolor(color=self.custom_colors[idx], title=f"Choose Custom Color {idx+1}")
        if res and res[1]:
            self.custom_colors[idx] = res[1]
            self.custom_sw_btns[idx].configure(fg_color=res[1], hover_color=res[1])

    def _save_custom_preset(self):
        name = self.custom_name_entry.get().strip() or f"Custom Neon {len(self.cfg.get('custom_presets', [])) + 1}"
        shader_lbl = self.custom_shader_menu.get()
        mode_key = self._motion_key_by_label.get(shader_lbl, "dna_helix")
        c1, c2, c3 = self.custom_colors
        pal = [list(hex_to_rgb(c1)), list(hex_to_rgb(c2)), list(hex_to_rgb(c3)), list(hex_to_rgb(c2)), list(hex_to_rgb(c1))]
        pid = f"custom_{int(time.time() * 1000) % 1000000}"
        new_p = {
            "id": pid,
            "cat": "custom",
            "name": name,
            "subtitle": f"Custom · {shader_lbl}",
            "swatches": [c1, c2, c3, c2, c1],
            "mode": mode_key,
            "palette": [tuple(x) for x in pal],
        }
        c_list = list(self.cfg.get("custom_presets", []))
        c_list.append(new_p)
        self.cfg["custom_presets"] = c_list
        save_config(self.cfg)
        register_custom_presets(c_list)
        self.nav_btns["presets"].configure(text=f"  Effects & Presets ({len(PRESETS)})")
        self._rebuild_preset_cards()
        self.select_preset(pid, show_toast=True)

    def _delete_custom_preset(self, pid: str):
        c_list = [p for p in self.cfg.get("custom_presets", []) if p.get("id") != pid]
        self.cfg["custom_presets"] = c_list
        save_config(self.cfg)
        register_custom_presets(c_list)
        self.nav_btns["presets"].configure(text=f"  Effects & Presets ({len(PRESETS)})")
        if self.engine.preset_id == pid:
            self.select_preset("rainbow_wave")
        self._rebuild_preset_cards()

    def _make_rgb_slider(self, parent, name: str, color: str):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.pack(fill="x", padx=12, pady=1)
        ctk.CTkLabel(f, text=name, font=("Segoe UI", 10, "bold"), text_color="#94A3B8").pack(anchor="w")
        sl = ctk.CTkSlider(
            f, from_=0, to=255, number_of_steps=255, progress_color=color, button_color=color,
            command=lambda _v: self._on_rgb_slider_drag()
        )
        sl.set(128)
        sl.pack(fill="x")
        return sl

    # ------------------------------------------------------------------
    # PAGE 3: 5-INSTRUMENT SUPERFLUX MUSIC VIRTUALIZER
    # ------------------------------------------------------------------
    def _build_visualizer_page(self, parent):
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        wrap.pack(fill="both", expand=True, padx=10, pady=10)

        top = ctk.CTkFrame(wrap, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_DIM)
        top.pack(fill="x", pady=(0, 10))

        head = ctk.CTkFrame(top, fg_color="transparent")
        head.pack(fill="x", padx=12, pady=(10, 6))
        ctk.CTkLabel(head, text="5-INSTRUMENT SUPERFLUX AI // LIVE STAGE VIRTUALIZER", font=("Consolas", 12, "bold"), text_color=ACCENT_EMERALD).pack(side="left")
        ctk.CTkButton(
            head, text="Activate Music Sync", height=28, corner_radius=8, font=("Segoe UI", 11, "bold"),
            fg_color="#059669", hover_color="#10B981", command=lambda: self.select_preset("music_sync")
        ).pack(side="right")
        ctk.CTkButton(
            head, text="▶ Test 5-Instrument Beat Demo (8s)", height=28, corner_radius=8, font=("Segoe UI", 11, "bold"),
            fg_color="#13293D", hover_color="#1B3B58", border_width=1, border_color="#2A5478",
            command=self.run_instrument_demo
        ).pack(side="right", padx=(0, 8))

        dual = ctk.CTkFrame(top, fg_color="transparent")
        dual.pack(fill="x", padx=12, pady=(0, 8))
        dual.grid_columnconfigure(0, weight=1)
        dual.grid_columnconfigure(1, weight=0)

        self.spectre_canvas = SpectreVisualizerCanvas(dual, width=455, height=185)
        self.spectre_canvas.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.mini_stage_canvas = MiniStageSimulatorCanvas(dual, width=290, height=185)
        self.mini_stage_canvas.grid(row=0, column=1, sticky="ns")

        sens_row = ctk.CTkFrame(top, fg_color="transparent")
        sens_row.pack(fill="x", padx=12, pady=(0, 10))
        self.sens_lbl = ctk.CTkLabel(sens_row, text=f"Onset Sensitivity: {self.engine.audio.sensitivity:.1f}x", font=("Segoe UI", 11, "bold"), text_color="#CBD5E1")
        self.sens_lbl.pack(side="left")
        s_sens = ctk.CTkSlider(
            sens_row, from_=0.5, to=3.5, number_of_steps=30, progress_color=ACCENT_CYAN, button_color=ACCENT_CYAN,
            command=self.on_sensitivity_change
        )
        s_sens.set(self.engine.audio.sensitivity)
        s_sens.pack(side="left", fill="x", expand=True, padx=(14, 0))

        sync_row = ctk.CTkFrame(top, fg_color="transparent")
        sync_row.pack(fill="x", padx=12, pady=(0, 10))
        self.sync_lbl = ctk.CTkLabel(sync_row, text="", font=("Segoe UI", 11, "bold"), text_color="#FACC15", width=300, anchor="w")
        self.sync_lbl.pack(side="left")
        self.sync_slider = ctk.CTkSlider(
            sync_row, from_=0, to=600, number_of_steps=120, progress_color="#FACC15", button_color="#FACC15",
            command=self.on_sync_change
        )
        self.sync_slider.set(self.engine.audio.sync_delay_ms)
        self.sync_slider.pack(side="left", fill="x", expand=True, padx=(10, 6))
        ctk.CTkButton(sync_row, text="Auto", width=48, height=24, fg_color="#1B2A34", hover_color="#27404F",
                      command=self.reset_sync_auto).pack(side="left")
        self._refresh_sync_label()

        ctk.CTkLabel(wrap, text="CHOOSE SMART AUDIO-REACTIVE CHOREOGRAPHY ENGINE", font=("Consolas", 11, "bold"), text_color="#94A3B8").pack(anchor="w", pady=(0, 6))

        style_grid = ctk.CTkScrollableFrame(wrap, fg_color="transparent")
        style_grid.pack(fill="both", expand=True)
        style_grid.grid_columnconfigure(0, weight=1, uniform="ms")
        style_grid.grid_columnconfigure(1, weight=1, uniform="ms")

        descs = {
            "stereo_dance":    "True Left/Right stereo jump dancing — lights ONLY the active side (opposite side cuts dark) + Touchpad main bass & vocal mid bridge",
            "drone_show":      "14 geometric China drone-show light formations morphing on every beat (Wings, Vee, Crown, Diamond, Arrows, Checker) with hard-cut contrast",
            "cinematic_lava":  "SignalRGB-style liquid RGB lava flow + random beat color morphs + 7 auto-switching tempo animations + Power Button beat heart",
            "smart_orchestra": "Dedicated instrument zones + silk underglow: Kick=Power/Logo/Lid | Bass=Left KB | Vocal Pitch=Mid KB | Snare=Right/Numpad | Hats=Strips",
            "piano_pitch":     "Melody pitch spotlight physically walks left <-> right across keyboard notes while Kick pulses Power/Center & Hats sparkle Edges",
            "ai_choreo":       "Auto-switches 6 spatial dance moves every 4 kicks: running bolts, sparks, checkerboard & mirror chase",
            "spectre_pulse":   "Travelling SuperFlux shockwave rings radiating from Power/Logo/Lid into dark side strips",
            "freq_rainbow":    "Noise-gated 11-band FFT frequency spectrum mapped across every hardware zone",
            "vu_meter":        "Symmetric stereo VU level meter filling outward with beat-random colors",
            "bass_shockwave":  "Sub-bass explosion particles radiating from Power Button & Lid on every kick transient",
            "club_strobe":     "Beat-locked left/right alternating neon flashes on Kick & Snare cracks",
            "lofi_glow":       "Smooth warm amber, violet & teal pitch-reactive glow",
        }

        for idx, (skey, sname) in enumerate(MUSIC_STYLES):
            if idx == 0:
                r, c, span = 0, 0, 2
            else:
                r = 1 + (idx - 1) // 2
                c = (idx - 1) % 2
                span = 1
            card = ctk.CTkFrame(style_grid, fg_color=BG_CARD, corner_radius=10, border_width=2, border_color=BORDER_DIM, cursor="hand2")
            card.grid(row=r, column=c, columnspan=span, sticky="nsew", padx=5, pady=4)

            t1 = ctk.CTkLabel(card, text=sname, font=("Segoe UI", 13, "bold"), text_color="#F1F5F9", anchor="w")
            t1.pack(fill="x", padx=12, pady=(9, 2))
            wrap_px = 680 if span == 2 else 310
            t2 = ctk.CTkLabel(card, text=descs.get(skey, ""), font=("Segoe UI", 10), text_color="#64748B", anchor="w", wraplength=wrap_px, justify="left")
            t2.pack(fill="x", padx=12, pady=(0, 9))

            for w in (card, t1, t2):
                w.bind("<Button-1>", lambda e, k=skey: self.select_music_style(k))
            self.music_style_cards[skey] = card

    # ------------------------------------------------------------------
    # PAGE 4: SCREEN AMBILIGHT, HARDWARE TELEMETRY & SMART AUTOMATION
    # ------------------------------------------------------------------
    def _build_ambilight_page(self, parent):
        wrap = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        wrap.pack(fill="both", expand=True, padx=10, pady=10)

        # 1. Screen Ambilight Card
        a_card = ctk.CTkFrame(wrap, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_DIM)
        a_card.pack(fill="x", pady=(0, 10))
        a_head = ctk.CTkFrame(a_card, fg_color="transparent")
        a_head.pack(fill="x", padx=14, pady=(10, 4))
        ctk.CTkLabel(a_head, text="LIVE SCREEN AMBILIGHT // GAME & MOVIE COLOR SYNC", font=("Consolas", 12, "bold"), text_color=ACCENT_CYAN).pack(side="left")
        ctk.CTkButton(
            a_head, text="Activate Screen Ambilight", height=28, corner_radius=8, font=("Segoe UI", 11, "bold"),
            fg_color="#0284C7", hover_color="#0EA5E9", command=lambda: self.select_preset("screen_ambilight")
        ).pack(side="right")

        ctk.CTkLabel(
            a_card,
            text="Samples 10 spatial regions of your live screen (Left/Right edges, Top horizon, Keyboard span) at 12 FPS with vivid saturation boost — extending games, anime, and movies onto your Alienware chassis!",
            font=("Segoe UI", 11), text_color="#94A3B8", wraplength=740, justify="left"
        ).pack(anchor="w", padx=14, pady=(0, 8))

        ambi_strip = ctk.CTkFrame(a_card, fg_color="transparent")
        ambi_strip.pack(fill="x", padx=14, pady=(0, 8))
        self.ambi_swatches.clear()
        for idx, z in enumerate(self.engine.zones):
            ambi_strip.grid_columnconfigure(idx, weight=1, uniform="az")
            bar = ctk.CTkFrame(ambi_strip, height=16, width=10, corner_radius=4, fg_color="#1E293B")
            bar.grid(row=0, column=idx, sticky="ew", padx=2)
            self.ambi_swatches.append(bar)

        sat_row = ctk.CTkFrame(a_card, fg_color="transparent")
        sat_row.pack(fill="x", padx=14, pady=(0, 12))
        self.ambi_sat_lbl = ctk.CTkLabel(sat_row, text=f"Color Saturation Boost: {self.engine.ambilight.saturation:.2f}x", font=("Segoe UI", 11, "bold"), text_color="#CBD5E1")
        self.ambi_sat_lbl.pack(side="left")
        s_sat = ctk.CTkSlider(
            sat_row, from_=1.0, to=2.2, number_of_steps=24, progress_color=ACCENT_CYAN, button_color=ACCENT_CYAN,
            command=self.on_ambi_sat_change
        )
        s_sat.set(self.engine.ambilight.saturation)
        s_sat.pack(side="left", fill="x", expand=True, padx=(14, 0))

        # 2. Live CPU / RAM Hardware Telemetry Gauge Card
        t_card = ctk.CTkFrame(wrap, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_DIM)
        t_card.pack(fill="x", pady=(0, 10))
        t_head = ctk.CTkFrame(t_card, fg_color="transparent")
        t_head.pack(fill="x", padx=14, pady=(10, 6))
        ctk.CTkLabel(t_head, text="LIVE HARDWARE TELEMETRY RGB (CPU / RAM / POWER GAUGE)", font=("Consolas", 12, "bold"), text_color=ACCENT_EMERALD).pack(side="left")
        ctk.CTkButton(
            t_head, text="Activate Thermal Gauge RGB", height=28, corner_radius=8, font=("Segoe UI", 11, "bold"),
            fg_color="#059669", hover_color="#10B981", command=lambda: self.select_preset("sys_telemetry")
        ).pack(side="right")

        g_bars = ctk.CTkFrame(t_card, fg_color="transparent")
        g_bars.pack(fill="x", padx=14, pady=(0, 12))
        self.cpu_bar_lbl = ctk.CTkLabel(g_bars, text="CPU Load: --%", font=("Consolas", 10, "bold"), text_color="#CBD5E1")
        self.cpu_bar_lbl.pack(anchor="w")
        self.cpu_prog = ctk.CTkProgressBar(g_bars, height=10, progress_color=ACCENT_EMERALD, fg_color="#16222B")
        self.cpu_prog.set(0.2)
        self.cpu_prog.pack(fill="x", pady=(2, 6))

        self.ram_bar_lbl = ctk.CTkLabel(g_bars, text="RAM Usage: --%  ·  Power: AC Plugged In", font=("Consolas", 10, "bold"), text_color="#CBD5E1")
        self.ram_bar_lbl.pack(anchor="w")
        self.ram_prog = ctk.CTkProgressBar(g_bars, height=10, progress_color=ACCENT_CYAN, fg_color="#16222B")
        self.ram_prog.set(0.4)
        self.ram_prog.pack(fill="x", pady=(2, 0))

        # 3. Smart App / Game Auto-Profile Switcher
        p_card = ctk.CTkFrame(wrap, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_DIM)
        p_card.pack(fill="x", pady=(0, 10))
        p_head = ctk.CTkFrame(p_card, fg_color="transparent")
        p_head.pack(fill="x", padx=14, pady=(10, 4))
        ctk.CTkLabel(p_head, text="SMART APP & GAME AUTO-PROFILE SWITCHER", font=("Consolas", 12, "bold"), text_color="#E879F9").pack(side="left")
        self.autoprof_var = ctk.BooleanVar(value=self.engine.auto_profiles_enabled)
        ctk.CTkSwitch(
            p_head, text="Enable Auto-Switch", variable=self.autoprof_var,
            progress_color="#E879F9", command=self.on_autoprof_toggle
        ).pack(side="right")

        ctk.CTkLabel(
            p_card,
            text="Automatically activates a specific RGB preset when a game or app window is focused (reverts to your default preset when minimized):",
            font=("Segoe UI", 11), text_color="#94A3B8", wraplength=740, justify="left"
        ).pack(anchor="w", padx=14, pady=(0, 6))

        add_row = ctk.CTkFrame(p_card, fg_color="transparent")
        add_row.pack(fill="x", padx=14, pady=(0, 8))
        self.rule_exe_entry = ctk.CTkEntry(add_row, width=180, height=28, placeholder_text="e.g. chrome.exe or dota2.exe", fg_color="#0A0F14")
        self.rule_exe_entry.pack(side="left", padx=(0, 8))

        preset_names = [f"{p['name']} ({p['id']})" for p in PRESETS]
        self.rule_preset_menu = ctk.CTkOptionMenu(add_row, values=preset_names, width=240, height=28, fg_color="#141E26", button_color="#7E22CE")
        self.rule_preset_menu.set(preset_names[0])
        self.rule_preset_menu.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            add_row, text="+ Add Rule", width=95, height=28, corner_radius=8, font=("Segoe UI", 11, "bold"),
            fg_color="#7E22CE", hover_color="#9333EA", command=self._add_app_rule
        ).pack(side="left")

        self.rules_list_frame = ctk.CTkFrame(p_card, fg_color="transparent")
        self.rules_list_frame.pack(fill="x", padx=14, pady=(0, 10))

        # 4. Smart Power & Idle LED Sleep Guard
        s_card = ctk.CTkFrame(wrap, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_DIM)
        s_card.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(s_card, text="SMART IDLE SLEEP & BATTERY SAVER GUARD", font=("Consolas", 12, "bold"), text_color="#FACC15").pack(anchor="w", padx=14, pady=(10, 6))
        s_row = ctk.CTkFrame(s_card, fg_color="transparent")
        s_row.pack(fill="x", padx=14, pady=(0, 12))

        ctk.CTkLabel(s_row, text="Auto-Sleep LEDs When Idle:", font=("Segoe UI", 11), text_color="#CBD5E1").pack(side="left", padx=(0, 8))
        idle_map = {"Never (Always On)": 0, "After 5 Minutes": 5, "After 10 Minutes": 10, "After 15 Minutes": 15, "After 30 Minutes": 30}
        self._idle_min_by_lbl = idle_map
        inv_idle = {v: k for k, v in idle_map.items()}
        idle_menu = ctk.CTkOptionMenu(
            s_row, values=list(idle_map.keys()), width=175, height=28, fg_color="#141E26", button_color="#D97706",
            command=self.on_idle_change
        )
        idle_menu.set(inv_idle.get(self.engine.idle_dim_minutes, "Never (Always On)"))
        idle_menu.pack(side="left", padx=(0, 18))

        self.bat_dim_var = ctk.BooleanVar(value=self.engine.battery_saver_dim)
        ctk.CTkSwitch(
            s_row, text="Cap Brightness at 40% on Battery", variable=self.bat_dim_var,
            progress_color="#FACC15", command=self.on_bat_dim_toggle
        ).pack(side="left")

    def _add_app_rule(self):
        exe = self.rule_exe_entry.get().strip().lower()
        if not exe:
            return
        if not exe.endswith(".exe"):
            exe += ".exe"
        sel = self.rule_preset_menu.get()
        pid = sel.split("(")[-1].rstrip(")") if "(" in sel else "music_sync"
        with self.engine._lock:
            self.engine.app_profiles[exe] = pid
        self.cfg["app_profiles"] = dict(self.engine.app_profiles)
        save_config(self.cfg)
        self.rule_exe_entry.delete(0, "end")
        self._refresh_app_rules_list()

    def _remove_app_rule(self, exe: str):
        with self.engine._lock:
            self.engine.app_profiles.pop(exe, None)
        self.cfg["app_profiles"] = dict(self.engine.app_profiles)
        save_config(self.cfg)
        self._refresh_app_rules_list()

    def _refresh_app_rules_list(self):
        for w in self.rules_list_frame.winfo_children():
            w.destroy()
        if not self.engine.app_profiles:
            ctk.CTkLabel(
                self.rules_list_frame,
                text="No app rules yet — try adding chrome.exe -> 5-Instrument Music AI or your favorite game -> Screen Ambilight Sync!",
                font=("Segoe UI", 10), text_color="#64748B"
            ).pack(anchor="w")
            return
        for exe, pid in list(self.engine.app_profiles.items()):
            pname = PRESET_BY_ID.get(pid, {"name": pid})["name"]
            chip = ctk.CTkFrame(self.rules_list_frame, fg_color="#141E26", corner_radius=7, border_width=1, border_color="#263847")
            chip.pack(side="left", padx=(0, 6), pady=2)
            ctk.CTkLabel(chip, text=f"{exe}  →  {pname}", font=("Consolas", 10, "bold"), text_color="#E2E8F0").pack(side="left", padx=(8, 4), pady=3)
            ctk.CTkButton(
                chip, text="✕", width=20, height=20, corner_radius=5, fg_color="transparent", hover_color="#991B1B",
                command=lambda e=exe: self._remove_app_rule(e)
            ).pack(side="left", padx=(0, 4))

    # ------------------------------------------------------------------
    # PAGE 5: REACTIVE TYPING, GLOBAL SHORTCUTS & BLUETOOTH REPAIR
    # ------------------------------------------------------------------
    def _build_settings_page(self, parent):
        wrap = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        wrap.pack(fill="both", expand=True, padx=10, pady=10)

        # Reactive Typing Card
        t_card = ctk.CTkFrame(wrap, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_DIM)
        t_card.pack(fill="x", pady=(0, 10))
        t_head = ctk.CTkFrame(t_card, fg_color="transparent")
        t_head.pack(fill="x", padx=14, pady=(10, 4))
        ctk.CTkLabel(t_head, text="REACTIVE KEY TYPING ENGINE (3 STYLES)", font=("Consolas", 12, "bold"), text_color=ACCENT_CYAN).pack(side="left")
        ctk.CTkButton(
            t_head, text="Activate Reactive Typing", height=26, corner_radius=8, font=("Segoe UI", 11, "bold"),
            fg_color="#0E7490", hover_color="#0891B2", command=lambda: self.select_preset("reactive_typing")
        ).pack(side="right")

        ctk.CTkLabel(
            t_card,
            text="Maps every physical key you press to its exact Alienware 17 R3 keyboard zone (Macro / Left / Mid / Right / Numpad).",
            font=("Segoe UI", 11), text_color="#94A3B8", wraplength=720, justify="left"
        ).pack(anchor="w", padx=14, pady=(0, 8))

        t_row1 = ctk.CTkFrame(t_card, fg_color="transparent")
        t_row1.pack(fill="x", padx=14, pady=(0, 8))
        ctk.CTkLabel(t_row1, text="Typing Effect Style:", font=("Segoe UI", 11, "bold"), text_color="#CBD5E1").pack(side="left", padx=(0, 8))
        t_map = {lbl: key for key, lbl in TYPING_STYLES}
        inv_t = {key: lbl for key, lbl in TYPING_STYLES}
        self._tstyle_by_lbl = t_map
        tm = ctk.CTkOptionMenu(
            t_row1, values=list(t_map.keys()), width=220, height=28, fg_color="#141E26", button_color="#0E7490",
            command=self.on_typing_style_change
        )
        tm.set(inv_t.get(self.engine.typing_style, "Zone Ripple Shockwave"))
        tm.pack(side="left")

        t_cols = ctk.CTkFrame(t_card, fg_color="transparent")
        t_cols.pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkLabel(t_cols, text="Flash Color:", font=("Segoe UI", 11), text_color="#CBD5E1").pack(side="left", padx=(0, 8))
        for hx in ["#00FFA3", "#00E5FF", "#FF007F", "#FACC15", "#FFFFFF", "#3B82F6"]:
            ctk.CTkButton(
                t_cols, text="", width=30, height=22, corner_radius=5, fg_color=hx, hover_color=hx,
                command=lambda h=hx: self.set_typing_ripple(h)
            ).pack(side="left", padx=3)

        ctk.CTkLabel(t_cols, text="   Idle Rest Color:", font=("Segoe UI", 11), text_color="#CBD5E1").pack(side="left", padx=(12, 8))
        for hx in ["#000000", "#08231E", "#0B192C", "#1E0B2C", "#240A0E"]:
            ctk.CTkButton(
                t_cols, text="", width=30, height=22, corner_radius=5, fg_color=hx, hover_color=hx,
                border_width=1, border_color="#334155",
                command=lambda h=hx: self.set_typing_base(h)
            ).pack(side="left", padx=3)

        # Hotkeys Card
        h_card = ctk.CTkFrame(wrap, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_DIM)
        h_card.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(h_card, text="GLOBAL GAMING HOTKEYS & ON-SCREEN HUD", font=("Consolas", 12, "bold"), text_color="#F1F5F9").pack(anchor="w", padx=14, pady=(10, 4))
        ctk.CTkLabel(
            h_card,
            text="• Cycle Next Preset: Configurable below (Default Ctrl + F12)\n• Toggle All Lights ON/OFF Instantly: Ctrl + Shift + F12\n• Jump Directly to 5-Instrument Music AI: Ctrl + Alt + M",
            font=("Segoe UI", 11), text_color="#94A3B8", justify="left"
        ).pack(anchor="w", padx=14, pady=(0, 8))

        hk_row = ctk.CTkFrame(h_card, fg_color="transparent")
        hk_row.pack(fill="x", padx=14, pady=(0, 12))
        hk_map = {
            "Ctrl + F12 (Recommended)": "ctrl_f12",
            "Alt + F12": "alt_f12",
            "F12 (Single Key)": "f12",
            "Ctrl + Shift + Space": "ctrl_shift_space",
        }
        self._hk_key_by_label = hk_map
        self._hk_label_by_key = {v: k for k, v in hk_map.items()}
        hk_menu = ctk.CTkOptionMenu(
            hk_row, values=list(hk_map.keys()), width=220, fg_color="#141E26", button_color="#059669", command=self.on_hotkey_change
        )
        hk_menu.set(self._hk_label_by_key.get(self.input_hook.hotkey_mode, "Ctrl + F12 (Recommended)"))
        hk_menu.pack(side="left")
        self.toast_var = ctk.BooleanVar(value=bool(self.cfg.get("show_hud_toast", True)))
        ctk.CTkSwitch(
            hk_row, text="Show On-Screen HUD Toast", variable=self.toast_var,
            font=("Segoe UI", 11), progress_color=ACCENT_EMERALD, command=self.on_toast_toggle
        ).pack(side="left", padx=18)

        # Bluetooth Audio Repair Card
        b_card = ctk.CTkFrame(wrap, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_DIM)
        b_card.pack(fill="x", pady=(0, 6))
        b_head = ctk.CTkFrame(b_card, fg_color="transparent")
        b_head.pack(fill="x", padx=14, pady=(10, 4))
        ctk.CTkLabel(b_head, text="BLUETOOTH SPEAKER AUDIO REPAIR (ECHO DOT-6TN)", font=("Consolas", 12, "bold"), text_color="#FACC15").pack(side="left")
        ctk.CTkButton(
            b_head, text="Run 1-Click Audio Fix (Admin)", height=26, corner_radius=8, font=("Segoe UI", 11, "bold"),
            fg_color="#D97706", hover_color="#F59E0B", command=self.run_bluetooth_fix
        ).pack(side="right")
        ctk.CTkLabel(
            b_card,
            text="Keeps Qualcomm QCA61x4 + Echo Dot-6TN running cleanly on native Windows 11 A2DP with automatic audio output & WASAPI Music Sync switching.",
            font=("Segoe UI", 11), text_color="#94A3B8", wraplength=720, justify="left"
        ).pack(anchor="w", padx=14, pady=(0, 12))


    # ------------------------------------------------------------------
    # PRO EQ + DESKTOP WALLPAPER WIDGET
    # ------------------------------------------------------------------
    def _wall_state(self):
        cols = self.engine.current_colors
        zl = self.engine.zones
        st = self.engine.audio.get_synced_snapshot(advance=False)
        return {
            "colors": {z["label"]: c for z, c in zip(zl, cols)},
            "bars": list(st.get("bars_16", self.engine.audio.bars_16)),
            "bass": float(st.get("kick", self.engine.audio.kick)),
            "stems": st,
        }

    def _set_wallpaper_widget_on(self):
        try:
            self.wall.start()
        except Exception:
            pass

    def on_wallpaper_toggle(self):
        on = bool(self.wall_var.get())
        if on:
            self._set_wallpaper_widget_on()
        else:
            self.wall.stop()
        self.cfg["wallpaper_enabled"] = on
        save_config(self.cfg)

    def _build_eq_page(self, parent):
        wrap = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        wrap.pack(fill="both", expand=True, padx=10, pady=10)

        ctk.CTkLabel(wrap, text="DESKTOP WALLPAPER WIDGET", font=("Consolas", 11, "bold"), text_color="#F43F5E").pack(anchor="w", pady=(2, 4))
        wc = ctk.CTkFrame(wrap, fg_color=BG_CARD, corner_radius=10, border_width=1, border_color=BORDER_DIM)
        wc.pack(fill="x", pady=(0, 12))
        self.wall_var = ctk.BooleanVar(value=bool(self.cfg.get("wallpaper_enabled")))
        ctk.CTkSwitch(wc, text="Live 60 FPS DJ Club Stage & Alienware 17 R3 Desktop Wallpaper (spinning decks, bass speakers, lasers & DJ playlist)",
                      variable=self.wall_var, progress_color="#E11D48", command=self.on_wallpaper_toggle).pack(anchor="w", padx=14, pady=12)

        ctk.CTkLabel(wrap, text="PRO EQUALIZER (SYSTEM-WIDE VIA EQUALIZER APO · WORKS ON BLUETOOTH SPEAKERS)", font=("Consolas", 11, "bold"), text_color="#F43F5E").pack(anchor="w", pady=(2, 4))
        ec = ctk.CTkFrame(wrap, fg_color=BG_CARD, corner_radius=10, border_width=1, border_color=BORDER_DIM)
        ec.pack(fill="x")
        avail = eq_apo.available()
        self.eq_status = ctk.CTkLabel(ec, text="Equalizer APO detected" if avail else "Equalizer APO not installed (needed for system-wide EQ)",
                                      font=("Segoe UI", 11, "bold"), text_color=ACCENT_EMERALD if avail else "#F87171")
        self.eq_status.pack(anchor="w", padx=14, pady=(10, 2))

        top = ctk.CTkFrame(ec, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=4)
        self.eq_on_var = ctk.BooleanVar(value=bool(self.cfg.get("eq_enabled")))
        ctk.CTkSwitch(top, text="EQ ON", variable=self.eq_on_var, progress_color="#E11D48", command=self._eq_apply).pack(side="left")
        self.eq_preset_menu = ctk.CTkOptionMenu(top, values=list(eq_apo.PRESETS.keys()), width=230, command=self._eq_pick_preset)
        self.eq_preset_menu.set(self.cfg.get("eq_preset", "Disco Club Blast"))
        self.eq_preset_menu.pack(side="right")

        self.eq_pre_lbl = ctk.CTkLabel(ec, text="", font=("Segoe UI", 11, "bold"), text_color="#CBD5E1")
        self.eq_pre_lbl.pack(anchor="w", padx=14)
        self.eq_pre = ctk.CTkSlider(ec, from_=-15, to=3, number_of_steps=36, progress_color="#E11D48", button_color="#E11D48", command=self._eq_changed)
        self.eq_pre.pack(fill="x", padx=14, pady=(0, 6))

        bands = ctk.CTkFrame(ec, fg_color="transparent")
        bands.pack(fill="x", padx=10, pady=(4, 12))
        self.eq_sliders = []
        self.eq_val_lbls = []
        for i, f in enumerate(eq_apo.BANDS):
            col = ctk.CTkFrame(bands, fg_color="transparent")
            col.pack(side="left", expand=True, fill="y")
            v = ctk.CTkLabel(col, text="0", font=("Consolas", 10, "bold"), text_color="#FACC15")
            v.pack()
            s = ctk.CTkSlider(col, from_=-12, to=12, number_of_steps=48, orientation="vertical", height=150,
                              progress_color="#E11D48", button_color="#F43F5E", command=lambda val, i=i: self._eq_changed(None))
            s.pack(pady=3)
            ctk.CTkLabel(col, text=f"{f}" if f < 1000 else f"{f // 1000}k", font=("Consolas", 9), text_color="#94A3B8").pack()
            self.eq_sliders.append(s)
            self.eq_val_lbls.append(v)
        self._eq_load(self.cfg.get("eq_preamp", -6.0), self.cfg.get("eq_gains", [0] * 10))
        self._eq_job = None

    def _eq_load(self, pre, gains):
        self.eq_pre.set(pre)
        for s, g in zip(self.eq_sliders, gains):
            s.set(g)
        self._eq_labels()

    def _eq_labels(self):
        self.eq_pre_lbl.configure(text=f"Pre-gain (anti-clipping): {self.eq_pre.get():+.1f} dB")
        for s, l in zip(self.eq_sliders, self.eq_val_lbls):
            l.configure(text=f"{s.get():+.0f}")

    def _eq_pick_preset(self, name):
        pre, g = eq_apo.PRESETS[name]
        self._eq_load(pre, g)
        self.cfg["eq_preset"] = name
        self._eq_apply()

    def _eq_changed(self, _):
        self._eq_labels()
        if getattr(self, "_eq_job", None):
            self.after_cancel(self._eq_job)
        self._eq_job = self.after(250, self._eq_apply)

    def _eq_apply(self):
        pre = round(float(self.eq_pre.get()), 1)
        gains = [round(float(s.get()), 1) for s in self.eq_sliders]
        on = bool(self.eq_on_var.get())
        self.cfg.update({"eq_enabled": on, "eq_preamp": pre, "eq_gains": gains})
        save_config(self.cfg)
        ok, msg = eq_apo.apply(pre, gains, on)
        self.eq_status.configure(text=("EQ active" if on else "EQ bypassed") + " · Equalizer APO" if ok else f"EQ error: {msg}",
                                 text_color=ACCENT_EMERALD if ok else "#F87171")

    # ------------------------------------------------------------------
    # HANDLERS
    # ------------------------------------------------------------------
    def select_preset(self, preset_id: str, show_toast: bool = False):
        if preset_id not in PRESET_BY_ID:
            return
        with self.engine._lock:
            self.engine.preset_id = preset_id
            self.engine.lights_on = True
            if preset_id == "music_sync":
                self.engine.motion_override = "default"
                self.engine.audio.enabled = True
                self.engine.renderer._seen_kn = None
        self._sync_typing_hook_state()
        self.cfg["preset_id"] = preset_id
        self.cfg["lights_on"] = True
        save_config(self.cfg)
        self._update_power_btn()
        self._highlight_active_card()
        if show_toast and self.toast_var.get():
            p = PRESET_BY_ID.get(preset_id, PRESETS[0])
            self._show_hud_toast(f"ZETICUZ RGB: {p['name']}")

    def select_music_style(self, style_key: str):
        with self.engine._lock:
            self.engine.music_style = style_key
            self.engine.preset_id = "music_sync"
            self.engine.motion_override = "default"
            self.engine.lights_on = True
            self.engine.audio.enabled = True
            self.engine.renderer._seen_kn = None
        self._sync_typing_hook_state()
        self.cfg["music_style"] = style_key
        self.cfg["preset_id"] = "music_sync"
        self.cfg["motion_override"] = "default"
        self.cfg["lights_on"] = True
        save_config(self.cfg)
        self._update_power_btn()
        self._highlight_active_card()
        self._highlight_music_style_card()

    def _highlight_music_style_card(self):
        active = self.engine.music_style
        for k, card in self.music_style_cards.items():
            if k == active:
                card.configure(border_color=ACCENT_EMERALD, fg_color="#0E1E1B")
            else:
                card.configure(border_color=BORDER_DIM, fg_color=BG_CARD)

    def cycle_next_preset(self):
        ids = [p["id"] for p in PRESETS]
        try:
            idx = ids.index(self.engine.preset_id)
        except ValueError:
            idx = -1
        next_id = ids[(idx + 1) % len(ids)]
        self.select_preset(next_id, show_toast=True)

    def _highlight_active_card(self):
        active = self.engine.preset_id
        for pid, card in self.card_frames.items():
            if pid == active:
                card.configure(border_color=ACCENT_EMERALD, fg_color="#0E1E1B")
            else:
                card.configure(border_color=BORDER_DIM, fg_color=BG_CARD)
        p = PRESET_BY_ID.get(active, PRESETS[0])
        mov_lbl = self._motion_label_by_key.get(self.engine.motion_override, "")
        suffix = f" ({mov_lbl})" if self.engine.motion_override != "default" else ""
        self.active_theme_lbl.configure(
            text=f"ACTIVE: {p['name'].upper()}{suffix}" if self.engine.lights_on else "LIGHTS OFF"
        )
        self.sidebar_preset_lbl.configure(text=p["name"] if self.engine.lights_on else "Lights Off")

    def on_motion_change(self, label: str):
        key = self._motion_key_by_label.get(label, "default")
        with self.engine._lock:
            self.engine.motion_override = key
        self._sync_typing_hook_state()
        self.cfg["motion_override"] = key
        save_config(self.cfg)
        self._highlight_active_card()

    def on_reverse_toggle(self):
        val = bool(self.reverse_var.get())
        with self.engine._lock:
            self.engine.reverse = val
        self.cfg["reverse"] = val
        save_config(self.cfg)

    def on_speed_change(self, val: float):
        val = round(float(val), 1)
        with self.engine._lock:
            self.engine.speed = val
        self.speed_lbl.configure(text=f"Speed: {val:.1f}x")
        self.cfg["speed"] = val
        save_config(self.cfg)

    def on_brightness_change(self, val: float):
        val = round(float(val), 2)
        with self.engine._lock:
            self.engine.brightness = val
        self.bri_lbl.configure(text=f"Brightness: {int(val*100)}%")
        self.cfg["brightness"] = val
        save_config(self.cfg)

    def on_spread_change(self, val: float):
        val = round(float(val), 1)
        with self.engine._lock:
            self.engine.spread = val
        self.spread_lbl.configure(text=f"Wave Scale: {val:.1f}x")
        self.cfg["spread"] = val
        save_config(self.cfg)

    def on_contrast_change(self, val: float):
        val = round(float(val), 2)
        with self.engine._lock:
            self.engine.contrast_gamma = val
        self.contrast_lbl.configure(text=f"Dark Contrast: {val:.1f}x")
        self.cfg["contrast_gamma"] = val
        save_config(self.cfg)

    def on_ambi_sat_change(self, val: float):
        val = round(float(val), 2)
        self.engine.ambilight.saturation = val
        self.ambi_sat_lbl.configure(text=f"Color Saturation Boost: {val:.2f}x")
        self.cfg["ambilight_saturation"] = val
        save_config(self.cfg)

    def on_autoprof_toggle(self):
        val = bool(self.autoprof_var.get())
        with self.engine._lock:
            self.engine.auto_profiles_enabled = val
        self.cfg["auto_profiles_enabled"] = val
        save_config(self.cfg)

    def on_idle_change(self, lbl: str):
        mins = self._idle_min_by_lbl.get(lbl, 0)
        with self.engine._lock:
            self.engine.idle_dim_minutes = mins
        self.cfg["idle_dim_minutes"] = mins
        save_config(self.cfg)

    def on_bat_dim_toggle(self):
        val = bool(self.bat_dim_var.get())
        with self.engine._lock:
            self.engine.battery_saver_dim = val
        self.cfg["battery_saver_dim"] = val
        save_config(self.cfg)

    def on_typing_style_change(self, lbl: str):
        key = self._tstyle_by_lbl.get(lbl, "ripple")
        with self.engine._lock:
            self.engine.typing_style = key
        self.cfg["typing_style"] = key
        save_config(self.cfg)

    def run_instrument_demo(self):
        if self.engine.preset_id != "music_sync":
            self.select_music_style("cinematic_lava")
        self.engine.audio.play_demo_beat()

    def _refresh_sync_label(self):
        a = self.engine.audio
        tag = "auto" if a.sync_is_default else "saved"
        self.sync_lbl.configure(text=f"Light<>Sound Delay: {a.sync_delay_ms} ms ({tag}) · {a.active_device_name[:18]}")

    def on_sync_change(self, val: float):
        a = self.engine.audio
        ms = int(round(float(val) / 5.0) * 5)
        a.sync_delay_ms = ms
        a.sync_is_default = False
        a.device_offsets[a.active_device_name] = ms
        self.cfg["sync_offsets"] = dict(a.device_offsets)
        save_config(self.cfg)
        self._refresh_sync_label()

    def reset_sync_auto(self):
        a = self.engine.audio
        a.device_offsets.pop(a.active_device_name, None)
        a.apply_device_sync(a.active_device_name)
        self.sync_slider.set(a.sync_delay_ms)
        self.cfg["sync_offsets"] = dict(a.device_offsets)
        save_config(self.cfg)
        self._refresh_sync_label()

    def on_sensitivity_change(self, val: float):
        val = round(float(val), 1)
        self.engine.audio.sensitivity = val
        self.sens_lbl.configure(text=f"Onset Sensitivity: {val:.1f}x")
        self.cfg["audio_sensitivity"] = val
        save_config(self.cfg)

    def set_typing_ripple(self, hx: str):
        rgb = hex_to_rgb(hx)
        with self.engine._lock:
            self.engine.typing_ripple = rgb
        self.cfg["typing_ripple"] = list(rgb)
        save_config(self.cfg)

    def set_typing_base(self, hx: str):
        rgb = hex_to_rgb(hx)
        with self.engine._lock:
            self.engine.typing_base = rgb
        self.cfg["typing_base"] = list(rgb)
        save_config(self.cfg)

    def on_hotkey_change(self, label: str):
        mode = self._hk_key_by_label.get(label, "ctrl_f12")
        self.input_hook.hotkey_mode = mode
        self.cfg["hotkey_mode"] = mode
        save_config(self.cfg)

    def on_toast_toggle(self):
        self.cfg["show_hud_toast"] = bool(self.toast_var.get())
        save_config(self.cfg)

    def run_bluetooth_fix(self):
        bat = r"D:\Fix_Bluetooth_Audio.bat"
        if os.path.exists(bat):
            subprocess.Popen(["cmd.exe", "/c", "start", "", bat], shell=False)

    def toggle_lights(self, show_toast: bool = False):
        with self.engine._lock:
            self.engine.lights_on = not self.engine.lights_on
        self.cfg["lights_on"] = self.engine.lights_on
        save_config(self.cfg)
        self._update_power_btn()
        self._highlight_active_card()
        if show_toast and self.toast_var.get():
            self._show_hud_toast("SPECTRE RGB: LIGHTS ON" if self.engine.lights_on else "SPECTRE RGB: LIGHTS OFF")

    def _update_power_btn(self):
        if self.engine.lights_on:
            self.power_btn.configure(text="LIGHTS: ON", fg_color="#059669", hover_color="#10B981")
        else:
            self.power_btn.configure(text="LIGHTS: OFF", fg_color="#27272A", hover_color="#3F3F46")

    def select_zone_for_edit(self, label: str):
        self.selected_zone_label = label
        self._refresh_zone_editor_panel()

    def _refresh_zone_editor_panel(self):
        lbl = self.selected_zone_label
        z_name = next((z["name"] for z in self.engine.zones if z["label"] == lbl), lbl)
        self.zone_title_lbl.configure(text=f"Zone: {z_name}")
        ov = self.engine.zone_overrides.get(lbl)
        if ov:
            self.zone_mode_lbl.configure(text="Mode: Custom Locked Color", text_color=ACCENT_EMERALD)
            r, g, b = ov
        else:
            self.zone_mode_lbl.configure(text="Mode: Following Global Effect", text_color="#94A3B8")
            idx = next((i for i, z in enumerate(self.engine.zones) if z["label"] == lbl), 0)
            r, g, b = self.engine.current_colors[idx] if idx < len(self.engine.current_colors) else (0, 255, 163)
        self.r_slider.set(r)
        self.g_slider.set(g)
        self.b_slider.set(b)
        self.zone_preview_box.configure(fg_color=rgb_to_hex((r, g, b)))
        for zl, btn in self.zone_btn_map.items():
            if zl == lbl:
                btn.configure(fg_color="#059669")
            elif zl in self.engine.zone_overrides:
                btn.configure(fg_color="#0E3B2B")
            else:
                btn.configure(fg_color="#141E26")

    def _on_rgb_slider_drag(self):
        rgb = [int(self.r_slider.get()), int(self.g_slider.get()), int(self.b_slider.get())]
        self.zone_preview_box.configure(fg_color=rgb_to_hex(rgb))
        with self.engine._lock:
            self.engine.zone_overrides[self.selected_zone_label] = rgb
        self.cfg["zone_overrides"] = dict(self.engine.zone_overrides)
        save_config(self.cfg)
        self.zone_mode_lbl.configure(text="Mode: Custom Locked Color", text_color=ACCENT_EMERALD)

    def _apply_swatch_to_selected_zone(self, hx: str):
        r, g, b = hex_to_rgb(hx)
        self.r_slider.set(r)
        self.g_slider.set(g)
        self.b_slider.set(b)
        self._on_rgb_slider_drag()
        self._refresh_zone_editor_panel()

    def _lock_current_rgb_to_zone(self):
        self._on_rgb_slider_drag()
        self._refresh_zone_editor_panel()

    def _apply_rgb_to_group(self, labels: list[str]):
        rgb = [int(self.r_slider.get()), int(self.g_slider.get()), int(self.b_slider.get())]
        with self.engine._lock:
            for lbl in labels:
                self.engine.zone_overrides[lbl] = list(rgb)
        self.cfg["zone_overrides"] = dict(self.engine.zone_overrides)
        save_config(self.cfg)
        self._refresh_zone_editor_panel()

    def _clear_selected_zone_override(self):
        with self.engine._lock:
            self.engine.zone_overrides.pop(self.selected_zone_label, None)
        self.cfg["zone_overrides"] = dict(self.engine.zone_overrides)
        save_config(self.cfg)
        self._refresh_zone_editor_panel()

    def _reset_all_zone_overrides(self):
        with self.engine._lock:
            self.engine.zone_overrides.clear()
        self.cfg["zone_overrides"] = {}
        save_config(self.cfg)
        self._refresh_zone_editor_panel()

    def _show_hud_toast(self, text: str):
        try:
            if self._toast_win and self._toast_win.winfo_exists():
                self._toast_win.destroy()
            tw = ctk.CTkToplevel(self)
            tw.overrideredirect(True)
            tw.attributes("-topmost", True)
            tw.configure(fg_color=BG_ROOT)
            sw = self.winfo_screenwidth()
            tw.geometry(f"350x48+{(sw - 350)//2}+34")
            box = ctk.CTkFrame(tw, fg_color=BG_PANEL, corner_radius=12, border_width=2, border_color=ACCENT_EMERALD)
            box.pack(fill="both", expand=True)
            ctk.CTkLabel(box, text=text, font=("Consolas", 13, "bold"), text_color=ACCENT_EMERALD).pack(expand=True)
            self._toast_win = tw
            self.after(1600, lambda: tw.destroy() if tw.winfo_exists() else None)
        except Exception:
            pass

    def _tick_ui(self):
        if self.winfo_viewable():
            cols = self.engine.current_colors
            for idx, sw in enumerate(self.zone_swatches):
                if idx < len(cols):
                    sw.configure(fg_color=rgb_to_hex(cols[idx]))

            telem = self.engine.telemetry.get_snapshot()
            self.sys_mini_lbl.configure(text=f"CPU: {telem['cpu']:.0f}%  ·  RAM: {telem['ram']:.0f}%")
            if self.engine.connected:
                self.hid_fps_lbl.configure(text=f"● HID: ONLINE · {max(1, int(round(self.engine.fps)))} FPS")

            if self.active_page == "studio":
                self.laptop_canvas.update_colors(
                    self.engine.zones, cols, self.selected_zone_label, self.engine.zone_overrides
                )
            elif self.active_page == "visualizer":
                stems = self.engine.audio.get_synced_snapshot(advance=False)
                sig = (self.engine.audio.active_device_name, self.engine.audio.sync_delay_ms)
                if sig != self._sync_sig:
                    self._sync_sig = sig
                    self.sync_slider.set(sig[1])
                    self._refresh_sync_label()
                self.spectre_canvas.update_bars(
                    stems["bars_16"],
                    stems["beat"],
                    self.engine.audio.active_device_name,
                    stems=stems,
                    flow_name=self.engine.renderer.active_flow_name,
                )
                self.mini_stage_canvas.update_stage(self.engine.zones, cols)
            elif self.active_page == "ambilight":
                for idx, bar in enumerate(self.ambi_swatches):
                    src = self.engine.ambilight.colors if self.engine.ambilight.enabled else cols
                    if idx < len(src):
                        bar.configure(fg_color=rgb_to_hex(src[idx]))
                self.cpu_bar_lbl.configure(text=f"CPU Load: {telem['cpu']:.1f}%")
                self.cpu_prog.set(min(1.0, telem["cpu"] / 100.0))
                pwr_txt = "AC Plugged In" if telem["ac"] else f"On Battery ({telem['battery']}%)"
                self.ram_bar_lbl.configure(text=f"RAM Usage: {telem['ram']:.0f}%  ·  Power: {pwr_txt}")
                self.ram_prog.set(min(1.0, telem["ram"] / 100.0))

        self.after(36, self._tick_ui)

    def _setup_tray(self):
        def make_cb(pid):
            return lambda icon, item: self.after(0, lambda: self.select_preset(pid))

        menu = pystray.Menu(
            pystray.MenuItem("Open SPECTRE // AlienRGB PRO v5", lambda icon, item: self.after(0, self.show_window), default=True),
            pystray.MenuItem("Next Preset (Ctrl+F12)", lambda icon, item: self.after(0, self.cycle_next_preset)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("5-Instrument Music AI", make_cb("music_sync")),
            pystray.MenuItem("Screen Ambilight Sync", make_cb("screen_ambilight")),
            pystray.MenuItem("CPU & RAM Thermal Gauge", make_cb("sys_telemetry")),
            pystray.MenuItem("Chroma Comet Chase", make_cb("chroma_comet")),
            pystray.MenuItem("Supernova Implosion", make_cb("supernova")),
            pystray.MenuItem("DNA Double Helix", make_cb("dna_helix")),
            pystray.MenuItem("Inferno Molten Lava", make_cb("inferno")),
            pystray.MenuItem("Cyberpunk 2077 Glitch", make_cb("cyberpunk")),
            pystray.MenuItem("Reactive Key Typing", make_cb("reactive_typing")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Toggle Lights On/Off", lambda icon, item: self.after(0, self.toggle_lights)),
            pystray.MenuItem("Quit", lambda icon, item: self.after(0, self.quit_app)),
        )
        self.tray_icon = pystray.Icon("AlienRGBStudio", make_tray_icon_image(), "SPECTRE // AlienRGB PRO v5.0", menu)
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def hide_to_tray(self):
        self.withdraw()

    def show_window(self):
        self.deiconify()
        self.lift()
        self.focus_force()

    def _start_ipc_server(self):
        def serve():
            try:
                srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                srv.bind(("127.0.0.1", IPC_PORT))
                srv.listen(5)
                while True:
                    conn, _ = srv.accept()
                    conn.close()
                    self.after(0, self.show_window)
            except Exception:
                pass
        threading.Thread(target=serve, daemon=True).start()

    def quit_app(self):
        try:
            self.wall.stop()
        except Exception:
            pass
        self.input_hook.stop()
        self.engine.stop()
        try:
            if self.tray_icon:
                self.tray_icon.stop()
        except Exception:
            pass
        os._exit(0)


def check_existing_instance() -> bool:
    try:
        s = socket.create_connection(("127.0.0.1", IPC_PORT), timeout=0.3)
        s.close()
        return True
    except Exception:
        return False


if __name__ == "__main__":
    start_min = "--minimized" in sys.argv
    if check_existing_instance():
        sys.exit(0)
    app = AlienRGBSpectreApp(start_minimized=start_min)
    app.mainloop()
