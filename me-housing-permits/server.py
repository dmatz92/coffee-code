from fastmcp import FastMCP
import httpx
import json

mcp = FastMCP("Maine Housing Permits")

MAINE_FIPS = "23"
BASE_URL = "https://www2.census.gov/econ/bps/County"


async def fetch_county_data(year: int) -> list[dict]:
    """Fetch and parse Census BPS county-level annual data for Maine."""
    url = f"{BASE_URL}/co{year}a.txt"
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url)
        resp.raise_for_status()

    content = resp.content.decode("latin-1")
    rows = []
    for line in content.split("\n"):
        if not line.startswith(f"{year},{MAINE_FIPS},"):
            continue
        parts = line.split(",")
        if len(parts) < 18:
            continue
        county_fips = parts[2].strip()
        county_name = parts[5].strip()
        if county_fips == "000":
            county_name = "Maine Unorganized Territory"

        row = {
            "year": year,
            "county_fips": county_fips,
            "county": county_name,
            "single_family_units": int(parts[7] or 0),
            "single_family_value": int(parts[8] or 0),
            "two_unit_units": int(parts[10] or 0),
            "two_unit_value": int(parts[11] or 0),
            "three_four_unit_units": int(parts[13] or 0),
            "three_four_unit_value": int(parts[14] or 0),
            "five_plus_unit_units": int(parts[16] or 0),
            "five_plus_unit_value": int(parts[17] or 0),
        }
        row["total_units"] = (
            row["single_family_units"]
            + row["two_unit_units"]
            + row["three_four_unit_units"]
            + row["five_plus_unit_units"]
        )
        row["total_value"] = (
            row["single_family_value"]
            + row["two_unit_value"]
            + row["three_four_unit_value"]
            + row["five_plus_unit_value"]
        )
        rows.append(row)
    return rows


@mcp.tool()
async def get_permits_by_county(year: int = 2023) -> str:
    """Get housing permit counts for all Maine counties for a given year.

    Returns permit counts broken down by structure type (single-family,
    two-unit, three-to-four-unit, five-or-more-unit) and estimated construction
    value. Use this to compare permitting activity across Maine counties.

    Args:
        year: The year to query (2004–2023). Defaults to 2023.
    """
    if year < 2004 or year > 2023:
        return "Error: year must be between 2004 and 2023."

    try:
        rows = await fetch_county_data(year)
    except httpx.HTTPError as e:
        return f"Error fetching data: {e}"

    rows.sort(key=lambda r: r["total_units"], reverse=True)

    output = [f"Maine housing permits by county — {year}\n"]
    output.append(f"{'County':<35} {'Total':>7} {'SF':>7} {'2-unit':>7} {'3-4u':>6} {'5+u':>7} {'Est. Value ($M)':>16}")
    output.append("-" * 95)
    for r in rows:
        output.append(
            f"{r['county']:<35} {r['total_units']:>7,} {r['single_family_units']:>7,} "
            f"{r['two_unit_units']:>7,} {r['three_four_unit_units']:>6,} "
            f"{r['five_plus_unit_units']:>7,} {r['total_value']/1_000_000:>15.1f}"
        )
    output.append(f"\nState total: {sum(r['total_units'] for r in rows):,} units permitted")
    return "\n".join(output)


@mcp.tool()
async def get_permit_trends(county: str, start_year: int = 2015, end_year: int = 2023) -> str:
    """Get year-over-year housing permit trends for a specific Maine county.

    Returns annual permit counts by structure type from start_year to end_year,
    useful for identifying growth trends, slowdowns, or shifts between housing types.

    Args:
        county: County name (e.g., "Cumberland", "York", "Penobscot"). Case-insensitive.
        start_year: First year of the trend window (2004–2023). Defaults to 2015.
        end_year: Last year of the trend window (2004–2023). Defaults to 2023.
    """
    if start_year < 2004 or end_year > 2023 or start_year > end_year:
        return "Error: years must be between 2004 and 2023, and start_year must be <= end_year."

    results = []
    for year in range(start_year, end_year + 1):
        try:
            rows = await fetch_county_data(year)
        except httpx.HTTPError as e:
            results.append({"year": year, "error": str(e)})
            continue
        match = next(
            (r for r in rows if county.lower() in r["county"].lower()), None
        )
        if match:
            results.append(match)

    if not results:
        return f"No data found for '{county}'. Try a county name like 'Cumberland', 'York', or 'Penobscot'."

    county_name = results[0].get("county", county) if results else county
    output = [f"Permit trends — {county_name} County ({start_year}–{end_year})\n"]
    output.append(f"{'Year':>6} {'Total':>7} {'SF':>7} {'2-unit':>7} {'3-4u':>6} {'5+u':>7} {'Value ($M)':>11}")
    output.append("-" * 60)
    for r in results:
        if "error" in r:
            output.append(f"{r['year']:>6}  (data unavailable: {r['error']})")
        else:
            output.append(
                f"{r['year']:>6} {r['total_units']:>7,} {r['single_family_units']:>7,} "
                f"{r['two_unit_units']:>7,} {r['three_four_unit_units']:>6,} "
                f"{r['five_plus_unit_units']:>7,} {r['total_value']/1_000_000:>10.1f}"
            )

    if len(results) >= 2:
        first = results[0].get("total_units", 0)
        last = results[-1].get("total_units", 0)
        if first > 0:
            change_pct = (last - first) / first * 100
            output.append(f"\nChange {start_year}–{end_year}: {last - first:+,} units ({change_pct:+.1f}%)")

    return "\n".join(output)


