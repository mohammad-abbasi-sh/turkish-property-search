# Cost rules — Turkish property transactions (verified November 2026)

Every rate the engine uses, with its source. **Re-check before any
transaction** — rates, KDV and regulations change, and this file is a
snapshot, not legal advice. Last verified: 27 November 2026.

## Buy (satılık)

| Item | Rule | Source |
|---|---|---|
| Tapu harcı | **4% of the declared sale value** — 2% buyer + 2% seller (Harçlar Kanunu). Paid at the land registry on transfer. | Long-standing statutory rate; confirm the current rate at the tapu office before signing. |
| Service fee (hizmet bedeli) | **Max 4% of the sale price, KDV excluded, for the whole transaction** — split 2% buyer + 2% seller unless the written contract says otherwise. Only one fee per transaction even if both sides signed separate authorisations. | Taşınmaz Ticareti Hakkında Yönetmelik m.20 (verified against three Turkish legal sources, Nov 2026). |
| KDV on the service fee | **20%** on top of the fee. So the 4% cap costs 4.8% with KDV; the buyer's 2% share costs 2.4% with KDV. | General KDV rate, 20% since 2023. |
| Showing fee | **Forbidden.** No fee may be charged for showing a property (yer gösterme belgesi is free). | Yönetmelik m.19–20 (Nov 2026 sources). |
| Güvenli Ödeme Sistemi | From **1 December 2026**, the non-loan part of the sale price at the tapu must go through the Secure Payment System. | Ticaret Bakanlığı; reported Nov 2026. |

Worked example (engine-verified): 10.000.000 TL sale → tapu harcı
400.000 TL + buyer fee 200.000 TL + KDV 40.000 TL = **10.640.000 TL**
total, 6.4% over the headline.

## Rent (kiralık)

| Item | Rule | Source |
|---|---|---|
| Service fee | **Max one month's rent, KDV excluded.** Split equally unless the written contract says otherwise. | Yönetmelik m.20 (Nov 2026). |
| KDV on the service fee | **20%** on top. | General KDV rate. |
| Deposit (güvence bedeli / depozito) | **Max 3 months' rent** (TBK m.342). Cash deposits must be placed in a time-deposit account in the tenant's name and cannot be withdrawn without the tenant's consent; the landlord must notify the bank of any claim within 3 months of the contract ending or the bank returns it. | TBK m.342; confirmed by three Nov 2026 sources. |
| Rent increase | **Max the TÜFE 12-month average change** (TBK m.344). The 25% cap ended 1 July 2024 and does not apply. | TBK m.344; Nov 2026 sources. |
| DASK | **Mandatory earthquake insurance** (Zorunlu Deprem Sigortası); the policy must be current — tenants need it for utility subscriptions. The premium varies by building age, area and construction; the engine takes it as an input (`--dask`), it never invents one. | DASK / Doğal Afet Sigortaları Kurumu. |
| Payment | Since October 2024, rent of any amount must be paid by bank or PTT transfer (traceability). | Nov 2026 sources. |

## EİDS (all listings)

The Electronic Listing Verification System (EİDS) authorisation is
**mandatory for all property listings as of 2026** — it started with
rentals and workplaces and was extended to sale housing during 2026.
A listing without a visible EİDS link / authorisation is a TPS-03
finding: ask for it in writing; without it, drop the listing.

## Tapu types (sale)

- **Kat Mülkiyeti** — condominium ownership. The safe one.
- **Kat İrtifakı** — construction servitude: the building is not yet
  registered as completed units. Risky (TPS-06) — loans and transfer
  get harder.
- **Hisseli** — shared ownership. Risky (TPS-06).
- **İskân (yapı kullanma izni)** — occupancy permit. Missing iskân
  (TPS-07) blocks mortgage loans and complicates transfer.

## What the engine does NOT know

- The DASK premium for a specific building (input, not computed).
- The current market price of a flat (the engine ranks your set; it
  does not value property).
- Any rate changed after 27 November 2026. The skill prints the
  verification date in its references — if it is stale, re-verify
  before you rely on it.
