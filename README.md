# framekiln

A skill that lets a coding assistant make short vertical videos (Reels, Shorts, TikTok) **with code**, from idea to finished MP4, and keep a notebook that remembers your brand and every correction you make. Turkish version: [README.tr.md](README.tr.md).

## The name
Frames are built in code and fired into a finished video, the way clay is fired in a kiln. Inspired by motionforge, one of the projects it learned from.

## In one paragraph
You tell the assistant what the video is for. The skill gives the assistant a fixed way of working: ask for a short brief, write the hook and script, prepare the voice and time every word, build each scene in code (HTML, canvas or 3D), render, check the result with real measurements, deliver the files, and write what it learned into your notebook. The next video starts from those notes, so you stop repeating the same corrections.

## Is it an engine?
No. framekiln does not draw or render anything by itself. It is a **working method** written for an assistant: step-by-step instructions, rules, checklists, notebook templates and a few small helper scripts.

The actual drawing is done by tools you already have or install:

| Job | Tool the skill uses |
|---|---|
| Text, UI, charts, type animation | HTML + GSAP, rendered with HyperFrames |
| Real 3D objects | three.js |
| Hand-drawn or generative looks | canvas |
| Cutting, joining, sound, your own footage | ffmpeg |

framekiln decides **which engine fits each scene**, writes down why, and makes sure the result passes the checks. Think of it as a director's handbook, not a camera.

## What you get from it
**Mostly convenience and reliability, not a fixed look.**

- **A finished package per video:** the MP4 (default 9:16, 1080×1920, 30 fps), a cover image, a captions file, the post text and the credits, plus a QA report.
- **A process that does not skip steps:** every step has a "done when" test. "Looks good" is never the finish line; text overflow, reading time, loudness and timing are measured.
- **A notebook that learns:** each correction becomes a lesson. When the same lesson comes twice it becomes a permanent brand rule. Scenes you liked are saved for reuse.
- **Less back-and-forth:** in the director/producer loop the assistant audits its own work (contact sheets, side-by-side with your reference) and fixes it, up to 3 rounds, before it bothers you.
- **Honest finance content:** a source on every number, a disclaimer, no promised returns.

**What about the look?** The skill does not ship a house style. Your videos look the way your brand notes say (colors, fonts, tone, logo). Until you have notes it uses plain defaults and tells you so. Two ready style guides are included for finance and crypto content (`references/styles/`). The final quality depends on the assistant you use and the tools installed.

## What it is not
- Not a video editor app, and not a button that produces a video unattended. You approve the key decisions.
- Not a template pack of finished animations.
- Not an AI image or video generator. Scenes are built in code; real logos and screens are used, and anything mocked up is listed at delivery.

## What you need to install

