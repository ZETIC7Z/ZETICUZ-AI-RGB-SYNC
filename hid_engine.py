import collections
import colorsys
import ctypes
from ctypes import wintypes
import math
import os
import random
import threading
import time
import numpy as np
from PIL import ImageGrab
import pyaudiowpatch as pyaudio

from effects import ALIENWARE_17R3_ZONES, EffectRenderer


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", wintypes.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


def find_alienfx_hid_path() -> str | None:
    setupapi = ctypes.windll.setupapi
    hid = ctypes.windll.hid
    hid_guid = GUID()
    hid.HidD_GetHidGuid(ctypes.byref(hid_guid))
    setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
    h_info = setupapi.SetupDiGetClassDevsW(ctypes.byref(hid_guid), None, None, 0x02 | 0x10)
    if not h_info:
        return None
    found = None
    idx = 0
    try:
        while True:
            iface = SP_DEVICE_INTERFACE_DATA()
            iface.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
            if not setupapi.SetupDiEnumDeviceInterfaces(
                ctypes.c_void_p(h_info), None, ctypes.byref(hid_guid), idx, ctypes.byref(iface)
            ):
                break
            idx += 1
            req = wintypes.DWORD(0)
            setupapi.SetupDiGetDeviceInterfaceDetailW(
                ctypes.c_void_p(h_info), ctypes.byref(iface), None, 0, ctypes.byref(req), None
            )
            if req.value <= 0:
                continue
            buf = ctypes.create_string_buffer(req.value)
            ctypes.cast(buf, ctypes.POINTER(wintypes.DWORD))[0] = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if setupapi.SetupDiGetDeviceInterfaceDetailW(
                ctypes.c_void_p(h_info), ctypes.byref(iface), buf, req.value, None, None
            ):
                path = ctypes.wstring_at(ctypes.addressof(buf) + 4)
                if "vid_187c" in path.lower():
                    found = path
                    break
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(ctypes.c_void_p(h_info))
    return found


# Map Windows Virtual Key codes to physical Alienware 17 R3 zone indices (0..9)
VK_LEFT = {
    0x1B, 0x70, 0x71, 0x72, 0x73,
    0xC0, 0x31, 0x32, 0x33, 0x34,
    0x09, 0x51, 0x57, 0x45, 0x52,
    0x14, 0x41, 0x53, 0x44, 0x46,
    0xA0, 0x10, 0x5A, 0x58, 0x43,
    0xA2, 0x11, 0x5B, 0xA4, 0x12,
}
VK_MID = {
    0x74, 0x75, 0x76, 0x77,
    0x35, 0x36, 0x37, 0x38,
    0x54, 0x59, 0x55, 0x49,
    0x47, 0x48, 0x4A, 0x4B,
    0x56, 0x42, 0x4E, 0x4D,
    0x20,
}
VK_RIGHT = {
    0x78, 0x79, 0x7A, 0x7B,
    0x39, 0x30, 0xBD, 0xBB, 0x08,
    0x4F, 0x50, 0xDB, 0xDD, 0xDC,
    0x4C, 0xBA, 0xDE, 0x0D,
    0xBC, 0xBE, 0xBF, 0xA1,
    0xA5, 0xA3, 0x25, 0x26, 0x27, 0x28,
}
VK_NUMPAD = {
    0x90, 0x6F, 0x6A, 0x6D, 0x6B, 0x6E,
    0x60, 0x61, 0x62, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69,
    0x2D, 0x2E, 0x24, 0x23, 0x21, 0x22,
}


def vk_to_zone_idx(vk: int) -> int:
    if vk in VK_LEFT:
        return 2
    if vk in VK_MID:
        return 3
    if vk in VK_RIGHT:
        return 8
    if vk in VK_NUMPAD:
        return 9
    return 1


