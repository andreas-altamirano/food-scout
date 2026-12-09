# Food Scout: instructions for any agent

Works in Claude Code, Codex, ChatGPT (Projects or Custom GPTs), Cursor, and anything else that reads AGENTS.md or lets you paste instructions.

Follow `skills/food-scout/SKILL.md` (same content, just ignore its front-matter). In short:

1. Take the user's card or bank statement CSVs.
2. Run `python3 scripts/parse_statements.py <files> --out visit_log.csv`.
3. Fix up the unclear merchants by looking them up.
4. Use `visit_log.csv` to answer "where did I go?" and "what do I visit most?"
5. Search the web for popular places within 15 miles that are not in the log, and recommend them with sources.

Rules: never repeat or store card/account numbers; never ask what the user ordered; say "not on your statements" instead of "never been"; be honest about weak evidence.

If you cannot run code (for example plain ChatGPT chat), read the CSV directly and follow the same cleaning rules in `scripts/parse_statements.py`: drop groceries, refunds and payments, merge name variants, label place types.
