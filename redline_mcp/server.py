"""MCP server for REDLINE by No Human Nearby."""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool
from pydantic import ValidationError

from redline_mcp.client import RedlineAPIError, RedlineClient
from redline_mcp.schemas import (
    AnalyzeContractInput,
    GetAnalysisInput,
    GetUsageInput,
    ListAnalysesInput,
)

SERVER_INSTRUCTIONS = (
    "REDLINE by No Human Nearby is sovereign AI contract review for law firms: "
    "it reads a contract, scores its risk from 1 to 10, flags issues with "
    "severities and recommendations, and lists missing provisions. Privacy rule: "
    "when you analyze a contract, the file is uploaded straight from the user's "
    "disk to REDLINE's own servers; these tools never ask for pasted contract "
    "text and never return the full document text. A paid Firm-tier (or higher) "
    "API key from https://redline.nohumannearby.com is required; set it as the "
    "REDLINE_API_KEY environment variable (keys start with nhn_)."
)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".rtf"}
MAX_FILE_BYTES = 25 * 1024 * 1024

CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
    ".txt": "text/plain",
    ".rtf": "application/rtf",
}

server = Server("redline-mcp", instructions=SERVER_INSTRUCTIONS)


def _error(code: Any, message: str, hint: str) -> list[TextContent]:
    payload = {"error": {"code": code, "message": message, "hint": hint}}
    return [TextContent(type="text", text=json.dumps(payload, indent=2))]


def _result(data: Any) -> list[TextContent]:
    return [TextContent(type="text", text=json.dumps(data, indent=2))]


def _hint_for(status: int, error: str) -> str:
    if status == 401:
        return "Check REDLINE_API_KEY (keys start with nhn_)."
    if status == 403 and "contract limit" in error.lower():
        return "Monthly contract limit reached. It resets with your billing cycle, or upgrade at https://redline.nohumannearby.com"
    if status == 403:
        return "API access needs the Firm tier: https://redline.nohumannearby.com"
    if status == 429:
        return "Daily API limit reached; resets at midnight UTC."
    if status == 404:
        return "Check the analysis id with list_analyses."
    return "See https://redline.nohumannearby.com for API status and docs."


def _snake(name: str) -> str:
    out = []
    for ch in name:
        if ch.isupper():
            out.append("_")
            out.append(ch.lower())
        else:
            out.append(ch)
    return "".join(out).lstrip("_")


