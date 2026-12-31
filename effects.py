import colorsys
import math
import random

# Direct hardware zone bitmasks for Alienware 17 R3 (USB\VID_187C&PID_0528, APIv2) — All 11 Zones incl. Power Button!
ALIENWARE_17R3_ZONES = [
    {"id": 0,  "label": "L-Strip",  "name": "Left Side Strip",   "mask": 0x000800, "pos": 0.00, "group": "chassis"},
    {"id": 1,  "label": "Macro",    "name": "Macro Keys",        "mask": 0x002000, "pos": 0.12, "group": "keyboard"},
    {"id": 2,  "label": "KB Left",  "name": "KB Left (Esc)",     "mask": 0x000008, "pos": 0.26, "group": "keyboard"},
    {"id": 3,  "label": "KB Mid",   "name": "KB Middle (F5)",    "mask": 0x000004, "pos": 0.44, "group": "keyboard"},
    {"id": 4,  "label": "Pad",      "name": "Touchpad",          "mask": 0x000400, "pos": 0.48, "group": "chassis"},
    {"id": 5,  "label": "Power",    "name": "Power Button",      "mask": 0x008110, "pos": 0.50, "group": "power"},
    {"id": 6,  "label": "Logo",     "name": "Alienware Logo",    "mask": 0x0000C0, "pos": 0.51, "group": "logo"},
    {"id": 7,  "label": "Lid",      "name": "Lid Alienhead",     "mask": 0x000020, "pos": 0.53, "group": "logo"},
    {"id": 8,  "label": "KB Right", "name": "KB Right (F10)",    "mask": 0x000002, "pos": 0.68, "group": "keyboard"},
    {"id": 9,  "label": "Numpad",   "name": "Numpad",            "mask": 0x000001, "pos": 0.86, "group": "keyboard"},
    {"id": 10, "label": "R-Strip",  "name": "Right Side Strip",  "mask": 0x001000, "pos": 1.00, "group": "chassis"},
]

DRONE_FORMS = [
    ("SPINE",        {3, 4, 5, 6, 7}),
    ("TWIN TOWERS",  {0, 1, 9, 10}),
    ("VEE CHEVRON",  {0, 2, 4, 8, 10}),
    ("WINGS",        {0, 1, 2, 8, 9, 10}),
    ("CROSS",        {2, 3, 4, 5, 8}),
    ("HALO FRAME",   {0, 1, 4, 6, 7, 9, 10}),
    ("ARROW LEFT",   {0, 1, 2, 3, 4}),
    ("ARROW RIGHT",  {3, 4, 8, 9, 10}),
    ("CROWN",        {2, 5, 6, 7, 8}),
    ("LASER BAR",    {1, 2, 3, 8, 9}),
    ("DIAMOND",      {2, 4, 5, 6, 8}),
    ("CHECKER ODD",  {1, 3, 5, 7, 9}),
    ("CHECKER EVEN", {0, 2, 4, 6, 8, 10}),
    ("BASS CORE",    {4, 5, 6, 7}),
]

MUSIC_STYLES = [
    ("stereo_dance",    "Stereo Jump Dancer (Left/Right Ping-Pong)"),
    ("drone_show",      "Drone Show (Light Formations on Every Beat)"),
    ("cinematic_lava",  "Cinematic Lava & Beat Flow AI (SignalRGB Style)"),
    ("smart_orchestra", "Smart 5-Instrument Stage (AI Director)"),
    ("piano_pitch",     "Melodic Pitch & Beat Tracker"),
    ("ai_choreo",       "Beat Dancer (6 Auto-Choreo Moves)"),
    ("spectre_pulse",   "Spectre Pulse (Shockwave Ring)"),
    ("freq_rainbow",    "11-Band Freq Spectrum"),
    ("vu_meter",        "Stereo VU Level Meter"),
    ("bass_shockwave",  "Bass Drop Explosion"),
    ("club_strobe",     "Beat Strobe Club"),
    ("lofi_glow",       "Chill Lo-Fi Glow"),
]

TYPING_STYLES = [
    ("ripple",     "Zone Ripple Shockwave"),
    ("sniper",     "Single-Zone Sniper Flash"),
    ("neon_rand",  "Random Neon Typewriter"),
]

MOTION_MODES = [
    ("default",          "Preset Signature Motion"),
    ("rainbow_wave",     "Full Rainbow Spectrum"),
    ("chroma_comet",     "Dark-Gap Chroma Comet"),
    ("wave_lr",          "Silk Wave Left -> Right"),
    ("wave_rl",          "Silk Wave Right -> Left"),
    ("center_out",       "Radial Center Outward"),
    ("fire_ember",       "Cellular Fire & Embers"),
    ("aurora_curtain",   "Northern Lights Curtains"),
    ("cyber_glitch",     "Cyberpunk Neon Glitch"),
    ("ocean_tide",       "Bioluminescent Ocean Surge"),
    ("dna_helix",        "DNA Double-Helix Weave"),
    ("supernova",        "Supernova Implode & Burst"),
    ("meteor_rain",      "Shooting Meteor Shower"),
    ("radar_sweep",      "Tactical Sonar Blips"),
    ("plasma",           "Iridescent Liquid Plasma"),
    ("prism",            "Refracted Laser Prism"),
    ("heartbeat",        "Cyber Double-Heartbeat"),
    ("scanner",          "Knight Rider Afterglow"),
    ("dual_comet",       "Dual Comet Collision"),
    ("matrix_wave",      "Digital Matrix Cascade"),
    ("twinkle",          "Starlight Cosmic Sparkle"),
    ("thunder",          "Storm Lightning Strikes"),
    ("police",           "Tactical Pursuit Strobe"),
    ("fireplace",        "Warm Hearth Candlelight"),
    ("breathing",        "Deep Harmonic Breathing"),
    ("cycle",            "Smooth Palette Morph"),
    ("screen_ambilight", "Live Screen Ambilight"),
    ("sys_telemetry",    "Live CPU & RAM Heat Gauge"),
    ("music_sync",       "5-Instrument Music Sync"),
    ("reactive_type",    "Reactive Key Typing"),
    ("static",           "Pure Static Color"),
]

STAGE_HARMONIES = [
    ((0, 255, 163), (0, 195, 255), (0, 255, 180),  (255, 0, 170),  (255, 195, 0),  (180, 255, 255)),
    ((255, 0, 76),  (255, 136, 0), (0, 240, 255),  (168, 85, 247), (163, 255, 0),  (240, 255, 255)),
    ((37, 99, 235), (139, 92, 246), (250, 204, 21), (255, 20, 100), (0, 245, 255),  (0, 255, 163)),
    ((255, 20, 20), (255, 175, 0), (0, 229, 255),  (236, 72, 153), (0, 255, 200),  (255, 245, 150)),
]

PRESET_CATEGORIES = [
    ("all",       "All (36)"),
    ("signature", "Signature"),
    ("artistic",  "Artistic & Sci-Fi"),
    ("gaming",    "Gaming & Racing"),
    ("smart",     "Smart & Reactive"),
    ("chill",     "Chill & Ambient"),
]

