# redline-mcp

MCP server for **REDLINE**, sovereign AI contract review for law firms by No Human Nearby.
Let Claude, Cursor or any MCP client send a contract to REDLINE and get back a risk score, the top issues,
missing provisions and recommendations, plus your review history and usage.

Live product: https://redline.nohumannearby.com

## Privacy

`analyze_contract` takes a **file path**. The document is uploaded straight from your disk to REDLINE's own
servers, where the analysis runs on REDLINE's hardware. The tool never asks you to paste contract text and never
returns the full document text. Your agent sees only the findings it gets back.

## Get an API key

REDLINE API access requires the **Firm tier or higher**. Sign up and create your key at
https://redline.nohumannearby.com. Keys start with `nhn_`. Your plan sets your monthly contract limit and daily API
request limit.

## Install

```bash
pip install redline-mcp
# or run without installing
uvx redline-mcp
```

## Configure

Claude Desktop (`claude_desktop_config.json`) or any MCP client:

```json
{
  "mcpServers": {
    "redline": {
      "command": "uvx",
      "args": ["redline-mcp"],
      "env": { "REDLINE_API_KEY": "nhn_your_key" }
    }
  }
}
```

Claude Code:

```bash
claude mcp add redline -e REDLINE_API_KEY=nhn_your_key -- uvx redline-mcp
```

Optional: `REDLINE_API_BASE` (defaults to https://redline.nohumannearby.com).

## Tools

| Tool | What it does | Example prompt |
|---|---|---|
| `analyze_contract` | Uploads a contract file (.pdf, .docx, .doc, .txt, .rtf, up to 25 MB) and returns the risk score, overall assessment, executive summary, issue counts by severity, top issues and missing provisions | "Have REDLINE review ~/Deals/acme-msa.pdf and tell me the three biggest risks." |
| `list_analyses` | Lists your past REDLINE reviews (paginated) | "Show my last 10 REDLINE reviews." |
| `get_analysis` | Returns the full results of one past review | "Pull the full REDLINE findings for analysis 42." |
| `get_usage` | Shows contracts and API requests used and remaining | "How many REDLINE reviews do I have left this month?" |

Long contracts can take a few minutes to analyze.

## Errors

Errors come back as JSON with a code, the server's message and a hint, for example an invalid key (401), a plan
without API access (403), the monthly contract limit (403) or the daily API limit (429, resets at midnight UTC).

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
