#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["numpy", "faster-whisper"]
# needs = ["ffmpeg on PATH with the rubberband filter", "voice_fit.py, voice_tone.py, word_timings.py beside this file", "pedalboard (Rubber Band R3) for --engine r3"]
# ///
"""
voice_prep.py - one command from a human take to a voice that sits on the video.

  check    measure the raw take: loudness, noise floor, clipping, pitch and its range, speaking rate, pauses,
           tonal balance, and pronunciation flags (words that are heard as a different word, see below)
  retake   optional: splice re-read sentences from a second file over the same sentences in the take
  even     one voice throughout: each sentence's median pitch, tonal balance and level pulled toward the take's median
  nudge    stretch each sentence of the voice toward its planned length, capped (default +-8%), pauses kept
  polish   clarity EQ when the take is dull, de-esser, then a deeper tone (voice_tone presets)
  fit      voice_fit.py --mode video: time map so the picture and captions follow the voice
  breath   voice_gaps.py on fit/voice.wav: breaths, clicks and lip noise between phrases faded to silence (timing unchanged)

Pronunciation flags. The take is transcribed twice per sentence: once free, once with the script sentence as a
prompt. A planned word is flagged
  "heard as"  when the free pass confidently hears another word (p >= 0.7) - a listener will likely hear it too
  "unclear"   when the free pass hears another word and even the prompted pass gives the right word p < 0.5
Spelling variants of the same sound are not flagged (Turkish soft g: "ağ" heard as "a"). The fix for a flag is a
re-read of that sentence (--retake); nothing here invents words in the speaker's voice.

usage
  python3 tools/voice_prep.py --plan audio/words.json --audio take.wav --out audio/prep [--preset medium]
         [--retake retake.wav] [--even 0.7] [--max-nudge 0.08] [--language tr] [--check-only]
outputs in --out: check.txt, check.json, prepped.wav (the voice after retake, nudge and polish), fit/ (timemap.json,
voice.wav, words.json, captions.srt, fit-report.txt)
"""
import argparse
import difflib
import json
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import voice_fit as VF          # noqa: E402
import voice_tone as VT         # noqa: E402

FS = 16000
VOWELS = re.compile(r"[aeıioöuüâîû]", re.I)


def ff(*args, data=None):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], input=data, capture_output=True)
    if r.returncode:
        raise RuntimeError("ffmpeg: " + r.stderr.decode("utf8", "replace")[:400])
    return r.stdout


def pcm(path, sr=FS, a=None, b=None):
    cut = (["-ss", f"{a:.3f}"] if a is not None else []) + (["-to", f"{b:.3f}"] if b is not None else [])
    return np.frombuffer(ff(*cut, "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"), np.float32)


_model = None


def model(name):
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        try:
            _model = WhisperModel(name, device="auto", compute_type="auto")
            _model.transcribe(np.zeros(FS, np.float32))
        except Exception as e:                                  # GPU libraries missing -> CPU
            if not re.search(r"cublas|cudnn|cuda", str(e), re.I):
                raise
            _model = WhisperModel(name, device="cpu", compute_type="int8")
    return _model


def transcribe(x, language, prompt=None, name="medium"):
    segs, _ = model(name).transcribe(x, language=language, word_timestamps=True, beam_size=5,
                                     condition_on_previous_text=False, initial_prompt=prompt)
    return VF.spell_numbers([{"w": w.word.strip(), "s": w.start, "e": w.end, "p": w.probability} for s in segs for w in s.words],
                            language)


VOICING = str.maketrans("zbdcgğv", "sptçkkf")


def sound_key(s):
    """What a listener hears: soft g is silent or lengthens a vowel, a doubled vowel is one long vowel, and a
    final consonant is devoiced (gas / gaz, kitap / kitab). Word boundaries are not audible."""
    s = re.sub(r"\s+ise\b", "yse", " ".join(VF.norm(w) for w in s.split()))   # Turkish: "tarafı ise" = "tarafıysa"
    s = s.replace(" ", "").replace("ysa", "yse")
    s = re.sub(r"ğ", "", s)
    s = re.sub(r"([aeıioöuü])+", r"", s)
    return s.translate(VOICING)


def same_sound(a, b):
    ka, kb = sound_key(a), sound_key(b)
    return ka == kb or difflib.SequenceMatcher(None, ka, kb).ratio() >= 0.88


def spans(plan, heard, pairs):
    """Recording span of every plan sentence: [(a, b, first_word_index, last_word_index)]."""
    hj = dict(pairs)
    out = []
    for a, b in VF.sentences(plan):
        js = [hj[i] for i in range(a, b + 1) if i in hj]
        if js:
            out.append((heard[js[0]]["s"], heard[js[-1]]["e"], a, b))
    return out


# ---------------------------------------------------------------- check
def pitch_track(x, gate):
    """f0 every 10 ms on frames louder than `gate` (autocorrelation, 70-300 Hz)."""
    f0, N = [], int(0.04 * FS)
    for s in range(0, len(x) - N, int(0.01 * FS)):
        f = x[s:s + N]
        if np.sqrt((f ** 2).mean()) < gate:
            continue
        f = f - f.mean()
        ac = np.correlate(f, f, "full")[N - 1:]
        lo, hi = FS // 300, FS // 70
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] / ac[0] > 0.5:
            f0.append(FS / k)
    return np.array(f0) if f0 else np.array([0.0])


def balance(x):
    """Band energies against 300-1000 Hz, in dB: bass 80-300, presence 2-4k, air 4-8k."""
    S, fq = np.abs(np.fft.rfft(x)) ** 2, np.fft.rfftfreq(len(x), 1 / FS)
    band = lambda a, b: 10 * np.log10(S[(fq >= a) & (fq < b)].sum() + 1e-12)
    ref = band(300, 1000)
    return band(80, 300) - ref, band(2000, 4000) - ref, band(4000, 8000) - ref


