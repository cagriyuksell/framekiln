---
name: framekiln
description: Make a short vertical video (Reels, Shorts, TikTok) with code - brief, hook and script, voice and timing, scenes built as HTML/canvas/3D, QA, delivery - with a personal video notebook that remembers the brand and every correction. Use when the user asks for a video, Reels, Shorts, an animated explainer, a finance or crypto market recap video, a hook or voice-over script, captions, a contact-sheet review, or says "make a video", "framekiln", "kurgu", "dikey video", "senaryo yaz", "video yap".
license: MIT
---

# framekiln

Code-made short video with memory. The skill is generic. Everything about one person, brand or account lives in the user's **notebook** (a folder of notes), never in this skill.

Work in a project folder: `videos/<slug>/` with `brief.md`, `script.md`, `audio/`, `scenes/`, `renders/`, `qa/`, `edit-note.md`. Tools are in `tools/` (see `references/qa.md`, `references/voice-timing.md`).

## Rules that always apply
- Only what the user said or approved becomes a rule. Your own guess is written as `(observation)`.
- Nothing paid runs without the user's explicit yes after you show the cost (step 3).
- Keys come only from environment variables. Never print or store them.
- No number, date or claim goes on screen unless the user supplied it or a source is shown. Finance content follows `references/finance.md`.
- Never mark a claim "true". Mark where it came from and what is unchecked.
- Every step ends with a "Done when" line. Do not move on until it holds.

## 0. Read the notebook
Find it: `notebook` in `framekiln.config.json` (next to this file), else the `FRAMEKILN_NOTEBOOK` environment variable. The value is the notebook folder (its index is `README.md`) or the index file itself; a relative path is resolved from the project root the assistant works in; the index lists the file for each section (Brand, Lessons, Scene inventory, Library, References, Tools, Open items, Edit note). Names may be in the user's language; take them from the index.
- Always read: Lessons (all `[permanent]` items plus the latest 20 dated ones), Scene inventory, Open items.
- Read Brand when the video is for that brand or account. Read Library before making new audio or images, References when the user says "like this one", Tools before running commands.
- No notebook yet: tell the user in one sentence, offer to create one from `notebook-template/` (or `notebook-template/tr/`), and continue with plain defaults, saying they are defaults.
- When delegating to another assistant, copy the relevant lessons and scene paths into the task text. Do not say "check the notebook".

Done when: you can name the lessons and scenes that apply to this video.

## 1. Brief
Get five lines. Ask only for what is missing, at most three questions at a time, with your guess attached.
1. Goal (what should the viewer do or know after it).
2. Audience.
3. Platform and format (default 9:16, 1080x1920, 30 fps).
4. Length (default 20-40 s) and language.
5. Source material and facts (notes, links, numbers). Mark what is mock.

