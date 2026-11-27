# Worked examples

All three use the fixture file `tests/fixtures/listings.json` (6
listings: Kadıköy 3+1 sale, Beşiktaş 2+1 rent, a 1 TL bait, a
dollar-priced villa, a 4×-deposit rent, a kat-irtifakı sale). Run them
from the repository root.

## 1. Buy compare — Kadıköy vs the set

```bash
$ python3 skills/turkish-property-search/scripts/turkish_property.py compare tests/fixtures/listings.json
1. 643 TL/m² (net) — 45.000 TL · Beşiktaş 2+1 kiralık daire (Sahibinden)
2. 667 TL/m² (net) — 30.000 TL · Üsküdar 1+1 kiralık daire (Emlakjet)
3. 131.579 TL/m² (net) — 12.500.000 TL · Kadıköy 3+1 satılık daire (Emlakjet)
4. 50.526 TL/m² (brut) — 4.800.000 TL · Avcılar 2+1 satılık daire (Hepsiemlak)
— kıyaslanamaz (bait price (TPS-01) — not a real price): Şişli 2+1 satılık daire
— kıyaslanamaz (no TRY price or no area): Bodrum 4+1 villa
```

Note what the ranking does: net-basis rows first, the brüt-only
Avcılar flat (50.526 TL/m²) sorts after them even though its number
is lower — brüt m² is not comparable to net m². The bait and the
dollar-priced villa are excluded, not ranked.

Then the whole deal for the finalist:

```bash
$ python3 skills/turkish-property-search/scripts/turkish_property.py cost buy kadikoy.json --dask 15000
fiyat: 12.500.000 TL
tapu harcı (%4): 500.000 TL
hizmet bedeli (alıcı %2): 250.000 TL
  + KDV (%20): 50.000 TL
DASK: 15.000 TL
diğer: 0 TL
TOPLAM: 13.315.000 TL (fiyatın %6.5 üzerinde)
```

## 2. Rent check — the 4× deposit

```bash
$ python3 skills/turkish-property-search/scripts/turkish_property.py check uskudar.json
✗ [TPS-04] depozito 120.000 TL — aylık kiranın 4.0 katı. TBK m.342: en fazla 3 aylık kira.
  → Depozitoyu 3 aylık kirayla sınırlayın ve paranın kiracı adına vadeli hesaba yatırılmasını isteyin.
! [TPS-03] EİDS yetkilendirmesi ilanda görünmüyor. ...
```

Exit code is 1 (findings). The first-year maths:

```bash
$ python3 skills/turkish-property-search/scripts/turkish_property.py cost rent uskudar.json
kira: 30.000 TL/ay
depozito (istenen): 120.000 TL (yasal tavan: 90.000 TL)
hizmet bedeli: 30.000 TL + KDV 6.000 TL
aidat: 1.500 TL/ay
ilk gün ödenecek: 186.000 TL
ilk yıl toplam: 534.000 TL
aylık devam: 31.500 TL
```

The 30.000 TL over the deposit cap is money the tenant should never
have paid — the check catches it before the contract, not after.

## 3. Bait detection — the 1 TL flat

```bash
$ python3 skills/turkish-property-search/scripts/turkish_property.py check bait.json
✗ [TPS-01] fiyat 1 TL — yem fiyat: gerçek bir satış/kira bedeli değil, ilanı tıklatmak için yazılmış.
  → İlan sahibine gerçek fiyatı yazılı sorun; cevap yoksa ilanı eleyin.
! [TPS-08] m²'nin brüt mü net mi olduğu belirtilmemiş.
  → Brüt/net ayrımını yazılı sorun.
! [TPS-09] aidat belirtilmemiş — aylık gider bilinmiyor.
```

Exit code 1. `compare` refuses to rank it at all — a comparator that
ranks a 1 TL bait first is worse than no comparator.

## Listing JSON shape

```json
{
  "portal": "Emlakjet",
  "purpose": "satilik",
  "title": "Kadıköy 3+1 satılık daire",
  "price": "12.500.000 TL",
  "area": "120 m² brüt, 95 m² net",
  "rooms": "3+1",
  "floor": 3,
  "building_age": 10,
  "aidat": "3.500 TL",
  "deposit": "90.000 TL",
  "commission": "250.000 TL",
  "heating": "Kombi",
  "tapu": "Kat Mülkiyeti",
  "iskan": true,
  "eids": true
}
```

`price`, `area`, `aidat`, `deposit` and `commission` accept free text
("12.500.000 TL", "3,5 milyon TL", "$185.000") or plain numbers.
`area` also accepts `area_brut` / `area_net` numbers. `iskan` and
`eids` accept booleans or "var"/"yok".
