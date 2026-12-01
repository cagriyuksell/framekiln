# Security

## Keys and secrets
- This repository contains no keys, tokens or passwords and must never receive any.
- API keys are read only from environment variables (for example `ELEVENLABS_API_KEY`, `OPENAI_API_KEY`). Never print them, never write them to a file in a project, never put them in a commit.
- Personal IDs (a voice ID, an account name) go in an untracked `.env` file. `.gitignore` already excludes `.env` and `framekiln.config.json`.

## Paid calls
No paid API call is made without the user's explicit yes, given after the cost is shown (provider, model, units, estimated price, retakes cost again). Tests and auditions are paid calls too. See `references/voice-timing.md`.

## Other rules
- Voice cloning only with the documented consent of the person whose voice it is.
- Capture pages or use media you own or are licensed to use; record licenses in the project's credits file.
- The bundled tools run locally. `tools/word_timings.py` downloads its speech model the first time it runs (from the model's public host) and caches it; after that it works offline. `tools/render.mjs` serves a folder on localhost during a render and opens it in a headless browser; point it only at pages you trust. It refuses files outside the served folder, symlinks included.

## Reporting a problem
Open an issue in the repository that hosts this skill. Do not include keys or private media in the report. For a vulnerability, describe the impact and the steps to reproduce without posting working exploit details publicly; the maintainer will reply with a fix or a mitigation.
