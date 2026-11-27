#!/usr/bin/env python3
"""Tests for turkish-property-search — the deterministic engine.

Run: python3 -m unittest tests.test_turkish_property -v
from the repository root, or: python3 -m unittest discover -s tests -v
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ENGINE = (ROOT / "skills" / "turkish-property-search" / "scripts"
          / "turkish_property.py")
FIXTURES = HERE / "fixtures" / "listings.json"

sys.path.insert(0, str(ENGINE.parent))
import turkish_property as tp  # noqa: E402


def load_fixtures():
    with open(FIXTURES, encoding="utf-8") as fh:
        return json.load(fh)


def norm(fid):
    for raw in load_fixtures():
        if raw["id"] == fid:
            return tp.normalize_listing(raw)
    raise KeyError(fid)


class TestParseMoney(unittest.TestCase):
    def test_plain_try(self):
        self.assertEqual(tp.parse_money("12.500.000 TL")["amount"], 12500000)
        self.assertEqual(tp.parse_money("12.500.000 TL")["currency"], "TRY")

    def test_lira_sign(self):
        self.assertEqual(tp.parse_money("1.250.000₺")["amount"], 1250000)
        self.assertEqual(tp.parse_money("₺1.250.000")["amount"], 1250000)

    def test_monthly_suffix(self):
        self.assertEqual(tp.parse_money("45.000 TL/ay")["amount"], 45000)

    def test_usd(self):
        p = tp.parse_money("$185.000")
        self.assertEqual((p["amount"], p["currency"]), (185000, "USD"))

    def test_eur_word(self):
        p = tp.parse_money("30.000 Euro")
        self.assertEqual((p["amount"], p["currency"]), (30000, "EUR"))

    def test_milyon(self):
        self.assertEqual(tp.parse_money("3,5 milyon TL")["amount"], 3500000)

    def test_bin(self):
        self.assertEqual(tp.parse_money("850 bin TL")["amount"], 850000)

    def test_milyar(self):
        self.assertEqual(tp.parse_money("2,5 milyar TL")["amount"], 2500000000)

    def test_bait_one_lira(self):
        self.assertEqual(tp.parse_money("1 TL")["amount"], 1)

    def test_no_price(self):
        self.assertIsNone(tp.parse_money("Fiyat Sor"))
        self.assertIsNone(tp.parse_money("Belirtilmemiş"))
        self.assertIsNone(tp.parse_money(""))
        self.assertIsNone(tp.parse_money(None))

    def test_int_input(self):
        self.assertEqual(tp.parse_money(45000)["amount"], 45000)

    def test_decimal_comma(self):
        self.assertEqual(tp.parse_money("12.500,60 TL")["amount"], 12501)


class TestFormatMoney(unittest.TestCase):
    def test_grouping(self):
        self.assertEqual(tp.format_money(12500000), "12.500.000 TL")
        self.assertEqual(tp.format_money(45000), "45.000 TL")
        self.assertEqual(tp.format_money(0), "0 TL")
        self.assertEqual(tp.format_money(None), "—")
        self.assertEqual(tp.format_money(185000, "USD"), "185.000 $")


class TestParseRooms(unittest.TestCase):
    def test_plus_notation(self):
        self.assertEqual(tp.parse_rooms("3+1"), (3, 1))
        self.assertEqual(tp.parse_rooms("4+2"), (4, 2))
        self.assertEqual(tp.parse_rooms("1+0"), (1, 0))

    def test_studio(self):
        self.assertEqual(tp.parse_rooms("stüdyo"), (1, 0))
        self.assertEqual(tp.parse_rooms("Studio daire"), (1, 0))

    def test_words(self):
        self.assertEqual(tp.parse_rooms("3 oda 1 salon"), (3, 1))

    def test_none(self):
        self.assertIsNone(tp.parse_rooms(None))
        self.assertIsNone(tp.parse_rooms(""))
        self.assertIsNone(tp.parse_rooms("belirsiz"))


class TestParseArea(unittest.TestCase):
    def test_labelled(self):
        a = tp.parse_area("120 m² brüt, 95 m² net")
        self.assertEqual((a["brut"], a["net"]), (120, 95))

    def test_prefix_labels(self):
        a = tp.parse_area("Brüt 120 m² / Net 95 m²")
        self.assertEqual((a["brut"], a["net"]), (120, 95))

    def test_bare(self):
        a = tp.parse_area("120 m²")
        self.assertEqual(a["unspecified"], 120)
        self.assertIsNone(a["brut"])

    def test_number_input(self):
        a = tp.parse_area(120)
        self.assertEqual(a["unspecified"], 120)

    def test_none(self):
        a = tp.parse_area(None)
        self.assertEqual(a, {"brut": None, "net": None, "unspecified": None})


class TestNormalize(unittest.TestCase):
    def test_kadikoy_sale(self):
        n = norm("kadikoy-3plus1-sale")
        self.assertEqual(n["price_try"], 12500000)
        self.assertEqual(n["rooms"], "3+1")
        self.assertEqual(n["area_net_m2"], 95)
        self.assertEqual(n["area_brut_m2"], 120)
        self.assertEqual(n["aidat_try"], 3500)
        self.assertTrue(n["eids"])
        self.assertTrue(n["iskan"])
        self.assertEqual(n["price_per_m2_try"], round(12500000 / 95))
        self.assertEqual(n["price_per_m2_basis"], "net")
        self.assertEqual(n["parse_notes"], [])

    def test_rent_fixture(self):
        n = norm("besiktas-2plus1-rent")
        self.assertEqual(n["purpose"], "kiralik")
        self.assertEqual(n["price_try"], 45000)
        self.assertEqual(n["deposit_try"], 90000)

    def test_fx_price(self):
        n = norm("fx-price")
        self.assertIsNone(n["price_try"])
        self.assertEqual(n["price_currency"], "USD")
        self.assertEqual(n["price_foreign"], 185000)
        self.assertIn("price is in USD, not TRY", n["parse_notes"])

    def test_bait_price(self):
        n = norm("bait-1tl")
        self.assertEqual(n["price_try"], 1)

    def test_tapu_lowercased(self):
        n = norm("risky-tapu")
        # dotted capital İ must become plain i, not i + combining dot
        self.assertEqual(n["tapu"], "kat irtifakı")


class TestPricePerM2(unittest.TestCase):
    def test_net_preferred(self):
        n = norm("kadikoy-3plus1-sale")
        ppm, basis = tp.price_per_m2(n)
        self.assertEqual((ppm, basis), (round(12500000 / 95), "net"))

    def test_brut_fallback(self):
        n = norm("risky-tapu")
        ppm, basis = tp.price_per_m2(n)
        self.assertEqual((ppm, basis), (round(4800000 / 95), "brut"))

    def test_no_price(self):
        n = norm("fx-price")
        self.assertEqual(tp.price_per_m2(n), (None, None))


class TestTotalCostBuy(unittest.TestCase):
    def test_exact_math_10m(self):
        n = tp.normalize_listing({"price": "10.000.000 TL", "purpose": "satilik"})
        c = tp.total_cost_buy(n)
        self.assertEqual(c["tapu_harci_try"], 400000)       # 4%
        self.assertEqual(c["commission_try"], 200000)       # buyer 2%
        self.assertEqual(c["commission_kdv_try"], 40000)    # 20% KDV
        self.assertEqual(c["total_try"], 10640000)
        self.assertEqual(c["over_headline_try"], 640000)
        self.assertEqual(c["over_headline_pct"], 6.4)

    def test_with_dask_and_extras(self):
        n = tp.normalize_listing({"price": "12.500.000 TL", "purpose": "satilik"})
        c = tp.total_cost_buy(n, dask_try=15000, extras_try=50000)
        self.assertEqual(c["tapu_harci_try"], 500000)
        self.assertEqual(c["commission_try"], 250000)
        self.assertEqual(c["commission_kdv_try"], 50000)
        self.assertEqual(c["total_try"], 12500000 + 500000 + 250000 + 50000 + 15000 + 50000)

    def test_needs_try_price(self):
        n = norm("fx-price")
        with self.assertRaises(ValueError):
            tp.total_cost_buy(n)


class TestTotalCostRent(unittest.TestCase):
    def test_exact_math(self):
        n = norm("besiktas-2plus1-rent")
        c = tp.total_cost_rent(n)
        self.assertEqual(c["monthly_rent_try"], 45000)
        self.assertEqual(c["deposit_asked_try"], 90000)
        self.assertEqual(c["deposit_lawful_max_try"], 135000)
        self.assertEqual(c["deposit_over_cap_try"], 0)
        self.assertEqual(c["commission_try"], 45000)
        self.assertEqual(c["commission_kdv_try"], 9000)
        self.assertEqual(c["upfront_try"], 90000 + 45000 + 45000 + 9000)
        self.assertEqual(c["first_year_try"], 90000 + 12 * 45000 + 54000 + 12 * 2000)
        self.assertEqual(c["monthly_ongoing_try"], 47000)

    def test_deposit_over_cap_reported(self):
        n = norm("rent-deposit-4x")
        c = tp.total_cost_rent(n)
        self.assertEqual(c["deposit_asked_try"], 120000)
        self.assertEqual(c["deposit_lawful_max_try"], 90000)
        self.assertEqual(c["deposit_over_cap_try"], 30000)


class TestChecks(unittest.TestCase):
    def test_clean_listing_no_flags(self):
        flags = tp.check_listing(norm("kadikoy-3plus1-sale"))
        self.assertEqual(flags, [])

    def test_tps01_bait(self):
        flags = tp.check_listing(norm("bait-1tl"))
        rules = {f["rule"] for f in flags}
        self.assertIn("TPS-01", rules)
        bait = [f for f in flags if f["rule"] == "TPS-01"][0]
        self.assertEqual(bait["severity"], "error")

    def test_tps02_fx(self):
        flags = tp.check_listing(norm("fx-price"))
        self.assertIn("TPS-02", {f["rule"] for f in flags})

    def test_tps03_no_eids(self):
        flags = tp.check_listing(norm("rent-deposit-4x"))
        self.assertIn("TPS-03", {f["rule"] for f in flags})

    def test_tps04_deposit_4x(self):
        flags = tp.check_listing(norm("rent-deposit-4x"))
        tps04 = [f for f in flags if f["rule"] == "TPS-04"]
        self.assertEqual(len(tps04), 1)
        self.assertEqual(tps04[0]["severity"], "error")

    def test_tps04_ok_at_2x(self):
        flags = tp.check_listing(norm("besiktas-2plus1-rent"))
        self.assertNotIn("TPS-04", {f["rule"] for f in flags})

    def test_tps05_commission_over_cap_sale(self):
        n = tp.normalize_listing({"price": "10.000.000 TL", "purpose": "satilik",
                                  "commission": "350.000 TL", "eids": True,
                                  "tapu": "Kat Mülkiyeti", "iskan": True,
                                  "aidat": "1.000 TL", "area": "100 m² net"})
        flags = tp.check_listing(n)
        self.assertIn("TPS-05", {f["rule"] for f in flags})

    def test_tps05_commission_at_cap_ok(self):
        n = tp.normalize_listing({"price": "10.000.000 TL", "purpose": "satilik",
                                  "commission": "240.000 TL", "eids": True,
                                  "tapu": "Kat Mülkiyeti", "iskan": True,
                                  "aidat": "1.000 TL", "area": "100 m² net"})
        flags = tp.check_listing(n)
        self.assertNotIn("TPS-05", {f["rule"] for f in flags})

    def test_tps06_risky_tapu(self):
        flags = tp.check_listing(norm("risky-tapu"))
        tps06 = [f for f in flags if f["rule"] == "TPS-06"]
        self.assertEqual(len(tps06), 1)
        self.assertEqual(tps06[0]["severity"], "error")

    def test_tps07_no_iskan(self):
        flags = tp.check_listing(norm("risky-tapu"))
        self.assertIn("TPS-07", {f["rule"] for f in flags})

    def test_tps08_brut_only(self):
        flags = tp.check_listing(norm("risky-tapu"))
        self.assertIn("TPS-08", {f["rule"] for f in flags})

    def test_tps09_aidat_missing(self):
        flags = tp.check_listing(norm("bait-1tl"))
        self.assertIn("TPS-09", {f["rule"] for f in flags})

    def test_tps10_outlier(self):
        base = [norm("kadikoy-3plus1-sale"), norm("besiktas-2plus1-rent")]
        pricey = tp.normalize_listing({
            "price": "25.000.000 TL", "purpose": "satilik",
            "area": "95 m² net", "eids": True, "tapu": "Kat Mülkiyeti",
            "iskan": True, "aidat": "3.000 TL"})
        flags = tp.check_listing(pricey, comparables=base)
        # median (upper) of {131579, 643} is 131579; 263158 is 100% above
        self.assertIn("TPS-10", {f["rule"] for f in flags})

    def test_tps10_skipped_without_comparables(self):
        flags = tp.check_listing(norm("kadikoy-3plus1-sale"))
        self.assertNotIn("TPS-10", {f["rule"] for f in flags})


class TestCompare(unittest.TestCase):
    def test_ranking_by_price_per_m2(self):
        result = tp.compare_listings(load_fixtures())
        ranked = result["ranked"]
        # net-basis rows first (ascending), then brut-only rows
        net_rows = [r for r in ranked if r["price_per_m2_basis"] == "net"]
        brut_rows = [r for r in ranked if r["price_per_m2_basis"] == "brut"]
        self.assertEqual([r["price_per_m2_try"] for r in net_rows],
                         sorted(r["price_per_m2_try"] for r in net_rows))
        self.assertEqual(ranked[0]["id"], "besiktas-2plus1-rent")  # 643/m² net
        self.assertEqual(ranked[-1]["id"], "risky-tapu")  # brut-only sorts last
        self.assertEqual(brut_rows[0]["id"], "risky-tapu")

    def test_bait_and_fx_not_comparable(self):
        result = tp.compare_listings(load_fixtures())
        ids = {r["id"] for r in result["not_comparable"]}
        self.assertIn("bait-1tl", ids)
        self.assertIn("fx-price", ids)
        reasons = {r["id"]: r["reason"] for r in result["not_comparable"]}
        self.assertIn("TPS-01", reasons["bait-1tl"])

    def test_net_basis_sorts_first(self):
        a = tp.normalize_listing({"id": "a", "price": "10.000.000 TL",
                                  "area": "100 m² brüt", "purpose": "satilik"})
        b = tp.normalize_listing({"id": "b", "price": "10.000.000 TL",
                                  "area": "100 m² net", "purpose": "satilik"})
        result = tp.compare_listings([a, b])
        self.assertEqual(result["ranked"][0]["id"], "b")  # net basis first


class TestCLI(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(ENGINE), *args],
                              capture_output=True, text=True, timeout=60)

    def test_check_clean_exit_0(self):
        with open("/tmp/tps-clean.json", "w", encoding="utf-8") as fh:
            json.dump([r for r in load_fixtures()
                       if r["id"] == "kadikoy-3plus1-sale"][0], fh)
        proc = self.run_cli("check", "/tmp/tps-clean.json")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("temiz", proc.stdout)

    def test_check_flags_exit_1(self):
        with open("/tmp/tps-bait.json", "w", encoding="utf-8") as fh:
            json.dump([r for r in load_fixtures() if r["id"] == "bait-1tl"][0], fh)
        proc = self.run_cli("check", "/tmp/tps-bait.json")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("TPS-01", proc.stdout)

    def test_check_json(self):
        with open("/tmp/tps-bait.json", "w", encoding="utf-8") as fh:
            json.dump([r for r in load_fixtures() if r["id"] == "bait-1tl"][0], fh)
        proc = self.run_cli("check", "/tmp/tps-bait.json", "--json")
        self.assertEqual(proc.returncode, 1)
        payload = json.loads(proc.stdout)
        self.assertIn("TPS-01", {f["rule"] for f in payload["flags"]})

    def test_compare_cli(self):
        proc = self.run_cli("compare", str(FIXTURES))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("/m²", proc.stdout)
        self.assertIn("kıyaslanamaz", proc.stdout)

    def test_cost_buy_cli(self):
        with open("/tmp/tps-buy.json", "w", encoding="utf-8") as fh:
            json.dump({"price": "10.000.000 TL", "purpose": "satilik"}, fh)
        proc = self.run_cli("cost", "buy", "/tmp/tps-buy.json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("10.640.000 TL", proc.stdout)

    def test_cost_rent_cli(self):
        with open("/tmp/tps-rent.json", "w", encoding="utf-8") as fh:
            json.dump([r for r in load_fixtures()
                       if r["id"] == "besiktas-2plus1-rent"][0], fh)
        proc = self.run_cli("cost", "rent", "/tmp/tps-rent.json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("189.000 TL", proc.stdout)  # upfront

    def test_normalize_cli(self):
        proc = self.run_cli("normalize", str(FIXTURES), "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(len(payload), 6)

    def test_missing_file_exit_2(self):
        proc = self.run_cli("check", "/tmp/tps-no-such-file.json")
        self.assertEqual(proc.returncode, 2)

    def test_bad_json_exit_2(self):
        with open("/tmp/tps-bad.json", "w", encoding="utf-8") as fh:
            fh.write("{not json")
        proc = self.run_cli("check", "/tmp/tps-bad.json")
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
