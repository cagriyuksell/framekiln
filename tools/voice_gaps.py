#!/usr/bin/env python3
"""Silence breaths, mouth clicks and lip noise between phrases of a spoken voice track.

Speech is found from voicing (Praat pitch), not from loudness alone: a breath can be as loud as a
soft word ending, but it has no pitch. Each voiced run is widened while the signal stays loud
(word-final s, sh, t, k and initial unvoiced consonants), capped; everything else in a pause is
faded to silence with short raised-cosine ramps. Timing is untouched (same length in and out).

  python3 tools/voice_gaps.py voice.wav voice-clean.wav            # report + write
  python3 tools/voice_gaps.py --selftest
"""
# needs = ["numpy", "praat-parselmouth", "ffmpeg on PATH"]
import argparse
import subprocess
import sys

import numpy as np

SR = 48000
HOP = 0.01          # analysis frame (s)
LOUD = -30.0        # dB relative to the speech level (95th percentile): louder frames may extend speech
TAIL = 0.16         # longest unvoiced extension after a voiced run (word-final fricative)
HEAD = 0.10         # longest unvoiced extension before a voiced run (initial consonant)
MIN_GAP = 0.08      # shorter quiet spans stay (they are inside words)
FADE = 0.015        # ramp length (s)
RELEASE = -26.0     # a burst this loud within RELEASE_WIN of a kept run is a stop release (p, t, k)
RELEASE_WIN = 0.08
SPEECH = -18.0      # a quiet span holding a frame louder than this (dB re speech) is speech the pitch tracker missed
KEEP = 0.03         # extra margin kept after the speech tail before the fade starts


def read(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def write(path, x):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-i", "-",
                    "-c:a", "pcm_s16le", path], input=np.clip(x, -1, 1).astype(np.float32).tobytes(), check=True)


def voiced_frames(x, sr=SR):
    import parselmouth
    snd = parselmouth.Sound(x.astype(np.float64), sampling_frequency=sr)
    p = snd.to_pitch(time_step=HOP, pitch_floor=60, pitch_ceiling=500)
    n = int(np.ceil(len(x) / sr / HOP))
    v = np.zeros(n, bool)
    for t, f in zip(p.xs(), p.selected_array["frequency"]):
        k = int(t / HOP)
        if 0 <= k < n and f > 0:
            v[k] = True
    return v


def frame_db(x, sr=SR):
    h = int(HOP * sr)
    n = int(np.ceil(len(x) / h))
    pad = np.zeros(n * h, np.float32)
    pad[:len(x)] = x
    e = np.sqrt(np.mean(pad.reshape(n, h) ** 2, axis=1))
    return 20 * np.log10(e + 1e-9)


def speech_mask(db, voiced):
    """Per-frame True where speech is kept. db and voiced have equal length."""
    n = len(db)
    ref = np.percentile(db[voiced], 95) if voiced.any() else np.percentile(db, 95)
    loud = db - ref > LOUD
    # a single voiced frame in a breath is pitch-tracker noise: need 3 in a row (30 ms)
    v = voiced.copy()
    k = 0
    while k < n:
        if v[k]:
            j = k
            while j < n and v[j]:
                j += 1
            if j - k < 3:
                v[k:j] = False
            k = j
        else:
            k += 1
    m = v.copy()
    tail, head = int(round(TAIL / HOP)), int(round(HEAD / HOP))
    for k in range(n):
        if v[k] and (k + 1 >= n or not v[k + 1]):          # end of a voiced run: extend while loud
            j = k + 1
            while j < n and j - k <= tail and loud[j]:
                m[j] = True
                j += 1
        if v[k] and (k == 0 or not v[k - 1]):              # start of a voiced run: extend back while loud
            j = k - 1
            while j >= 0 and k - j <= head and loud[j]:
                m[j] = True
                j -= 1
    # keep a short margin after each kept run; fill holes shorter than MIN_GAP (inside words)
    keep = int(round(KEEP / HOP))
    out = m.copy()
    for k in range(n):
        if m[k] and (k + 1 >= n or not m[k + 1]):
            out[k + 1:k + 1 + keep] = True
    win = int(round(RELEASE_WIN / HOP))
    k = 0
    while k < n:                                           # stop release after a short closure: keep the burst
        if not out[k] and k > 0 and out[k - 1]:
            hits = [i for i in range(k, min(n, k + win)) if out[i] or db[i] - ref > RELEASE]
            if hits and not out[hits[0]]:
                i = hits[0]
                while i < n and not out[i] and db[i] - ref > RELEASE - 6 and i - hits[0] < 6:
                    i += 1
                out[k:i + keep] = True
                k = i + keep
                continue
        k += 1
    k = 0
    while k < n:                                           # unvoiced but speech-loud (aspirated k, creaky ğ): keep
        if not out[k]:
            j = k
            while j < n and not out[j]:
                j += 1
            if (db[k:j] - ref).max() > SPEECH:
                out[k:j] = True
            k = j
        else:
            k += 1
    k = 0
    gap = int(round(MIN_GAP / HOP))
    while k < n:
        if not out[k]:
            j = k
            while j < n and not out[j]:
                j += 1
            if k > 0 and j < n and j - k < gap:
                out[k:j] = True
            k = j
        else:
            k += 1
    return out


