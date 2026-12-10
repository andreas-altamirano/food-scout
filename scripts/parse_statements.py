#!/usr/bin/env python3
"""food-scout: turn card statement CSVs into a log of places you ate or drank at.

Usage:
    python3 scripts/parse_statements.py statement1.csv [statement2.csv ...] \
        --out visit_log.csv [--existing visit_log.csv]

What it does:
  1. Reads one or more bank/card CSV exports (columns are auto-detected).
  2. Drops refunds, card payments and groceries/pharmacies/big-box stores.
  3. Cleans merchant names and merges duplicates.
  4. Labels each charge: restaurant / cafe / bar / bakery / delivery / unclear.
  5. Writes a visit log (one row per place per day) and prints a summary.

It never writes card or account numbers anywhere. Standard library only.
"""
import argparse
import csv
import re
import sys
from collections import defaultdict
from datetime import datetime

# ---------- vocabulary (edit these lists to tune results) ----------

GROCERY = [
    "trader joe", "safeway", "whole foods", "wholefds", "costco", "target", "walmart",
    "lucky", "andronico", "berkeley bowl", "sprouts", "grocery outlet", "99 ranch",
    "nob hill", "raley", "kroger", "albertsons", "aldi", "winco", "foodmaxx",
    "smart & final", "cvs", "walgreens", "rite aid", "instacart", "amazon fresh",
    "bevmo", "total wine", "7-eleven", "7 eleven", "shell oil", "chevron", "arco",
    "mother's market", "new seasons", "heb", "h-e-b", "publix", "wegmans",
]
DELIVERY = ["doordash", "dd *", "uber eats", "ubereats", "grubhub", "postmates",
            "caviar", "seamless", "gopuff"]
NOT_FOOD_PREFIX = ["payment", "autopay", "thank you", "online payment", "interest charge",
                   "annual fee", "transfer", "atm ", "zelle", "venmo", "paypal inst",
                   "cash back", "statement credit"]

CAFE_WORDS = ["cafe", "café", "coffee", "espresso", "roaster", "roasting", "tea house",
              "teahouse", "boba", "starbucks", "peet", "blue bottle", "philz",
              "dutch bros", "sightglass", "ritual coffee", "verve", "la colombe"]
BAKERY_WORDS = ["bakery", "bake", "donut", "doughnut", "patisserie", "pastry",
                "croissant", "bagel", "creamery", "gelato", "ice cream", "dessert"]
BAR_WORDS = ["bar ", " bar", "brewing", "brewery", "taproom", "tavern", "pub",
             "winery", "wine bar", "cocktail", "saloon", "distill", "lounge"]
RESTAURANT_WORDS = [
    "restaurant", "kitchen", "grill", "pizza", "pizzeria", "taqueria", "taco", "burrito",
    "sushi", "ramen", "pho", "noodle", "thai", "indian", "curry", "tandoor", "biryani",
    "dosa", "bbq", "barbecue", "smokehouse", "steak", "burger", "diner", "bistro",
    "brasserie", "trattoria", "osteria", "cantina", "dim sum", "dumpling", "izakaya",
    "tapas", "deli", "eatery", "cookhouse", "shack", "chipotle", "mcdonald",
    "panera", "chick-fil-a", "in-n-out", "five guys", "shake shack", "subway",
    "panda express", "wingstop", "sweetgreen", "cava", "mediterranean", "falafel",
    "kebab", "grille", "tavern", "food truck", "poke", "bowl", "sandwich", "crab",
    "seafood", "oyster", "chaat", "mess", "dhaba", "thali", "udupi",
    "ristorante", "italian", "pasta", "chinese", "korean", "japanese", "vietnamese",
    "mexican", "cuisine", "brunch", "wok", "hotpot", "hot pot", "teppan", "cantonese",
]
# Bank category labels (Chase, Amex, Capital One, etc.)
CAT_FOOD = ["restaurant", "food & drink", "food and drink", "dining", "coffee", "bar & caf",
            "fast food", "bakery"]
