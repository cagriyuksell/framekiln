<!-- Adapted from motionforge (MIT), https://github.com/aykutucesai/motionforge, commit a7e53dfdb64feadc0813c5f982595f51ae99bef5 -->
# Scenes and engines

## Choose the engine per scene
Decide for each scene, give a reason, and write it in the edit note. Mixing engines in one video is normal.

| The scene needs | Engine | Why |
|---|---|---|
| UI, type, logos, charts, browser or phone frames | HTML + CSS with a paused GSAP timeline, rendered by HyperFrames (external, Apache-2.0, installed by the user) | real layout and type, exact timing, renders to MP4 |
| A real 3D object, globe, coin, product turntable | HTML page with three.js | stays in the same pipeline, seekable by time |
| Hand-drawn, paper, ink, pixel or generative looks | canvas page that draws frame `f` from `t` alone | full control, deterministic |
| Heavy 3D (lighting, physics, long renders) | external 3D renderer, output imported as video | do not force it into a browser |
| The user's own footage, a presenter, a pop-out | ffmpeg | trimming, overlays, masks |

Edit note line per scene: `S3 | stat counter | HTML+GSAP | needs tabular numbers and exact word cue`.

## Page contract (any browser-rendered scene)
- Every frame is a function of time `t` alone. No `Math.random()`, `Date.now()`, timers, or CSS transitions that run on their own clock; seeded randomness keyed by object id.
- One GSAP timeline, created paused. Install GSAP locally (`npm i gsap`); never load it from a CDN at render time, a blocked network gives blank frames.
- `tools/render.mjs` renders stills and video from any seekable page (`window.render(t)` for canvas pages, or a paused timeline registered in `window.__timelines`), using Playwright and ffmpeg. `tools/textcheck.mjs` and `tools/readcheck.mjs` use it to measure text.
- Scene duration in frames is `round(end*fps) - round(start*fps)` from the scene table, so assembly is frame-accurate.
- Cue times inside a scene are `word.start - scene.start`, copied from `words.json` by code, never typed by hand.
- Strip SMIL `<animate>` tags from imported SVG logos; they run on wall-clock time and flicker.

```bash
npm i -D gsap playwright && npx playwright install chromium
node tools/render.mjs still scenes/s1/index.html 0 1.5 --out qa/stills
node tools/render.mjs video scenes/s1/index.html --fps 30 --out renders/scenes/s1.mp4
```

## Footage
- Measure first: `ffprobe -v error -show_entries stream=width,height,r_frame_rate,duration -of json <clip>`.
- Look at it: `ffmpeg -i <clip> -vf "fps=1,scale=270:-1,tile=6x2" -frames:v 1 qa/<clip>-sheet.png`.
- Normalize: `ffmpeg -i in.mov -an -vf "fps=30,scale=1080:-2:flags=lanczos,crop=1080:1920" -c:v libx264 -crf 17 -pix_fmt yuv420p out.mp4`.
- Presenter footage works best at the open and close; graphics carry the middle. Files over 100 MB stay out of git.

## Assembly
```bash
# renders/scenes/list.txt: one line per scene, file 'hook.mp4'
ffmpeg -f concat -safe 0 -i renders/scenes/list.txt -i audio/mix.wav \
  -map 0:v -map 1:a -c:v libx264 -crf 18 -pix_fmt yuv420p -r 30 \
  -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest renders/<slug>-v1.mp4
```
Burned-in captions: a transparent caption layer rendered from `words.json`, or an `.ass` file with `-vf subtitles=captions.ass`.

## Fonts and scripts (the most common silent bug)
- Turkish: `ı` lives in the latin subset, `ş ğ İ` in latin-ext. Load both with `unicode-range` latin `U+0000-00FF, U+0131, U+2000-206F, U+20AC, U+2122` and latin-ext `U+0100-0130, U+0132-024F`.
- CJK and Devanagari need a font that covers the script; CJK breaks between characters; never split a Devanagari conjunct.
- `<html lang="...">` set to the video language. `text-transform: uppercase` with `lang="tr"` turns `i` into `İ`; in code use `toLocaleUpperCase("tr")`.
- Fonts must be shippable (OFL, Apache). Record the license in the Brand note. QA runs a glyph check.

## Real logos and screens
- Logos: official files from a press kit or a clearly licensed icon set. No hand-drawn stand-ins.
- Screens: capture the real page, show it in a browser or phone frame, then zoom. Ask before capturing pages the user does not own.
- Photos: user-supplied or a license that allows reuse; record source and license in `assets/CREDITS.md`.
- Invented names or numbers are allowed only as illustration and are listed at delivery.

## Motion craft
Timing
- Voice first: an entrance lands on the word that names it, 0-3 frames early. A scene changes 0.2-0.4 s after a sentence ends.
- Hold 0.4-0.8 s after every arrival; reading happens in the hold.
- Something new every 2-4 s. Mix fast and slow scenes; the slowest runs about 3 times the fastest.
- Stagger siblings 40-80 ms, under 0.5 s for a group. Exit faster than entry (70-80%).
- Before the biggest reveal, 0.3-0.8 s of near-stillness and quieter sound.

Easing
- Things with mass use springs or ease-out; linear only for constant rotation, tickers and loops.
- One overshoot per scene, on the hero. No bounce on text. Set `transform-origin` deliberately. Counting numbers use tabular figures.

Frame
- One hero per scene; a second moving element gets at most a third of its amplitude.
- Vary scale: wide, medium and at least one extreme close-up.
- At most two lines per text block; on 9:16 at 1080 wide captions at least 48 px, headlines at least 64 px.
- Reading time at least `1.5 s + 0.3 s per word` (CJK: about 4-5 characters per second).
- Contrast at least 4.5:1 (3:1 above 40 px).
- 9:16 safe areas: content in x 60-1020, y 220-1600; captions y 1150-1500; nothing important at x above 940 between y 900 and 1700; profile-grid cover text inside y 240-1680.

Looks that read as generated (avoid unless the chosen style says otherwise): full-frame purple or blue gradients, grid backgrounds, every element fading in and drifting up, a centered title on a gradient as the opening, glow and glass on everything, emoji as icons, the same card sliding in every scene, a logo sting as the only ending. Prefer a flat dark or off-white ground with a soft vignette and grain, a blurred real photo, or a real scene.

Sound design: one effect per meaningful event; whooshes start about 0.25 s early; impacts on the contact frame; never put the key hit under a word.
