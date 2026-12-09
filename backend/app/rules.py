"""Deterministic rules engine. No LLM calls: the same terms and sheet always give the same score."""
from __future__ import annotations

import math
from typing import Any

TERM_KEYS = [
    "list_price_usd", "discount_pct", "advance_pct", "retention_pct", "net_days",
    "payment_tied_to_acceptance", "deemed_acceptance",
    "warranty_months_commissioning", "warranty_months_shipment",
    "warranty_labor_included", "warranty_wear_parts_covered",
    "warranty_screws_barrels_dies_covered", "output_guarantee", "output_guarantee_has_tolerance",
    "ld_present", "ld_cap_pct", "liability_cap_pct", "consequential_excluded",
    "incoterms", "price_validity_days",
]

CATEGORY_LABEL = {"commercial": "Commercial", "payment": "Payment", "warranty": "Warranty", "legal": "Legal"}


def _val(terms: dict, key: str) -> Any:
    rec = terms.get(key)
    if rec is None:
        return None
    return rec.get("value") if isinstance(rec, dict) else rec


def _num(terms: dict, key: str) -> float | None:
    v = _val(terms, key)
    if isinstance(v, bool) or v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _fmt(x: float) -> str:
    return f"{x:g}"


def evaluate(terms: dict, sheet: dict, list_price: float | None = None) -> dict:
    """Compare extracted terms with a terms sheet. Returns deviations, score, band, approvals."""
    s = sheet["standards"]
    sc = sheet["scoring"]
    if list_price is None:
        list_price = _num(terms, "list_price_usd")
    devs: list[dict] = []

    def add(key, label, category, severity, standard, quoted, rec_key, impact=None, impact_kind=None, fix=None):
        rec = terms.get(rec_key) or {}
        devs.append({
            "id": key, "term": label, "category": category, "severity": severity,
            "standard": standard, "quoted": quoted,
            "clause_ref": rec.get("clause_ref"), "page": rec.get("page"),
            "source_text": rec.get("source_text"),
            "dollar_impact": round(impact) if impact else None, "impact_kind": impact_kind,
            "function": sheet["approvers"]["function"][category],
            "points": sc["severity_points"][severity],
            "fix": fix or {},
        })

    # --- Discount ---
    d = _num(terms, "discount_pct")
    if d is not None:
        c = s["discount_pct"]
        if d > c["standard"]:
            sev = "critical" if d > c["red"] else ("minor" if d <= c["standard"] + c["minor_band"] else "major")
            impact = (d - c["standard"]) / 100 * list_price if list_price else None
            add("discount_pct", "Discount off list", "commercial", sev,
                f"up to {_fmt(c['standard'])}%", f"{_fmt(d)}%", "discount_pct", impact, "margin given away beyond standard")

    # --- Advance payment ---
    a = _num(terms, "advance_pct")
    if a is not None:
        c = s["advance_pct"]
        if a < c["standard"]:
            sev = "critical" if a < c["critical_below"] else "major"
            impact = (c["standard"] - a) / 100 * list_price if list_price else None
            add("advance_pct", "Advance payment", "payment", sev,
                f"{_fmt(c['standard'])}% with order", f"{_fmt(a)}% with order", "advance_pct", impact,
                "less cash up front than standard", {"gap": _fmt(c["standard"] - a)})

    r = _num(terms, "retention_pct")
    if r is not None and r > s["retention_pct"]["max"]:
        add("retention_pct", "Retention", "payment", "major",
            f"at most {_fmt(s['retention_pct']['max'])}%", f"{_fmt(r)}%", "retention_pct")

    n = _num(terms, "net_days")
    if n is not None and n > s["net_days"]["max"]:
        sev = "critical" if n > s["net_days"]["critical_above"] else "major"
        add("net_days", "Payment term", "payment", sev,
            f"net {_fmt(s['net_days']['max'])} days", f"net {_fmt(n)} days", "net_days")

    if s.get("deemed_acceptance_required") and _val(terms, "payment_tied_to_acceptance") is True \
            and not _val(terms, "deemed_acceptance"):
        add("deemed_acceptance", "Acceptance-linked payment", "payment", "major",
            "deemed-acceptance clause", "payment tied to acceptance, no deemed acceptance", "payment_tied_to_acceptance")

    # --- Warranty ---
    w = s["warranty"]
    wc, ws = _num(terms, "warranty_months_commissioning"), _num(terms, "warranty_months_shipment")
    over = []
    if wc is not None and wc > w["commissioning_months"]:
        over.append((wc, w["commissioning_months"], "from commissioning", "warranty_months_commissioning"))
    if ws is not None and ws > w["shipment_months"]:
        over.append((ws, w["shipment_months"], "from shipment", "warranty_months_shipment"))
    if over:
        q, std, basis, rk = max(over, key=lambda o: o[0] / o[1])
        sev = "critical" if q >= std * w["critical_multiple"] else "major"
        add("warranty_term", "Warranty term", "warranty", sev,
            f"{_fmt(w['commissioning_months'])} months from commissioning or {_fmt(w['shipment_months'])} from shipment, whichever first",
            f"{_fmt(q)} months {basis}", rk,
            fix={"warranty_c": _fmt(w["commissioning_months"]), "warranty_s": _fmt(w["shipment_months"])})
    if _val(terms, "warranty_labor_included") is True and not w["allow_labor"]:
        add("warranty_labor", "Warranty covers labor", "warranty", "major", "parts only", "labor included", "warranty_labor_included")
    if _val(terms, "warranty_wear_parts_covered") is True and not w["allow_wear_parts"]:
        add("warranty_wear_parts", "Warranty covers wear parts", "warranty", "major", "wear parts excluded", "wear parts covered", "warranty_wear_parts_covered")
    if _val(terms, "warranty_screws_barrels_dies_covered") is True and not w["allow_screws_barrels_dies"]:
        add("warranty_screws_barrels_dies", "Warranty covers screws, barrels or dies", "warranty", "critical",
            "screws, barrels and dies excluded", "screws, barrels or dies covered", "warranty_screws_barrels_dies_covered")
    if _val(terms, "output_guarantee") is True and w["output_guarantee_needs_tolerance"] \
            and not _val(terms, "output_guarantee_has_tolerance"):
        add("output_guarantee_tolerance", "Output guarantee without tolerance", "warranty", "major",
            "output guarantee with a stated tolerance", "no tolerance", "output_guarantee")

    # --- Legal (liquidated damages, liability, incoterms, validity) ---
    ld_cap = _num(terms, "ld_cap_pct")
    ld_present = _val(terms, "ld_present")
    if ld_present is True or ld_cap is not None:
        mx = s["ld_cap_pct"]["max"]
        if ld_cap is None:
            add("ld_cap", "Liquidated damages", "legal", "critical", f"capped at {_fmt(mx)}%", "uncapped", "ld_present", fix={"ld_cap": _fmt(mx)})
        elif ld_cap > mx:
            add("ld_cap", "Liquidated damages", "legal", "major", f"capped at {_fmt(mx)}%", f"capped at {_fmt(ld_cap)}%", "ld_cap_pct", fix={"ld_cap": _fmt(mx)})

    lc = _num(terms, "liability_cap_pct")
    if lc is None:
        add("liability_cap", "Limitation of liability", "legal", "critical",
            f"at most {_fmt(s['liability_cap_pct']['max'])}% of contract value", "uncapped or missing",
            "liability_cap_pct", fix={"liability": _fmt(s["liability_cap_pct"]["max"])})
    elif lc > s["liability_cap_pct"]["max"]:
        add("liability_cap", "Limitation of liability", "legal", "major",
            f"at most {_fmt(s['liability_cap_pct']['max'])}% of contract value", f"{_fmt(lc)}% of contract value",
            "liability_cap_pct", fix={"liability": _fmt(s["liability_cap_pct"]["max"])})

    if s["consequential_damages_must_be_excluded"] and _val(terms, "consequential_excluded") is not True:
        add("consequential_damages", "Consequential damages", "legal", "major",
            "excluded", "not excluded", "consequential_excluded")

    inc = _val(terms, "incoterms")
    if inc and str(inc).upper() not in s["incoterms_allowed"]:
        add("incoterms", "Incoterms", "legal", "minor", "/".join(s["incoterms_allowed"]), str(inc).upper(), "incoterms",
            fix={"incoterm": s["incoterms_allowed"][1] if len(s["incoterms_allowed"]) > 1 else s["incoterms_allowed"][0],
                 "incoterms_allowed": ", ".join(s["incoterms_allowed"])})
    pv = _num(terms, "price_validity_days")
    if pv is not None and pv > s["price_validity_days"]["max"]:
        add("price_validity", "Price validity", "legal", "minor",
            f"at most {_fmt(s['price_validity_days']['max'])} days", f"{_fmt(pv)} days", "price_validity_days",
            fix={"validity": _fmt(s["price_validity_days"]["max"])})

    return score(devs, sheet, list_price)


