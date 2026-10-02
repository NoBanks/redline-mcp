"""Tests for redline-mcp server tools.

All tests call the module-level list_tools / call_tool functions directly.
No real network access: respx mocks httpx, monkeypatch sets env vars.
"""

import base64
import json

import httpx
import pytest
import respx

from redline_mcp.server import call_tool, list_tools

API_BASE = "https://redline.nohumannearby.com"
FAKE_KEY = "nhn_test_key"


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("REDLINE_API_KEY", FAKE_KEY)
    monkeypatch.delenv("REDLINE_API_BASE", raising=False)
    yield


def parse(result):
    assert len(result) == 1
    return json.loads(result[0].text)


@pytest.mark.asyncio
async def test_four_tools_registered():
    tools = await list_tools()
    names = [t.name for t in tools]
    assert names == [
        "analyze_contract",
        "list_analyses",
        "get_analysis",
        "get_usage",
    ]
    for tool in tools:
        assert tool.inputSchema["type"] == "object"


@pytest.mark.asyncio
@respx.mock
async def test_analyze_contract_happy_path(tmp_path):
    doc = tmp_path / "contract.txt"
    doc.write_text("This is a test contract between Alice and Bob.")

    analysis = {
        "contractType": "NDA",
        "parties": {"party1": "Alice", "party2": "Bob"},
        "effectiveDate": "2026-01-01",
        "riskScore": 4,
        "executiveSummary": "Mostly fine.",
        "issues": [
            {
                "severity": "high" if i == 0 else "low",
                "title": f"Issue {i}",
                "clause": f"Section {i}",
                "explanation": "Because.",
                "recommendation": "Fix it.",
            }
            for i in range(5)
        ],
        "missingProvisions": ["Indemnification"],
        "overallAssessment": "Acceptable with changes.",
    }
    route = respx.post(f"{API_BASE}/api/v1/analyze").mock(
        return_value=httpx.Response(
            200,
            json={
                "success": True,
                "analysis": analysis,
                "metadata": {
                    "processingTimeSeconds": 12.5,
                    "contractsRemaining": 42,
                },
            },
        )
    )

    result = parse(
        await call_tool(
            "analyze_contract", {"file_path": str(doc), "max_issues": 3}
        )
    )

    assert route.called
    request = route.calls[0].request
    assert request.headers["Authorization"] == f"Bearer {FAKE_KEY}"
    body = json.loads(request.content)
    assert body["filename"] == "contract.txt"
    assert body["content"] == base64.b64encode(doc.read_bytes()).decode()
    assert body["contentType"] == "text/plain"

    assert result["filename"] == "contract.txt"
    assert result["contract_type"] == "NDA"
    assert result["risk_score"] == 4
    assert result["overall_assessment"] == "Acceptable with changes."
    assert result["executive_summary"] == "Mostly fine."
    assert result["issue_counts"] == {"high": 1, "low": 4}
    assert len(result["top_issues"]) == 3
    assert result["top_issues"][0]["severity"] == "high"
    assert result["top_issues"][0]["title"] == "Issue 0"
    assert result["top_issues"][0]["clause"] == "Section 0"
    assert result["top_issues"][0]["recommendation"] == "Fix it."
    assert "explanation" not in result["top_issues"][0]
    assert result["missing_provisions"] == ["Indemnification"]
    assert result["processing_time_seconds"] == 12.5
    assert result["contracts_remaining"] == 42


@pytest.mark.asyncio
@respx.mock
async def test_analyze_contract_missing_key(monkeypatch, tmp_path):
    monkeypatch.delenv("REDLINE_API_KEY", raising=False)
    doc = tmp_path / "contract.txt"
    doc.write_text("hello")

    route = respx.post(f"{API_BASE}/api/v1/analyze")
    result = parse(await call_tool("analyze_contract", {"file_path": str(doc)}))

    assert result["error"]["code"] == "config"
    assert "REDLINE_API_KEY" in result["error"]["message"]
    assert not route.called