@mcp.tool()
async def compare_counties(counties: list[str], year: int = 2023) -> str:
    """Compare housing permit activity across multiple Maine counties for a given year.

    Useful for benchmarking counties against each other — e.g., comparing coastal
    counties, comparing high-growth vs. rural counties, or highlighting gaps.

    Args:
        counties: List of county names to compare (e.g., ["Cumberland", "York", "Penobscot"]).
        year: The year to compare (2004–2023). Defaults to 2023.
    """
    if year < 2004 or year > 2023:
        return "Error: year must be between 2004 and 2023."

    try:
        all_rows = await fetch_county_data(year)
    except httpx.HTTPError as e:
        return f"Error fetching data: {e}"

    matched = []
    not_found = []
    for name in counties:
        row = next((r for r in all_rows if name.lower() in r["county"].lower()), None)
        if row:
            matched.append(row)
        else:
            not_found.append(name)

    if not matched:
        return f"None of the specified counties were found. Try names like 'Cumberland', 'York', 'Penobscot'."

    output = [f"County comparison — {year}\n"]
    output.append(f"{'County':<35} {'Total':>7} {'SF':>7} {'2u':>5} {'3-4u':>5} {'5+u':>5} {'Value ($M)':>11}")
    output.append("-" * 80)
    for r in sorted(matched, key=lambda x: x["total_units"], reverse=True):
        output.append(
            f"{r['county']:<35} {r['total_units']:>7,} {r['single_family_units']:>7,} "
            f"{r['two_unit_units']:>5,} {r['three_four_unit_units']:>5,} "
            f"{r['five_plus_unit_units']:>5,} {r['total_value']/1_000_000:>10.1f}"
        )
    if not_found:
        output.append(f"\nNot found: {', '.join(not_found)}")

    return "\n".join(output)


@mcp.tool()
async def statewide_trend(start_year: int = 2010, end_year: int = 2023) -> str:
    """Get Maine statewide housing permit totals by year, showing production trends over time.

    Aggregates all counties into a statewide total per year. Good for understanding
    the big picture — is Maine producing more or fewer housing units over time?
    Breaks out single-family vs. multifamily to show shifts in housing mix.

    Args:
        start_year: First year (2004–2023). Defaults to 2010.
        end_year: Last year (2004–2023). Defaults to 2023.
    """
    if start_year < 2004 or end_year > 2023 or start_year > end_year:
        return "Error: years must be between 2004 and 2023."

    output = [f"Maine statewide housing permit trend ({start_year}–{end_year})\n"]
    output.append(f"{'Year':>6} {'Total':>8} {'SF':>8} {'Multifamily':>12} {'SF%':>5} {'Value ($M)':>11}")
    output.append("-" * 58)

    yearly = []
    for year in range(start_year, end_year + 1):
        try:
            rows = await fetch_county_data(year)
        except httpx.HTTPError:
            output.append(f"{year:>6}  (data unavailable)")
            continue

        sf = sum(r["single_family_units"] for r in rows)
        mf = sum(r["two_unit_units"] + r["three_four_unit_units"] + r["five_plus_unit_units"] for r in rows)
        total = sf + mf
        value = sum(r["total_value"] for r in rows)
        sf_pct = sf / total * 100 if total > 0 else 0
        yearly.append((year, total, sf, mf, value))
        output.append(f"{year:>6} {total:>8,} {sf:>8,} {mf:>12,} {sf_pct:>4.0f}% {value/1_000_000:>10.1f}")

    if len(yearly) >= 2:
        first_total = yearly[0][1]
        last_total = yearly[-1][1]
        if first_total > 0:
            change_pct = (last_total - first_total) / first_total * 100
            output.append(f"\nChange {start_year}–{end_year}: {last_total - first_total:+,} units ({change_pct:+.1f}%)")

    return "\n".join(output)


if __name__ == "__main__":
    mcp.run()