def score(devs: list[dict], sheet: dict, list_price: float | None) -> dict:
    sc = sheet["scoring"]
    sev_rank = {"minor": 1, "major": 2, "critical": 3}
    cat_pts: dict[str, int] = {}
    for d in devs:
        cat_pts[d["category"]] = cat_pts.get(d["category"], 0) + d["points"]
    capped = {c: min(p, sc["category_cap"][c]) for c, p in cat_pts.items()}
    base = sum(capped.values())
    exposure = sum(d["dollar_impact"] or 0 for d in devs)
    bonus = sc["exposure_bonus_max"] * (1 - math.exp(-exposure / sc["exposure_scale_usd"])) if exposure else 0.0
    total = base + bonus
    worst = max((d["severity"] for d in devs), key=lambda x: sev_rank[x], default=None)
    if worst in ("major", "critical"):
        total = max(total, sc["floor_for_major_or_critical"])
    total = min(100, round(total))
    band = "green" if total <= sc["green_max"] else ("amber" if total <= sc["amber_max"] else "red")
    ap = sheet["approvers"]
    signoffs: list[str] = []
    if band != "green":
        for d in devs:
            if d["function"] not in signoffs:
                signoffs.append(d["function"])
    return {
        "business_unit": sheet["business_unit"],
        "list_price_usd": list_price,
        "deviations": sorted(devs, key=lambda d: (-sev_rank[d["severity"]], d["category"])),
        "score": total,
        "band": band,
        "band_approver": ap["band"][band],
        "required_signoffs": signoffs,
        "worst_severity": worst,
        "score_breakdown": {
            "category_points": cat_pts, "category_capped": capped,
            "exposure_usd": exposure, "exposure_bonus": round(bonus, 1),
        },
        "totals": {
            "margin_at_risk": sum(d["dollar_impact"] or 0 for d in devs if d["id"] == "discount_pct"),
            "advance_shortfall": sum(d["dollar_impact"] or 0 for d in devs if d["id"] == "advance_pct"),
        },
    }
