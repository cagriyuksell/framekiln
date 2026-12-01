<!-- Notebook pattern adapted from avenoxbeyin (MIT), https://github.com/avenoxai/avenoxbeyin, commit a83e0df67e47002ee1050fae51dd813a08113e9e, extras/video-motoru -->
# Video notebook

The notebook is the memory of your video work. The framekiln skill stays generic; everything about you, your brand and your accounts lives here. Copy this folder to a place you control, point the skill at it (`notebook` in `framekiln.config.json`, or the `FRAMEKILN_NOTEBOOK` environment variable), and keep it in version control if you like.

Turkish copy: `tr/`. You can rename the files into any language; just keep this index right, because the assistant reads the names from here.

## Index (edit the file names if you rename them)

| Section | File | Read when | Write when |
|---|---|---|---|
| Brand | `Brand.md` | the video is for this brand or account | you learn something lasting about the brand |
| Lessons | `Lessons.md` | every job | you correct or approve something |
| Scene inventory | `Scene-Inventory.md` | every job, before writing a scene | a reusable scene exists |
| Library | `Library.md` | before making new audio or images | a voice, track or image is made or downloaded |
| References | `References.md` | the user says "like this one" | the user shares an example video |
| Tools | `Tools.md` | before running commands | a tool is installed or fails in a new way |
| Open items | `Open-Items.md` | every job | a job ends with something undecided |
| Edit note | `Edit-Note.md` (template) | start and end of each video | each video gets its own copy in its folder |

## Rules
1. Only what the user said or approved becomes a rule. The assistant's own observation is written with `(observation)` at the end and carries no weight until the user confirms it.
2. A lesson that comes a second time, or that the user calls "always", is marked `[permanent]` in Lessons and moved into Brand as a rule. If a check can measure it, add the check.
3. Never delete a contradicted lesson; strike it through and write the new one above it.
4. Heavy media (raw footage, renders, audio) stays outside the notebook. The notebook holds notes and paths.
5. No keys, tokens or passwords in the notebook, ever.
6. Keep each file short enough to read in one go. Move old lessons to the Archive section of `Lessons.md` after 20 dated lines.
