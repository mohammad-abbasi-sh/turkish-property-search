---
name: turkish-property-search
description: Search and compare Turkish property listings (Sahibinden, Emlakjet, Hepsiemlak) like a buyer, not a browser — normalise listings into one shape, rank by price/m² on a comparable (net) basis, price the whole transaction (tapu harcı, service fee, deposit, aidat), and flag the ten trap patterns TPS-01..TPS-10. Use when comparing flats or houses to buy or rent in Turkey, when an agent must not compare headline prices, brüt m² against net m², or a bait "1 TL" listing against real ones. Never rank by headline price alone.
---

# Turkish property search — compare the whole deal, not the headline

Every Turkish property search ends the same way: twenty open tabs, three
portals, headline prices that cannot be compared — one flat is priced in
dollars, one quotes brüt m², one hides the aidat, one asks four months'
deposit, and the cheapest one is a "1 TL" bait. Agents make it worse by
ranking the headlines: the bait wins, the buyer loses a weekend and
sometimes a kapora.

This skill makes the comparison deterministic: one zero-dependency stdlib
tool normalises every listing into the same shape, prices the whole
transaction (not just the headline), ranks by price/m² on a comparable
basis, and flags the ten trap patterns. No model calls. No downloads.
No API keys. Python 3.8+ standard library only.

## The contract

1. **Search all three portals, then normalise.** Sahibinden, Emlakjet
   and Hepsiemlak list the same flats at different prices. Live search
   is not this tool's job: Emlakjet live data comes from the
   `emlakjet-mcp` server; Sahibinden and Hepsiemlak have no public API,
   so search them in the browser and paste what you found here. Then:

   ```bash
   python3 scripts/turkish_property.py normalize listings.json [--json]
   python3 scripts/turkish_property.py check listing.json [--comparables listings.json] [--json]
   python3 scripts/turkish_property.py compare listings.json [--json]
   python3 scripts/turkish_property.py cost buy  listing.json [--dask N] [--extras N] [--json]
   python3 scripts/turkish_property.py cost rent listing.json [--json]
   ```

   Input is JSON: one listing object, or a list. See
   `references/examples.md` for the exact shape. Exit codes: `0` =
   clean / ok · `1` = findings (check) · `2` = usage error.

2. **Rank by price/m² on the net basis — and by total cost.** The
   headline is the smallest part of the deal:

   ```bash
   $ python3 scripts/turkish_property.py cost buy kadikoy.json
   fiyat: 12.500.000 TL
   tapu harcı (%4): 500.000 TL
   hizmet bedeli (alıcı %2): 250.000 TL
     + KDV (%20): 50.000 TL
   TOPLAM: 13.300.000 TL (fiyatın %6.4 üzerinde)
   ```

   `compare` sorts net-basis listings first (a brüt-only listing can
   never be ranked against a net one — its m² price looks cheaper than
   it is) and marks bait prices and foreign-currency prices as not
   comparable. `cost rent` reports the lawful deposit cap next to the
   asked deposit, the upfront payment, and the first-year total.

3. **Check every listing for the ten traps.** `check` is conservative:
   it only flags what it can decide. A clean report is not proof the
   listing is honest — it is proof these ten traps were not found.

   | ID | What it catches | Example |
   |---|---|---|
   | TPS-01 | bait price / no price | `1 TL`, `Fiyat Sor` |
   | TPS-02 | price in foreign currency | `$185.000` — no TL price to compare |
   | TPS-03 | no EİDS authorisation visible | EİDS is mandatory for all listings (2026) |
   | TPS-04 | deposit over 3 months' rent | 120.000 TL on a 30.000 TL rent (TBK m.342) |
   | TPS-05 | service fee over the legal cap | sale: buyer share over 2% + KDV; rent: over 1 month + KDV |
   | TPS-06 | risky tapu type | `Kat İrtifakı`, `Hisseli` — not kat mülkiyeti |
   | TPS-07 | no iskân (occupancy permit) | sale without iskân blocks loans and transfer |
   | TPS-08 | brüt-only (or unlabelled) area | m² price is not comparable |
   | TPS-09 | aidat not stated | monthly cost unknown |
   | TPS-10 | price/m² outlier vs the set | >40% off the set median — bait or inflated |

   ```bash
   $ python3 scripts/turkish_property.py check bait.json
   ✗ [TPS-01] fiyat 1 TL — yem fiyat: gerçek bir satış/kira bedeli değil...
   ! [TPS-09] aidat belirtilmemiş — aylık gider bilinmiyor.
   ```

4. **Ask in writing before a viewing.** Net m², tapu type, iskân,
   aidat and what it covers, EİDS link / yetki belge no, deposit, and
   the service fee. The full question list is in
   `references/portal-guide.md`. Never pay kapora before seeing the
   tapu and the iskân.

## What this skill is not

- **Not a live search tool.** It cannot open Sahibinden or Hepsiemlak.
  Pair it with `emlakjet-mcp` for Emlakjet live data and with the
  browser for the other two portals.
- **Not legal advice.** Rates and caps are in
  `references/cost-rules.md`, verified November 2026 from Turkish legal
  sources (Taşınmaz Ticareti Hakkında Yönetmelik m.20, TBK m.342/344).
  Re-check before any transaction — rates, KDV and regulations change.
- **Not a valuation.** Price/m² ranking compares the listings you
  found; it does not say what a flat is worth. Location, building age,
  earthquake risk and renovation are outside the ten rules — ask about
  them, do not assume them.
- **Not the seller side.** Writing listing text and checking EİDS
  compliance for agents is `redirhan/emlak-ilan`; tracking new
  HepsiEmlak listings is `bthnbdk/turkce-ai-skillleri`; buy-vs-rent
  maths is `egesnr/turkey-house-buy-vs-rent-skill`. This skill is the
  buyer's side: search, normalise, compare, check — across all three
  portals.

## References

- `references/cost-rules.md` — every rate and cap with its source and
  verification date (tapu harcı 4%, service-fee caps, deposit cap,
  rent-increase rule, DASK, EİDS, Güvenli Ödeme).
- `references/portal-guide.md` — the search workflow per portal:
  filters, sorting, alerts, deduplication, and the pre-viewing
  question list.
- `references/examples.md` — three worked examples with real commands
  and outputs (buy compare, rent check, bait detection).
