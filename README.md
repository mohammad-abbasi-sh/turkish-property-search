# turkish-property-search — compare Turkish listings like a buyer, not a browser

A deterministic **Agent Skill** for the most expensive comparison most
people in Turkey make a few times in their lives: buying or renting a
flat. Search Sahibinden, Emlakjet and Hepsiemlak, then let the skill do
the honest maths — normalise every listing into one shape, rank by
price/m² on a comparable (net) basis, price the whole transaction, and
flag the ten trap patterns before you pay a kapora.

No model calls. No downloads. No API keys. Python 3.8+ standard library
only.

> **Türkçe sürüm:** [README-tr.md](README-tr.md)

## The problem

```
Buyer opens 20 tabs:           Agent (guessing) ranks the headlines:
  Kadıköy 3+1 — 12.500.000 TL     1. Şişli 2+1 — 1 TL        ← bait
  Şişli 2+1   — 1 TL               2. Bodrum villa — $185.000 ← no TL price
  Bodrum villa — $185.000         3. Kadıköy 3+1 — 12.500.000 TL
  Avcılar 2+1 — 4.800.000 TL
    (brüt m² only, kat irtifakı, no iskân)

With turkish-property-search:
$ python3 scripts/turkish_property.py compare listings.json
1. 643 TL/m² (net) — Beşiktaş 2+1 kiralık (Sahibinden)
2. 667 TL/m² (net) — Üsküdar 1+1 kiralık (Emlakjet)
3. 131.579 TL/m² (net) — Kadıköy 3+1 satılık (Emlakjet)
4. 50.526 TL/m² (brut) — Avcılar 2+1 satılık (Hepsiemlak)
— kıyaslanamaz (bait price): Şişli 2+1 · (no TRY price): Bodrum villa

$ python3 scripts/turkish_property.py cost buy kadikoy.json --dask 15000
TOPLAM: 13.315.000 TL (fiyatın %6.5 üzerinde)   ← tapu harcı + fee + KDV + DASK

$ python3 scripts/turkish_property.py check uskudar.json
✗ [TPS-04] depozito 120.000 TL — aylık kiranın 4.0 katı. TBK m.342: en fazla 3 aylık kira.
```

The headline is the smallest part of the deal. A 12.500.000 TL flat
costs 13.300.000 TL once tapu harcı (4%), the buyer service fee (2% +
20% KDV) and DASK are added — and a 30.000 TL/month rent with a
120.000 TL deposit is 30.000 TL over the legal deposit cap before the
contract is even signed.

## What it does

- **Normalise** — Turkish money ("1.250.000 TL", "3,5 milyon TL",
  "$185.000"), rooms ("3+1", "stüdyo"), brüt/net m², aidat, deposit,
  commission, tapu type, EİDS and iskân into one canonical shape.
- **Compare** — rank by price/m², net basis first; brüt-only listings
  rank separately (their m² price looks cheaper than it is); bait
  prices and foreign-currency prices are marked not comparable, never
  ranked.
- **Price the whole deal** — buy: price + tapu harcı 4% + buyer fee 2%
  + 20% KDV + DASK + extras. Rent: lawful deposit cap vs asked deposit,
  upfront payment, first-year total, monthly ongoing (rent + aidat).
- **Check the ten traps (TPS-01..TPS-10)** — bait price, foreign
  currency, missing EİDS, deposit over 3 months' rent (TBK m.342),
  service fee over the cap (sale 4% total / rent one month, KDV
  excl.), risky tapu (kat irtifakı, hisseli), missing iskân, brüt-only
  area, unstated aidat, price/m² outlier vs the set median.
- **MCP server** — the same five tools (`normalize_listing`,
  `check_listing`, `compare_listings`, `total_cost`, `search_guide`)
  for any MCP client, over stdio.

## Install

### Claude Code

```bash
cp -r skills/turkish-property-search ~/.claude/skills/
python3 ~/.claude/skills/turkish-property-search/scripts/turkish_property.py check --help
```

### Claude.ai

Upload `dist/turkish-property-search-skill.zip` (the skill folder as a
zip) as a skill in Claude.ai — no install step, no code runs there; the
SKILL.md and references are the skill.

### Cursor

Copy `cursor/turkish-property-search.mdc` into `.cursor/rules/` (see
`cursor/README.md`). Windsurf, Cline and Continue: the same `.mdc`
content works as a plain rule file — the guide in `cursor/README.md`
covers each one.

## Use

```bash
# 1. normalise what you found (one listing or a list, JSON in)
python3 scripts/turkish_property.py normalize listings.json [--json]

# 2. check one listing (with --comparables for the TPS-10 outlier test)
python3 scripts/turkish_property.py check listing.json [--comparables listings.json] [--json]

# 3. rank the set
python3 scripts/turkish_property.py compare listings.json [--json]

# 4. price the whole deal
python3 scripts/turkish_property.py cost buy  listing.json [--dask N] [--extras N] [--json]
python3 scripts/turkish_property.py cost rent listing.json [--json]
```

Exit codes: `0` = clean / ok · `1` = findings (check) · `2` = usage
error. Input shape and worked examples:
`skills/turkish-property-search/references/examples.md`.

## The gap — honestly

This is the buyer side of a lane whose other sides are taken:

| Project | What it does | Difference |
|---|---|---|
| [redirhan/emlak-ilan](https://github.com/redirhan/emlak-ilan) ★0 | **Seller side:** writes listing text for the three portals + Instagram reel plan + EİDS compliance check (42 rules) | Same portals, opposite job — it helps agents publish, this helps buyers compare |
| [bthnbdk/turkce-ai-skillleri](https://github.com/bthnbdk/turkce-ai-skillleri) ★1 | HepsiEmlak **new-listing trackers** (house + land) + rental-yield analysis | Tracking and yield maths, single portal — no cross-portal search/compare, no total-cost engine, no trap flags |
| [egesnr/turkey-house-buy-vs-rent-skill](https://github.com/egesnr/turkey-house-buy-vs-rent-skill) ★0 | Buy-vs-rent financial engine | One decision (buy or rent), not the search + compare workflow |
| **this skill** | Cross-portal search workflow + normaliser + total-cost engine + TPS-01..TPS-10 checks | The buyer side, with a deterministic tool and tests |

Live Emlakjet data comes from the author's `emlakjet-mcp` server
(Turkey MCP collection); Sahibinden and Hepsiemlak have no public API,
so they are searched in the browser and pasted in. Rates verified
November 2026 from Turkish legal sources (see
`skills/turkish-property-search/references/cost-rules.md`) — re-check
before any transaction. **Not legal advice, not a valuation.**

## Tests

```bash
python3 -m unittest discover -s tests -v
# 73 tests: 61 engine/CLI + 12 MCP end-to-end (real stdio server)
```

## Roadmap

- Sahibinden / Hepsiemlak search adapters if a stable public route
  appears (none exists today — no scraping of login-walled pages).
- Rent-increase calculator (TÜFE 12-month average, TBK m.344) as a
  `cost` subcommand.
- District price/m² reference tables (median by il/ilçe) once a
  licensed data source is available — the engine will never invent
  market prices.
- English-language listing input (foreign buyers searching in English).

## License

MIT — see [LICENSE](LICENSE).
