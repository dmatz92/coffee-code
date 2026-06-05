# Maine Housing Permits MCP Server

An MCP server wrapping the US Census Bureau's Building Permits Survey (BPS) for Maine. Ask plain-English questions about housing production trends across Maine's 16 counties.

## Data source

[Census Bureau Building Permits Survey](https://www.census.gov/construction/bps/) — annual county-level data, 2004–2023. No API key required.

## Setup

```bash
pip install -r requirements.txt
```

## Run

```bash
python server.py
```

## Tools

| Tool | What it does |
|---|---|
| `get_permits_by_county(year)` | All Maine counties ranked by permits issued for a given year, broken out by structure type and estimated value |
| `get_permit_trends(county, start_year, end_year)` | Year-over-year trend for a single county — total units, SF vs. multifamily, construction value |
| `compare_counties(counties, year)` | Side-by-side comparison of any set of Maine counties |
| `statewide_trend(start_year, end_year)` | Maine statewide totals by year — big-picture production trend with SF/multifamily mix |

## Example questions

- "Which Maine counties permitted the most housing in 2023?"
- "How has Cumberland County's permitting changed since 2015?"
- "Compare York, Cumberland, and Penobscot counties — which is growing fastest?"
- "Is Maine producing more multifamily housing than it used to?"
- "Which counties have the lowest permit activity — where might there be opportunity?"

## Connect to Claude Code

Add to `.claude/settings.json` in your project root:

```json
{
  "mcpServers": {
    "me-housing-permits": {
      "command": "python",
      "args": ["server.py"],
      "cwd": "/workspaces/coffee-code/me-housing-permits"
    }
  }
}
```

Then restart Claude Code.
