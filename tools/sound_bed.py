#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["numpy", "scipy"]
# needs = ["ffmpeg and ffprobe on PATH"]
# ///
"""
sound_bed.py - procedural background music, scene-bound sound effects, and sidechain-ducked mix.

Generates a full-length, multi-section stereo music bed (no short audible loop, no external samples
or paid APIs), synthesizes short tactile SFX aligned to scene cues (mapped through timemap.json),
and mixes voice + music + SFX with smooth lookahead sidechain ducking and two-pass EBU R128
loudness normalization (-14 LUFS, <= -1.5 dBTP).

Themes (--theme):
  traffic   108 BPM, F major / D minor groove (light, rhythmic, forward motion)
  vault      92 BPM, D Dorian / minor (warm, mysterious, intimate)
  retro     102 BPM, C major / A minor lofi swing (nostalgic, playful)
  tension    98 BPM, E minor investigative groove (light suspense, clean resolution)

usage
  python3 tools/sound_bed.py --voice fit/voice.wav --out audio/mix.wav --theme retro \\
      [--duration 43.63] [--outro-start 39.78] [--story story.js] [--words voice/words.json] \\
      [--timemap audio/timemap.json] [--cues audio/cues.json] [--cues-extra extra.json] \\
      [--music-out music.wav] [--cues-out cues_video.json] [--sfx-dir sfx/] \\
      [--target-lufs -14.0] [--peak-dbtp -1.5] [--measure]
  python3 tools/sound_bed.py --selftest

Exit codes: 0 ok, 1 processing or selftest failed, 2 usage error.
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile

import numpy as np
from scipy import signal

SR = 48000
TR_LOWER = str.maketrans({"I": "ı", "İ": "i"})


# ---------------------------------------------------------------- ffmpeg I/O & loudness
def ff(args, data=None):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args],
                       input=data, capture_output=True)
    if r.returncode:
        raise RuntimeError("ffmpeg: " + r.stderr.decode("utf8", "replace")[:500])
    return r.stdout


def read_audio(path, sr=SR, mono=True):
    ch = "1" if mono else "2"
    raw = ff(["-i", path, "-vn", "-ac", ch, "-ar", str(sr), "-f", "f32le", "-"])
    x = np.frombuffer(raw, np.float32).copy()
    return x if mono else x.reshape(-1, 2)


def write_wav(path, x, sr=SR):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if x.ndim == 1:
        ch = "1"
        buf = np.clip(x, -1.0, 1.0).astype(np.float32).tobytes()
    else:
        ch = str(x.shape[1])
        buf = np.clip(x, -1.0, 1.0).astype(np.float32).tobytes()
    ff(["-f", "f32le", "-ar", str(sr), "-ac", ch, "-i", "-", "-c:a", "pcm_s16le", path], data=buf)


def measure_loudness(path):
    """Measure integrated LUFS, LRA (LU), and true peak (dBTP) via ffmpeg ebur128."""
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf8", errors="replace",
    )
    txt = r.stderr
    idx = txt.rfind("Summary:")
    block = txt[idx:] if idx >= 0 else txt
    mi = re.search(r"I:\s+(-?[\d.]+)\s+LUFS", block)
    mlra = re.search(r"LRA:\s+(-?[\d.]+)\s+LU", block)
    mtp = re.search(r"Peak:\s+(-?[\d.]+)\s+dBFS", block)
    if not mi:
        raise RuntimeError(f"could not measure loudness for {path}")
    return {
        "lufs": float(mi.group(1)),
        "lra": float(mlra.group(1)) if mlra else 0.0,
        "peak_dbtp": float(mtp.group(1)) if mtp else -99.0,
    }


def normalize_loudness(src, dst, target_lufs=-14.0, peak_dbtp=-1.5, lra=11.0, sr=SR):
    """Two-pass EBU R128 linear loudnorm matching loudness.sh."""
    r1 = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", src, "-vn",
         "-af", f"loudnorm=I={target_lufs}:TP={peak_dbtp}:LRA={lra}:print_format=json",
         "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf8", errors="replace",
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r1.stderr, re.S)
    if not m:
        raise RuntimeError("loudnorm pass 1 failed: " + r1.stderr[-400:])
    stats = json.loads(m.group(0))
    flt = (
        f"loudnorm=I={target_lufs}:TP={peak_dbtp}:LRA={lra}"
        f":measured_I={stats['input_i']}:measured_TP={stats['input_tp']}"
        f":measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}"
        f":offset={stats['target_offset']}:linear=true,aresample={sr}"
    )
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    with tempfile.TemporaryDirectory() as td_norm:
        p2 = os.path.join(td_norm, "pass2.wav")
        ff(["-i", src, "-vn", "-af", flt, "-ac", "2", "-c:a", "pcm_s16le", p2])
        meas = measure_loudness(p2)
        err = target_lufs - meas["lufs"]
        if abs(err) > 0.25 or meas["peak_dbtp"] > peak_dbtp + 0.05:
            max_gain = (peak_dbtp - 0.1) - meas["peak_dbtp"]
            trim_db = min(err, max_gain) if err > 0 else err
            if meas["peak_dbtp"] + trim_db > peak_dbtp:
                lim_lin = 10.0 ** ((peak_dbtp - 0.15) / 20.0)
                af_trim = f"volume={err:.3f}dB,alimiter=limit={lim_lin:.5f}:attack=5:release=50:level=false"
            else:
                af_trim = f"volume={trim_db:.3f}dB"
            ff(["-i", p2, "-vn", "-af", af_trim, "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le", dst])
            meas = measure_loudness(dst)
        else:
            with open(p2, "rb") as f_in, open(dst, "wb") as f_out:
                f_out.write(f_in.read())
    return meas


# ---------------------------------------------------------------- DSP helpers
def midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def biquad_peaking(fc, gain_db, q, sr=SR):
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / sr
    alpha = math.sin(w0) / (2.0 * q)
    cw = math.cos(w0)
    b = np.array([1.0 + alpha * a, -2.0 * cw, 1.0 - alpha * a], dtype=np.float64)
    aa = np.array([1.0 + alpha / a, -2.0 * cw, 1.0 - alpha / a], dtype=np.float64)
    return b / aa[0], aa / aa[0]


def biquad_lowshelf(fc, gain_db, sr=SR, slope=0.7):
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / sr
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / 2.0 * math.sqrt((a + 1.0 / a) * (1.0 / slope - 1.0) + 2.0)
    sq = 2.0 * math.sqrt(a) * alpha
    b = np.array([
        a * ((a + 1) - (a - 1) * cw + sq),
        2 * a * ((a - 1) - (a + 1) * cw),
        a * ((a + 1) - (a - 1) * cw - sq),
    ], dtype=np.float64)
    aa = np.array([
        (a + 1) + (a - 1) * cw + sq,
        -2 * ((a - 1) + (a + 1) * cw),
        (a + 1) + (a - 1) * cw - sq,
    ], dtype=np.float64)
    return b / aa[0], aa / aa[0]


def biquad_highshelf(fc, gain_db, sr=SR, slope=0.7):
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / sr
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / 2.0 * math.sqrt((a + 1.0 / a) * (1.0 / slope - 1.0) + 2.0)
    sq = 2.0 * math.sqrt(a) * alpha
    b = np.array([
        a * ((a + 1) + (a - 1) * cw + sq),
        -2 * a * ((a - 1) + (a + 1) * cw),
        a * ((a + 1) + (a - 1) * cw - sq),
    ], dtype=np.float64)
    aa = np.array([
        (a + 1) - (a - 1) * cw + sq,
        2 * ((a - 1) - (a + 1) * cw),
        (a + 1) - (a - 1) * cw - sq,
    ], dtype=np.float64)
    return b / aa[0], aa / aa[0]


def stereo_pan(mono, pan):
    """Equal-power pan in [-1, 1]. Returns shape (N, 2)."""
    ang = (np.clip(pan, -1.0, 1.0) + 1.0) * (math.pi / 4.0)
    out = np.empty((len(mono), 2), dtype=np.float64)
    out[:, 0] = mono * math.cos(ang)
    out[:, 1] = mono * math.sin(ang)
    return out


def mix_into(buf, sig, start_sample, gain=1.0):
    """Add mono or stereo signal into stereo buffer buf in place."""
    if start_sample >= len(buf):
        return
    if start_sample < 0:
        sig = sig[-start_sample:]
        start_sample = 0
    n = min(len(sig), len(buf) - start_sample)
    if n <= 0:
        return
    if sig.ndim == 1:
        buf[start_sample:start_sample + n, 0] += sig[:n] * gain
        buf[start_sample:start_sample + n, 1] += sig[:n] * gain
    else:
        buf[start_sample:start_sample + n] += sig[:n] * gain


def fdn_reverb(stereo, wet=0.22, decay=0.62, damp_hz=3200.0, sr=SR):
    """Lush, fast stereo Feedback Delay Network reverb using 4 mutually prime damped delay lines."""
    n = len(stereo)
    delays = [int(round(ms * sr / 1000.0)) for ms in (29.7, 37.1, 41.3, 47.9)]
    x_mid = 0.5 * (stereo[:, 0] + stereo[:, 1])
    x_side = 0.5 * (stereo[:, 0] - stereo[:, 1])
    pre = int(0.014 * sr)
    xm = np.pad(x_mid, (pre, 0))[:n]
    xs = np.pad(x_side, (pre, 0))[:n]
    lp_a = math.exp(-2.0 * math.pi * damp_hz / sr)
    c = 0.45 * lp_a + 0.25

    outs = []
    for k, d in enumerate(delays):
        inp = xm + (0.35 if k % 2 == 0 else -0.35) * xs
        g = decay * (0.94 + 0.02 * (k % 3))
        y = np.zeros(n, dtype=np.float64)
        # Vectorized block recursion (step = d): exact damped comb in ~O(N) NumPy ops
        y[:d] = inp[:d]
        pos = d
        while pos < n:
            end = min(n, pos + d)
            L = end - pos
            prev = y[pos - d:pos - d + L]
            prev1 = np.empty(L, dtype=np.float64)
            prev1[0] = y[pos - d - 1] if (pos - d - 1) >= 0 else 0.0
            if L > 1:
                prev1[1:] = prev[:-1]
            y[pos:end] = inp[pos:end] + g * ((1.0 - c) * prev + c * prev1)
            pos = end
        outs.append(y)

    rev_l = 0.28 * (outs[0] + outs[1] - 0.8 * outs[2] + 0.8 * outs[3])
    rev_r = 0.28 * (outs[0] - outs[1] + 0.8 * outs[2] + 0.8 * outs[3])
    # Fast block allpass diffusion
    ap_d = int(0.0067 * sr)
    ap_g = 0.52
    for arr_i, arr in enumerate((rev_l, rev_r)):
        out_ap = np.zeros(n, dtype=np.float64)
        out_ap[:ap_d] = -ap_g * arr[:ap_d]
        pos = ap_d
        while pos < n:
            end = min(n, pos + ap_d)
            L = end - pos
            out_ap[pos:end] = -ap_g * arr[pos:end] + arr[pos - ap_d:pos - ap_d + L] + ap_g * out_ap[pos - ap_d:pos - ap_d + L]
            pos = end
        if arr_i == 0:
            rev_l = out_ap
        else:
            rev_r = out_ap

    sos_lp = signal.butter(2, damp_hz, btype="low", fs=sr, output="sos")
    sos_hp = signal.butter(2, 160.0, btype="high", fs=sr, output="sos")
    rev = np.column_stack([
        signal.sosfilt(sos_hp, signal.sosfilt(sos_lp, rev_l)),
        signal.sosfilt(sos_hp, signal.sosfilt(sos_lp, rev_r)),
    ])
    return stereo * (1.0 - wet * 0.35) + rev * wet


# ---------------------------------------------------------------- Musical instruments
def synth_epiano(freq, dur, vel=0.7, warmth=0.65, sr=SR):
    """Warm electric piano / felt keys with soft FM tine transient and gentle stereo width."""
    tail = min(1.6, max(0.35, dur * 0.6))
    total = dur + tail
    n = int(total * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Attack + natural electric piano decay + release
    att = np.minimum(1.0, t / 0.008)
    dec = np.exp(-t / (1.4 + 0.7 * (220.0 / max(80.0, freq))))
    rel_idx = int(dur * sr)
    env = att * dec
    if rel_idx < n:
        r_t = np.arange(n - rel_idx, dtype=np.float64) / sr
        env[rel_idx:] *= np.exp(-r_t / max(0.12, tail * 0.35))
    # Subtle bell tine FM (adds crisp Rhodes sparkle without harshness)
    tine_env = np.exp(-t / 0.065) * (0.42 * (1.0 - 0.40 * warmth)) * vel
    mod = tine_env * np.sin(2.0 * math.pi * (freq * 7.0) * t)
    # Slight stereo chorus detune
    f_l = freq * 0.9992
    f_r = freq * 1.0008
    sig_l = (
        0.64 * np.sin(2.0 * math.pi * f_l * t + mod)
        + 0.25 * np.exp(-t / 0.65) * np.sin(2.0 * math.pi * 2.0 * f_l * t)
        + 0.13 * np.exp(-t / 0.38) * np.sin(2.0 * math.pi * 3.0 * f_l * t)
        + 0.07 * np.exp(-t / 0.22) * np.sin(2.0 * math.pi * 4.0 * f_l * t)
        + 0.04 * np.exp(-t / 0.14) * np.sin(2.0 * math.pi * 5.0 * f_l * t)
    )
    sig_r = (
        0.64 * np.sin(2.0 * math.pi * f_r * t + mod)
        + 0.25 * np.exp(-t / 0.65) * np.sin(2.0 * math.pi * 2.0 * f_r * t)
        + 0.13 * np.exp(-t / 0.38) * np.sin(2.0 * math.pi * 3.0 * f_r * t)
        + 0.07 * np.exp(-t / 0.22) * np.sin(2.0 * math.pi * 4.0 * f_r * t)
        + 0.04 * np.exp(-t / 0.14) * np.sin(2.0 * math.pi * 5.0 * f_r * t)
    )
    # Soft felt hammer thump
    thump = 0.08 * np.exp(-t / 0.012) * np.sin(2.0 * math.pi * 115.0 * t)
    out = np.column_stack([(sig_l + thump) * env, (sig_r + thump) * env]) * (vel * 0.27)
    fc = 3200.0 + (1.0 - warmth) * 2600.0 + vel * 1200.0
    sos = signal.butter(2, min(fc, sr * 0.42), btype="low", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos, out[:, 0])
    out[:, 1] = signal.sosfilt(sos, out[:, 1])
    return out


def synth_pluck(freq, dur, vel=0.7, brightness=0.55, rng=None, sr=SR):
    """Karplus-Strong physical-model plucked string (nylon guitar / pizzicato / harp), C-fast via lfilter."""
    if rng is None:
        rng = np.random.default_rng(0)
    total = min(2.2, max(0.35, dur + 0.45))
    n = int(total * sr)
    period = sr / max(55.0, freq)
    d = max(4, int(math.floor(period - 0.5)))
    frac = period - 0.5 - d
    # Smooth warm finger-pluck excitation burst
    exc_len = min(n, d + 12)
    noise = rng.standard_normal(exc_len)
    sos_ex = signal.butter(2, min(sr * 0.42, 2200.0 + brightness * 4200.0), btype="low", fs=sr, output="sos")
    burst = signal.sosfilt(sos_ex, noise)
    burst -= np.mean(burst)
    # Pick-position comb softens harsh upper partials
    pick_d = max(2, int(d * 0.20))
    if pick_d < len(burst):
        burst[pick_d:] -= 0.38 * burst[:-pick_d]
    exc = np.zeros(n, dtype=np.float64)
    exc[:exc_len] = burst * np.hanning(exc_len)
    # Fractional-delay lowpass feedback filter in C
    damp = 0.992 + 0.005 * min(1.0, brightness) - 0.003 * (freq / 880.0)
    damp = max(0.978, min(0.997, damp))
    # Combine two-point average (0.5, 0.5) with linear fractional interpolation (1-frac, frac)
    w0 = 0.5 * (1.0 - frac)
    w1 = 0.5
    w2 = 0.5 * frac
    a = np.zeros(d + 3, dtype=np.float64)
    a[0] = 1.0
    a[d] = -damp * w0
    a[d + 1] = -damp * w1
    a[d + 2] = -damp * w2
    y = signal.lfilter([1.0], a, exc)
    # Release fade after dur
    t = np.arange(n, dtype=np.float64) / sr
    env = np.minimum(1.0, t / 0.004)
    rel_idx = int(dur * sr)
    if rel_idx < n:
        r_t = np.arange(n - rel_idx, dtype=np.float64) / sr
        env[rel_idx:] *= np.exp(-r_t / 0.14)
    y = y * env
    # Subtle acoustic body warmth
    b_body, a_body = biquad_peaking(230.0, 3.0, 1.4, sr)
    y = signal.lfilter(b_body, a_body, y)
    peak = np.max(np.abs(y)) + 1e-9
    return (y / peak) * (vel * 0.22)


def synth_marimba(freq, dur, vel=0.65, sr=SR):
    """Warm wooden marimba / kalimba mallet note."""
    total = min(1.2, max(0.28, dur + 0.25))
    n = int(total * sr)
    t = np.arange(n, dtype=np.float64) / sr
    att = np.minimum(1.0, t / 0.004)
    fund = np.sin(2.0 * math.pi * freq * t) * np.exp(-t / (0.28 + 0.12 * (300.0 / max(150.0, freq))))
    over = 0.22 * np.sin(2.0 * math.pi * (freq * 3.98) * t) * np.exp(-t / 0.035)
    knock = 0.12 * np.sin(2.0 * math.pi * (freq * 1.99) * t) * np.exp(-t / 0.020)
    y = att * (fund + over + knock) * (vel * 0.25)
    return y


def synth_bass(freq, dur, vel=0.75, muted=False, sr=SR):
    """Warm upright / mellow electric bass that translates cleanly on phone speakers."""
    total = dur + 0.22
    n = int(total * sr)
    t = np.arange(n, dtype=np.float64) / sr
    att = np.minimum(1.0, t / 0.012)
    tau = 0.42 if muted else max(0.55, dur * 1.15)
    env = att * np.exp(-t / tau)
    rel_idx = int(dur * sr)
    if rel_idx < n:
        r_t = np.arange(n - rel_idx, dtype=np.float64) / sr
        env[rel_idx:] *= np.exp(-r_t / 0.07)
    # Soft pitch settle on pluck
    phase = 2.0 * math.pi * freq * (t + 0.003 * (1.0 - np.exp(-t / 0.018)))
    y = 0.68 * np.sin(phase) + 0.26 * np.sin(2.0 * phase) + 0.11 * np.sin(3.0 * phase) * np.exp(-t / 0.16)
    y *= env * (vel * 0.28)
    sos_lp = signal.butter(2, 380.0 if muted else 460.0, btype="low", fs=sr, output="sos")
    sos_hp = signal.butter(2, 58.0, btype="high", fs=sr, output="sos")
    return signal.sosfilt(sos_hp, signal.sosfilt(sos_lp, y))


def synth_pad(freqs, dur, vel=0.45, cutoff=720.0, sr=SR):
    """Warm stereo felt pad chord with slow organic swell."""
    total = dur + 0.9
    n = int(total * sr)
    t = np.arange(n, dtype=np.float64) / sr
    att_s = min(0.55, dur * 0.35)
    env = np.minimum(1.0, t / max(0.05, att_s))
    rel_idx = int(dur * sr)
    if rel_idx < n:
        r_t = np.arange(n - rel_idx, dtype=np.float64) / sr
        env[rel_idx:] *= np.exp(-r_t / 0.32)
    # Gentle slow breathing LFO
    lfo = 0.92 + 0.08 * np.sin(2.0 * math.pi * 0.35 * t)
    acc = np.zeros((n, 2), dtype=np.float64)
    for k, f in enumerate(freqs):
        pan = -0.45 + 0.9 * (k / max(1, len(freqs) - 1))
        # Warm triangle-like additive voice (3 odd/even soft harmonics)
        v1 = np.sin(2.0 * math.pi * (f * 0.9985) * t) + 0.28 * np.sin(2.0 * math.pi * (2.0 * f * 0.9985) * t)
        v2 = np.sin(2.0 * math.pi * (f * 1.0015) * t) + 0.28 * np.sin(2.0 * math.pi * (2.0 * f * 1.0015) * t)
        v = 0.5 * (v1 + v2) + 0.12 * np.sin(2.0 * math.pi * (3.0 * f) * t)
        acc += stereo_pan(v, pan)
    acc /= max(1.0, math.sqrt(len(freqs)))
    sos = signal.butter(2, cutoff, btype="low", fs=sr, output="sos")
    acc[:, 0] = signal.sosfilt(sos, acc[:, 0]) * env * lfo * (vel * 0.18)
    acc[:, 1] = signal.sosfilt(sos, acc[:, 1]) * env * lfo * (vel * 0.18)
    return acc


def synth_perc(kind, vel=0.5, rng=None, sr=SR):
    """Organic light percussion (muted kick, brushed shaker, soft rim, brush)."""
    if rng is None:
        rng = np.random.default_rng(0)
    if kind == "kick":
        n = int(0.13 * sr)
        t = np.arange(n, dtype=np.float64) / sr
        f = 46.0 + 68.0 * np.exp(-t / 0.022)
        ph = 2.0 * math.pi * np.cumsum(f) / sr
        y = np.sin(ph) * np.exp(-t / 0.048) * np.minimum(1.0, t / 0.003)
        sos = signal.butter(2, 180.0, btype="low", fs=sr, output="sos")
        return signal.sosfilt(sos, y) * (vel * 0.32)
    if kind == "shaker":
        n = int(0.065 * sr)
        t = np.arange(n, dtype=np.float64) / sr
        noise = rng.standard_normal(n)
        sos = signal.butter(2, [3400.0, 8600.0], btype="band", fs=sr, output="sos")
        env = np.minimum(1.0, t / 0.007) * np.exp(-t / 0.018)
        return signal.sosfilt(sos, noise) * env * (vel * 0.24)
    if kind == "rim":
        n = int(0.045 * sr)
        t = np.arange(n, dtype=np.float64) / sr
        y = (
            0.7 * np.sin(2.0 * math.pi * 1180.0 * t) * np.exp(-t / 0.009)
            + 0.45 * np.sin(2.0 * math.pi * 2450.0 * t) * np.exp(-t / 0.006)
            + 0.32 * rng.standard_normal(n) * np.exp(-t / 0.005)
        )
        sos = signal.butter(2, [650.0, 4400.0], btype="band", fs=sr, output="sos")
        return signal.sosfilt(sos, y) * (vel * 0.24)
    # brush
    n = int(0.11 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    noise = rng.standard_normal(n)
    sos = signal.butter(2, [1800.0, 6800.0], btype="band", fs=sr, output="sos")
    env = np.minimum(1.0, t / 0.010) * np.exp(-t / 0.032)
    return signal.sosfilt(sos, noise) * env * (vel * 0.22)


# ---------------------------------------------------------------- Multi-section Theme Definitions
THEMES = {
    # Light, rhythmic, upbeat flowing groove (F major / D minor, 108 BPM)
    "traffic": {
        "bpm": 108.0,
        "swing": 0.04,
        "warmth": 0.55,
        "reverb_wet": 0.20,
        "reverb_decay": 0.56,
        "sections": [
            # Intro (4 bars): Fmaj7 - Dm7 - Gm7 - C9
            [(53, [65, 69, 72, 76]), (50, [62, 65, 69, 72]), (55, [62, 67, 70, 74]), (48, [64, 67, 70, 74])],
            # Verse A (4 bars): Fmaj7 - Am7 - Bbmaj7 - C7sus4
            [(53, [65, 69, 72, 76]), (57, [64, 67, 72, 76]), (46, [62, 65, 69, 74]), (48, [65, 67, 70, 74])],
            # Bridge B (4 bars): Dm9 - Bbmaj7 - Gm7 - A7b9->C9
            [(50, [64, 65, 69, 72]), (46, [62, 65, 69, 74]), (55, [62, 67, 70, 74]), (48, [64, 67, 70, 76])],
            # Verse C (4 bars): Fmaj9 - Dm9 - Bbmaj7 - C13
            [(53, [67, 69, 72, 76]), (50, [64, 65, 69, 74]), (46, [65, 69, 70, 74]), (48, [64, 69, 70, 74])],
        ],
        "outro_chords": [(46, [62, 65, 69, 74]), (48, [64, 67, 70, 74]), (53, [65, 69, 72, 76, 79])],
        "motif_scale": [65, 67, 69, 72, 74, 77, 79],
        "groove": "bouncy",
    },
    # Warm, mysterious, intimate feel (D Dorian / D minor, 92 BPM)
    "vault": {
        "bpm": 92.0,
        "swing": 0.02,
        "warmth": 0.78,
        "reverb_wet": 0.28,
        "reverb_decay": 0.68,
        "sections": [
            # Intro: Dm9 - Cmaj7/E - Bbmaj7 - Asus4
            [(50, [60, 64, 65, 69]), (52, [60, 64, 67, 71]), (46, [62, 65, 69, 70]), (45, [62, 64, 69, 72])],
            # Verse A: Dm9 - G13 - Bbmaj7 - Am7
            [(50, [64, 65, 69, 72]), (55, [62, 65, 69, 71]), (46, [62, 65, 69, 74]), (45, [60, 64, 67, 72])],
            # Bridge B: Fmaj7 - Em7 - Gm9 - A7sus4
            [(53, [64, 65, 69, 72]), (52, [62, 64, 67, 71]), (55, [62, 65, 69, 70]), (45, [62, 64, 67, 72])],
            # Verse C: Dm11 - C6/9 - Bbmaj7 - C9
            [(50, [60, 65, 67, 69]), (48, [62, 64, 67, 69]), (46, [62, 65, 69, 74]), (48, [62, 64, 67, 70])],
        ],
        "outro_chords": [(46, [62, 65, 69, 74]), (48, [64, 67, 71, 74]), (50, [62, 66, 69, 73, 76])],  # warm Picardy Dmaj9!
        "motif_scale": [62, 64, 65, 69, 71, 74, 76],
        "groove": "intimate",
    },
    # Nostalgic, playful, storybook warmth (C major / A minor lofi swing, 102 BPM)
    "retro": {
        "bpm": 102.0,
        "swing": 0.11,
        "warmth": 0.68,
        "reverb_wet": 0.24,
        "reverb_decay": 0.62,
        "sections": [
            # Intro: Cmaj7 - Am9 - Dm9 - G13
            [(48, [64, 67, 71, 74]), (45, [64, 67, 71, 72]), (50, [64, 65, 69, 72]), (55, [62, 65, 69, 71])],
            # Verse A: Cmaj7 - Em7 - Fmaj7 - G6
            [(48, [64, 67, 71, 76]), (52, [62, 67, 71, 74]), (53, [64, 65, 69, 72]), (55, [64, 67, 71, 74])],
            # Bridge B: Fmaj7 - Fm6 - Em7 - A7b13
            [(53, [64, 65, 69, 72]), (53, [62, 65, 68, 72]), (52, [62, 64, 67, 71]), (45, [61, 64, 67, 73])],
            # Verse C: Dm9 - G13 - Cmaj9 - Am9
            [(50, [64, 65, 69, 72]), (55, [64, 65, 69, 71]), (48, [62, 64, 67, 71]), (45, [64, 67, 71, 76])],
        ],
        "outro_chords": [(53, [64, 65, 69, 72]), (55, [64, 67, 71, 74]), (48, [64, 67, 71, 74, 79])],
        "motif_scale": [64, 67, 69, 71, 72, 74, 76],
        "groove": "swing",
    },
    # Light investigative suspense that resolves cleanly (E minor detective groove, 98 BPM)
    "tension": {
        "bpm": 98.0,
        "swing": 0.03,
        "warmth": 0.62,
        "reverb_wet": 0.22,
        "reverb_decay": 0.58,
        "sections": [
            # Intro: Em9 - Cmaj7 - Am9 - B7sus4
            [(52, [62, 66, 67, 71]), (48, [64, 67, 71, 74]), (45, [64, 67, 71, 72]), (47, [64, 66, 69, 71])],
            # Verse A: Em7 - D6 - Cmaj7 - B7
            [(52, [62, 64, 67, 71]), (50, [62, 66, 69, 71]), (48, [64, 67, 71, 76]), (47, [63, 66, 69, 71])],
            # Bridge B: Am9 - F#m7b5 - B7 - Em9
            [(45, [64, 67, 71, 72]), (54, [64, 67, 69, 72]), (47, [63, 66, 69, 74]), (52, [62, 66, 67, 71])],
            # Verse C (protection/clarity turn): Cmaj7 - Dadd9 - Gmaj7 - Em9
            [(48, [64, 67, 71, 74]), (50, [64, 66, 69, 74]), (55, [62, 66, 67, 71]), (52, [62, 66, 67, 71])],
        ],
        "outro_chords": [(48, [64, 67, 71, 74]), (50, [64, 66, 69, 74]), (52, [64, 68, 71, 76, 78])],  # confident Eadd9 resolution
        "motif_scale": [64, 66, 67, 71, 72, 74, 76],
        "groove": "detective",
    },
}

THEME_ALIASES = {
    "upbeat": "traffic",
    "mystery": "vault",
    "nostalgic": "retro",
    "suspense": "tension",
}


def synthesize_music(duration, theme="retro", outro_start=None, seed=42, sr=SR):
    """Synthesize a non-repetitive, multi-section stereo music bed tailored for speech."""
    key = THEME_ALIASES.get(theme, theme)
    if key not in THEMES:
        raise ValueError(f"unknown theme: {theme} (choose from {list(THEMES)})")
    cfg = THEMES[key]
    rng = np.random.default_rng(seed)

    n_total = int(round(duration * sr))
    buf = np.zeros((n_total, 2), dtype=np.float64)
    beat = 60.0 / cfg["bpm"]
    bar_s = 4.0 * beat
    swing = cfg["swing"]
    warmth = cfg["warmth"]
    groove = cfg["groove"]

    if outro_start is None or outro_start <= 0 or outro_start >= duration - 0.5:
        outro_start = max(0.0, duration - min(3.85, duration * 0.14))

    sections = cfg["sections"]
    scale = cfg["motif_scale"]
    n_bars = int(math.ceil(outro_start / bar_s))

    def j_time(t):
        return max(0.0, t + float(rng.uniform(-0.008, 0.008)))

    def j_vel(v):
        return max(0.15, min(1.0, v * float(rng.uniform(0.90, 1.10))))

    for b_idx in range(n_bars):
        t_bar = b_idx * bar_s
        if t_bar >= outro_start - 0.15:
            break
        sec_idx = (b_idx // 4) % len(sections)
        bar_in_sec = b_idx % 4
        # Slight developmental evolution on later passes so no two bars are identical
        pass_num = b_idx // (4 * len(sections))
        root_m, chord_ms = sections[sec_idx][bar_in_sec]
        # Vary inversion subtly on bar repeats / second pass
        if pass_num > 0 and bar_in_sec % 2 == 1:
            chord_ms = [chord_ms[0] + 12, *chord_ms[1:]]

        # 1. Warm electric piano chords (voicing & rhythm depend on section)
        chord_hits = [0.0] if sec_idx == 0 else ([0.0, 2.5] if groove in ("bouncy", "swing") else [0.0, 2.0])
        for h_i, beat_off in enumerate(chord_hits):
            t_hit = t_bar + beat_off * beat
            if t_hit >= outro_start - 0.12:
                break
            dur_n = (2.3 if len(chord_hits) > 1 else 3.8) * beat
            dur_n = min(dur_n, max(0.25, outro_start - t_hit))
            vel = j_vel(0.54 if h_i == 0 else 0.42)
            # Gentle arpeggiated strum (14-24 ms between notes)
            for c_i, m in enumerate(chord_ms):
                st = int(round((j_time(t_hit) + c_i * 0.018) * sr))
                note = synth_epiano(midi_to_hz(m), dur_n, vel=vel * (0.95 - 0.05 * c_i), warmth=warmth, sr=sr)
                pan = -0.30 + 0.60 * (c_i / max(1, len(chord_ms) - 1))
                note[:, 0] *= (1.0 - 0.25 * pan)
                note[:, 1] *= (1.0 + 0.25 * pan)
                mix_into(buf, note, st, 0.72)

        # 2. Warm Bassline
        if groove == "bouncy":
            bass_pat = [(0.0, root_m, 0.75), (1.5, root_m, 0.55), (2.0, root_m + 7, 0.65), (3.5, root_m + 5, 0.45)]
        elif groove == "swing":
            bass_pat = [(0.0, root_m, 0.75), (1.5 + swing, root_m + 7, 0.50), (2.0, root_m + 12 if bar_in_sec == 3 else root_m, 0.65), (3.0, root_m + 5, 0.55)]
        elif groove == "detective":
            bass_pat = [(0.0, root_m, 0.78), (1.0, root_m + 7, 0.52), (2.0, root_m, 0.70), (2.5, root_m + 3, 0.48), (3.0, root_m + 7, 0.58)]
        else:  # intimate (vault)
            bass_pat = [(0.0, root_m, 0.72), (2.5, root_m + 7, 0.50)] if sec_idx == 0 else [(0.0, root_m, 0.76), (1.5, root_m + 7, 0.46), (2.5, root_m + 5, 0.56)]

        for b_off, bm, bv in bass_pat:
            t_b = t_bar + b_off * beat
            if t_b >= outro_start - 0.1:
                break
            b_dur = min(beat * (0.85 if groove in ("bouncy", "detective") else 1.4), max(0.18, outro_start - t_b))
            bsig = synth_bass(midi_to_hz(bm), b_dur, vel=j_vel(bv), muted=(groove == "detective"), sr=sr)
            mix_into(buf, stereo_pan(bsig, -0.06), int(round(j_time(t_b) * sr)), 0.72)

        # 3. Soft Felt Pad (enters in Bridge B and Verse C for organic arc)
        if sec_idx in (2, 3) or (groove == "intimate" and sec_idx >= 1):
            pad_dur = min(bar_s * 0.96, max(0.4, outro_start - t_bar))
            pad_sig = synth_pad([midi_to_hz(m) for m in chord_ms[:3]], pad_dur,
                                vel=0.36 if sec_idx == 2 else 0.28,
                                cutoff=620.0 if groove == "intimate" else 760.0, sr=sr)
            mix_into(buf, pad_sig, int(round(t_bar * sr)), 0.70)

        # 4. Plucked / Marimba Counter-Motif (sparse & evolving, never cluttering speech)
        if sec_idx >= 1 or bar_in_sec >= 2:
            if groove == "bouncy":
                steps = [(0.5, 0), (1.5, 2), (2.5, 4), (3.0, 3)] if bar_in_sec % 2 == 0 else [(0.5, 4), (2.0, 2), (3.5, 1)]
            elif groove == "swing":
                steps = [(0.5 + swing, 1), (1.5 + swing, 3), (3.0, 4)] if bar_in_sec % 2 == 0 else [(0.0, 2), (1.5 + swing, 4), (2.5 + swing, 5)]
            elif groove == "detective":
                steps = [(0.5, 0), (1.5, 3), (3.0, 2)] if bar_in_sec % 2 == 0 else [(0.5, 2), (2.0, 4), (3.5, 1)]
            else:  # intimate
                steps = [(1.0, 0), (2.5, 3)] if bar_in_sec % 2 == 0 else [(0.5, 4), (2.0, 2), (3.5, 5)]
            for s_i, (s_off, deg) in enumerate(steps):
                # Occasionally skip a note for human breathiness
                if rng.random() < 0.14:
                    continue
                t_m = t_bar + s_off * beat
                if t_m >= outro_start - 0.12:
                    break
                note_m = scale[(deg + sec_idx + bar_in_sec) % len(scale)]
                if groove in ("bouncy", "intimate"):
                    msig = synth_marimba(midi_to_hz(note_m + (12 if groove == "intimate" and s_i == 1 else 0)),
                                         beat * 0.7, vel=j_vel(0.52), sr=sr)
                    pan = 0.28 if (s_i % 2 == 0) else -0.24
                else:
                    msig = synth_pluck(midi_to_hz(note_m), beat * 0.9, vel=j_vel(0.58),
                                       brightness=0.68 if groove == "detective" else 0.76, rng=rng, sr=sr)
                    pan = -0.32 if (s_i % 2 == 0) else 0.30
                mix_into(buf, stereo_pan(msig, pan), int(round(j_time(t_m) * sr)), 0.78)

        # 5. Subtle Organic Percussion (starts gently after bar 1, light throughout)
        if b_idx >= 1:
            for step in range(8):
                is_off = (step % 2 == 1)
                t_p = t_bar + (step * 0.5 + (swing if is_off else 0.0)) * beat
                if t_p >= outro_start - 0.08:
                    break
                # Soft kick on 1 (and 3 for bouncy/detective)
                if step == 0 or (step == 4 and groove in ("bouncy", "detective") and sec_idx >= 1):
                    ksig = synth_perc("kick", vel=j_vel(0.42 if step == 0 else 0.30), rng=rng, sr=sr)
                    mix_into(buf, stereo_pan(ksig, 0.0), int(round(j_time(t_p) * sr)), 0.72)
                # Gentle rim or brush on 2 and 4
                if step in (2, 6):
                    if groove == "swing":
                        bs = synth_perc("brush", vel=j_vel(0.38), rng=rng, sr=sr)
                        mix_into(buf, stereo_pan(bs, 0.18), int(round(j_time(t_p) * sr)), 0.65)
                    elif groove in ("bouncy", "detective"):
                        rs = synth_perc("rim", vel=j_vel(0.32 if step == 2 else 0.38), rng=rng, sr=sr)
                        mix_into(buf, stereo_pan(rs, -0.16 if step == 2 else 0.16), int(round(j_time(t_p) * sr)), 0.60)
                    elif groove == "intimate" and sec_idx >= 1 and step == 6:
                        rs = synth_perc("rim", vel=j_vel(0.24), rng=rng, sr=sr)
                        mix_into(buf, stereo_pan(rs, 0.14), int(round(j_time(t_p) * sr)), 0.55)
                # Soft shaker eighth pulse (quiet, airy)
                if groove in ("bouncy", "swing") or (groove == "detective" and is_off):
                    sh = synth_perc("shaker", vel=j_vel(0.26 if is_off else 0.18), rng=rng, sr=sr)
                    mix_into(buf, stereo_pan(sh, 0.26 if is_off else -0.22), int(round(j_time(t_p) * sr)), 0.55)

    # 6. Outro Cadence & Signature Resolution (outro_start .. duration)
    outro_len = max(0.6, duration - outro_start)
    outro_chords = cfg["outro_chords"]
    # Place 3 resolving chords cleanly across the signature section
    times_rel = [0.0, min(0.75, outro_len * 0.22), min(1.45, outro_len * 0.42)]
    for idx_c, ((rm, cms), rel_t) in enumerate(zip(outro_chords, times_rel)):
        t_c = outro_start + rel_t
        if t_c >= duration - 0.2:
            break
        rem = max(0.3, duration - t_c)
        vel_c = 0.62 if idx_c < 2 else 0.74
        # Bass anchor
        mix_into(buf, stereo_pan(synth_bass(midi_to_hz(rm), min(rem, 1.8), vel=vel_c, sr=sr), 0.0),
                 int(round(t_c * sr)), 0.90)
        # Electric piano resolving chord with shimmer arpeggio on final chord
        arp_step = 0.045 if idx_c == 2 else 0.022
        for c_i, m in enumerate(cms):
            note = synth_epiano(midi_to_hz(m), min(rem, 2.2), vel=vel_c * 0.9, warmth=warmth * 0.85, sr=sr)
            mix_into(buf, note, int(round((t_c + c_i * arp_step) * sr)), 0.82)
        if idx_c == 2:
            # Warm final pad glow + gentle top chime
            pad_fin = synth_pad([midi_to_hz(m) for m in cms[:4]], max(0.4, rem - 0.35),
                                vel=0.52, cutoff=900.0, sr=sr)
            mix_into(buf, pad_fin, int(round(t_c * sr)), 0.78)
            chime_n = synth_marimba(midi_to_hz(cms[-1] + 12), 1.0, vel=0.45, sr=sr)
            mix_into(buf, stereo_pan(chime_n, 0.22), int(round((t_c + 0.28) * sr)), 0.55)

    # 7. Master Bus: Stereo FDN Reverb + Voice-Friendly Spectral Carving + Clean Fade In/Out
    buf = fdn_reverb(buf, wet=cfg["reverb_wet"], decay=cfg["reverb_decay"], damp_hz=4200.0, sr=sr)
    # Clean sub roll-off (65 Hz) + gentle voice-pocket dip (-2.0 dB @ 2.5 kHz) + silky top shelf
    sos_hp = signal.butter(2, 65.0, btype="high", fs=sr, output="sos")
    b_dip, a_dip = biquad_peaking(2500.0, -2.0, 1.0, sr)
    b_hs, a_hs = biquad_highshelf(7200.0, -2.5, sr, slope=0.65)
    for ch in range(2):
        y = signal.sosfilt(sos_hp, buf[:, ch])
        y = signal.lfilter(b_dip, a_dip, y)
        y = signal.lfilter(b_hs, a_hs, y)
        buf[:, ch] = y

    # Fast clean fade-in (35 ms, no silence gap at t=0) and musical S-curve fade-out (580 ms)
    fi = min(int(0.035 * sr), n_total // 8)
    fo = min(int(0.58 * sr), n_total // 3)
    if fi > 0:
        r = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, fi))
        buf[:fi] *= r[:, None]
    if fo > 0:
        r = 0.5 + 0.5 * np.cos(np.linspace(0, math.pi, fo))
        buf[-fo:] *= r[:, None]

    # Normalize music bed RMS cleanly to -18 dBFS reference (predictable starting point for ducking)
    rms = math.sqrt(float(np.mean(buf ** 2)) + 1e-12)
    target_rms = 10.0 ** (-18.0 / 20.0)
    buf *= target_rms / rms
    peak = float(np.max(np.abs(buf)))
    if peak > 0.85:
        buf *= 0.85 / peak
    return buf


# ---------------------------------------------------------------- Procedural SFX Library
SFX_TYPES = [
    "whoosh", "pop", "tick", "cut", "counter", "coin_drop",
    "steam", "splash", "shutter", "snip", "lock", "stamp",
    "alert", "chime", "outro_swell",
]


def synthesize_sfx(kind, sr=SR, seed=7):
    """Synthesize a crisp, organic stereo SFX (normalized to -6 dBFS peak before cue gain)."""
    rng = np.random.default_rng(seed + sum(ord(c) for c in kind))
    if kind == "whoosh":
        dur = 0.26
        n = int(dur * sr)
        t = np.arange(n, dtype=np.float64) / sr
        noise = rng.standard_normal(n)
        # Pink-ish tilt + time-varying sweep via two overlapping bandpasses
        sos_lo = signal.butter(2, [220.0, 950.0], btype="band", fs=sr, output="sos")
        sos_hi = signal.butter(2, [750.0, 2600.0], btype="band", fs=sr, output="sos")
        n_lo = signal.sosfilt(sos_lo, noise)
        n_hi = signal.sosfilt(sos_hi, noise)
        u = t / dur
        env = np.sin(math.pi * u) ** 1.4
        hi_w = np.sin(math.pi * np.clip((u - 0.12) / 0.76, 0, 1)) ** 1.6
        mono = (0.75 * n_lo + 0.65 * hi_w * n_hi) * env
        pan = -0.35 + 0.70 * u
        ang = (pan + 1.0) * (math.pi / 4.0)
        sig = np.column_stack([mono * np.cos(ang), mono * np.sin(ang)])

    elif kind == "pop":
        dur = 0.085
        n = int(dur * sr)
        t = np.arange(n, dtype=np.float64) / sr
        f = 240.0 + 420.0 * (1.0 - np.exp(-t / 0.018))
        ph = 2.0 * math.pi * np.cumsum(f) / sr
        body = np.sin(ph) * np.exp(-t / 0.022) * np.minimum(1.0, t / 0.002)
        click = rng.standard_normal(n) * np.exp(-t / 0.005)
        sos = signal.butter(2, [1200.0, 4200.0], btype="band", fs=sr, output="sos")
        sig = stereo_pan(body + 0.25 * signal.sosfilt(sos, click), 0.0)

    elif kind in ("tick", "cut"):
        dur = 0.045
        n = int(dur * sr)
        t = np.arange(n, dtype=np.float64) / sr
        f_base = 760.0 if kind == "tick" else 520.0
        tone = np.sin(2.0 * math.pi * f_base * t) * np.exp(-t / 0.008)
        snap = rng.standard_normal(n) * np.exp(-t / 0.004)
        sos = signal.butter(2, [1400.0, 4600.0], btype="band", fs=sr, output="sos")
        sig = stereo_pan(0.65 * tone + 0.45 * signal.sosfilt(sos, snap), 0.08 if kind == "tick" else -0.06)

    elif kind == "counter":
        dur = 0.26
        n = int(dur * sr)
        sig = np.zeros((n, 2), dtype=np.float64)
        for k, (off, freq) in enumerate([(0.00, 920.0), (0.055, 1080.0), (0.11, 1260.0), (0.165, 1480.0)]):
            m = int(0.045 * sr)
            tt = np.arange(m, dtype=np.float64) / sr
            y = (np.sin(2.0 * math.pi * freq * tt) * np.exp(-tt / 0.010)
                 + 0.3 * np.sin(2.0 * math.pi * freq * 2.0 * tt) * np.exp(-tt / 0.005)) * (0.65 + 0.1 * k)
            mix_into(sig, stereo_pan(y, -0.20 + 0.14 * k), int(off * sr), 1.0)

    elif kind == "coin_drop":
        dur = 0.42
        n = int(dur * sr)
        sig = np.zeros((n, 2), dtype=np.float64)
        for off, gain in [(0.0, 1.0), (0.115, 0.42)]:
            m = int(0.28 * sr)
            tt = np.arange(m, dtype=np.float64) / sr
            att = np.minimum(1.0, tt / 0.0015)
            ring = (
                0.55 * np.sin(2.0 * math.pi * 2680.0 * tt) * np.exp(-tt / 0.095)
                + 0.42 * np.sin(2.0 * math.pi * 4120.0 * tt) * np.exp(-tt / 0.070)
                + 0.22 * np.sin(2.0 * math.pi * 5890.0 * tt) * np.exp(-tt / 0.042)
                + 0.30 * np.sin(2.0 * math.pi * 1120.0 * tt) * np.exp(-tt / 0.012)
            ) * att
            mix_into(sig, stereo_pan(ring, 0.12 if off == 0 else -0.10), int(off * sr), gain)

    elif kind == "steam":
        dur = 0.56
        n = int(dur * sr)
        t = np.arange(n, dtype=np.float64) / sr
        noise = rng.standard_normal(n)
        sos = signal.butter(2, [1100.0, 4800.0], btype="band", fs=sr, output="sos")
        env = np.minimum(1.0, t / 0.08) * np.exp(-np.maximum(0.0, t - 0.08) / 0.18)
        hiss = signal.sosfilt(sos, noise) * env
        sig = np.column_stack([hiss * 0.95, np.roll(hiss, 22) * 0.95])

    elif kind == "splash":
        dur = 0.36
        n = int(dur * sr)
        t = np.arange(n, dtype=np.float64) / sr
        # Water plop (rising pitch bubble) + filtered splash spray
        f = 340.0 + 780.0 * (1.0 - np.exp(-t / 0.045))
        plop = np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-t / 0.038) * np.minimum(1.0, t / 0.003)
        thump = np.sin(2.0 * math.pi * 135.0 * t) * np.exp(-t / 0.025)
        spray = signal.sosfilt(signal.butter(2, [900.0, 4600.0], btype="band", fs=sr, output="sos"),
                               rng.standard_normal(n))
        spray *= np.minimum(1.0, np.maximum(0.0, t - 0.015) / 0.025) * np.exp(-t / 0.095)
        sig = stereo_pan(0.65 * plop + 0.45 * thump + 0.55 * spray, -0.12)

    elif kind == "shutter":
        dur = 0.14
        n = int(dur * sr)
        sig = np.zeros((n, 2), dtype=np.float64)
        for off, fc, g in [(0.0, 2600.0, 1.0), (0.048, 2100.0, 0.72)]:
            m = int(0.045 * sr)
            tt = np.arange(m, dtype=np.float64) / sr
            click = signal.sosfilt(signal.butter(2, [fc * 0.5, fc * 1.8], btype="band", fs=sr, output="sos"),
                                   rng.standard_normal(m))
            click *= np.exp(-tt / 0.006)
            mech = np.sin(2.0 * math.pi * 420.0 * tt) * np.exp(-tt / 0.008)
            mix_into(sig, stereo_pan(0.8 * click + 0.35 * mech, 0.05), int(off * sr), g)

    elif kind == "snip":
        dur = 0.15
        n = int(dur * sr)
        t = np.arange(n, dtype=np.float64) / sr
        scrape = signal.sosfilt(signal.butter(2, [2800.0, 7200.0], btype="band", fs=sr, output="sos"),
                                rng.standard_normal(n))
        scrape *= np.minimum(1.0, t / 0.025) * np.exp(-np.maximum(0.0, t - 0.025) / 0.022)
        snap_t = np.maximum(0.0, t - 0.032)
        snap = (np.sin(2.0 * math.pi * 3150.0 * snap_t) * np.exp(-snap_t / 0.012)
                + 0.6 * np.sin(2.0 * math.pi * 4900.0 * snap_t) * np.exp(-snap_t / 0.008)) * (t >= 0.032)
        sig = stereo_pan(0.55 * scrape + 0.75 * snap, 0.18)

    elif kind == "lock":
        dur = 0.24
        n = int(dur * sr)
        sig = np.zeros((n, 2), dtype=np.float64)
        # Heavy bolt latch + brass click
        m1 = int(0.14 * sr)
        t1 = np.arange(m1, dtype=np.float64) / sr
        clunk = (np.sin(2.0 * math.pi * 155.0 * t1) * np.exp(-t1 / 0.032)
                 + 0.45 * np.sin(2.0 * math.pi * 380.0 * t1) * np.exp(-t1 / 0.018))
        mix_into(sig, stereo_pan(clunk, -0.05), 0, 1.0)
        m2 = int(0.12 * sr)
        t2 = np.arange(m2, dtype=np.float64) / sr
        latch = (np.sin(2.0 * math.pi * 1980.0 * t2) * np.exp(-t2 / 0.016)
                 + 0.5 * np.sin(2.0 * math.pi * 3240.0 * t2) * np.exp(-t2 / 0.010))
        mix_into(sig, stereo_pan(latch, 0.08), int(0.055 * sr), 0.75)

    elif kind == "stamp":
        dur = 0.20
        n = int(dur * sr)
        t = np.arange(n, dtype=np.float64) / sr
        f = 72.0 + 95.0 * np.exp(-t / 0.016)
        thud = np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-t / 0.045)
        slap = signal.sosfilt(signal.butter(2, [450.0, 2600.0], btype="band", fs=sr, output="sos"),
                              rng.standard_normal(n)) * np.exp(-t / 0.010)
        sig = stereo_pan(0.85 * thud + 0.50 * slap, 0.0)

    elif kind == "alert":
        dur = 0.28
        n = int(dur * sr)
        sig = np.zeros((n, 2), dtype=np.float64)
        for off, f in [(0.0, 660.0), (0.095, 622.25)]:  # subtle E5 -> D#5 minor-2nd wood-bell
            m = int(0.16 * sr)
            tt = np.arange(m, dtype=np.float64) / sr
            tone = (np.sin(2.0 * math.pi * f * tt) + 0.25 * np.sin(2.0 * math.pi * 2.0 * f * tt))
            tone *= np.minimum(1.0, tt / 0.004) * np.exp(-tt / 0.055)
            mix_into(sig, stereo_pan(tone, -0.10 if off == 0 else 0.10), int(off * sr), 0.85)

    elif kind == "chime":
        dur = 0.38
        n = int(dur * sr)
        sig = np.zeros((n, 2), dtype=np.float64)
        for off, f, p in [(0.0, 659.25, -0.15), (0.065, 987.77, 0.15)]:  # warm E5 -> B5 fifth
            m = int(0.30 * sr)
            tt = np.arange(m, dtype=np.float64) / sr
            tone = (0.75 * np.sin(2.0 * math.pi * f * tt) * np.exp(-tt / 0.11)
                    + 0.25 * np.sin(2.0 * math.pi * 2.0 * f * tt) * np.exp(-tt / 0.05)) * np.minimum(1.0, tt / 0.005)
            mix_into(sig, stereo_pan(tone, p), int(off * sr), 0.85)

    elif kind == "outro_swell":
        dur = 0.72
        n = int(dur * sr)
        t = np.arange(n, dtype=np.float64) / sr
        noise = signal.sosfilt(signal.butter(2, [350.0, 2200.0], btype="band", fs=sr, output="sos"),
                               rng.standard_normal(n))
        u = t / dur
        env = (np.sin(math.pi * u) ** 1.6)
        shimmer = (0.4 * np.sin(2.0 * math.pi * 523.25 * t) + 0.3 * np.sin(2.0 * math.pi * 783.99 * t)) * env * 0.35
        sig = np.column_stack([(0.6 * noise * env + shimmer) * 0.9, (0.6 * np.roll(noise, 35) * env + shimmer) * 0.9])

    else:
        return synthesize_sfx("pop", sr=sr, seed=seed)

    # Anti-click micro-fades and normalize to -6 dBFS peak
    edge = min(int(0.002 * sr), len(sig) // 8)
    if edge > 1:
        ramp = np.linspace(0.0, 1.0, edge)[:, None]
        sig[:edge] *= ramp
        sig[-edge:] *= ramp[::-1]
    peak = float(np.max(np.abs(sig))) + 1e-12
    sig *= (10.0 ** (-6.0 / 20.0)) / peak
    return sig


def export_sfx_library(sfx_dir, sr=SR):
    os.makedirs(sfx_dir, exist_ok=True)
    paths = {}
    for kind in SFX_TYPES:
        p = os.path.join(sfx_dir, f"{kind}.wav")
        write_wav(p, synthesize_sfx(kind, sr=sr), sr=sr)
        paths[kind] = p
    return paths


# ---------------------------------------------------------------- Cue extraction & timemap mapping
def norm_word(w):
    return re.sub(r"[^\w]", "", w.translate(TR_LOWER).lower())


def load_word_lookup(words_path):
    if not words_path or not os.path.exists(words_path):
        return None
    data = json.load(open(words_path, encoding="utf8"))
    items = data["words"] if isinstance(data, dict) else data
    words = [(norm_word(x.get("word", x.get("w", ""))), float(x.get("start", x.get("s", 0.0)))) for x in items]

    def lookup(w, n=1):
        nw = norm_word(w)
        k = 0
        for ww, s in words:
            if ww == nw:
                k += 1
                if k == n:
                    return s
        return None
    return lookup


def map_story_to_video_time(t_story, timemap):
    """Invert timemap.json (output_time -> story_time) to get exact video timestamp for a story event."""
    if timemap is None:
        return float(t_story)
    story_arr = np.asarray(timemap["story"], dtype=np.float64)
    rate = float(timemap.get("rate", 120.0))
    t_out_grid = np.arange(len(story_arr), dtype=np.float64) / rate
    if t_story <= story_arr[0]:
        return float(t_out_grid[0])
    if t_story >= story_arr[-1]:
        return float(t_out_grid[-1] + (t_story - story_arr[-1]))
    return float(np.interp(t_story, story_arr, t_out_grid))


def extract_cues(story_path=None, cues_path=None, words_path=None, timemap=None,
                 extra_cues=None, outro_start=None, min_gap=0.45):
    """Extract scene/event cues from cues.json and/or story.js, map through timemap.json, and deduplicate."""
    raw = []
    # 1. Existing cues.json (story-time)
    if cues_path and os.path.exists(cues_path):
        cdata = json.load(open(cues_path, encoding="utf8"))
        for c in (cdata.get("cues", []) if isinstance(cdata, dict) else cdata):
            raw.append({
                "story_t": float(c["t"]),
                "type": str(c["type"]),
                "gain_db": float(c.get("gain_db", 0.0)),
                "reason": c.get("reason", "story cue"),
            })

    # 2. Parse story.js if cues.json missing or to capture opening overlay pop
    if story_path and os.path.exists(story_path):
        js = open(story_path, encoding="utf8").read()
        w_fn = load_word_lookup(words_path)
        if not raw and w_fn is not None:
            # Parse CUES.push(...) entries directly from story.js
            m_block = re.search(r"CUES\.push\((.*?)\);", js, re.S)
            if m_block:
                for m_item in re.finditer(r"\{\s*t:\s*([^,}]+),\s*type:\s*['\"]([^'\"]+)['\"]", m_block.group(1)):
                    expr, ctype = m_item.group(1).strip(), m_item.group(2).strip()
                    t_val = None
                    if re.fullmatch(r"[\d.]+", expr):
                        t_val = float(expr)
                    else:
                        mw = re.search(r"W\(\s*['\"]([^'\"]+)['\"](?:\s*,\s*(\d+))?\s*\)(?:\s*([+-])\s*([\d.]+))?", expr)
                        if mw:
                            base = w_fn(mw.group(1), int(mw.group(2) or 1))
                            if base is not None:
                                off = float(mw.group(4)) if mw.group(4) else 0.0
                                if mw.group(3) == "-":
                                    off = -off
                                t_val = base + off
                    if t_val is not None:
                        raw.append({"story_t": round(t_val, 3), "type": ctype, "gain_db": 0.0, "reason": "story.js CUES"})
        # Opening overlay pop if overlay function draws from t=0
        if re.search(r"export\s+function\s+overlay\s*\(", js):
            if not any(c["story_t"] < 0.25 for c in raw):
                raw.append({"story_t": 0.06, "type": "pop", "gain_db": -2.0, "reason": "opening title card"})

    # 3. Optional extra cues (story_t or explicit video t)
    if extra_cues:
        for c in extra_cues:
            item = dict(c)
            item.setdefault("gain_db", 0.0)
            item.setdefault("reason", "scene event")
            raw.append(item)

    # Map story_t -> video t
    mapped = []
    for c in raw:
        if "t" in c and "story_t" not in c:
            vt = float(c["t"])
            st = None
        else:
            st = float(c["story_t"])
            vt = map_story_to_video_time(st, timemap)
        ctype = c["type"]
        if ctype not in SFX_TYPES:
            ctype = "tick"
        mapped.append({
            "t": round(max(0.0, vt), 3),
            "story_t": round(st, 3) if st is not None else None,
            "type": ctype,
            "gain_db": float(c.get("gain_db", 0.0)),
            "reason": c.get("reason", ""),
        })

    # Add outro transition shimmer if requested
    if outro_start is not None and outro_start > 1.0:
        mapped.append({
            "t": round(float(outro_start), 3),
            "story_t": None,
            "type": "outro_swell",
            "gain_db": -1.5,
            "reason": "signature transition",
        })

    # Sort and enforce minimum spacing (keep higher-priority non-cut cue on collision)
    mapped.sort(key=lambda x: x["t"])
    dedup = []
    for c in mapped:
        if dedup and (c["t"] - dedup[-1]["t"]) < min_gap:
            # Prefer specific event SFX over generic cut/tick
            if dedup[-1]["type"] in ("cut", "tick") and c["type"] not in ("cut", "tick"):
                dedup[-1] = c
            continue
        dedup.append(c)
    return dedup


# ---------------------------------------------------------------- Sidechain Ducking & Mix
def compute_ducking_gain(voice_mono, music_stereo, outro_start=None,
                         speech_duck_db=-21.5, pause_bed_db=-14.5, outro_boost_db=3.8,
                         attack_ms=55.0, release_ms=320.0, lookahead_ms=40.0, hold_ms=110.0, sr=SR):
    """Smooth lookahead sidechain ducking gain curve for the music bed.

    During active speech: music sits ~speech_duck_db below median speech level (e.g. -21 dB).
    During pauses: music smoothly rises to ~pause_bed_db below median speech level (e.g. -14 dB).
    During outro (t >= outro_start): ducking opens and swells smoothly by outro_boost_db.
    """
    n = len(music_stereo)
    hop = int(0.010 * sr)  # 10 ms control frame
    nf = int(math.ceil(n / hop))
    v = np.zeros(nf * hop, dtype=np.float64)
    nv = min(len(voice_mono), len(v))
    v[:nv] = voice_mono[:nv]
    frames_v = v.reshape(nf, hop)
    v_rms = np.sqrt(np.mean(frames_v ** 2, axis=1) + 1e-12)
    v_db = 20.0 * np.log10(v_rms)

    # Measure median active speech level (p50 of frames > -45 dBFS)
    active = v_db > -45.0
    if np.any(active):
        speech_ref_db = float(np.percentile(v_db[active], 50))
    else:
        speech_ref_db = -18.0

    # Measure music bed reference RMS (true RMS of non-silent music frames)
    m_pad = np.zeros((nf * hop, 2), dtype=np.float64)
    m_pad[:n] = music_stereo
    m_rms = np.sqrt(np.mean(m_pad.reshape(nf, hop, 2) ** 2, axis=(1, 2)) + 1e-12)
    m_db = 20.0 * np.log10(m_rms)
    m_active = m_db > -50.0
    music_ref_db = 10.0 * math.log10(float(np.mean(m_rms[m_active] ** 2)) + 1e-12) if np.any(m_active) else -18.0

    # Smooth speech activity detection (0 = pause, 1 = speaking)
    thresh_db = speech_ref_db - 26.0
    raw_act = 1.0 / (1.0 + np.exp(-(v_db - thresh_db) / 3.0))

    # Lookahead: shift activity earlier so ducking engages just before syllables
    la_f = max(0, int(round(lookahead_ms / 10.0)))
    if la_f > 0 and la_f < nf:
        act = np.concatenate([raw_act[la_f:], np.zeros(la_f)])
    else:
        act = raw_act.copy()

    # Hold window: prevent pumping on tiny intra-word gaps
    hold_f = max(1, int(round(hold_ms / 10.0)))
    if hold_f > 1:
        held = act.copy()
        for k in range(1, hold_f):
            held[k:] = np.maximum(held[k:], act[:-k])
        act = held

    # Asymmetric one-pole smoother (fast soft attack, lush slow release)
    a_att = math.exp(-10.0 / max(5.0, attack_ms))
    a_rel = math.exp(-10.0 / max(20.0, release_ms))
    env = np.zeros(nf, dtype=np.float64)
    cur = act[0]
    for i in range(nf):
        x = act[i]
        coeff = a_att if x > cur else a_rel
        cur = coeff * cur + (1.0 - coeff) * x
        env[i] = cur

    # Convert activity [0..1] to target music dB
    target_db = (speech_ref_db + pause_bed_db) + env * (speech_duck_db - pause_bed_db)

    # Outro swell after outro_start
    if outro_start is not None and 0.0 < outro_start < (n / sr):
        t_f = np.arange(nf, dtype=np.float64) * 0.010
        swell = np.clip((t_f - outro_start) / 0.70, 0.0, 1.0)
        swell = swell * swell * (3.0 - 2.0 * swell)  # smoothstep
        target_db += swell * outro_boost_db

    gain_db = target_db - music_ref_db
    gain_lin_f = 10.0 ** (gain_db / 20.0)
    # Upsample smoothly to sample rate
    idx_f = np.arange(nf, dtype=np.float64) * hop
    idx_s = np.arange(n, dtype=np.float64)
    gain_s = np.interp(idx_s, idx_f, gain_lin_f)
    return gain_s, {
        "speech_ref_db": round(speech_ref_db, 2),
        "music_ref_db": round(music_ref_db, 2),
        "duck_min_db": round(float(np.min(gain_db)), 2),
        "duck_max_db": round(float(np.max(gain_db)), 2),
    }


def mix_audio(voice_mono, music_stereo, cues, outro_start=None,
              speech_duck_db=-21.5, pause_bed_db=-14.5, sfx_db=-14.5,
              outro_boost_db=3.8, sr=SR):
    """Combine voice + sidechain-ducked music + scene SFX into pre-normalization stereo mix."""
    n = len(music_stereo)
    out = np.zeros((n, 2), dtype=np.float64)

    # 1. Voice centered in stereo
    nv = min(len(voice_mono), n)
    out[:nv, 0] += voice_mono[:nv]
    out[:nv, 1] += voice_mono[:nv]

    # 2. Sidechain-ducked music bed
    duck_gain, duck_info = compute_ducking_gain(
        voice_mono, music_stereo, outro_start=outro_start,
        speech_duck_db=speech_duck_db, pause_bed_db=pause_bed_db,
        outro_boost_db=outro_boost_db, sr=sr,
    )
    out += music_stereo * duck_gain[:, None]

    # 3. Scene SFX tucked under voice reference level
    speech_ref_db = duck_info["speech_ref_db"]
    sfx_cache = {}
    placed = 0
    for c in cues:
        t_ev = float(c["t"])
        if t_ev < 0.0 or t_ev >= (n / sr) - 0.05:
            continue
        ctype = c["type"]
        if ctype not in sfx_cache:
            sfx_cache[ctype] = synthesize_sfx(ctype, sr=sr)
        sig = sfx_cache[ctype]
        # SFX synthesized at -6 dBFS peak; place peak at speech_ref_db + sfx_db + cue gain_db
        target_peak_db = speech_ref_db + sfx_db + float(c.get("gain_db", 0.0))
        lin_gain = 10.0 ** ((target_peak_db - (-6.0)) / 20.0)
        mix_into(out, sig, int(round(t_ev * sr)), lin_gain)
        placed += 1

    # Soft safety headroom before two-pass loudnorm (no clipping)
    peak = float(np.max(np.abs(out)))
    if peak > 0.92:
        out *= 0.92 / peak
    duck_info["sfx_placed"] = placed
    return out, duck_info


# ---------------------------------------------------------------- Pipeline & Selftest
def build_mix(voice_path, out_path, theme="retro", duration=None, outro_start=None,
              story_path=None, words_path=None, timemap_path=None, cues_path=None,
              extra_cues=None, music_out=None, cues_out=None, sfx_dir=None,
              seed=42, speech_duck_db=-21.5, pause_bed_db=-14.5, sfx_db=-14.5,
              outro_boost_db=3.8, target_lufs=-14.0, peak_dbtp=-1.5):
    voice = read_audio(voice_path, sr=SR, mono=True).astype(np.float64)
    voice_dur = len(voice) / SR

    timemap = json.load(open(timemap_path, encoding="utf8")) if (timemap_path and os.path.exists(timemap_path)) else None
    if duration is None:
        if timemap and "dur" in timemap:
            duration = max(voice_dur, float(timemap["dur"]))
        else:
            duration = voice_dur

    if sfx_dir:
        export_sfx_library(sfx_dir, sr=SR)

    cues = extract_cues(
        story_path=story_path,
        cues_path=cues_path,
        words_path=words_path,
        timemap=timemap,
        extra_cues=extra_cues,
        outro_start=outro_start,
    )
    if cues_out:
        os.makedirs(os.path.dirname(os.path.abspath(cues_out)), exist_ok=True)
        json.dump({"duration": round(duration, 3), "outro_start": outro_start, "cues": cues},
                  open(cues_out, "w", encoding="utf8"), ensure_ascii=False, indent=2)

    music = synthesize_music(duration, theme=theme, outro_start=outro_start, seed=seed, sr=SR)
    if music_out:
        write_wav(music_out, music, sr=SR)

    raw_mix, duck_info = mix_audio(
        voice, music, cues, outro_start=outro_start,
        speech_duck_db=speech_duck_db, pause_bed_db=pause_bed_db,
        sfx_db=sfx_db, outro_boost_db=outro_boost_db, sr=SR,
    )

    with tempfile.TemporaryDirectory() as td:
        pre = os.path.join(td, "pre_mix.wav")
        write_wav(pre, raw_mix, sr=SR)
        loud = normalize_loudness(pre, out_path, target_lufs=target_lufs, peak_dbtp=peak_dbtp, sr=SR)

    return {
        "out": out_path,
        "duration": round(duration, 3),
        "theme": theme,
        "cues_count": len(cues),
        "ducking": duck_info,
        "loudness": loud,
    }


def selftest():
    """Verify music synthesis, all SFX types, ducking behavior, and -14 LUFS / <= -1.5 dBTP loudness."""
    sr = SR
    dur = 12.0
    outro_s = 9.5
    t = np.arange(int(9.0 * sr), dtype=np.float64) / sr
    # Synthetic voice: ~72% speech duty cycle with speech-like amplitude modulation and pauses
    voice = np.zeros_like(t)
    for a, b in [(0.2, 2.8), (4.0, 6.8), (7.6, 9.0)]:
        mask = (t >= a) & (t < b)
        tt = t[mask]
        syll = 0.25 + 0.75 * (np.abs(np.sin(2.0 * math.pi * 2.4 * tt)) ** 1.5)
        voice[mask] = syll * (0.18 * np.sin(2.0 * math.pi * 140.0 * tt)
                              + 0.14 * np.sin(2.0 * math.pi * 420.0 * tt)
                              + 0.10 * np.sin(2.0 * math.pi * 1100.0 * tt))

    # 1. Check all SFX synthesize cleanly without NaNs or silence
    for k in SFX_TYPES:
        s = synthesize_sfx(k, sr=sr)
        assert s.ndim == 2 and s.shape[1] == 2 and len(s) > 200, f"bad sfx shape: {k}"
        assert np.isfinite(s).all() and np.max(np.abs(s)) > 0.1, f"bad sfx signal: {k}"

    # 2. Check all themes synthesize cleanly
    for th in THEMES:
        m = synthesize_music(4.0, theme=th, outro_start=3.0, seed=1, sr=sr)
        assert m.shape == (int(4.0 * sr), 2) and np.isfinite(m).all(), f"bad music: {th}"
        assert np.sqrt(np.mean(m ** 2)) > 0.02, f"silent music: {th}"

    # 3. Check ducking lowers music during speech and raises it in pauses + outro
    music = synthesize_music(dur, theme="retro", outro_start=outro_s, seed=42, sr=sr)
    gain, info = compute_ducking_gain(voice, music, outro_start=outro_s, sr=sr)
    g_speech = float(np.mean(gain[int(1.0 * sr):int(2.2 * sr)]))
    g_pause = float(np.mean(gain[int(3.2 * sr):int(3.8 * sr)]))
    g_outro = float(np.mean(gain[int(10.4 * sr):int(11.1 * sr)]))
    duck_delta_db = 20.0 * math.log10((g_pause + 1e-12) / (g_speech + 1e-12))
    outro_delta_db = 20.0 * math.log10((g_outro + 1e-12) / (g_pause + 1e-12))
    assert duck_delta_db >= 4.0, f"ducking too weak: {duck_delta_db:.2f} dB"
    assert outro_delta_db >= 2.0, f"outro swell too weak: {outro_delta_db:.2f} dB"

    # 4. End-to-end build_mix with loudnorm verification
    with tempfile.TemporaryDirectory() as td:
        vp = os.path.join(td, "v.wav")
        op = os.path.join(td, "mix.wav")
        write_wav(vp, voice, sr=sr)
        cues = [{"t": 0.1, "type": "pop"}, {"t": 3.0, "type": "whoosh"}, {"t": 5.5, "type": "coin_drop"}]
        res = build_mix(vp, op, theme="traffic", duration=dur, outro_start=outro_s, extra_cues=cues)
        lufs = res["loudness"]["lufs"]
        tp = res["loudness"]["peak_dbtp"]
        mx = read_audio(op, sr=sr, mono=True)
        # Pause RMS check (3.2..3.8 s)
        pause_db = 20.0 * math.log10(math.sqrt(float(np.mean(mx[int(3.2 * sr):int(3.8 * sr)] ** 2)) + 1e-12))
        ok = (
            abs(lufs - (-14.0)) <= 0.5
            and tp <= -1.5
            and -45.0 <= pause_db <= -30.0
            and abs(len(mx) / sr - dur) < 0.05
        )
        print(
            f"selftest: sfx={len(SFX_TYPES)} themes={len(THEMES)} duck_delta={duck_delta_db:+.1f}dB "
            f"outro_swell={outro_delta_db:+.1f}dB lufs={lufs:.1f} peak={tp:.1f}dBTP pause={pause_db:.1f}dBFS "
            f"-> {'ok' if ok else 'FAIL'}"
        )
        return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--voice", help="Input mono/stereo voice WAV")
    ap.add_argument("--out", help="Output mixed WAV (48 kHz stereo)")
    ap.add_argument("--theme", default="retro", choices=list(THEMES) + list(THEME_ALIASES))
    ap.add_argument("--duration", type=float, help="Target mix duration in seconds (default: timemap or voice)")
    ap.add_argument("--outro-start", type=float, help="Outro / signature transition start time in seconds")
    ap.add_argument("--story", help="Optional story.js for cue extraction")
    ap.add_argument("--words", help="Optional planned words.json for resolving story.js word timings")
    ap.add_argument("--timemap", help="Optional timemap.json mapping video time -> story time")
    ap.add_argument("--cues", help="Optional cues.json in story time")
    ap.add_argument("--cues-extra", help="Optional JSON file with extra cues [{t|story_t, type, gain_db, reason}]")
    ap.add_argument("--music-out", help="Optional path to save standalone stereo music bed WAV")
    ap.add_argument("--cues-out", help="Optional path to save mapped video-time cues JSON")
    ap.add_argument("--sfx-dir", help="Optional directory to export synthesized SFX library WAVs")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--speech-duck-db", type=float, default=-21.5, help="Music level below speech while speaking (dB)")
    ap.add_argument("--pause-bed-db", type=float, default=-14.5, help="Music level below speech during pauses (dB)")
    ap.add_argument("--sfx-db", type=float, default=-14.5, help="SFX peak relative to speech level (dB)")
    ap.add_argument("--outro-boost-db", type=float, default=3.8, help="Music swell during outro section (dB)")
    ap.add_argument("--target-lufs", type=float, default=-14.0)
    ap.add_argument("--peak-dbtp", type=float, default=-1.5)
    ap.add_argument("--measure", action="store_true", help="Print JSON summary of loudness and ducking stats")
    ap.add_argument("--selftest", action="store_true", help="Run built-in verification tests")
    args = ap.parse_args()

    if args.selftest:
        sys.exit(0 if selftest() else 1)
    if not args.voice or not args.out:
        ap.error("--voice and --out are required (or pass --selftest)")

    extra = None
    if args.cues_extra:
        ed = json.load(open(args.cues_extra, encoding="utf8"))
        extra = ed["cues"] if isinstance(ed, dict) else ed

    res = build_mix(
        voice_path=args.voice,
        out_path=args.out,
        theme=args.theme,
        duration=args.duration,
        outro_start=args.outro_start,
        story_path=args.story,
        words_path=args.words,
        timemap_path=args.timemap,
        cues_path=args.cues,
        extra_cues=extra,
        music_out=args.music_out,
        cues_out=args.cues_out,
        sfx_dir=args.sfx_dir,
        seed=args.seed,
        speech_duck_db=args.speech_duck_db,
        pause_bed_db=args.pause_bed_db,
        sfx_db=args.sfx_db,
        outro_boost_db=args.outro_boost_db,
        target_lufs=args.target_lufs,
        peak_dbtp=args.peak_dbtp,
    )
    if args.measure:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        l = res["loudness"]
        print(f"sound_bed: {args.out} ({res['duration']:.2f}s, theme={args.theme}, cues={res['cues_count']}, "
              f"{l['lufs']:.1f} LUFS, peak {l['peak_dbtp']:.1f} dBTP)")


if __name__ == "__main__":
    main()
