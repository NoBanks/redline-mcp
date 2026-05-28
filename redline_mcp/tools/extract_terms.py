"""Tool for extracting key terms from contracts."""

from typing import Any

from mcp.server.fastmcp import Context

from redline_mcp.schemas import ExtractTermsInput
from redline_mcp.client import REDLINEClient, REDLINEAPIError


async def extract_terms(
    ctx: Context,
    input_data: ExtractTermsInput,
) -> dict[str, Any]:
    """
    Extract key terms from a contract.

    Returns structured JSON with extracted terms and confidence scores.
    Human attorney review is required before any extracted terms are used
    in client representation or communications.

    Args:
        ctx: MCP context
        input_data: Input schema with contract_text and term_types

    Returns:
        Dictionary with extracted terms and confidence scores
    """
    client: REDLINEClient = ctx.request_context.client
    term_types = input_data.term_types or ["all"]

    try:
        response = await client.post(
            "/v1/extract",
            json={
                "contract_text": input_data.contract_text,
                "term_types": term_types,
            },
        )
        result = response.json()

        return {
            "extracted": result.get("extracted", {}),
            "confidence_scores": result.get("confidence_scores", {}),
            "human_review_required": True,
            "disclaimer": (
                "Extracted terms must be reviewed and verified by a qualified "
                "attorney before use in any client matter. This tool provides "
                "preliminary extraction only and does not constitute legal advice."
            ),
        }

    except REDLINEAPIError as e:
        return {
            "error": str(e),
            "extracted": {},
            "confidence_scores": {},
            "human_review_required": True,
        }
