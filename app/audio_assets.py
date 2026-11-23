"""Generator & Pengelola Aset Audio Studio (BGM Elektronik Hangat & SFX Halus Bebas Royalti).
Menggunakan sintesis stereo 44.1kHz + filter Butterworth scipy + mastering FFmpeg
(sidechain ducking, high-pass, kompresor vokal, loudnorm -14 LUFS).
"""

import subprocess
import wave
from pathlib import Path
import numpy as np
from scipy import signal as sp_signal

from .config import ROOT

ASSETS_DIR = ROOT / "data" / "assets" / "audio"
CUSTOM_BGM_DIR = ASSETS_DIR / "custom_bgm"
SR = 44100


def _write_stereo_wav(out_path: Path, left: np.ndarray, right: np.ndarray, sample_rate: int = SR) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    stereo = np.stack([np.clip(left, -0.98, 0.98), np.clip(right, -0.98, 0.98)], axis=-1)
    pcm = (stereo * 32767.0).astype(np.int16)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return out_path


def _lowpass(x: np.ndarray, cutoff_hz: float, order: int = 3, sr: int = SR) -> np.ndarray:
    sos = sp_signal.butter(order, min(cutoff_hz / (0.5 * sr), 0.95), btype="low", output="sos")
    return sp_signal.sosfilt(sos, x).astype(np.float32)


def _bandpass(x: np.ndarray, low_hz: float, high_hz: float, order: int = 2, sr: int = SR) -> np.ndarray:
    lo = max(20.0, low_hz) / (0.5 * sr)
    hi = min(high_hz, 0.48 * sr) / (0.5 * sr)
    sos = sp_signal.butter(order, [lo, hi], btype="band", output="sos")
    return sp_signal.sosfilt(sos, x).astype(np.float32)


def _find_custom_bgm() -> Path | None:
    """Jika pengguna menaruh musik latar sendiri di data/assets/audio/custom_bgm/, prioritaskan itu."""
    if CUSTOM_BGM_DIR.exists():
        for ext in ("*.mp3", "*.wav", "*.m4a", "*.ogg"):
            files = sorted(CUSTOM_BGM_DIR.glob(ext))
            if files:
                return files[0]
    return None