def _snake_keys(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {_snake(str(k)): _snake_keys(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_snake_keys(v) for v in obj]
    return obj


async def _run_analyze(arguments: dict[str, Any]) -> list[TextContent]:
    try:
        params = AnalyzeContractInput.model_validate(arguments)
    except ValidationError as exc:
        return _error("validation", str(exc), "Provide file_path and optional max_issues (1-100).")

    path = Path(params.file_path).expanduser()
    if not path.is_file():
        return _error("file", f"File not found: {path}", "Pass an absolute path or a ~ path to an existing file.")
    ext = path.suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return _error(
            "file",
            f"Unsupported file type: {ext or '(none)'}",
            "Allowed extensions: .pdf, .docx, .doc, .txt, .rtf",
        )
    size = path.stat().st_size
    if size > MAX_FILE_BYTES:
        return _error("file", f"File is too large: {size} bytes", "Maximum file size is 25 MB.")

    content_b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    content_type = CONTENT_TYPES[ext]

    try:
        client = RedlineClient()
    except RedlineAPIError as exc:
        return _error(exc.status, exc.error, exc.message or "")

    try:
        data = await client.analyze(path.name, content_b64, content_type)
    except RedlineAPIError as exc:
        return _error(exc.status, exc.message or exc.error, _hint_for(exc.status, exc.error))

    analysis = data.get("analysis") or {}
    metadata = data.get("metadata") or {}
    issues = analysis.get("issues") or []

    issue_counts: dict[str, int] = {}
    for issue in issues:
        if isinstance(issue, dict):
            severity = str(issue.get("severity") or "unknown")
        else:
            severity = "unknown"
        issue_counts[severity] = issue_counts.get(severity, 0) + 1

    top_issues = []
    for issue in issues[: params.max_issues]:
        if not isinstance(issue, dict):
            top_issues.append({"title": str(issue)})
            continue
        reduced: dict[str, Any] = {}
        severity = issue.get("severity")
        if severity is not None:
            reduced["severity"] = severity
        title = issue.get("title", issue.get("issue"))
        if title is not None:
            reduced["title"] = title
        clause = issue.get("clause", issue.get("section"))
        if clause is not None:
            reduced["clause"] = clause
        recommendation = issue.get("recommendation")
        if recommendation is not None:
            reduced["recommendation"] = recommendation
        top_issues.append(reduced)

    summary = {
        "filename": path.name,
        "contract_type": analysis.get("contractType"),
        "risk_score": analysis.get("riskScore"),
        "overall_assessment": analysis.get("overallAssessment"),
        "executive_summary": analysis.get("executiveSummary"),
        "issue_counts": issue_counts,
        "top_issues": top_issues,
        "missing_provisions": analysis.get("missingProvisions") or [],
        "processing_time_seconds": metadata.get("processingTimeSeconds"),
        "contracts_remaining": metadata.get("contractsRemaining"),
    }
    return _result(summary)


async def _run_list(arguments: dict[str, Any]) -> list[TextContent]:
    try:
        params = ListAnalysesInput.model_validate(arguments)
    except ValidationError as exc:
        return _error("validation", str(exc), "Provide limit (1-100) and offset (>= 0).")

    try:
        client = RedlineClient()
    except RedlineAPIError as exc:
        return _error(exc.status, exc.error, exc.message or "")

    try:
        data = await client.history(params.limit, params.offset)
    except RedlineAPIError as exc:
        return _error(exc.status, exc.message or exc.error, _hint_for(exc.status, exc.error))

    return _result(
        {
            "analyses": _snake_keys(data.get("history") or []),
            "pagination": _snake_keys(data.get("pagination") or {}),
        }
    )


async def _run_get(arguments: dict[str, Any]) -> list[TextContent]:
    try:
        params = GetAnalysisInput.model_validate(arguments)
    except ValidationError as exc:
        return _error("validation", str(exc), "Provide a non-empty analysis_id.")

    try:
        client = RedlineClient()
    except RedlineAPIError as exc:
        return _error(exc.status, exc.error, exc.message or "")

    try:
        data = await client.analysis(params.analysis_id)
    except RedlineAPIError as exc:
        return _error(exc.status, exc.message or exc.error, _hint_for(exc.status, exc.error))

    return _result(_snake_keys(data.get("analysis") or {}))


async def _run_usage(arguments: dict[str, Any]) -> list[TextContent]:
    try:
        GetUsageInput.model_validate(arguments)
    except ValidationError as exc:
        return _error("validation", str(exc), "get_usage takes no arguments.")

    try:
        client = RedlineClient()
    except RedlineAPIError as exc:
        return _error(exc.status, exc.error, exc.message or "")

    try:
        data = await client.usage()
    except RedlineAPIError as exc:
        return _error(exc.status, exc.message or exc.error, _hint_for(exc.status, exc.error))

    return _result(_snake_keys(data.get("usage") or {}))


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="analyze_contract",
            description=(
                "Use this when the user wants REDLINE to review a contract file on their "
                "computer for risk. Privacy rule: the document is uploaded straight from "
                "disk to REDLINE's own servers; this tool never asks for pasted contract "
                "text and never returns the full document text."
            ),
            inputSchema=AnalyzeContractInput.model_json_schema(),
        ),
        Tool(
            name="list_analyses",
            description="Use this when the user wants to see their past REDLINE reviews.",
            inputSchema=ListAnalysesInput.model_json_schema(),
        ),
        Tool(
            name="get_analysis",
            description="Use this when the user wants the full results of one past REDLINE review.",
            inputSchema=GetAnalysisInput.model_json_schema(),
        ),
        Tool(
            name="get_usage",
            description=(
                "Use this when the user asks how many contract reviews or API calls they have left."
            ),
            inputSchema=GetUsageInput.model_json_schema(),
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    if not os.environ.get("REDLINE_API_KEY"):
        return _error(
            "config",
            "REDLINE_API_KEY is not set.",
            "Get a Firm-tier key at https://redline.nohumannearby.com and set REDLINE_API_KEY (keys start with nhn_).",
        )

    if name == "analyze_contract":
        return await _run_analyze(arguments or {})
    if name == "list_analyses":
        return await _run_list(arguments or {})
    if name == "get_analysis":
        return await _run_get(arguments or {})
    if name == "get_usage":
        return await _run_usage(arguments or {})
    return _error("validation", f"Unknown tool: {name}", "Use one of: analyze_contract, list_analyses, get_analysis, get_usage.")


async def main() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def main_sync() -> None:
    import asyncio

    asyncio.run(main())


if __name__ == "__main__":
    main_sync()
