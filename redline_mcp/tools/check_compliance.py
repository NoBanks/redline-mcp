"""Check compliance tool for REDLINE MCP server."""

from typing import Literal

from mcp.types import Tool, TextContent

from redline_mcp.client import REDLINEClient, REDLINEAPIError
from redline_mcp.schemas import CheckComplianceInput


def get_check_compliance_tool() -> Tool:
    """Return the check_compliance tool definition."""
    return Tool(
        name="check_compliance",
        description=(
            "Check a contract against a compliance framework: HIPAA, GDPR, CCPA, SOC2, PCI-DSS. "
            "Returns clause-by-clause compliance status with citations to the framework section. "
            "IMPORTANT: All compliance findings must be reviewed by a qualified attorney before "
            "taking action. This tool provides guidance only and does not constitute legal advice."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "contract_text": {
                    "type": "string",
                    "description": "Full text of the contract to check for compliance",
                },
                "framework": {
                    "type": "string",
                    "enum": ["HIPAA", "GDPR", "CCPA", "SOC2", "PCI_DSS", "FERPA", "SOX"],
                    "description": "Compliance framework to check against",
                },
            },
            "required": ["contract_text", "framework"],
        },
    )


async def handle_check_compliance(
    client: REDLINEClient,
    arguments: dict,
) -> TextContent:
    """
    Handle the check_compliance tool call.

    Args:
        client: REDLINE API client
        arguments: Tool arguments from MCP

    Returns:
        TextContent with compliance check results

    Raises:
        REDLINEAPIError: If the API call fails
        ValueError: If required arguments are missing
    """
    # Parse and validate input
    try:
        input_data = CheckComplianceInput(**arguments)
    except Exception as e:
        return TextContent(
            type="text",
            text=f"Invalid input: {str(e)}. Please provide contract_text and framework.",
        )

    # Call the REDLINE backend
    try:
        response = await client.post(
            "/v1/compliance",
            json={
                "contract_text": input_data.contract_text,
                "framework": input_data.framework,
            },
        )
    except REDLINEAPIError as e:
        return TextContent(
            type="text",
            text=f"REDLINE API error: {e.message}",
        )

    # Format the response
    findings_text = ""
    if response.get("findings"):
        findings_text = "\n\n## Detailed Findings\n"
        for i, finding in enumerate(response["findings"], 1):
            findings_text += f"\n### Finding {i}\n"
            findings_text += f"- **Clause:** \"{finding.get('clause_quote', 'N/A')}\"\n"
            findings_text += f"- **Framework Section:** {finding.get('framework_section', 'N/A')}\n"
            findings_text += f"- **Status:** {finding.get('status', 'N/A')}\n"
            findings_text += f"- **Gap Description:** {finding.get('gap_description', 'N/A')}\n"

    remediation_text = ""
    if response.get("remediation_suggestions"):
        remediation_text = "\n\n## Remediation Suggestions\n"
        for i, suggestion in enumerate(response["remediation_suggestions"], 1):
            remediation_text += f"{i}. {suggestion}\n"

    result_text = f"""# Compliance Check Results

## Overview
- **Framework:** {response.get('framework', 'N/A')}
- **Overall Status:** {response.get('overall_status', 'N/A').upper()}

{findings_text}
{remediation_text}

---

⚠️ **IMPORTANT LEGAL NOTICE:** This compliance check is for informational purposes only. 
All findings must be reviewed by a qualified attorney before taking any action. 
This tool does not constitute legal advice and does not guarantee compliance with any framework.

The attorney reviewing these results should:
1. Verify the accuracy of each finding against the actual contract language
2. Assess whether the remediation suggestions are appropriate for your specific situation
3. Consider additional jurisdiction-specific requirements that may apply
4. Document their review and any decisions made based on this analysis
"""

    return TextContent(type="text", text=result_text)