BUILTIN_PRESETS = [
    # --- SMART & REACTIVE ---
    {
        "id": "music_sync",
        "cat": "smart",
        "name": "5-Instrument Music AI",
        "subtitle": "SuperFlux drum, bass, vocal & hat stage",
        "swatches": ["#00FFA3", "#00E5FF", "#8B5CF6", "#FF007F", "#FACC15"],
        "mode": "music_sync",
        "palette": [(0, 255, 163), (0, 229, 255), (139, 92, 246), (255, 0, 127), (250, 204, 21)],
    },
    {
        "id": "screen_ambilight",
        "cat": "smart",
        "name": "Screen Ambilight Sync",
        "subtitle": "Mirrors live game & movie screen colors",
        "swatches": ["#38BDF8", "#818CF8", "#F472B6", "#FB923C", "#4ADE80"],
        "mode": "screen_ambilight",
        "palette": [(56, 189, 248), (129, 140, 248), (244, 114, 182), (251, 146, 60), (74, 222, 128)],
    },
    {
        "id": "reactive_typing",
        "cat": "smart",
        "name": "Reactive Key Typing",
        "subtitle": "Keys flash & ripple shockwaves as you type",
        "swatches": ["#064E3B", "#10B981", "#00FFA3", "#00E5FF", "#FFFFFF"],
        "mode": "reactive_type",
        "palette": [(16, 185, 129), (0, 255, 163), (0, 229, 255), (255, 255, 255), (52, 211, 153)],
    },
    {
        "id": "sys_telemetry",
        "cat": "smart",
        "name": "CPU & RAM Thermal Gauge",
        "subtitle": "Live hardware load tachometer & heat shift",
        "swatches": ["#00FFA3", "#00E5FF", "#FACC15", "#F97316", "#FF003C"],
        "mode": "sys_telemetry",
        "palette": [(0, 255, 163), (0, 229, 255), (250, 204, 21), (249, 115, 22), (255, 0, 60)],
    },

    # --- SIGNATURE & GAMING ---
    {
        "id": "rainbow_wave",
        "cat": "signature",
        "name": "Rainbow Wave",
        "subtitle": "Silky 30-FPS gaming RGB spectrum",
        "swatches": ["#FF2A54", "#FF9E00", "#4ADE80", "#00E5FF", "#8B5CF6"],
        "mode": "rainbow_wave",
        "palette": [(255, 42, 84), (255, 158, 0), (74, 222, 128), (0, 229, 255), (139, 92, 246)],
    },
    {
        "id": "chroma_comet",
        "cat": "signature",
        "name": "Chroma Comet Chase",
        "subtitle": "High-contrast rainbow comet over pitch black",
        "swatches": ["#050709", "#FF006E", "#FFBE0B", "#00F5D4", "#8338EC"],
        "mode": "chroma_comet",
        "palette": [(255, 0, 110), (255, 190, 11), (0, 245, 212), (58, 134, 255), (131, 56, 236)],
    },
    {
        "id": "spectre_pulse",
        "cat": "signature",
        "name": "Spectre Pulse",
        "subtitle": "Ghost Spectre emerald & cyan radial pulse",
        "swatches": ["#00FFA3", "#00E5FF", "#0EA5E9", "#00FFA3", "#042F2E"],
        "mode": "center_out",
        "palette": [(0, 255, 163), (0, 229, 255), (14, 165, 233), (4, 30, 34), (0, 200, 140)],
    },
    {
        "id": "cyber_emerald",
        "cat": "signature",
        "name": "Cyber Emerald",
        "subtitle": "Matches Smooth Taskbar + WinRust theme",
        "swatches": ["#052E16", "#10B981", "#4ADE80", "#00F5D4", "#065F46"],
        "mode": "dna_helix",
        "palette": [(0, 255, 140), (0, 245, 212), (16, 185, 129), (4, 45, 32), (74, 222, 128)],
    },
    {
        "id": "awcc_cybershift",
        "cat": "signature",
        "name": "Alienware Cyber-Shift",
        "subtitle": "AWCC m18 Alien Blue, Violet & Mint",
        "swatches": ["#00D4FF", "#0066FF", "#7C3AED", "#00FFA3", "#090D16"],
        "mode": "center_out",
        "palette": [(0, 212, 255), (0, 102, 255), (124, 58, 237), (10, 16, 38), (0, 255, 163)],
    },
    {
        "id": "cyberpunk",
        "cat": "gaming",
        "name": "Cyberpunk 2077 Glitch",
        "subtitle": "Night City neon sweep + electric data sparks",
        "swatches": ["#FF007F", "#FCEE09", "#00F5FF", "#7209B7", "#0B0714"],
        "mode": "cyber_glitch",
        "palette": [(255, 0, 127), (252, 238, 9), (0, 245, 255), (114, 9, 183), (12, 6, 24)],
    },
    {
        "id": "rog_slash",
        "cat": "gaming",
        "name": "ROG Aura Slash",
        "subtitle": "ASUS ROG Crimson & Electric Blue blade",
        "swatches": ["#FF003C", "#E11D48", "#0B0F19", "#2563EB", "#00F0FF"],
        "mode": "dual_comet",
        "palette": [(255, 0, 60), (225, 29, 72), (0, 240, 255), (37, 99, 235), (255, 0, 60)],
    },
    {
        "id": "predator_turbo",
        "cat": "gaming",
        "name": "Predator Helios Turbo",
        "subtitle": "Acer Predator Ice Cyan & Red overdrive",
        "swatches": ["#00F0FF", "#0284C7", "#090D16", "#EF4444", "#FF003C"],
        "mode": "scanner",
        "palette": [(0, 240, 255), (14, 165, 233), (255, 0, 60), (239, 68, 68), (0, 240, 255)],
    },
    {
        "id": "razer_viper",
        "cat": "gaming",
        "name": "Razer Viper Venom",
        "subtitle": "Acid toxic green & emerald dual-fang strike",
        "swatches": ["#00FF00", "#4ADE80", "#051408", "#A3E635", "#00FFA3"],
        "mode": "dual_comet",
        "palette": [(0, 255, 30), (74, 222, 128), (163, 255, 0), (0, 255, 163), (0, 200, 40)],
    },
    {
        "id": "knight_rider",
        "cat": "gaming",
        "name": "Knight Rider K.I.T.T.",
        "subtitle": "Crimson laser scanner with phosphor tail",
        "swatches": ["#120303", "#7F1D1D", "#FF0022", "#FF4D4D", "#450A0A"],
        "mode": "scanner",
        "palette": [(255, 0, 24), (255, 45, 0), (255, 0, 40), (220, 0, 20), (255, 20, 20)],
    },
    {
        "id": "dual_comet",
        "cat": "gaming",
        "name": "Dual Comet Clash",
        "subtitle": "Cyan & Molten Gold comets colliding",
        "swatches": ["#00F5FF", "#3B82F6", "#FFFFFF", "#F59E0B", "#FF2A54"],
        "mode": "dual_comet",
        "palette": [(0, 245, 255), (59, 130, 246), (255, 175, 0), (255, 42, 84), (0, 245, 255)],
    },
    {
        "id": "tactical_sonar",
        "cat": "gaming",
        "name": "Tactical Radar Sonar",
        "subtitle": "Sweeping radar beam igniting target blips",
        "swatches": ["#031810", "#059669", "#00FFA3", "#A7F3D0", "#064E3B"],
        "mode": "radar_sweep",
        "palette": [(0, 255, 145), (0, 230, 180), (167, 243, 208), (16, 185, 129), (0, 255, 100)],
    },
    {
        "id": "police_pursuit",
        "cat": "gaming",
        "name": "Need for Speed Pursuit",
        "subtitle": "High-intensity Red/Blue/White interceptor",
        "swatches": ["#FF0022", "#DC2626", "#FFFFFF", "#2563EB", "#0066FF"],
        "mode": "police",
        "palette": [(255, 0, 34), (0, 102, 255), (255, 0, 34), (0, 102, 255), (255, 255, 255)],
    },

    # --- ARTISTIC & SCI-FI ---
    {
        "id": "aurora",
        "cat": "artistic",
        "name": "Aurora Borealis",
        "subtitle": "Drifting northern lights & solar wind flares",
        "swatches": ["#00FFA3", "#00D4FF", "#4F46E5", "#A855F7", "#062028"],
        "mode": "aurora_curtain",
        "palette": [(0, 255, 163), (0, 212, 255), (79, 70, 229), (168, 85, 247), (20, 184, 166)],
    },
    {
        "id": "inferno",
        "cat": "artistic",
        "name": "Inferno Molten Lava",
        "subtitle": "Cellular fire physics & rising gold sparks",
        "swatches": ["#260505", "#DC2626", "#EA580C", "#FACC15", "#FEF08A"],
        "mode": "fire_ember",
        "palette": [(180, 10, 0), (255, 35, 0), (255, 115, 0), (255, 205, 15), (255, 245, 170)],
    },
    {
        "id": "supernova",
        "cat": "artistic",
        "name": "Supernova Implosion",
        "subtitle": "Gravity collapse to center & cosmic blast",
        "swatches": ["#090518", "#7C3AED", "#EC4899", "#00F5FF", "#FFFFFF"],
        "mode": "supernova",
        "palette": [(124, 58, 237), (236, 72, 153), (0, 245, 255), (255, 200, 80), (255, 255, 255)],
    },
    {
        "id": "dna_helix",
        "cat": "artistic",
        "name": "DNA Double Helix",
        "subtitle": "Counter-weaving Cyan & Magenta strands",
        "swatches": ["#00F5FF", "#0A0E17", "#FFFFFF", "#0A0E17", "#FF00A0"],
        "mode": "dna_helix",
        "palette": [(0, 245, 255), (255, 0, 160), (0, 255, 163), (168, 85, 247), (255, 255, 255)],
    },
    {
        "id": "meteor_shower",
        "cat": "artistic",
        "name": "Perseid Meteor Shower",
        "subtitle": "Streaking white-hot meteors with neon tails",
        "swatches": ["#060913", "#1D4ED8", "#38BDF8", "#E0F2FE", "#A855F7"],
        "mode": "meteor_rain",
        "palette": [(56, 189, 248), (168, 85, 247), (0, 255, 163), (251, 146, 60), (255, 255, 255)],
    },
    {
        "id": "liquid_plasma",
        "cat": "artistic",
        "name": "Liquid Plasma",
        "subtitle": "Iridescent oil-slick multi-harmonic flow",
        "swatches": ["#FF00A8", "#7C3AED", "#00E5FF", "#00FFA3", "#FACC15"],
        "mode": "plasma",
        "palette": [(255, 0, 168), (124, 58, 237), (0, 229, 255), (0, 255, 163), (250, 204, 21)],
    },
    {
        "id": "neon_prism",
        "cat": "artistic",
        "name": "Neon Laser Prism",
        "subtitle": "Refracted optical crystal dispersion",
        "swatches": ["#FF2A85", "#FF7A00", "#00FF94", "#00D1FF", "#A855F7"],
        "mode": "prism",
        "palette": [(255, 42, 133), (255, 122, 0), (0, 255, 148), (0, 209, 255), (168, 85, 247)],
    },
    {
        "id": "cyber_heartbeat",
        "cat": "artistic",
        "name": "Cyber Heartbeat",
        "subtitle": "Lub-dub arterial shockwave from core",
        "swatches": ["#28050C", "#DC2626", "#FF0055", "#00F5D4", "#450A0A"],
        "mode": "heartbeat",
        "palette": [(255, 0, 85), (220, 38, 38), (0, 245, 212), (255, 0, 85), (127, 29, 29)],
    },
    {
        "id": "matrix",
        "cat": "artistic",
        "name": "Matrix Digital Rain",
        "subtitle": "Cascading phosphor green code droplets",
        "swatches": ["#02180E", "#15803D", "#22C55E", "#4ADE80", "#BBF7D0"],
        "mode": "matrix_wave",
        "palette": [(8, 50, 20), (21, 128, 61), (34, 197, 94), (74, 222, 128), (200, 255, 215)],
    },
    {
        "id": "thunderstorm",
        "cat": "artistic",
        "name": "Electric Thunderstorm",
        "subtitle": "Rolling midnight clouds & branching bolts",
        "swatches": ["#090D1A", "#1E1B4B", "#312E81", "#38BDF8", "#FFFFFF"],
        "mode": "thunder",
        "palette": [(18, 20, 75), (38, 30, 125), (56, 189, 248), (230, 248, 255), (20, 22, 60)],
    },
    {
        "id": "toxic_biohazard",
        "cat": "artistic",
        "name": "Toxic Reactor",
        "subtitle": "Radioactive Cherenkov & acid lime core",
        "swatches": ["#111C04", "#65A30D", "#A3E635", "#FACC15", "#00FFA3"],
        "mode": "aurora_curtain",
        "palette": [(132, 204, 22), (190, 242, 100), (250, 204, 21), (0, 255, 130), (65, 110, 10)],
    },

    # --- CHILL & AMBIENT ---
    {
        "id": "ocean",
        "cat": "chill",
        "name": "Bioluminescent Ocean",
        "subtitle": "Rolling abyssal waves & glowing seafoam",
        "swatches": ["#061A2E", "#0369A1", "#06B6D4", "#22D3EE", "#A5F3FC"],
        "mode": "ocean_tide",
        "palette": [(6, 28, 95), (2, 132, 199), (6, 214, 240), (125, 249, 255), (15, 60, 165)],
    },
    {
        "id": "vaporwave",
        "cat": "chill",
        "name": "Miami Sunset 1984",
        "subtitle": "Synthwave horizon pink, violet & turquoise",
        "swatches": ["#FF71CE", "#B967FF", "#01CDFE", "#05FFA1", "#FF499E"],
        "mode": "wave_lr",
        "palette": [(255, 95, 195), (175, 85, 255), (1, 205, 254), (5, 255, 161), (255, 65, 145)],
    },
    {
        "id": "starlight",
        "cat": "chill",
        "name": "Starlight Galaxy",
        "subtitle": "Twinkling deep-space stars fading in & out",
        "swatches": ["#0B0920", "#6366F1", "#EC4899", "#22D3EE", "#FFFFFF"],
        "mode": "twinkle",
        "palette": [(99, 102, 241), (236, 72, 153), (34, 211, 238), (255, 255, 255), (168, 85, 247)],
    },
    {
        "id": "galaxy_nebula",
        "cat": "chill",
        "name": "Andromeda Nebula",
        "subtitle": "Slow cosmic violet, rose & cyan drift",
        "swatches": ["#2E054E", "#9333EA", "#EC4899", "#06B6D4", "#4C1D95"],
        "mode": "plasma",
        "palette": [(46, 5, 78), (147, 51, 234), (236, 72, 153), (6, 182, 212), (91, 33, 182)],
    },
    {
        "id": "sakura_breeze",
        "cat": "chill",
        "name": "Tokyo Sakura Breeze",
        "subtitle": "Drifting cherry-blossom petals in twilight",
        "swatches": ["#2A091D", "#F472B6", "#FBCFE8", "#FFFFFF", "#C084FC"],
        "mode": "aurora_curtain",
        "palette": [(244, 114, 182), (251, 207, 232), (255, 240, 250), (192, 132, 252), (131, 24, 67)],
    },
    {
        "id": "midnight_bonfire",
        "cat": "chill",
        "name": "Midnight Fireplace",
        "subtitle": "Cozy organic warm amber & hearth candle glow",
        "swatches": ["#290D02", "#9A3412", "#EA580C", "#FB923C", "#FDE047"],
        "mode": "fireplace",
        "palette": [(120, 25, 0), (210, 75, 5), (255, 135, 20), (255, 195, 70), (160, 45, 5)],
    },
    {
        "id": "spectrum_breath",
        "cat": "chill",
        "name": "Harmonic RGB Breath",
        "subtitle": "Synchronized deep-breathing color morph",
        "swatches": ["#FF3B30", "#FFCC00", "#34C759", "#00C7BE", "#AF52DE"],
        "mode": "spectrum_breath",
        "palette": [(255, 59, 48), (255, 204, 0), (52, 199, 89), (0, 199, 190), (175, 82, 222)],
    },
    {
        "id": "stealth_white",
        "cat": "chill",
        "name": "Stealth Studio White",
        "subtitle": "Clean precision ice-white workstation glow",
        "swatches": ["#CBD5E1", "#E2E8F0", "#F8FAFC", "#E2E8F0", "#CBD5E1"],
        "mode": "static",
        "palette": [(235, 245, 255), (200, 225, 255), (248, 250, 252), (220, 235, 255), (235, 245, 255)],
        "color": (235, 245, 255),
    },
]