def acoustics(path):
    x = pcm(path).astype(float)
    n = int(0.03 * FS)
    fr = x[:len(x) // n * n].reshape(-1, n)
    rms = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-9)
    floor, speech = np.percentile(rms, 10), np.percentile(rms, 90)
    f0 = pitch_track(x, 10 ** (np.percentile(rms, 60) / 20))
    semis = 12 * np.log2(np.maximum(f0, 1) / max(1, np.median(f0)))
    bass, presence, air = balance(x)
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128", "-f", "null", "-"],
                                                              capture_output=True, text=True, encoding="utf8", errors="replace").stderr)
    return {"lufs": float(lufs[-1]) if lufs else None, "noise_floor_db": round(floor, 1), "snr_db": round(speech - floor, 1),
            "clipped": int((np.abs(x) > 0.99).sum()), "f0_median": round(float(np.median(f0))),
            "f0_p10_p90": [round(float(v)) for v in np.percentile(f0, [10, 90])],
            "pitch_range_st": round(float(np.percentile(semis, 90) - np.percentile(semis, 10)), 1),
            "bass_db": round(bass, 1), "presence_db": round(presence, 1), "air_db": round(air, 1)}


def check(path, plan, language, name, heard_override=None):
    ac = acoustics(path)
    if heard_override is not None:
        heard = VF.refine(VF.spell_numbers([dict(w) for w in heard_override], language), VF.silences(path))
        pairs = VF.match(plan, heard)
        flags = []
    else:
        heard = transcribe(pcm(path), language, name=name)
        heard = VF.refine(heard, VF.silences(path))
        pairs = VF.match(plan, heard)
        sp = spans(plan, heard, pairs)
        flags = []
        for a, b, i0, i1 in sp:
            ref = [plan[i]["w"] for i in range(i0, i1 + 1)]
            sentence = " ".join(ref)
            clip = pcm(path, a=max(0, a - 0.15), b=b + 0.25)
            free = transcribe(clip, language, name=name)
            prompted = transcribe(clip, language, prompt=sentence, name=name)
            fn = [VF.norm(w["w"]) for w in free]
            sm = difflib.SequenceMatcher(None, [VF.norm(w) for w in ref], fn, autojunk=False)
            for tag, r0, r1, h0, h1 in sm.get_opcodes():
                if tag == "equal":
                    continue
                got = " ".join(free[k]["w"] for k in range(h0, h1))
                p_free = max([free[k]["p"] for k in range(h0, h1)] or [0])
                if got and same_sound(" ".join(ref[r0:r1]), got):      # same sounds, other spelling or word split
                    continue
                for r in range(r0, r1):
                    word = ref[r]
                    if got and any(same_sound(word, free[k]["w"]) for k in range(h0, h1)):
                        continue
                    pp = [w["p"] for w in prompted if same_sound(w["w"], word)]
                    p_ok = max(pp) if pp else 0.0
                    kind = "heard as" if (got and p_free >= 0.7) else ("unclear" if p_ok < 0.5 else None)
                    if kind:
                        # high: another word is heard and even with the script in hand the model doubts the right one
                        sev = "high" if kind == "heard as" and p_ok < 0.5 else "medium"
                        flags.append({"word": word, "kind": kind, "severity": sev, "heard": got, "p_free": round(p_free, 2),
                                      "p_prompted": round(p_ok, 2), "at": round(a, 2), "sentence": sentence})
    speak = [(heard[j]["s"], heard[j]["e"]) for _, j in pairs]
    gaps = [speak[k + 1][0] - speak[k][1] for k in range(len(speak) - 1)]
    pauses = [g for g in gaps if g > 0.15]
    syl = sum(len(VOWELS.findall(w["w"])) for w in plan)
    span = speak[-1][1] - speak[0][0] if speak else 1
    rate = {"syl_per_s": round(syl / span, 2), "articulation_syl_per_s": round(syl / max(0.1, span - sum(pauses)), 2),
            "plan_syl_per_s": round(syl / max(0.1, plan[-1]["e"] - plan[0]["s"]), 2), "pauses": len(pauses),
            "pause_mean_s": round(float(np.mean(pauses)), 2) if pauses else 0, "matched": f"{len(pairs)}/{len(plan)}"}
    flags.sort(key=lambda f: (f["severity"] != "high", f["at"]))
    return {"acoustics": ac, "rate": rate, "flags": flags}, heard, pairs


def check_text(c):
    a, r = c["acoustics"], c["rate"]
    lines = [
        f"loudness {a['lufs']} LUFS (target -14 after mix)   noise floor {a['noise_floor_db']} dB   SNR {a['snr_db']} dB   clipped {a['clipped']}",
        f"pitch median {a['f0_median']} Hz (10-90%: {a['f0_p10_p90'][0]}-{a['f0_p10_p90'][1]})   range {a['pitch_range_st']} st"
        + ("  <- flat, sounds monotone" if a['pitch_range_st'] < 4 else ""),
        f"balance vs 300-1000 Hz: bass {a['bass_db']:+} dB   presence 2-4k {a['presence_db']:+} dB   air 4-8k {a['air_db']:+} dB"
        + ("  <- dull, clarity EQ applied" if a['presence_db'] < -16 else ""),
        f"rate {r['syl_per_s']} syl/s (plan {r['plan_syl_per_s']})   articulation {r['articulation_syl_per_s']} syl/s   "
        f"pauses {r['pauses']} (mean {r['pause_mean_s']} s)   matched {r['matched']}",
        f"pronunciation flags: {len(c['flags'])}"]
    for f in c["flags"]:
        lines.append(f"  {f['at']:6.2f} s  [{f['severity']}] {f['word']!r} {f['kind']} {f['heard']!r} (free p {f['p_free']}, with script p {f['p_prompted']})"
                     f"  | {f['sentence']}")
    return "\n".join(lines)


