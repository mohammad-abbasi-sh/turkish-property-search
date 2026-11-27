#!/usr/bin/env python3
"""MCP server for turkish-property-search — expose the Turkish
property search & compare engine as tools for any MCP client.

Zero-dependency (Python standard library only). Speaks JSON-RPC 2.0
over stdio, newline-delimited, following the MCP lifecycle:

    initialize -> notifications/initialized -> tools/list -> tools/call

Tools:
    normalize_listing
        listing  one listing object (portal, purpose, price, area,
                 rooms, aidat, deposit, tapu, eids, ...) — see
                 skills/turkish-property-search/references/examples.md
        format   "text" (default) or "json"
    check_listing
        listing      one listing object (required)
        comparables  list of listing objects for the TPS-10 outlier
                     test (optional)
        format       "text" (default) or "json"
    compare_listings
        listings  list of listing objects (required)
        format    "text" (default) or "json"
    total_cost
        kind     "buy" or "rent" (required)
        listing  one listing object (required)
        dask     DASK premium in TRY (buy only, default 0)
        extras   other one-off costs in TRY (buy only, default 0)
        format   "text" (default) or "json"
    search_guide
        (no arguments) returns the portal search workflow: how to
        search Sahibinden / Emlakjet / Hepsiemlak, which filters to
        use, and what to verify before a viewing.

The server runs skills/turkish-property-search/scripts/turkish_property.py
as a subprocess; exit-code semantics are preserved in the returned text
(check: 1 = findings; normalize/compare/cost: 0 = ok).
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / "skills" / "turkish-property-search" / "scripts" / "turkish_property.py"

SERVER_INFO = {"name": "turkish-property-search", "version": "1.0.0"}
PROTOCOL_VERSION = "2024-11-05"

SEARCH_GUIDE = """Turkish property search — buyer/renter workflow (Sahibinden / Emlakjet / Hepsiemlak)

1. Search all three portals, not one. Same flats appear on several
   portals at different prices; the cheapest headline is often the
   bait (TPS-01: "1 TL", a price in USD/EUR, or a price far below the
   set median — TPS-10).
2. Filters that matter: purpose (satilik/kiralik), city + district
   (il/ilçe), rooms (3+1), net m² minimum — never compare brüt m²
   against net m² (TPS-08). Sort by newest first, then re-sort by
   price to spot outliers.
3. Emlakjet live data: use the emlakjet-mcp server (part of the
   same author's Turkey MCP collection; it parses Emlakjet search
   pages and detail pages into listing dicts this skill can check).
   Sahibinden and Hepsiemlak have no public API — search them in the
   browser and paste the listings into this skill's tools.
4. Normalise every candidate (normalize_listing), then check each one
   (check_listing) and rank the set (compare_listings). Rank by
   price/m² on the net basis and by total cost (total_cost), never by
   headline price alone.
