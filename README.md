<div align="center">

<img src="assets/ze_logo.png" width="120" alt="ZETICUZ logo"/>

# ZETICUZ AI RGB SYNC

**AI beat-synced RGB lighting + live 3D simulator + Pro EQ — hand-built for the Alienware 17 R3**

![version](https://img.shields.io/badge/version-1.2.1-e11d48) ![platform](https://img.shields.io/badge/Windows-10%2F11-0b0f13) ![license](https://img.shields.io/badge/license-MIT-green)

</div>

## 🖥️ Built for this exact machine

This app was **manually engineered for my own laptop**, so I can reinstall it after a Windows format and have everything work again:

| | |
|---|---|
| **Laptop** | **Alienware 17 R3** |
| **Lighting controller** | AlienFX APIv2, USB HID `VID_187C & PID_0528` |
| **Zones driven (11)** | L-Strip · Macro · KB Left · KB Mid · Touchpad · **Alienhead Power Button** · Logo · Lid · KB Right · Numpad · R-Strip |
| **Bluetooth audio** | Qualcomm Atheros QCA61x4 → Echo Dot-6TN (A2DP) |

The app talks to the lighting controller **directly over USB HID** — no Alienware Command Center, no admin rights, no `LightFX.dll` needed.

## ✨ Features

- **AI Music Sync** — 5-instrument SuperFlux analysis (kick / bass / vocal / snare / hi-hat), BPM tracking, VERSE / GROOVE / DROP detection, latency-compensated for Bluetooth speakers (adjustable *Light↔Sound Delay* slider, saved per speaker).
- **12 music styles** incl. **Stereo Jump Dancer** (true left/right ping-pong — only the side the sound is on lights up) and **Drone Show** (light formations that fly into place on every beat), plus Cinematic Lava, Bass Drop Explosion (touchpad = main bass), Beat Dancer, Spectre Pulse…
- **36 presets, 31 motion shaders**, reactive typing, screen ambilight, CPU/RAM heat gauge, per-app profiles.
- **Realistic 3D laptop simulator** with your ZETICUZ logo on the screen — in the app **and** as a **live desktop wallpaper widget**.
- **Pro Equalizer** (system-wide via Equalizer APO): Disco Club Blast, Bass Drop Pro, Bluetooth Speaker Boost… 10-band + anti-clipping pre-gain.
- **Remembers your last preset/style/EQ after restart** (settings live in `%APPDATA%\ZETICUZ AI RGB SYNC\config.json`).

## 🔁 Reinstall after formatting Windows

1. Download **`ZETICUZ-AI-RGB-SYNC-Setup-v1.2.1.exe`** from the [Releases](../../releases) page and run it.
   Default path: `C:\Program Files\ZETICUZ AI RGB SYNC` · a **Desktop launcher** is created automatically · optional start-with-Windows.
2. *(Pro EQ only)* install [Equalizer APO](https://sourceforge.net/projects/equalizerapo/), then select your speaker in its *Configurator*.
3. *(Bluetooth speaker has no sound?)* run `tools\Fix_Bluetooth_Audio.bat` once as admin.
4. *(Optional)* uninstall **Alienware Command Center** — it is no longer needed (`tools\Remove_AlienwareCommandCenter.ps1`, run as admin).
5. Open the app → Settings → pick your last preset. Done.

## 🛠️ Build from source

```powershell
py -m venv .venv ; .venv\Scripts\pip install customtkinter pystray pillow numpy pyaudiowpatch pyinstaller
.venv\Scripts\pyinstaller --noconfirm --onefile --windowed --name ZETICUZ-AI-RGB-SYNC --icon icon.ico ^
  --add-data "assets;assets" --add-data "icon.ico;." --collect-all customtkinter ^
  --hidden-import pystray._win32 --hidden-import pyaudiowpatch --hidden-import tkinter.colorchooser app.py
# installer (Inno Setup 6)
iscc installer.iss
```

## 📁 Project Structure

```
app.py               UI, tray, presets, Pro EQ page, wallpaper toggle
hid_engine.py        AlienFX USB-HID driver + audio DSP (beat/instrument analysis)
effects.py           36 presets, 31 shaders, music-sync choreography
sim3d.py             realistic 3D laptop simulator renderer
wallpaper_widget.py  desktop wallpaper (behind icons) host
eq_apo.py            Equalizer APO presets/writer
installer.iss        Inno Setup installer script
assets/              ZETICUZ logo assets
tools/               Bluetooth audio fix, Command Center removal
```

## 👨‍💻 Developer & Attribution

**SITE DEVELOPED BY: Sam Pangilinan · © 2026**
Portfolio: https://www.zeticuz.xyz/ · GitHub: [@ZETIC7Z](https://github.com/ZETIC7Z)

## ⭐ Star History

[![Star History Chart](https://api.star-history.com/svg?repos=ZETIC7Z/ZETICUZ-AI-RGB-SYNC&type=Date)](https://star-history.com/#ZETIC7Z/ZETICUZ-AI-RGB-SYNC&Date)
