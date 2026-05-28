"""Tool for summarizing changes between two contract versions."""

from typing import Literal
from mcp.types import Tool, TextContent
from pydantic import BaseModel, Field

from redline_mcp.client import REDLINEClient, REDLINEAPIError


class SummarizeChangesInput(BaseModel):
    """Input schema for summarize_changes tool."""
    before_text: str = Field(description="Original contract text")
    after_text: str = Field(description="Revised contract text")
    summary_depth: Literal["one_paragraph", "section_by_section", "detailed_memo"] = Field(
        default="section_by_section",
        description="Depth of the summary output"
    )


class MaterialChange(BaseModel):
    """Represents a material change between contract versions."""
    section: str
    change_type: Literal["added", "removed", "modified"]
    before_excerpt: str | None
    after_excerpt: str | None
    impact: str


class SummarizeChangesResult(BaseModel):
    """Result from summarize_changes tool."""
    summary: str
    material_changes: list[MaterialChange]
    non_material_changes_count: int
    human_review_required: bool = True
    human_review_reminder: str = (
        "⚠️ HUMAN ATTORNEY REVIEW REQUIRED: This summary identifies material changes "
        "but does not constitute legal advice. All changes must be reviewed by a qualified "
        "attorney before taking action or communicating with opposing counsel."
    )


TOOL_DEFINITION = Tool(
    name="summarize_changes",
    description="Diff two versions of a contract (before/after) and summarize what materially changed. Returns a plain-English summary suitable for an attorney memo.",
    inputSchema={
        "type": "object",
        "properties": {
            "before_text": {"type": "string"},
            "after_text": {"type": "string"},
            "summary_depth": {
                "type": "string",
                "enum": ["one_paragraph", "section_by_section", "detailed_memo"],
                "default": "section_by_section"
            }
        },
        "required": ["before_text", "after_text"]
    }
)


async def handle_summarize_changes(
    client: REDLINEClient,
    arguments: dict
) -> TextContent:
    """
    Handle summarize_changes tool invocation.
    
    Compares two contract versions and returns a structured summary
    of material changes with plain-English explanation suitable for
    attorney review.
    """
    try:
        input_data = SummarizeChangesInput(**arguments)
    except Exception as e:
        return TextContent(
            type="text",
            text=f"Invalid input: {str(e)}"
        )
    
    try:
        response = await client.post(
            "/v1/diff-summarize",
            json={
                "before_text": input_data.before_text,
                "after_text": input_data.after_text,
                "summary_depth": input_data.summary_depth
            }
        )
        
        material_changes = [
            MaterialChange(
                section=change.get("section", "Unknown"),
                change_type=change.get("change_type", "modified"),
                before_excerpt=change.get("before_excerpt"),
                after_excerpt=change.get("after_excerpt"),
                impact=change.get("impact", "Impact not specified")
            )
            for change in response.get("material_changes", [])
        ]
        
        result = SummarizeChangesResult(
            summary=response.get("summary", "No summary provided."),
            material_changes=material_changes,
            non_material_changes_count=response.get("non_material_changes_count", 0),
            human_review_required=True
        )
        
        output_parts = [
            f"# Contract Change Summary\n",
            f"## Summary\n{result.summary}\n",
            f"## Material Changes ({len(result.material_changes)} identified)\n"
        ]
        
        for i, change in enumerate(result.material_changes, 1):
            output_parts.append(
                f"### {i}. {change.section} ({change.change_type.upper()})\n"
                f"**Impact:** {change.impact}\n"
            )
            if change.before_excerpt:
                output_parts.append(f"**Before:** \"{change.before_excerpt}\"\n")
            if change.after_excerpt:
                output_parts.append(f"**After:** \"{change.after_excerpt}\"\n")
            output_parts.append("\n")
        
        output_parts.append(
            f"## Non-Material Changes\n"
            f"Approximately {result.non_material_changes_count} non-material changes "
            f"(formatting, punctuation, etc.) were identified but not detailed.\n\n"
        )
        
        output_parts.append(
            f"---\n"
            f"{result.human_review_reminder}\n"
        )
        
        return TextContent(type="text", text="".join(output_parts))
        
    except REDLINEAPIError as e:
        return TextContent(
            type="text",
            text=f"REDLINE API error: {e.message} (status: {e.status_code})"
        )
    except Exception as e:
        return TextContent(
            type="text",
            text=f"Error summarizing changes: {str(e)}"
        )
