#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# [tool.framekiln]
# optional = ["faster-whisper>=1.0  (word timestamps for --audio; otherwise pass --heard)"]
# needs = ["ffmpeg + ffprobe on PATH (rubberband filter for --mode audio)"]
# ///
"""
voice_fit.py - fit a human voice recording to a video whose timeline was planned before the recording.

The scenes were built on a planned word timing (words.json). A person reads the same script and never
hits those seconds. This tool lines the recording up with the plan, word by word, and writes:

  timemap.json   output time -> story time, for a renderer that draws frame t from scratch
                 (window.render(t)). Re-render with it and every cue, word-bound or hard-coded,
                 lands where its word is actually spoken; captions drawn from the planned words follow.
  voice.wav      the recording trimmed (or padded) so the first word starts where the plan has it.
  words.json     the script words with the times they are spoken in the output timeline.
  captions.srt   1-4 word chunks from those times.
  report         per-sentence drift and local speed, so a too-fast or too-slow reading is visible.

Two modes:
  --mode video   (default) keep the voice as recorded, bend the video clock. Needs a re-render.
  --mode audio   keep the rendered video, stretch each sentence of the voice to its planned span
                 (ffmpeg rubberband, pitch kept). For a finished silent MP4. Stretch beyond
                 about +-12% starts to sound unnatural; the report flags it.

usage
  python3 tools/voice_fit.py --plan voice/words.json --audio take.wav --text script.txt \\
      --out audio/ [--mode video|audio] [--language tr] [--model medium] [--heard heard.json]
      [--dur 44.0] [--rate 120]

  --plan   planned words: {"words":[{"word","start","end"}]} or [{"w","s","e"}]
  --heard  recognised words of the recording ([{"w","s","e"}], from tools/word_timings.py); made from
           --audio with faster-whisper when missing
  --dur    planned video length in story seconds (default: words.json "duration", else last word end)

Exit codes: 0 ok, 1 fit failed (too few words matched), 2 usage error.
"""
import argparse
import difflib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TR_LOWER = str.maketrans({"I": "ı", "İ": "i"})


def norm(word):
    """Comparable form of a word: lower case (Turkish dotted/dotless i aware), letters and digits only."""
    return re.sub(r"[^\w]", "", word.translate(TR_LOWER).lower())


def load_words(path):
    data = json.load(open(path, encoding="utf-8"))
    duration = data.get("duration") if isinstance(data, dict) else None
    items = data["words"] if isinstance(data, dict) else data
    out = []
    for x in items:
        w = x.get("word", x.get("w"))
        s = x.get("start", x.get("s"))
        e = x.get("end", x.get("e"))
        if w is not None and s is not None:
            out.append({"w": str(w), "s": float(s), "e": float(e if e is not None else s)})
    return out, duration


TR_ONES = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
TR_TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]


def tr_number(n):
    """Turkish words for 0 <= n < 10**9: 2010 -> ['iki', 'bin', 'on']."""
    if n == 0:
        return ["sıfır"]
    out = []
    for value, name in ((10 ** 6, "milyon"), (1000, "bin")):
        q, n = divmod(n, value)
        if q:
            out += ([] if (q == 1 and name == "bin") else tr_number(q)) + [name]
    h, n = divmod(n, 100)
    if h:
        out += ([] if h == 1 else [TR_ONES[h]]) + ["yüz"]
    t, o = divmod(n, 10)
    out += [w for w in (TR_TENS[t], TR_ONES[o]) if w]
    return out


def spell_numbers(words, language="tr"):
    """Speech recognisers write numbers as digits ("10 .000", "2010"); a script spells them out. Split each
    numeric token into its spoken words, sharing the token's time span, so they can be matched. Turkish only."""
    if language not in (None, "tr"):
        return words
    merged = []
    for w in words:                                   # "10" + ".000" -> "10.000"
        if merged and re.fullmatch(r"[.,]\d{3}[.,!?]?", w["w"].strip()) and re.search(r"\d$", merged[-1]["w"].strip()):
            merged[-1] = {**merged[-1], "w": merged[-1]["w"].strip() + w["w"].strip(), "e": w["e"]}
        else:
            merged.append(dict(w))
    out = []
    for w in merged:
        m = re.fullmatch(r"(\d{1,3}(?:[.,]\d{3})+|\d+)(['’]?\w*)([.,!?]?)", w["w"].strip())
        if not m:
            out.append(w)
            continue
        parts = tr_number(int(re.sub(r"[.,]", "", m.group(1))))
        parts[-1] += m.group(3)
        step = (w["e"] - w["s"]) / len(parts)
        out += [{**w, "w": t, "s": w["s"] + k * step, "e": w["s"] + (k + 1) * step} for k, t in enumerate(parts)]
    return out