PRESETS = list(BUILTIN_PRESETS)
PRESET_BY_ID = {p["id"]: p for p in PRESETS}


def register_custom_presets(custom_list: list[dict]):
    """Merges user-created custom presets into PRESETS & PRESET_BY_ID dynamically."""
    PRESETS.clear()
    PRESETS.extend(BUILTIN_PRESETS)
    for cp in custom_list:
        if "id" in cp and "name" in cp:
            PRESETS.append(cp)
    PRESET_BY_ID.clear()
    for p in PRESETS:
        PRESET_BY_ID[p["id"]] = p


FLOW_NAMES = [
    "LAVA METABALLS",
    "SILK RIBBON TIDE",
    "SUPERNOVA SURGE",
    "PRISM COMET DUEL",
    "AURORA WATERFALL",
    "SPLIT-WAVE CLASH",
    "STARBURST CASCADE",
]


def vivid_hsv(h: float, s: float, v: float) -> tuple[int, int, int]:
    """Produces jewel-clean, high-purity RGB optimized for 4-bit (0..15) AlienFX LEDs (never muddy brown)."""
    v = max(0.0, min(1.0, v))
    if v < 0.04:
        return (0, 0, 0)
    # Perceptual lift so mid-levels stay vibrant and saturated on 4-bit hardware
    v_lift = min(1.0, 0.13 + 0.87 * (v ** 0.80))
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), v_lift)
    return (int(r * 255), int(g * 255), int(b * 255))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c0[0] + (c1[0] - c0[0]) * t),
        int(c0[1] + (c1[1] - c0[1]) * t),
        int(c0[2] + (c1[2] - c0[2]) * t),
    )


def add_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], weight: float = 1.0) -> tuple[int, int, int]:
    return (
        min(255, int(c0[0] + c1[0] * weight)),
        min(255, int(c0[1] + c1[1] * weight)),
        min(255, int(c0[2] + c1[2] * weight)),
    )


def scale_rgb(c: tuple[int, int, int], s: float) -> tuple[int, int, int]:
    s = max(0.0, min(1.0, s))
    return (int(c[0] * s), int(c[1] * s), int(c[2] * s))


def apply_contrast(c: tuple[int, int, int], gamma: float) -> tuple[int, int, int]:
    if gamma <= 1.02:
        return c
    mx = max(c)
    if mx <= 0:
        return (0, 0, 0)
    norm = mx / 255.0
    boosted = norm ** gamma
    ratio = boosted / norm
    return (int(c[0] * ratio), int(c[1] * ratio), int(c[2] * ratio))


def sample_palette(palette: list[tuple[int, int, int]], t: float) -> tuple[int, int, int]:
    t = t % 1.0
    n = len(palette)
    scaled = t * n
    i0 = int(scaled) % n
    i1 = (i0 + 1) % n
    frac = scaled - math.floor(scaled)
    frac = frac * frac * (3.0 - 2.0 * frac)
    return lerp_rgb(palette[i0], palette[i1], frac)


