"""REDLINE contract redlining tool."""

from typing import Literal

from mcp.server.fastmcp import FastMCP

from redline_mcp.schemas import RedlineContractInput
from redline_mcp.client import REDLINEClient, REDLINEAPIError

# MCP server instance - will be set by server.py
mcp: FastMCP | None = None


def init_mcp(server: FastMCP) -> None:
    """Initialize the MCP server reference."""
    global mcp
    mcp = server


@mcp.tool()
async def redline_contract(
    contract_text: str,
    client_role: Literal[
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
    jurisdiction: str | None = None,
    redline_aggressiveness: Literal["conservative", "balanced", "aggressive"] = "balanced",
) -> dict:
    """
    Run a full preliminary redline pass on a contract.

    Returns suggested edits with rationale, organized by clause type.
    The output is suggestion-only and MUST be reviewed by a human attorney
    before sending to opposing counsel.

    Args:
        contract_text: Full text of the contract to redline.
        client_role: Which side the firm represents.
        jurisdiction: Primary jurisdiction (e.g. Delaware, California, New York).
        redline_aggressiveness: How aggressively to flag potential issues.

    Returns:
        Dictionary containing redlines, summary, and human review requirement.
    """
    client = REDLINEClient()

    payload = {
        "contract_text": contract_text,
        "client_role": client_role,
    }

    if jurisdiction:
        payload["jurisdiction"] = jurisdiction

    if redline_aggressiveness:
        payload["redline_aggressiveness"] = redline_aggressiveness

    try:
        result = await client.post("/v1/redline", json=payload)
    except REDLINEAPIError as e:
        return {
            "error": str(e),
            "redlines": [],
            "summary": "Failed to process contract.",
            "human_review_required": True,
        }

    # Ensure human review requirement is always True for legal compliance
    result["human_review_required"] = True

    # Add disclaimer about attorney review
    result["disclaimer"] = (
        "IMPORTANT: All redline suggestions require review by a licensed attorney "
        "before being sent to opposing counsel. This tool provides preliminary "
        "analysis only and does not constitute legal advice. ABA Model Rule 5.3 "
        "requires attorney supervision of legal AI tools."
    )

    return result
