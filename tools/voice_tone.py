#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["numpy"]
# needs = ["ffmpeg on PATH, built with the rubberband filter (ffmpeg -filters | grep rubberband)"]
# ///
"""
voice_tone.py - make a recorded voice sound deeper and fuller ("radio voice"), locally and free.

Two independent controls, so the voice stays the speaker's own and does not turn into a cartoon:
  pitch    semitones down                     the note of the voice (rubberband)
  formant  ratio below 1                      the size of the "body": the spectral envelope is moved
                                              along the frequency axis (cepstral envelope warp, numpy)
then a broadcast chain: high-pass, low shelf, mud cut, presence, compressor, loudness to -16 LUFS.
Duration and timing are unchanged, so word timings measured before or after this step stay valid.

Why not rubberband's formant=preserved: in the ffmpeg builds tested it changed nothing (a 925 Hz resonance
moved to 625 Hz at pitch 0.7 with both formant=shifted and formant=preserved). So rubberband shifts pitch and
formants together, and the envelope is then moved back by formant / pitch_ratio here.

usage
  python3 tools/voice_tone.py in.wav out.wav [--preset light|medium|strong] [--pitch -1.5] [--formant 0.96]
  python3 tools/voice_tone.py in.wav --samples DIR      writes the original and all presets for a listening test
  python3 tools/voice_tone.py --selftest                proves the formant control moves a known resonance

Presets (start with light; past about -3 semitones or formant 0.92 most voices sound processed):
  light   pitch -1.0 st, formant 0.97
  medium  pitch -2.0 st, formant 0.95
  strong  pitch -3.0 st, formant 0.93
Use it on the user's own voice only.
"""
import argparse
import os
import subprocess
import sys

import numpy as np

FS, N, H = 48000, 2048, 512
PRESETS = {"light": (-1.0, 0.97), "medium": (-2.0, 0.95), "strong": (-3.0, 0.93)}
CHAIN = ("bass=g=3:f=110:w=0.7,"                     # warmth
         "equalizer=f=320:t=q:w=1.2:g=-2,"            # less boxy mud
         "equalizer=f=3200:t=q:w=1.4:g=2,"            # presence, words stay clear after the pitch drop
         "acompressor=threshold=-20dB:ratio=3:attack=8:release=160:makeup=2,"
         "loudnorm=I=-16:TP=-1.5:LRA=9,aresample=48000")


def ff(args, data=None):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], input=data, capture_output=True)
    if r.returncode:
        raise RuntimeError("ffmpeg: " + r.stderr.decode("utf8", "replace")[:400])
    return r.stdout


def envelope(logmag, cut):
    """True envelope: a smooth spectrum resting on the harmonic peaks (iterated cepstral smoothing)."""
    a = logmag.copy()
    for _ in range(12):
        c = np.fft.irfft(a, N, axis=1)
        c[:, cut:N - cut + 1] = 0
        v = np.fft.rfft(c, N, axis=1).real
        a = np.maximum(logmag, v)
    return v


