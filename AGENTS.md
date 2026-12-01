# framekiln - short entry for assistants that do not read SKILL.md

This repository teaches an assistant to make a short vertical video (Reels, Shorts, TikTok) with code. The full procedure is in `SKILL.md`; read it first if you can. If you cannot load it as a skill, follow this page, which points to the same files.

## Order of work
0. Open the user's video notebook: `notebook` in `framekiln.config.json`, or the `FRAMEKILN_NOTEBOOK` environment variable. Read its index (`README.md`), then Lessons, Scene inventory and Open items. No notebook: offer to create one from `notebook-template/` (Turkish: `notebook-template/tr/`).
1. Brief: goal, audience, platform and format, length and language, facts. Write `brief.md`.
2. Hook and script: `references/hooks.md` or `references/hooks.tr.md`; finance or crypto also `references/finance.md`. Get approval.
3. Voice and timing: `references/voice-timing.md`. Show the cost and wait for an explicit yes before any paid call.
4. Scenes: `references/scenes-and-engines.md`. Choose the engine per scene and write the reason in the edit note.
5. Director / producer loop: `references/director-loop.md`. At most 3 rounds, then stop and report.
6. QA: `references/qa.md`.
7. Delivery: `references/delivery.md`.
8. Write what you learned back to the notebook in the same turn.

## Non-negotiable
- Only what the user said or approved becomes a rule; your guesses are marked `(observation)`.
- No paid call without a shown cost and an explicit yes. Keys only from environment variables; never print or store them.
- No unsourced numbers or claims on screen. Finance: never a promise of returns, always the disclaimer.
- Every step has a "Done when" line in `SKILL.md`; do not skip ahead.
