#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# needs = ["ffmpeg on PATH, built with the rubberband filter (ffmpeg -filters | grep rubberband)"]
# ///
"""
voice_tone.py - make a recorded voice sound deeper and fuller ("radio voice"), locally and free, with ffmpeg.

Three independent controls, so the voice stays the speaker's own and does not turn into a cartoon:
  pitch    semitones down (rubberband, formants preserved)    the note of the voice
  formant  ratio below 1 (resample trick)                      the size of the "body"; small steps only
  eq       low shelf + mud cut + presence + compressor           warmth and closeness, like a broadcast chain
Duration and timing are unchanged, so word timings measured before or after this step stay valid.

usage
  python3 tools/voice_tone.py in.wav out.wav [--preset light|medium|strong] [--pitch -1.5] [--formant 0.96]
  python3 tools/voice_tone.py in.wav --samples DIR      writes the original and all presets for a listening test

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

PRESETS = {"light": (-1.0, 0.97), "medium": (-2.0, 0.95), "strong": (-3.0, 0.93)}

EQ = ("highpass=f=70,"
      "bass=g=3:f=110:w=0.7,"                       # warmth
      "equalizer=f=320:t=q:w=1.2:g=-2,"              # less boxy mud
      "equalizer=f=3200:t=q:w=1.4:g=2,"              # presence, words stay clear after the pitch drop
      "acompressor=threshold=-20dB:ratio=3:attack=8:release=160:makeup=2")


def chain(pitch_st, formant, sr=48000):
    """Pitch and formant set independently. asetrate scales both pitch and formants by `formant` and
    slows the audio; rubberband then restores the tempo and moves the pitch to the target with
    formants preserved, so the formant change is exactly `formant` and the pitch change is pitch_st."""
    p = 2 ** (pitch_st / 12)
    return (f"aresample={sr},asetrate={sr * formant:.0f},aresample={sr},"
            f"rubberband=tempo={1 / formant:.6f}:pitch={p / formant:.6f}:formant=preserved:transients=smooth,"
            + EQ)


def run(src, dst, pitch_st, formant):
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", src, "-af", chain(pitch_st, formant),
                    "-ac", "1", "-ar", "48000", dst], check=True)


def main():
    ap = argparse.ArgumentParser(description="Deeper, fuller voice with ffmpeg (see the module docstring).")
    ap.add_argument("src")
    ap.add_argument("dst", nargs="?")
    ap.add_argument("--preset", choices=list(PRESETS), default="light")
    ap.add_argument("--pitch", type=float, help="semitones, negative is deeper (overrides the preset)")
    ap.add_argument("--formant", type=float, help="ratio, below 1 is a bigger body (overrides the preset)")
    ap.add_argument("--samples", help="folder: write original + every preset for a listening test")
    args = ap.parse_args()

    if args.samples:
        os.makedirs(args.samples, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", args.src, "-ac", "1", "-ar", "48000",
                        os.path.join(args.samples, "0-original.wav")], check=True)
        for k, (name, (pst, fr)) in enumerate(PRESETS.items(), 1):
            run(args.src, os.path.join(args.samples, f"{k}-{name}.wav"), pst, fr)
        print(f"samples -> {args.samples}")
        return
    if not args.dst:
        sys.exit("voice_tone: give an output file or --samples DIR (exit 2)")
    pst, fr = PRESETS[args.preset]
    run(args.src, args.dst, args.pitch if args.pitch is not None else pst, args.formant if args.formant is not None else fr)
    print(f"-> {args.dst}")


if __name__ == "__main__":
    main()
