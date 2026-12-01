# Finance and crypto videos

Applies to any video that shows prices, returns, markets, tokens, or talks about buying and selling. Styles: `styles/crypto-neon-chart.md`, `styles/market-terminal.md`.

## Disclaimer
- Put a short disclaimer in the post text and on the last frame whenever the content could read as advice. English: "Not investment advice. For information only." Turkish: "Yatırım tavsiyesi değildir. Yalnızca bilgi amaçlıdır."
- The user's own wording wins if they have one (Brand note).
- A disclaimer does not excuse a promise. See the next section.

## Never
- Promise or imply returns ("it will go to X", "guaranteed", "can't lose").
- Tell the viewer to buy or sell a named asset now, or give price targets as facts.
- Show a seed phrase or private key, real or fake. Show a wallet address only if it is public and the user approved it.
- Use pressure language ("last chance", "before it's too late").
- Present a forecast as a fact. Forecasts carry a "forecast" tag and a source.
- Show another person's trades or accounts without their consent.

## Sources for every number
- Every price, percentage, date or ranking has a named source, a period or timestamp, and the sample when relevant, visible on screen ("Source: <name>, <date and time>, <exchange or index>").
- Delayed data is labelled "delayed". Asking versus traded prices, median versus mean, and nominal versus inflation-adjusted values are labelled.
- Year-on-year change uses the same source and method for both years. Percentages carry a base period.
- Axes start at zero for bars; log scales are labelled; one chart makes one point.
- Build charts from a data file (CSV) that you keep in the project, not from numbers typed into the scene. Every figure on screen must match the file.
- Numbers the user did not supply and you cannot source stay out. Use "unverified" in the claim list rather than a guess.
- Tokens and exchanges are trademarks: use logos only from the user's licensed assets; otherwise a generic coin with ticker letters.

## Script habits
- Say what happened, with the figure and the date. Then say what is not known.
- Name the risk in one plain sentence when the story is about a gain.
- Past tense for data, conditional for scenarios ("if the rate stays, then ...").
- Mark mock data as mock at delivery if you used any.

## Check list before delivery (add to `qa.md` results)
| id | Check | Rule |
|---|---|---|
| F1 | source on screen | every data scene shows source and time |
| F2 | figures match the data file | spot-check at least 5 figures against the CSV |
| F3 | no promise, no call to act | script, captions and post text read once with this filter |
| F4 | disclaimer | present in the post text and on the last frame when needed |
| F5 | no secrets on screen | no seed words, keys, private addresses |
