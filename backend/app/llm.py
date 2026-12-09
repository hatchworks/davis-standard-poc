"""Claude on Vertex AI. Authenticates with the Cloud Run service account (no API key)."""
from __future__ import annotations

import json
import os
from functools import lru_cache

from .parsing import clauses_to_prompt
from .rules import TERM_KEYS

PROJECT = os.environ.get("GCP_PROJECT", "davis-standard-poc")
REGION = os.environ.get("CLAUDE_REGION", "global")
MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")


class LLMUnavailable(RuntimeError):
    pass


PROVIDER = os.environ.get("LLM_PROVIDER", "vertex").lower()  # "vertex" (GCP demo) or "foundry" (Azure production path)


def build_client(provider: str | None = None):
    """Claude on Vertex AI (default) or Claude in Microsoft Foundry. Same app, same prompts."""
    provider = (provider or PROVIDER).lower()
    if provider == "foundry":
        from anthropic import AnthropicFoundry

        kwargs = {"resource": os.environ.get("FOUNDRY_RESOURCE")}
        if os.environ.get("FOUNDRY_API_KEY"):
            kwargs["api_key"] = os.environ["FOUNDRY_API_KEY"]
        else:  # Entra ID (managed identity or developer login)
            from azure.identity import DefaultAzureCredential, get_bearer_token_provider

            kwargs["azure_ad_token_provider"] = get_bearer_token_provider(
                DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default")
        return AnthropicFoundry(**kwargs)
    if provider != "vertex":
        raise ValueError(f"Unknown LLM_PROVIDER {provider!r}")
    from anthropic import AnthropicVertex

    # Local dev only: VERTEX_ACCESS_TOKEN=$(gcloud auth print-access-token). On Cloud Run the service account is used.
    return AnthropicVertex(region=REGION, project_id=PROJECT, access_token=os.environ.get("VERTEX_ACCESS_TOKEN") or None)


@lru_cache(maxsize=1)
def client():
    return build_client()


TERM_DOC = {
    "list_price_usd": "number. Equipment list price in USD",
    "discount_pct": "number. Percent discount off list price",
    "advance_pct": "number. Percent of price due with order (advance payment)",
    "retention_pct": "number. Percent of price held back / paid at commissioning or final acceptance",
    "net_days": "number. Invoice payment term in days",
    "payment_tied_to_acceptance": "boolean. Is any payment conditional on customer acceptance or sign-off?",
    "deemed_acceptance": "boolean. Is there a deemed-acceptance clause (accepted automatically after a period)?",
    "warranty_months_commissioning": "number. Warranty length in months measured from commissioning / start-up / installation",
    "warranty_months_shipment": "number. Warranty length in months measured from shipment / delivery",
    "warranty_labor_included": "boolean. Does the warranty cover labor / service costs?",
    "warranty_wear_parts_covered": "boolean. Are wear parts or consumables covered by warranty?",
    "warranty_screws_barrels_dies_covered": "boolean. Are screws, barrels or dies covered by warranty?",
    "output_guarantee": "boolean. Is there a guaranteed output / throughput?",
    "output_guarantee_has_tolerance": "boolean. Does the output guarantee state a tolerance and test conditions?",
    "ld_present": "boolean. Are liquidated damages (delay penalties) present?",
    "ld_cap_pct": "number or null. Cap on liquidated damages as percent of contract price; null if uncapped",
    "liability_cap_pct": "number or null. Overall liability cap as percent of contract price; null if none/uncapped",
    "consequential_excluded": "boolean. Are indirect/consequential damages excluded? false if included or silent-but-claimed",
    "incoterms": "string. Incoterm code such as EXW, FCA, FOB, DDP",
    "price_validity_days": "number. Days the quotation price is valid",
}

SYSTEM = (
    "You extract commercial terms from equipment quotes and contracts for a standard-terms checker. "
    "You are given the document split into clauses, each with a reference like [4.2] or [¶3] and a page number. "
    "Call record_terms exactly once. Rules: (1) Only report a term if the document states it or clearly implies it; "
    "omit terms the document is silent on, except liability_cap_pct and consequential_excluded, which you should report "
    "only if a related clause exists. (2) Normalise values: percents as plain numbers (14 not 0.14), durations in months or days, "
    "so 'two years from start-up' is warranty_months_commissioning = 24. (3) For every term give the clause_ref and page of "
    "the clause it came from and quote the clause text verbatim in source_text. (4) If the same term appears in several "
    "places, report the one most unfavourable to the seller. (5) Read the fine print: clauses buried in long paragraphs "
    "count. (6) Put anything commercially unusual that does not fit the term list (performance bonds, exclusivity, "
    "most-favoured-customer pricing, price-adjustment caps, and so on) in other_concerns."
)


def _schema() -> dict:
    value = {"type": ["number", "string", "boolean", "null"]}
    return {
        "type": "object",
        "properties": {
            "meta": {"type": "object", "properties": {
                "supplier": {"type": "string"}, "customer": {"type": "string"},
                "list_price_usd": {"type": ["number", "null"]}}},
            "terms": {"type": "array", "items": {"type": "object", "properties": {
                "term": {"type": "string", "enum": TERM_KEYS},
                "value": value,
                "clause_ref": {"type": "string"},
                "page": {"type": ["integer", "null"]},
                "source_text": {"type": "string"},
                "confidence": {"type": "number"},
            }, "required": ["term", "value", "clause_ref", "source_text"]}},
            "other_concerns": {"type": "array", "items": {"type": "object", "properties": {
                "text": {"type": "string"}, "clause_ref": {"type": "string"}, "source_text": {"type": "string"}},
                "required": ["text"]}},
        },
        "required": ["terms", "other_concerns"],
    }


def extract_terms(clauses: list[dict]) -> dict:
    """Call Claude and return {meta, terms: {key: record}, other_concerns}."""
    glossary = "\n".join(f"- {k}: {v}" for k, v in TERM_DOC.items())
    prompt = f"Terms to extract:\n{glossary}\n\nDocument clauses:\n{clauses_to_prompt(clauses)}"
    try:
        msg = client().messages.create(
            model=MODEL, max_tokens=4096, system=SYSTEM,
            tools=[{"name": "record_terms", "description": "Record the extracted terms.", "input_schema": _schema()}],
            tool_choice={"type": "auto"},
            messages=[{"role": "user", "content": prompt}],
        )
    except Exception as e:  # network, auth, model not enabled, quota
        raise LLMUnavailable(str(e)) from e
    raw = next((b.input for b in msg.content if getattr(b, "type", "") == "tool_use"), None)
    if raw is None:
        raise LLMUnavailable("model returned no tool call")
    return normalise(raw)


def normalise(raw: dict) -> dict:
    terms: dict = {}
    for t in raw.get("terms", []):
        k = t.get("term")
        if k in TERM_KEYS:
            terms[k] = {
                "value": t.get("value"), "clause_ref": t.get("clause_ref"), "page": t.get("page"),
                "source_text": t.get("source_text"), "confidence": t.get("confidence", 0.8),
            }
    return {"meta": raw.get("meta") or {}, "terms": terms, "other_concerns": raw.get("other_concerns") or []}


def complete_text(system: str, prompt: str, max_tokens: int = 4096) -> str:
    try:
        msg = client().messages.create(model=MODEL, max_tokens=max_tokens, system=system,
                                       messages=[{"role": "user", "content": prompt}])
    except Exception as e:
        raise LLMUnavailable(str(e)) from e
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


def parse_json_block(text: str):
    s = text.strip()
    if s.startswith("```"):
        s = s.strip("`")
        s = s[s.find("\n") + 1:] if "\n" in s else s
    return json.loads(s[s.find("["): s.rfind("]") + 1] if "[" in s else s)
