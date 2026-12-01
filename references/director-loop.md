# Director / producer loop

Two roles that work with any model. They can be two assistants in two sessions, or one assistant doing two separate passes. The point is that the one who judges did not just build.

| Role | Does | Does not |
|---|---|---|
| Director | reads the notebook, writes the brief and the task, audits every delivery, writes revision lists, talks to the user, writes to the notebook | write scene code |
| Producer | builds scenes, renders, runs tools, delivers files | decide taste, change the brief, skip the task's done-when list |

Audits are mostly checking, so the director can be a cheaper, faster model. Use the stronger model where the judgement is hard (hook, story, taste). One assistant playing both roles: finish the producer pass, clear your head by re-reading only the task and the output files, then audit as the director.

## Task the director writes
Put the lessons and scene paths in the task text; do not say "check the notebook".

```markdown
# Task NNN: <video slug>, round <1-3>
Brief: <five lines>
Script: <path>  Voice and timing: <paths>
Scene table: <numbers, spoken lines, engine per scene>
Relevant lessons (copied): <dated lines, [permanent] first>
Scenes to reuse: <paths from the scene inventory>
Style: <name or brand rules>
Deliver: <files and where>
Done when:
- [ ] every scene renders; lint or build is clean
- [ ] first frame shows the hook as big text
- [ ] text check and reading check pass (qa.md X1-X3)
- [ ] loudness within target
- [ ] <anything the user said about this video>
Do not: <the user's recent rejections, copied from Lessons>
Cost: no paid call. Anything paid goes back to the director, who asks the user and shows the cost first.
```

## Audit the director runs without asking the user
1. Re-run the commands in the done-when list; do not trust the report.
2. Contact sheet (`tools/contact_sheet.py`) and a phone-size sheet; look at them.
3. Side by side with the reference frame or example, when the user gave one.
4. Compare against each lesson in the task text: one pass or fail per lesson.
5. QA tools from `qa.md` (text, reading time, glyphs, loudness, determinism).
6. Banned-phrase scan and claim list against the script.

## Revision list (what goes back to the producer)
Concrete and numbered: scene, timestamp, what is wrong, what it should be, how to check.
Bad: "make it feel more energetic." Good: "S3 0:07-0:09: the counter lands 0.4 s after the word 'doubled'; cue it from words.json to the word start, then re-render still at 0:07.2."

## Limits
- At most 3 rounds per video. Count them in the edit note.
- After round 3 with an open item: stop. Tell the user exactly which check fails, what was tried, and what would open it (a decision, an asset, a tool). Do not start round 4 on your own.
- A passing result goes to the user with the delivery message from `delivery.md`. Only then ask for taste feedback.
- If the user corrects something, it is a lesson: write it in the same turn (SKILL.md step 8).

## Single assistant
Run the same loop alone: producer pass, pause, audit as director with the same list, revise, at most 3 rounds. Say so in the delivery message ("no separate reviewer was available").
