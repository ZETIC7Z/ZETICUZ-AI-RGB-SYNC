"""Pro audio EQ for ZETICUZ AI RGB SYNC via Equalizer APO (system-wide, all apps + Bluetooth output)."""
import os

APO_DIR = r"C:\Program Files\EqualizerAPO\config"
CFG = os.path.join(APO_DIR, "config.txt")
OUT = os.path.join(APO_DIR, "ZeticuzEQ.txt")
INCLUDE = "Include: ZeticuzEQ.txt"

BANDS = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]

# name -> (preamp dB, 10 band gains dB)
PRESETS = {
    "Flat (Off)":              (0.0,  [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
    "Disco Club Blast":        (-6.0, [6, 6, 4, 1, -1, 0, 2, 4, 5, 3]),
    "Bass Drop Pro":           (-7.0, [8, 7, 5, 2, 0, -1, 0, 1, 2, 1]),
    "Bluetooth Speaker Boost": (-5.0, [5, 4, 3, 1, 0, 1, 3, 4, 3, 2]),
    "Loud & Clear (Vocal)":    (-5.0, [2, 2, 1, 0, 1, 3, 4, 3, 2, 1]),
    "Loudness Night":          (-5.0, [5, 4, 2, 0, 0, 0, 1, 3, 4, 3]),
    "Treble Sparkle":          (-4.0, [0, 0, 0, 0, 0, 1, 3, 5, 6, 5]),
}


def available() -> bool:
    return os.path.isdir(APO_DIR)


def _can_write() -> bool:
    try:
        p = os.path.join(APO_DIR, "_zt.tmp")
        open(p, "w").write("x")
        os.remove(p)
        return True
    except Exception:
        return False


def apply(preamp: float, gains: list, enabled: bool = True) -> tuple[bool, str]:
    if not available():
        return False, "Equalizer APO not found"
    if not _can_write():
        return False, "No write access to Equalizer APO config (run as admin once)"
    try:
        if enabled:
            gr = "; ".join(f"{f} {g:.1f}" for f, g in zip(BANDS, gains))
            body = f"# ZETICUZ AI RGB SYNC Pro EQ\nPreamp: {preamp:.1f} dB\nGraphicEQ: {gr}\n"
        else:
            body = "# ZETICUZ AI RGB SYNC Pro EQ (bypassed)\n"
        open(OUT, "w", encoding="utf-8").write(body)
        cfg = open(CFG, encoding="utf-8", errors="replace").read() if os.path.exists(CFG) else ""
        if INCLUDE not in cfg:
            open(CFG, "a", encoding="utf-8").write(("\n" if cfg and not cfg.endswith("\n") else "") + INCLUDE + "\n")
        return True, "applied"
    except Exception as e:
        return False, str(e)