class AudioSyncAnalyzer:
    """
    High-Resolution Multi-Instrument SuperFlux DSP Analyzer (WASAPI Loopback).
    Isolates 5 musical stems in real time (~11 ms hop, ~10.8 Hz FFT bin precision):
      - KICK   (38 - 110 Hz)   + SuperFlux Kick Onset
      - BASS   (110 - 260 Hz)  groove envelope
      - VOCAL  (320 - 2200 Hz) harmonic melody + Mel Pitch Centroid (0..1)
      - SNARE  (1400 - 4200 Hz broadband crack) + SuperFlux Snare Onset
      - HIHAT  (5000 - 13500 Hz HFC) + SuperFlux Hi-Hat Onset
    Plus Adaptive AGC, BPM tempo tracker, and Song Section AI Director (SILENT / VERSE / GROOVE / DROP).
    """

    def __init__(self):
        self.enabled = False
        self.sensitivity = 1.5
        self.bass = 0.0
        self.mid = 0.0
        self.treble = 0.0
        self.beat = 0.0

        # 5-Instrument Stem Levels & Onsets (0.0 .. 1.0)
        self.kick = 0.0
        self.kick_onset = 0.0
        self.bass_stem = 0.0
        self.vocal = 0.0
        self.snare = 0.0
        self.snare_onset = 0.0
        self.hihat = 0.0
        self.hihat_onset = 0.0
        self.pitch = 0.5
        self.bpm = 120
        self.section = "SILENT"

        self.bands_10 = [0.0] * len(ALIENWARE_17R3_ZONES)
        self.bars_16 = [0.0] * 16
        self.active_device_name = "Idle"

        self._stop = threading.Event()
        self._thread = None
        self._demo_playing = False

        # Internal DSP state
        self._fft_rate = 0
        self._fft_n = 4096
        self._ring = np.zeros(4096, dtype=np.float32)
        self._window = np.hanning(4096).astype(np.float32)
        self._freqs = np.fft.rfftfreq(4096, 1.0 / 44100.0)
        self._preemph = np.ones_like(self._freqs, dtype=np.float32)

        self._prev_log_kick = 0.0
        self._prev_log_snare = 0.0
        self._prev_log_hat = 0.0

        self._flux_hist_kick = collections.deque([0.0] * 28, maxlen=28)
        self._flux_hist_snare = collections.deque([0.0] * 28, maxlen=28)
        self._flux_hist_hat = collections.deque([0.0] * 28, maxlen=28)

        # Adaptive AGC peak trackers per stem (with sensible floors so background hiss stays 0)
        self._agc_peaks = {
            "kick": 0.6,
            "bass": 0.5,
            "vocal": 0.45,
            "snare": 0.35,
            "hihat": 0.25,
            "bar": 0.45,
        }

        self._last_kick_t = 0.0
        self._last_snare_t = 0.0
        self._last_hat_t = 0.0
        self._kick_times = collections.deque(maxlen=10)
        self._energy_short = 0.0
        self._energy_long = 0.05
        self._silent_frames = 30

        # --- v7.0 timing core: event counters, beat-grid PLL, latency-compensated history ---
        self.kick_n = self.snare_n = self.hihat_n = 0
        self.kick_v = self.snare_v = self.hihat_v = 1.0
        self._fpk = {"k": 0.05, "s": 0.05, "h": 0.05}
        self._grid_t0 = 0.0
        self._grid_miss = 0
        self._hist = collections.deque(maxlen=700)
        self._hist_lock = threading.Lock()
        self._last_target = 0.0
        self.sync_delay_ms = 0
        self.sync_is_default = True
        self.device_offsets: dict = {}
        self._probed_default_name: str | None = None
        self.pan = 0.0
        self.pan_hit = 0.0
        self._l_env = 0.0
        self._r_env = 0.0
        self._probe_thread = None

    @staticmethod
    def guess_latency_ms(name: str) -> int:
        """Typical acoustic latency the speaker adds after WASAPI loopback tap."""
        n = (name or "").lower()
        bt_keys = ("echo", "alexa", "bluetooth", " bt", "buds", "airpods", "jbl", "bose", "sony", "soundcore",
                   "anker", "marshall", "harman", "boom", "tws", "headset", "wireless", "flip", "charge")
        if any(k in n for k in bt_keys):
            return 145
        if any(k in n for k in ("hdmi", "displayport", "nvidia", "monitor", "tv")):
            return 50
        return 0

    def apply_device_sync(self, name: str):
        if name in self.device_offsets:
            self.sync_delay_ms = int(self.device_offsets[name])
            self.sync_is_default = False
        else:
            self.sync_delay_ms = self.guess_latency_ms(name)
            self.sync_is_default = True

    def _record(self, ts: float | None = None):
        t = ts if ts is not None else time.perf_counter()
        snap = self.get_stems_snapshot(t)
        with self._hist_lock:
            self._hist.append((t, snap))

    def get_synced_snapshot(self, advance: bool = True) -> dict:
        """Snapshot of the audio analysis compensated for speaker latency minus ~28ms FFT+HID overhead."""
        eff_delay_ms = max(0, self.sync_delay_ms - 28) if self.sync_delay_ms > 0 else 0
        target = time.perf_counter() - eff_delay_ms / 1000.0
        with self._hist_lock:
            entries = list(self._hist)
        if not entries:
            return self.get_stems_snapshot()
        sel = entries[0][1]
        for t, sn in reversed(entries):
            if t <= target:
                sel = sn
                break
        out = dict(sel)
        lo = self._last_target
        for t, sn in entries:
            if lo < t <= target:
                for k in ("kick_onset", "snare_onset", "hihat_onset"):
                    if sn[k] > out[k]:
                        out[k] = sn[k]
        if advance:
            self._last_target = target
        return out

    def get_stems_snapshot(self, ts: float | None = None) -> dict:
        t = ts if ts is not None else time.perf_counter()
        period = 60.0 / max(60, min(200, self.bpm))
        return {
            "beat": self.beat,
            "pan": self.pan, "pan_hit": self.pan_hit,
            "kick_n": self.kick_n, "kick_v": self.kick_v,
            "snare_n": self.snare_n, "snare_v": self.snare_v,
            "hihat_n": self.hihat_n, "hihat_v": self.hihat_v,
            "beat_phase": ((t - self._grid_t0) / period) % 1.0,
            "bars_16": list(self.bars_16),
            "bands_10": list(self.bands_10),
            "kick": self.kick,
            "kick_onset": self.kick_onset,
            "bass": self.bass_stem,
            "vocal": self.vocal,
            "snare": self.snare,
            "snare_onset": self.snare_onset,
            "hihat": self.hihat,
            "hihat_onset": self.hihat_onset,
            "pitch": self.pitch,
            "bpm": self.bpm,
            "section": self.section,
        }

    def _old_get_stems_snapshot(self) -> dict:
        return {
            "kick": self.kick,
            "kick_onset": self.kick_onset,
            "bass": self.bass_stem,
            "vocal": self.vocal,
            "snare": self.snare,
            "snare_onset": self.snare_onset,
            "hihat": self.hihat,
            "hihat_onset": self.hihat_onset,
            "pitch": self.pitch,
            "bpm": self.bpm,
            "section": self.section,
        }

    def _configure_fft(self, rate: int):
        if rate == self._fft_rate:
            return
        self._fft_rate = rate
        # ~10.8 Hz bin width regardless of 44.1kHz Bluetooth or 192kHz Recon3Di!
        if rate >= 120000:
            n = 16384
        elif rate >= 80000:
            n = 8192
        else:
            n = 4096
        self._fft_n = n
        self._ring = np.zeros(n, dtype=np.float32)
        self._window = np.hanning(n).astype(np.float32)
        self._freqs = np.fft.rfftfreq(n, d=1.0 / rate)
        # Gentle pink-noise compensation: sqrt(f / 120Hz), clamped cleanly so treble matches bass headroom
        self._preemph = np.clip(np.sqrt(np.maximum(self._freqs, 30.0) / 120.0), 0.55, 5.5).astype(np.float32)

        # Precompute boolean masks for ultra-fast numpy slicing
        f = self._freqs
        self._m_kick = (f >= 36) & (f < 112)
        self._m_bass = (f >= 112) & (f < 265)
        self._m_vocal = (f >= 310) & (f < 2300)
        self._m_snare_body = (f >= 200) & (f < 550)
        self._m_snare_crack = (f >= 1450) & (f < 4400)
        self._m_hihat = (f >= 5000) & (f < min(14000, rate * 0.48))
        self._f_vocal = f[self._m_vocal]

        edges = np.geomspace(36, min(13500, rate * 0.47), 17)
        self._bar_masks = [(f >= edges[i]) & (f < edges[i + 1]) for i in range(16)]

        # Short low-latency windows for onset detection (~21 ms snare/hat, ~42 ms kick)
        nf = 1 << int(round(math.log2(max(256.0, rate * 0.021))))
        nf = max(512, min(nf, self._fft_n // 2))
        nk = min(nf * 2, self._fft_n)
        self._n_fast, self._n_kick = nf, nk
        self._win_f = np.hanning(nf).astype(np.float32)
        self._win_k = np.hanning(nk).astype(np.float32)
        ff = np.fft.rfftfreq(nf, d=1.0 / rate)
        fkk = np.fft.rfftfreq(nk, d=1.0 / rate)
        self._pre_f = np.clip(np.sqrt(np.maximum(ff, 30.0) / 120.0), 0.55, 5.5).astype(np.float32)
        self._pre_k = np.clip(np.sqrt(np.maximum(fkk, 30.0) / 120.0), 0.55, 5.5).astype(np.float32)
        self._mk_kick = (fkk >= 36) & (fkk < 112)
        self._mk_vocal = (fkk >= 310) & (fkk < 2300)
        self._mf_kick = (ff >= 36) & (ff < 112)
        self._mf_vocal = (ff >= 310) & (ff < 2300)
        self._mf_crack = (ff >= 1450) & (ff < 4400)
        self._mf_body = (ff >= 200) & (ff < 550)
        self._mf_hat = (ff >= 5000) & (ff < min(14000, rate * 0.48))

    def _norm_agc(self, key: str, raw_val: float, floor: float) -> float:
        clean = max(0.0, raw_val - floor)
        # Fast attack, slow musical release (~3.5s half-life)
        pk = max(floor * 2.5, self._agc_peaks[key] * 0.993, clean)
        self._agc_peaks[key] = pk
        return min(1.0, (clean / pk) * (0.72 + 0.28 * self.sensitivity))

    def process_pcm_block(self, mono_samples: np.ndarray, rate: int, now_t: float | None = None, lr=None):
        """Feed a block of float32 mono PCM (-1..1) into the 5-instrument SuperFlux DSP."""
        if now_t is None:
            now_t = time.perf_counter()
        self._configure_fft(rate)
        if lr is not None:
            self._l_env = max(float(lr[0]), self._l_env * 0.80)
            self._r_env = max(float(lr[1]), self._r_env * 0.80)
            tot = self._l_env + self._r_env
            self.pan = (self._r_env - self._l_env) / tot if tot > 1e-4 else 0.0

        L = len(mono_samples)
        if L >= self._fft_n:
            self._ring[:] = mono_samples[-self._fft_n:]
        else:
            self._ring[:-L] = self._ring[L:]
            self._ring[-L:] = mono_samples

        rms = float(np.sqrt(np.mean(mono_samples * mono_samples)))
        if rms < 0.0018:
            self._silent_frames += 1
            self._decay_idle(0.76)
            if self._silent_frames > 18:
                self.section = "SILENT"
            return
        self._silent_frames = 0

        # Windowed FFT with pink-noise pre-emphasis
        spec = np.abs(np.fft.rfft(self._ring * self._window)) * self._preemph

        def band_energy(mask) -> float:
            sub = spec[mask]
            if sub.size == 0:
                return 0.0
            k = min(6, sub.size)
            return float(np.mean(np.partition(sub, -k)[-k:]))

        raw_kick = band_energy(self._m_kick)
        raw_bass = band_energy(self._m_bass)
        raw_vocal = band_energy(self._m_vocal)
        raw_snare = band_energy(self._m_snare_crack) * 0.72 + band_energy(self._m_snare_body) * 0.28
        raw_hat = band_energy(self._m_hihat)

        # Normalized AGC stem envelopes
        k_val = self._norm_agc("kick", raw_kick, 0.25)
        b_val = self._norm_agc("bass", raw_bass, 0.22)
        v_val = self._norm_agc("vocal", raw_vocal, 0.20)
        s_val = self._norm_agc("snare", raw_snare, 0.18)
        h_val = self._norm_agc("hihat", raw_hat, 0.14)

        self.kick = max(k_val, self.kick * 0.72)
        self.bass_stem = max(b_val, self.bass_stem * 0.78)
        self.vocal = v_val * 0.55 + self.vocal * 0.45
        self.snare = max(s_val, self.snare * 0.68)
        self.hihat = max(h_val, self.hihat * 0.60)

        # Melodic Pitch Centroid across 310 - 2300 Hz (log-frequency normalized 0..1)
        voc_sub = spec[self._m_vocal]
        voc_sum = float(np.sum(voc_sub))
        if voc_sum > 0.25 and self._f_vocal.size > 0:
            centroid_hz = float(np.sum(self._f_vocal * voc_sub) / voc_sum)
            # Map ~340 Hz .. 1800 Hz logarithmically to 0.0 .. 1.0
            p_raw = (math.log2(max(320.0, centroid_hz)) - math.log2(340.0)) / (math.log2(1800.0) - math.log2(340.0))
            p_clamped = max(0.0, min(1.0, p_raw))
            self.pitch = self.pitch * 0.65 + p_clamped * 0.35

        # --- Low-latency SuperFlux onsets on SHORT windows (timing-accurate) ---
        nf, nk = self._n_fast, self._n_kick
        spec_k = np.abs(np.fft.rfft(self._ring[-nk:] * self._win_k)) * self._pre_k
        spec_f = np.abs(np.fft.rfft(self._ring[-nf:] * self._win_f)) * self._pre_f

        def be(spec, mask, kk=3):
            sub = spec[mask]
            if sub.size == 0:
                return 0.0
            kk = min(kk, sub.size)
            return float(np.mean(np.partition(sub, -kk)[-kk:]))

        fr_kick = be(spec_k, self._mk_kick)
        fr_voc_k = be(spec_k, self._mk_vocal)
        fr_crack = be(spec_f, self._mf_crack)
        fr_snare = fr_crack * 0.72 + be(spec_f, self._mf_body) * 0.28
        fr_hat = be(spec_f, self._mf_hat)
        fr_voc_f = be(spec_f, self._mf_vocal)
        fr_kick_f = be(spec_f, self._mf_kick)

        def fnorm(key, val):
            pk = max(0.05, self._fpk[key] * 0.9965, val)
            self._fpk[key] = pk
            return val / pk

        n_k = fnorm("k", fr_kick)
        n_s = fnorm("s", fr_snare)
        n_h = fnorm("h", fr_hat)

        lk = math.log1p(n_k * 8.0)
        ls = math.log1p(n_s * 8.0)
        lh = math.log1p(n_h * 8.0)
        fk = max(0.0, lk - self._prev_log_kick)
        fs = max(0.0, ls - self._prev_log_snare)
        fh = max(0.0, lh - self._prev_log_hat)
        self._prev_log_kick = lk
        self._prev_log_snare = ls
        self._prev_log_hat = lh

        sens_thresh = max(0.55, 1.85 - 0.38 * self.sensitivity)

        def vel_of(flux, thr):
            return min(1.0, 0.62 + 0.38 * min(1.0, (flux - thr) / max(0.3, thr)))

        # 1. Kick (130 ms debounce, low-end dominance + dense-mix punch catch) + beat-grid PLL
        mk_mean = float(np.mean(self._flux_hist_kick))
        mk = mk_mean + sens_thresh * max(0.065, float(np.std(self._flux_hist_kick)))
        self._flux_hist_kick.append(fk)
        kick_flux_ok = (fk > mk and n_k > 0.27) or (n_k > 0.66 and fk > mk_mean + 0.09)
        if kick_flux_ok and fr_kick > fr_voc_k * 0.20 and (now_t - self._last_kick_t) > 0.13:
            self.kick_onset = 1.0
            self.beat = 1.0
            self.kick_v = vel_of(fk, mk)
            self.kick_n += 1
            if (now_t - self._last_kick_t) < 1.3:
                self._kick_times.append(now_t)
                if len(self._kick_times) >= 4:
                    iois = [
                        self._kick_times[i] - self._kick_times[i - 1]
                        for i in range(1, len(self._kick_times))
                        if 0.28 <= (self._kick_times[i] - self._kick_times[i - 1]) <= 0.95
                    ]
                    if iois:
                        med_ioi = sorted(iois)[len(iois) // 2]
                        est_bpm = int(round(60.0 / med_ioi))
                        if 65 <= est_bpm <= 190:
                            self.bpm = int(self.bpm * 0.7 + est_bpm * 0.3)
            period = 60.0 / max(60, min(200, self.bpm))
            if (now_t - self._last_kick_t) > 2.0:
                self._grid_t0 = now_t
                self._grid_miss = 0
            else:
                err = ((now_t - self._grid_t0) / period + 0.5) % 1.0 - 0.5
                if abs(err) < 0.22:
                    self._grid_t0 += err * period * 0.4
                    self._grid_miss = 0
                else:
                    self._grid_miss += 1
                    if self._grid_miss >= 4:
                        self._grid_t0 = now_t
                        self._grid_miss = 0
            self._last_kick_t = now_t
        else:
            self.kick_onset *= 0.66
            self.beat *= 0.70

        # 2. Snare / clap (broadband crack, not a pure tone)
        snare_crack_only = band_energy(self._m_snare_crack)
        ms = float(np.mean(self._flux_hist_snare)) + sens_thresh * max(0.07, float(np.std(self._flux_hist_snare)))
        self._flux_hist_snare.append(fs)
        if fs > ms and n_s > 0.28 and fr_crack > fr_kick_f * 0.25 and fr_crack > fr_hat * 1.15 and (now_t - self._last_snare_t) > 0.11:
            self.snare_onset = 1.0
            self.snare_v = vel_of(fs, ms)
            self.snare_n += 1
            self._last_snare_t = now_t
        else:
            self.snare_onset *= 0.64

        # 3. Hi-hat / cymbal (55 ms debounce for 16th-note hats)
        mh = float(np.mean(self._flux_hist_hat)) + sens_thresh * max(0.06, float(np.std(self._flux_hist_hat)))
        self._flux_hist_hat.append(fh)
        if fh > mh and n_h > 0.22 and fr_hat > fr_voc_f * 0.22 and (now_t - self._last_hat_t) > 0.055:
            self.hihat_onset = 1.0
            self.hihat_v = vel_of(fh, mh)
            self.hihat_n += 1
            self._last_hat_t = now_t
        else:
            self.hihat_onset *= 0.56

        if self.kick_onset == 1.0 or self.snare_onset == 1.0 or self.hihat_onset == 1.0:
            self.pan_hit = self.pan

        # Stem De-bleeding: duck vocal sustain during sharp snare cracks & duck bass during kick transient
        if self.snare_onset > 0.55 and raw_vocal < snare_crack_only * 1.6:
            self.vocal *= 0.35
        if self.kick_onset > 0.65 and raw_bass < raw_kick * 0.7:
            self.bass_stem *= 0.45

        # 16-Bar Spectrum for Virtualizer & 10-Band Mode
        new_16 = []
        for bi, bmask in enumerate(self._bar_masks):
            raw_b = band_energy(bmask)
            norm_b = self._norm_agc("bar", raw_b, 0.05)
            new_16.append(max(norm_b, self.bars_16[bi] * 0.70))
        self.bars_16 = new_16
        nz = len(ALIENWARE_17R3_ZONES)
        self.bands_10 = [new_16[min(15, int(round(i * 15 / max(1, nz - 1))))] for i in range(nz)]

        # Legacy 3-band compatibility
        self.bass = self.kick
        self.mid = max(self.vocal, self.snare)
        self.treble = self.hihat

        # Song Section AI Director (VERSE vs GROOVE vs DROP)
        inst_energy = k_val * 0.40 + b_val * 0.20 + v_val * 0.15 + s_val * 0.15 + h_val * 0.10
        self._energy_short = self._energy_short * 0.85 + inst_energy * 0.15
        self._energy_long = self._energy_long * 0.992 + inst_energy * 0.008

        recent_beat = (now_t - max(self._last_kick_t, self._last_snare_t)) < 1.2
        if self._energy_short > max(0.52, self._energy_long * 1.28) and recent_beat:
            self.section = "DROP"
        elif recent_beat and self._energy_short > 0.18:
            self.section = "GROOVE"
        else:
            self.section = "VERSE"
        self._record(now_t)

    def _decay_idle(self, factor: float = 0.80):
        self.bass *= factor
        self.mid *= factor
        self.treble *= factor
        self.beat *= factor
        self.kick *= factor
        self.kick_onset *= factor
        self.bass_stem *= factor
        self.vocal *= factor
        self.snare *= factor
        self.snare_onset *= factor
        self.hihat *= factor
        self.hihat_onset *= factor
        self.bars_16 = [v * factor for v in self.bars_16]
        self.bands_10 = [v * factor for v in self.bands_10]
        self._record()

    def play_demo_beat(self):
        """Plays an 8-second 124-BPM multi-instrument stage demo through the active speaker so you hear & see every zone isolate its instrument!"""
        if self._demo_playing:
            return
        self._demo_playing = True

        def _worker():
            pa = None
            out_stream = None
            try:
                pa = pyaudio.PyAudio()
                wasapi = pa.get_host_api_info_by_type(pyaudio.paWASAPI)
                dev = pa.get_device_info_by_index(wasapi["defaultOutputDevice"])
                rate = int(dev["defaultSampleRate"])
                ch = min(2, max(1, int(dev["maxOutputChannels"])))

                dur = 7.75  # 4 bars at 124 BPM (~0.4838s per beat, 16 beats)
                total = int(rate * dur)
                t = np.arange(total, dtype=np.float32) / rate
                mix = np.zeros(total, dtype=np.float32)
                beat_s = 60.0 / 124.0

                rng = np.random.default_rng(42)
                white = rng.standard_normal(total).astype(np.float32)

                for b in range(16):
                    t0 = b * beat_s
                    i0 = int(t0 * rate)

                    # 1. KICK DRUM on every beat (65Hz -> 42Hz pitch-drop punch -> lights Center Logo/Lid & launches waves!)
                    k_len = min(int(0.18 * rate), total - i0)
                    if k_len > 0:
                        kt = np.arange(k_len, dtype=np.float32) / rate
                        k_freq = 44.0 + 55.0 * np.exp(-kt * 32.0)
                        k_wave = np.sin(2.0 * np.pi * np.cumsum(k_freq) / rate) * np.exp(-kt * 16.0)
                        mix[i0:i0 + k_len] += k_wave * 0.52

                    # 2. BASSLINE on off-beats starting beat 2 (130Hz - 165Hz -> lights Left Keyboard & Macro!)
                    if b >= 2:
                        bi0 = int((t0 + beat_s * 0.5) * rate)
                        b_len = min(int(0.20 * rate), total - bi0)
                        if b_len > 0 and bi0 < total:
                            bt = np.arange(b_len, dtype=np.float32) / rate
                            bf = [130.8, 146.8, 164.8, 196.0][b % 4]
                            b_wave = np.tanh(np.sin(2.0 * np.pi * bf * bt) * 1.8) * np.exp(-bt * 8.0)
                            mix[bi0:bi0 + b_len] += b_wave * 0.28

                    # 3. SNARE / CLAP on backbeats (beats 1, 3, 5, 7... -> snaps Right Keyboard & Numpad!)
                    if b >= 4 and (b % 2 == 1):
                        s_len = min(int(0.14 * rate), total - i0)
                        if s_len > 0:
                            st = np.arange(s_len, dtype=np.float32) / rate
                            # Band-emphasized crisp snare crack (~2.2kHz + noise)
                            s_tone = np.sin(2.0 * np.pi * 2100.0 * st) * 0.4 + white[i0:i0 + s_len] * 0.6
                            mix[i0:i0 + s_len] += s_tone * np.exp(-st * 26.0) * 0.36

                    # 4. HI-HATS (16th notes starting beat 6 -> sparkles Left & Right Tron Side Strips!)
                    if b >= 6:
                        for sub in range(4):
                            hi0 = int((t0 + sub * (beat_s * 0.25)) * rate)
                            h_len = min(int(0.045 * rate), total - hi0)
                            if h_len > 0 and hi0 < total:
                                ht = np.arange(h_len, dtype=np.float32) / rate
                                h_wave = np.sin(2.0 * np.pi * 8200.0 * ht) * white[hi0:hi0 + h_len] * np.exp(-ht * 75.0)
                                mix[hi0:hi0 + h_len] += h_wave * (0.24 if sub % 2 == 0 else 0.15)

                    # 5. VOCAL / SYNTH ARPEGGIO MELODY starting beat 8 (440Hz -> 1320Hz -> glides Center KB Mid & Pitch!)
                    if b >= 8:
                        for sub, note_hz in enumerate([523.25, 659.25, 783.99, 1046.50] if b % 2 == 0 else [1174.66, 987.77, 783.99, 587.33]):
                            mi0 = int((t0 + sub * (beat_s * 0.25)) * rate)
                            m_len = min(int(0.11 * rate), total - mi0)
                            if m_len > 0 and mi0 < total:
                                mt = np.arange(m_len, dtype=np.float32) / rate
                                m_wave = (np.sin(2.0 * np.pi * note_hz * mt) + 0.35 * np.sin(2.0 * np.pi * note_hz * 2.0 * mt)) * np.exp(-mt * 14.0)
                                mix[mi0:mi0 + m_len] += m_wave * 0.22

                mix = np.clip(mix * 0.75, -0.95, 0.95).astype(np.float32)
                if ch == 2:
                    pcm = np.column_stack([mix, mix]).astype(np.float32)
                else:
                    pcm = mix

                out_stream = pa.open(
                    format=pyaudio.paFloat32,
                    channels=ch,
                    rate=rate,
                    output=True,
                    output_device_index=dev["index"],
                    frames_per_buffer=1024,
                )
                step = 1024
                for pos in range(0, len(mix), step):
                    if self._stop.is_set():
                        break
                    chunk_out = pcm[pos:pos + step]
                    out_stream.write(chunk_out.tobytes())
            except Exception:
                pass
            finally:
                try:
                    if out_stream:
                        out_stream.stop_stream()
                        out_stream.close()
                except Exception:
                    pass
                try:
                    if pa:
                        pa.terminate()
                except Exception:
                    pass
                self._demo_playing = False

        threading.Thread(target=_worker, daemon=True).start()

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        if not self._probe_thread or not self._probe_thread.is_alive():
            self._probe_thread = threading.Thread(target=self._probe_device_loop, daemon=True)
            self._probe_thread.start()

    def stop(self):
        self._stop.set()

    def _probe_device_loop(self):
        """Checks default Windows output device off the capture thread so audio never stalls."""
        while not self._stop.is_set():
            time.sleep(2.5)
            if not self.enabled or self._stop.is_set():
                continue
            probe = None
            try:
                probe = pyaudio.PyAudio()
                w_probe = probe.get_host_api_info_by_type(pyaudio.paWASAPI)
                self._probed_default_name = probe.get_device_info_by_index(w_probe["defaultOutputDevice"])["name"]
            except Exception:
                pass
            finally:
                if probe is not None:
                    try:
                        probe.terminate()
                    except Exception:
                        pass

    def _loop(self):
        while not self._stop.is_set():
            if not self.enabled:
                self._decay_idle(0.80)
                self.section = "SILENT"
                time.sleep(0.05)
                continue

            pa = None
            stream = None
            try:
                pa = pyaudio.PyAudio()
                wasapi = pa.get_host_api_info_by_type(pyaudio.paWASAPI)
                default_out = pa.get_device_info_by_index(wasapi["defaultOutputDevice"])
                loop_dev = None
                if default_out.get("isLoopbackDevice", False):
                    loop_dev = default_out
                else:
                    for lb in pa.get_loopback_device_info_generator():
                        if default_out["name"] in lb["name"]:
                            loop_dev = lb
                            break
                if not loop_dev:
                    self.active_device_name = "No Loopback Device"
                    time.sleep(1.0)
                    continue

                self.active_device_name = default_out["name"]
                self.apply_device_sync(default_out["name"])
                ch = max(1, int(loop_dev["maxInputChannels"]))
                rate = int(loop_dev["defaultSampleRate"])
                # ~11.6 ms hop size for tight percussive transient lock!
                hop = 2048 if rate >= 120000 else (1024 if rate >= 80000 else 512)

                stream = pa.open(
                    format=pyaudio.paInt16,
                    channels=ch,
                    rate=rate,
                    frames_per_buffer=hop,
                    input=True,
                    input_device_index=loop_dev["index"],
                )

                self._probed_default_name = self.active_device_name
                last_audio_t = time.perf_counter()
                while self.enabled and not self._stop.is_set():
                    now_t = time.perf_counter()
                    if self._probed_default_name and self._probed_default_name != self.active_device_name:
                        break

                    avail = stream.get_read_available()
                    if avail < hop:
                        gap = now_t - last_audio_t
                        if gap > 0.085:
                            self._decay_idle(0.86)
                            if gap > 0.48:
                                self.section = "SILENT"
                        time.sleep(0.005)
                        continue

                    last_audio_t = now_t
                    # Drain backlog cleanly so latency stays minimal without dropping recent hits
                    blocks = min(6, avail // hop)
                    t_end = time.perf_counter()
                    for bi in range(blocks):
                        data = stream.read(hop, exception_on_overflow=False)
                        samples = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
                        lrv = None
                        if ch > 1:
                            s2 = samples.reshape(-1, ch)
                            lrv = (float(np.sqrt(np.mean(s2[:, 0] ** 2))), float(np.sqrt(np.mean(s2[:, 1] ** 2))))
                            samples = s2.mean(axis=1)
                        self.process_pcm_block(samples, rate, t_end - (blocks - 1 - bi) * hop / rate, lrv)
            except Exception as e:
                self.active_device_name = f"Audio standby ({type(e).__name__})"
                time.sleep(0.6)
            finally:
                try:
                    if stream is not None:
                        stream.stop_stream()
                        stream.close()
                except Exception:
                    pass
                try:
                    if pa is not None:
                        pa.terminate()
                except Exception:
                    pass


class GlobalInputHook:
    """Low-level Windows keyboard hook for Reactive Typing & Global RGB Shortcuts."""

    def __init__(self, on_key_zone, on_cycle_hotkey, on_toggle_lights=None, on_music_hotkey=None):
        self.on_key_zone = on_key_zone
        self.on_cycle_hotkey = on_cycle_hotkey
        self.on_toggle_lights = on_toggle_lights
        self.on_music_hotkey = on_music_hotkey
        self.hotkey_mode = "ctrl_f12"
        self.enable_typing = False
        self._stop = threading.Event()
        self._thread = None
        self._hook_id = None
        self._last_cycle_t = 0.0

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _run(self):
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        WH_KEYBOARD_LL = 13
        WM_KEYDOWN = 0x0100
        WM_SYSKEYDOWN = 0x0104

        HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

        def callback(nCode, wParam, lParam):
            if nCode >= 0 and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                vk = kb.vkCode

                if self.enable_typing:
                    self.on_key_zone(vk_to_zone_idx(vk))

                ctrl = bool(user32.GetAsyncKeyState(0x11) & 0x8000)
                alt = bool(user32.GetAsyncKeyState(0x12) & 0x8000)
                shift = bool(user32.GetAsyncKeyState(0x10) & 0x8000)
                now = time.perf_counter()

                # Ctrl + Shift + F12 -> Toggle Lights On/Off
                if vk == 0x7B and ctrl and shift and not alt:
                    if now - self._last_cycle_t > 0.35 and self.on_toggle_lights:
                        self._last_cycle_t = now
                        self.on_toggle_lights()
                    return user32.CallNextHookEx(self._hook_id, nCode, wParam, lParam)

                # Ctrl + Alt + M (0x4D) -> Instant 5-Instrument Music AI
                if vk == 0x4D and ctrl and alt and not shift:
                    if now - self._last_cycle_t > 0.35 and self.on_music_hotkey:
                        self._last_cycle_t = now
                        self.on_music_hotkey()
                    return user32.CallNextHookEx(self._hook_id, nCode, wParam, lParam)

                hit = False
                if self.hotkey_mode == "ctrl_f12" and vk == 0x7B and ctrl and not shift:
                    hit = True
                elif self.hotkey_mode == "alt_f12" and vk == 0x7B and alt:
                    hit = True
                elif self.hotkey_mode == "f12" and vk == 0x7B and not ctrl and not alt and not shift:
                    hit = True
                elif self.hotkey_mode == "ctrl_shift_space" and vk == 0x20 and ctrl and shift:
                    hit = True

                if hit and now - self._last_cycle_t > 0.35:
                    self._last_cycle_t = now
                    self.on_cycle_hotkey()

            return user32.CallNextHookEx(self._hook_id, nCode, wParam, lParam)

        self._proc = HOOKPROC(callback)
        hmod = kernel32.GetModuleHandleW(None)
        self._hook_id = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, hmod, 0)

        msg = wintypes.MSG()
        while not self._stop.is_set():
            while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
            time.sleep(0.01)

        if self._hook_id:
            user32.UnhookWindowsHookEx(self._hook_id)
            self._hook_id = None


class ScreenAmbilightSampler:
    """Low-CPU 12-FPS live screen region color sampler for Game & Movie Ambilight Sync."""

    # Map each of the 10 zones to (x_start..x_end, y_start..y_end) on a 20x10 downsampled screen grid
    ZONE_BOXES = [
        (0, 3, 2, 9),    # 0: L-Strip (Left edge)
        (2, 5, 3, 8),    # 1: Macro
        (4, 8, 3, 8),    # 2: KB Left
        (8, 12, 3, 8),   # 3: KB Mid
        (8, 12, 7, 10),  # 4: Touchpad (Bottom center)
        (8, 12, 2, 5),   # 5: Power Button (Upper deck center)
        (7, 13, 1, 4),   # 6: Alienware Logo (Upper-mid screen)
        (7, 13, 0, 3),   # 7: Lid Alienhead (Top center sky/horizon)
        (12, 16, 3, 8),  # 8: KB Right
        (15, 18, 3, 8),  # 9: Numpad
        (17, 20, 2, 9),  # 10: R-Strip (Right edge)
    ]

    def __init__(self):
        self.enabled = False
        self.saturation = 1.45
        self.colors: list[tuple[int, int, int]] = [(0, 229, 255)] * len(self.ZONE_BOXES)
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _loop(self):
        smooth = [[0.0, 180.0, 220.0] for _ in range(len(self.ZONE_BOXES))]
        while not self._stop.is_set():
            if not self.enabled:
                time.sleep(0.15)
                continue
            try:
                img = ImageGrab.grab().resize((20, 10))
                arr = np.asarray(img, dtype=np.float32)[:, :, :3]
                sat_boost = self.saturation
                out_c = []
                for zi, (x0, x1, y0, y1) in enumerate(self.ZONE_BOXES):
                    patch = arr[y0:y1, x0:x1]
                    r, g, b = float(np.mean(patch[:, :, 0])), float(np.mean(patch[:, :, 1])), float(np.mean(patch[:, :, 2]))
                    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
                    s = min(1.0, s * sat_boost)
                    v = min(1.0, (v ** 0.88) * 1.12)
                    nr, ng, nb = colorsys.hsv_to_rgb(h, s, v)
                    smooth[zi][0] = smooth[zi][0] * 0.42 + (nr * 255.0) * 0.58
                    smooth[zi][1] = smooth[zi][1] * 0.42 + (ng * 255.0) * 0.58
                    smooth[zi][2] = smooth[zi][2] * 0.42 + (nb * 255.0) * 0.58
                    out_c.append((int(smooth[zi][0]), int(smooth[zi][1]), int(smooth[zi][2])))
                self.colors = out_c
            except Exception:
                pass
            time.sleep(0.08)


class SystemTelemetryMonitor:
    """Zero-overhead ctypes Windows CPU, RAM, Power, Idle-Time & Foreground App watcher."""

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", wintypes.DWORD),
            ("dwMemoryLoad", wintypes.DWORD),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    class SYSTEM_POWER_STATUS(ctypes.Structure):
        _fields_ = [
            ("ACLineStatus", ctypes.c_ubyte),
            ("BatteryFlag", ctypes.c_ubyte),
            ("BatteryLifePercent", ctypes.c_ubyte),
            ("SystemStatusFlag", ctypes.c_ubyte),
            ("BatteryLifeTime", wintypes.DWORD),
            ("BatteryFullLifeTime", wintypes.DWORD),
        ]

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", wintypes.DWORD)]

    class FILETIME(ctypes.Structure):
        _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

    def __init__(self):
        self.cpu_percent = 12.0
        self.ram_percent = 40.0
        self.ac_online = True
        self.battery_percent = 100
        self.idle_seconds = 0.0
        self.foreground_exe = ""
        self._prev_idle = 0
        self._prev_kern = 0
        self._prev_user = 0
        self._stop = threading.Event()
        self._thread = None

    def get_snapshot(self) -> dict:
        return {
            "cpu": self.cpu_percent,
            "ram": self.ram_percent,
            "ac": self.ac_online,
            "battery": self.battery_percent,
            "idle_s": self.idle_seconds,
            "fg_exe": self.foreground_exe,
        }

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    @staticmethod
    def _ft_to_int(ft) -> int:
        return (ft.dwHighDateTime << 32) | ft.dwLowDateTime

    def _read_foreground_exe(self) -> str:
        try:
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return ""
            pid = wintypes.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value:
                return ""
            kernel32.OpenProcess.restype = ctypes.c_void_p
            hproc = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not hproc:
                return ""
            try:
                buf = ctypes.create_unicode_buffer(512)
                sz = wintypes.DWORD(512)
                if kernel32.QueryFullProcessImageNameW(ctypes.c_void_p(hproc), 0, buf, ctypes.byref(sz)):
                    return os.path.basename(buf.value).lower()
            finally:
                kernel32.CloseHandle(ctypes.c_void_p(hproc))
        except Exception:
            pass
        return ""

    def _loop(self):
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        while not self._stop.is_set():
            try:
                # 1. CPU %
                ft_idle, ft_kern, ft_user = self.FILETIME(), self.FILETIME(), self.FILETIME()
                if kernel32.GetSystemTimes(ctypes.byref(ft_idle), ctypes.byref(ft_kern), ctypes.byref(ft_user)):
                    idle = self._ft_to_int(ft_idle)
                    kern = self._ft_to_int(ft_kern)
                    usr = self._ft_to_int(ft_user)
                    d_total = (kern - self._prev_kern) + (usr - self._prev_user)
                    d_idle = idle - self._prev_idle
                    if self._prev_kern > 0 and d_total > 0:
                        raw_cpu = max(0.0, min(100.0, (1.0 - d_idle / d_total) * 100.0))
                        self.cpu_percent = self.cpu_percent * 0.45 + raw_cpu * 0.55
                    self._prev_idle, self._prev_kern, self._prev_user = idle, kern, usr

                # 2. RAM %
                mem = self.MEMORYSTATUSEX()
                mem.dwLength = ctypes.sizeof(self.MEMORYSTATUSEX)
                if kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
                    self.ram_percent = float(mem.dwMemoryLoad)

                # 3. AC / Battery
                pwr = self.SYSTEM_POWER_STATUS()
                if kernel32.GetSystemPowerStatus(ctypes.byref(pwr)):
                    self.ac_online = (pwr.ACLineStatus != 0)
                    self.battery_percent = min(100, int(pwr.BatteryLifePercent)) if pwr.BatteryLifePercent <= 100 else 100

                # 4. User Idle Seconds
                lii = self.LASTINPUTINFO()
                lii.cbSize = ctypes.sizeof(self.LASTINPUTINFO)
                if user32.GetLastInputInfo(ctypes.byref(lii)):
                    tick = kernel32.GetTickCount()
                    diff_ms = (tick - lii.dwTime) & 0xFFFFFFFF
                    self.idle_seconds = diff_ms / 1000.0

                # 5. Foreground App
                self.foreground_exe = self._read_foreground_exe()
            except Exception:
                pass
            time.sleep(0.9)


class AlienFXEngine:
    """Direct 9-byte USB HID AlienFX APIv2 engine (30+ FPS Grouped-Mask Protocol) + 5-Instrument SuperFlux DSP."""

    def __init__(self):
        self.kernel32 = ctypes.windll.kernel32
        self.hid = ctypes.windll.hid
        self.kernel32.CreateFileW.restype = ctypes.c_void_p
        self.handle = None
        self.hid_path = None

        self.device_name = "Alienware 17 R3 (Direct HID)"
        self.zones: list[dict] = list(ALIENWARE_17R3_ZONES)
        self.connected = False
        self.error_msg = ""

        self.preset_id = "music_sync"
        self.motion_override = "default"
        self.music_style = "cinematic_lava"
        self.typing_style = "ripple"  # ripple | sniper | neon_rand
        self.speed = 1.0
        self.brightness = 1.0
        self.spread = 1.0
        self.contrast_gamma = 1.0
        self.reverse = False
        self.lights_on = True
        self.always_listen_audio = True

        # Smart Power & Idle Guard
        self.idle_dim_minutes = 0  # 0 = Disabled, else minutes before auto-sleep LEDs
        self.battery_saver_dim = False
        self.is_idle_sleeping = False

        # Smart App Auto-Profile Rules: {exe_lowercase: preset_id}
        self.auto_profiles_enabled = False
        self.app_profiles: dict[str, str] = {}

        self.zone_overrides: dict[str, list[int]] = {}

        self.zone_heat = [0.0] * len(self.zones)
        self.typing_zone_hues = [i / 10.0 for i in range(len(self.zones))]
        self.typing_base = (8, 35, 30)
        self.typing_ripple = (0, 255, 163)

        self.renderer = EffectRenderer()
        self.audio = AudioSyncAnalyzer()
        self.ambilight = ScreenAmbilightSampler()
        self.telemetry = SystemTelemetryMonitor()

        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self.current_colors: list[tuple[int, int, int]] = [(0, 0, 0)] * len(self.zones)
        self.fps = 0.0

    def trigger_key_zone(self, zone_idx: int):
        with self._lock:
            if 0 <= zone_idx < len(self.zone_heat):
                self.zone_heat[zone_idx] = 1.0
                if self.typing_style == "neon_rand":
                    base_h = random.random()
                    self.typing_zone_hues[zone_idx] = base_h
                    for offset, amp in ((-1, 0.45), (1, 0.45)):
                        ni = zone_idx + offset
                        if 0 <= ni < len(self.zone_heat):
                            self.zone_heat[ni] = max(self.zone_heat[ni], amp)
                            self.typing_zone_hues[ni] = (base_h + 0.12) % 1.0
                elif self.typing_style == "ripple":
                    for offset, amp in ((-1, 0.55), (1, 0.55), (-2, 0.25), (2, 0.25)):
                        ni = zone_idx + offset
                        if 0 <= ni < len(self.zone_heat):
                            self.zone_heat[ni] = max(self.zone_heat[ni], amp)
                    self.zone_heat[4] = max(self.zone_heat[4], 0.45)

    def connect(self) -> bool:
        try:
            path = find_alienfx_hid_path()
            if not path:
                self.error_msg = "Alienware HID controller (VID_187C) not found"
                self.connected = False
                return False
            h = self.kernel32.CreateFileW(path, 0xC0000000, 3, None, 3, 0, None)
            if not h or h == ctypes.c_void_p(-1).value:
                self.error_msg = f"HID open failed (err {self.kernel32.GetLastError()})"
                self.connected = False
                return False
            self.handle = ctypes.c_void_p(h)
            self.hid_path = path
            self.connected = True
            self.error_msg = ""
            return True
        except Exception as e:
            self.error_msg = str(e)
            self.connected = False
            return False

    def _send(self, pkt: list[int]) -> bool:
        if not self.handle:
            return False
        buf = (ctypes.c_ubyte * 9)(*pkt)
        return bool(self.hid.HidD_SetOutputReport(self.handle, buf, 9))

    def _wait_ready(self, timeout: float = 0.08) -> bool:
        t0 = time.perf_counter()
        inbuf = (ctypes.c_ubyte * 9)()
        while time.perf_counter() - t0 < timeout:
            self._send([0x02, 0x06, 0, 0, 0, 0, 0, 0, 0])
            inbuf[0] = 0x01
            if self.hid.HidD_GetInputReport(self.handle, inbuf, 9):
                if inbuf[0] == 0x10:
                    return True
            time.sleep(0.002)
        return False

    def _push_frame_hid(self, frame_colors: list[tuple[int, int, int]], lights_on: bool):
        """Grouped-Mask AlienFX v2 transfer (~7ms/frame, hardware-verified 0x11 EXECUTING)."""
        if not self.connected or not self.handle:
            return
        self._send([0x02, 0x07, 0x04 if lights_on else 0x03, 0, 0, 0, 0, 0, 0])
        if not self._wait_ready(0.08):
            return
        if not lights_on:
            self._send([0x02, 0x05, 0, 0, 0, 0, 0, 0, 0])
            return

        by_col: dict[tuple[int, int, int], int] = {}
        all_mask = 0
        for z, (r, g, b) in zip(self.zones, frame_colors):
            all_mask |= z["mask"]
            key = (min(15, r >> 4), min(15, g >> 4), min(15, b >> 4))
            if key == (0, 0, 0):
                continue  # Unset zones stay pitch-black after Reset(0x04)
            by_col[key] = by_col.get(key, 0) | z["mask"]

        if not by_col:
            by_col[(0, 0, 0)] = all_mask

        for idx, ((r4, g4, b4), mask) in enumerate(by_col.items(), start=1):
            m_hi = (mask >> 16) & 0xFF
            m_md = (mask >> 8) & 0xFF
            m_lo = mask & 0xFF
            self._send([0x02, 0x03, idx, m_hi, m_md, m_lo, (r4 << 4) | g4, (b4 << 4), 0x00])
            self._send([0x02, 0x04, 0, 0, 0, 0, 0, 0, 0])

        # Byte 2 = 0x01 (overridePowerStatus = True) unlocks Alienware Alienhead Power Button LED in real-time RAM!
        self._send([0x02, 0x05, 0x01, 0, 0, 0, 0, 0, 0])

    def start(self):
        self.audio.start()
        self.ambilight.start()
        self.telemetry.start()
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        self.audio.stop()
        self.ambilight.stop()
        self.telemetry.stop()
        if self.handle:
            try:
                self.kernel32.CloseHandle(self.handle)
            except Exception:
                pass
            self.handle = None

    def _run_loop(self):
        phase_t = 0.0
        last_t = time.perf_counter()
        fps_count = 0
        fps_t0 = last_t
        last_pushed_quant = None
        last_lights_on = None

        while not self._stop.is_set():
            now = time.perf_counter()
            dt = min(0.15, now - last_t)
            last_t = now

            telem = self.telemetry.get_snapshot()

            with self._lock:
                # Smart App Auto-Profile Switching
                if self.auto_profiles_enabled and telem["fg_exe"] in self.app_profiles:
                    active_pid = self.app_profiles[telem["fg_exe"]]
                else:
                    active_pid = self.preset_id

                mov = self.motion_override
                mstyle = self.music_style
                tstyle = self.typing_style
                spd = self.speed
                bri = self.brightness
                spr = self.spread
                c_gamma = self.contrast_gamma
                rev = self.reverse
                on = self.lights_on
                overrides = dict(self.zone_overrides)
                t_base = self.typing_base
                t_rip = self.typing_ripple
                t_hues = list(self.typing_zone_hues)
                listen_audio = self.always_listen_audio
                idle_min = self.idle_dim_minutes
                bat_dim = self.battery_saver_dim

                for i in range(len(self.zone_heat)):
                    self.zone_heat[i] = max(0.0, self.zone_heat[i] - dt * 2.8)
                heat_snap = list(self.zone_heat)

            # Idle Sleep & Battery Dimming calculation
            if idle_min > 0 and telem["idle_s"] >= idle_min * 60.0:
                self.is_idle_sleeping = True
                eff_bri = 0.0
            else:
                self.is_idle_sleeping = False
                eff_bri = min(bri, 0.40) if (bat_dim and not telem["ac"]) else bri

            effective_on = on and (eff_bri > 0.01)

            want_audio = listen_audio or (effective_on and (active_pid == "music_sync" or mov == "music_sync"))
            if self.audio.enabled != want_audio:
                self.audio.enabled = want_audio

            want_ambi = effective_on and (active_pid == "screen_ambilight" or mov == "screen_ambilight")
            if self.ambilight.enabled != want_ambi:
                self.ambilight.enabled = want_ambi

            phase_t += dt * spd
            stems = self.audio.get_synced_snapshot()
            audio_bands = (stems["kick"], max(stems["vocal"], stems["snare"]), stems["hihat"], stems["beat"])
            bands_10 = list(stems["bands_10"])

            raw_colors = self.renderer.render_frame(
                self.zones, active_pid, mov, mstyle, phase_t, spr, rev, audio_bands, bands_10,
                heat_snap, t_base, t_rip, stems=stems, contrast_gamma=c_gamma,
                typing_style=tstyle, typing_zone_hues=t_hues,
                ambilight_colors=self.ambilight.colors, telemetry=telem,
            )

            frame_colors = []
            quant_sig = []
            for z, (r, g, b) in zip(self.zones, raw_colors):
                if not effective_on:
                    r, g, b = 0, 0, 0
                else:
                    if z["label"] in overrides:
                        r, g, b = overrides[z["label"]]
                    r = max(0, min(255, int(r * eff_bri)))
                    g = max(0, min(255, int(g * eff_bri)))
                    b = max(0, min(255, int(b * eff_bri)))
                frame_colors.append((r, g, b))
                quant_sig.append((r >> 4, g >> 4, b >> 4))

            self.current_colors = frame_colors

            if not self.connected or not self.handle:
                if (now - getattr(self, "_last_reconn_t", 0.0)) > 1.5:
                    self._last_reconn_t = now
                    self.connect()

            if quant_sig != last_pushed_quant or effective_on != last_lights_on:
                try:
                    self._push_frame_hid(frame_colors, effective_on)
                    last_pushed_quant = quant_sig
                    last_lights_on = effective_on
                except Exception:
                    self.connected = False

            fps_count += 1
            if now - fps_t0 >= 1.0:
                self.fps = fps_count / (now - fps_t0)
                fps_count = 0
                fps_t0 = now

            # Tight ~80 Hz loop while music-syncing (sub-10ms beat jitter!), 30 Hz otherwise
            time.sleep(0.010 if (effective_on and want_audio and self.audio.section != "SILENT") else 0.031)
