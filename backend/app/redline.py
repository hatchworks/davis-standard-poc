"""Redline drafting: replacement wording from the clause library plus a negotiation note per deviation.
Claude adapts the wording to the quote when available; the library text is the fallback."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from . import llm

LIB = yaml.safe_load((Path(__file__).resolve().parent.parent / "data" / "clause_library.yaml").read_text())


def _params(dev: dict, sheet: dict) -> dict:
    s = sheet["standards"]
    p = {
        "discount": f"{s['discount_pct']['standard']:g}", "advance": f"{s['advance_pct']['standard']:g}",
        "retention": f"{s['retention_pct']['max']:g}", "net_days": f"{s['net_days']['max']:g}",
        "warranty_c": f"{s['warranty']['commissioning_months']:g}", "warranty_s": f"{s['warranty']['shipment_months']:g}",
        "ld_cap": f"{s['ld_cap_pct']['max']:g}", "liability": f"{s['liability_cap_pct']['max']:g}",
        "validity": f"{s['price_validity_days']['max']:g}",
        "incoterm": s["incoterms_allowed"][1] if len(s["incoterms_allowed"]) > 1 else s["incoterms_allowed"][0],
        "incoterms_allowed": ", ".join(s["incoterms_allowed"]), "gap": "",
    }
    p.update(dev.get("fix") or {})
    return p


def template_redlines(devs: list[dict], sheet: dict) -> list[dict]:
    out = []
    for d in devs:
        lib = LIB.get(d["id"])
        if not lib:
            continue
        p = _params(d, sheet)
        out.append({
            "id": f"rl-{d['id']}", "deviation_id": d["id"], "term": d["term"], "severity": d["severity"],
            "clause_ref": d.get("clause_ref"), "page": d.get("page"),
            "original": d.get("source_text") or "",
            "replacement": lib["clause"].format(**p), "note": lib["note"].format(**p),
            "status": "pending", "drafted_by": "clause library",
        })
    return out


def draft_redlines(devs: list[dict], sheet: dict, use_llm: bool = True) -> list[dict]:
    reds = template_redlines(devs, sheet)
    if not use_llm or not reds:
        return reds
    payload = [{"id": r["id"], "term": r["term"], "quoted_clause": r["original"], "library_wording": r["replacement"],
                "library_note": r["note"]} for r in reds]
    system = ("You are a contracts assistant for an equipment manufacturer's sales team. For each item, rewrite the "
              "library wording so it fits the quoted clause's style and numbering while keeping its meaning exactly "
              "(same numbers). Write a one or two sentence negotiation note for the salesperson that suggests a trade "
              "where sensible. Return only a JSON array of {\"id\", \"replacement\", \"note\"}.")
    try:
        text = llm.complete_text(system, json.dumps(payload, ensure_ascii=False))
        by_id = {x["id"]: x for x in llm.parse_json_block(text)}
    except Exception:
        return reds
    for r in reds:
        x = by_id.get(r["id"])
        if x and x.get("replacement"):
            r["replacement"], r["note"], r["drafted_by"] = x["replacement"], x.get("note") or r["note"], "Claude + clause library"
    return reds


def summary_email(result: dict, redlines: list[dict], customer: str | None, filename: str | None) -> dict:
    band = result["band"].upper()
    lines = [
        f"Subject: Approval needed - quote for {customer or 'customer'} - risk {result['score']} ({band})",
        "",
        f"To: {result['band_approver']}",
        "",
        f"The terms checker scored this quote {result['score']} of 100 ({band}) against the {result['business_unit']} standard terms.",
        "",
    ]
    t = result["totals"]
    if t["margin_at_risk"]:
        lines.append(f"- Margin given away beyond standard discount: ${t['margin_at_risk']:,.0f}")
    if t["advance_shortfall"]:
        lines.append(f"- Advance payment below standard: ${t['advance_shortfall']:,.0f} less cash up front")
    lines += ["", "Deviations:"]
    for d in result["deviations"]:
        loc = f" (clause {d['clause_ref']})" if d.get("clause_ref") else ""
        lines.append(f"- [{d['severity'].upper()}] {d['term']}: standard {d['standard']}, quoted {d['quoted']}{loc}. Sign-off: {d['function']}")
    if result["required_signoffs"]:
        lines += ["", "Required sign-offs: " + ", ".join(result["required_signoffs"])]
    acc = [r for r in redlines if r.get("status") == "accepted"]
    lines += ["", f"{len(acc)} redline(s) accepted and attached as a tracked-changes document." if acc
              else "No redlines have been accepted yet."]
    for r in acc:
        lines.append(f"- {r['term']}: {r['note']}")
    lines += ["", "This is a demo using invented data."]
    return {"subject": lines[0].replace("Subject: ", ""), "body": "\n".join(lines[2:])}
