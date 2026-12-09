#!/usr/bin/env python3
"""Precompute cached extraction results for the sample documents and test variants (the live-demo fallback
and the data behind the Portfolio view).

Default: uses the ground-truth extraction written by gen_samples.py (works offline).
With --live: calls Claude on Vertex AI for each document and stores that result instead (4 in parallel).

Run from the repo root:  .venv/bin/python scripts/build_cache.py [--live]
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app import llm  # noqa: E402
from app.main import DATA, doc_key, load_sheet  # noqa: E402
from app.parsing import parse_document  # noqa: E402
from app.redline import template_redlines  # noqa: E402
from app.rules import evaluate  # noqa: E402


def documents():
    for m in json.loads((DATA / "samples" / "manifest.json").read_text()):
        yield m["id"], m["label"], DATA / "samples" / m["file"]
    for p in sorted((DATA / "variants").glob("*.txt")):
        yield p.stem, "Variant " + p.stem.replace("_", " "), p


def build(item, live: bool):
    cid, label, path = item
    clauses = parse_document(path.name, path.read_bytes(), None)
    extraction = llm.extract_terms(clauses) if live else json.loads((DATA / "truth" / f"{cid}.json").read_text())
    sheet = load_sheet("DSBU")
    res = evaluate(extraction["terms"], sheet)
    payload = {
        "id": cid, "label": label, "filename": path.name, "doc_key": doc_key(clauses),
        "extraction_source": "claude-live" if live else "ground-truth",
        "extraction": extraction, "dsbu_result": res,
        "dsbu_redlines": template_redlines(res["deviations"], sheet),
    }
    (DATA / "cache" / f"{cid}.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    return cid, res["score"], res["band"]


def main(live: bool):
    (DATA / "cache").mkdir(exist_ok=True)
    items = list(documents())
    with ThreadPoolExecutor(max_workers=4 if live else 1) as ex:
        for cid, score, band in ex.map(lambda i: build(i, live), items):
            print(cid, score, band)


if __name__ == "__main__":
    main("--live" in sys.argv)
