markdown
# redline-mcp

MCP server for REDLINE, sovereign AI for legal contract review.

## Overview

REDLINE is a sovereign legal AI for law firms handling privileged client documents. This MCP server exposes contract review, term extraction, compliance checking, change summarization, and privilege risk flagging to any AI agent via the Model Context Protocol.

ABA Model Rule 5.3 compliant, local-inference architecture—privileged work never touches cloud AI vendors.

## Features

- **Contract Redlining** - Full prelim redline pass with suggested edits organized by clause type
- **Term Extraction** - Extract key terms: parties, dates, payment terms, termination triggers, governing law, indemnities, IP assignment
- **Compliance Checking** - Check against HIPAA, GDPR, CCPA, SOC2, PCI-DSS, FERPA, SOX frameworks
- **Change Summarization** - Diff two contract versions and summarize material changes
- **Privilege Risk Flagging** - Scan documents for attorney-client privilege risks before disclosure

## Installation
