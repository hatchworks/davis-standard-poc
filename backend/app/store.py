"""Shared data access: terms sheets, sample manifest and cached extractions."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml
from fastapi import HTTPException

DATA = Path(__file__).resolve().parent.parent / "data"
BUSINESS_UNITS = ("dsbu", "mai", "etg")


def load_sheet(bu: str) -> dict:
    if bu.lower() not in BUSINESS_UNITS:
        raise HTTPException(404, f"Unknown business unit {bu}")
    return yaml.safe_load((DATA / "terms_sheets" / f"{bu.lower()}.yaml").read_text())


def manifest() -> list[dict]:
    return json.loads((DATA / "samples" / "manifest.json").read_text())


def doc_key(clauses: list[dict]) -> str:
    return hashlib.sha256("\n".join(f"{c['ref']}|{c['text']}" for c in clauses).encode()).hexdigest()[:16]


def cache_lookup(key: str) -> dict | None:
    d = DATA / "cache"
    for f in d.glob("*.json") if d.exists() else []:
        j = json.loads(f.read_text())
        if j.get("doc_key") == key:
            return j
    return None


def cache_by_id(cid: str) -> dict | None:
    f = DATA / "cache" / f"{cid}.json"
    return json.loads(f.read_text()) if f.exists() else None