def gain_curve(mask, length, sr=SR):
    """Sample gain from a frame mask with raised-cosine ramps of FADE seconds."""
    h = int(HOP * sr)
    g = np.repeat(mask.astype(np.float32), h)[:length]
    if len(g) < length:
        g = np.pad(g, (0, length - len(g)), constant_values=g[-1] if len(g) else 1)
    r = int(FADE * sr)
    ramp = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, r))
    d = np.diff(g, prepend=g[0])
    for i in np.flatnonzero(d > 0):                         # silence -> speech: fade in ending at i
        a = max(0, i - r)
        g[a:i] = np.minimum(1, np.maximum(g[a:i], ramp[-(i - a):] if i - a else ramp[:0]))
    for i in np.flatnonzero(d < 0):                         # speech -> silence: fade out starting at i
        b = min(length, i + r)
        g[i:b] = np.maximum(g[i:b], ramp[::-1][:b - i])
    return g


def clean(x, sr=SR, voiced=None):
    db = frame_db(x, sr)
    v = voiced_frames(x, sr) if voiced is None else voiced
    v = np.pad(v, (0, max(0, len(db) - len(v))))[:len(db)]
    m = speech_mask(db, v)
    g = gain_curve(m, len(x), sr)
    return x * g, m, db


def report(x, y, m, db):
    ref = np.percentile(db[m], 95) if m.any() else 0
    quiet = ~m
    gaps, k, n = [], 0, len(m)
    while k < n:
        if quiet[k]:
            j = k
            while j < n and quiet[j]:
                j += 1
            seg = db[k:j] - ref
            gaps.append((k * HOP, j * HOP, float(seg.max())))
            k = j
        else:
            k += 1
    loud = [g for g in gaps if g[2] > -45]
    return (f"gaps silenced: {len(gaps)} ({sum(b - a for a, b, _ in gaps):.1f} s); "
            f"{len(loud)} held noise louder than -45 dB (breaths, clicks), loudest {max([g[2] for g in gaps] or [-99]):.0f} dB")


def selftest():
    sr = SR
    t = lambda s: np.arange(int(s * sr)) / sr
    rng = np.random.default_rng(1)
    vowel = lambda s: 0.3 * np.sin(2 * np.pi * 120 * t(s)) * (1 + 0.5 * np.sin(2 * np.pi * 240 * t(s)))
    hiss = lambda s, a: a * rng.standard_normal(len(t(s)))
    parts = [vowel(0.5), hiss(0.08, 0.05),            # word ending in a fricative (kept)
             np.zeros(int(0.12 * sr)), hiss(0.3, 0.01),  # breath in the pause (removed)
             np.zeros(int(0.1 * sr)), vowel(0.5),
             np.zeros(int(0.03 * sr)), hiss(0.1, 0.15),   # loud unvoiced consonant mid-phrase (kept)
             vowel(0.4),
             np.zeros(int(0.04 * sr)), hiss(0.04, 0.015),  # stop release after closure (kept)
             np.zeros(int(0.3 * sr)), vowel(0.4)]
    x = np.concatenate(parts).astype(np.float32)
    b = np.cumsum([0] + [len(p) for p in parts]) / sr
    y, m, db = clean(x, sr)
    rms = lambda a, c: float(np.sqrt(np.mean(y[int(a * sr):int(c * sr)] ** 2)))
    fric = rms(b[1], b[2] - 0.01)
    breath = rms(b[3] + 0.02, b[4] - 0.02)
    cons = rms(b[7] + 0.01, b[8] - 0.01)
    rel = rms(b[10], b[11])
    tail_quiet = rms(b[11] + 0.1, b[12] - 0.05)
    ok = fric > 0.03 and breath < 1e-4 and abs(len(y) - len(x)) == 0 and rms(b[5] + 0.05, b[6]) > 0.1 and cons > 0.1 and rel > 0.01 and tail_quiet < 1e-4
    print(f"selftest: fricative kept rms {fric:.3f}, loud consonant kept rms {cons:.3f}, breath rms {breath:.6f}, "
          f"stop release kept rms {rel:.4f}, length same -> {'ok' if ok else 'FAIL'}")
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("inp", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(0 if selftest() else 1)
    if not a.inp or not a.out:
        ap.error("voice_gaps.py IN OUT")
    x = read(a.inp)
    y, m, db = clean(x)
    write(a.out, y)
    print(report(x, y, m, db))


if __name__ == "__main__":
    main()
