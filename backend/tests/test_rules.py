import copy
import json
from pathlib import Path

import yaml

from app.rules import evaluate

DATA = Path(__file__).resolve().parent.parent / "data"


def sheet(bu="dsbu"):
    return yaml.safe_load((DATA / "terms_sheets" / f"{bu}.yaml").read_text())


def truth(name):
    return json.loads((DATA / "truth" / f"{name}.json").read_text())["terms"]


def ids(res):
    return {d["id"] for d in res["deviations"]}


def test_quote_a_green():
    r = evaluate(truth("quote_a"), sheet())
    assert r["score"] == 0 and r["band"] == "green" and r["band_approver"] == "Auto-approve"


def test_quote_b_amber_with_dollar_impact():
    r = evaluate(truth("quote_b"), sheet())
    assert r["band"] == "amber" and ids(r) == {"discount_pct", "net_days"}
    disc = next(d for d in r["deviations"] if d["id"] == "discount_pct")
    assert disc["dollar_impact"] == 72_000  # 3 points over the 5% standard on $2.4M


def test_quote_c_red_78_and_dollars():
    r = evaluate(truth("quote_c"), sheet())
    assert r["band"] == "red" and r["score"] == 78
    assert r["totals"]["margin_at_risk"] == 216_000
    assert r["totals"]["advance_shortfall"] == 480_000
    assert set(r["required_signoffs"]) >= {"Finance", "Legal", "Product engineering + VP", "Sales Director"}


def test_deterministic():
    t = truth("quote_c")
    assert evaluate(t, sheet()) == evaluate(copy.deepcopy(t), sheet())


def test_threshold_edit_rescores():
    s = sheet()
    base = evaluate(truth("quote_c"), s)["score"]
    s["standards"]["discount_pct"]["standard"] = 15
    s["standards"]["advance_pct"]["standard"] = 10
    assert evaluate(truth("quote_c"), s)["score"] < base


def test_business_unit_changes_result():
    t = truth("quote_b")
    assert evaluate(t, sheet("dsbu"))["band"] == "amber"
    assert evaluate(t, sheet("etg"))["band"] == "green"  # ETG allows net 60 and a 7% discount


def test_any_critical_is_at_least_amber():
    t = truth("quote_a")
    t["discount_pct"]["value"] = 11
    r = evaluate(t, sheet())
    assert r["band"] != "green" and r["score"] >= 25


def test_missing_liability_is_flagged_without_clause():
    r = evaluate({"liability_cap_pct": {"value": None}}, sheet())
    assert "liability_cap" in ids(r)
