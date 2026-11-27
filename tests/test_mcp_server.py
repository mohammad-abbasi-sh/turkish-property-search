#!/usr/bin/env python3
"""MCP end-to-end tests for turkish-property-search.

Spawns the real server over stdio and drives the JSON-RPC lifecycle:
initialize -> tools/list -> tools/call for every tool.

Run: python3 -m unittest tests.test_mcp_server -v
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVER = HERE.parent / "mcp-server" / "turkish_property_mcp_server.py"
FIXTURES = HERE / "fixtures" / "listings.json"


def drive(requests):
    """Send newline-delimited JSON-RPC requests, return responses."""
    proc = subprocess.run(
        [sys.executable, str(SERVER)],
        input="\n".join(json.dumps(r) for r in requests) + "\n",
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr
    out = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def rpc_call(tool, args, req_id):
    return {"jsonrpc": "2.0", "id": req_id, "method": "tools/call",
            "params": {"name": tool, "arguments": args}}


def text_of(resp):
    return resp["result"]["content"][0]["text"]


def load_fixtures():
    with open(FIXTURES, encoding="utf-8") as fh:
        return json.load(fh)


KADIKOY = [r for r in load_fixtures() if r["id"] == "kadikoy-3plus1-sale"][0]
BAIT = [r for r in load_fixtures() if r["id"] == "bait-1tl"][0]
RENT = [r for r in load_fixtures() if r["id"] == "besiktas-2plus1-rent"][0]


class TestMCP(unittest.TestCase):
    def test_initialize_and_list(self):
        resps = drive([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "test", "version": "0"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        ])
        self.assertEqual(len(resps), 2)
        init = resps[0]["result"]
        self.assertEqual(init["serverInfo"]["name"], "turkish-property-search")
        tools = resps[1]["result"]["tools"]
        names = {t["name"] for t in tools}
        self.assertEqual(names, {"normalize_listing", "check_listing",
                                 "compare_listings", "total_cost",
                                 "search_guide"})

    def test_normalize_listing(self):
        resps = drive([rpc_call("normalize_listing", {"listing": KADIKOY}, 1)])
        text = text_of(resps[0])
        self.assertIn("12.500.000 TL", text)
        self.assertIn("131.579", text)  # price/m² on net basis

    def test_normalize_listing_json(self):
        resps = drive([rpc_call("normalize_listing",
                                {"listing": KADIKOY, "format": "json"}, 1)])
        payload = json.loads(text_of(resps[0]))
        self.assertEqual(payload[0]["price_try"], 12500000)
        self.assertEqual(payload[0]["price_per_m2_basis"], "net")

    def test_check_listing_clean(self):
        resps = drive([rpc_call("check_listing", {"listing": KADIKOY}, 1)])
        self.assertIn("temiz", text_of(resps[0]))

    def test_check_listing_bait(self):
        resps = drive([rpc_call("check_listing", {"listing": BAIT}, 1)])
        self.assertIn("TPS-01", text_of(resps[0]))

    def test_check_listing_with_comparables(self):
        # Kadikoy (131.579/m²) vs the fixture set whose median m² price
        # is dragged down by the rent listings -> TPS-10 outlier fires.
        resps = drive([rpc_call("check_listing",
                                {"listing": KADIKOY,
                                 "comparables": load_fixtures()}, 1)])
        text = text_of(resps[0])
        self.assertIn("TPS-10", text)
        self.assertNotIn("error:", text)

    def test_compare_listings(self):
        resps = drive([rpc_call("compare_listings",
                                {"listings": load_fixtures()}, 1)])
        text = text_of(resps[0])
        self.assertIn("/m²", text)
        self.assertIn("kıyaslanamaz", text)

    def test_total_cost_buy(self):
        resps = drive([rpc_call("total_cost",
                                {"kind": "buy", "listing": KADIKOY}, 1)])
        self.assertIn("13.300.000 TL", text_of(resps[0]))  # 12.5M + 500k + 250k + 50k

    def test_total_cost_rent(self):
        resps = drive([rpc_call("total_cost",
                                {"kind": "rent", "listing": RENT}, 1)])
        self.assertIn("189.000 TL", text_of(resps[0]))  # upfront

    def test_search_guide(self):
        resps = drive([rpc_call("search_guide", {}, 1)])
        text = text_of(resps[0])
        self.assertIn("Sahibinden", text)
        self.assertIn("Emlakjet", text)
        self.assertIn("Hepsiemlak", text)

    def test_unknown_tool(self):
        resps = drive([rpc_call("no_such_tool", {}, 1)])
        self.assertIn("error", resps[0])

    def test_missing_listing_arg(self):
        resps = drive([rpc_call("check_listing", {}, 1)])
        self.assertTrue(resps[0]["result"].get("isError"))
        self.assertIn("requires a 'listing' object", text_of(resps[0]))


if __name__ == "__main__":
    unittest.main()