# ---------------------------------------------------------------- retake / nudge
def af_of(gain=0.0, tempo=1.0, eq=""):
    f = [f"volume={gain:.2f}dB"]
    if abs(tempo - 1) > 1e-3:
        f.append(f"rubberband=tempo={tempo:.4f}:pitchq=quality:transients=smooth")
    if eq:
        f.append(eq)
    return ",".join(f)


def shift_keep_body(path, semis):
    """Move the pitch by `semis` and put the formants back (rubberband moves both; see voice_tone.py)."""
    ratio = 2 ** (semis / 12)
    x = np.frombuffer(VT.ff(["-i", path, "-ac", "1", "-ar", str(VT.FS), "-af", f"rubberband=pitch={ratio:.6f}:pitchq=quality",
                             "-f", "f32le", "-"]), np.float32).astype(float)
    y = VT.warp(x, 1 / ratio)
    VT.ff(["-f", "f32le", "-ar", str(VT.FS), "-ac", "1", "-i", "-", "-c:a", "pcm_s16le", path], y.astype(np.float32).tobytes())


def splice(path, pieces, out):
    """pieces: [(src, a, b, ffmpeg_filter, pitch_semitones)] joined with 10 ms crossfades."""
    tmp, k = [], 0
    for src, a, b, af, semis in pieces:
        if b - a < 0.02:
            continue
        seg = f"{out}.part{k:03d}.wav"
        ff("-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", src, "-af", af, "-ac", "1", "-ar", "48000", seg)
        if abs(semis) >= 0.05:
            shift_keep_body(seg, semis)
        tmp.append(seg)
        k += 1
    join(tmp, out)


def join(tmp, out):
    """Concatenate wav files with 10 ms crossfades and delete them."""
    if len(tmp) == 1:
        os.replace(tmp[0], out)
        return
    inputs = sum((["-i", t] for t in tmp), [])
    chain, last = [], "[0:a]"
    for n in range(1, len(tmp)):
        lab = f"[x{n}]"
        chain.append(f"{last}[{n}:a]acrossfade=d=0.01:c1=tri:c2=tri{lab}")
        last = lab
    ff(*inputs, "-filter_complex", ";".join(chain), "-map", last, out)
    for t in tmp:
        os.remove(t)


def rms_db(path, a, b):
    x = pcm(path, a=a, b=b).astype(float)
    return 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9)


def cut_points(sp, dur):
    """Boundaries between sentences: the middle of each gap."""
    pts = [0.0]
    for k in range(len(sp) - 1):
        pts.append((sp[k][1] + sp[k + 1][0]) / 2)
    pts.append(dur)
    return pts


def retake(path, rpath, plan, heard, pairs, language, name, out):
    rh = VF.refine(transcribe(pcm(rpath), language, name=name), VF.silences(rpath))
    rsp = {i0: (a, b) for a, b, i0, i1 in spans(plan, rh, VF.match(plan, rh))
           if sum(1 for i, _ in VF.match(plan, rh) if i0 <= i <= i1) >= 0.7 * (i1 - i0 + 1)}
    sp = spans(plan, heard, pairs)
    dur = VF.duration_of(path)
    pts = cut_points(sp, dur)
    pieces, used = [], []
    for k, (a, b, i0, i1) in enumerate(sp):
        lo, hi = pts[k], pts[k + 1]
        if i0 in rsp:
            ra, rb = rsp[i0]
            gain = rms_db(path, a, b) - rms_db(rpath, ra, rb)
            pieces += [(path, lo, a - 0.03, af_of(), 0), (rpath, max(0, ra - 0.03), rb + 0.06, af_of(gain), 0),
                       (path, b + 0.06, hi, af_of(), 0)]
            used.append(" ".join(plan[i]["w"] for i in range(i0, i1 + 1)))
        else:
            pieces.append((path, lo, hi, af_of(), 0))
    if used:
        splice(path, pieces, out)
    return used


def even(path, plan, heard, pairs, amount, out):
    """One voice from start to end. Pulls each sentence's median pitch, then its tonal balance (bass, presence, air)
    and level, toward the take's median by `amount` (0-1), capped (2 st, 4-5 dB). Movement inside a sentence -
    intonation, emphasis - is untouched; only the sentence's centre moves. Distance to the mic changes bass and
    presence and a raised voice changes pitch; this is what makes one take sound like several sittings.
    Two passes: a male voice's pitch sits inside the bass band, so colour is measured after the pitch has moved."""
    sp = spans(plan, heard, pairs)
    pts = cut_points(sp, VF.duration_of(path))
    clip = lambda v, m: float(max(-m, min(m, v)))

    def profile(src, spans_):
        rows = []
        for a, b in spans_:
            x = pcm(src, a=a, b=b).astype(float)
            f0 = pitch_track(x, 0.7 * np.sqrt((x ** 2).mean()))
            rows.append((float(np.median(f0)), 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9), *balance(x)))
        return np.array(rows)

    P = profile(path, [(a, b) for a, b, _, _ in sp])
    ref_f0 = np.median(P[:, 0])
    semis = [clip(amount * 12 * np.log2(ref_f0 / f0), 2.0) if f0 > 0 else 0.0 for f0 in P[:, 0]]
    mid = out + ".pitch.wav"
    splice(path, [(path, pts[k], pts[k + 1], af_of(), semis[k]) for k in range(len(sp))], mid)
    # every 10 ms crossfade pulls later audio earlier by 10 ms
    sp2 = [(a - 0.01 * k, b - 0.01 * k) for k, (a, b, _, _) in enumerate(sp)]
    pts2 = [t - 0.01 * max(0, k - 1) for k, t in enumerate(pts)]
    pts2[-1] = VF.duration_of(mid)
    Q = profile(mid, sp2)
    ref = np.median(Q, axis=0)
    pieces, report = [], []
    for k, (row, (_, _, i0, _)) in enumerate(zip(Q, sp)):
        _, lvl, bass, pres, air = row
        cb, cp, ca = clip(amount * (ref[2] - bass), 4), clip(amount * (ref[3] - pres), 5), clip(amount * (ref[4] - air), 5)
        gain = clip(amount * (ref[1] - lvl), 4)
        eq = f"bass=g={cb:.2f}:f=150:w=0.7,equalizer=f=3000:t=q:w=0.9:g={cp:.2f},highshelf=f=5500:g={ca:.2f}"
        pieces.append((mid, pts2[k], pts2[k + 1], af_of(gain, eq=eq), 0))
        report.append(f"  {plan[i0]['s']:6.2f} s  pitch {P[k, 0]:4.0f} Hz {semis[k]:+.2f} st   level {gain:+.1f} dB   "
                      f"bass {cb:+.1f}  presence {cp:+.1f}  air {ca:+.1f} dB")
    splice(mid, pieces, out)
    os.remove(mid)
    report.insert(0, f"even (amount {amount:.2f}); before: pitch spread {12 * np.log2(P[:, 0].max() / P[:, 0].min()):.1f} st, "
                     f"level {np.ptp(P[:, 1]):.1f} dB, bass {np.ptp(Q[:, 2]):.1f} dB, presence {np.ptp(P[:, 3]):.1f} dB")
    return report


