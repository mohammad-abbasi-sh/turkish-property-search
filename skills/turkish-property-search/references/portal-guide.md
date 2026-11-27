# Portal guide — searching Sahibinden, Emlakjet and Hepsiemlak

## The three portals

| Portal | What it is | Live data route |
|---|---|---|
| **Sahibinden** (sahibinden.com) | The biggest Turkish listing portal; most agents list here first. | Browser only — no public API. Search in the browser, paste listings into this skill. |
| **Emlakjet** (emlakjet.com) | Large portal; search pages and detail pages parse cleanly. | **`emlakjet-mcp`** (same author's Turkey MCP collection): `parse_search` / `parse_detail` / `filter_listings` / `price_stats`. Its output dicts feed straight into `normalize`. |
| **Hepsiemlak** (hepsiemlak.com) | Major portal, strong in rentals. | Browser only — no public API. |

No portal covers the whole market. Search all three; the same flat
often appears on two portals at different prices, and the cheapest
headline is usually the bait.

## Search workflow

1. **Filters that matter.** Purpose (satılık/kiralik) → city + district
   (il/ilçe) → rooms (3+1) → **net m² minimum** (never filter on brüt
   alone — you will compare brüt against net later) → price range with
   a floor (a 1 TL floor invites bait; set the floor near your real
   minimum) → building age max if it matters to you.
2. **Sort twice.** First by newest (to see what just landed), then by
   price ascending (to spot the outliers — the bait sits at the top,
   the inflated ones at the bottom). Outliers are TPS-10 candidates.
3. **Save, don't memorise.** Save every candidate (portal link + id).
   Dedup by photos and address: the same flat re-listed by three
   agents is one flat, not three options.
4. **Normalise before you compare.** Paste the saved listings into one
   JSON file and run `normalize`, then `compare`. Never rank raw
   headlines: one is in dollars (TPS-02), one is brüt-only (TPS-08),
   one hides the aidat (TPS-09).
5. **Check each finalist.** Run `check` with `--comparables` pointing
   at the whole set, so TPS-10 can use the set median. Read every
   finding; an error (✗) is a reason to drop the listing unless the
   agent answers it in writing.
6. **Price the whole deal.** Run `cost buy` / `cost rent` on the
   finalists. The cheapest headline is rarely the cheapest deal once
   tapu harcı, the service fee, the deposit and a year of aidat are
   added.

## Pre-viewing questions (ask in writing)

- Net m²? (Brüt/net ayrımı — TPS-08.)
- Tapu türü: kat mülkiyeti mi? İskân var mı? (TPS-06, TPS-07.)
- EİDS linki / yetki belge numarası? (TPS-03.)
- Aidat ne kadar, neleri kapsıyor? (ısıtma, asansör, güvenlik, otopark — TPS-09.)
- Rent: depozito kaç aylık? (Max 3 — TPS-04.) Hizmet bedeli ne kadar?
  (Max 1 aylık kira + KDV — TPS-05.)
- Sale: hizmet bedeli ne kadar? (Alıcı payı max %2 + KDV — TPS-05.)
- Bina yaşı, deprem hasar tespiti (e-Devlet), ısıtma tipi, son
  tadilat tarihi.
- **Kapora yok** — tapu ve iskân görülmeden kapora ödenmez.

## Red flags while browsing

- "1 TL", "fiyat için DM", a price in USD/EUR with no TL price.
- Photos from a neighbouring parcel, AI-furnished photos with no
  disclosure, a sea view the flat cannot have.
- "Garantili kira getirisi", "imar gelecek" — promises the listing
  cannot keep.
- A showing fee (yer gösterme ücreti) — forbidden by the Yönetmelik.
- The agent refuses to give the EİDS link, the yetki belge no, or the
  tapu type in writing.