5. Before a viewing, ask in writing: net m², tapu type (kat mülkiyeti
   vs kat irtifakı), iskân, aidat and what it covers, EİDS link /
   yetki belge no, deposit (max 3 months' rent, TBK m.342), and the
   service fee (sale max 4% total excl. KDV, rent max one month
   excl. KDV). No kapora (deposit) before seeing the tapu and iskân.
6. Rates verified November 2026 (see references/cost-rules.md).
   Re-check before a transaction — rates and regulations change.
   This is not legal advice."""


def run_cli_json(cmd, payload):
    """Run the engine CLI with a JSON payload on stdin; return (code, out, err)."""
    proc = subprocess.run(
        [sys.executable, str(ENGINE), *cmd],
        input=json.dumps(payload, ensure_ascii=False),
        capture_output=True, text=True, timeout=120)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def _with_exit(code, out, err):
    lines = []
    if out:
        lines.append(out)
    if err:
        lines.append("stderr: " + err)
    return "\n".join(lines)


def _fmt(args):
    return ["--json"] if args.get("format") == "json" else []


def tool_normalize_listing(args):
    listing = args.get("listing")
    if not isinstance(listing, dict):
        raise ValueError("normalize_listing requires a 'listing' object")
    code, out, err = run_cli_json(["normalize", "-"] + _fmt(args), listing)
    return _with_exit(code, out, err)


def tool_check_listing(args):
    listing = args.get("listing")
    if not isinstance(listing, dict):
        raise ValueError("check_listing requires a 'listing' object")
    cmd = ["check", "-"] + _fmt(args)
    comparables = args.get("comparables")
    if comparables:
        if not isinstance(comparables, list):
            raise ValueError("'comparables' must be a list of listing objects")
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                        encoding="utf-8") as fh:
            json.dump(comparables, fh, ensure_ascii=False)
            comp_path = fh.name
        cmd += ["--comparables", comp_path]
    code, out, err = run_cli_json(cmd, listing)
    return _with_exit(code, out, err)


def tool_compare_listings(args):
    listings = args.get("listings")
    if not isinstance(listings, list) or not listings:
        raise ValueError("compare_listings requires a non-empty 'listings' list")
    code, out, err = run_cli_json(["compare", "-"] + _fmt(args), listings)
    return _with_exit(code, out, err)


def tool_total_cost(args):
    kind = args.get("kind")
    if kind not in ("buy", "rent"):
        raise ValueError("total_cost requires kind 'buy' or 'rent'")
    listing = args.get("listing")
    if not isinstance(listing, dict):
        raise ValueError("total_cost requires a 'listing' object")
    cmd = ["cost", kind, "-"] + _fmt(args)
    if kind == "buy":
        if args.get("dask") is not None:
            cmd += ["--dask", str(args["dask"])]
        if args.get("extras") is not None:
            cmd += ["--extras", str(args["extras"])]
    code, out, err = run_cli_json(cmd, listing)
    return _with_exit(code, out, err)


def tool_search_guide(args):
    return SEARCH_GUIDE


TOOLS = [
    {
        "name": "normalize_listing",
        "description": (
            "Normalise one Turkish property listing (Sahibinden, "
            "Emlakjet or Hepsiemlak) into the canonical shape: TRY "
            "price parsed from Turkish formatting (1.250.000 TL, "
            "3,5 milyon TL), rooms (3+1), brüt/net m², aidat, deposit, "
            "tapu type, EİDS and iskân flags, and price/m² on the net "
            "basis when available. Use before comparing listings — "
            "never compare raw headline prices."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "listing": {"type": "object",
                            "description": "one listing object: portal, purpose satilik|kiralik, price, area, rooms, aidat, deposit, tapu, eids, iskan"},
                "format": {"type": "string", "enum": ["text", "json"],
                           "description": "output format (default text)"},
            },
            "required": ["listing"],
        },
    },
    {
        "name": "check_listing",
        "description": (
            "Check one Turkish property listing for the ten trap "
            "patterns TPS-01..TPS-10: bait price (1 TL), price in "
            "foreign currency, missing EİDS authorisation, deposit "
            "over 3 months' rent (TBK m.342), service fee over the "
            "legal cap (sale 4% total / rent one month, KDV excl.), "
            "risky tapu (kat irtifakı, hisseli), missing iskân, "
            "brüt-only area, unstated aidat, and price/m² outlier vs "
            "comparables. Conservative: no finding is not proof the "
            "listing is clean."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "listing": {"type": "object",
                            "description": "one listing object"},
                "comparables": {"type": "array",
                                "description": "list of listing objects for the TPS-10 outlier test (optional)"},
                "format": {"type": "string", "enum": ["text", "json"],
                           "description": "output format (default text)"},
            },
            "required": ["listing"],
        },
    },
    {
        "name": "compare_listings",
        "description": (
            "Rank Turkish property listings by price/m² — net basis "
            "first, brüt-only listings ranked separately — and mark "
            "bait prices (TPS-01) and foreign-currency prices as not "
            "comparable. Pass the listings you found on Sahibinden, "
            "Emlakjet and Hepsiemlak; returns the ranking, not a "
            "recommendation to buy."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "listings": {"type": "array",
                             "description": "list of listing objects"},
                "format": {"type": "string", "enum": ["text", "json"],
                           "description": "output format (default text)"},
            },
            "required": ["listings"],
        },
    },
    {
        "name": "total_cost",
        "description": (
            "Full transaction cost of one Turkish listing — the "
            "headline price is only the first line. Buy: price + tapu "
            "harcı 4% + buyer service fee 2% + 20% KDV + DASK + "
            "extras. Rent: deposit (lawful cap 3 months' rent), first "
            "month, service fee (max one month + 20% KDV), aidat x12, "
            "upfront payment and first-year total. Rates verified "
            "November 2026; re-check before a transaction."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": ["buy", "rent"],
                         "description": "'buy' (satilik) or 'rent' (kiralik)"},
                "listing": {"type": "object",
                            "description": "one listing object"},
                "dask": {"type": "integer",
                         "description": "DASK premium in TRY (buy only, default 0)"},
                "extras": {"type": "integer",
                           "description": "other one-off costs in TRY (buy only, default 0)"},
                "format": {"type": "string", "enum": ["text", "json"],
                           "description": "output format (default text)"},
            },
            "required": ["kind", "listing"],
        },
    },
    {
        "name": "search_guide",
        "description": (
            "The buyer/renter search workflow for Turkish property: "
            "search all three portals (Sahibinden, Emlakjet, "
            "Hepsiemlak), which filters to use, how Emlakjet live "
            "data works via the emlakjet-mcp server, and the written "
            "questions to ask before a viewing (net m², tapu, iskân, "
            "aidat, EİDS, deposit cap, service-fee cap)."
        ),
        "inputSchema": {"type": "object", "properties": {}},
    },
]

HANDLERS = {
    "normalize_listing": tool_normalize_listing,
    "check_listing": tool_check_listing,
    "compare_listings": tool_compare_listings,
    "total_cost": tool_total_cost,
    "search_guide": tool_search_guide,
}


def handle(request):
    method = request.get("method", "")
    req_id = request.get("id")
    params = request.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0", "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {
            "jsonrpc": "2.0", "id": req_id,
            "result": {"tools": TOOLS},
        }
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        handler = HANDLERS.get(name)
        if handler is None:
            return {
                "jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32602,
                          "message": f"unknown tool: {name}"},
            }
        try:
            text = handler(arguments)
            return {
                "jsonrpc": "2.0", "id": req_id,
                "result": {"content": [{"type": "text", "text": text}]},
            }
        except Exception as exc:  # noqa: BLE001 - surface as tool error
            return {
                "jsonrpc": "2.0", "id": req_id,
                "result": {"content": [{"type": "text",
                                        "text": f"error: {exc}"}],
                           "isError": True},
            }
    return {
        "jsonrpc": "2.0", "id": req_id,
        "error": {"code": -32601, "message": f"method not found: {method}"},
    }


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle(request)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
