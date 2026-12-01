<!-- Adapted from motionforge (MIT), https://github.com/aykutucesai/motionforge, commit a7e53dfdb64feadc0813c5f982595f51ae99bef5 -->
# Delivery and revisions

## Files
| File | Notes |
|---|---|
| `renders/<slug>-v<N>.mp4` | H.264, yuv420p, BT.709, AAC 48 kHz, faststart, -14 LUFS (or the agreed target) |
| `renders/cover.png` | 1080x1920; all text inside the 3:4 crop (y 240-1680); passes `tools/cover_safe_area.py` |
| `renders/captions.srt` | sidecar captions in the video language |
| `renders/post.md` | caption and description package |
| `qa/sheet.png`, `qa/report.md` | final contact sheet and report |
| `assets/CREDITS.md` | every third-party photo, logo, track, with license |
| `edit-note.md` | the video's edit note (also copied to the notebook) |

## Cover
One strong frame, the hook in 2-5 words at headline size, one accent word, at most 2-3 small supporting elements. Check it at 270 px wide; if words are not readable there, cut words.

## Post package (`renders/post.md`, in the video language)
1. Caption: first line repeats the hook in new words; 3-5 short lines of value; one call to action; 5-15 relevant hashtags. Plain text, within the platform's limit (Instagram: 2,200 characters).
2. Pinned comment or long description, only if the video promises a resource: numbered steps and links the user provided, nothing invented.
3. Short post for text platforms, only if asked: under 280 characters.
4. Finance content: the disclaimer from `finance.md` and the sources.
Check every line against the banned phrases.

## Delivery message (in the user's language, short)
- Length, format, scene flow in one line each.
- What is mock or illustrative (invented names, numbers, interfaces).
- QA numbers: loudness, true peak, text check result, open warnings.
- Who approved the look and whether an independent review ran, with its fix count.
- What fell back to an alternative (scratch voice, simplified scene).
- What you could not verify: you cannot hear the mix; ask for a phone listen.
- Which notebook entries you wrote.

## Revisions by timestamp
1. "At 0:12 change X": find the scene whose window contains 12 s in the scene table.
2. Render a still at that exact time and look before editing.
3. Edit only that scene, or the shared component then re-check every scene that uses it.
4. Re-run lint, text check and a still; re-render the scene; re-assemble.
5. Deliver as the next version (`-v2`, `-v3`); never overwrite an earlier one.
6. Voice-only change: regenerate only changed lines (cost gate again if paid), re-time, re-mix, remux; check every cue whose word changed.
7. Each correction becomes a Lessons line in the notebook.