| Tool | What for | Needed? |
|---|---|---|
| A coding assistant that can read skill files, run commands and write files | Runs the whole skill | **Yes** |
| ffmpeg | Joining, sound, loudness, contact sheets; the video itself comes out of it | In practice, yes |
| Python 3.9+ with Pillow | Contact sheets, cover safe-area check | Recommended |
| faster-whisper | Timing every spoken word (captions, text that lands on the word) | Recommended when there is a voice; downloads its model once |
| Node with Playwright | Text overflow and reading-time checks | Optional |
| HyperFrames ([Apache-2.0](https://github.com/heygen-com/hyperframes)) | Rendering HTML scenes to video | Needed for HTML scenes |
| A paid voice service key (ElevenLabs, OpenAI…) | AI voice-over | **No.** Silent, your own recording or a free local voice also work |

## What you tell it

**Once, in the notebook (optional at the start).** The first time, the assistant offers to create an empty notebook from `notebook-template/`. Its Brand page fills up over time with:
- channel or brand name, who you talk to, what you explain in one sentence;
- tone: formal or casual, how you address the viewer, words you never use, how much humor;
- colors (background, text, accent, forbidden colors);
- fonts and their licenses;
- logo and recurring elements (a mascot, for example).

None of this is required up front. An empty field means "not decided yet"; the assistant uses a plain default and says so.

**For every video (the brief).** Five lines. The assistant asks only for what is missing, at most three questions at a time, each with its own guess:
1. **Goal:** what the viewer should do or know afterwards.
2. **Audience:** who it is for.
3. **Platform and format:** default 9:16, 1080×1920, 30 fps.
4. **Length and language:** default 20–40 seconds.
5. **Source material:** notes, links, numbers. Every number on screen must come from you or carry a visible source; the assistant does not invent figures.

## Where you approve
1. **Hook and script:** you pick one of 2–3 hooks and approve the script.
2. **Voice:** you choose silent, your own recording, a free local voice or a paid voice.
3. **Cost:** for a paid voice you see provider, characters and estimated cost, and nothing is spent until you say yes. Retakes cost again; tests are paid calls too.
4. **Final review:** you watch the video and say what to change. Every correction you make goes into the notebook as a lesson.

The assistant also tells you what it could not check (it cannot hear the mix; listen once on a phone).

## A typical session
> **You:** Make a 30-second Reels about why Bitcoin dominance matters for altcoins.
>
> **Assistant:** Reads the notebook. Asks one question: "Audience: beginners? (my guess)". Offers three hooks, recommends one.
>
> **You:** Pick the second hook; choose your own voice recording.
>
> **Assistant:** Times every word, builds 6 scenes (charts in HTML, one 3D coin in three.js), renders, audits its own contact sheet, fixes two text overflows, measures loudness, delivers MP4 + cover + captions + post text with the disclaimer, and lists what is mock.
>
> **You:** "The yellow is too bright."
>
> **Assistant:** Writes that as a lesson. If you say it again on the next video, it becomes a brand rule.

## Install
- Assistants that read `SKILL.md` as a skill: copy this folder into the assistant's skill folder.
- Assistants that read `AGENTS.md`: point them at `AGENTS.md` in this folder; it links to the same files.
- Copy `framekiln.config.example.json` to `framekiln.config.json` and set `notebook` to your notebook folder (or set the `FRAMEKILN_NOTEBOOK` environment variable). Format, size, frame rate, loudness target and the paid-call rule can be changed there too.
- Then say "make a video" (or "framekiln") to your assistant.

## Inside the repository
| Path | What it holds |
|---|---|
| `SKILL.md` | The method, steps 0–8, each with a "done when" test |
| `AGENTS.md` | Entry point for assistants that read `AGENTS.md` |
| `references/` | Hooks (EN/TR), voice and timing, scenes and engines, director loop, QA, delivery, finance, styles |
| `notebook-template/` | Empty notebook pages (Turkish in `notebook-template/tr/`) |
| `tools/` | Word timings, contact sheet, cover safe area, loudness, text and reading checks, render helper |

### The notebook
The skill is generic; everything personal lives in a folder you own: Brand, Lessons, Scene inventory, Library, References, Tools, Open items, and an Edit note per video. The assistant reads it before it starts and writes to it when it finishes, in the same turn.
- Only what you say or approve becomes a rule; the assistant's own guesses are marked `(observation)`.
- A lesson that comes twice becomes `[permanent]` and moves into Brand.
- File names are listed in the notebook's index, so you can name them in your own language.

### Director / producer loop
One assistant (or model) is the director: it writes the task with a done-when list, then audits the result without asking you. Another is the producer: it builds scenes and renders. Missing items go back as a numbered revision list. At most 3 rounds; if it still fails, it stops and tells you exactly where it is stuck. A single assistant can play both roles in two passes, and audits can use a cheaper, faster model. See `references/director-loop.md`.

## Safety and paid calls
No keys live in this repository; keys are read only from environment variables. A paid call happens only after you see the cost and say yes. Cloning a voice needs the speaker's documented consent. Details: [SECURITY.md](SECURITY.md).

## License
MIT, see [LICENSE](LICENSE). Parts are adapted from motionforge and avenoxbeyin, both MIT; attribution and full texts are in [THIRD_PARTY.md](THIRD_PARTY.md). HyperFrames is only mentioned as an external tool.
