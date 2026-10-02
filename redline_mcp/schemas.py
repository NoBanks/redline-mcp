"""Pydantic v2 input schemas for the redline-mcp tools."""

from typing import Annotated

from pydantic import BaseModel, Field


class AnalyzeContractInput(BaseModel):
    """Input for the analyze_contract tool."""

    file_path: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "Absolute path (or ~ path) to the contract file on disk. "
                "Supported extensions: .pdf, .docx, .doc, .txt, .rtf. Max size 25 MB."
            ),
        ),
    ]
    max_issues: Annotated[
        int,
        Field(
            default=15,
            ge=1,
            le=100,
            description="Maximum number of issues to include in the summary.",
        ),
    ] = 15


class ListAnalysesInput(BaseModel):
    """Input for the list_analyses tool."""

    limit: Annotated[
        int,
        Field(
            default=20,
            ge=1,
            le=100,
            description="Maximum number of past analyses to return.",
        ),
    ] = 20
    offset: Annotated[
        int,
        Field(
            default=0,
            ge=0,
            description="Number of analyses to skip for pagination.",
        ),
    ] = 0


class GetAnalysisInput(BaseModel):
    """Input for the get_analysis tool."""

    analysis_id: Annotated[
        str,
        Field(
            min_length=1,
            description="The id of a past REDLINE analysis, as returned by list_analyses.",
        ),
    ]


class GetUsageInput(BaseModel):
    """Input for the get_usage tool. Takes no arguments."""
