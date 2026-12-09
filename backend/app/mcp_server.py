"""MCP server: lets Claude (desktop, web or any MCP client) call the terms checker as a connector.

Served at /mcp/<MCP_TOKEN> on the same service. The secret URL is the credential, so it works as a custom
connector without OAuth. For production this would sit behind Entra ID / OAuth instead.
"""
from __future__ import annotations

import os
import secrets
from contextlib import asynccontextmanager

import anyio
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from . import llm, rules
from .parsing import parse_document
from .redline import template_redlines
from .store import cache_by_id, cache_lookup, doc_key, load_sheet, manifest

MCP_TOKEN = os.environ.get("MCP_TOKEN", "")

mcp = FastMCP(
    "quote-terms-checker",
    instructions=("Checks equipment quotes and contracts against a business unit's standard terms. Use check_sample or "
                  "check_quote to get deviations, dollar impact, a 0-100 risk score and who must approve. Use "
                  "get_customer_account to see how the customer pays before recommending approval. All data is invented."),
    stateless_http=True, json_response=True, streamable_http_path="/",
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)

# Invented ERP data, standing in for a real ERP connector.
ACCOUNTS = {
    "pellmoor packaging group": {
        "customer": "Pellmoor Packaging Group", "credit_status": "watch", "days_sales_outstanding": 71,
        "contracted_terms_days": 45, "overdue_balance_usd": 186_000, "late_payments_last_12_months": 4,
        "average_discount_last_4_orders_pct": 11.0, "open_orders": 2, "lifetime_orders_usd": 9_800_000,
        "note": "Pays about 26 days later than contracted; repeatedly negotiates discount above standard."},
    "larkfield films ltd": {
        "customer": "Larkfield Films Ltd", "credit_status": "good", "days_sales_outstanding": 38,
        "contracted_terms_days": 45, "overdue_balance_usd": 0, "late_payments_last_12_months": 0,
        "average_discount_last_4_orders_pct": 4.5, "open_orders": 1, "lifetime_orders_usd": 6_400_000,
        "note": "Pays inside terms; discount close to standard."},
}


def _summary(result: dict, extra: dict | None = None) -> dict:
    out = {
        "business_unit": result["business_unit"], "risk_score": result["score"], "band": result["band"],
        "approval_level": result["band_approver"], "required_signoffs": result["required_signoffs"],
        "margin_given_away_usd": result["totals"]["margin_at_risk"],
        "advance_shortfall_usd": result["totals"]["advance_shortfall"],
        "deviations": [
            {"term": d["term"], "severity": d["severity"], "standard": d["standard"], "quoted": d["quoted"],
             "clause": d["clause_ref"], "page": d["page"], "dollar_impact_usd": d["dollar_impact"],
             "impact": d["impact_kind"], "signoff": d["function"]} for d in result["deviations"]],
    }
    out.update(extra or {})
    return out


def _extract_text(text: str) -> tuple[dict, str]:
    clauses = parse_document(None, None, text)
    if not clauses:
        raise ValueError("No text to check")
    cached = cache_lookup(doc_key(clauses))
    try:
        return llm.extract_terms(clauses), "live"
    except llm.LLMUnavailable:
        if cached:
            return cached["extraction"], "cached"
        raise


@mcp.tool()
async def check_sample(sample_id: str, business_unit: str = "DSBU") -> dict:
    """Check one of the built-in sample documents (instant). IDs: quote_a (clean), quote_b (moderate), quote_c
    (high risk email), tc_annex (contract terms), or v01_minor_discount ... v12_mixed. business_unit: DSBU, MAI or ETG."""
    c = cache_by_id(sample_id)
    if not c:
        known = [m["id"] for m in manifest()]
        raise ValueError(f"Unknown sample {sample_id!r}. Known: {known} and v01..v12 variants")
    res = rules.evaluate(c["extraction"]["terms"], load_sheet(business_unit))
    return _summary(res, {"document": c["label"], "customer": (c["extraction"].get("meta") or {}).get("customer"),
                          "other_concerns": [x["text"] for x in c["extraction"].get("other_concerns", [])]})


@mcp.tool()
async def check_quote(text: str, business_unit: str = "DSBU") -> dict:
    """Check pasted quote or contract text against a business unit's standard terms. Takes about 20 seconds because
    Claude reads the document. Returns risk score, band, approval level, sign-offs and each deviation with dollars."""
    ext, how = await anyio.to_thread.run_sync(_extract_text, text)
    res = rules.evaluate(ext["terms"], load_sheet(business_unit))
    return _summary(res, {"extraction": how, "other_concerns": [x["text"] for x in ext.get("other_concerns", [])]})


@mcp.tool()
async def draft_redlines(text: str, business_unit: str = "DSBU") -> list[dict]:
    """Draft replacement clause wording and a negotiation note for each deviation found in the pasted text."""
    ext, _ = await anyio.to_thread.run_sync(_extract_text, text)
    sheet = load_sheet(business_unit)
    res = rules.evaluate(ext["terms"], sheet)
    return [{"term": r["term"], "clause": r["clause_ref"], "original": r["original"], "replacement": r["replacement"],
             "negotiation_note": r["note"]} for r in template_redlines(res["deviations"], sheet)]


@mcp.tool()
async def get_terms_sheet(business_unit: str = "DSBU") -> dict:
    """The standard terms, tolerances and approvers for DSBU, MAI or ETG (invented values)."""
    return load_sheet(business_unit)


@mcp.tool()
async def get_customer_account(customer: str) -> dict:
    """Mock ERP connector: payment history and discount behaviour for a customer. Known demo customers: Pellmoor
    Packaging Group, Larkfield Films Ltd. Data is invented and stands in for a real ERP integration."""
    a = ACCOUNTS.get(customer.strip().lower())
    if not a:
        raise ValueError(f"No account found for {customer!r}. Demo customers: Pellmoor Packaging Group, Larkfield Films Ltd")
    return a


_mcp_app = mcp.streamable_http_app()


@asynccontextmanager
async def lifespan(_app):
    async with mcp.session_manager.run():
        yield


class McpGate:
    """ASGI wrapper: /mcp/<token>[/...] goes to the MCP app; a wrong token or no configured token is a 404."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith("/mcp"):
            parts = scope["path"].split("/", 3)  # ['', 'mcp', token, tail]
            tok = parts[2] if len(parts) > 2 else ""
            if MCP_TOKEN and secrets.compare_digest(tok, MCP_TOKEN):
                tail = "/" + (parts[3] if len(parts) > 3 else "")
                scope = dict(scope, path=tail, raw_path=tail.encode())
                return await _mcp_app(scope, receive, send)
            await send({"type": "http.response.start", "status": 404, "headers": [(b"content-type", b"text/plain")]})
            await send({"type": "http.response.body", "body": b"Not found"})
            return
        return await self.inner(scope, receive, send)