def match(plan, heard):
    """Pairs (plan index, heard index) of the same word, in order (ASR may drop, merge or misspell words)."""
    a, b = [norm(x["w"]) for x in plan], [norm(x["w"]) for x in heard]
    pairs = []
    for blk in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_matching_blocks():
        pairs += [(blk.a + k, blk.b + k) for k in range(blk.size)]
    # near misses inside unmatched gaps of equal length (a misspelled name): pair them too
    full, prev = [], (-1, -1)
    for pa, pb in pairs + [(len(a), len(b))]:
        ga, gb = pa - prev[0] - 1, pb - prev[1] - 1
        if ga == gb and ga > 0:
            for k in range(ga):
                i, j = prev[0] + 1 + k, prev[1] + 1 + k
                if difflib.SequenceMatcher(a=a[i], b=b[j]).ratio() >= 0.5:
                    full.append((i, j))
        if pa < len(a):
            full.append((pa, pb))
        prev = (pa, pb)
    return full


def silences(path, noise_db=-35, min_dur=0.12):
    """Pauses in the recording [(start, end)], from ffmpeg silencedetect."""
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", f"silencedetect=n={noise_db}dB:d={min_dur}",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    return list(zip(st, en))


def refine(heard, pauses):
    """Whisper often lets a word swallow the pause before it (start too early, word too long).
    Move such a start to the end of the pause, and the previous word's end to its start."""
    out = [dict(x) for x in heard]
    for k, w in enumerate(out):
        for a, b in pauses:
            if a <= w["s"] + 0.10 and w["s"] < b < w["e"] - 0.05:      # the pause covers the word's first part
                w["s"] = round(b, 3)
                if k and out[k - 1]["e"] > a:
                    out[k - 1]["e"] = round(a, 3)
    return out


def anchors_from(plan, heard, pairs, min_gap=0.12):
    """Monotone anchor list [(heard_time, plan_time)] from matched word starts."""
    pts = sorted((heard[j]["s"], plan[i]["s"]) for i, j in pairs)
    out = []
    for h, p in pts:
        if out and (h - out[-1][0] < min_gap or p - out[-1][1] < min_gap):
            continue
        if out and (h <= out[-1][0] or p <= out[-1][1]):
            continue
        out.append((h, p))
    return out


def pchip(xs, ys):
    """Monotone cubic interpolation (Fritsch-Carlson): smooth speed changes, exact at the anchors."""
    n = len(xs)
    d = [(ys[k + 1] - ys[k]) / (xs[k + 1] - xs[k]) for k in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for k in range(1, n - 1):
        if d[k - 1] * d[k] <= 0:
            m[k] = 0.0
        else:
            w1 = 2 * (xs[k + 1] - xs[k]) + (xs[k] - xs[k - 1])
            w2 = (xs[k + 1] - xs[k]) + 2 * (xs[k] - xs[k - 1])
            m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])

    def f(x):
        if x <= xs[0]:
            return ys[0] + (x - xs[0]) * m[0]
        if x >= xs[-1]:
            return ys[-1] + (x - xs[-1]) * m[-1]
        lo, hi = 0, n - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if xs[mid] <= x:
                lo = mid
            else:
                hi = mid
        h = xs[hi] - xs[lo]
        t = (x - xs[lo]) / h
        h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
        h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
        return h00 * ys[lo] + h10 * h * m[lo] + h01 * ys[hi] + h11 * h * m[hi]
    return f


def sentences(plan):
    """Index ranges of sentences in the planned words (split after . ! ? ...)."""
    out, start = [], 0
    for i, x in enumerate(plan):
        if re.search(r"[.!?…]['\")]*$", x["w"]) or i == len(plan) - 1:
            out.append((start, i))
            start = i + 1
    return out