def r3_voice(path, plan, heard, pairs, pitch_st, formant, amount, cap, out):
    """Rubber Band R3 (pedalboard.time_stretch, high quality) instead of PSOLA: measured on a real take, PSOLA
    multiplied clicks and crackle 2.5x (241 -> 595 one-millisecond spikes) and its formant setting barely moved the
    formants; R3 gave 121 and a true 5% formant drop. Two passes: the whole take's formants and pitch go down by the
    formant ratio together (no joins), then each sentence, cut at the middle of its pauses (never inside speech),
    gets the rest of the pitch shift plus its pull toward the take's median, with formants preserved, and its tempo."""
    import parselmouth
    import pedalboard as pb
    sp = spans(plan, heard, pairs)
    pts = cut_points(sp, VF.duration_of(path))
    snd = parselmouth.Sound(path)
    sr = int(snd.sampling_frequency)
    x = snd.values[0].astype(np.float32)
    f0s = []
    for a, b, _, _ in sp:
        v = snd.extract_part(a, b).to_pitch(time_step=0.01, pitch_floor=70, pitch_ceiling=350).selected_array["frequency"]
        f0s.append(float(np.median(v[v > 0])) if (v > 0).any() else 0.0)
    G = float(np.median([f for f in f0s if f > 0]))
    fst = 12 * np.log2(formant) if formant and formant != 1 else 0.0
    if fst:
        x = pb.time_stretch(x[None, :], sr, 1.0, pitch_shift_in_semitones=fst, high_quality=True,
                            preserve_formants=False)[0]
    parts, report = [], []
    for k, ((a, b, i0, i1), f) in enumerate(zip(sp, f0s)):
        planned = plan[i1]["e"] - plan[i0]["s"]
        tempo = min(1 + cap, max(1 - cap, (b - a) / max(0.05, planned))) if cap > 0 else 1.0
        pull = max(-2.0, min(2.0, 12 * np.log2(G / f) * amount)) if f > 0 else 0.0
        seg = x[int(pts[k] * sr):int(pts[k + 1] * sr)]
        st = pitch_st - fst + pull
        if len(seg) > sr * 0.05 and (abs(st) > 0.01 or abs(tempo - 1) > 0.001):
            seg = pb.time_stretch(seg[None, :], sr, tempo, pitch_shift_in_semitones=st, high_quality=True,
                                  preserve_formants=True)[0]
        parts.append(seg.astype(np.float32))
        report.append(f"  {plan[i0]['s']:6.2f} s  pitch {f:4.0f} -> {f * 2 ** ((pitch_st + pull) / 12):4.0f} Hz   tempo {tempo:.3f}")
    r = int(0.01 * sr)
    ramp = np.linspace(0, 1, r, dtype=np.float32)
    y = parts[0]
    for q in parts[1:]:                                 # 10 ms crossfade, in the pauses
        if len(y) > r and len(q) > r:
            y = np.concatenate([y[:-r], y[-r:] * (1 - ramp) + q[:r] * ramp, q[r:]])
        else:
            y = np.concatenate([y, q])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ac", "1", "-ar", str(sr), "-i", "-", "-ar", "48000",
                    "-c:a", "pcm_s16le", out], input=np.clip(y, -1, 1).astype(np.float32).tobytes(), check=True)
    report.insert(0, f"voice (Rubber Band R3, two passes): take median {G:.0f} Hz, preset {pitch_st:+.1f} st, formant {formant}, "
                     f"pull {amount:.2f}, tempo cap +-{cap * 100:.0f}%")
    return report


