"""REDLINE MCP Server - Sovereign AI for legal contract review."""

import os
import sys
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from redline_mcp.client import REDLINEClient, REDLINEAPIError
from redline_mcp.schemas import (
    RedlineContractInput,
    ExtractTermsInput,
    CheckComplianceInput,
    SummarizeChangesInput,
    FlagPrivilegeRisksInput,
)

APP_NAME = "redline-mcp"
APP_VERSION = "1.0.0"

server = Server(APP_NAME)


def _get_client() -> REDLINEClient:
    """Initialize and return REDLINE client from environment variables."""
    api_base = os.environ.get("REDLINE_API_BASE")
    api_key = os.environ.get("REDLINE_API_KEY")
    firm_id = os.environ.get("REDLINE_FIRM_ID")

    if not api_base or not api_key:
        raise ValueError(
            "REDLINE_API_BASE and REDLINE_API_KEY environment variables are required"
        )

    return REDLINEClient(api_base=api_base, api_key=api_key, firm_id=firm_id)


@server.list_tools()
async def list_tools() -> list[Tool]:
    """Return all available MCP tools."""
    return [
        Tool(
            name="redline_contract",
            description=(
                "Run a full prelim redline pass on a contract. Returns suggested edits "
                "with rationale, organized by clause type. "
                "IMPORTANT: Output is suggestion-only and MUST be reviewed by a human "
                "attorney before sending to opposing counsel."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "contract_text": {
                        "type": "string",
                        "description": "Full text of the contract to redline",
                    },
                    "client_role": {
                        "type": "string",
                        "enum": [
                            "buyer",
                            "seller",
                            "licensee",
                            "licensor",
                            "lender",
                            "borrower",
                            "employer",
                            "employee",
                            "service_provider",
                            "client",
                        ],
                        "description": "Which side the firm represents",
                    },
                    "jurisdiction": {
                        "type": "string",
                        "description": "Primary jurisdiction (e.g. Delaware, California, New York)",
                    },
                    "redline_aggressiveness": {
                        "type": "string",
                        "enum": ["conservative", "balanced", "aggressive"],
                        "default": "balanced",
                        "description": "Level of redline aggressiveness",
                    },
                },
                "required": ["contract_text", "client_role"],
            },
        ),
        Tool(
            name="extract_terms",
            description=(
                "Extract key terms from a contract: parties, effective date, term, "
                "payment terms, termination triggers, governing law, indemnities, "
                "IP assignment. Returns structured JSON."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "contract_text": {
                        "type": "string",
                        "description": "Full text of the contract",
                    },
                    "term_types": {
                        "type": "array",
                        "items": {
                            "type": "string",
                            "enum": [
                                "parties",
                                "effective_date",
                                "term_length",
                                "payment",
                                "termination",
                                "governing_law",
                                "indemnification",
                                "ip_assignment",
                                "confidentiality",
                                "non_compete",
                                "all",
                            ],
                        },
                        "default": ["all"],
                        "description": "Types of terms to extract",
                    },
                },
                "required": ["contract_text"],
            },
        ),
        Tool(
            name="check_compliance",
            description=(
                "Check a contract against a compliance framework: HIPAA, GDPR, CCPA, "
                "SOC2, PCI-DSS. Returns clause-by-clause compliance status with "
                "citations to the framework section."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "contract_text": {
                        "type": "string",
                        "description": "Full text of the contract",
                    },
                    "framework": {
                        "type": "string",
                        "enum": ["HIPAA", "GDPR", "CCPA", "SOC2", "PCI_DSS", "FERPA", "SOX"],
                        "description": "Compliance framework to check against",
                    },
                },
                "required": ["contract_text", "framework"],
            },
        ),
        Tool(
            name="summarize_changes",
            description=(
                "Diff two versions of a contract (before/after) and summarize what "
                "materially changed. Returns a plain-English summary suitable for "
                "an attorney memo."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "before_text": {
                        "type": "string",
                        "description": "Original contract text",
                    },
                    "after_text": {
                        "type": "string",
                        "description": "Modified contract text",
                    },
                    "summary_depth": {
                        "type": "string",
                        "enum": ["one_paragraph", "section_by_section", "detailed_memo"],
                        "default": "section_by_section",
                        "description": "Depth of summary to generate",
                    },
                },
                "required": ["before_text", "after_text"],
            },
        ),
        Tool(
            name="flag_privilege_risks",
            description=(
                "Scan a document for attorney-client privilege risks. Flags any content "
                "that could waive privilege if shared with the wrong party. "
                "Critical pre-disclosure check."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "document_text": {
                        "type": "string",
                        "description": "Full text of the document to scan",
                    },
                    "intended_recipients": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": (
                            "Who the doc will be shared with "
                            "(e.g. opposing_counsel, third_party_vendor, client_email)"
                        ),
                    },
                },
                "required": ["document_text", "intended_recipients"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: Any) -> list[TextContent]:
    """Handle tool calls and dispatch to appropriate handler."""
    client = _get_client()

    try:
        if name == "redline_contract":
            return await _handle_redline_contract(client, arguments)
        elif name == "extract_terms":
            return await _handle_extract_terms(client, arguments)
        elif name == "check_compliance":
            return await _handle_check_compliance(client, arguments)
        elif name == "summarize_changes":
            return await _handle_summarize_changes(client, arguments)
        elif name == "flag_privilege_risks":
            return await _handle_flag_privilege_risks(client, arguments)
        else:
            raise ValueError(f"Unknown tool: {name}")
    except REDLINEAPIError as e:
        return [
            TextContent(
                type="text",
                text=(
                    f"REDLINE API Error: {e.message}\n\n"
                    "Please review the error and consult with a supervising attorney "
                    "before proceeding with any contract-related actions."
                ),
            )
        ]
    except Exception as e:
        return [
            TextContent(
                type="text",
                text=(
                    f"Error: {str(e)}\n\n"
                    "Please consult with a supervising attorney before proceeding "
                    "with any contract-related actions."
                ),
            )
        ]