Pick a story format and genre (explainer, promo, news, tutorial, story, intro) and a style (`references/styles/` for finance, or the brand's own).
Done when: `brief.md` has the five lines and the user approved or did not object after seeing it.

## 2. Hook and script
Read `references/hooks.md` (English) or `references/hooks.tr.md` (Turkish, which also holds the Turkish banned list and register rules). Finance or crypto: also `references/finance.md`.
- Write 2-3 hooks of different types, recommend one. The hook is the first spoken sentence and the big text on frame 0.
- Write the script to the word budget (length x pace), one paragraph per scene, numbers written as spoken.
- List every checkable claim with risk and status; scan for banned phrases.
- Show hooks, script and claims together; wait for approval.

Done when: `script.md` is approved, claims are listed, no banned phrase remains.

## 3. Voice and timing (consent and cost gate)
Read `references/voice-timing.md`. Choose a path: no voice, the user's recording, local text-to-speech, or a paid provider.
- Before any paid call: count characters, check the current price, tell the user provider, model, voice, lines, characters, estimated cost, and that retakes cost again. Wait for an explicit yes. Tests are paid calls.
- Until the yes, use a free scratch voice and label it "scratch, do not ship".
- Generate one file per paragraph, join with pauses, let the user listen, then time every word (`tools/word_timings.py`), build captions, mix to the loudness target.
- The user's own recording does not need to hit the planned seconds: `tools/voice_prep.py` checks the take (technical numbers and pronunciation flags; show them to the user), splices re-read sentences, nudges sentence lengths, polishes and deepens the tone, fits voice and picture, then silences breaths and mouth noise between phrases; render through its `timemap.json` (`references/voice-timing.md`, step 7).

Done when: `audio/voice.wav`, `words.json`, `captions.srt` and `mix.wav` exist and loudness is within target (`tools/loudness.sh measure`).

## 4. Scenes (choose the engine per scene)
Read `references/scenes-and-engines.md`. Write a scene table: number, spoken line, on-screen text, visual, **engine and why**.
- Engines: HTML with a paused GSAP timeline (HyperFrames) for UI, type and charts; three.js for real 3D objects; canvas for hand-drawn or generative looks; an external 3D renderer for heavy 3D; ffmpeg for the user's own footage. Mix freely.
- Look in Scene inventory first; copy and adapt before writing from scratch.
- Cue every animation from `words.json`; a missing word must break the build.
- Real logos, real screens; list mock items for the delivery message.

Done when: every scene renders a still, the scene table with engine choices is in `edit-note.md`, and the scene lint or build step is clean.

## 5. Director / producer loop
Read `references/director-loop.md`. Two roles, played by two assistants or by one assistant in two passes.
- Director: writes the task with a done-when list, then audits. Producer: builds scenes and renders.
- The director audits without asking the user: contact sheet, side-by-side with the reference, notebook lessons, QA tools. Missing items go back as a concrete revision list.
- At most 3 rounds. If it still fails, stop and tell the user exactly where it is stuck. Audits can use a cheaper, faster model.

Done when: the audit passes, or round 3 ended and the user was told what is open.

## 6. QA
Read `references/qa.md`. Run the technical, text, timing and audio checks; look at the contact sheets yourself; run the independent review described there when a separate session can be started.
Done when: no open `fail`; every `warn` has a written reason; `qa/report.md` names the render's sha256.

## 7. Delivery
Read `references/delivery.md`. Deliver the video, cover, captions file, post text and credits. Finance: the disclaimer from `references/finance.md` is in the post text and on the last frame when the content could read as advice.
The delivery message lists: length and format, what is mock, QA numbers, who approved the look, what fell back to an alternative, and what you could not verify (you cannot hear the mix; ask for a phone listen).
Done when: the user has the files and the list of pending human checks.

## 8. Write to the notebook
Do this in the same turn as the delivery, not later.

| What happened | Where |
|---|---|
| The user corrected or disliked something | Lessons: date, video, correction, the user's reason, who wrote it |
| The same lesson came a second time, or the user said "always" | mark `[permanent]` in Lessons and move the rule to Brand; add a gate to a check when it can be measured |
| The user liked a scene | Scene inventory: file path and when to use it |
| New voice, image, music | Library: source and license |
| The user gave an example video | References: technique, minute, approved or not |
| A tool failed in a new way | Tools: command, error, fix |
| Undecided items | Open items |
| This video | Edit note (from the template), in the video's folder |

Done when: every user correction from this job is one Lessons line, and the Edit note exists.

## Reference map
- `references/hooks.md`, `references/hooks.tr.md`: hook types, script rules, banned phrases.
- `references/voice-timing.md`: voice paths, cost gate, timing, captions, loudness, fitting a human recording, voice tone.
- `references/scenes-and-engines.md`: engine per scene, motion craft, fonts, footage.
- `references/director-loop.md`: roles, task template, audit list, revision format.
- `references/qa.md`: checks, contact sheets, independent review.
- `references/delivery.md`: files, cover, post package, revisions.
- `references/finance.md`: sourcing, disclaimer, what never goes on screen.
- `references/styles/`: crypto-neon-chart, market-terminal.
- `notebook-template/`: starter notebook (`tr/` for Turkish).