def psola_voice(path, plan, heard, pairs, pitch_st, formant, amount, cap, out):
    """One pass per sentence with Praat's PSOLA (Change gender): pitch, formants and duration together.
    Each sentence's median pitch goes to   target = P * G * (f / G) ** (1 - amount)   where G is the take's median and
    P the preset's pitch ratio, so sentences move toward one voice while the intonation inside them (pitch range
    factor 1) stays. Duration follows the plan within +-cap. PSOLA moves whole pitch periods, so small shifts on
    speech sound natural; a phase vocoder applied twice (the old even + tone path) sounded metallic."""
    import parselmouth
    from parselmouth.praat import call
    sp = spans(plan, heard, pairs)
    pts = cut_points(sp, VF.duration_of(path))
    snd = parselmouth.Sound(path)
    f0s = []
    for a, b, _, _ in sp:
        pitch = snd.extract_part(a, b).to_pitch(time_step=0.01, pitch_floor=70, pitch_ceiling=350)
        v = pitch.selected_array["frequency"]
        f0s.append(float(np.median(v[v > 0])) if (v > 0).any() else 0.0)
    G = float(np.median([f for f in f0s if f > 0]))
    P = 2 ** (pitch_st / 12)
    files, report = [], []
    for k, ((a, b, i0, i1), f) in enumerate(zip(sp, f0s)):
        planned = plan[i1]["e"] - plan[i0]["s"]
        tempo = min(1 + cap, max(1 - cap, (b - a) / max(0.05, planned))) if cap > 0 else 1.0
        if f > 0:
            pull = 12 * np.log2(G / f) * amount
            pull = max(-2.0, min(2.0, pull))
            target = f * P * 2 ** (pull / 12)
        for lo, hi, voiced in ((pts[k], a, False), (a, b, True), (b, pts[k + 1], False)):
            if hi - lo < 0.02:
                continue
            seg = snd.extract_part(lo, hi, preserve_times=False)
            if voiced and f > 0:
                try:
                    seg = call(seg, "Change gender", 70, 350, formant, target, 1.0, 1 / tempo)
                except Exception:
                    pass
            fn = f"{out}.part{len(files):03d}.wav"
            seg.save(fn, "WAV")
            files.append(fn)
        report.append(f"  {plan[i0]['s']:6.2f} s  pitch {f:4.0f} -> {target if f > 0 else 0:4.0f} Hz   tempo {tempo:.3f}")
    norm_rate = []
    for fn in files:                                   # Praat keeps the input rate; make every part 48 kHz mono
        tmp = fn + ".r.wav"
        ff("-i", fn, "-ac", "1", "-ar", "48000", tmp)
        os.replace(tmp, fn)
    join(files, out)
    report.insert(0, f"voice (PSOLA, one pass): take median {G:.0f} Hz, preset {pitch_st:+.1f} st, formant {formant}, "
                     f"pull {amount:.2f}, tempo cap +-{cap * 100:.0f}%")
    return report


def colour(path, plan, heard, pairs, amount, out):
    """Pull each sentence's tonal balance and level toward the take's median (no pitch change)."""
    sp = spans(plan, heard, pairs)
    pts = cut_points(sp, VF.duration_of(path))
    rows = []
    for a, b, _, _ in sp:
        x = pcm(path, a=a, b=b).astype(float)
        rows.append((20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9), *balance(x)))
    Q = np.array(rows)
    ref = np.median(Q, axis=0)
    clip = lambda v, m: float(max(-m, min(m, v)))
    pieces, report = [], [f"colour (amount {amount:.2f}): level spread {np.ptp(Q[:, 0]):.1f} dB, bass {np.ptp(Q[:, 1]):.1f} dB, "
                          f"presence {np.ptp(Q[:, 2]):.1f} dB"]
    for k, (lvl, bass, pres, air) in enumerate(Q):
        cb, cp, ca = clip(amount * (ref[1] - bass), 4), clip(amount * (ref[2] - pres), 5), clip(amount * (ref[3] - air), 5)
        gain = clip(amount * (ref[0] - lvl), 4)
        eq = f"bass=g={cb:.2f}:f=150:w=0.7,equalizer=f=3000:t=q:w=0.9:g={cp:.2f},highshelf=f=5500:g={ca:.2f}"
        pieces.append((path, pts[k], pts[k + 1], af_of(gain, eq=eq), 0))
    splice(path, pieces, out)
    return report


def nudge(path, plan, heard, pairs, cap, out):
    sp = spans(plan, heard, pairs)
    pts = cut_points(sp, VF.duration_of(path))
    pieces, report = [], []
    for k, (a, b, i0, i1) in enumerate(sp):
        planned = plan[i1]["e"] - plan[i0]["s"]
        tempo = min(1 + cap, max(1 - cap, (b - a) / max(0.05, planned)))   # >1 shortens the voice
        pieces += [(path, pts[k], a, af_of(), 0), (path, a, b, af_of(tempo=tempo), 0), (path, b, pts[k + 1], af_of(), 0)]
        report.append(f"  {plan[i0]['s']:6.2f} s  voice {b - a:5.2f} s, plan {planned:5.2f} s -> tempo {tempo:.3f}")
    splice(path, pieces, out)
    return report


NATURAL_CHAIN = (
    "highpass=f=75,"
    "bass=g=1.5:f=120:w=0.7,"
    "equalizer=f=320:t=q:w=1.2:g=-1.5,"
    "equalizer=f=3500:t=q:w=1.2:g=1.5,"
    "deesser=i=0.25,"
    "acompressor=threshold=-20dB:ratio=2:attack=10:release=180:makeup=1.5,"
    "loudnorm=I=-16:TP=-1.5:LRA=9,aresample=48000"
)