async def _handle_redline_contract(
    client: REDLINEClient, arguments: dict
) -> list[TextContent]:
    """Handle redline_contract tool call."""
    validated = RedlineContractInput(**arguments)

    payload = {
        "contract_text": validated.contract_text,
        "client_role": validated.client_role,
    }
    if validated.jurisdiction:
        payload["jurisdiction"] = validated.jurisdiction
    if validated.redline_aggressiveness:
        payload["redline_aggressiveness"] = validated.redline_aggressiveness

    result = await client.post("/v1/redline", json=payload)

    summary = result.get("summary", "")
    human_review_msg = (
        "\n\n" + "=" * 60 + "\n"
        "HUMAN ATTORNEY REVIEW REQUIRED\n"
        "=" * 60 + "\n"
        "This redline output is SUGGESTION-ONLY and MUST be reviewed by a "
        "qualified attorney before sending to opposing counsel. "
        "The suggestions do not constitute legal advice.\n"
    )

    return [
        TextContent(
            type="text",
            text=summary + human_review_msg,
        )
    ]


async def _handle_extract_terms(
    client: REDLINEClient, arguments: dict
) -> list[TextContent]:
    """Handle extract_terms tool call."""
    validated = ExtractTermsInput(**arguments)

    payload = {
        "contract_text": validated.contract_text,
        "term_types": validated.term_types,
    }

    result = await client.post("/v1/extract", json=payload)

    return [
        TextContent(
            type="text",
            text=f"Extracted Terms:\n{result}",
        )
    ]


async def _handle_check_compliance(
    client: REDLINEClient, arguments: dict
) -> list[TextContent]:
    """Handle check_compliance tool call."""
    validated = CheckComplianceInput(**arguments)

    payload = {
        "contract_text": validated.contract_text,
        "framework": validated.framework,
    }

    result = await client.post("/v1/compliance", json=payload)

    return [
        TextContent(
            type="text",
            text=f"Compliance Check Results:\n{result}",
        )
    ]


async def _handle_summarize_changes(
    client: REDLINEClient, arguments: dict
) -> list[TextContent]:
    """Handle summarize_changes tool call."""
    validated = SummarizeChangesInput(**arguments)

    payload = {
        "before_text": validated.before_text,
        "after_text": validated.after_text,
    }
    if validated.summary_depth:
        payload["summary_depth"] = validated.summary_depth

    result = await client.post("/v1/diff-summarize", json=payload)

    return [
        TextContent(
            type="text",
            text=f"Change Summary:\n{result}",
        )
    ]


async def _handle_flag_privilege_risks(
    client: REDLINEClient, arguments: dict
) -> list[TextContent]:
    """Handle flag_privilege_risks tool call."""
    validated = FlagPrivilegeRisksInput(**arguments)

    payload = {
        "document_text": validated.document_text,
        "intended_recipients": validated.intended_recipients,
    }

    result = await client.post("/v1/privilege-scan", json=payload)

    return [
        TextContent(
            type="text",
            text=f"Privilege Risk Scan:\n{result}",
        )
    ]


async def main():
    """Main entry point for the MCP server."""
    await stdio_server.serve(server)


def run():
    """Sync wrapper for console entry point."""
    import asyncio

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    run()
