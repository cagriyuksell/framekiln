# Third-party material

This repository (MIT, see `LICENSE`) contains material adapted from two MIT-licensed projects and refers to one external tool. Full license texts for the adapted projects follow the table.

## What came from where

| File in this repository | Source | Change |
|---|---|---|
| `tools/word_timings.py` | motionforge `tools/word_timings.py` | header note; one repo-specific line removed |
| `tools/contact_sheet.py` | motionforge `tools/contact_sheet.py` | header note |
| `tools/cover_safe_area.py` | motionforge `tools/cover_safe_area.py` | header note |
| `tools/loudness.sh` | motionforge `tools/loudness.sh` | header note; unique temp dir in `normalize` |
| `tools/readcheck.mjs` | motionforge `tools/readcheck.mjs` | header note; import path |
| `tools/textcheck.mjs` | motionforge `tools/textcheck.mjs` | header note; import path |
| `tools/render.mjs` | motionforge `engines/canvas/render.mjs` | header note; usage text and paths (needed by the two checkers above); symlink check in the file server |
| `references/hooks.md` | motionforge `skills/script-and-hooks/SKILL.md`, `i18n/en.md` | rewritten and shortened |
| `references/hooks.tr.md` | motionforge `skills/script-and-hooks/i18n/tr.md` | adapted, extended with general Turkish writing principles |
| `references/voice-timing.md` | motionforge `skills/voice-and-timing/SKILL.md` | rewritten and shortened; consent and cost gate kept |
| `references/scenes-and-engines.md` | motionforge `skills/motion-director/references/building-scenes.md`, `motion-craft.md` | rewritten, combined, per-scene engine choice added |
| `references/qa.md` | motionforge `skills/qa-review/SKILL.md`, `references/critic.md` | rewritten and shortened |
| `references/delivery.md` | motionforge `skills/motion-director/references/delivery.md` | rewritten and shortened |
| `references/styles/crypto-neon-chart.md` | motionforge `skills/style-library/styles/crypto-neon-chart/STYLE.md` | template references removed |
| `references/styles/market-terminal.md` | motionforge `skills/style-library/styles/market-terminal/STYLE.md` | template references removed |
| `notebook-template/` (all files, both languages) | avenoxbeyin `extras/video-motoru/SKILL.md` and `extras/video-motoru/sablonlar/*.md` | structure and section ideas adapted; text rewritten, new rules added |
| `references/director-loop.md`, `AGENTS.md`, READMEs, `SECURITY.md` | original | not adapted from a third party |
| `SKILL.md` | original, with the notebook routine (step 0 and step 8) adapted from avenoxbeyin | see the note below |

The notebook ("video notebook") pattern, the "read before you start / write when done" routine and the dated lessons format come from avenoxbeyin; the lessons layout and the rule that a repeated lesson becomes permanent are kept in spirit.

## External tool, not included

- HyperFrames (https://github.com/heygen-com/hyperframes), Apache-2.0. It is only mentioned as an external tool the user installs separately. No code from it is copied here.
- Optional tools the scripts call at run time (ffmpeg, faster-whisper, Playwright, Pillow) are installed by the user and keep their own licenses.

## motionforge

Source: https://github.com/aykutucesai/motionforge, commit a7e53dfdb64feadc0813c5f982595f51ae99bef5. Created by Aykut Üçeş (https://github.com/aykutucesai).

```
MIT License

Copyright (c) 2026 motionforge contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

NOTICE of the source project:

```
motionforge
Copyright (c) 2026 motionforge contributors
Created by Aykut Üçeş (https://github.com/aykutucesai)

This repository contains original work released under the MIT License (see LICENSE).
It does not bundle third-party code, fonts, media or models. Tools that motionforge
calls at run time are installed separately by the user and keep their own licenses;
see THIRD_PARTY.md.
```

## avenoxbeyin

Source: https://github.com/avenoxai/avenoxbeyin, commit a83e0df67e47002ee1050fae51dd813a08113e9e, path `extras/video-motoru` (origin of the video notebook patterns).

```
MIT License

Copyright (c) 2026 Avenox

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
