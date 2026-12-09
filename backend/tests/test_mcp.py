import pytest
from fastapi.testclient import TestClient

TOKEN = "test-token-123"


@pytest.fixture(scope="module")
def client():
    # Module scope: the MCP session manager can only be started once per process.
    import app.mcp_server as m
    from app.main import app
    mp = pytest.MonkeyPatch()
    mp.setattr(m, "MCP_TOKEN", TOKEN)
    with TestClient(app, base_url="https://testserver") as c:  # context manager runs the lifespan
        yield c
    mp.undo()


HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def rpc(c, method, params=None, id_=1):
    r = c.post(f"/mcp/{TOKEN}/", headers=HEADERS, json={"jsonrpc": "2.0", "id": id_, "method": method, "params": params or {}})
    assert r.status_code == 200, r.text
    return r.json()["result"]


def payload(res):
    import json
    return res["structuredContent"] if "structuredContent" in res else json.loads(res["content"][0]["text"])


def init(c):
    rpc(c, "initialize", {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}})


def test_wrong_token_is_404(client):
    r = client.post("/mcp/nope/", headers=HEADERS, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 404


def test_tools_and_check_sample(client):
    init(client)
    names = {t["name"] for t in rpc(client, "tools/list")["tools"]}
    assert {"check_quote", "check_sample", "get_terms_sheet", "draft_redlines", "get_customer_account"} <= names
    res = rpc(client, "tools/call", {"name": "check_sample", "arguments": {"sample_id": "quote_c"}})
    data = payload(res)
    assert data["risk_score"] == 78 and data["band"] == "red" and data["advance_shortfall_usd"] == 480_000
    acct = rpc(client, "tools/call", {"name": "get_customer_account", "arguments": {"customer": "Pellmoor Packaging Group"}})
    assert payload(acct)["days_sales_outstanding"] == 71


def test_app_still_serves_api(client):
    assert client.get("/api/health").status_code == 200