def srt_time(t):
    t = max(0.0, t)
    h, rem = divmod(int(round(t * 1000)), 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def captions(words, max_words=4, max_chars=24):
    chunks, cur = [], []
    for k, w in enumerate(words):
        cur.append(w)
        text = " ".join(x["w"] for x in cur)
        end_sentence = bool(re.search(r"[.!?…]['\")]*$", w["w"]))
        comma = w["w"].endswith(",") and len(cur) >= 2
        nxt = words[k + 1]["w"] if k + 1 < len(words) else ""
        if end_sentence or comma or len(cur) >= max_words or len(text + " " + nxt) > max_chars:
            chunks.append(cur)
            cur = []
    if cur:
        if chunks and len(cur) == 1:
            chunks[-1] += cur           # never a lone last word
        else:
            chunks.append(cur)
    out = []
    for c in chunks:
        s, e = c[0]["s"], max(c[-1]["e"], c[0]["s"] + 0.6)
        out.append((s, e, " ".join(x["w"] for x in c)))
    for k in range(len(out) - 1):       # no overlap
        if out[k][1] > out[k + 1][0]:
            out[k] = (out[k][0], out[k + 1][0], out[k][2])
    return "\n".join(f"{k + 1}\n{srt_time(s)} --> {srt_time(e)}\n{t}\n" for k, (s, e, t) in enumerate(out))


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args], check=True)


def duration_of(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                capture_output=True, text=True, check=True).stdout.strip())


