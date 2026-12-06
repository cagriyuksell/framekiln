<!-- Adapted from motionforge (MIT), https://github.com/aykutucesai/motionforge, commit a7e53dfdb64feadc0813c5f982595f51ae99bef5 -->
# Voice and timing

The voice is the clock. Get it right first; every scene is cued from its words.

Files in `videos/<slug>/audio/`: `lines/NN.wav` (one per paragraph), `voice.wav`, `words.json` (`[{"w","s","e"}]`, seconds), `segments.json`, `lexicon.json`, `music.*`, `sfx/`, `mix.wav`, `captions.srt`.

## 1. Voice path (ask the user)

| Path | Cost | Notes |
|---|---|---|
| No voice | free | on-screen type carries the story; captions become the script |
| User's own recording | free | most authentic; the reader does not need to hit the seconds, see step 7 |
| Local text-to-speech (for example Kokoro, Piper) | free | check which languages each voice covers and read each voice model's license before commercial use |
| Paid speech API (for example ElevenLabs, OpenAI) | per character or token | the user's own key, from the environment only |

Voice cloning only with the documented consent of the person whose voice it is. Never clone from public videos or other people's media.

## 2. Consent and cost gate (before any paid call)
1. The script is final and approved. Count the characters that will be sent, spaces included:
   `python3 -c "import sys;print(len(open(sys.argv[1],encoding='utf-8').read()))" videos/<slug>/audio/tts.txt`
2. Look up the provider's current price for the user's plan or model and write the date you checked. If you cannot check, give the formula and say the rate is unverified.
3. Tell the user, in their language: provider, model, voice, number of lines, characters, estimated cost, and that retakes cost again. Example: "Provider X, 14 lines, 1,184 characters, about 1,184 credits at the current rate. Shall I generate?"
4. Wait for an explicit yes. Tests, auditions and comparisons are paid calls and need the same yes.
5. Keys come only from environment variables (`ELEVENLABS_API_KEY`, `OPENAI_API_KEY`). Never print them, never write them into a project file, never commit them. Personal voice IDs go in an untracked `.env`.

Until the yes, build with a free scratch voice and label it "scratch, do not ship".

## 3. Generate, one file per paragraph
Retakes stay cheap and pauses stay controllable. Apply `lexicon.json` replacements before sending.

```bash
# ElevenLabs-style request (voice id and model are placeholders)
curl -sS -X POST "https://api.elevenlabs.io/v1/text-to-speech/$ELEVENLABS_VOICE_ID?output_format=mp3_44100_128" \
  -H "xi-api-key: $ELEVENLABS_API_KEY" -H "Content-Type: application/json" \
  -d @audio/lines/01.json -o audio/lines/01.mp3
# 01.json: {"text": "...", "model_id": "<model>", "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}

# OpenAI-style request
curl -sS https://api.openai.com/v1/audio/speech -H "Authorization: Bearer $OPENAI_API_KEY" \
  -H "Content-Type: application/json" -d @audio/lines/01.json -o audio/lines/01.wav
# 01.json: {"model": "<tts model>", "voice": "<voice>", "input": "...", "response_format": "wav"}
```

Then:
1. Check each file: duration above zero, plays to the end, last words present (the timing step catches cut-offs).
2. Join with deliberate pauses (0.25-0.45 s between sentences, longer before a reveal):
   `ffmpeg -i 01.wav -i 02.wav -filter_complex "[0]apad=pad_dur=0.35[a];[a][1]concat=n=2:v=0:a=1" -ar 48000 audio/voice.wav`
3. The user listens to `voice.wav` before you animate. A voice change later shifts every cue.

## 4. Word timings
```bash
python3 tools/word_timings.py audio/voice.wav --out audio/words.json --segments-out audio/segments.json \
  --language <iso> --model small --text audio/tts.txt
```
- Main path: faster-whisper with word timestamps (`pip install faster-whisper`); at least `small`, `medium` or larger for Turkish and noisy audio. Pass the language explicitly (`en`, `tr`, ...).
- Fallback (segment mode) when faster-whisper is missing or timestamps are poor (`--engine segments`): the tool finds pauses, transcribes each segment and spreads words in proportion to letter count.
- Correct against the script: speech recognition misspells names. Align recognised words to script words and keep the timings with the script spelling. If more than about 20% differ, something is wrong (language, pronunciation, wrong audio). Listen before going on.
- Look words up by prefix after a time; throw on a miss so a changed script breaks the build instead of shifting a cue silently:
```js
const at = (words, prefix, after = 0, locale = "en") => {
  const p = prefix.toLocaleLowerCase(locale);
  const hit = words.find(x => x.s >= after - 0.01 &&
    x.w.replace(/^["'“«]/, "").toLocaleLowerCase(locale).startsWith(p));
  if (!hit) throw new Error(`word not found: ${prefix}`);
  return hit.s;
};
```
For Turkish pass locale `"tr"` so `I` and `İ` lowercase correctly.

