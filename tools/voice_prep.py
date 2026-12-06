#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["numpy", "faster-whisper"]
# needs = ["ffmpeg on PATH with the rubberband filter", "voice_fit.py, voice_tone.py, word_timings.py beside this file"]
# ///
"""
voice_prep.py - one command from a human take to a voice that sits on the video.

  check    measure the raw take: loudness, noise floor, clipping, pitch and its range, speaking rate, pauses,
           tonal balance, and pronunciation flags (words that are heard as a different word, see below)
  retake   optional: splice re-read sentences from a second file over the same sentences in the take
  nudge    stretch each sentence of the voice toward its planned length, capped (default +-8%), pauses kept
  polish   clarity EQ when the take is dull, de-esser, then a deeper tone (voice_tone presets)
  fit      voice_fit.py --mode video: time map so the picture and captions follow the voice

Pronunciation flags. The take is transcribed twice per sentence: once free, once with the script sentence as a
prompt. A planned word is flagged
  "heard as"  when the free pass confidently hears another word (p >= 0.7) - a listener will likely hear it too
  "unclear"   when the free pass hears another word and even the prompted pass gives the right word p < 0.5
Spelling variants of the same sound are not flagged (Turkish soft g: "ağ" heard as "a"). The fix for a flag is a
re-read of that sentence (--retake); nothing here invents words in the speaker's voice.

usage
  python3 tools/voice_prep.py --plan audio/words.json --audio take.wav --out audio/prep [--preset medium]
         [--retake retake.wav] [--max-nudge 0.08] [--language tr] [--check-only]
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
    return [{"w": w.word.strip(), "s": w.start, "e": w.end, "p": w.probability} for s in segs for w in s.words]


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
def acoustics(path):
    x = pcm(path).astype(float)
    n = int(0.03 * FS)
    fr = x[:len(x) // n * n].reshape(-1, n)
    rms = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-9)
    floor, speech = np.percentile(rms, 10), np.percentile(rms, 90)
    f0, N = [], int(0.04 * FS)
    gate = 10 ** (np.percentile(rms, 60) / 20)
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
    f0 = np.array(f0) if f0 else np.array([0.0])
    semis = 12 * np.log2(np.maximum(f0, 1) / max(1, np.median(f0)))
    S, fq = np.abs(np.fft.rfft(x)) ** 2, np.fft.rfftfreq(len(x), 1 / FS)
    band = lambda a, b: 10 * np.log10(S[(fq >= a) & (fq < b)].sum() + 1e-12)
    ref = band(300, 1000)
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128", "-f", "null", "-"],
                                                              capture_output=True, text=True, encoding="utf8", errors="replace").stderr)
    return {"lufs": float(lufs[-1]) if lufs else None, "noise_floor_db": round(floor, 1), "snr_db": round(speech - floor, 1),
            "clipped": int((np.abs(x) > 0.99).sum()), "f0_median": round(float(np.median(f0))),
            "f0_p10_p90": [round(float(v)) for v in np.percentile(f0, [10, 90])],
            "pitch_range_st": round(float(np.percentile(semis, 90) - np.percentile(semis, 10)), 1),
            "bass_db": round(band(80, 300) - ref, 1), "presence_db": round(band(2000, 4000) - ref, 1),
            "air_db": round(band(4000, 8000) - ref, 1)}


def check(path, plan, language, name):
    ac = acoustics(path)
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
def splice(path, pieces, out):
    """pieces: [(src, a, b, gain_db, tempo)] joined with 10 ms crossfades."""
    tmp, k = [], 0
    for src, a, b, gain, tempo in pieces:
        if b - a < 0.02:
            continue
        seg = f"{out}.part{k:03d}.wav"
        af = f"volume={gain:.2f}dB" + (f",rubberband=tempo={tempo:.4f}:pitchq=quality:transients=smooth" if abs(tempo - 1) > 1e-3 else "")
        ff("-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", src, "-af", af, "-ac", "1", "-ar", "48000", seg)
        tmp.append(seg)
        k += 1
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
            pieces += [(path, lo, a - 0.03, 0, 1), (rpath, max(0, ra - 0.03), rb + 0.06, gain, 1), (path, b + 0.06, hi, 0, 1)]
            used.append(" ".join(plan[i]["w"] for i in range(i0, i1 + 1)))
        else:
            pieces.append((path, lo, hi, 0, 1))
    if used:
        splice(path, pieces, out)
    return used


def nudge(path, plan, heard, pairs, cap, out):
    sp = spans(plan, heard, pairs)
    pts = cut_points(sp, VF.duration_of(path))
    pieces, report = [], []
    for k, (a, b, i0, i1) in enumerate(sp):
        planned = plan[i1]["e"] - plan[i0]["s"]
        tempo = min(1 + cap, max(1 - cap, (b - a) / max(0.05, planned)))   # >1 shortens the voice
        pieces += [(path, pts[k], a, 0, 1), (path, a, b, 0, tempo), (path, b, pts[k + 1], 0, 1)]
        report.append(f"  {plan[i0]['s']:6.2f} s  voice {b - a:5.2f} s, plan {planned:5.2f} s -> tempo {tempo:.3f}")
    splice(path, pieces, out)
    return report


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Human take -> checked, fixed, deeper voice fitted to the video.")
    ap.add_argument("--plan", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--retake")
    ap.add_argument("--preset", choices=list(VT.PRESETS) + ["none"], default="light")
    ap.add_argument("--max-nudge", type=float, default=0.08, help="largest voice tempo change per sentence (0 = off)")
    ap.add_argument("--language", default="tr")
    ap.add_argument("--model", default="medium")
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf8")
        except Exception:
            pass
    os.makedirs(args.out, exist_ok=True)
    plan, _ = VF.load_words(args.plan)
    work = os.path.join(args.out, "work")
    os.makedirs(work, exist_ok=True)
    raw = os.path.join(work, "0-raw.wav")
    ff("-i", args.audio, "-vn", "-ac", "1", "-ar", "48000", raw)

    c, heard, pairs = check(raw, plan, args.language, args.model)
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
    if args.max_nudge > 0:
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
    if args.preset == "none":
        ff("-i", cur, "-af", "loudnorm=I=-16:TP=-1.5:LRA=9,aresample=48000", prepped)
    else:
        VT.process(cur, prepped, *VT.PRESETS[args.preset])
    log.append(f"tone: {args.preset}")
    subprocess.run([sys.executable, os.path.join(HERE, "voice_fit.py"), "--plan", args.plan, "--audio", prepped,
                    "--out", os.path.join(args.out, "fit"), "--mode", "video", "--language", args.language,
                    "--model", args.model], check=True)
    open(os.path.join(args.out, "prep-log.txt"), "w", encoding="utf8").write("\n".join(log) + "\n")
    print("\n".join(log))
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
