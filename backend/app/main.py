from __future__ import annotations

import hashlib
import json
import os
import secrets
from pathlib import Path
from typing import Any

import yaml
from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from itsdangerous import BadSignature, TimestampSigner
from pydantic import BaseModel

from concurrent.futures import ThreadPoolExecutor

from . import llm, portfolio, rules
from .store import DATA, cache_lookup, doc_key, load_sheet, manifest  # noqa: F401
from .export import build_redline_docx
from .parsing import parse_document
from .redline import draft_redlines, summary_email

BASE = Path(__file__).resolve().parent.parent
FRONTEND = Path(os.environ.get("FRONTEND_DIR", BASE.parent / "frontend" / "dist"))

PASSCODE = os.environ.get("DEMO_PASSCODE", "demo")
SIGNER = TimestampSigner(os.environ.get("COOKIE_SECRET") or secrets.token_hex(16))
COOKIE = "dsp_auth"
COOKIE_MAX_AGE = 60 * 60 * 12
OPEN_API = {"/api/auth", "/api/health"}
FORCE_CACHED = os.environ.get("DEMO_FORCE_CACHED") == "1"

from . import mcp_server  # noqa: E402

app = FastAPI(title="Quote terms checker (demo, invented data)", lifespan=mcp_server.lifespan)


