"""Batch view: score many documents and export the results as Fabric-ready tables."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from . import rules

DATA = Path(__file__).resolve().parent.parent / "data"

DEV_COLS = ["check_id", "term", "category", "severity", "standard", "quoted", "clause_ref", "page",
            "dollar_impact_usd", "signoff"]
CHECK_COLS = ["check_id", "checked_at", "business_unit", "document", "customer", "score", "band", "approver",
              "margin_given_away_usd", "advance_shortfall_usd", "deviation_count"]
SCHEMA = {
    "quote_checks": {
        "check_id": "string", "checked_at": "timestamp (UTC)", "business_unit": "string", "document": "string",
        "customer": "string", "score": "int", "band": "string", "approver": "string",
        "margin_given_away_usd": "double", "advance_shortfall_usd": "double", "deviation_count": "int"},
    "quote_deviations": {
        "check_id": "string (joins to quote_checks)", "term": "string", "category": "string", "severity": "string",
        "standard": "string", "quoted": "string", "clause_ref": "string", "page": "int",
        "dollar_impact_usd": "double", "signoff": "string"},
}


def cached_items() -> list[dict]:
    """All documents with a saved extraction (samples and variants), with their clauses."""
    from .parsing import parse_document

    items = []
    for f in sorted((DATA / "cache").glob("*.json")):
        c = json.loads(f.read_text())
        src = DATA / "samples" / c["filename"]
        if not src.exists():
            src = DATA / "variants" / c["filename"]
        clauses = parse_document(src.name, src.read_bytes(), None)
        items.append(make_item(c["id"], c["label"], c["filename"], "cached result", clauses, c["extraction"]))
    order = {"quote_a": 0, "quote_b": 1, "quote_c": 2, "tc_annex": 3}
    return sorted(items, key=lambda i: (order.get(i["id"], 9), i["id"]))


def make_item(id_: str, label: str, filename: str | None, source: str, clauses: list[dict], extraction: dict) -> dict:
    return {"id": id_, "label": label, "filename": filename, "source": source, "clauses": clauses,
            "extraction": extraction, "customer": (extraction.get("meta") or {}).get("customer"),
            "supplier": (extraction.get("meta") or {}).get("supplier")}


def score_row(item_id: str, label: str, filename: str | None, customer: str | None, terms: dict, sheet: dict) -> dict:
    res = rules.evaluate(terms, sheet)
    return {
        "id": item_id, "label": label, "filename": filename, "customer": customer,
        "score": res["score"], "band": res["band"], "approver": res["band_approver"],
        "signoffs": res["required_signoffs"], "deviation_count": len(res["deviations"]),
        "margin_given_away": res["totals"]["margin_at_risk"], "advance_shortfall": res["totals"]["advance_shortfall"],
        "deviations": res["deviations"],
    }


def totals(rows: list[dict]) -> dict:
    return {
        "checked": len(rows),
        "auto_approved": sum(r["band"] == "green" for r in rows),
        "need_approval": sum(r["band"] != "green" for r in rows),
        "red": sum(r["band"] == "red" for r in rows),
        "margin_given_away": sum(r["margin_given_away"] for r in rows),
        "advance_shortfall": sum(r["advance_shortfall"] for r in rows),
        "deviations": sum(r["deviation_count"] for r in rows),
    }


def _check_id(row: dict, bu: str, stamp: str) -> str:
    return hashlib.sha1(f"{row['id']}|{bu}|{stamp}".encode()).hexdigest()[:12]


def build_tables(rows: list[dict], bu: str) -> tuple[list[dict], list[dict]]:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    stamp = now.isoformat()
    checks, devs = [], []
    for r in rows:
        cid = _check_id(r, bu, stamp)
        checks.append({
            "check_id": cid, "checked_at": now, "business_unit": bu, "document": r["filename"] or r["label"],
            "customer": r["customer"], "score": r["score"], "band": r["band"], "approver": r["approver"],
            "margin_given_away_usd": float(r["margin_given_away"]), "advance_shortfall_usd": float(r["advance_shortfall"]),
            "deviation_count": r["deviation_count"]})
        for d in r["deviations"]:
            devs.append({
                "check_id": cid, "term": d["term"], "category": d["category"], "severity": d["severity"],
                "standard": d["standard"], "quoted": d["quoted"], "clause_ref": d.get("clause_ref"),
                "page": d.get("page"), "dollar_impact_usd": float(d["dollar_impact"]) if d.get("dollar_impact") else None,
                "signoff": d["function"]})
    return checks, devs


README = """Quote terms checker - results export (demo data, invented)

Two tables, each as CSV and Parquet. check_id joins quote_deviations to quote_checks.

Load into a Microsoft Fabric Lakehouse:
  1. Upload the .parquet files to the Lakehouse 'Files' area.
  2. In a notebook:
       for t in ["quote_checks", "quote_deviations"]:
           spark.read.parquet(f"Files/{t}.parquet").write.format("delta").mode("append").saveAsTable(t)
  3. Build a Power BI semantic model on the two Delta tables (join on check_id).
In production the same writes happen automatically after each check, so the tables are a live feed.
"""


def export_zip(rows: list[dict], bu: str) -> bytes:
    import pyarrow as pa
    import pyarrow.parquet as pq

    checks, devs = build_tables(rows, bu)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, cols, data in (("quote_checks", CHECK_COLS, checks), ("quote_deviations", DEV_COLS, devs)):
            s = io.StringIO()
            w = csv.DictWriter(s, fieldnames=cols)
            w.writeheader()
            for r in data:
                w.writerow({k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in r.items()})
            z.writestr(f"{name}.csv", s.getvalue())
            pf = io.BytesIO()
            table = pa.Table.from_pylist(data, schema=_pa_schema(pa, name)) if data else pa.table(
                {c: pa.array([], type=_pa_schema(pa, name).field(c).type) for c in cols})
            pq.write_table(table, pf)
            z.writestr(f"{name}.parquet", pf.getvalue())
        z.writestr("schema.json", json.dumps(SCHEMA, indent=2))
        z.writestr("README.txt", README)
    return buf.getvalue()


def _pa_schema(pa, name: str):
    if name == "quote_checks":
        return pa.schema([
            ("check_id", pa.string()), ("checked_at", pa.timestamp("s", tz="UTC")), ("business_unit", pa.string()),
            ("document", pa.string()), ("customer", pa.string()), ("score", pa.int32()), ("band", pa.string()),
            ("approver", pa.string()), ("margin_given_away_usd", pa.float64()), ("advance_shortfall_usd", pa.float64()),
            ("deviation_count", pa.int32())])
    return pa.schema([
        ("check_id", pa.string()), ("term", pa.string()), ("category", pa.string()), ("severity", pa.string()),
        ("standard", pa.string()), ("quoted", pa.string()), ("clause_ref", pa.string()), ("page", pa.int32()),
        ("dollar_impact_usd", pa.float64()), ("signoff", pa.string())])