CAT_GROCERY = ["grocer", "supermarket", "merchandise", "warehouse", "pharmacy", "gas",
               "fuel", "health care", "shopping"]

# Trailing city names to strip so "Blue Bottle Springfield" and "Blue Bottle" merge.
# Add your own cities here.
CITIES = ["springfield", "riverton", "fairview", "san francisco", "sf", "san jose", "los angeles", "san diego", "new york", "brooklyn", "chicago", "boston", "seattle", "austin", "denver", "london"]
# Add your own cities, one per line, in ~/.food_scout_cities (stays on your computer).
_mine = __import__("os").path.expanduser("~/.food_scout_cities")
if __import__("os").path.exists(_mine):
    CITIES += [c.strip().lower() for c in open(_mine) if c.strip()]
STORE_WORDS = r"\b(store|stor|location|loc)\b"

DATE_NAMES = ["transaction date", "trans date", "trans. date", "posting date", "post date",
              "date", "posted date", "booking date", "value date"]
DESC_NAMES = ["description", "merchant", "payee", "name", "details", "memo", "narration",
              "transaction description", "merchant name"]
AMT_NAMES = ["amount", "transaction amount", "amt"]
DEBIT_NAMES = ["debit", "withdrawal", "withdrawals", "money out", "paid out"]
CREDIT_NAMES = ["credit", "deposit", "deposits", "money in", "paid in"]
CAT_NAMES = ["category", "type of transaction", "merchant category"]

DATE_FORMATS = ["%m/%d/%Y", "%m/%d/%y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y",
                "%b %d, %Y", "%d %b %Y", "%m-%d-%Y", "%Y/%m/%d"]

LOG_FIELDS = ["date", "place", "type", "amount", "category_from_bank", "raw_description",
              "source_file", "confidence"]


def pick(header, names):
    """Find the first header whose lowercase name matches one of `names`."""
    low = {h.strip().lower(): h for h in header}
    for n in names:
        if n in low:
            return low[n]
    for n in names:  # looser pass: partial match
        for k, v in low.items():
            if n in k:
                return v
    return None


def parse_amount(s):
    if s is None:
        return None
    s = str(s).strip()
    if not s:
        return None
    neg = s.startswith("(") and s.endswith(")") or s.startswith("-") or s.endswith("-")
    s = re.sub(r"[^0-9.]", "", s)
    if not s:
        return None
    v = float(s)
    return -v if neg else v


def parse_date(s):
    s = (s or "").strip()
    for f in DATE_FORMATS:
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def clean_name(raw):
    """Turn 'SQ *BLUE BOTTLE COFFEE #123 RIVERTON CA' into 'Blue Bottle Coffee'."""
    s = raw.strip()
    s = re.sub(r"^(SQ|TST|SP|PY|DD|CKO|POS|PP|GGLPAY|APLPAY|PAYPAL)\s*\*\s*", "", s, flags=re.I)
    s = re.sub(r"^(POS (DEBIT|PURCHASE)|PURCHASE|DEBIT CARD PURCHASE|CHECKCARD \d+)\s*[- ]*", "", s, flags=re.I)
    s = re.sub(r"\b\d{3}[- ]?\d{3}[- ]?\d{4}\b", "", s)             # phone numbers
    s = re.sub(r"\b(www\.)?\S+\.(com|net|org)\b.*$", "", s, flags=re.I)  # urls
    s = re.sub(r"[#*]\s*\d+.*$", "", s)                              # store numbers and after
    s = re.sub(r"\s+[A-Z]{2}\s*\d{0,5}$", "", s)                     # trailing state / zip
    s = re.sub(r"\s+\d{4,}.*$", "", s)                               # long digit runs
    s = re.sub(r"\s{2,}", " ", s).strip(" -*,.")
    s = re.sub(STORE_WORDS, "", s, flags=re.I)
    for city in sorted(CITIES, key=len, reverse=True):      # longest first
        s = re.sub(r"\s+" + re.escape(city) + r"$", "", s, flags=re.I)
    s = re.sub(r"\s{2,}", " ", s).strip(" -*,.")
    if s.isupper() or s.islower():
        s = s.title()
        s = re.sub(r"'S\b", "'s", s)                        # Joe'S -> Joe's
    return s