def main():
    ap = argparse.ArgumentParser(description="Fit a voice recording to a planned video timeline (see the module docstring).")
    ap.add_argument("--plan", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--text")
    ap.add_argument("--heard")
    ap.add_argument("--mode", choices=["video", "audio"], default="video")
    ap.add_argument("--language", default=None)
    ap.add_argument("--model", default="medium")
    ap.add_argument("--dur", type=float)
    ap.add_argument("--rate", type=int, default=120, help="timemap samples per second")
    ap.add_argument("--min-match", type=float, default=0.6, help="fail below this share of planned words matched")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    plan, plan_dur = load_words(args.plan)
    if not plan:
        sys.exit("voice_fit: no planned words")
    dur = args.dur or plan_dur or plan[-1]["e"] + 0.5

    heard_path = args.heard or os.path.join(args.out, "heard.json")
    if not args.heard:
        cmd = [sys.executable, os.path.join(HERE, "word_timings.py"), args.audio, "--out", heard_path,
               "--engine", "words", "--model", args.model]
        if args.language:
            cmd += ["--language", args.language]
        if args.text:
            cmd += ["--text", args.text]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    heard, _ = load_words(heard_path)
    heard = refine(spell_numbers(heard, args.language), silences(args.audio))

    pairs = match(plan, heard)
    share = len(pairs) / len(plan)
    print(f"matched {len(pairs)}/{len(plan)} planned words ({share:.0%})")
    if share < args.min_match:
        sys.exit(f"voice_fit: only {share:.0%} of the script was recognised; wrong take, wrong language or a changed script? (exit 1)")

    anchors = anchors_from(plan, heard, pairs)
    # Output timeline: shift the recording so the first matched word starts where the plan has it.
    offset = anchors[0][0] - anchors[0][1]            # recording seconds before output zero
    out_pts = [(h - offset, p) for h, p in anchors]
    last_word_out = max(heard[j]["e"] for _, j in pairs) - offset
    last_word_plan = plan[max(i for i, _ in pairs)]["e"]
    tail = dur - last_word_plan                         # after the last word the video runs at normal speed
    xs = [0.0] + [a for a, _ in out_pts] + [max(last_word_out, out_pts[-1][0] + 0.05)]
    ys = [0.0] + [p for _, p in out_pts] + [max(last_word_plan, out_pts[-1][1] + 0.05)]
    # first segment: keep the plan's lead-in unless the first word moved
    if xs[1] <= 0.0:
        xs, ys = xs[1:], ys[1:]
    f = pchip(xs, ys)
    out_dur = xs[-1] + tail

    def story(t):
        return ys[-1] + (t - xs[-1]) if t >= xs[-1] else max(0.0, f(t))

    samples = [round(story(k / args.rate), 4) for k in range(int(out_dur * args.rate) + 2)]
    for k in range(1, len(samples)):                   # guard: the clock never runs backwards
        samples[k] = max(samples[k], samples[k - 1])

    # Planned word times expressed on the output timeline (inverse of the map, by search).
    def out_time(p):
        lo, hi = 0, len(samples) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if samples[mid] < p:
                lo = mid
            else:
                hi = mid
        a, b = samples[lo], samples[hi]
        return (lo + (0 if b == a else (p - a) / (b - a))) / args.rate

    report, worst = [], 0.0
    for a, b in sentences(plan):
        ps, pe = plan[a]["s"], plan[b]["e"]
        os_, oe = out_time(ps), out_time(pe)
        speed = (pe - ps) / max(1e-6, oe - os_)        # story seconds per output second
        worst = max(worst, abs(speed - 1))
        text = " ".join(x["w"] for x in plan[a:b + 1])
        flag = "" if 0.88 <= speed <= 1.14 else ("  <- video runs fast here; read slower or accept" if speed > 1.14 else "  <- video runs slow here; read faster or accept")
        report.append(f"{ps:6.2f}-{pe:6.2f} plan  {os_:6.2f}-{oe:6.2f} voice  speed {speed:4.2f}{flag}  | {text[:60]}")

    if args.mode == "video":
        words = [{"w": x["w"], "s": round(out_time(x["s"]), 3), "e": round(out_time(x["e"]), 3)} for x in plan]
        # voice.wav: recording shifted by offset (trim the lead or pad silence)
        voice = os.path.join(args.out, "voice.wav")
        if offset >= 0:
            ffmpeg("-ss", f"{offset:.3f}", "-i", args.audio, "-t", f"{out_dur:.3f}", "-af", "apad", "-ar", "48000", "-ac", "1", voice)
        else:
            ms = int(round(-offset * 1000))
            ffmpeg("-i", args.audio, "-af", f"adelay={ms}|{ms},apad", "-t", f"{out_dur:.3f}", "-ar", "48000", "-ac", "1", voice)
        json.dump({"rate": args.rate, "dur": round(out_dur, 3), "story_dur": dur, "story": samples},
                  open(os.path.join(args.out, "timemap.json"), "w"), separators=(",", ":"))
    else:
        # audio mode: stretch each sentence of the voice to its planned span, video untouched
        parts, cursor, tmp = [], 0.0, []
        for k, (a, b) in enumerate(sentences(plan)):
            hs = [heard[j] for i, j in pairs if a <= i <= b]
            if not hs:
                continue
            h0, h1 = hs[0]["s"], hs[-1]["e"]
            p0, p1 = plan[a]["s"], plan[b]["e"]
            if p0 > cursor:
                parts.append(("pad", p0 - cursor))
            tempo = (h1 - h0) / max(0.05, p1 - p0)
            seg = os.path.join(args.out, f"_seg{k:02d}.wav")
            tmp.append(seg)
            ffmpeg("-ss", f"{h0:.3f}", "-to", f"{h1:.3f}", "-i", args.audio, "-af", f"rubberband=tempo={tempo:.4f}:pitch=1",
                   "-ar", "48000", "-ac", "1", seg)
            parts.append(("seg", seg))
            cursor = p0 + duration_of(seg)
            if abs(tempo - 1) > 0.12:
                report.append(f"  stretch {tempo:.2f}x in sentence starting {p0:.2f} s (beyond +-12% may sound unnatural)")
        inputs, labels = [], []
        for kind, v in parts:
            if kind == "pad":
                inputs += ["-f", "lavfi", "-t", f"{v:.3f}", "-i", "anullsrc=r=48000:cl=mono"]
            else:
                inputs += ["-i", v]
            labels.append(f"[{len(labels)}:a]")
        ffmpeg(*inputs, "-filter_complex", "".join(labels) + f"concat=n={len(labels)}:v=0:a=1,apad", "-t", f"{dur:.3f}",
               os.path.join(args.out, "voice.wav"))
        for s in tmp:
            os.remove(s)
        words = [{"w": x["w"], "s": x["s"], "e": x["e"]} for x in plan]
        out_dur = dur

    json.dump(words, open(os.path.join(args.out, "words.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(args.out, "captions.srt"), "w", encoding="utf-8").write(captions(words))
    rep = [f"mode {args.mode}  offset {offset:+.2f} s  output {out_dur:.2f} s (plan {dur:.2f} s)  anchors {len(anchors)}"] + report
    if args.mode == "video":
        # after the last word the clock runs 1:1, so any story mark there (end card, transition) moves by one constant
        rep.append(f"after the last word every story time t maps to t {out_dur - dur:+.2f} s (e.g. an end card planned at "
                   f"{dur - min(3.0, tail):.2f} s now starts at {dur - min(3.0, tail) + out_dur - dur:.2f} s)")
    open(os.path.join(args.out, "fit-report.txt"), "w", encoding="utf-8").write("\n".join(rep) + "\n")
    print("\n".join(rep))
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
