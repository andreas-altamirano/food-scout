# Food Scout

**"Where did I eat that one time?"** Your card statements already know. Food Scout turns them into a searchable history of every restaurant, cafe, bar and bakery you've paid at, then finds popular places nearby you haven't tried.

No map pins to drop. No app to remember to open. You hand a statement to an AI agent and it does the rest.

## What it does

- Reads bank/card statement CSVs (columns auto-detected, multiple files and cards).
- Drops groceries (Trader Joe's), pharmacies, big-box stores, refunds and card payments.
- Cleans messy merchant names (`SQ *BLUE BOTTLE COFFEE #12 RIVERTON CA` becomes `Blue Bottle Coffee`) and merges duplicates.
- Labels places: restaurant, cafe, bakery, bar, delivery, or unclear (a human or the agent resolves those).
- Writes `visit_log.csv`: one row per place per day, with no card numbers, that an agent can search later.
- Agent step: web-searches for popular spots within 15 miles that aren't in your history.

## Try it in 30 seconds

```bash
python3 scripts/parse_statements.py sample/sample_statement.csv --out visit_log.csv
python3 -m pytest -q tests
```

Python 3 standard library only. Nothing to install to run it.

## Use it with an AI agent

| Where | How |
|---|---|
| Claude (skill) | Add `skills/food-scout/` as a skill, attach a statement, say "run food scout". |
| Claude Code / Codex / Cursor | Open this repo; the agent reads `AGENTS.md`. |
| ChatGPT | Put `AGENTS.md` in a Project's instructions or a Custom GPT and upload the CSV. |

## Privacy

Statements are sensitive. Run this on your own machine or in a chat you trust. The script never prints or saves card or account numbers, and `.gitignore` keeps real statements and logs out of the repo. Don't commit your own data.

## Honest limits

- A statement shows where, when and how much, not what you ordered.
- It misses cash, other people's cards, and meals others paid for.
- Delivery apps often hide the restaurant name.
- Type labels are keyword-based guesses; check the `confidence` column. Tune the word lists at the top of the script.
- "Popular nearby" comes from live web search by the agent, not from this script.

## Roadmap ideas

- Import saved places from Google Maps / Apple Maps exports
- Per-bank format presets
- MCP server so any agent can query the visit log directly
- Optional neighborhood and distance enrichment

## License

MIT