# ---------------------------------------------------------------- data helpers
# ---------------------------------------------------------------- auth
@app.middleware("http")
async def passcode_gate(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api") and path not in OPEN_API:
        tok = request.cookies.get(COOKIE)
        try:
            if not tok:
                raise BadSignature("missing")
            SIGNER.unsign(tok, max_age=COOKIE_MAX_AGE)
        except BadSignature:
            return JSONResponse({"detail": "passcode required"}, status_code=401)
    return await call_next(request)


class AuthBody(BaseModel):
    passcode: str


@app.post("/api/auth")
def auth(body: AuthBody, response: Response):
    if not secrets.compare_digest(body.passcode.strip(), PASSCODE):
        raise HTTPException(401, "Wrong passcode")
    response.set_cookie(COOKIE, SIGNER.sign("ok").decode(), max_age=COOKIE_MAX_AGE, httponly=True, samesite="lax",
                        secure=os.environ.get("COOKIE_SECURE", "1") == "1")
    return {"ok": True}


@app.get("/api/health")
def health():
    return {"ok": True, "provider": llm.PROVIDER, "model": llm.MODEL, "region": llm.REGION, "project": llm.PROJECT}


@app.get("/api/session")
def session():
    return {"ok": True}


# ---------------------------------------------------------------- reference data
@app.get("/api/samples")
def samples():
    return manifest()


@app.get("/api/terms-sheets")
def terms_sheets():
    return [{"business_unit": b, "label": load_sheet(b)["label"]} for b in ("DSBU", "MAI", "ETG")]


@app.get("/api/terms-sheets/{bu}")
def terms_sheet(bu: str):
    return load_sheet(bu)


# ---------------------------------------------------------------- analyze
def analysis_payload(clauses, extraction, sheet, filename, source, list_price=None):
    result = rules.evaluate(extraction["terms"], sheet, list_price)
    return {
        "filename": filename, "source": source,
        "clauses": clauses, "extraction": extraction,
        "other_concerns": extraction.get("other_concerns", []),
        "customer": (extraction.get("meta") or {}).get("customer"),
        "supplier": (extraction.get("meta") or {}).get("supplier"),
        "analysis": result,
    }


@app.post("/api/analyze")
async def analyze(
    file: UploadFile | None = File(None),
    text: str | None = Form(None),
    sample_id: str | None = Form(None),
    bu: str = Form("DSBU"),
    live: bool = Form(False),
    list_price: float | None = Form(None),
):
    sheet = load_sheet(bu)
    filename = None
    if sample_id:
        m = next((s for s in manifest() if s["id"] == sample_id), None)
        if not m:
            raise HTTPException(404, "Unknown sample")
        filename = m["file"]
        clauses = parse_document(filename, (DATA / "samples" / filename).read_bytes(), None)
    elif file is not None:
        filename = file.filename
        clauses = parse_document(filename, await file.read(), None)
    elif text and text.strip():
        filename = "pasted-text"
        clauses = parse_document(None, None, text)
    else:
        raise HTTPException(400, "Provide a file, pasted text or a sample")
    if not clauses:
        raise HTTPException(422, "Could not read any text from the document")

    key = doc_key(clauses)
    cached = cache_lookup(key)
    use_cache_first = cached is not None and (FORCE_CACHED or (sample_id and not live))
    if use_cache_first:
        return analysis_payload(clauses, cached["extraction"], sheet, filename, "cached result", list_price)
    try:
        extraction = llm.extract_terms(clauses)
        source = "live: Claude on Vertex AI"
    except llm.LLMUnavailable as e:
        if cached:
            return analysis_payload(clauses, cached["extraction"], sheet, filename,
                                    "cached result (live model unavailable)", list_price)
        raise HTTPException(502, f"The language model is unavailable and there is no cached result: {e}")
    return analysis_payload(clauses, extraction, sheet, filename, source, list_price)


class RescoreBody(BaseModel):
    terms: dict[str, Any]
    sheet: dict[str, Any] | None = None
    bu: str | None = None
    list_price_usd: float | None = None


@app.post("/api/rescore")
def rescore(body: RescoreBody):
    sheet = body.sheet or load_sheet(body.bu or "DSBU")
    return rules.evaluate(body.terms, sheet, body.list_price_usd)


class RedlineBody(BaseModel):
    deviations: list[dict[str, Any]]
    sheet: dict[str, Any]
    use_llm: bool = True


@app.post("/api/redlines")
def redlines(body: RedlineBody):
    return draft_redlines(body.deviations, body.sheet, body.use_llm)


class ExportBody(BaseModel):
    result: dict[str, Any]
    redlines: list[dict[str, Any]]
    customer: str | None = None
    filename: str | None = None


@app.post("/api/export")
def export(body: ExportBody, kind: str = "docx"):
    if kind == "email":
        return summary_email(body.result, body.redlines, body.customer, body.filename)
    data = build_redline_docx(body.result, body.redlines, body.customer, body.filename)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": 'attachment; filename="redlines.docx"'})


# ---------------------------------------------------------------- portfolio
class PortfolioScoreBody(BaseModel):
    items: list[dict[str, Any]]  # each: {id, label, filename, customer, terms}
    bu: str | None = None
    sheet: dict[str, Any] | None = None


def _portfolio_response(items: list[dict], sheet: dict) -> dict:
    rows = [portfolio.score_row(i["id"], i["label"], i.get("filename"), i.get("customer"),
                                i["extraction"]["terms"], sheet) for i in items]
    return {"items": items, "rows": rows, "totals": portfolio.totals(rows)}


@app.post("/api/portfolio/sample")
def portfolio_sample(bu: str = Form("DSBU")):
    return _portfolio_response(portfolio.cached_items(), load_sheet(bu))


@app.post("/api/portfolio/upload")
async def portfolio_upload(files: list[UploadFile] = File(...), bu: str = Form("DSBU")):
    if len(files) > 10:
        raise HTTPException(400, "Up to 10 files at a time")
    sheet = load_sheet(bu)
    blobs = [(f.filename, await f.read()) for f in files]

    def one(idx_blob):
        i, (name, data) = idx_blob
        clauses = parse_document(name, data, None)
        if not clauses:
            return None
        cached = cache_lookup(doc_key(clauses))
        try:
            ext, src = llm.extract_terms(clauses), "live: Claude on Vertex AI"
        except llm.LLMUnavailable:
            if not cached:
                return None
            ext, src = cached["extraction"], "cached result (live model unavailable)"
        return portfolio.make_item(f"upload-{i}", name, name, src, clauses, ext)

    with ThreadPoolExecutor(max_workers=5) as ex:
        items = [x for x in ex.map(one, enumerate(blobs)) if x]
    if not items:
        raise HTTPException(502, "No document could be read and the model is unavailable")
    return _portfolio_response(items, sheet)


@app.post("/api/portfolio/score")
def portfolio_score(body: PortfolioScoreBody):
    sheet = body.sheet or load_sheet(body.bu or "DSBU")
    rows = [portfolio.score_row(i["id"], i["label"], i.get("filename"), i.get("customer"), i["terms"], sheet)
            for i in body.items]
    return {"rows": rows, "totals": portfolio.totals(rows)}


class PortfolioExportBody(BaseModel):
    rows: list[dict[str, Any]]
    bu: str = "DSBU"


@app.post("/api/portfolio/export")
def portfolio_export(body: PortfolioExportBody):
    return Response(portfolio.export_zip(body.rows, body.bu), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="quote_checks_fabric.zip"'})


# ---------------------------------------------------------------- static SPA
if FRONTEND.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = FRONTEND / path
        if path and f.is_file() and FRONTEND in f.resolve().parents:
            return FileResponse(f)
        return FileResponse(FRONTEND / "index.html")


# The MCP connector lives outside the passcode gate: its secret URL is the credential.
fastapi_app = app
app = mcp_server.McpGate(fastapi_app)
