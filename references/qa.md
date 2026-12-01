<!-- Adapted from motionforge (MIT), https://github.com/aykutucesai/motionforge, commit a7e53dfdb64feadc0813c5f982595f51ae99bef5 -->
# QA

The builder sees what they meant, not what is on the frame. Replace "looks good" with numbers and an outside eye. Nothing ships with an open `fail`.

Write results to `videos/<slug>/qa/report.md`:

```markdown
Render: renders/<slug>-v<N>.mp4  sha256: <hash>  Date: <yyyy-mm-dd>
| id | status | evidence | note |
| T1 | pass | qa/ffprobe.json | h264 yuv420p bt709 1080x1920 30fps |
```
Status: `pass`, `fail`, `warn` (accepted, with a written reason), `pending` (needs a human). A report belongs to one render; any re-render makes it stale, so re-run the checks for changed scenes plus all T and A checks.

Order: lint or build, stills and sheet, automatic checks, look at the sheets yourself, fix, independent review, full render, technical and audio checks on the final file, human items.

## Contact sheets (always look)
```bash
python3 tools/contact_sheet.py renders/<slug>-v1.mp4 --every 0.5 --cols 6 --out qa/sheet.png --safe 220,1600
python3 tools/contact_sheet.py renders/<slug>-v1.mp4 --every 1 --width 360 --out qa/phone.png
```
Read `qa/phone.png` like a viewer: at 360 px wide, is every important word readable? For the independent review also tile the start, middle and end still of every scene in order.

## Technical, on the final file
| id | Check | How | Rule |
|---|---|---|---|
| T1 | stream spec | `ffprobe -v error -show_streams -show_format -of json <mp4> > qa/ffprobe.json` | H.264, yuv420p, BT.709, planned size and fps, AAC 48 kHz, faststart |
| T2 | duration | same | audio and video differ by at most 0.15 s |
| T3 | black or frozen frames | `ffmpeg -i <mp4> -vf blackdetect=d=0.1,freezedetect=n=0.003:d=3 -an -f null -` | no unintended black; frozen over 3 s needs a reason |
| T4 | flashes | `signalstats` luminance per frame | at most 3 large luminance swings per second |
| T5 | determinism | render one frame twice, compare `sha256sum` | identical |

## Text and frame
| id | Check | How | Rule |
|---|---|---|---|
| X1 | cut off, overlap, under UI | `node tools/textcheck.mjs <scene>/index.html` | nothing clipped; overlap at most 15% of the smaller box |
| X2 | size and contrast | textcheck output and sheet | 9:16: captions at least 48 px, headlines at least 64 px, nothing under 28 px; contrast at least 4.5:1 (3:1 above 40 px) |
| X3 | reading time | `node tools/readcheck.mjs <scene>/index.html --ignore caption` | each settled block stays at least 1.5 s + 0.3 s per word; captions at least 0.6 s |
| X4 | glyph coverage | script below | every on-screen character exists in the rendering font |
| X5 | safe areas | overlay sheet or textcheck | 9:16: content x 60-1020, y 220-1600; nothing important at x above 940, y 900-1700; captions y 1150-1500 |
| X6 | cover crop | `python3 tools/cover_safe_area.py renders/cover.png --detect` | text inside the 3:4 crop (y 240-1680 at 1080x1920); readable at 270 px wide |
| X7 | first frame | still at t=0 | the hook is on screen as big text; no logo intro, no fade from black |
| X8 | last frame | still at the end | holds at least 1 s; closes the idea |
| X9 | generic look | sheet | none of the "looks that read as generated" in `scenes-and-engines.md` |
| X10 | real assets | sheet and `assets/CREDITS.md` | logos are real files; screenshots real or listed as mock; every third-party file has a license line |

Glyph check (`pip install fonttools brotli`); for Turkish always include `ı İ ş Ş ğ Ğ ç Ç ö Ö ü Ü` in the test text:
```bash
python3 - <<'PY'
import sys
from fontTools.ttLib import TTFont
text = open("videos/<slug>/qa/onscreen.txt", encoding="utf-8").read()
fonts = ["assets/fonts/Display-latin.woff2", "assets/fonts/Display-latin-ext.woff2"]
cmap = set()
for f in fonts: cmap |= set(TTFont(f).getBestCmap())
missing = sorted({c for c in text if not c.isspace() and ord(c) not in cmap})
print("missing:", "".join(missing) or "none"); sys.exit(1 if missing else 0)
PY
```

