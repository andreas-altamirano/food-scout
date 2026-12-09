---
name: food-scout
description: Use when the user shares card or bank statements, or asks where they've eaten or had coffee, which places they visit most, where that place was, or which popular nearby spots they haven't tried.
---

# Food Scout

Turns card statements into a searchable history of every restaurant, cafe, bar and bakery the user has paid at, then suggests popular places they are missing.

The user may be a non-engineer. Use plain language, give honest opinions, and don't flatter. Never ask what the user ordered; statements can't show it.

## Steps

1. **Get statements.** CSV preferred, any number of months or cards. Do not make the user redact. Never repeat or store card or account numbers. If they attach a PDF, extract the transactions to a CSV with date, description, amount first.
2. **Run the script** from the repo root:
   `python3 scripts/parse_statements.py <statement.csv> [more.csv] --out visit_log.csv [--existing visit_log.csv]`
   It drops groceries/pharmacies/big-box stores, refunds and payments, cleans merchant names, merges duplicates, and prints most-visited places plus anything unclear. If the script can't run in this environment, do the same steps by hand.
3. **Resolve the unclear list.** Look up unfamiliar merchant names on the web; ask the user only about ones you still can't place. If you add a keyword rule, tell the user.
4. **Answer "where did I go?"** from the visit log: search by name, month, city or type. Include places in any city, because trips and Mumbai count.
5. **Suggest missing places** within 15 miles of the user's base (default: Emeryville, CA; ask if unknown):
   - Search the web at the time of the request; never rely on memory for what is open or popular.
   - Cross-check two sources, confirm the place is open, and give the neighborhood or distance.
   - Skip anything already in the log. Give 5 restaurants and 5 cafes, each with why it fits and the source.
   - Say when popularity looks like hype or evidence is thin.
6. **Report briefly:** top cafes, top restaurants, places to try, unclear charges. Deliver `visit_log.csv`.

## Limits to state plainly

- Statements miss cash, other people's cards, and meals someone else paid for: say "not on your statements", never "you've never been".
- Delivery charges often hide the restaurant name; they are labeled as delivery, not visits.
- Merchant names can be cryptic, so the type labels are best guesses (see the `confidence` column).
