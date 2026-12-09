import os, sys, csv, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import parse_statements as ps

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "sample", "sample_statement.csv")


def run(tmp):
    out = os.path.join(tmp, "log.csv")
    ps.main([SAMPLE, "--out", out])
    with open(out, newline="") as f:
        return list(csv.DictReader(f))


def test_groceries_and_payments_excluded():
    with tempfile.TemporaryDirectory() as t:
        names = {r["place"].lower() for r in run(t)}
        assert not any("trader" in n or "safeway" in n for n in names)
        assert not any("payment" in n for n in names)


def test_refund_dropped_and_names_cleaned():
    with tempfile.TemporaryDirectory() as t:
        rows = run(t)
        bb = [r for r in rows if "blue bottle" in r["place"].lower()]
        assert len(bb) == 3                      # 3 purchases, the +6.50 return is gone
        assert {r["place"] for r in bb} == {"Blue Bottle Coffee"}   # city suffix merged
        assert all(r["amount"] != "6.50" or r["date"] != "2026-11-18" for r in bb)
        assert any(r["place"] == "Blue Bottle Coffee" for r in bb)


def test_types():
    with tempfile.TemporaryDirectory() as t:
        kinds = {r["place"]: r["type"] for r in run(t)}
        assert kinds["Joe's Crab Shack"] == "restaurant"
        assert kinds["Thai House (via delivery)"] == "delivery"
        assert any(v == "delivery" for v in kinds.values())
        assert any(v == "unclear" for v in kinds.values())   # Marlowe & Sons: genuinely unknown


def test_merge_existing_has_no_duplicates():
    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, "log.csv")
        ps.main([SAMPLE, "--out", out])
        n1 = len(open(out).read().splitlines())
        ps.main([SAMPLE, "--out", out, "--existing", out])
        assert len(open(out).read().splitlines()) == n1