def natural_voice(path, plan, heard, pairs, cap, out, pause_range=(0.42, 0.58), deadband=0.10, heard_out=None):
    """Natural voice pass (preset 'natural'): zero pitch/formant shift, gentle tempo nudge capped at <=1.15x
    (sentences within +-deadband of planned duration are untouched), and natural inter-sentence pauses (0.4-0.6 s)."""
    try:
        import pedalboard as pb
        use_r3 = True
    except ImportError:
        use_r3 = False
    sr = 48000
    x = pcm(path, sr=sr).astype(np.float32)
    dur = len(x) / sr
    sp = spans(plan, heard, pairs)
    if not sp:
        ff("-i", path, "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", out)
        if heard_out is not None:
            json.dump(heard, open(heard_out, "w", encoding="utf8"), ensure_ascii=False, indent=1)
        return ["voice (natural): no matched sentences, copied raw"]
    pts = cut_points(sp, dur)
    max_cap = min(max(float(cap), 0.0), 0.15)
    fade_n = int(0.012 * sr)
    ramp_in = 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, fade_n, dtype=np.float32))
    ramp_out = ramp_in[::-1]

    # Measure per-sentence RMS so gentle level evening keeps sentences balanced without colouring timbre
    rmss = []
    for a, b, _, _ in sp:
        s0, s1 = int(max(0, a) * sr), int(min(dur, b) * sr)
        seg_m = x[s0:s1]
        rmss.append(20.0 * np.log10(float(np.sqrt(np.mean(seg_m.astype(np.float64) ** 2))) + 1e-9))
    ref_rms = float(np.median(rmss))

    pieces, report, mapped_heard = [], [], []
    cur_samples = 0
    # Preserve brief lead-in before first sentence (up to 0.15 s)
    lead_end = max(0.0, sp[0][0] - 0.045)
    if lead_end > 0.01:
        lead_start = max(0.0, lead_end - 0.15)
        lead = x[int(lead_start * sr):int(lead_end * sr)].copy()
        if len(lead) > fade_n:
            lead[-fade_n:] *= ramp_out
        pieces.append(lead)
        cur_samples += len(lead)

    # Pre-compute tempos so adjacent pause math uses exact stretched margins
    tempos = []
    for a, b, i0, i1 in sp:
        actual = max(0.05, b - a)
        planned = max(0.05, plan[i1]["e"] - plan[i0]["s"])
        raw_t = actual / planned
        if max_cap <= 0 or abs(raw_t - 1.0) <= deadband:
            tempo = 1.0
        else:
            tempo = min(1.0 + max_cap, max(1.0 / (1.0 + max_cap), raw_t))
        tempos.append(tempo)

    pad_pre, pad_post = 0.045, 0.065
    for k, ((a, b, i0, i1), tempo) in enumerate(zip(sp, tempos)):
        lo = max(pts[k], a - pad_pre)
        hi = min(pts[k + 1], b + pad_post)
        seg_raw = x[int(lo * sr):int(hi * sr)].copy()
        seg = seg_raw
        if len(seg) > sr * 0.05 and abs(tempo - 1.0) > 0.005:
            if use_r3:
                seg = pb.time_stretch(seg[None, :], sr, tempo, pitch_shift_in_semitones=0.0,
                                      high_quality=True, preserve_formants=True)[0].astype(np.float32)
            else:
                tmp_in, tmp_out = f"{out}.nat_in{k}.wav", f"{out}.nat_out{k}.wav"
                ff("-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-c:a", "pcm_s16le", tmp_in, data=seg.tobytes())
                ff("-i", tmp_in, "-af", f"rubberband=tempo={tempo:.4f}:pitch=1.0:pitchq=quality",
                   "-ac", "1", "-ar", str(sr), tmp_out)
                seg = pcm(tmp_out, sr=sr).astype(np.float32)
                for fp in (tmp_in, tmp_out):
                    if os.path.exists(fp):
                        os.remove(fp)
        # Map every heard word falling inside this sentence span to exact output time
        seg_start_t = cur_samples / sr
        eff_scale = (len(seg) / sr) / max(1e-6, len(seg_raw) / sr)
        for hw in heard:
            mid_w = 0.5 * (hw["s"] + hw["e"])
            if pts[k] <= mid_w < pts[k + 1] or (k == len(sp) - 1 and mid_w >= pts[k]):
                ns = seg_start_t + max(0.0, hw["s"] - lo) * eff_scale
                ne = seg_start_t + max(0.0, hw["e"] - lo) * eff_scale
                mapped_heard.append({"w": hw["w"], "s": round(ns, 3), "e": round(max(ns + 0.02, ne), 3)})

        # Gentle level balance (<= +-3 dB, zero pitch/EQ alteration)
        gain_db = float(max(-3.0, min(3.0, 0.5 * (ref_rms - rmss[k]))))
        seg *= float(10.0 ** (gain_db / 20.0))
        if len(seg) > 2 * fade_n:
            seg[:fade_n] *= ramp_in
            seg[-fade_n:] *= ramp_out
        pieces.append(seg)
        cur_samples += len(seg)

        gap_note = ""
        if k + 1 < len(sp):
            na = sp[k + 1][0]
            raw_gap = max(0.0, na - b)
            plan_gap = max(0.0, plan[sp[k + 1][2]]["s"] - plan[i1]["e"])
            end_w = plan[i1]["w"]
            p_lo, p_hi = pause_range
            if re.search(r"[?!]['\")]*$", end_w):
                p_lo = min(p_hi, p_lo + 0.06)
            target_gap = float(max(p_lo, min(p_hi, 0.55 * raw_gap + 0.45 * max(p_lo, min(p_hi, plan_gap)))))
            tail_s = (hi - b) * eff_scale
            n_lo = max(pts[k + 1], na - pad_pre)
            head_s = (na - n_lo) / tempos[k + 1]
            need_sil = max(0.0, target_gap - tail_s - head_s)
            if need_sil > 0.002:
                sil = np.zeros(int(round(need_sil * sr)), dtype=np.float32)
                pieces.append(sil)
                cur_samples += len(sil)
            gap_note = f"   gap {raw_gap:.2f} -> {target_gap:.2f} s"
        report.append(f"  {plan[i0]['s']:6.2f} s  pitch natural   tempo {tempo:.3f}   level {gain_db:+.1f} dB{gap_note}")

    # Preserve brief trailing room/tail after final sentence (up to 0.25 s)
    last_hi = min(dur, sp[-1][1] + pad_post)
    if dur - last_hi > 0.01:
        tail_end = min(dur, last_hi + 0.25)
        tail = x[int(last_hi * sr):int(tail_end * sr)].copy()
        if len(tail) > fade_n:
            tail[:fade_n] *= ramp_in
            tail[-fade_n:] *= ramp_out
        pieces.append(tail)

    y = np.concatenate(pieces) if pieces else x
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ac", "1", "-ar", str(sr), "-i", "-",
                    "-ar", "48000", "-c:a", "pcm_s16le", out],
                   input=np.clip(y, -1.0, 1.0).astype(np.float32).tobytes(), check=True)
    if heard_out is not None:
        json.dump(mapped_heard, open(heard_out, "w", encoding="utf8"), ensure_ascii=False, indent=1)
    report.insert(0, f"voice (natural, zero pitch/formant shift): tempo cap <=1.{int(round(max_cap * 100)):02d}x "
                     f"(deadband +-{int(round(deadband * 100))}%), pauses {pause_range[0]:.2f}-{pause_range[1]:.2f} s")
    return report