@pytest.mark.asyncio
@respx.mock
async def test_analyze_contract_bad_extension(tmp_path):
    doc = tmp_path / "contract.exe"
    doc.write_bytes(b"nope")

    route = respx.post(f"{API_BASE}/api/v1/analyze")
    result = parse(await call_tool("analyze_contract", {"file_path": str(doc)}))

    assert result["error"]["code"] == "file"
    assert not route.called


@pytest.mark.asyncio
@respx.mock
async def test_analyze_contract_401(tmp_path):
    doc = tmp_path / "contract.txt"
    doc.write_text("hello")
    respx.post(f"{API_BASE}/api/v1/analyze").mock(
        return_value=httpx.Response(401, json={"error": "Invalid API key"})
    )

    result = parse(await call_tool("analyze_contract", {"file_path": str(doc)}))

    assert result["error"]["code"] == 401
    assert "nhn_" in result["error"]["hint"]


@pytest.mark.asyncio
@respx.mock
async def test_analyze_contract_403_tier(tmp_path):
    doc = tmp_path / "contract.txt"
    doc.write_text("hello")
    respx.post(f"{API_BASE}/api/v1/analyze").mock(
        return_value=httpx.Response(
            403,
            json={
                "error": "API access not available",
                "message": "External API access requires Firm tier or higher.",
            },
        )
    )

    result = parse(await call_tool("analyze_contract", {"file_path": str(doc)}))

    assert result["error"]["code"] == 403
    assert "Firm tier" in result["error"]["hint"]


@pytest.mark.asyncio
@respx.mock
async def test_get_usage_429():
    respx.get(f"{API_BASE}/api/v1/usage").mock(
        return_value=httpx.Response(
            429,
            json={
                "error": "Rate limit exceeded",
                "message": "Too many requests",
                "limit": 100,
                "used": 100,
            },
        )
    )

    result = parse(await call_tool("get_usage", {}))

    assert result["error"]["code"] == 429
    assert "midnight UTC" in result["error"]["hint"]


@pytest.mark.asyncio
@respx.mock
async def test_list_analyses_snake_case():
    respx.get(f"{API_BASE}/api/v1/history").mock(
        return_value=httpx.Response(
            200,
            json={
                "success": True,
                "history": [
                    {
                        "id": "abc123",
                        "filename": "deal.pdf",
                        "riskScore": 7,
                        "issuesCount": 12,
                        "createdAt": "2026-10-01T00:00:00Z",
                    }
                ],
                "pagination": {"limit": 20, "offset": 0, "count": 1},
            },
        )
    )

    result = parse(await call_tool("list_analyses", {"limit": 20, "offset": 0}))

    assert result["pagination"] == {"limit": 20, "offset": 0, "count": 1}
    entry = result["analyses"][0]
    assert entry["id"] == "abc123"
    assert entry["filename"] == "deal.pdf"
    assert entry["risk_score"] == 7
    assert entry["issues_count"] == 12
    assert entry["created_at"] == "2026-10-01T00:00:00Z"
    assert "riskScore" not in entry


@pytest.mark.asyncio
@respx.mock
async def test_get_analysis_404():
    respx.get(f"{API_BASE}/api/v1/analysis/missing-id").mock(
        return_value=httpx.Response(404, json={"error": "Analysis not found"})
    )

    result = parse(await call_tool("get_analysis", {"analysis_id": "missing-id"}))

    assert result["error"]["code"] == 404
    assert "not found" in result["error"]["message"].lower()


@pytest.mark.asyncio
@respx.mock
async def test_get_usage_happy_path():
    usage = {
        "contracts": {"used": 8, "limit": 50, "remaining": 42},
        "apiRequests": {"today": 3, "limit": 100, "remaining": 97},
    }
    route = respx.get(f"{API_BASE}/api/v1/usage").mock(
        return_value=httpx.Response(200, json={"success": True, "usage": usage})
    )

    result = parse(await call_tool("get_usage", {}))

    assert route.called
    assert route.calls[0].request.headers["Authorization"] == f"Bearer {FAKE_KEY}"
    assert result["contracts"]["remaining"] == 42
    assert result["api_requests"]["today"] == 3
    assert result["api_requests"]["remaining"] == 97