class EffectRenderer:
    """High-FPS multi-shader RGB renderer: 30+ bespoke motion physics, Ambilight, Telemetry & 5-Instrument AI."""

    def __init__(self):
        nz = len(ALIENWARE_17R3_ZONES)
        self._thunder_flash = [0.0] * nz
        self._twinkle_val = [random.random() for _ in range(nz)]
        self._twinkle_col = [random.random() for _ in range(nz)]

        # Cellular Fire & Ember Physics
        self._fire_heat = [0.3] * nz
        self._fire_sparks = [0.0] * nz

        # Shooting Meteors
        self._meteors: list[dict] = []

        # Tactical Radar Sonar blips
        self._radar_blips = [0.0] * nz
        self._prev_radar_pos = 0.0

        # Knight Rider Phosphor Persistence
        self._scanner_afterglow = [0.0] * nz

        # Cyberpunk Glitch state
        self._glitch_timer = 0.0
        self._glitch_zones: dict[int, tuple[int, int, int]] = {}

        # Matrix droplets
        self._matrix_drops = [random.random() for _ in range(nz)]
        self._matrix_speeds = [random.uniform(0.55, 1.35) for _ in range(nz)]

        # Cinematic Lava & Beat-Random Flow AI State
        self.active_flow_name = "LAVA METABALLS"
        self._flow_mode = 0  # 0..6 cinematic flows
        self._flow_dir = 1.0
        self._flow_phase = 0.0
        self._base_hue = 0.88      # Starts in rich neon magenta/coral
        self._target_hue = 0.88
        self._accent_hue = 0.48    # Electric cyan/emerald complement
        self._flash_hue = 0.14     # Clean golden/prism flash
        self._power_flash = 0.0
        self._snare_bloom = 0.0
        self._hat_sparkle = [0.0] * nz
        self._lava_blobs = [
            {"pos": 0.18, "vel": 0.24,  "hue_off": 0.00, "radius": 0.055, "boost": 0.0},
            {"pos": 0.52, "vel": -0.19, "hue_off": 0.16, "radius": 0.065, "boost": 0.0},
            {"pos": 0.82, "vel": 0.28,  "hue_off": 0.34, "radius": 0.050, "boost": 0.0},
        ]

        # Instrument & Beat Choreography Physics State
        self._last_t = 0.0
        self._club_phase = 0.0
        self._kick_count = 0
        self._snare_count = 0
        self._hat_side = 0
        self._harmony_idx = 0
        self._dance_move = 0
        self._dance_dir = 1
        self._runner_pos = 0.0
        self._particles: list[dict] = []
        self._zone_sparks = [0.0] * nz
        self._zone_hue = [i / float(nz) for i in range(nz)]
        self._snare_focus = 8
        self._prev_kick_trig = False
        self._prev_snare_trig = False
        self._prev_hat_trig = False
        self._seen_kn = None
        self._seen_sn = None
        self._seen_hn = None
        self._env_k = 0.0
        self._env_s = 0.0
        self._env_h = 0.0
        self._runner_u = 0.0
        self._runner_tgt = 0.0
        self._beat_pop = 0.0
        self._snare_pop = 0.0

    def render_frame(
        self,
        zones: list[dict],
        preset_id: str,
        motion_override: str,
        music_style: str,
        phase_t: float,
        spread: float,
        reverse: bool,
        audio_bands: tuple[float, float, float, float],
        bands_10: list[float],
        zone_heat: list[float],
        typing_base: tuple[int, int, int],
        typing_ripple: tuple[int, int, int],
        stems: dict | None = None,
        contrast_gamma: float = 1.0,
        typing_style: str = "ripple",
        typing_zone_hues: list[float] | None = None,
        ambilight_colors: list[tuple[int, int, int]] | None = None,
        telemetry: dict | None = None,
    ) -> list[tuple[int, int, int]]:
        preset = PRESET_BY_ID.get(preset_id, PRESETS[0])
        mode = preset["mode"] if motion_override == "default" else motion_override
        palette = preset.get("palette", PRESETS[0]["palette"])

        dt = max(0.008, min(0.12, phase_t - self._last_t)) if phase_t >= self._last_t else 0.032
        self._last_t = phase_t
        n_zones = len(zones)

        # --- Per-Frame Physics Updates for Non-Music Shaders ---
        if mode == "thunder":
            for i in range(n_zones):
                self._thunder_flash[i] = max(0.0, self._thunder_flash[i] * 0.74)
            if random.random() < 0.13:
                hit = random.randrange(n_zones)
                self._thunder_flash[hit] = 1.0
                if hit + 1 < n_zones:
                    self._thunder_flash[hit + 1] = 0.72
                if hit - 1 >= 0:
                    self._thunder_flash[hit - 1] = 0.45

        elif mode == "twinkle":
            for i in range(n_zones):
                self._twinkle_val[i] = max(0.03, self._twinkle_val[i] * 0.91)
                if random.random() < 0.085:
                    self._twinkle_val[i] = 1.0
                    self._twinkle_col[i] = random.random()

        elif mode == "fire_ember":
            # Cellular heat cooling + diffusion + random ember ignition
            new_h = [0.0] * n_zones
            for i in range(n_zones):
                cool = random.uniform(0.03, 0.11) * dt * 14.0
                h_val = max(0.06, self._fire_heat[i] - cool)
                left_h = self._fire_heat[(i - 1) % n_zones]
                right_h = self._fire_heat[(i + 1) % n_zones]
                new_h[i] = h_val * 0.68 + (left_h + right_h) * 0.16
                self._fire_sparks[i] *= 0.76
            if random.random() < 0.42:
                ig = random.randrange(n_zones)
                new_h[ig] = min(1.0, new_h[ig] + random.uniform(0.35, 0.72))
            if random.random() < 0.16:
                sp = random.randrange(n_zones)
                self._fire_sparks[sp] = 1.0
            self._fire_heat = new_h

        elif mode == "meteor_rain":
            alive_m = []
            for m in self._meteors:
                m["pos"] += m["vel"] * dt
                if -0.45 <= m["pos"] <= 1.45:
                    alive_m.append(m)
            if len(alive_m) < 2 and random.random() < 0.22:
                go_right = random.choice([True, False])
                alive_m.append({
                    "pos": -0.15 if go_right else 1.15,
                    "vel": random.uniform(0.75, 1.35) * (1.0 if go_right else -1.0),
                    "col": sample_palette(palette, random.random()),
                    "len": random.uniform(0.22, 0.36),
                })
            self._meteors = alive_m

        elif mode == "radar_sweep":
            sweep_pos = (phase_t * 0.48) % 1.0
            for i, z in enumerate(zones):
                self._radar_blips[i] *= 0.90
                zp = z["pos"]
                crossed = (self._prev_radar_pos <= zp <= sweep_pos) if sweep_pos >= self._prev_radar_pos else (zp >= self._prev_radar_pos or zp <= sweep_pos)
                if crossed and random.random() < 0.45:
                    self._radar_blips[i] = 1.0
            self._prev_radar_pos = sweep_pos

        elif mode == "cyber_glitch":
            self._glitch_timer -= dt
            if self._glitch_timer <= 0:
                if random.random() < 0.24:
                    self._glitch_timer = random.uniform(0.05, 0.13)
                    self._glitch_zones = {
                        random.randrange(n_zones): random.choice([(255, 255, 255), (252, 238, 9), (0, 245, 255), (255, 0, 127)])
                        for _ in range(random.randint(1, 3))
                    }
                else:
                    self._glitch_timer = random.uniform(0.18, 0.45)
                    self._glitch_zones = {}

        elif mode == "matrix_wave":
            for i in range(n_zones):
                self._matrix_drops[i] = (self._matrix_drops[i] + dt * self._matrix_speeds[i] * 0.85) % 1.0

        # --- Music Sync Physics Updates ---
        bass, mid, treble, beat = audio_bands
        if stems is None:
            stems = {
                "kick": bass, "kick_onset": beat, "bass": bass, "vocal": mid,
                "snare": mid * 0.8, "snare_onset": 0.0, "hihat": treble, "hihat_onset": 0.0,
                "pitch": 0.5, "section": "GROOVE" if (bass + mid) > 0.08 else "SILENT",
            }

        kick_lvl, kick_on = stems["kick"], stems["kick_onset"]
        bass_lvl, vocal_lvl = stems["bass"], stems["vocal"]
        snare_lvl, snare_on = stems["snare"], stems["snare_onset"]
        hat_lvl, hat_on = stems["hihat"], stems["hihat_onset"]
        pitch, section = stems["pitch"], stems["section"]

        kv = sv = hv = 1.0
        if "kick_n" in stems:
            # Exact event counters from the analyzer: every onset fires exactly once, at its true time.
            if self._seen_kn is None:
                self._seen_kn, self._seen_sn, self._seen_hn = stems["kick_n"], stems["snare_n"], stems["hihat_n"]
            kick_hit = stems["kick_n"] != self._seen_kn
            snare_hit = stems["snare_n"] != self._seen_sn
            hat_hit = stems["hihat_n"] != self._seen_hn
            self._seen_kn, self._seen_sn, self._seen_hn = stems["kick_n"], stems["snare_n"], stems["hihat_n"]
            kv, sv, hv = stems.get("kick_v", 1.0), stems.get("snare_v", 1.0), stems.get("hihat_v", 1.0)
        else:
            kick_hit = kick_on > 0.62 and not self._prev_kick_trig
            snare_hit = snare_on > 0.58 and not self._prev_snare_trig
            hat_hit = hat_on > 0.55 and not self._prev_hat_trig
            self._prev_kick_trig = kick_on > 0.45
            self._prev_snare_trig = snare_on > 0.42
            self._prev_hat_trig = hat_on > 0.40

        # dt-exact instrument envelopes: FULL bright punch on every beat + crisp pop
        self._env_k = max(self._env_k * math.exp(-dt / 0.18), 1.0 if kick_hit else 0.0)
        self._env_s = max(self._env_s * math.exp(-dt / 0.13), 1.0 if snare_hit else 0.0)
        self._env_h = max(self._env_h * math.exp(-dt / 0.08), max(0.85, hv) if hat_hit else 0.0)
        self._beat_pop = max(self._beat_pop * math.exp(-dt / 0.065), 1.0 if kick_hit else 0.0)
        self._snare_pop = max(self._snare_pop * math.exp(-dt / 0.060), 1.0 if snare_hit else 0.0)
        bphase = stems.get("beat_phase", (phase_t * stems.get("bpm", 120) / 60.0) % 1.0)
        if mode == "music_sync":
            kick_on, snare_on, hat_on = self._env_k, self._env_s, self._env_h

        harmony = STAGE_HARMONIES[self._harmony_idx % len(STAGE_HARMONIES)]
        c_kick, c_bass, c_voc_lo, c_voc_hi, c_snare, c_hat = harmony

        if mode == "music_sync":
            bpm_val = stems.get("bpm", 120)
            kdt = dt / 0.031
            fast_beat = (bpm_val >= 124) or (section == "DROP")
            switch_every = 4 if fast_beat else 6

            if kick_hit:
                self._kick_count += 1
                self._club_phase = (self._club_phase + random.uniform(0.21, 0.43)) % 1.0
                # Random beat-driven color mutation (golden-angle vibrant jump!)
                self._target_hue = (self._target_hue + random.uniform(0.19, 0.42)) % 1.0
                self._accent_hue = (self._target_hue + random.choice([0.33, 0.50, 0.62])) % 1.0
                self._power_flash = 1.0

                # Auto-randomize animation choreography based on song tempo & phrase!
                if self._kick_count % switch_every == 0:
                    if fast_beat:
                        pool = [1, 2, 3, 5, 6]
                    elif section == "VERSE":
                        pool = [0, 1, 4]
                    else:
                        pool = [0, 1, 2, 3, 4, 5]
                    candidates = [m for m in pool if m != self._flow_mode] or pool
                    self._flow_mode = random.choice(candidates)
                    self.active_flow_name = FLOW_NAMES[self._flow_mode]
                    self._flow_dir = random.choice([-1.0, 1.0])

                if self._kick_count % 8 == 0:
                    self._harmony_idx = (self._harmony_idx + 1) % len(STAGE_HARMONIES)
                if self._kick_count % 4 == 0:
                    self._dance_move = random.choice([m for m in range(6) if m != self._dance_move])
                    self._dance_dir = random.choice([-1, 1])

                # Inflate & kick a molten lava blob + spawn outward shockwave particles!
                b_pick = self._lava_blobs[self._kick_count % len(self._lava_blobs)]
                b_pick["boost"] = 1.0
                b_pick["hue_off"] = random.uniform(0.0, 0.48)
                b_pick["vel"] = random.uniform(0.32, 0.65) * random.choice([-1.0, 1.0])

                c_p = vivid_hsv(self._target_hue, 0.86, 1.0)
                speed_w = 2.85 if fast_beat else 2.25
                self._particles.append({"pos": 0.50, "vel": -speed_w, "color": c_p, "amp": 1.0, "w": 0.022})
                self._particles.append({"pos": 0.50, "vel": +speed_w, "color": c_p, "amp": 1.0, "w": 0.022})
                for pk in random.sample(range(n_zones), k=2):
                    self._zone_sparks[pk] = 1.0
                    self._zone_hue[pk] = (self._target_hue + random.uniform(-0.14, 0.14)) % 1.0

            if snare_hit:
                self._snare_count += 1
                self._snare_bloom = 1.0
                self._flash_hue = (self._base_hue + random.uniform(0.42, 0.58)) % 1.0
                # Reverse silk flow direction cleanly on crisp snare backbeats!
                if random.random() < 0.65:
                    self._flow_dir *= -1.0
                c_s = vivid_hsv(self._flash_hue, 0.92, 1.0)
                if section == "DROP":
                    self._snare_focus = [8, 9, 2, 8][self._snare_count % 4]
                    self._particles.append({"pos": 0.88, "vel": -1.85, "color": c_s, "amp": 0.98, "w": 0.016})
                else:
                    self._snare_focus = 8 if (self._snare_count % 2 == 0) else 9
                if self._dance_move == 1:
                    self._dance_dir *= -1

            if hat_hit:
                self._hat_side = (self._hat_side + 1) % 4
                hat_z = [0, 10, 1, 9][self._hat_side]
                if hat_z < n_zones:
                    self._hat_sparkle[hat_z] = 1.0

            # Smooth shortest-arc hue glide + lava blob motion
            hue_diff = ((self._target_hue - self._base_hue + 0.5) % 1.0) - 0.5
            self._base_hue = (self._base_hue + hue_diff * min(1.0, dt * 8.5) + dt * 0.06 * (0.4 + vocal_lvl)) % 1.0
            self._power_flash *= 0.76 ** kdt
            self._snare_bloom *= 0.72 ** kdt
            for i in range(n_zones):
                self._hat_sparkle[i] *= 0.68 ** kdt

            energy = min(1.0, kick_lvl * 0.45 + bass_lvl * 0.25 + vocal_lvl * 0.2 + snare_lvl * 0.2)
            flow_spd = (0.38 + energy * 1.35) * (1.25 if fast_beat else 1.0)
            self._flow_phase = (self._flow_phase + dt * flow_spd * self._flow_dir) % 1.0

            for blob in self._lava_blobs:
                blob["pos"] += blob["vel"] * (0.6 + energy * 1.5) * dt
                if blob["pos"] < 0.02:
                    blob["pos"] = 0.02
                    blob["vel"] = abs(blob["vel"])
                elif blob["pos"] > 0.98:
                    blob["pos"] = 0.98
                    blob["vel"] = -abs(blob["vel"])
                blob["boost"] *= 0.84 ** kdt

            alive = []
            for p in self._particles:
                p["pos"] += p["vel"] * dt
                p["amp"] *= (0.91 if section != "DROP" else 0.94) ** kdt
                if -0.15 <= p["pos"] <= 1.15 and p["amp"] > 0.08:
                    alive.append(p)
            self._particles = alive[-14:]

            # Beat-quantized runner: hops forward on every kick/snare, glides in between
            if kick_hit or snare_hit:
                self._runner_tgt += (0.20 if kick_hit else 0.12) * self._dance_dir
            self._runner_tgt += dt * 0.03 * (1.0 + energy) * self._dance_dir
            self._runner_u += (self._runner_tgt - self._runner_u) * min(1.0, dt * 14.0)
            self._runner_pos = self._runner_u % 1.0
            for i in range(n_zones):
                self._zone_sparks[i] = max(0.0, self._zone_sparks[i] * (0.74 ** kdt))
        else:
            energy = 0.5

        # --- Stereo Jump Dancer & Drone Show choreography (zone-set physics) ---
        if mode == "music_sync" and music_style in ("stereo_dance", "drone_show"):
            nzs = n_zones
            if not hasattr(self, "_zenv"):
                self._zenv = [0.0] * nzs
                self._ztau = [0.06] * nzs
                self._zhue = [0.0] * nzs
                self._form_idx = 0
                self._pp = 1
                self._sd_hue = 0.05
                self._last_side = 1
                self._cur_set = {3}
            pan = float(stems.get("pan_hit", 0.0))
            period = 60.0 / max(60, min(200, stems.get("bpm", 120)))
            for i in range(nzs):
                self._zenv[i] *= math.exp(-dt / self._ztau[i])
            if music_style == "stereo_dance":
                self.active_flow_name = "STEREO JUMP L/R"
                if kick_hit or snare_hit:
                    if abs(pan) > 0.22:
                        side = 1 if pan > 0 else -1
                    else:
                        self._pp = -self._pp
                        side = self._pp
                    self._last_side = side
                    self._sd_hue = (self._sd_hue + 0.19 + random.random() * 0.14) % 1.0
                    on = (10, 9, 8) if side > 0 else (0, 1, 2)
                    off = (0, 1, 2) if side > 0 else (10, 9, 8)
                    self._cur_set = set(on)
                    for i in off + (3, 5, 6, 7):
                        self._ztau[i] = 0.035
                        self._zenv[i] = 0.0
                    for k, i in enumerate(on):
                        self._zenv[i] = max(self._zenv[i], 1.0 - 0.10 * k)
                        self._ztau[i] = 0.20 if kick_hit else 0.13
                        self._zhue[i] = (self._sd_hue + 0.05 * k + (0.5 if (snare_hit and not kick_hit) else 0.0)) % 1.0
                    if kick_hit:
                        # touchpad = main bass light on every kick
                        self._zenv[4] = 1.0
                        self._ztau[4] = 0.22
                        self._zhue[4] = (self._sd_hue + 0.5) % 1.0
                        if section == "DROP":
                            for i in (5, 6, 7):
                                self._zenv[i] = 1.0
                                self._ztau[i] = 0.18
                                self._zhue[i] = self._sd_hue
                # Vocal melody softly bridges KB Mid (idx 3) without leaking into the off side
                if vocal_lvl > 0.42:
                    self._zenv[3] = max(self._zenv[3], min(0.88, (vocal_lvl - 0.35) * 1.4))
                    self._ztau[3] = 0.12
                    self._zhue[3] = (self._sd_hue + 0.33 + pitch * 0.25) % 1.0
                if hat_hit:
                    zs = (10, 9, 8) if self._last_side > 0 else (0, 1, 2)
                    zz = random.choice(zs)
                    self._zenv[zz] = max(self._zenv[zz], 0.95)
                    self._ztau[zz] = 0.08
                    self._zhue[zz] = (self._sd_hue + 0.5) % 1.0
            else:
                if kick_hit:
                    if section == "DROP":
                        pool = [1, 2, 3, 4, 5, 10, 11, 12]
                        self._form_idx = random.choice([p for p in pool if p != self._form_idx] or pool)
                    elif section == "VERSE":
                        pool = [0, 8, 9, 10, 13]
                        self._form_idx = random.choice([p for p in pool if p != self._form_idx] or pool)
                    else:
                        self._form_idx = (self._form_idx + 1) % len(DRONE_FORMS)
                    name, zset = DRONE_FORMS[self._form_idx]
                    self.active_flow_name = "DRONE: " + name
                    self._cur_set = set(zset)
                    self._sd_hue = (self._sd_hue + random.uniform(0.16, 0.34)) % 1.0
                    for i in range(nzs):
                        if i in zset:
                            self._zenv[i] = 1.0
                            self._ztau[i] = max(0.24, period * 0.72)
                            self._zhue[i] = (self._sd_hue + 0.04 * (i % 3) + pitch * 0.12) % 1.0
                        else:
                            self._ztau[i] = 0.03
                            self._zenv[i] = 0.0
                elif snare_hit:
                    self._sd_hue = (self._sd_hue + 0.5) % 1.0
                    for i in self._cur_set:
                        if i < nzs:
                            self._zenv[i] = 1.0
                            self._zhue[i] = (self._sd_hue + 0.02 * (i % 3)) % 1.0
                if hat_hit and self._cur_set:
                    zz = random.choice(sorted(self._cur_set))
                    if zz < nzs:
                        self._zenv[zz] = 1.0
                        self._zhue[zz] = (self._sd_hue + 0.5) % 1.0
                        self._ztau[zz] = max(self._ztau[zz], 0.09)

        # --- Per-Zone Pixel Shader Evaluation ---
        out = []
        scanner_beam = 0.5 + 0.5 * math.sin(phase_t * 2.5)

        for idx, z in enumerate(zones):
            pos = 1.0 - z["pos"] if reverse else z["pos"]

            if mode == "rainbow_wave":
                hue = (phase_t * 0.28 - pos * 0.85 * spread) % 1.0
                r, g, b = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
                col = (int(r * 255), int(g * 255), int(b * 255))

            elif mode == "chroma_comet":
                head_p = (phase_t * 0.44) % 1.0
                d = (head_p - pos) % 1.0
                if d < 0.48:
                    amp = (1.0 - d / 0.48) ** 1.9
                    hue = (phase_t * 0.2 + d * 0.65) % 1.0
                    r, g, b = colorsys.hsv_to_rgb(hue, 0.95 if d > 0.05 else 0.35, amp)
                    col = (int(r * 255), int(g * 255), int(b * 255))
                else:
                    col = (0, 0, 0)

            elif mode in ("palette_wave", "wave_lr"):
                ph = (phase_t * 0.24 - pos * 0.68 * spread) % 1.0
                shimmer = 0.72 + 0.28 * math.sin(phase_t * 2.8 - pos * 5.2)
                col = scale_rgb(sample_palette(palette, ph), shimmer)

            elif mode == "wave_rl":
                ph = (phase_t * 0.24 + pos * 0.68 * spread) % 1.0
                shimmer = 0.72 + 0.28 * math.sin(phase_t * 2.8 + pos * 5.2)
                col = scale_rgb(sample_palette(palette, ph), shimmer)

            elif mode == "center_out":
                dist = abs(pos - 0.5) * 2.0
                ph = (phase_t * 0.28 - dist * 0.78 * spread) % 1.0
                pulse = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(phase_t * 3.1 - dist * 4.2))
                col = scale_rgb(sample_palette(palette, ph), pulse)

            elif mode == "fire_ember":
                h_val = min(1.0, self._fire_heat[idx])
                c_fire = sample_palette(palette, min(0.99, h_val ** 0.9))
                col = scale_rgb(c_fire, min(1.0, h_val * 1.25))
                if self._fire_sparks[idx] > 0.15:
                    col = add_rgb(col, (255, 240, 150), self._fire_sparks[idx] * 0.85)

            elif mode == "aurora_curtain":
                c1 = math.sin(pos * 4.4 * spread - phase_t * 1.35)
                c2 = math.sin(pos * 7.2 + phase_t * 2.05) * 0.55
                curtain = max(0.0, (c1 + c2 + 0.55) / 2.1) ** 1.55
                ph = (pos * 0.55 + phase_t * 0.09 + c2 * 0.18) % 1.0
                col = scale_rgb(sample_palette(palette, ph), min(1.0, curtain * 1.35))

            elif mode == "cyber_glitch":
                if idx in self._glitch_zones:
                    col = self._glitch_zones[idx]
                else:
                    beam = (phase_t * 0.52) % 1.0
                    d = min(abs(pos - beam), 1.0 - abs(pos - beam))
                    glow = 0.16 + 0.84 * math.exp(-(d * d) / 0.032)
                    col = scale_rgb(sample_palette(palette, (pos * 0.65 - phase_t * 0.18) % 1.0), glow)

            elif mode == "ocean_tide":
                swell = 0.5 + 0.5 * math.sin(pos * 4.2 * spread - phase_t * 1.6 + 0.4 * math.sin(phase_t * 0.8))
                crest = max(0.0, (swell - 0.72) / 0.28) ** 2.0
                base = sample_palette(palette, swell * 0.78)
                col = add_rgb(scale_rgb(base, 0.18 + 0.82 * (swell ** 1.4)), (215, 252, 255), crest * 0.85)

            elif mode == "dna_helix":
                s1 = 0.5 + 0.48 * math.sin(phase_t * 2.2 + idx * 0.55)
                s2 = 0.5 - 0.48 * math.sin(phase_t * 2.2 + idx * 0.55)
                w1 = math.exp(-((pos - s1) ** 2) / 0.016)
                w2 = math.exp(-((pos - s2) ** 2) / 0.016)
                col1 = palette[0]
                col2 = palette[1] if len(palette) > 1 else (255, 0, 160)
                cross = min(w1, w2)
                col = (0, 0, 0)
                col = add_rgb(col, col1, w1)
                col = add_rgb(col, col2, w2)
                if cross > 0.35:
                    col = add_rgb(col, (255, 255, 255), cross * 0.9)

            elif mode == "supernova":
                cyc = (phase_t * 0.38) % 1.0
                dist = abs(pos - 0.5) * 2.0
                if cyc < 0.55:
                    # Implosion from edges (1.0) into core (0.0)
                    ring = 1.0 - (cyc / 0.55)
                    w = math.exp(-((dist - ring) ** 2) / 0.025)
                    col = scale_rgb(sample_palette(palette, dist * 0.6), w)
                elif cyc < 0.66:
                    # Core compression flash
                    core_w = math.exp(-(dist * dist) / 0.04)
                    col = lerp_rgb(palette[0], (255, 255, 255), core_w)
                    col = scale_rgb(col, core_w)
                else:
                    # High-velocity shockwave explosion outward!
                    ring = (cyc - 0.66) / 0.34 * 1.25
                    w = math.exp(-((dist - ring) ** 2) / 0.032)
                    col = add_rgb(scale_rgb(sample_palette(palette, (ring + dist) % 1.0), w), (255, 255, 255), w * 0.35)

            elif mode == "meteor_rain":
                col = (0, 0, 0)
                for m in self._meteors:
                    # Signed distance behind meteor head
                    behind = (m["pos"] - pos) if m["vel"] > 0 else (pos - m["pos"])
                    if -0.04 <= behind <= m["len"]:
                        if behind <= 0.035:
                            col = add_rgb(col, (255, 255, 255), 0.95)
                        else:
                            tail = max(0.0, 1.0 - behind / m["len"]) ** 1.8
                            col = add_rgb(col, m["col"], tail)

            elif mode == "radar_sweep":
                sweep_p = self._prev_radar_pos
                d = (sweep_p - pos) % 1.0
                beam_w = math.exp(-(d * d) / 0.008) if d < 0.25 else 0.0
                col = scale_rgb(palette[0], beam_w * 0.75)
                if self._radar_blips[idx] > 0.08:
                    col = add_rgb(col, (180, 255, 220), self._radar_blips[idx])

            elif mode == "fireplace":
                flicker = (
                    0.52
                    + 0.25 * math.sin(phase_t * 5.3 + idx * 1.7)
                    + 0.15 * math.sin(phase_t * 11.7 - idx * 2.3)
                    + 0.08 * math.cos(phase_t * 17.1 + idx * 0.9)
                )
                flicker = max(0.08, min(1.0, flicker))
                edge_dim = 1.0 - 0.35 * abs(pos - 0.5)
                col = scale_rgb(sample_palette(palette, flicker * 0.85), flicker * edge_dim)

            elif mode == "plasma":
                v = (
                    math.sin(pos * 5.0 * spread + phase_t * 1.9)
                    + math.sin(pos * 3.1 - phase_t * 2.7)
                    + math.cos((pos - 0.5) * 4.2 + phase_t * 1.3)
                ) / 6.0 + 0.5
                col = sample_palette(palette, v % 1.0)

            elif mode == "prism":
                hue = (pos * 0.9 * spread + math.sin(phase_t * 1.4) * 0.25 + phase_t * 0.14) % 1.0
                r, g, b = colorsys.hsv_to_rgb(hue, 0.95, 1.0)
                col = (int(r * 255), int(g * 255), int(b * 255))

            elif mode == "heartbeat":
                cyc = (phase_t * 0.88) % 1.0
                dist = abs(pos - 0.5) * 0.22
                t_del = (cyc - dist) % 1.0
                b1 = math.exp(-((t_del - 0.16) ** 2) / 0.0032)
                b2 = math.exp(-((t_del - 0.33) ** 2) / 0.0048) * 0.78
                pulse = min(1.0, 0.05 + b1 + b2)
                base_c = palette[2] if z["group"] == "logo" else palette[0]
                col = scale_rgb(base_c, pulse)

            elif mode == "scanner":
                dist = abs(pos - scanner_beam)
                hit = math.exp(-(dist * dist) / (0.012 * max(0.4, spread)))
                self._scanner_afterglow[idx] = max(hit, self._scanner_afterglow[idx] * 0.78)
                glow = self._scanner_afterglow[idx]
                base_c = sample_palette(palette, phase_t * 0.08)
                col = scale_rgb(base_c, glow)
                if hit > 0.82:
                    col = add_rgb(col, (255, 220, 220), (hit - 0.82) * 2.2)

            elif mode == "dual_comet":
                c1 = (phase_t * 0.45) % 1.0
                c2 = (1.0 - phase_t * 0.45) % 1.0
                d1 = min(abs(pos - c1), 1.0 - abs(pos - c1))
                d2 = min(abs(pos - c2), 1.0 - abs(pos - c2))
                w1 = math.exp(-(d1 * d1) / 0.015)
                w2 = math.exp(-(d2 * d2) / 0.015)
                col1 = palette[0]
                col2 = palette[2] if len(palette) > 2 else palette[-1]
                col = (0, 0, 0)
                col = add_rgb(col, col1, w1)
                col = add_rgb(col, col2, w2)
                clash = min(w1, w2)
                if clash > 0.35:
                    col = add_rgb(col, (255, 255, 255), clash)

            elif mode == "matrix_wave":
                drop = self._matrix_drops[idx]
                amp = (1.0 - drop) ** 2.2
                lead_white = max(0.0, 1.0 - drop * 9.0)
                col = (int(15 * amp + 190 * lead_white), int(255 * amp), int(75 * amp + 180 * lead_white))

            elif mode == "spectrum_breath":
                hue = (phase_t * 0.12) % 1.0
                pulse = 0.08 + 0.92 * ((0.5 + 0.5 * math.sin(phase_t * 2.1)) ** 1.5)
                r, g, b = colorsys.hsv_to_rgb(hue, 1.0, pulse)
                col = (int(r * 255), int(g * 255), int(b * 255))

            elif mode in ("breathing", "cycle"):
                if mode == "breathing":
                    pulse = 0.06 + 0.94 * ((0.5 + 0.5 * math.sin(phase_t * 2.1)) ** 1.5)
                    col = scale_rgb(sample_palette(palette, phase_t * 0.10), pulse)
                else:
                    col = sample_palette(palette, phase_t * 0.16)

            elif mode == "twinkle":
                v = self._twinkle_val[idx]
                base_c = sample_palette(palette, self._twinkle_col[idx])
                col = add_rgb(scale_rgb(base_c, v), (255, 255, 255), max(0.0, (v - 0.78) * 1.8))

            elif mode == "thunder":
                f = self._thunder_flash[idx]
                storm_bg = 0.10 + 0.12 * math.sin(phase_t * 1.1 + pos * 3.0)
                ambient = scale_rgb(sample_palette(palette, pos * 0.5 + phase_t * 0.04), storm_bg)
                col = add_rgb(ambient, (235, 245, 255), f)

            elif mode == "police":
                step = int(phase_t * 7.5) % 6
                is_left = pos < 0.5
                if step in (0, 2):
                    col = (255, 0, 24) if is_left else (0, 0, 0)
                elif step in (3, 5):
                    col = (0, 0, 0) if is_left else (0, 55, 255)
                elif step == 1 and z["group"] == "logo":
                    col = (255, 255, 255)
                else:
                    col = (0, 0, 0)

            elif mode == "screen_ambilight":
                if ambilight_colors and idx < len(ambilight_colors):
                    col = ambilight_colors[idx]
                else:
                    col = sample_palette(palette, pos)

            elif mode == "sys_telemetry":
                cpu = (telemetry or {}).get("cpu", 25.0) / 100.0
                ram = (telemetry or {}).get("ram", 45.0) / 100.0
                ac = (telemetry or {}).get("ac", True)
                if z["group"] in ("logo", "power"):
                    p_ac = 0.55 + 0.45 * math.sin(phase_t * (4.0 if cpu > 0.7 else 2.0))
                    c_logo = (0, 255, 163) if ac else (250, 204, 21)
                    col = scale_rgb(c_logo, p_ac)
                elif z["group"] == "chassis":
                    c_ram = sample_palette([(0, 229, 255), (139, 92, 246), (255, 0, 80)], min(0.99, ram))
                    col = scale_rgb(c_ram, 0.45 + 0.55 * ram)
                else:
                    kb_pos = {1: 0.10, 2: 0.32, 3: 0.55, 8: 0.78, 9: 0.96}.get(idx, pos)
                    c_heat = sample_palette([(0, 255, 163), (0, 229, 255), (250, 204, 21), (255, 80, 0), (255, 0, 45)], min(0.99, kb_pos * 0.5 + cpu * 0.6))
                    col = c_heat if kb_pos <= max(0.15, cpu) else scale_rgb(c_heat, 0.06)

            elif mode == "music_sync":
                b_val = bands_10[min(len(bands_10) - 1, idx)] if bands_10 else bass
                if section == "SILENT":
                    col = (0, 0, 0)

                elif music_style == "cinematic_lava":
                    # ==================================================================
                    # SIGNALRGB LAVA FLOW + BEAT-RANDOM COLOR & 7 AUTO-FLOW CHOREOGRAPHY
                    # ==================================================================
                    fm = self._flow_mode

                    if z["group"] == "power":
                        # ALIENHEAD POWER BUTTON: Vivid lava heart, flashes bright on every beat!
                        p_hue = (self._base_hue + self._beat_pop * 0.12 + pitch * 0.10) % 1.0
                        p_val = min(1.0, 0.34 + energy * 0.40 + kick_on * 0.85 + self._snare_bloom * 0.40)
                        p_sat = max(0.74, 0.98 - self._beat_pop * 0.22)
                        col = vivid_hsv(p_hue, p_sat, p_val)

                    else:
                        if fm == 0:
                            # FLOW 0: LIQUID LAVA METABALLS (Organic buoyant multi-hue blobs across keyboard!)
                            r_acc, g_acc, b_acc = 0.0, 0.0, 0.0
                            ambient_h = (self._base_hue + pos * 0.22 + pitch * 0.15) % 1.0
                            amb = vivid_hsv(ambient_h, 0.96, 0.18 + vocal_lvl * 0.22)
                            r_acc, g_acc, b_acc = float(amb[0]), float(amb[1]), float(amb[2])
                            for blob in self._lava_blobs:
                                d = pos - blob["pos"]
                                rad = blob["radius"] * (0.85 + energy * 0.8 + blob["boost"] * 0.7)
                                w = math.exp(-(d * d) / max(0.008, rad)) * (0.55 + energy * 0.55 + blob["boost"] * 0.45)
                                bh = (self._base_hue + blob["hue_off"] + pitch * 0.18) % 1.0
                                bc = vivid_hsv(bh, 0.95, min(1.0, w))
                                r_acc = min(255.0, r_acc + bc[0] * 0.92)
                                g_acc = min(255.0, g_acc + bc[1] * 0.92)
                                b_acc = min(255.0, b_acc + bc[2] * 0.92)
                            col = (int(r_acc), int(g_acc), int(b_acc))

                        elif fm == 1:
                            # FLOW 1: BI-DIRECTIONAL SILK RIBBON TIDE (Reverses & morphs hue on beats!)
                            wave = 0.5 + 0.5 * math.sin((pos * 1.15 - self._flow_phase) * 2.0 * math.pi)
                            h = (self._base_hue + pos * 0.36 + wave * 0.18) % 1.0
                            v = min(1.0, (0.20 + 0.80 * (wave ** 1.35)) * (0.48 + energy * 0.75))
                            col = vivid_hsv(h, 0.95, v)

                        elif fm == 2:
                            # FLOW 2: SUPERNOVA CENTER SURGE (Radiates vivid waves from Power/Mid outward!)
                            dist = abs(pos - 0.5) * 2.0
                            surge = 0.5 + 0.5 * math.sin((dist * 0.9 - self._flow_phase * 1.4) * 2.0 * math.pi)
                            h = (self._base_hue + dist * 0.42) % 1.0
                            v = min(1.0, (0.16 + 0.84 * (surge ** 1.6)) * (0.45 + energy * 0.85))
                            col = vivid_hsv(h, 0.96, v)

                        elif fm == 3:
                            # FLOW 3: PRISM COMET DUEL (Opposing jewel comets colliding across keyboard!)
                            c1 = self._flow_phase % 1.0
                            c2 = (1.0 - self._flow_phase) % 1.0
                            w1 = math.exp(-((min(abs(pos - c1), 1.0 - abs(pos - c1))) ** 2) / 0.022)
                            w2 = math.exp(-((min(abs(pos - c2), 1.0 - abs(pos - c2))) ** 2) / 0.022)
                            col1 = vivid_hsv(self._base_hue, 0.96, min(1.0, w1 * (0.55 + energy * 0.7)))
                            col2 = vivid_hsv(self._accent_hue, 0.96, min(1.0, w2 * (0.55 + energy * 0.7)))
                            col = add_rgb(col1, col2, 1.0)

                        elif fm == 4:
                            # FLOW 4: MELODIC AURORA WATERFALL (Steered smoothly by Vocal Pitch & Bass!)
                            c_wave = 0.5 + 0.5 * math.sin(pos * 4.5 - phase_t * 2.1 + pitch * 3.2)
                            h = (self._base_hue + pitch * 0.35 + pos * 0.28) % 1.0
                            v = min(1.0, (0.22 + 0.78 * (c_wave ** 1.4)) * (0.42 + vocal_lvl * 0.65 + bass_lvl * 0.45))
                            col = vivid_hsv(h, 0.94, v)

                        elif fm == 5:
                            # FLOW 5: SPLIT-WAVE CLASH (Left & Right keyboard halves trade beat-locked neon waves!)
                            left_active = ((self._kick_count + self._snare_count) % 2 == 0)
                            is_left = (pos < 0.49)
                            h = self._base_hue if is_left else self._accent_hue
                            wave_v = 0.75 + 0.25 * math.sin(pos * 6.0 - phase_t * 4.0)
                            amp = (0.55 + energy * 0.65) if (is_left == left_active) else (0.18 + vocal_lvl * 0.25)
                            col = vivid_hsv(h, 0.96, min(1.0, wave_v * amp))

                        else:
                            # FLOW 6: STARBURST CASCADE (Fast beat multi-hue dancing sparks + flowing underglow!)
                            base_glow = vivid_hsv((self._base_hue + pos * 0.3) % 1.0, 0.96, 0.20 + vocal_lvl * 0.25)
                            sp_c = vivid_hsv(self._zone_hue[idx], 0.92, min(1.0, self._zone_sparks[idx] * (0.65 + energy * 0.6)))
                            col = add_rgb(base_glow, sp_c, 1.0)

                        # Layer clean instrument accents & travelling beat waves on top of the flowing bed:
                        # 1) Travelling Kick Shockwaves (clean saturated jewel crest)
                        for p in self._particles:
                            d = abs(pos - p["pos"])
                            hw = math.exp(-(d * d) / p["w"]) * p["amp"]
                            if hw > 0.10:
                                col = add_rgb(col, p["color"], hw * 0.68)

                        # 2) Crisp Complementary Snare Bloom on Keyboard Right/Left focus (clean, never muddy!)
                        if self._snare_bloom > 0.14 and idx in (self._snare_focus, 8 if self._snare_focus == 9 else 9):
                            w_s = self._snare_bloom * (0.85 if idx == self._snare_focus else 0.45)
                            col = lerp_rgb(col, vivid_hsv(self._flash_hue, 0.85, 1.0), min(0.88, w_s))

                        # 3) Crisp Hi-Hat Shimmer on Outer Tron Strips & Edge Keys
                        if self._hat_sparkle[idx] > 0.12:
                            col = lerp_rgb(col, vivid_hsv((self._accent_hue + 0.12) % 1.0, 0.72, 1.0), min(0.85, self._hat_sparkle[idx]))

                        # 4) Global beat-brightness punch + Lower Lights (Pad + L/R Strips) locked to beat & motion!
                        if idx in (0, 4, 10):
                            beat_p = max(kick_on, snare_on * 0.82)
                            if beat_p > 0.10:
                                lb_hue = self._base_hue if idx == 4 else (self._base_hue + (0.08 if idx == 0 else -0.08)) % 1.0
                                lb_col = vivid_hsv(lb_hue, max(0.76, 0.96 - self._beat_pop * 0.20), min(1.0, 0.30 + beat_p * 0.95))
                                col = lerp_rgb(col, lb_col, min(0.92, beat_p * 0.85))
                        elif self._beat_pop > 0.15:
                            col = add_rgb(col, vivid_hsv(self._base_hue, 0.80, 1.0), self._beat_pop * 0.42)

                elif music_style in ("stereo_dance", "drone_show"):
                    zv = self._zenv[idx] if hasattr(self, "_zenv") else 0.0
                    col = vivid_hsv(self._zhue[idx], 0.96, min(1.0, zv * 1.08)) if zv > 0.04 else (0, 0, 0)

                elif music_style == "smart_orchestra":
                    # Flowing ambient silk underglow (18%) + 5 isolated instrument stems + Power Button!
                    col = vivid_hsv((self._base_hue + pos * 0.32) % 1.0, 0.96, min(0.24, 0.08 + energy * 0.20))
                    if idx in (5, 6, 7):
                        # POWER BUTTON (5), LOGO (6) & LID (7) -> Kick Drum Core + Beat Color Shift!
                        c_k_dyn = vivid_hsv(self._base_hue, 0.95, 1.0)
                        k_amp = min(1.0, kick_on * 0.92 + (kick_lvl ** 1.5) * 0.58 + (self._power_flash * 0.4 if idx == 5 else 0.0) + 0.14 * (1.0 - bphase) ** 2)
                        if k_amp > 0.08:
                            col = add_rgb(col, c_k_dyn, k_amp)
                    elif idx in (1, 2):
                        bass_focus = 1 if pitch < 0.42 else 2
                        weight = 1.0 if idx == bass_focus else 0.42
                        b_amp = min(1.0, (bass_lvl ** 1.3) * 1.15 * weight)
                        if b_amp > 0.08:
                            col = add_rgb(col, vivid_hsv((self._base_hue + 0.16) % 1.0, 0.95, 1.0), b_amp)
                    elif idx in (3, 4):
                        c_voc = vivid_hsv((self._accent_hue + pitch * 0.32) % 1.0, 0.94, 1.0)
                        v_weight = 1.0 if idx == 3 else 0.72
                        v_amp = min(1.0, (vocal_lvl ** 1.25) * 1.15 * v_weight)
                        if v_amp > 0.07:
                            col = add_rgb(col, c_voc, v_amp)
                        if idx == 4 and kick_on > 0.35:
                            col = add_rgb(col, vivid_hsv(self._base_hue, 0.95, 1.0), kick_on * 0.55)
                    elif idx in (8, 9):
                        is_focus = (idx == self._snare_focus)
                        s_amp = min(1.0, snare_on * (1.0 if is_focus else 0.42) + (snare_lvl ** 1.5) * (0.68 if is_focus else 0.25))
                        if s_amp > 0.07:
                            col = add_rgb(col, vivid_hsv(self._flash_hue, 0.90, 1.0), s_amp)
                        if idx == 8 and pitch > 0.58 and vocal_lvl > 0.22:
                            col = add_rgb(col, vivid_hsv((self._accent_hue + 0.28) % 1.0, 0.94, 1.0), (pitch - 0.58) * vocal_lvl * 1.6)
                    elif idx in (0, 10):
                        hat_target = 0 if (self._hat_side % 2 == 0) else 10
                        h_weight = 1.0 if idx == hat_target else 0.30
                        h_amp = min(1.0, hat_on * 1.05 * h_weight + (hat_lvl ** 1.45) * 0.68 * h_weight)
                        if h_amp > 0.06:
                            col = add_rgb(col, vivid_hsv((self._accent_hue + 0.15) % 1.0, 0.80, 1.0), h_amp)
                    for p in self._particles:
                        d = abs(pos - p["pos"])
                        hit_w = math.exp(-(d * d) / p["w"]) * p["amp"]
                        if hit_w > 0.08:
                            col = add_rgb(col, p["color"], hit_w * 0.80)

                elif music_style == "piano_pitch":
                    col = (0, 0, 0)
                    if idx in (1, 2, 3, 8, 9):
                        kb_order = {1: 0.05, 2: 0.28, 3: 0.52, 8: 0.76, 9: 0.96}
                        dist = abs(kb_order[idx] - pitch)
                        spot = math.exp(-(dist * dist) / 0.038) * min(1.0, 0.22 + (vocal_lvl * 0.85 + bass_lvl * 0.45) * 1.25)
                        hue = (self._base_hue + pitch * 0.55) % 1.0
                        col = vivid_hsv(hue, 0.95, min(1.0, spot))
                        if snare_on > 0.35 and idx in (8, 9):
                            col = lerp_rgb(col, vivid_hsv(self._flash_hue, 0.82, 1.0), snare_on * 0.75)
                    elif idx in (4, 5, 6, 7):
                        col = vivid_hsv(self._base_hue, 0.95, min(1.0, kick_on * 0.95 + (kick_lvl ** 1.5) * 0.50))
                    else:
                        hat_target = 0 if (self._hat_side % 2 == 0) else 10
                        col = vivid_hsv(self._accent_hue, 0.85, min(1.0, (hat_on + hat_lvl * 0.5) * (1.0 if idx == hat_target else 0.25)))
                elif music_style == "ai_choreo":
                    # BEAT DANCER v7: every move is locked to the beat grid and mapped to the right instrument zones
                    mv = self._dance_move
                    tri = 1.0 - abs(2.0 * bphase - 1.0)
                    ek, es, eh = self._env_k, self._env_s, self._env_h
                    in_center = idx in (4, 5, 6, 7)
                    in_left = idx in (1, 2)
                    in_right = idx in (8, 9)
                    in_strip = idx in (0, 10)
                    if mv == 0:
                        # BEAT RUNNER: hops one step per kick/snare, comet trail behind it
                        d = (pos - self._runner_pos) % 1.0 if self._dance_dir > 0 else (self._runner_pos - pos) % 1.0
                        trail = math.exp(-((1.0 - d) ** 2) / 0.06) if d > 0.40 else 0.0
                        head = math.exp(-(d * d) / 0.022)
                        lvl = min(1.0, (head + trail * 0.6) * (0.30 + 0.70 * max(ek, es) + energy * 0.25))
                        col = vivid_hsv((self._target_hue + pos * 0.30) % 1.0, 0.97, lvl)
                        if in_center and ek > 0.2:
                            col = add_rgb(col, vivid_hsv(self._target_hue, 0.84, 1.0), ek * 0.95)
                    elif mv == 1:
                        # PHASE SWEEP: beam crosses the laptop exactly once per beat, kick flares the core
                        dist = abs(pos - tri)
                        lvl = math.exp(-(dist * dist) / 0.022) * (0.35 + 0.65 * max(ek, es))
                        col = vivid_hsv((self._base_hue + tri * 0.35) % 1.0, 0.96, lvl)
                        if in_center:
                            col = add_rgb(col, vivid_hsv(self._target_hue, 0.95, 1.0), ek * 0.8)
                    elif mv == 2:
                        # INSTRUMENT CHECKERBOARD: odd/even flip on each kick & snare
                        is_odd = (idx % 2 == 1)
                        active_odd = ((self._kick_count + self._snare_count) % 2 == 1)
                        trig = max(ek, es)
                        lvl = min(1.0, trig * 1.05) if (is_odd == active_odd) else trig * 0.12
                        col = vivid_hsv((self._club_phase + (0.5 if is_odd else 0.0)) % 1.0, 0.97, lvl)
                    elif mv == 3:
                        # INSTRUMENT STAGE: kick=core, bass=left, melody=mid (pitch colour), snare=right, hats=strips
                        col = scale_rgb(c_bass, 0.04)
                        if in_center:
                            amp = min(1.0, ek + kick_lvl * 0.30 + (0.18 * tri if idx == 5 else 0.0))
                            col = add_rgb(col, c_kick, amp)
                        elif in_left:
                            amp = min(1.0, (bass_lvl ** 1.2) * 1.1 + ek * 0.25)
                            col = add_rgb(col, c_bass, amp * (1.0 if idx == 2 else 0.8))
                        elif idx == 3:
                            amp = min(1.0, (vocal_lvl ** 1.15) * 1.25)
                            col = add_rgb(col, lerp_rgb(c_voc_lo, c_voc_hi, pitch), amp)
                        elif in_right:
                            amp = min(1.0, es + snare_lvl * 0.35)
                            col = add_rgb(col, c_snare, amp * (1.0 if idx == self._snare_focus else 0.55))
                        elif in_strip:
                            side = 0 if (self._hat_side % 2 == 0) else 10
                            amp = min(1.0, eh + hat_lvl * 0.45)
                            col = add_rgb(col, c_hat, amp * (1.0 if idx == side else 0.35))
                    elif mv == 4:
                        col = (0, 0, 0)
                        for p in self._particles:
                            w = math.exp(-((pos - p["pos"]) ** 2) / 0.016) * p["amp"]
                            col = add_rgb(col, p["color"], w)
                        if in_center:
                            col = add_rgb(col, vivid_hsv(self._base_hue, 0.95, 1.0), ek * 0.6)
                        if in_strip:
                            col = add_rgb(col, vivid_hsv(self._accent_hue, 0.8, 1.0), eh * 0.7)
                    else:
                        # CONVERGE: twin comets rush from the edges to the centre once per beat
                        a_ = 0.5 * bphase
                        d1, d2 = abs(pos - a_), abs(pos - (1.0 - a_))
                        lvl = (math.exp(-(d1 * d1) / 0.020) + math.exp(-(d2 * d2) / 0.020)) * (0.35 + 0.65 * max(ek, es, 0.2))
                        col = vivid_hsv((pos * 0.5 + self._club_phase) % 1.0, 0.97, min(1.0, lvl))
                        if in_center:
                            col = add_rgb(col, vivid_hsv(self._target_hue, 0.85, 1.0), ek * 1.0)
                    # Lower Tron Strips + Pad get crisp beat-synchronized punch matching the dance color
                    if idx in (0, 4, 10) and max(ek, es) > 0.18:
                        bp = max(ek, es * 0.85)
                        col = lerp_rgb(col, vivid_hsv(self._target_hue, max(0.76, 0.95 - self._beat_pop * 0.20), 1.0), min(0.96, bp * 0.95))
                elif music_style == "spectre_pulse":
                    col = (0, 0, 0)
                    beat_core = min(1.0, kick_on * 1.15 + kick_lvl * 0.45)
                    if idx in (4, 5, 6, 7):
                        col = vivid_hsv(self._base_hue, max(0.76, 0.96 - self._beat_pop * 0.20), beat_core)
                    elif idx in (0, 10):
                        # Lower side strips lock on beat + ride the outer ring crest
                        st_amp = min(1.0, max(kick_on * 0.92, snare_on * 0.85, hat_on * 0.65))
                        col = vivid_hsv((self._base_hue + 0.14) % 1.0, max(0.78, 0.95 - self._beat_pop * 0.18), st_amp)
                    for p in self._particles:
                        w = math.exp(-((pos - p["pos"]) ** 2) / 0.024) * p["amp"]
                        c_ring = vivid_hsv((self._base_hue + abs(pos - 0.5) * 0.35) % 1.0, 0.92, min(1.0, w * 1.25))
                        col = add_rgb(col, c_ring, 1.0)
                elif music_style == "freq_rainbow":
                    hue = (self._base_hue + idx / max(1, n_zones) * 0.85) % 1.0
                    clean_b = max(0.0, (b_val - 0.06) / 0.94)
                    lvl = min(1.0, (clean_b ** 1.15) * 1.35)
                    col = vivid_hsv(hue, 0.96, lvl)
                elif music_style == "vu_meter":
                    vu = min(1.0, kick_lvl * 0.5 + bass_lvl * 0.3 + vocal_lvl * 0.25 + kick_on * 0.25)
                    dist = abs(pos - 0.5) * 2.0
                    lit = 1.0 if dist <= vu else max(0.0, 1.0 - (dist - vu) * 4.5)
                    col = vivid_hsv((self._base_hue + dist * 0.38) % 1.0, 0.96, lit)
                elif music_style == "bass_shockwave":
                    col = (0, 0, 0)
                    # Bass Core: Pad (Touchpad) + Power + Logo + Lid flash TOGETHER bright on every beat!
                    core_v = min(1.0, kick_on * 1.20 + (kick_lvl ** 1.2) * 0.45 + snare_on * 0.30)
                    core_sat = max(0.74, 0.96 - self._beat_pop * 0.22)
                    if idx in (4, 5, 6, 7):
                        col = vivid_hsv(self._base_hue, core_sat, core_v)
                    elif idx in (0, 10):
                        # Lower Tron Strips: instant beat-accurate flash matching core color + snare/motion pop!
                        strip_v = min(1.0, max(kick_on * 1.10, snare_on * 0.95) + kick_lvl * 0.25)
                        col = vivid_hsv(self._base_hue, core_sat, strip_v)
                    # High-velocity blast wave across keyboard matching core hue
                    for p in self._particles:
                        w = math.exp(-((pos - p["pos"]) ** 2) / 0.026) * p["amp"]
                        col = add_rgb(col, vivid_hsv((self._base_hue + abs(pos - 0.5) * 0.18) % 1.0, 0.90, min(1.0, w * 1.30)), 1.0)
                    # Snare crisp highlight on right/left keys so every backbeat also sparkles cleanly
                    if snare_on > 0.25 and idx in (2, 3, 8, 9):
                        col = add_rgb(col, vivid_hsv(self._flash_hue, 0.85, snare_on * 0.75), 0.85)
                elif music_style == "club_strobe":
                    trig = max(kick_on, snare_on * 0.9)
                    base_c = sample_palette(palette, (self._club_phase + (0.45 if pos >= 0.5 else 0.0)) % 1.0)
                    side_match = (pos < 0.5 and self._kick_count % 2 == 0) or (pos >= 0.5 and self._kick_count % 2 == 1)
                    col = scale_rgb(base_c, min(1.0, trig * (1.0 if side_match else 0.25) + vocal_lvl * 0.18))
                else:
                    lvl = min(1.0, 0.12 + (bass_lvl * 0.45 + vocal_lvl * 0.55) * 0.88)
                    base_c = sample_palette([(255, 145, 90), (192, 132, 252), (45, 212, 191)], phase_t * 0.07 + pos * 0.4 + pitch * 0.25)
                    col = scale_rgb(base_c, lvl)

            elif mode == "reactive_type":
                heat = zone_heat[idx] if idx < len(zone_heat) else 0.0
                if typing_style == "neon_rand" and typing_zone_hues and idx < len(typing_zone_hues):
                    r, g, b = colorsys.hsv_to_rgb(typing_zone_hues[idx], 0.95, 1.0)
                    col = lerp_rgb(typing_base, (int(r * 255), int(g * 255), int(b * 255)), heat)
                else:
                    col = lerp_rgb(typing_base, typing_ripple, heat)

            elif mode == "static":
                col = preset.get("color", palette[0])

            else:
                col = sample_palette(palette, (phase_t * 0.2 + pos) % 1.0)

            if contrast_gamma > 1.02 and mode not in ("static", "music_sync"):
                col = apply_contrast(col, contrast_gamma)

            out.append(col)

        return out