def generate_ambient_bgm(out_path: Path, duration_seconds: int = 32, sample_rate: int = SR) -> Path:
    """Sintesis musik latar hangat ala animasi keluarga / buku cerita siang hari (104 BPM)."""
    out_path = Path(out_path)
    if out_path.exists() and out_path.stat().st_size > 50000:
        return out_path

    # Loop pas 16 bar di 104 BPM (kord ceria Cmaj9 -> Am7 -> Fmaj9 -> G6)
    bpm = 104.0
    beat_sec = 60.0 / bpm
    bar_sec = beat_sec * 4.0
    num_bars = max(4, round(duration_seconds / bar_sec / 4) * 4)
    total_dur = num_bars * bar_sec
    n_samples = int(total_dur * sample_rate)

    pad_l = np.zeros(n_samples, dtype=np.float32)
    pad_r = np.zeros(n_samples, dtype=np.float32)
    arp_l = np.zeros(n_samples, dtype=np.float32)
    arp_r = np.zeros(n_samples, dtype=np.float32)
    perc = np.zeros(n_samples, dtype=np.float32)

    chords = [
        [261.63, 329.63, 392.00, 493.88, 587.33],  # Cmaj9
        [220.00, 261.63, 329.63, 392.00, 493.88],  # Am9
        [174.61, 220.00, 261.63, 329.63, 392.00],  # Fmaj9
        [196.00, 246.94, 293.66, 329.63, 440.00],  # G6
    ]
    basses = [130.81, 110.00, 87.31, 98.00]

    for bar in range(num_bars):
        c_idx = bar % len(chords)
        chord = chords[c_idx]
        s0 = int(bar * bar_sec * sample_rate)
        s1 = min(n_samples, int((bar + 1) * bar_sec * sample_rate))
        seg_len = s1 - s0
        if seg_len <= 0:
            continue

        lt = np.linspace(0, seg_len / sample_rate, seg_len, endpoint=False)
        env = np.ones(seg_len, dtype=np.float32)
        fade = min(int(0.18 * sample_rate), seg_len // 4)
        env[:fade] = np.linspace(0.0, 1.0, fade)
        env[-fade:] = np.linspace(1.0, 0.0, fade)

        # Warm electric piano / Rhodes pad
        c_sig_l = np.zeros(seg_len, dtype=np.float32)
        c_sig_r = np.zeros(seg_len, dtype=np.float32)
        for fi, f in enumerate(chord):
            detune = 1.002 if fi % 2 == 0 else 0.998
            c_sig_l += (0.58 * np.sin(2 * np.pi * f * lt) + 0.14 * np.sin(2 * np.pi * f * detune * lt)).astype(np.float32)
            c_sig_r += (0.58 * np.sin(2 * np.pi * f * detune * lt) + 0.14 * np.sin(2 * np.pi * f * lt)).astype(np.float32)

        # Gentle pizzicato-like warm bass bounce
        bf = basses[c_idx]
        sub = (0.42 * np.sin(2 * np.pi * bf * lt) * np.exp(-1.2 * lt)).astype(np.float32) * env
        pad_l[s0:s1] += (c_sig_l / len(chord)) * env * 0.34 + sub * 0.28
        pad_r[s0:s1] += (c_sig_r / len(chord)) * env * 0.34 + sub * 0.28

        # Cheerful marimba / celesta storybook melody
        steps_in_bar = 8
        step_dur = bar_sec / steps_in_bar
        arp_pattern = [0, 2, 3, 4, 2, 4, 1, 3]
        for step in range(steps_in_bar):
            note_f = chord[arp_pattern[step] % len(chord)] * (2.0 if step in (2, 5, 7) else 1.0)
            ns0 = s0 + int(step * step_dur * sample_rate)
            note_len = min(n_samples - ns0, int(0.30 * sample_rate))
            if note_len <= 10:
                continue
            nt = np.linspace(0, note_len / sample_rate, note_len, endpoint=False)
            n_env = (1.0 - np.exp(-180.0 * nt)) * np.exp(-10.5 * nt)
            pluck = (0.76 * np.sin(2 * np.pi * note_f * nt) + 0.24 * np.sin(2 * np.pi * note_f * 2.0 * nt)) * n_env
            pan = 0.32 + 0.36 * (step % 2)
            arp_l[ns0:ns0 + note_len] += (pluck * (1.0 - pan * 0.5) * 0.26).astype(np.float32)
            arp_r[ns0:ns0 + note_len] += (pluck * (0.5 + pan * 0.5) * 0.26).astype(np.float32)

        # Light acoustic brush pulse
        for beat in range(4):
            ks0 = s0 + int(beat * beat_sec * sample_rate)
            klen = min(n_samples - ks0, int(0.12 * sample_rate))
            if klen > 10:
                kt = np.linspace(0, klen / sample_rate, klen, endpoint=False)
                kf = 60.0 + 68.0 * np.exp(-40.0 * kt)
                phase = 2.0 * np.pi * np.cumsum(kf) / sample_rate
                k_env = np.exp(-24.0 * kt) * (1.0 - np.exp(-280.0 * kt))
                perc[ks0:ks0 + klen] += (np.sin(phase) * k_env * 0.16).astype(np.float32)

            hs0 = s0 + int((beat + 0.5) * beat_sec * sample_rate)
            hlen = min(n_samples - hs0, int(0.05 * sample_rate))
            if hlen > 10:
                ht = np.linspace(0, hlen / sample_rate, hlen, endpoint=False)
                rng = np.random.default_rng(bar * 10 + beat)
                shaker = _bandpass(rng.standard_normal(hlen).astype(np.float32), 4500, 9000)
                perc[hs0:hs0 + hlen] += shaker * np.exp(-58.0 * ht).astype(np.float32) * 0.04

    pad_l = _lowpass(pad_l, 1550.0)
    pad_r = _lowpass(pad_r, 1550.0)
    arp_l = _lowpass(arp_l, 3400.0)
    arp_r = _lowpass(arp_r, 3400.0)

    d1 = int(0.16 * sample_rate)
    arp_l_wet = arp_l.copy()
    arp_r_wet = arp_r.copy()
    arp_l_wet[d1:] += arp_r[:-d1] * 0.24
    arp_r_wet[d1:] += arp_l[:-d1] * 0.24

    mix_l = pad_l + arp_l_wet + perc
    mix_r = pad_r + arp_r_wet + perc

    edge = min(int(0.03 * sample_rate), n_samples // 10)
    mix_l[:edge] *= np.linspace(0, 1, edge, dtype=np.float32)
    mix_r[:edge] *= np.linspace(0, 1, edge, dtype=np.float32)
    mix_l[-edge:] *= np.linspace(1, 0, edge, dtype=np.float32)
    mix_r[-edge:] *= np.linspace(1, 0, edge, dtype=np.float32)

    peak = max(float(np.max(np.abs(mix_l))), float(np.max(np.abs(mix_r))), 1e-6)
    mix_l = (mix_l / peak) * 0.65
    mix_r = (mix_r / peak) * 0.65
    return _write_stereo_wav(out_path, mix_l, mix_r, sample_rate)


def generate_sfx_whoosh(out_path: Path, sample_rate: int = SR) -> Path:
    """Sintesis air whoosh stereo halus (0.35 detik) berbasis pink-filtered sweep."""
    out_path = Path(out_path)
    if out_path.exists() and out_path.stat().st_size > 4000:
        return out_path

    dur = 0.35
    n = int(dur * sample_rate)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(42)
    white_l = rng.standard_normal(n).astype(np.float32)
    white_r = rng.standard_normal(n).astype(np.float32)

    low_band_l = _bandpass(white_l, 220.0, 950.0)
    high_band_l = _bandpass(white_l, 900.0, 3200.0)
    low_band_r = _bandpass(white_r, 220.0, 950.0)
    high_band_r = _bandpass(white_r, 900.0, 3200.0)

    env = (np.sin(np.pi * (t / dur)) ** 1.7).astype(np.float32)
    sweep = (t / dur).astype(np.float32)
    sig_l = ((1.0 - sweep) * low_band_l + sweep * high_band_l) * env
    sig_r = ((1.0 - sweep) * low_band_r + sweep * high_band_r) * env

    peak = max(float(np.max(np.abs(sig_l))), float(np.max(np.abs(sig_r))), 1e-6)
    return _write_stereo_wav(out_path, (sig_l / peak) * 0.72, (sig_r / peak) * 0.72, sample_rate)


def generate_sfx_pop(out_path: Path, sample_rate: int = SR) -> Path:
    """Sintesis tactile UI pop (0.14 detik) untuk animasi kartu & badge muncul."""
    out_path = Path(out_path)
    if out_path.exists() and out_path.stat().st_size > 2000:
        return out_path

    dur = 0.14
    n = int(dur * sample_rate)
    t = np.linspace(0, dur, n, endpoint=False)
    freq = 360.0 + 520.0 * np.exp(-32.0 * t)
    phase = 2.0 * np.pi * np.cumsum(freq) / sample_rate
    env = (1.0 - np.exp(-260.0 * t)) * np.exp(-28.0 * t)
    sig = (np.sin(phase) * env).astype(np.float32)
    peak = max(float(np.max(np.abs(sig))), 1e-6)
    sig = (sig / peak) * 0.72
    return _write_stereo_wav(out_path, sig, sig, sample_rate)


def generate_sfx_impact(out_path: Path, sample_rate: int = SR) -> Path:
    """Sintesis sub-bass impact halus (0.45 detik) untuk Hook pembuka & Plot Twist."""
    out_path = Path(out_path)
    if out_path.exists() and out_path.stat().st_size > 4000:
        return out_path

    dur = 0.45
    n = int(dur * sample_rate)
    t = np.linspace(0, dur, n, endpoint=False)
    freq = 36.0 + 70.0 * np.exp(-16.0 * t)
    phase = 2.0 * np.pi * np.cumsum(freq) / sample_rate
    sub = np.sin(phase) * np.exp(-7.5 * t) * (1.0 - np.exp(-220.0 * t))

    rng = np.random.default_rng(99)
    air = _lowpass(rng.standard_normal(n).astype(np.float32), 650.0) * np.exp(-18.0 * t) * 0.35
    sig = (sub * 0.85 + air).astype(np.float32)
    peak = max(float(np.max(np.abs(sig))), 1e-6)
    sig = (sig / peak) * 0.78
    return _write_stereo_wav(out_path, sig, sig, sample_rate)


def generate_sfx_ding(out_path: Path, sample_rate: int = SR) -> Path:
    """Sintesis chime harmoni hangat (0.65 detik) untuk momen Eureka & Twist."""
    out_path = Path(out_path)
    if out_path.exists() and out_path.stat().st_size > 4000:
        return out_path

    dur = 0.65
    n = int(dur * sample_rate)
    t = np.linspace(0, dur, n, endpoint=False)
    freqs = [783.99, 987.77, 1174.66]  # G5 - B5 - D6 shimmer triad
    sig_l = np.zeros(n, dtype=np.float32)
    sig_r = np.zeros(n, dtype=np.float32)
    for idx, f in enumerate(freqs):
        delay = idx * 0.032
        mask = (t >= delay).astype(np.float32)
        lt = np.maximum(0.0, t - delay)
        env = (1.0 - np.exp(-120.0 * lt)) * np.exp(-5.8 * lt) * mask
        tone = (0.72 * np.sin(2 * np.pi * f * lt) + 0.22 * np.sin(2 * np.pi * f * 2.0 * lt)) * env
        sig_l += (tone * (0.95 - idx * 0.15)).astype(np.float32)
        sig_r += (tone * (0.65 + idx * 0.15)).astype(np.float32)

    peak = max(float(np.max(np.abs(sig_l))), float(np.max(np.abs(sig_r))), 1e-6)
    return _write_stereo_wav(out_path, (sig_l / peak) * 0.72, (sig_r / peak) * 0.72, sample_rate)


def generate_sfx_kaching(out_path: Path, sample_rate: int = SR) -> Path:
    """Sintesis efek suara uang / koin Ka-ching halus (0.48 detik)."""
    out_path = Path(out_path)
    if out_path.exists() and out_path.stat().st_size > 4000:
        return out_path

    dur = 0.48
    n = int(dur * sample_rate)
    t = np.linspace(0, dur, n, endpoint=False)
    t2 = np.maximum(0.0, t - 0.08)
    m2 = (t >= 0.08).astype(np.float32)
    s1 = np.sin(2 * np.pi * 1318.5 * t) * np.exp(-12.0 * t) * (1.0 - np.exp(-200.0 * t))
    s2 = np.sin(2 * np.pi * 1760.0 * t2) * np.exp(-7.0 * t2) * m2
    sig = (0.5 * s1 + 0.7 * s2).astype(np.float32)
    peak = max(float(np.max(np.abs(sig))), 1e-6)
    sig = (sig / peak) * 0.70
    return _write_stereo_wav(out_path, sig, sig, sample_rate)


def generate_sfx_buzzer(out_path: Path, sample_rate: int = SR) -> Path:
    """Sintesis efek suara peringatan / mitos (0.32 detik) yang bersih."""
    out_path = Path(out_path)
    if out_path.exists() and out_path.stat().st_size > 2000:
        return out_path

    dur = 0.32
    n = int(dur * sample_rate)
    t = np.linspace(0, dur, n, endpoint=False)
    env = (1.0 - np.exp(-150.0 * t)) * np.exp(-7.5 * t)
    sig = _lowpass((0.6 * np.sin(2 * np.pi * 165 * t) + 0.4 * np.sin(2 * np.pi * 233 * t)) * env, 1200.0)
    peak = max(float(np.max(np.abs(sig))), 1e-6)
    sig = (sig / peak) * 0.68
    return _write_stereo_wav(out_path, sig, sig, sample_rate)


def generate_sfx_tick(out_path: Path, sample_rate: int = SR) -> Path:
    """Sintesis klik counter statistik halus (0.06 detik)."""
    out_path = Path(out_path)
    if out_path.exists() and out_path.stat().st_size > 1000:
        return out_path

    dur = 0.06
    n = int(dur * sample_rate)
    t = np.linspace(0, dur, n, endpoint=False)
    sig = (np.sin(2 * np.pi * 1100 * t) * np.exp(-70 * t) * (1.0 - np.exp(-300 * t))).astype(np.float32)
    peak = max(float(np.max(np.abs(sig))), 1e-6)
    sig = (sig / peak) * 0.65
    return _write_stereo_wav(out_path, sig, sig, sample_rate)


def generate_bgm_for_mood(out_path: Path, mood: str = "playful", duration_seconds: int = 32, sample_rate: int = SR) -> Path:
    """Sintesis BGM 44.1 kHz stereo ceria sesuai mood ('playful' | 'adventure' | 'mystery')."""
    out_path = Path(out_path)
    if out_path.exists() and out_path.stat().st_size > 50000:
        return out_path

    cfg = {
        "playful": {
            "bpm": 118.0,
            "chords": [
                [261.63, 329.63, 392.00, 493.88, 587.33],  # Cmaj9
                [220.00, 261.63, 329.63, 392.00, 493.88],  # Am9
                [174.61, 220.00, 261.63, 329.63, 392.00],  # Fmaj9
                [196.00, 246.94, 293.66, 392.00, 440.00],  # G6
            ],
            "basses": [130.81, 110.00, 87.31, 98.00],
            "arp": [0, 2, 4, 3, 1, 4, 2, 3],
            "woodblock": 920.0,
        },
        "adventure": {
            "bpm": 114.0,
            "chords": [
                [293.66, 369.99, 440.00, 523.25, 659.25],  # D9/D6 feel
                [220.00, 277.18, 329.63, 440.00, 554.37],  # A
                [246.94, 293.66, 369.99, 440.00, 587.33],  # Bm7
                [196.00, 246.94, 293.66, 392.00, 493.88],  # Gmaj7
            ],
            "basses": [146.83, 110.00, 123.47, 98.00],
            "arp": [0, 1, 3, 2, 4, 2, 3, 1],
            "woodblock": 780.0,
        },
        "mystery": {
            "bpm": 110.0,
            "chords": [
                [220.00, 261.63, 329.63, 392.00, 493.88],  # Am9
                [174.61, 220.00, 261.63, 349.23, 440.00],  # Fmaj7
                [261.63, 329.63, 392.00, 493.88, 523.25],  # Cmaj7
                [196.00, 246.94, 311.13, 392.00, 493.88],  # G/B sparkle
            ],
            "basses": [110.00, 87.31, 130.81, 98.00],
            "arp": [0, 3, 2, 4, 1, 2, 4, 3],
            "woodblock": 1060.0,
        },
    }.get(mood, None)
    if cfg is None:
        return generate_ambient_bgm(out_path, duration_seconds=duration_seconds, sample_rate=sample_rate)

    bpm = cfg["bpm"]
    beat_sec = 60.0 / bpm
    bar_sec = beat_sec * 4.0
    num_bars = max(4, round(duration_seconds / bar_sec / 4) * 4)
    total_dur = num_bars * bar_sec
    n_samples = int(total_dur * sample_rate)

    pad_l = np.zeros(n_samples, dtype=np.float32)
    pad_r = np.zeros(n_samples, dtype=np.float32)
    arp_l = np.zeros(n_samples, dtype=np.float32)
    arp_r = np.zeros(n_samples, dtype=np.float32)
    perc = np.zeros(n_samples, dtype=np.float32)

    chords = cfg["chords"]
    basses = cfg["basses"]
    arp_pattern = cfg["arp"]
    wb_freq = cfg["woodblock"]

    for bar in range(num_bars):
        c_idx = bar % len(chords)
        chord = chords[c_idx]
        s0 = int(bar * bar_sec * sample_rate)
        s1 = min(n_samples, int((bar + 1) * bar_sec * sample_rate))
        seg_len = s1 - s0
        if seg_len <= 0:
            continue

        lt = np.linspace(0, seg_len / sample_rate, seg_len, endpoint=False)
        env = np.ones(seg_len, dtype=np.float32)
        fade = min(int(0.14 * sample_rate), seg_len // 4)
        env[:fade] = np.linspace(0.0, 1.0, fade)
        env[-fade:] = np.linspace(1.0, 0.0, fade)

        c_sig_l = np.zeros(seg_len, dtype=np.float32)
        c_sig_r = np.zeros(seg_len, dtype=np.float32)
        for fi, f in enumerate(chord[:4]):
            detune = 1.002 if fi % 2 == 0 else 0.998
            c_sig_l += (0.56 * np.sin(2 * np.pi * f * lt) + 0.16 * np.sin(2 * np.pi * f * detune * lt)).astype(np.float32)
            c_sig_r += (0.56 * np.sin(2 * np.pi * f * detune * lt) + 0.16 * np.sin(2 * np.pi * f * lt)).astype(np.float32)

        # Bass pizzicato memantul setiap 2 ketukan
        bf = basses[c_idx]
        for bbeat in (0, 2):
            bs0 = s0 + int(bbeat * beat_sec * sample_rate)
            blen = min(n_samples - bs0, int(0.45 * sample_rate))
            if blen > 10:
                bt = np.linspace(0, blen / sample_rate, blen, endpoint=False)
                b_env = (1.0 - np.exp(-200.0 * bt)) * np.exp(-5.5 * bt)
                sub = (0.48 * np.sin(2 * np.pi * bf * bt) + 0.16 * np.sin(2 * np.pi * bf * 2.0 * bt)) * b_env
                pad_l[bs0:bs0 + blen] += (sub * 0.28).astype(np.float32)
                pad_r[bs0:bs0 + blen] += (sub * 0.28).astype(np.float32)

        pad_l[s0:s1] += (c_sig_l / 4.0) * env * 0.28
        pad_r[s0:s1] += (c_sig_r / 4.0) * env * 0.28

        # Melodi marimba / kalimba / celesta lincah 8 langkah per bar
        steps_in_bar = 8
        step_dur = bar_sec / steps_in_bar
        for step in range(steps_in_bar):
            oct_mul = 2.0 if step in (1, 3, 5, 7) else 1.0
            note_f = chord[arp_pattern[step] % len(chord)] * oct_mul
            ns0 = s0 + int(step * step_dur * sample_rate)
            note_len = min(n_samples - ns0, int(0.24 * sample_rate))
            if note_len <= 10:
                continue
            nt = np.linspace(0, note_len / sample_rate, note_len, endpoint=False)
            n_env = (1.0 - np.exp(-220.0 * nt)) * np.exp(-13.5 * nt)
            harmonic = 0.28 if mood == "mystery" else 0.20
            pluck = (0.76 * np.sin(2 * np.pi * note_f * nt) + harmonic * np.sin(2 * np.pi * note_f * 2.0 * nt)) * n_env
            pan = 0.28 + 0.44 * (step % 2)
            arp_l[ns0:ns0 + note_len] += (pluck * (1.0 - pan * 0.5) * 0.30).astype(np.float32)
            arp_r[ns0:ns0 + note_len] += (pluck * (0.5 + pan * 0.5) * 0.30).astype(np.float32)

        # Kick lembut + woodblock / clap kartun
        for beat in range(4):
            ks0 = s0 + int(beat * beat_sec * sample_rate)
            klen = min(n_samples - ks0, int(0.11 * sample_rate))
            if klen > 10:
                kt = np.linspace(0, klen / sample_rate, klen, endpoint=False)
                kf = 64.0 + 72.0 * np.exp(-42.0 * kt)
                phase = 2.0 * np.pi * np.cumsum(kf) / sample_rate
                k_env = np.exp(-24.0 * kt) * (1.0 - np.exp(-280.0 * kt))
                perc[ks0:ks0 + klen] += (np.sin(phase) * k_env * 0.18).astype(np.float32)

            if beat in (1, 3):
                ws0 = s0 + int(beat * beat_sec * sample_rate)
                wlen = min(n_samples - ws0, int(0.06 * sample_rate))
                if wlen > 10:
                    wt = np.linspace(0, wlen / sample_rate, wlen, endpoint=False)
                    wb = np.sin(2 * np.pi * wb_freq * wt) * np.exp(-62.0 * wt) * (1.0 - np.exp(-320.0 * wt))
                    perc[ws0:ws0 + wlen] += (wb * 0.10).astype(np.float32)

            hs0 = s0 + int((beat + 0.5) * beat_sec * sample_rate)
            hlen = min(n_samples - hs0, int(0.045 * sample_rate))
            if hlen > 10:
                ht = np.linspace(0, hlen / sample_rate, hlen, endpoint=False)
                rng = np.random.default_rng(bar * 17 + beat)
                shaker = _bandpass(rng.standard_normal(hlen).astype(np.float32), 4500, 9500)
                perc[hs0:hs0 + hlen] += shaker * np.exp(-64.0 * ht).astype(np.float32) * 0.045

    pad_l = _lowpass(pad_l, 1500.0)
    pad_r = _lowpass(pad_r, 1500.0)
    arp_l = _lowpass(arp_l, 3600.0)
    arp_r = _lowpass(arp_r, 3600.0)

    d1 = int(0.14 * sample_rate)
    arp_l_wet = arp_l.copy()
    arp_r_wet = arp_r.copy()
    arp_l_wet[d1:] += arp_r[:-d1] * 0.22
    arp_r_wet[d1:] += arp_l[:-d1] * 0.22

    mix_l = pad_l + arp_l_wet + perc
    mix_r = pad_r + arp_r_wet + perc
    edge = min(int(0.025 * sample_rate), n_samples // 10)
    mix_l[:edge] *= np.linspace(0, 1, edge, dtype=np.float32)
    mix_r[:edge] *= np.linspace(0, 1, edge, dtype=np.float32)
    mix_l[-edge:] *= np.linspace(1, 0, edge, dtype=np.float32)
    mix_r[-edge:] *= np.linspace(1, 0, edge, dtype=np.float32)

    peak = max(float(np.max(np.abs(mix_l))), float(np.max(np.abs(mix_r))), 1e-6)
    return _write_stereo_wav(out_path, (mix_l / peak) * 0.68, (mix_r / peak) * 0.68, sample_rate)


def generate_sfx_boing(out_path: Path, sample_rate: int = SR) -> Path:
    """Sintesis SFX kartun memantul (boing, 0.36 detik) untuk momen kaget & lompatan lucu."""
    out_path = Path(out_path)
    if out_path.exists() and out_path.stat().st_size > 4000:
        return out_path

    dur = 0.36
    n = int(dur * sample_rate)
    t = np.linspace(0, dur, n, endpoint=False)
    freq = 210.0 + 360.0 * (1.0 - np.exp(-9.0 * t)) + 42.0 * np.sin(2 * np.pi * 18.0 * t)
    phase = 2.0 * np.pi * np.cumsum(freq) / sample_rate
    env = (1.0 - np.exp(-220.0 * t)) * np.exp(-6.2 * t)
    sig = (0.78 * np.sin(phase) + 0.22 * np.sin(2.0 * phase)) * env
    sig = _lowpass(sig.astype(np.float32), 2600.0)
    peak = max(float(np.max(np.abs(sig))), 1e-6)
    sig = (sig / peak) * 0.72
    return _write_stereo_wav(out_path, sig, sig, sample_rate)


def generate_sfx_sparkle(out_path: Path, sample_rate: int = SR) -> Path:
    """Sintesis SFX gemerlap arpeggio 5 nada (0.58 detik) untuk twist & eureka."""
    out_path = Path(out_path)
    if out_path.exists() and out_path.stat().st_size > 4000:
        return out_path

    dur = 0.58
    n = int(dur * sample_rate)
    t = np.linspace(0, dur, n, endpoint=False)
    freqs = [783.99, 987.77, 1174.66, 1567.98, 1975.53]
    sig_l = np.zeros(n, dtype=np.float32)
    sig_r = np.zeros(n, dtype=np.float32)
    for idx, f in enumerate(freqs):
        delay = idx * 0.042
        mask = (t >= delay).astype(np.float32)
        lt = np.maximum(0.0, t - delay)
        env = (1.0 - np.exp(-150.0 * lt)) * np.exp(-6.5 * lt) * mask
        tone = (0.78 * np.sin(2 * np.pi * f * lt) + 0.22 * np.sin(2 * np.pi * f * 2.0 * lt)) * env
        pan = idx / max(1, len(freqs) - 1)
        sig_l += (tone * (1.0 - 0.35 * pan)).astype(np.float32)
        sig_r += (tone * (0.65 + 0.35 * pan)).astype(np.float32)

    peak = max(float(np.max(np.abs(sig_l))), float(np.max(np.abs(sig_r))), 1e-6)
    return _write_stereo_wav(out_path, (sig_l / peak) * 0.70, (sig_r / peak) * 0.70, sample_rate)


def _mood_for_theme(theme: str) -> str:
    t = (theme or "").lower()
    if t == "world_atlas":
        return "adventure"
    if t in ("storybook_warm", "cosmos", "bio_lab", "nature_earth", "engineering"):
        return "mystery"
    return "playful"


def ensure_audio_assets(theme: str = "doraemon_day") -> dict[str, Path]:
    """Pastikan seluruh aset audio v4 (3 mood BGM + SFX kartun) tersedia."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    custom_bgm = _find_custom_bgm()
    mood = _mood_for_theme(theme)
    bgm_map = {
        "playful": generate_bgm_for_mood(ASSETS_DIR / "bgm_playful_v4.wav", mood="playful", duration_seconds=32),
        "adventure": generate_bgm_for_mood(ASSETS_DIR / "bgm_adventure_v4.wav", mood="adventure", duration_seconds=32),
        "mystery": generate_bgm_for_mood(ASSETS_DIR / "bgm_mystery_v4.wav", mood="mystery", duration_seconds=32),
    }
    bgm_path = custom_bgm if custom_bgm else bgm_map[mood]
    whoosh = generate_sfx_whoosh(ASSETS_DIR / "sfx_whoosh_v2.wav")
    ding = generate_sfx_ding(ASSETS_DIR / "sfx_ding_v2.wav")
    pop = generate_sfx_pop(ASSETS_DIR / "sfx_pop_v2.wav")
    impact = generate_sfx_impact(ASSETS_DIR / "sfx_impact_v2.wav")
    kaching = generate_sfx_kaching(ASSETS_DIR / "sfx_kaching_v2.wav")
    buzzer = generate_sfx_buzzer(ASSETS_DIR / "sfx_buzzer_v2.wav")
    tick = generate_sfx_tick(ASSETS_DIR / "sfx_tick_v2.wav")
    boing = generate_sfx_boing(ASSETS_DIR / "sfx_boing_v4.wav")
    sparkle = generate_sfx_sparkle(ASSETS_DIR / "sfx_sparkle_v4.wav")

    return {
        "bgm": bgm_path,
        "whoosh": whoosh,
        "ding": ding,
        "reveal": sparkle,
        "pop": pop,
        "impact": impact,
        "kaching": kaching,
        "buzzer": buzzer,
        "tick": tick,
        "boing": boing,
        "sparkle": sparkle,
    }


def detect_contextual_sfx(words_data: list[dict]) -> list[tuple[float, str]]:
    """Deteksi kata kunci spesifik dan petakan ke SFX yang relevan beserta timestamp milidetiknya."""
    sfx_events: list[tuple[float, str]] = []
    last_trigger_time = -2.0  # cegah tumpang tindih berlebihan

    kaching_words = {"uang", "cuan", "kaya", "rupiah", "miliaran", "dolar", "harga", "beli", "omset"}
    buzzer_words = {"salah", "mitos", "bahaya", "bohong", "keliru", "fatal", "racun", "jangan"}
    ding_words = {"ternyata", "rahasia", "fakta", "kunci", "ajaib", "terbukti", "unik"}

    for w in words_data:
        text_clean = w.get("word", "").lower().strip(".,!?\"'")
        start_t = float(w.get("start", 0.0))

        if start_t - last_trigger_time < 1.5:
            continue

        if text_clean in kaching_words:
            sfx_events.append((start_t, "kaching"))
            last_trigger_time = start_t
        elif text_clean in buzzer_words:
            sfx_events.append((start_t, "buzzer"))
            last_trigger_time = start_t
        elif text_clean in ding_words:
            sfx_events.append((start_t, "ding"))
            last_trigger_time = start_t

    return sfx_events


def mix_production_audio(narration_path: Path, out_path: Path,
                         scene_durations: list[float] | None = None,
                         include_bgm: bool = True,
                         include_sfx: bool = True,
                         contextual_sfx: list[tuple[float, str]] | None = None,
                         beat_sfx_events: list[tuple[float, str]] | None = None,
                         bgm_volume: float = 0.18,
                         theme: str = "doraemon_day") -> Path:
    """Rakit soundtrack profesional: Vokal + BGM sidechain ducking + SFX beat & kontekstual."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if not include_bgm and not include_sfx:
        out_path.write_bytes(narration_path.read_bytes())
        return out_path

    assets = ensure_audio_assets(theme=theme)

    inputs = ["-i", str(narration_path)]
    filters = [
        "[0:a]aformat=sample_rates=44100:channel_layouts=stereo,"
        "highpass=f=75,"
        "equalizer=f=160:t=q:w=1.1:g=1.8,"
        "equalizer=f=3800:t=q:w=1.4:g=1.2,"
        "equalizer=f=10500:t=q:w=1.0:g=1.0,"
        "acompressor=threshold=-20dB:ratio=2.2:attack=10:release=120,"
        "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[voc_norm]",
    ]
    mix_labels: list[str] = []
    next_input_idx = 1

    if include_bgm:
        inputs.extend(["-stream_loop", "-1", "-i", str(assets["bgm"])])
        filters[0] += ";[voc_norm]asplit=2[voc_main][voc_sc]"
        filters.append(
            f"[{next_input_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,"
            f"volume={bgm_volume}[bgm_lvl];"
            "[bgm_lvl][voc_sc]sidechaincompress=threshold=0.025:ratio=5:attack=30:release=400[bgm_duck]"
        )
        mix_labels.extend(["[voc_main]", "[bgm_duck]"])
        next_input_idx += 1
    else:
        mix_labels.append("[voc_norm]")

    # Gabungkan beat SFX + contextual SFX sambil mencegah tabrakan terlalu rapat (< 1.2s)
    combined_sfx: list[tuple[float, str, float]] = []
    if include_sfx:
        sfx_vol_map = {
            "impact": 0.34,
            "whoosh": 0.28,
            "pop": 0.24,
            "reveal": 0.34,
            "ding": 0.32,
            "tick": 0.24,
            "kaching": 0.30,
            "buzzer": 0.28,
            "boing": 0.30,
            "sparkle": 0.32,
        }
        if beat_sfx_events:
            for t_sec, sfx_type in beat_sfx_events:
                if sfx_type and sfx_type != "none" and sfx_type in assets:
                    combined_sfx.append((max(0.0, float(t_sec)), sfx_type, sfx_vol_map.get(sfx_type, 0.28)))
        elif scene_durations:
            t_acc = 0.0
            for idx, d in enumerate(scene_durations[:-1]):
                t_acc += float(d)
                sfx_t = "ding" if idx == 1 else "whoosh"
                combined_sfx.append((t_acc, sfx_t, sfx_vol_map.get(sfx_t, 0.28)))

        if contextual_sfx:
            for t_sec, sfx_type in contextual_sfx[:4]:
                if sfx_type in assets:
                    combined_sfx.append((max(0.0, float(t_sec)), sfx_type, sfx_vol_map.get(sfx_type, 0.26)))

        combined_sfx.sort(key=lambda item: item[0])
        filtered_sfx: list[tuple[float, str, float]] = []
        last_t = -2.0
        for t_sec, sfx_type, vol in combined_sfx:
            if t_sec - last_t >= 1.15:
                filtered_sfx.append((t_sec, sfx_type, vol))
                last_t = t_sec
            if len(filtered_sfx) >= 12:
                break

        for idx, (t_sec, sfx_type, vol) in enumerate(filtered_sfx):
            asset_path = assets[sfx_type]
            delay_ms = int(t_sec * 1000)
            lbl = f"sfx{idx}"
            inputs.extend(["-i", str(asset_path)])
            filters.append(
                f"[{next_input_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,"
                f"adelay={delay_ms}|{delay_ms},volume={vol:.2f}[{lbl}]"
            )
            mix_labels.append(f"[{lbl}]")
            next_input_idx += 1

    mix_str = "".join(mix_labels) + f"amix=inputs={len(mix_labels)}:duration=first:dropout_transition=2:normalize=0[aout]"
    filter_complex = ";".join(filters) + ";" + mix_str

    cmd = ["ffmpeg", "-y"] + inputs + [
        "-filter_complex", filter_complex,
        "-map", "[aout]", "-ar", "44100", "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(out_path)
    ]

    subprocess.run(cmd, check=True, capture_output=True)
    return out_path