## 5. Captions
Build chunks from `words.json` using the display text (digits allowed).

| Rule | Vertical 9:16 | Horizontal 16:9 |
|---|---|---|
| Chunk size | 1-4 words, about 24 characters | up to 42 characters per line, 2 lines |
| Break after | sentence end; comma once 2+ words | sentence end; before a word that passes 42 characters |
| Orphans | never a lone last word; pull it into the previous chunk | balance two lines |
| Minimum on screen | 0.6 s | 0.6 s |
| Overlap | none | none |

- Sentence ends are `. ! ? ...` except abbreviations and initials (`Dr. Prof. vs. etc.`, Turkish `vb. vs. örn. bkz.`), and Turkish ordinals (`3. adım`).
- Chunks whose starts differ by under 0.05 s are merged, never dropped.
- Style: current word in the accent color; at least 48 px at 1080 wide; outline or shadow; caption zone y 1150-1500 on 9:16.
- Always also export `renders/captions.srt`.

## 6. Mixing and loudness
Targets: integrated -14 LUFS, true peak at most -1 dBTP for Reels, Shorts, TikTok and YouTube; -16 LUFS when the platform or client asks.
```bash
bash tools/loudness.sh measure renders/<slug>-v1.mp4
bash tools/loudness.sh compare audio/voice.wav audio/mix.wav
bash tools/loudness.sh normalize audio/mix.wav audio/mix-14.wav -14 -1.5
```
- Music 18-25 dB below the voice while it speaks, ducked by the voice, may rise in pauses.
- Sound effects 12-18 dB below the voice, short, on the contact frame; a whoosh starts about 0.25 s before its cut; the biggest hit goes in a pause.
- Presenter footage and synthetic voice together: match integrated loudness within 1 LU, high-pass both near 80 Hz, crossfade 50-100 ms at each switch.
- One-pass loudness normalisation misses by about half a LU; finish with the two-pass `normalize` and measure again.
- Music and effects: the user's own, generated locally, or a license that allows the use (CC0, public domain, CC BY with credit). Record each file in `assets/CREDITS.md`.

## 7. A human recording that does not hit the planned seconds
When the scenes were timed to a planned `words.json` (a scratch voice or a plan) and the user then records the script, the user reads naturally and the tools fit the two together. Ask for one WAV per video, the same text (small slips are fine), a quiet room, 48 kHz.

