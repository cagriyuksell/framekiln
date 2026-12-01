<!-- Adapted from motionforge (MIT), https://github.com/aykutucesai/motionforge, commit a7e53dfdb64feadc0813c5f982595f51ae99bef5 -->
# Hooks and script (English)

Turkish: `hooks.tr.md`. Finance and crypto add rules in `finance.md`.

## 1. Facts first
- List what the user gave you and what is missing (name spelling, prices, dates, results).
- Ask for the gaps. Never fill them with plausible numbers.
- User text is the primary source. Anything outside it must be widely established, or left out.

## 2. Genre decides the order of ideas

| Genre | Order | Ending | Source strictness |
|---|---|---|---|
| Explainer | context, how it works with one example, limits, where it leads | an idea to keep, not a summary | normal |
| Promo | a felt pain, the product as answer, proof from the user's material only, one action | one specific action | strict: no invented prices, ratings, awards, testimonials |
| News | what happened, who, when; context and key numbers; reactions; what to watch | what happens next, claims attributed | strict attribution |
| Tutorial | what you will be able to do; steps with one example each; the usual mistake; result | the one rule to remember | normal |
| Story | a person or place, tension, turn, result | a feeling or an image, not a moral | no invented people presented as real |

## 3. Write 2-3 hooks

| Code | Type | Works when |
|---|---|---|
| P | Proof / claim | the video itself is the evidence |
| C | Curiosity gap | there is a non-obvious detail; the answer comes later |
| S | Personal story | the creator has a real experience |
| F | Problem call-out | the audience has a specific, recognisable pain |
| B | Belief breaker | a common belief is wrong or incomplete (needs a source) |
| R | Result teaser | there is a measurable before and after |
| N | Number promise | a list or fixed number of steps |
| T | Praise, then the flaw | a strong method has one real weakness |

Rules:
1. The hook is the first spoken sentence and the big text on frame 0, word for word or a 2-5 word cut.
2. Ten words or fewer.
3. Concrete: a number, a name, an object, a visible result. No greeting, no channel intro, no warm-up question.
4. Within 3 seconds the viewer knows what they get.
5. The promise is paid off inside the video.
6. Offer 2-3 options of different types, label the code, recommend one, say why.

Patterns:
- [P] Every ___ in this video was made with ___.
- [C] Most people set up ___ and skip this one detail.
- [F] If you already ___ and still get nothing, check this first.
- [B] Posting more will not grow an account on its own.
- [R] Watch what happens when I change one sentence.
- [N] Three free tools that replace ___.
- [T] ___ is very good at ___. But ___ is still weak.

## 4. Write the script
- Budget = seconds x pace. Over budget means cut words, not speed up the voice. Pace: 2.4-2.6 words/s in English (30 s about 75 words); use 2.3 for an unknown voice and measure the real voice later.
- One paragraph is one scene. One or two sentences each.
- Something new every 3-4 seconds: a fact, an image, a turn.
- Sentences of 6-14 words, short ones at turns. Specific beats adjectives.
- Second person, plain, contractions allowed. Pick one register and keep it.
- The last line is one call to action that fits the goal (save, send, comment a keyword, follow). Not more than two actions.

### Text for the voice
- Write numbers as spoken: 2,000 "two thousand"; 47% "forty-seven percent"; $19/mo "nineteen dollars a month"; v2.1 "version two point one". Screen text may keep digits.
- No `%`, `&`, `/`, `+`, `#`, emoji, parentheses, semicolons or stage directions in spoken text.
- Mispronounced names go in `audio/lexicon.json` (`{"word": "spoken form"}`).
- Punctuation is timing: a full stop pauses longer than a comma.

## 5. Claim list
Extract every checkable statement from the script and screen text: numbers, dates, named people or organisations tied to events, quotes, causal claims, superlatives.
For each: exact words, scene, risk (high: precise figures, quotes, attributions, superlatives; medium; low: common knowledge), and status: `in source`, `partly in source`, `not in source`, `no source given`.
Never mark a claim true. For every high-risk claim without a source the user confirms it, gives a source, or you soften or delete it.

## 6. Banned phrases (English)
Not in script, screen text, captions or post text, nor close variants:
1. Here's the thing
2. game-changer
3. Let's dive in
4. In today's fast-paced world
5. Buckle up
6. Nobody is talking about this
7. This changes everything
8. Unlock the power of
9. revolutionize / revolutionary
10. mind-blowing
11. It's not just X, it's Y
12. Imagine a world where
13. But wait, there's more
14. Let that sink in
15. The era of ___ is over
16. seamless / seamlessly
17. delve into
18. elevate your ___
19. In conclusion

Also remove in any language: "not X, but Y" contrasts used as filler; a question the next sentence answers for no reason; three adjectives in a row; announcing a reveal instead of showing it.
Write instead: the concrete fact. Name the tool, the number, what changed, and show it.

## 7. `script.md` layout

```markdown
# <title>
Language · Format · Genre · Target seconds · Word budget

## Hook options
1. [P] ... (recommended: why)

## Script
<paragraph per scene, spoken form>

## Scenes
| # | Spoken line | On screen | Visual |

## Claims to check
| # | Claim | Scene | Risk | Status | What to check |
```