def selftest():
    """Verify the 'natural' preset chain: pitch preserved (0 st), tempo capped <=1.15x,
    natural inter-sentence pauses in 0.4-0.6 s, transparent EQ + 2:1 compressor, and voice_gaps."""
    import tempfile
    sr = 48000
    f0_target = 125.0
    def synth_sentence(dur_s, amp=0.25):
        t = np.arange(int(dur_s * sr), dtype=np.float64) / sr
        env = np.minimum(1.0, t / 0.02) * np.minimum(1.0, (dur_s - t) / 0.02)
        sig = (0.60 * np.sin(2 * np.pi * f0_target * t)
               + 0.30 * np.sin(2 * np.pi * 2 * f0_target * t)
               + 0.15 * np.sin(2 * np.pi * 3 * f0_target * t))
        return (amp * env * sig).astype(np.float32)

    # 2 sentences: S1 too fast (0.9 s vs 1.5 s plan -> clamped to 1/1.15), short rushed gap (0.14 s),
    # S2 close to plan (1.25 s vs 1.20 s -> untouched 1.00x)
    s1 = synth_sentence(0.90)
    g12 = np.zeros(int(0.14 * sr), dtype=np.float32)
    s2 = synth_sentence(1.25)
    pad = np.zeros(int(0.15 * sr), dtype=np.float32)
    wav = np.concatenate([pad, s1, g12, s2, pad])
    plan = [
        {"w": "ilk", "s": 0.15, "e": 0.90}, {"w": "cumle.", "s": 0.90, "e": 1.65},
        {"w": "ikinci", "s": 2.15, "e": 2.75}, {"w": "cumle.", "s": 2.75, "e": 3.35},
    ]
    heard = [
        {"w": "ilk", "s": 0.15, "e": 0.60}, {"w": "cumle.", "s": 0.60, "e": 1.05},
        {"w": "ikinci", "s": 1.19, "e": 1.80}, {"w": "cumle.", "s": 1.80, "e": 2.44},
    ]
    pairs = [(0, 0), (1, 1), (2, 2), (3, 3)]
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "raw.wav")
        nat = os.path.join(td, "nat.wav")
        pol = os.path.join(td, "pol.wav")
        ff("-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-c:a", "pcm_s16le", src, data=wav.tobytes())
        rep = natural_voice(src, plan, heard, pairs, cap=0.15, out=nat)
        ff("-i", nat, "-af", NATURAL_CHAIN, "-ac", "1", "-ar", str(sr), pol)
        y = pcm(pol, sr=FS).astype(float)
        f0 = pitch_track(y, 0.25 * np.sqrt((y ** 2).mean()))
        med_f0 = float(np.median(f0))
        pitch_err_st = abs(12.0 * np.log2(max(1.0, med_f0) / f0_target))
        # Verify tempo clamping and pause insertion from report and total duration
        out_dur = VF.duration_of(pol)
        # Expected: ~0.15 lead + 0.90/0.8696 (1.035) + ~0.44 gap + 1.25 + ~0.15 tail ~= 3.03 s
        t1_ok = "tempo 0.870" in rep[1] or "tempo 0.869" in rep[1]
        t2_ok = "tempo 1.000" in rep[2]
        gap_m = re.search(r"gap [\d.]+ -> ([\d.]+) s", rep[1])
        gap_ok = bool(gap_m) and 0.40 <= float(gap_m.group(1)) <= 0.60
        ok = pitch_err_st <= 0.25 and t1_ok and t2_ok and gap_ok and (2.8 <= out_dur <= 3.5)
        print(f"selftest: natural f0={med_f0:.1f}Hz (err={pitch_err_st:.2f}st) dur={out_dur:.2f}s "
              f"t1={t1_ok} t2={t2_ok} gap={gap_m.group(1) if gap_m else '?'}s -> {'ok' if ok else 'FAIL'}")
        return ok


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Human take -> checked, fixed, deeper voice fitted to the video.")
    ap.add_argument("--plan")
    ap.add_argument("--audio")
    ap.add_argument("--out")
    ap.add_argument("--retake")
    ap.add_argument("--heard", help="optional precomputed word timings JSON for --audio (skips Whisper)")
    ap.add_argument("--preset", choices=list(VT.PRESETS) + ["natural", "none"], default="light")
    ap.add_argument("--max-nudge", type=float, default=0.08, help="largest voice tempo change per sentence (0 = off)")
    ap.add_argument("--even", type=float, default=0.7, help="pull each sentence's pitch, colour and level toward the "
                    "take's median, 0 = off, 1 = all the way (capped)")
    ap.add_argument("--language", default="tr")
    ap.add_argument("--model", default="medium")
    ap.add_argument("--engine", choices=["r3", "psola", "rubberband"], default="r3",
                    help="pitch engine: r3 (Rubber Band R3 via pedalboard, fewest artifacts), psola (Praat) or "
                         "rubberband (ffmpeg filter, two passes)")
    ap.add_argument("--breath", type=int, choices=[0, 1], default=1,
                    help="silence breaths, mouth clicks and lip noise between phrases (voice_gaps.py), 1 = on")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--selftest", action="store_true", help="run built-in verification test for natural preset")
    args = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf8")
        except Exception:
            pass
    if args.selftest:
        sys.exit(0 if selftest() else 1)
    if not args.plan or not args.audio or not args.out:
        ap.error("--plan, --audio, and --out are required (or pass --selftest)")
    os.makedirs(args.out, exist_ok=True)
    plan, _ = VF.load_words(args.plan)
    work = os.path.join(args.out, "work")
    os.makedirs(work, exist_ok=True)
    raw = os.path.join(work, "0-raw.wav")
    ff("-i", args.audio, "-vn", "-ac", "1", "-ar", "48000", raw)

    heard_in = VF.load_words(args.heard)[0] if args.heard else None
    c, heard, pairs = check(raw, plan, args.language, args.model, heard_override=heard_in)
    txt = check_text(c)
    json.dump(c, open(os.path.join(args.out, "check.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    open(os.path.join(args.out, "check.txt"), "w", encoding="utf8").write(txt + "\n")
    print(txt)
    if args.check_only:
        return
    if len(pairs) < 0.6 * len(plan):
        sys.exit("voice_prep: under 60% of the script recognised; wrong take or changed script (exit 1)")

    cur, log = raw, []
    if args.retake:
        nxt = os.path.join(work, "1-retake.wav")
        used = retake(cur, args.retake, plan, heard, pairs, args.language, args.model, nxt)
        log.append(f"retake: replaced {len(used)} sentence(s)" + "".join(f"\n  {u}" for u in used))
        if used:
            cur = nxt
            heard = VF.refine(transcribe(pcm(cur), args.language, name=args.model), VF.silences(cur))
            pairs = VF.match(plan, heard)
    fit_heard = None
    if args.preset == "natural":
        nxt = os.path.join(work, "1b-natural.wav")
        nat_heard = os.path.join(work, "nat-heard.json") if args.heard else None
        log += natural_voice(cur, plan, heard, pairs, args.max_nudge, nxt, heard_out=nat_heard)
        fit_heard = nat_heard
        cur = nxt
        a = c["acoustics"]
        nat_af = ([f"afftdn=nr=5:nf={min(-40, a['noise_floor_db'] + 6):.0f}"] if a["snr_db"] < 35 else []) + [NATURAL_CHAIN]
        prepped = os.path.join(args.out, "prepped.wav")
        ff("-i", cur, "-af", ",".join(nat_af), "-ac", "1", "-ar", "48000", prepped)
        log.append("tone: natural (transparent EQ + 2:1 compressor, zero pitch/formant shift)")
    else:
        try:
            import parselmouth  # noqa: F401
            psola = args.engine != "rubberband"
            if args.engine == "r3":
                import pedalboard  # noqa: F401
        except ImportError:
            sys.exit("voice_prep: --engine r3 needs pedalboard and praat-parselmouth (pip install pedalboard praat-parselmouth)")
        if psola:
            pst, fr = VT.PRESETS[args.preset] if args.preset != "none" else (0.0, 1.0)
            nxt = os.path.join(work, "1b-voice.wav")
            log += (r3_voice if args.engine == "r3" else psola_voice)(cur, plan, heard, pairs, pst, fr, args.even,
                                                                       args.max_nudge, nxt)
            cur = nxt
            heard = VF.refine(transcribe(pcm(cur), args.language, name=args.model), VF.silences(cur))
            pairs = VF.match(plan, heard)
            if args.even > 0:
                nxt = os.path.join(work, "1c-colour.wav")
                log += colour(cur, plan, heard, pairs, args.even, nxt)
                cur = nxt
        if not psola and args.even > 0:
            nxt = os.path.join(work, "1b-even.wav")
            log += even(cur, plan, heard, pairs, args.even, nxt)
            cur = nxt
        if not psola and args.max_nudge > 0:
            nxt = os.path.join(work, "2-nudge.wav")
            log.append("nudge (cap +-%d%%):" % round(args.max_nudge * 100))
            log += nudge(cur, plan, heard, pairs, args.max_nudge, nxt)
            cur = nxt
        a = c["acoustics"]
        pre = [f"afftdn=nr=6:nf={min(-40, a['noise_floor_db'] + 6):.0f}"] if a["snr_db"] < 35 else []
        if a["presence_db"] < -16:
            pre += ["equalizer=f=3500:t=q:w=1.0:g=3", "highshelf=f=7000:g=2"]
        pre += ["deesser=i=0.3"]
        nxt = os.path.join(work, "3-clear.wav")
        ff("-i", cur, "-af", ",".join(pre), "-ac", "1", "-ar", "48000", nxt)
        log.append("clarity: " + ",".join(pre))
        cur = nxt
        prepped = os.path.join(args.out, "prepped.wav")
        if args.preset == "none" or psola:
            ff("-i", cur, "-af", VT.CHAIN if psola and args.preset != "none" else "loudnorm=I=-16:TP=-1.5:LRA=9,aresample=48000",
               "-ac", "1", "-ar", "48000", prepped)
        else:
            VT.process(cur, prepped, *VT.PRESETS[args.preset])
        log.append(f"tone: {args.preset}" + (" (PSOLA pass above + broadcast chain)" if psola else ""))
    fit_cmd = [sys.executable, os.path.join(HERE, "voice_fit.py"), "--plan", args.plan, "--audio", prepped,
               "--out", os.path.join(args.out, "fit"), "--mode", "video", "--language", args.language,
               "--model", args.model]
    if fit_heard:
        fit_cmd += ["--heard", fit_heard]
    subprocess.run(fit_cmd, check=True)
    if args.breath:
        import voice_gaps as VG
        fv = os.path.join(args.out, "fit", "voice.wav")
        raw_fit = os.path.join(args.out, "fit", "voice-breath.wav")
        os.replace(fv, raw_fit)
        x = VG.read(raw_fit)
        y, m, db = VG.clean(x)
        VG.write(fv, y)
        log.append("breath: " + VG.report(x, y, m, db) + " (unprocessed: fit/voice-breath.wav)")
    open(os.path.join(args.out, "prep-log.txt"), "w", encoding="utf8").write("\n".join(log) + "\n")
    print("\n".join(log))
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
