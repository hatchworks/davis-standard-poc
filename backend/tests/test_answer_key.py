"""Evaluate against the hand-written answer key.

Offline (always runs): ground-truth extraction -> rules engine. Checks the rules and the parser.
Live (RUN_LLM=1):      document -> Claude on Vertex AI extraction -> rules engine. Reports catch rate and false flags.
"""
import json
import os
from pathlib import Path

import pytest
import yaml

from app import llm
from app.parsing import parse_document
from app.rules import evaluate

DATA = Path(__file__).resolve().parent.parent / "data"
KEY = yaml.safe_load((DATA / "answer_key.yaml").read_text())
SHEET = yaml.safe_load((DATA / "terms_sheets" / "dsbu.yaml").read_text())
MANIFEST = {m["id"]: m for m in json.loads((DATA / "samples" / "manifest.json").read_text())}

CASES = [(f"sample:{k}", k, v) for k, v in KEY["samples"].items()] + \
        [(f"variant:{k}", k, v) for k, v in KEY["variants"].items()]


def doc_path(case_id):
    if case_id in MANIFEST:
        return DATA / "samples" / MANIFEST[case_id]["file"]
    return DATA / "variants" / f"{case_id}.txt"


def truth(case_id):
    return json.loads((DATA / "truth" / f"{case_id}.json").read_text())


@pytest.mark.parametrize("label,case_id,expect", CASES, ids=[c[0] for c in CASES])
def test_rules_match_answer_key(label, case_id, expect):
    res = evaluate(truth(case_id)["terms"], SHEET)
    got = {d["id"] for d in res["deviations"]}
    assert got == set(expect["deviations"]), f"{label}: got {sorted(got)}"
    if "band" in expect:
        assert res["band"] == expect["band"]
    if "score" in expect:
        assert abs(res["score"] - expect["score"]) <= 2


@pytest.mark.parametrize("label,case_id,expect", CASES, ids=[c[0] for c in CASES])
def test_parser_finds_source_clauses(label, case_id, expect):
    p = doc_path(case_id)
    clauses = parse_document(p.name, p.read_bytes(), None)
    by = {c["ref"]: c for c in clauses}
    for k, rec in truth(case_id)["terms"].items():
        c = by.get(rec["clause_ref"])
        assert c and c["text"] == rec["source_text"] and c["page"] == rec["page"], k


@pytest.mark.skipif(os.environ.get("RUN_LLM") != "1", reason="set RUN_LLM=1 to call Claude on Vertex AI")
def test_live_extraction_catch_rate():
    caught = expected_total = false_flags = 0
    misses = []
    for label, case_id, expect in CASES:
        p = doc_path(case_id)
        clauses = parse_document(p.name, p.read_bytes(), None)
        ext = llm.extract_terms(clauses)
        got = {d["id"] for d in evaluate(ext["terms"], SHEET)["deviations"]}
        want = set(expect["deviations"])
        caught += len(got & want)
        expected_total += len(want)
        false_flags += len(got - want)
        if got != want:
            misses.append((label, sorted(want - got), sorted(got - want)))
    rate = caught / expected_total
    print(f"\ncatch rate {caught}/{expected_total} = {rate:.0%}; false flags {false_flags}")
    for m in misses:
        print("  diff", m)
    assert rate >= 0.9 and false_flags <= 2