def has_any(text, words):
    return any(w in text for w in words)


def classify(raw, category):
    """Return (type, confidence). type in: skip, grocery, delivery, cafe, bakery, bar, restaurant, unclear."""
    t = raw.lower()
    c = (category or "").lower()
    if has_any(t, NOT_FOOD_PREFIX):
        return "skip", "high"
    if has_any(t, DELIVERY):
        return "delivery", "high"
    if has_any(t, GROCERY):
        return "grocery", "high"
    if has_any(t, CAFE_WORDS):
        return "cafe", "high"
    if has_any(t, BAKERY_WORDS):
        return "bakery", "high"
    if has_any(t, BAR_WORDS):
        return "bar", "medium"
    if has_any(t, RESTAURANT_WORDS):
        return "restaurant", "high"
    if c and has_any(c, CAT_FOOD):
        return "restaurant", "medium"   # bank says it's food; we don't know which kind
    if c and has_any(c, CAT_GROCERY):
        return "grocery", "medium"
    return "unclear", "low"


def read_statement(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(f, dialect=dialect)
        header = reader.fieldnames or []
        d_col, s_col = pick(header, DATE_NAMES), pick(header, DESC_NAMES)
        a_col, db_col = pick(header, AMT_NAMES), pick(header, DEBIT_NAMES)
        cr_col, cat_col = pick(header, CREDIT_NAMES), pick(header, CAT_NAMES)
        if not d_col or not s_col or not (a_col or db_col):
            sys.exit(f"{path}: couldn't find date/description/amount columns. Found: {header}")
        rows = []
        for r in reader:
            date = parse_date(r.get(d_col))
            if not date:
                continue
            if db_col and not a_col:
                amt = parse_amount(r.get(db_col))
                credit = parse_amount(r.get(cr_col)) if cr_col else None
                if amt is None:
                    continue   # no debit on this row: it's a credit, skip
                rows.append((date, r.get(s_col, ""), abs(amt), (r.get(cat_col) if cat_col else "") or ""))
            else:
                amt = parse_amount(r.get(a_col))
                if amt is None:
                    continue
                rows.append((date, r.get(s_col, ""), amt, (r.get(cat_col) if cat_col else "") or ""))
        uses_debit_cols = bool(db_col and not a_col)
    return rows, uses_debit_cols


def purchases_only(rows, uses_debit_cols):
    """Banks disagree on sign. Treat the more common sign as 'purchase' and drop the rest (refunds/payments)."""
    if uses_debit_cols:
        return [r for r in rows if r[2] > 0]
    pos = sum(1 for r in rows if r[2] > 0)
    neg = sum(1 for r in rows if r[2] < 0)
    sign = 1 if pos >= neg else -1
    return [(d, s, abs(a), c) for d, s, a, c in rows if a * sign > 0]


def load_existing(path):
    out = []
    try:
        with open(path, newline="", encoding="utf-8") as f:
            out = list(csv.DictReader(f))
    except FileNotFoundError:
        pass
    return out


SHARE_FIELDS = ["place", "type", "visits", "first_month", "last_month"]


def write_share(path, by_place):
    """Write the minimal file that is safe to hand to a cloud agent.

    Deliberately contains NO amounts, NO exact dates, NO raw bank descriptions, and
    skips unclear and delivery rows (they can hide things you didn't mean to share).
    """
    rows = sorted(by_place.items(), key=lambda x: (-len(x[1]["days"]), x[0].lower()))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(SHARE_FIELDS)
        for name, p in rows:
            w.writerow([name, p["type"], len(p["days"]), p["first"][:7], p["last"][:7]])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("statements", nargs="+", help="one or more statement CSV files")
    ap.add_argument("--out", default="visit_log.csv")
    ap.add_argument("--existing", help="earlier visit_log.csv to merge into (no duplicate rows)")
    ap.add_argument("--min-year", type=int, help="ignore charges before this year")
    ap.add_argument("--share", metavar="PATH",
                    help="also write a privacy-safe file for sharing with a cloud agent: "
                         "place, type, visits, first/last month. No amounts, no raw bank text, "
                         "no unclear or delivery rows.")
    args = ap.parse_args(argv)

    log = load_existing(args.existing) if args.existing else []
    seen = {(r["date"], r["place"].lower(), r["amount"]) for r in log}
    skipped = defaultdict(int)

    for path in args.statements:
        rows, debit_cols = read_statement(path)
        for date, raw, amt, cat in purchases_only(rows, debit_cols):
            if args.min_year and date.year < args.min_year:
                continue
            kind, conf = classify(raw, cat)
            if kind in ("skip", "grocery"):
                skipped[kind] += 1
                continue
            place = clean_name(raw) or raw.strip()
            if kind == "delivery":
                m = re.search(r"\*\s*([A-Za-z][^0-9]{2,}?)\s*(\d|$)", raw)
                named = clean_name(m.group(1)) if m else ""
                place = f"{named} (via delivery)" if named else place
            key = (date.isoformat(), place.lower(), f"{amt:.2f}")
            if key in seen:
                continue
            seen.add(key)
            log.append({"date": date.isoformat(), "place": place, "type": kind,
                        "amount": f"{amt:.2f}", "category_from_bank": cat,
                        "raw_description": raw.strip(), "source_file": path.split("/")[-1],
                        "confidence": conf})

    log.sort(key=lambda r: (r["date"], r["place"]))
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(log)

    # ---- summary ----
    by_place = defaultdict(lambda: {"days": set(), "spend": 0.0, "type": "", "first": "", "last": ""})
    for r in log:
        if r["type"] in ("unclear", "delivery"):
            continue
        p = by_place[r["place"]]
        p["days"].add(r["date"])
        p["spend"] += float(r["amount"])
        p["type"] = r["type"]
        p["last"] = max(p["last"], r["date"])
        p["first"] = min(p["first"], r["date"]) if p["first"] else r["date"]
    print(f"\nWrote {len(log)} rows to {args.out}")
    print(f"Skipped: {skipped.get('grocery', 0)} grocery/pharmacy/big-box, {skipped.get('skip', 0)} payments/fees")
    for label, kinds in (("CAFES & BAKERIES", ("cafe", "bakery")),
                         ("RESTAURANTS & BARS", ("restaurant", "bar"))):
        print(f"\nMost visited {label} (distinct days):")
        top = sorted(((n, p) for n, p in by_place.items() if p["type"] in kinds),
                     key=lambda x: (-len(x[1]["days"]), -x[1]["spend"]))[:10]
        for n, p in top:
            print(f"  {len(p['days']):>3}x  ${p['spend']:>8.2f}  {n}  (last {p['last']})")
    if args.share:
        write_share(args.share, by_place)
        print(f"\nShare-safe file written to {args.share} (places, types, visit counts, months only)")
    unclear = sorted({r["place"] for r in log if r["type"] == "unclear"})
    if unclear:
        print(f"\nNeed your eyes ({len(unclear)} unclear merchants; check which are food):")
        for n in unclear[:25]:
            print("  -", n)
    deliv = [r for r in log if r["type"] == "delivery"]
    if deliv:
        print(f"\n{len(deliv)} delivery-app charges (the restaurant name only appears sometimes):")
        for n in sorted({r["place"] for r in deliv})[:15]:
            print("  -", n)


if __name__ == "__main__":
    main()