## Timing and story
| id | Check | Rule |
|---|---|---|
| P1 | cue sync | key words on screen within 3 frames of being spoken (render 5 sample stills) |
| P2 | no cut inside a word | scene boundaries fall in gaps between words |
| P3 | density | words per second per scene at most the language pace + 10% |
| P4 | dead stretches | nothing new for over 4 s only with a reason |
| P5 | hook kept | spoken hook and frame-0 text match; the promise is paid off |
| P6 | claims | every high-risk claim confirmed, sourced, softened or removed |
| P7 | banned phrases | script, screen text, captions, cover, post text, brand's avoid list |
| P8 | language | captions and screen text in the video language; one register |
| P9 | notebook lessons | each applicable lesson checked, pass or fail one by one |

## Audio
| id | Check | How | Rule |
|---|---|---|---|
| A1 | loudness | `bash tools/loudness.sh measure <mp4>` | within 1 LU of target; true peak at most -1 dBTP; no clipping |
| A2 | voice vs mix | `bash tools/loudness.sh compare audio/voice.wav audio/mix.wav` | voice stays on top; music-only stretches at least 8 LU below speech |
| A3 | footage vs synthetic voice | measure windows of each | within 1 LU; no jump at the switch |
| A4 | start | listen or measure | voice starts within 0.3 s of frame 0 |
| A5 | listening | none | `pending` until the user listens on a phone speaker; you cannot hear the mix |

Human items stay `pending` until the user confirms: final watch on a phone with sound on and off, claims confirmed, pronunciation of names and numbers.

## Fix loop
Fix `fail` items first, newest scene last. After a fix re-run that scene's checks and every check on the final file. A `warn` stays only with a one-line reason. When feedback names a timestamp, render that exact frame and look before editing.

## Independent review
After your own fix list is empty and before the full render, give the images to a reviewer in a fresh context that never saw the script, code or notes: a new session, or a different assistant. If none can be started, say at delivery "no independent review was possible". Do not role-play the reviewer in your own context.

The reviewer gets only `qa/sheet.png`, `qa/phone.png`, up to 4 full-size stills, and the brief minus anything that describes visuals (goal, audience, format, length, language).

Prompt, filled and sent as is:
```
You are reviewing a short video you have never seen before. You did not make it and have no other
information. Look at these images:
- <path>/qa/sheet.png : each scene's first, middle and last frame in order, with timestamps.
- <path>/qa/phone.png : one frame per second at phone size.
Format: <format>. Platform: <platform>. Audience: <one line>. Language of on-screen text: <language>.

Answer briefly, in order:
A. From the pictures alone, in three lines: what is this about, who is it for, what does it ask the viewer to do?
B. Frame zero: would a viewer who saw only the first frame know what the video promises? yes/no and why.
C. For every panel, PASS or FIX with one line. Look for: clipped, overlapping, tiny or low-contrast text;
   key elements where platform buttons and captions usually sit; a scene whose first frame shows nothing
   readable; two things competing for attention; neighbouring scenes with the same composition; colors that
   do not belong; fake-looking logos or interfaces; characters in a different font (missing glyphs);
   a last frame that does not close the idea.
D. The weakest scene and the single reason.
Do not praise. Do not propose a new concept. Name the defect and the panel.
```
Use the answer: compare part A with the real brief (if the reviewer could not tell what the video says, the on-screen story fails without sound, so fix text and key visuals, not curves); part B "no" fails X7; every FIX is fixed or answered in one written line in the report; do not start another reviewer to get a different opinion. Report: reviewer ran (yes/no), number of FIX, fixed, rebutted.

## Delivery gate
Deliver only when: no `fail`, every `warn` has a reason, the review ran or its absence is reported, and the `pending` human items are listed in the delivery message.