One command does all of it (`tools/voice_prep.py`); the steps below are what it runs, and each tool also works alone.
```bash
python3 tools/voice_prep.py --plan audio/words.json --audio take.wav --out audio/prep --preset light [--retake retake.wav] [--max-nudge 0.08] [--engine r3|psola|rubberband] [--breath 0|1]
python3 tools/voice_prep.py --plan audio/words.json --audio take.wav --out audio/prep --check-only   # the assessment alone
```
- `check.txt`: loudness, noise floor and SNR, clipping, pitch median and range (under 4 semitones sounds monotone), tonal balance (presence 2-4 kHz under -16 dB against 300-1000 Hz sounds dull), speaking and articulation rate against the plan, pauses, and pronunciation flags. Each sentence is transcribed free and again with the script as a prompt; a planned word is flagged `heard as` when the free pass confidently hears another word, `unclear` when even the prompted pass doubts it, `high` when both hold. Same-sound spellings are not flagged (Turkish soft g, final devoicing, "tarafı ise" / "tarafıysa"). Speech recognition is a proxy for a listener, not a judge: read the flags to the user and let them decide which sentences to re-read.
- Pronunciation is fixed by a re-read, never by synthesising words: the user records only the flagged sentences into one file and `--retake` splices each recognised sentence over the same sentence in the take, level-matched, with 10 ms crossfades at the pauses.
- `--even` (default 0.7) makes one take sound like one sitting: each sentence's median pitch is pulled toward the take's median (max 2 semitones), then its tonal balance (bass, presence, air) and level are measured again and pulled the same way (max 4-5 dB). Intonation inside a sentence is kept. Listeners hear a raised voice in one paragraph and a closer microphone in another as "different tones"; on a real take this halved the pitch spread across sentences (5.0 to 2.3 semitones) and cut the presence spread from 14 to 5 dB. Colour is measured after the pitch moves because a male voice's fundamental sits inside the bass band.
- `--engine r3` (default) shifts pitch with Rubber Band R3 through `pedalboard.time_stretch` (high quality): first the whole take's pitch and formants together by the preset's formant ratio (no joins), then each sentence, cut in the middle of its pauses, gets the rest of the pitch shift and its pull toward the take's median with formants preserved, plus its tempo. Never cut inside speech: joins at word edges crackle. `--engine psola` (Praat "Change gender") and `--engine rubberband` (ffmpeg, two passes) remain. Measured on four real takes after the full chain (1 ms spikes 12 dB over their neighbourhood; HNR): raw 241-663 spikes, PSOLA 545-844 and HNR 1-2 dB under raw, R3 274-348 and HNR 0.4-1.3 dB over PSOLA; listeners called PSOLA "robotic, crackling where articulation was fixed". PSOLA's formant argument also barely moved the formants (F1-F3 within 1%), R3's two passes moved them the intended 5%. The ffmpeg rubberband filter's `formant=preserved` had no effect in the builds tested. Install: `pip install pedalboard praat-parselmouth`.
- Breaths and mouth noise (`--breath 1`, default; `tools/voice_gaps.py` alone): after the fit, everything between phrases that is not speech fades to silence in 15 ms ramps, timing unchanged; the unprocessed voice stays as `fit/voice-breath.wav`. Speech is found from voicing (pitch), widened while still loud for unvoiced consonants (word-final s/sh up to 160 ms, initial up to 100 ms); a stop release (p, t, k) after a short closure and any unvoiced span louder than -18 dB re speech are kept. Why: the broadcast compressor lifts breaths, lip smacks and room rumble at sentence ends to about -40 dBFS, and listeners hear them as dirty joins. On four real takes this took those spans from -38..-48 dBFS to below -100 dBFS with speech recognition unchanged (99 vs 98 words, mean probability 0.911 vs 0.907). Check the spans it reports as louder than -24 dB inside a sentence: that is where a missed consonant would be cut. `--selftest` covers a word-final fricative, a loud mid-phrase consonant, a stop release and a breath.
- Numbers: speech recognition writes spoken numbers as digits ("10.000", "2010"). In Turkish (`--language tr`) digit tokens are spelled out ("on bin", "iki bin on") and their time span is split across the spoken words, so they match the script.
- `--max-nudge` stretches each sentence of the voice toward its planned length, capped (default 8%; up to about 12% stays natural), pauses untouched. The time map then absorbs the rest, so the picture bends less.
- Polish: clarity EQ when the take is dull, a light de-esser, light denoise when SNR is under 35 dB, then the tone preset (`none` to skip).


1. Optional tone first (`tools/voice_tone.py`), because it never changes duration:
   ```bash
   python3 tools/voice_tone.py audio/take.wav --samples audio/tone-samples   # original + light / medium / strong
   python3 tools/voice_tone.py audio/take.wav audio/take-tone.wav --preset light
   ```
   Pitch down in semitones, then the spectral envelope (formants) set on its own for a bigger body, then a broadcast EQ, compressor and -16 LUFS. `--selftest` proves the formant control on a synthetic resonance; rubberband's own `formant=preserved` had no effect in the ffmpeg builds tested, so do not rely on it. Let the user pick by ear; past about -3 semitones most voices sound processed. Own voice only.
2. Fit (`tools/voice_fit.py`). It transcribes the take with word timestamps (faster-whisper, CPU fallback when GPU libraries are missing), snaps word starts to the end of the preceding pause, aligns heard words to planned words, and needs at least 60% of planned words matched.
   ```bash
   python3 tools/voice_fit.py --plan audio/words.json --audio audio/take-tone.wav --text script.txt --out audio/fit --mode video
   ```
   - `--mode video` (default, best): the voice is kept as read; the picture follows it. Writes `timemap.json` (output time -> story time, monotone, sampled at `rate` Hz), `voice.wav` (lead trimmed or padded), `words.json` and `captions.srt` on the output timeline, and `fit-report.txt`.
   - `--mode audio`: the picture is untouched; each sentence of the voice is time-stretched into its planned span. Use when the video is already final; beyond about +-12% stretch the voice sounds unnatural.
3. Read `fit-report.txt`. Each sentence shows its speed (story seconds per output second); outside 0.88-1.14 it is flagged, because the animation there will look rushed or slow. Fix by a retake of that sentence or accept. The last line gives the constant shift after the last word: move any end card or transition planned there by that amount.
4. Render with the map. A renderer that draws frame `i` by calling a pure `render(t)` must call it with `story(i / fps)`: linear interpolation over `timemap.story`, and the output length is `timemap.dur`. Captions drawn from the planned words at story time then land on the spoken words automatically. Mix music and effects under `voice.wav` and measure loudness (step 6).

Done when: `fit-report.txt` has no unexplained flag, a contact frame at three sentence starts shows the caption on the word being spoken, and loudness is within target.

