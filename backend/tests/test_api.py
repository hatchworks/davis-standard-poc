import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from app import llm
from app.main import app


@pytest.fixture()
def client(monkeypatch):
    # Never call the real model in unit tests.
    def boom(*a, **k):
        raise llm.LLMUnavailable("test")
    monkeypatch.setattr(llm, "extract_terms", boom)
    monkeypatch.setattr(llm, "complete_text", boom)
    c = TestClient(app, base_url="https://testserver")
    return c


def login(c):
    assert c.post("/api/auth", json={"passcode": "demo"}).status_code == 200


def test_gate(client):
    assert client.get("/api/samples").status_code == 401
    assert client.post("/api/auth", json={"passcode": "nope"}).status_code == 401
    login(client)
    assert client.get("/api/samples").status_code == 200


def test_sample_c_flow(client):
    login(client)
    r = client.post("/api/analyze", data={"sample_id": "quote_c", "bu": "DSBU"}).json()
    a = r["analysis"]
    assert a["score"] == 78 and a["band"] == "red"
    assert r["other_concerns"]
    sheet = client.get("/api/terms-sheets/DSBU").json()
    rl = client.post("/api/redlines", json={"deviations": a["deviations"], "sheet": sheet}).json()
    assert len(rl) == len(a["deviations"])
    for x in rl:
        x["status"] = "accepted"
    exp = {"result": a, "redlines": rl, "customer": r["customer"], "filename": r["filename"]}
    docx = client.post("/api/export?kind=docx", json=exp)
    assert docx.status_code == 200
    xml = zipfile.ZipFile(io.BytesIO(docx.content)).read("word/document.xml").decode()
    assert "<w:ins " in xml and "<w:del " in xml
    mail = client.post("/api/export?kind=email", json=exp).json()
    assert "78" in mail["subject"]
    # live threshold edit
    sheet["standards"]["advance_pct"]["standard"] = 10
    re_ = client.post("/api/rescore", json={"terms": r["extraction"]["terms"], "sheet": sheet}).json()
    assert re_["score"] < a["score"]


def test_pasted_text_falls_back_to_cache(client):
    login(client)
    from pathlib import Path
    text = (Path(__file__).resolve().parent.parent / "data/samples/quote_c_high_risk_email.txt").read_text(encoding="utf-8")
    r = client.post("/api/analyze", data={"text": text}).json()
    assert "cached" in r["source"] and r["analysis"]["score"] == 78


def test_unknown_document_without_model_is_502(client):
    login(client)
    r = client.post("/api/analyze", data={"text": "1.1 Discount of 3% off list."})
    assert r.status_code == 502


def test_portfolio_and_fabric_export(client):
    import csv, io, zipfile
    import pyarrow.parquet as pq
    login(client)
    p = client.post("/api/portfolio/sample", data={"bu": "DSBU"}).json()
    assert p["totals"]["checked"] == 16 and p["totals"]["margin_given_away"] >= 216_000
    ids = {r["id"]: r for r in p["rows"]}
    assert ids["quote_c"]["score"] == 78 and ids["quote_a"]["band"] == "green"
    # ETG changes the totals without a model call
    items = [{"id": i["id"], "label": i["label"], "filename": i["filename"], "customer": i["customer"],
              "terms": i["extraction"]["terms"]} for i in p["items"]]
    etg = client.post("/api/portfolio/score", json={"items": items, "bu": "ETG"}).json()
    assert etg["totals"] != p["totals"]
    z = client.post("/api/portfolio/export", json={"rows": p["rows"], "bu": "DSBU"})
    zf = zipfile.ZipFile(io.BytesIO(z.content))
    assert {"quote_checks.csv", "quote_checks.parquet", "quote_deviations.parquet", "schema.json", "README.txt"} <= set(zf.namelist())
    assert len(list(csv.DictReader(io.StringIO(zf.read("quote_checks.csv").decode())))) == 16
    t = pq.read_table(io.BytesIO(zf.read("quote_deviations.parquet")))
    assert t.num_rows == p["totals"]["deviations"]