def warp(x, ratio):
    """Move the spectral envelope by `ratio` along frequency; pitch and duration stay."""
    if abs(ratio - 1) < 1e-3 or len(x) < N:
        return x
    w = np.hanning(N + 1)[:-1]
    p = np.pad(x, (N, N + H))
    k = 1 + (len(p) - N) // H
    idx = np.arange(N)[None] + H * np.arange(k)[:, None]
    out, norm, f = np.zeros(len(p)), np.zeros(len(p)), np.arange(N // 2 + 1)
    for a in range(0, k, 2000):
        j = idx[a:a + 2000]
        X = np.fft.rfft(p[j] * w, axis=1)
        L = np.log(np.abs(X) + 1e-7)
        V = envelope(L, int(FS * 0.0028))
        K = np.stack([np.interp(f / ratio, f, v) for v in V])
        y = np.fft.irfft(X * np.exp(np.clip(K - V, -4.0, 2.8)), N, axis=1) * w
        for n, s in enumerate(j[:, 0]):
            out[s:s + N] += y[n]
            norm[s:s + N] += w * w
    return (out / np.maximum(norm, 1e-6))[N:N + len(x)]


def process(src, dst, pitch_st, formant, polish=True):
    if os.path.abspath(src) == os.path.abspath(dst):
        sys.exit("voice_tone: the output must not overwrite the original (exit 2)")
    if not (-6 <= pitch_st <= 6 and 0.8 <= formant <= 1.2):
        sys.exit("voice_tone: pitch must be within +-6 semitones and formant within 0.8-1.2 (exit 2)")
    ratio = 2 ** (pitch_st / 12)
    raw = ff(["-i", src, "-vn", "-ac", "1", "-ar", str(FS), "-af",
              f"highpass=f=70,rubberband=pitch={ratio:.6f}:pitchq=quality", "-f", "f32le", "-"])
    x = np.frombuffer(raw, np.float32).astype(float)
    if len(x) < FS // 4:
        sys.exit("voice_tone: recording too short or silent (exit 2)")
    y = warp(x, formant / ratio)                       # rubberband moved formants by `ratio`; land them on `formant`
    y = y / max(1e-9, np.abs(y).max()) * 0.9
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    ff(["-f", "f32le", "-ar", str(FS), "-ac", "1", "-i", "-", "-af", CHAIN if polish else "anull",
        "-c:a", "pcm_s16le", dst], y.astype(np.float32).tobytes())


def selftest():
    """A 120 Hz pulse train through a 1000 Hz resonator; after pitch -6 st and formant 1.0 the resonance must stay,
    after formant 0.8 it must move to about 800 Hz."""
    import tempfile
    t = np.zeros(FS * 2)
    t[::400] = 1.0
    r, y = np.exp(-np.pi * 80 / FS), np.zeros(len(t))
    a1, a2 = 2 * r * np.cos(2 * np.pi * 1000 / FS), -r * r
    for n in range(len(t)):
        y[n] = t[n] + a1 * (y[n - 1] if n else 0) + a2 * (y[n - 2] if n > 1 else 0)
    d = tempfile.mkdtemp()
    src = os.path.join(d, "synth.wav")
    ff(["-f", "f64le", "-ar", str(FS), "-ac", "1", "-i", "-", src], (y / np.abs(y).max() * 0.8).tobytes())

    def peak(p):
        z = np.frombuffer(ff(["-i", p, "-ac", "1", "-ar", str(FS), "-f", "f32le", "-"]), np.float32).astype(float)[FS // 2:-FS // 2]
        s, f = np.abs(np.fft.rfft(z * np.hanning(len(z)))) ** 2, np.fft.rfftfreq(len(z), 1 / FS)
        bins = np.arange(300, 2000, 25)
        return int(bins[int(np.argmax([s[(f >= b) & (f < b + 150)].max() for b in bins]))] + 75)

    got = {}
    for name, fr in (("keep", 1.0), ("lower", 0.8)):
        out = os.path.join(d, name + ".wav")
        process(src, out, -6.0, fr, polish=False)
        got[name] = peak(out)
    base = peak(src)
    ok = abs(got["keep"] - base) <= 100 and abs(got["lower"] - 0.8 * base) <= 100
    print(f"resonance: original {base} Hz, pitch -6 st formant 1.0 -> {got['keep']} Hz, formant 0.8 -> {got['lower']} Hz: "
          + ("ok" if ok else "FAIL"))
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser(description="Deeper, fuller voice (see the module docstring).")
    ap.add_argument("src", nargs="?")
    ap.add_argument("dst", nargs="?")
    ap.add_argument("--preset", choices=list(PRESETS), default="light")
    ap.add_argument("--pitch", type=float, help="semitones, negative is deeper (overrides the preset)")
    ap.add_argument("--formant", type=float, help="ratio, below 1 is a bigger body (overrides the preset)")
    ap.add_argument("--samples", help="folder: write original + every preset for a listening test")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
    if not args.src:
        sys.exit("voice_tone: give an input file (exit 2)")
    if args.samples:
        os.makedirs(args.samples, exist_ok=True)
        ff(["-i", args.src, "-ac", "1", "-ar", "48000", "-af", "loudnorm=I=-16:TP=-1.5:LRA=9,aresample=48000",
            os.path.join(args.samples, "0-original.wav")])
        for k, (name, (pst, fr)) in enumerate(PRESETS.items(), 1):
            process(args.src, os.path.join(args.samples, f"{k}-{name}.wav"), pst, fr)
        print(f"samples -> {args.samples}")
        return
    if not args.dst:
        sys.exit("voice_tone: give an output file or --samples DIR (exit 2)")
    pst, fr = PRESETS[args.preset]
    process(args.src, args.dst, args.pitch if args.pitch is not None else pst, args.formant if args.formant is not None else fr)
    print(f"-> {args.dst}")


if __name__ == "__main__":
    main()
