"""Tool for flagging attorney-client privilege risks in documents."""

from typing import Annotated

from mcp.types import Tool, TextContent
from pydantic import BaseModel, Field

from redline_mcp.client import REDLINEClient
from redline_mcp.schemas import FlagPrivilegeRisksInput


class PrivilegeFlag(BaseModel):
    """Individual privilege risk flag."""
    excerpt: str = Field(description="Text excerpt that poses a privilege risk")
    risk_type: str = Field(description="Type of privilege risk identified")
    recommendation: Annotated[
        str,
        Field(description="Recommendation: redact, withhold, or proceed_with_consent")
    ]


class FlagPrivilegeRisksOutput(BaseModel):
    """Output schema for privilege risk flagging."""
    risk_level: str = Field(
        description="Overall risk level: low, medium, or high"
    )
    flags: list[PrivilegeFlag] = Field(
        description="List of identified privilege risk flags"
    )
    human_review_required: bool = Field(
        default=True,
        description="Whether human attorney review is required before any action"
    )
    attorney_review_notice: str = Field(
        default="⚠️ ATTORNEY REVIEW REQUIRED: This privilege scan must be reviewed by a licensed attorney before any disclosure. Output from this tool does not constitute legal advice and cannot substitute for professional legal judgment regarding attorney-client privilege.",
        description="Mandatory notice regarding human attorney review requirement"
    )


TOOL_DEFINITION = Tool(
    name="flag_privilege_risks",
    description="Scan a document for attorney-client privilege risks. Flags any content that could waive privilege if shared with the wrong party. Critical pre-disclosure check. Results must be reviewed by a human attorney before any action is taken.",
    inputSchema={
        "type": "object",
        "properties": {
            "document_text": {
                "type": "string",
                "description": "Full text of the document to scan for privilege risks"
            },
            "intended_recipients": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Who the document will be shared with (e.g., opposing_counsel, third_party_vendor, client_email)"
            }
        },
        "required": ["document_text", "intended_recipients"]
    }
)


async def flag_privilege_risks(
    client: REDLINEClient,
    arguments: dict
) -> TextContent:
    """
    Scan a document for attorney-client privilege risks.
    
    Args:
        client: REDLINE API client
        arguments: Tool arguments containing document_text and intended_recipients
    
    Returns:
        TextContent with privilege risk analysis
    """
    input_data = FlagPrivilegeRisksInput(**arguments)
    
    response = await client.post(
        "/v1/privilege-scan",
        json={
            "document_text": input_data.document_text,
            "intended_recipients": input_data.intended_recipients
        }
    )
    
    flags = [
        PrivilegeFlag(
            excerpt=flag.get("excerpt", ""),
            risk_type=flag.get("risk_type", "unknown"),
            recommendation=flag.get("recommendation", "proceed_with_consent")
        )
        for flag in response.get("flags", [])
    ]
    
    output = FlagPrivilegeRisksOutput(
        risk_level=response.get("risk_level", "low"),
        flags=flags,
        human_review_required=response.get("human_review_required", True)
    )
    
    return TextContent(
        type="text",
        text=f"""# Privilege Risk Scan Results

## Risk Level: {output.risk_level.upper()}

## Flags Identified: {len(output.flags)}

{chr(10).join(f"### Flag {i+1}: {flag.risk_type}\n**Excerpt:** {flag.excerpt}\n**Recommendation:** {flag.recommendation}" for i, flag in enumerate(output.flags)) if output.flags else "No privilege risks identified."}

---

{output.attorney_review_notice}

---
*This tool provides preliminary analysis only. A licensed attorney must review all findings before any disclosure, redaction, or withholding decision is made.*
"""
    )
