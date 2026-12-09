# Quote terms checker (use case #7 demo)

A clickable demo that checks a quote or contract against standard terms. It flags discount, payment, warranty and
legal deviations, shows the dollar impact, scores the risk, names who has to approve, and drafts redlines.

**All data is invented.** Names (Norvane Extrusion Systems, Pellmoor Packaging Group) are fictional: check them
against real companies before using them with a client. The terms sheets are not Davis-Standard's.

## How it works
1. Parse the document into numbered clauses with page numbers (`backend/app/parsing.py`).
2. Claude on Vertex AI extracts terms as structured data with clause references (`llm.py`).
3. A deterministic rules engine compares them with the terms sheet and scores 0-100 (`rules.py`). No LLM in scoring.
4. Redlines come from a clause library, adapted by Claude when available (`redline.py`), and export as a tracked-changes .docx.

Score: minor 5, major 15, critical 30 per deviation, capped per category, plus a diminishing dollar-exposure bonus.
Any major or critical deviation floors the score at 25 (never green). 0-24 green, 25-59 amber, 60+ red.

## Run locally
```bash
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt
(cd frontend && npm install && npm run build)
cd backend && COOKIE_SECURE=0 DEMO_PASSCODE=demo ../.venv/bin/uvicorn app.main:app --port 8080   # http://localhost:8080
# front end dev server with hot reload: cd frontend && npm run dev (proxies /api to :8080)
```
Without Google credentials the live model is unavailable: samples use their saved results, and pasted or uploaded
copies of the samples fall back to the cache.

## Data pack and tests
```bash
.venv/bin/python scripts/gen_samples.py      # regenerate samples, variants, ground truth, answer key
.venv/bin/python scripts/build_cache.py      # rebuild cached results (add --live to use Claude)
cd backend && ../.venv/bin/python -m pytest  # rules, parser, API; RUN_LLM=1 adds the live catch-rate test
```
The saved sample results are the ground-truth extraction until `build_cache.py --live` is run with Vertex access.

## Deploy to GCP (project `davis-standard-poc`)
See the prerequisites at the top of `deploy/deploy.sh`, then `DEMO_PASSCODE='...' ./deploy/deploy.sh`.
Env vars: `DEMO_PASSCODE`, `COOKIE_SECRET` (Secret Manager), `GCP_PROJECT`, `CLAUDE_REGION`, `CLAUDE_MODEL`,
`DEMO_FORCE_CACHED=1` (always use saved results for known documents: the live-demo fallback).

## Demo scripts
Lead with business problems: cash up front, margin given away, review time. Skip jargon. Say "your delivery team" or
"IT" for his people, and "product engineering" for the warranty sign-off.

### 3 minutes (short slot)
1. The problem: "A 40-page quote goes out. Who catches the 14% discount and the 10% advance?"
2. Intake, "Try a sample", Quote C. Red, 78. Open the advance-payment card: $480K less cash up front. "View in document" lights up the clause.
3. Redlines: accept them and export the .docx (takes about 20 seconds to draft with Claude).
4. Portfolio tab, "Check the 16 sample quotes": totals for quotes caught, margin given away, cash shortfall, review time saved.
5. The ask: 5-10 real quotes per business unit under NDA, plus 30 minutes with each owner to baseline today's review time.

### Full version (with Omar and the technical team)
Add to the above:
- Standard terms tab: lower a threshold and watch the quote re-score. The business owns the rules.
- Switch the business unit to ETG: quote B goes from amber to green. Each unit has its own standards.
- Try sample A (green, auto-approve) and the contract T&C annex (same engine on contract terms).
- Portfolio, "Export for Fabric": a zip with `quote_checks` and `quote_deviations` as Parquet and CSV, ready to load into a Lakehouse as Delta tables.
- "How it runs for you" tab: the same app on Azure with Claude in Microsoft Foundry (`LLM_PROVIDER=foundry`), results in Fabric, MCP connectors to ERP/CRM/PLM.
- MCP connector in Claude: add a custom connector with the URL printed at the end of `deploy.sh` (`https://<service>/mcp/<token>`).
  Ask: "Check Pellmoor's latest quote (sample quote_c) against DSBU terms and tell me whether to approve it, given how they pay."
  Claude calls `check_sample` and `get_customer_account` (a mock ERP lookup with invented data) and recommends a decision.

## Confidentiality
The app must not contain anything from the customer's own material: no owner names, deck figures, budget numbers or
programme names. Keep it that way when editing. Terms sheets, names and numbers are all invented.

## Provider switch
`LLM_PROVIDER=vertex` (default, GCP) or `foundry` (Azure): set `FOUNDRY_RESOURCE` plus `FOUNDRY_API_KEY`, or use Entra ID
with `azure-identity` installed, and set `CLAUDE_MODEL` to the Foundry deployment name. The Foundry path is unit-tested
only for client construction: it has not been run against a real Azure resource.

Discount dollar impact is measured against the standard: 9 points over on $2.4M = $216K for quote C.
