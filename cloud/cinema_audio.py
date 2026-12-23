"""Trailer-grade Cinema Audio Engine (runs cleanly on both Windows & Linux GitHub Actions!).

- Synthesizes a rich dark F-minor atmospheric sub-bass drone (43.65 Hz + 65.41 Hz + 103.83 Hz)
- Adds soft velvet 72 BPM heartbeat kick (automatically cuts to SILENCE during dramatic pause beats!)
- Adds deep exponential sub-bass boom drops on exact impact/dual-depth reveal timestamps
- Adds airy low-pass silk whooshes right on scene transitions (zero harsh click-click SFX!)
- Masters Edge-TTS voiceover with warm chest EQ + presence + gentle broadcast compression & limiter
"""
import math
import os
import subprocess
import wave

import imageio_ffmpeg
import numpy as np

SR = 44100


def master_voiceover(vo_in: str, vo_out_wav: str) -> float:
    """Apply warm movie-trailer voice mastering chain and return exact duration in seconds."""
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    os.makedirs(os.path.dirname(vo_out_wav), exist_ok=True)
    subprocess.run(
        [
            ff, "-y", "-i", vo_in,
            "-af", (
                "highpass=f=68,"
                "equalizer=f=138:width_type=o:width=1.4:g=3.2,"
                "equalizer=f=2900:width_type=o:width=1.2:g=1.6,"
                "equalizer=f=8500:width_type=o:width=1.8:g=1.4,"
                "acompressor=threshold=-19dB:ratio=3.2:attack=10:release=150:makeup=2.4,"
                "alimiter=limit=0.92"
            ),
            "-ar", str(SR), "-ac", "2", vo_out_wav,
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    with wave.open(vo_out_wav, "rb") as w:
        return w.getnframes() / float(w.getframerate())


def build_cinema_bed(
    duration_sec: float,
    out_wav: str,
    drop_times: list[float] | None = None,
    whoosh_times: list[float] | None = None,
    silence_windows: list[tuple[float, float]] | None = None,
) -> str:
    """Generate stereo cinema F-minor drone + heartbeat kick + sub booms + airy whooshes."""
    dur = max(4.0, float(duration_sec))
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float64)

    lfo1 = 0.55 + 0.45 * np.sin(2 * math.pi * 0.10 * t)
    lfo2 = 0.50 + 0.50 * np.sin(2 * math.pi * 0.065 * t + 1.3)
    L = (
        0.24 * np.sin(2 * math.pi * 43.65 * t)
        + 0.14 * np.sin(2 * math.pi * 65.41 * t + 0.2) * lfo1
        + 0.08 * np.sin(2 * math.pi * 103.83 * t) * lfo2
        + 0.04 * np.sin(2 * math.pi * 130.81 * t + 0.5) * lfo1
    )
    R = (
        0.24 * np.sin(2 * math.pi * 43.65 * t + 0.16)
        + 0.14 * np.sin(2 * math.pi * 65.62 * t + 0.7) * lfo1
        + 0.08 * np.sin(2 * math.pi * 104.05 * t + 0.4) * lfo2
        + 0.04 * np.sin(2 * math.pi * 130.55 * t + 1.1) * lfo1
    )

    env = np.clip(t / 0.24, 0, 1) * np.clip((dur - t) / 0.90, 0, 1)
    L *= env
    R *= env

    sil = silence_windows or []

    def in_silence(ts: float) -> bool:
        return any(a <= ts <= b for a, b in sil)

    # Soft velvet 70 BPM heartbeat kick
    beat_t = 0.10
    while beat_t < dur - 1.1:
        if not in_silence(beat_t):
            i0 = int(beat_t * SR)
            i1 = min(n, i0 + int(0.42 * SR))
            if i1 > i0:
                tk = np.arange(i1 - i0, dtype=np.float64) / SR
                freq = 38.0 + 52.0 * np.exp(-tk * 14.0)
                phase = 2 * math.pi * np.cumsum(freq) / SR
                sig = np.sin(phase) * np.exp(-tk * 7.2) * np.clip(tk / 0.008, 0, 1) * 0.28
                L[i0:i1] += sig
                R[i0:i1] += sig
        beat_t += 60.0 / 70.0

    # Deep sub-bass boom drops on reveals
    for dt in (drop_times or [0.02]):
        if dt < 0 or dt >= dur - 0.3:
            continue
        i0 = int(dt * SR)
        i1 = min(n, i0 + int(1.65 * SR))
        if i1 > i0:
            td = np.arange(i1 - i0, dtype=np.float64) / SR
            freq = 32.0 + 76.0 * np.exp(-td * 4.8)
            phase = 2 * math.pi * np.cumsum(freq) / SR
            sig = np.tanh(np.sin(phase) * 1.25) * np.exp(-td * 2.15) * np.clip(td / 0.015, 0, 1) * 0.56
            L[i0:i1] += sig
            R[i0:i1] += sig

    # Airy silk low-pass whooshes on scene transitions
    rng = np.random.default_rng(2712)
    for wt in (whoosh_times or []):
        i0 = max(0, int((wt - 0.25) * SR))
        i1 = min(n, i0 + int(0.56 * SR))
        if i1 - i0 < 120:
            continue
        m = i1 - i0
        tw = np.linspace(0, 1, m)
        noise = rng.standard_normal(m)
        sm = np.convolve(noise, np.ones(85) / 85, mode="same")
        sm = np.convolve(sm, np.ones(45) / 45, mode="same")
        sig = sm / (np.max(np.abs(sm)) + 1e-6) * (np.sin(math.pi * tw) ** 1.8) * 0.16
        pan = np.linspace(-0.4, 0.4, m)
        L[i0:i1] += sig * (0.7 - pan * 0.35)
        R[i0:i1] += sig * (0.7 + pan * 0.35)

    stereo = np.stack([L, R], axis=1)
    peak = float(np.max(np.abs(stereo)) + 1e-6)
    pcm = np.clip((stereo / peak) * 0.72 * 32767.0, -32768, 32767).astype(np.int16)
    os.makedirs(os.path.dirname(out_wav), exist_ok=True)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return out_wav
