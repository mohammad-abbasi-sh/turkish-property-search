#!/usr/bin/env python3
"""turkish-property-search — deterministic buyer-side search & compare
for Turkish property listings (Sahibinden / Emlakjet / Hepsiemlak).

Zero-dependency (Python standard library only). The skill's job is the
part agents get wrong when they "compare" listings from memory: they
compare headline prices instead of total cost, brüt m² against net m²,
and they never check the deposit, the commission cap, the tapu type or
the EİDS authorisation. This tool normalises listings into one shape,
prices the whole transaction (not just the headline), ranks by
price-per-m² on a comparable basis, and flags the ten trap patterns
TPS-01..TPS-10.

Rules are sourced in skills/turkish-property-search/references/cost-rules.md
(rates verified November 2026; re-check before a transaction — rates and
regulations change). This tool is not legal advice and it does not search
portals live: live search is the emlakjet-mcp server's job (Emlakjet) or
the agent's browser (Sahibinden / Hepsiemlak); this tool takes the
listings you found and makes the comparison honest.

Usage:
    python3 turkish_property.py normalize listings.json [--json]
    python3 turkish_property.py check listing.json [--comparables c.json] [--json]
    python3 turkish_property.py compare listings.json [--json]
    python3 turkish_property.py cost buy  listing.json [--dask N] [--extras N] [--json]
    python3 turkish_property.py cost rent listing.json [--json]

Input is JSON: one listing object, or a list of listing objects.
Exit codes: 0 = clean / ok, 1 = findings (check) or not-found, 2 = usage error.
"""
import argparse
import json
import math
import re
import sys

VERSION = "1.0.0"

# --- statutory rates (verified November 2026; see references/cost-rules.md) ---
TAPU_HARCI_RATE = 0.04        # 4% of the declared sale value (2% buyer + 2% seller)
COMMISSION_BUY_RATE = 0.02    # buyer share of the 4% cap (KDV excluded)
COMMISSION_RENT_MONTHS = 1    # max one month's rent (KDV excluded)
KDV_RATE = 0.20               # 20% KDV on the service fee
DEPOSIT_MAX_MONTHS = 3         # TBK m.342: deposit at most 3 months' rent
BAIT_PRICE_MAX_TRY = 1000     # a "1 TL" / sub-1000 TL sale price is bait, not a price
OUTLIER_DEVIATION = 0.40      # price/m2 more than 40% off the set median

TAPU_RISKY = {"kat irtifakı", "kat irtifaki", "hisseli", "hisseli tapu",
              "tapu yok", "belirsiz", "arsa paylı tapu"}
TAPU_SAFE = {"kat mülkiyeti", "kat mulkiyeti"}

HEATING_TYPES = {"kombi", "merkezi", "yerden ısıtma", "klima", "soba",
                 "jeotermal", "kat kaloriferi", "yok"}

# ---------------------------------------------------------------- money ----

_WORD_MULTIPLIERS = {
    "milyar": 1_000_000_000,
    "milyon": 1_000_000,
    "bin": 1_000,
}


def _clean_number(raw):
    """Parse a Turkish-formatted number: '.' thousands, ',' decimal.

    "45.000" is forty-five thousand, not 45.0: a single dot followed
    by exactly three digits is a thousands separator.
    """
    raw = raw.strip().replace("\u00a0", " ").replace(" ", "")
    if "," in raw and "." in raw:
        raw = raw.replace(".", "").replace(",", ".")
    elif "," in raw:
        # "3,5" is a decimal; "1,250" with exactly 3 digits after the
        # comma is a thousands group in sloppy input — treat as decimal
        # only when the part after the comma is 1-2 digits.
        head, tail = raw.split(",", 1)
        raw = head + "." + tail if len(tail) <= 2 else head + tail
    elif "." in raw:
        if raw.count(".") > 1:
            raw = raw.replace(".", "")
        else:
            head, tail = raw.split(".", 1)
            raw = head + tail if len(tail) == 3 else head + "." + tail
    try:
        return float(raw)
    except ValueError:
        return None


def parse_money(text):
    """Parse a Turkish listing price.

    Returns {"amount": int, "currency": "TRY"|"USD"|"EUR",
    "raw": str} or None when the text carries no price
    ("Fiyat Sor", "Belirtilmemiş", empty).

    Understands: "1.250.000 TL", "1.250.000₺", "₺1.250.000",
    "12.500 TL/ay", "$45.000", "€30.000", "45.000 Dolar",
    "3,5 milyon TL", "850 bin TL", "2,5 milyar TL".
    """
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return {"amount": int(text), "currency": "TRY", "raw": str(text)}
    s = str(text).strip()
    if not s:
        return None
    low = s.lower()
    if any(w in low for w in ("fiyat sor", "fiyat yok", "belirtilmemiş",
                              "belirtilmemis", "sorunuz", "arayınız")):
        return None
    currency = "TRY"
    if "$" in s or "dolar" in low or "usd" in low:
        currency = "USD"
    elif "€" in s or "avro" in low or "euro" in low or "eur" in low:
        currency = "EUR"
    # word multipliers first: "3,5 milyon TL"
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(milyar|milyon|bin)\b", low)
    if m:
        num = _clean_number(m.group(1))
        if num is None:
            return None
        return {"amount": int(round(num * _WORD_MULTIPLIERS[m.group(2)])),
                "currency": currency, "raw": s}
    m = re.search(r"(\d[\d.,\s]*\d|\d)", s)
    if not m:
        return None
    num = _clean_number(m.group(1))
    if num is None:
        return None
    return {"amount": int(round(num)), "currency": currency, "raw": s}


def format_money(amount, currency="TRY"):
    """Format an integer amount the Turkish way: 1.250.000 TL."""
    if amount is None:
        return "—"
    sign = "-" if amount < 0 else ""
    grouped = f"{abs(int(amount)):,}".replace(",", ".")
    suffix = {"TRY": " TL", "USD": " $", "EUR": " €"}.get(currency, "")
    return f"{sign}{grouped}{suffix}"


# --------------------------------------------------------------- rooms -----

def parse_rooms(text):
    """Parse "3+1" / "2+1" / "1+0" / "stüdyo" / "3 oda 1 salon".

    Returns (bedrooms, salon) or None.
    """
    if text is None:
        return None
    if isinstance(text, (list, tuple)) and len(text) == 2:
        return (int(text[0]), int(text[1]))
    s = str(text).strip().lower()
    if not s:
        return None
    if "stüdyo" in s or "studio" in s or "1+0" in s or "1+ 0" in s:
        return (1, 0)
    m = re.search(r"(\d+)\s*\+\s*(\d+)", s)
    if m:
        return (int(m.group(1)), int(m.group(2)))
    m = re.search(r"(\d+)\s*oda\s*(\d+)\s*salon", s)
    if m:
        return (int(m.group(1)), int(m.group(2)))
    m = re.search(r"(\d+)\s*oda", s)
    if m:
        return (int(m.group(1)), 1)
    return None


# ---------------------------------------------------------------- area -----

def parse_area(text):
    """Parse area text into {"brut": float|None, "net": float|None,
    "unspecified": float|None}.

    Understands: "120 m² brüt, 95 m² net", "Brüt 120 m²", "Net 95 m²",
    "120 m²" (no qualifier -> unspecified), "120m2", "120 metrekare".
    """
    out = {"brut": None, "net": None, "unspecified": None}
    if text is None:
        return out
    if isinstance(text, (int, float)):
        out["unspecified"] = float(text)
        return out
    s = str(text)
    if not s.strip():
        return out
    # labelled numbers first
    for label, key in (("brüt", "brut"), ("brut", "brut"),
                       ("net", "net")):
        m = re.search(label + r"\s*:?\s*(\d+(?:[.,]\d+)?)", s, re.I)
        if m:
            num = _clean_number(m.group(1))
            if num is not None:
                out[key] = num
            continue
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:m²|m2|metrekare)\s*" + label,
                      s, re.I)
        if m:
            num = _clean_number(m.group(1))
            if num is not None:
                out[key] = num
    # any remaining bare "120 m²" with no label at all
    bare = re.findall(r"(\d+(?:[.,]\d+)?)\s*(?:m²|m2|metrekare)", s)
    if bare and out["brut"] is None and out["net"] is None:
        num = _clean_number(bare[0])
        if num is not None:
            out["unspecified"] = num
    return out


# ------------------------------------------------------------ normalize ----

def _tr_lower(s):
    """Turkish-aware lowercase: Python's str.lower() turns dotted
    capital İ into 'i̇' (i + combining dot U+0307), which breaks
    substring matching against plain 'i'. Map İ→i and I→ı first,
    then drop any combining dot that remains."""
    return (s.replace("İ", "i").replace("I", "ı").lower()
             .replace("\u0307", ""))


def _as_text(value):
    if value is None:
        return ""
    return str(value)


def normalize_listing(raw):
    """Normalise one listing dict into the canonical shape.

    Accepted input keys (all optional except price/purpose):
    portal, url, id, purpose ("satilik"|"kiralik"), title,
    price (str or int), price_currency, area_brut, area_net, area
    (free text), rooms ("3+1"), floor, building_age, aidat (str/int),
    deposit (str/int), commission (str/int, what the agent asks),
    heating, tapu, iskan (bool/str), eids (bool/str), description.
    """
    if not isinstance(raw, dict):
        raise ValueError("listing must be a JSON object")
    n = {"portal": _as_text(raw.get("portal")) or None,
         "url": _as_text(raw.get("url")) or None,
         "id": _as_text(raw.get("id")) or None,
         "purpose": (_as_text(raw.get("purpose")) or "satilik").lower(),
         "title": _as_text(raw.get("title")) or None}
    if n["purpose"] not in ("satilik", "kiralik"):
        n["purpose"] = "satilik"

    price = parse_money(raw.get("price"))
    n["price_try"] = price["amount"] if price and price["currency"] == "TRY" else None
    n["price_currency"] = price["currency"] if price else None
    n["price_raw"] = price["raw"] if price else _as_text(raw.get("price")) or None
    if price and price["currency"] != "TRY":
        n["price_foreign"] = price["amount"]

    area = parse_area(raw.get("area"))
    for key in ("area_brut", "area_net"):
        v = raw.get(key)
        if v is not None:
            try:
                area[key.replace("area_", "")] = float(v)
            except (TypeError, ValueError):
                pass
    n["area_brut_m2"] = area["brut"]
    n["area_net_m2"] = area["net"]
    n["area_unspecified_m2"] = area["unspecified"]

    rooms = parse_rooms(raw.get("rooms"))
    n["rooms"] = f"{rooms[0]}+{rooms[1]}" if rooms else None
    n["bedrooms"] = rooms[0] if rooms else None

    def _int_or_none(v):
        try:
            return int(v)
        except (TypeError, ValueError):
            return None

    n["floor"] = _int_or_none(raw.get("floor"))
    n["building_age"] = _int_or_none(raw.get("building_age"))

    aidat = parse_money(raw.get("aidat"))
    n["aidat_try"] = aidat["amount"] if aidat and aidat["currency"] == "TRY" else None
    deposit = parse_money(raw.get("deposit"))
    n["deposit_try"] = deposit["amount"] if deposit and deposit["currency"] == "TRY" else None
    commission = parse_money(raw.get("commission"))
    n["commission_try"] = (commission["amount"] if commission
                           and commission["currency"] == "TRY" else None)

    heating = _tr_lower(_as_text(raw.get("heating"))).strip()
    n["heating"] = heating or None
    tapu = _tr_lower(_as_text(raw.get("tapu"))).strip()
    n["tapu"] = tapu or None
    iskan = raw.get("iskan")
    if isinstance(iskan, bool):
        n["iskan"] = iskan
    elif isinstance(iskan, str):
        n["iskan"] = iskan.strip().lower() in ("var", "evet", "true", "yes", "1")
    else:
        n["iskan"] = None
    eids = raw.get("eids")
    if isinstance(eids, bool):
        n["eids"] = eids
    elif isinstance(eids, str):
        n["eids"] = eids.strip().lower() in ("var", "evet", "true", "yes", "1", "onaylı", "onayli")
    else:
        n["eids"] = None
    n["description"] = _as_text(raw.get("description")) or None

    notes = []
    if price is None:
        notes.append("price not stated in the listing")
    if price and price["currency"] != "TRY":
        notes.append(f"price is in {price['currency']}, not TRY")
    if area["brut"] is None and area["net"] is None and area["unspecified"] is None:
        notes.append("no usable area stated")
    if rooms is None and raw.get("rooms"):
        notes.append(f"rooms not parseable: {raw.get('rooms')!r}")
    n["parse_notes"] = notes
    n["price_per_m2_try"], n["price_per_m2_basis"] = price_per_m2(n)
    return n


def price_per_m2(listing):
    """(price/m², basis) — net area preferred; brüt only if no net.

    Returns (None, None) when there is no TRY price or no area.
    """
    price = listing.get("price_try")
    if not price:
        return None, None
    if listing.get("area_net_m2"):
        return round(price / listing["area_net_m2"]), "net"
    if listing.get("area_brut_m2"):
        return round(price / listing["area_brut_m2"]), "brut"
    if listing.get("area_unspecified_m2"):
        return round(price / listing["area_unspecified_m2"]), "unspecified"
    return None, None


# -------------------------------------------------------------- costing ----

def total_cost_buy(listing, dask_try=0, extras_try=0):
    """Full cost of buying: headline price is only the first line.

    Breakdown (buyer side, TRY):
      price + tapu harcı 4% + buyer commission 2% + 20% KDV on the
      commission + DASK (input — varies by building; 0 = not supplied)
      + extras (moving, valuation, notary — input).
    """
    price = listing.get("price_try")
    if not price:
        raise ValueError("total_cost_buy needs a TRY price")
    tapu = int(round(price * TAPU_HARCI_RATE))
    commission = int(round(price * COMMISSION_BUY_RATE))
    commission_kdv = int(round(commission * KDV_RATE))
    breakdown = {
        "price_try": price,
        "tapu_harci_try": tapu,
        "tapu_harci_note": "4% of the sale value (2% buyer + 2% seller)",
        "commission_try": commission,
        "commission_kdv_try": commission_kdv,
        "commission_note": "buyer share 2% + 20% KDV (cap 4% total, KDV excl.)",
        "dask_try": int(dask_try),
        "extras_try": int(extras_try),
    }
    breakdown["total_try"] = (price + tapu + commission + commission_kdv
                              + int(dask_try) + int(extras_try))
    breakdown["over_headline_try"] = breakdown["total_try"] - price
    breakdown["over_headline_pct"] = round(
        100 * breakdown["over_headline_try"] / price, 1)
    return breakdown


def total_cost_rent(listing):
    """First-year cost of renting + what is due on day one.

    Lawful deposit is at most 3 months' rent (TBK m.342); the
    breakdown reports both the asked deposit and the lawful cap.
    Commission is at most one month's rent + 20% KDV.
    """
    rent = listing.get("price_try")
    if not rent:
        raise ValueError("total_cost_rent needs a TRY monthly rent")
    deposit = listing.get("deposit_try") or 0
    lawful_deposit = DEPOSIT_MAX_MONTHS * rent
    commission = int(round(rent * COMMISSION_RENT_MONTHS))
    commission_kdv = int(round(commission * KDV_RATE))
    aidat = listing.get("aidat_try") or 0
    upfront = deposit + rent + commission + commission_kdv
    first_year = deposit + 12 * rent + commission + commission_kdv + 12 * aidat
    return {
        "monthly_rent_try": rent,
        "deposit_asked_try": deposit,
        "deposit_lawful_max_try": lawful_deposit,
        "deposit_over_cap_try": max(0, deposit - lawful_deposit),
        "commission_try": commission,
        "commission_kdv_try": commission_kdv,
        "commission_note": "max one month's rent + 20% KDV",
        "aidat_monthly_try": aidat,
        "upfront_try": upfront,
        "upfront_note": "deposit + first month + commission incl. KDV",
        "first_year_try": first_year,
        "monthly_ongoing_try": rent + aidat,
    }


# --------------------------------------------------------------- checks ----

def _flag(rule, severity, message, fix=None):
    out = {"rule": rule, "severity": severity, "message": message}
    if fix:
        out["fix"] = fix
    return out


def check_listing(listing, comparables=None):
    """Flag the ten trap patterns TPS-01..TPS-10.

    comparables: optional list of normalised listings (same city/type)
    for the TPS-10 price/m² outlier test. Without them TPS-10 is skipped
    and the report says so.
    """
    flags = []
    price = listing.get("price_try")
    purpose = listing.get("purpose", "satilik")

    # TPS-01 bait price
    if price is not None and price <= BAIT_PRICE_MAX_TRY:
        flags.append(_flag(
            "TPS-01", "error",
            f"fiyat {format_money(price)} — yem fiyat: gerçek bir satış/kira "
            "bedeli değil, ilanı tıklatmak için yazılmış.",
            "İlan sahibine gerçek fiyatı yazılı sorun; cevap yoksa ilanı eleyin."))
    elif price is None and listing.get("price_raw"):
        flags.append(_flag(
            "TPS-01", "warning",
            f"fiyat metni çözülemedi: {listing.get('price_raw')!r} — "
            "karşılaştırma yapılamaz.",
            "Fiyatı yazılı isteyin; rakam olarak belirtmeyen ilanla devam etmeyin."))
    elif price is None:
        flags.append(_flag(
            "TPS-01", "warning",
            "fiyat belirtilmemiş — karşılaştırma yapılamaz.",
            "Fiyatı yazılı isteyin."))

    # TPS-02 foreign-currency price
    if listing.get("price_currency") in ("USD", "EUR"):
        flags.append(_flag(
            "TPS-02", "warning",
            f"fiyat {listing['price_currency']} cinsinden "
            f"({format_money(listing.get('price_foreign'), listing['price_currency'])}). "
            "TL karşılığı kura bağlıdır ve ilandaki TL fiyatı yoksa "
            "karşılaştırma yanıltır.",
            "Güncel kurla TL'ye çevirin ve sözleşmede TL yazılmasını isteyin."))

    # TPS-03 no EİDS
    if listing.get("eids") is not True:
        flags.append(_flag(
            "TPS-03", "warning",
            "EİDS yetkilendirmesi ilanda görünmüyor. 2026 itibarıyla tüm "
            "taşınmaz ilanları EİDS onayı gerektirir.",
            "İlanın EİDS linkini / yetki belge numarasını isteyin; "
            "yoksa ilanı eleyin."))

    # TPS-04 deposit over the 3-month cap (rent only)
    if purpose == "kiralik" and price:
        deposit = listing.get("deposit_try")
        if deposit and deposit > DEPOSIT_MAX_MONTHS * price:
            flags.append(_flag(
                "TPS-04", "error",
                f"depozito {format_money(deposit)} — aylık kiranın "
                f"{deposit / price:.1f} katı. TBK m.342: en fazla 3 aylık kira.",
                "Depozitoyu 3 aylık kirayla sınırlayın ve paranın kiracı "
                "adına vadeli hesaba yatırılmasını isteyin."))

    # TPS-05 commission over the cap
    commission = listing.get("commission_try")
    if commission and price:
        if purpose == "satilik":
            cap = price * COMMISSION_BUY_RATE * (1 + KDV_RATE)
            if commission > cap:
                flags.append(_flag(
                    "TPS-05", "error",
                    f"istenen hizmet bedeli {format_money(commission)} — alıcı "
                    f"payı tavanı {format_money(int(round(cap)))} (satış bedelinin "
                    "%2'si + %20 KDV).",
                    "Tavanı yazılı hatırlatın; fazlasını ödemeyin."))
        else:
            cap = price * (1 + KDV_RATE)
            if commission > cap:
                flags.append(_flag(
                    "TPS-05", "error",
                    f"istenen hizmet bedeli {format_money(commission)} — kiralama "
                    f"tavanı {format_money(int(round(cap)))} (bir aylık kira + "
                    "%20 KDV).",
                    "Tavanı yazılı hatırlatın; fazlasını ödemeyin."))

    # TPS-06 risky tapu
    tapu = _tr_lower(listing.get("tapu") or "")
    if tapu and any(r in tapu for r in TAPU_RISKY):
        flags.append(_flag(
            "TPS-06", "error",
            f"tapu türü riskli: {listing.get('tapu')!r} — kat mülkiyeti değil.",
            "Tapu fotokopisini ve iskânı görmeden kapora ödemeyin; "
            "avukata ya da tapu müdürlüğüne sorun."))
    elif purpose == "satilik" and not tapu:
        flags.append(_flag(
            "TPS-06", "warning",
            "tapu türü belirtilmemiş.",
            "Kat mülkiyeti mi, kat irtifakı mı — yazılı sorun."))

    # TPS-07 no iskân (sale of an existing building)
    if purpose == "satilik" and listing.get("iskan") is not True:
        flags.append(_flag(
            "TPS-07", "warning",
            "iskân (yapı kullanma izni) bilgisi yok.",
            "İskânı sorun; yoksa kredi ve tapu devrinde sorun çıkar."))

    # TPS-08 brüt-only area
    if (listing.get("area_brut_m2") and not listing.get("area_net_m2")
            and not listing.get("area_unspecified_m2")):
        flags.append(_flag(
            "TPS-08", "warning",
            "sadece brüt m² verilmiş — net m² yok. Brüt, ortak alanları da "
            "saydığı için m² fiyatı olduğundan düşük görünür.",
            "Net m²'yi yazılı isteyin; yoksa bu ilanı m² fiyatıyla "
            "kıyaslamayın."))
    if (listing.get("area_unspecified_m2")
            and not listing.get("area_brut_m2")
            and not listing.get("area_net_m2")):
        flags.append(_flag(
            "TPS-08", "warning",
            "m²'nin brüt mü net mi olduğu belirtilmemiş.",
            "Brüt/net ayrımını yazılı sorun."))

    # TPS-09 aidat unstated
    if listing.get("aidat_try") is None:
        flags.append(_flag(
            "TPS-09", "warning",
            "aidat belirtilmemiş — aylık gider bilinmiyor.",
            "Aidatı ve kapsadıklarını (ısıtma, asansör, güvenlik, otopark) "
            "yazılı sorun; kiraya ekleyin."))

    # TPS-10 price/m² outlier vs comparables
    ppm, basis = price_per_m2(listing)
    if comparables:
        ppms = [p for p, _ in (price_per_m2(c) for c in comparables)
                if p is not None]
        if ppms and ppm:
            ppms_sorted = sorted(ppms)
            median = ppms_sorted[len(ppms_sorted) // 2]
            dev = (ppm - median) / median
            if abs(dev) > OUTLIER_DEVIATION:
                direction = "yüksek" if dev > 0 else "düşük"
                flags.append(_flag(
                    "TPS-10", "warning",
                    f"m² fiyatı {format_money(ppm)} — aynı kümenin medyanı "
                    f"{format_money(median)}; %{abs(dev) * 100:.0f} {direction}. "
                    "Ucuzsa yem fiyat ya da gizli kusur, pahalıysa "
                    "fiyatı şişirilmiş olabilir.",
                    "Fiyat farkının gerekçesini (konum, kat, yenileme, "
                    "eşya) yazılı sorun."))
    return flags


# -------------------------------------------------------------- compare ----

def compare_listings(listings):
    """Rank normalised listings by price/m² (net basis first).

    Returns {"ranked": [...], "not_comparable": [...]}. A listing is
    not comparable when it has no TRY price or no area at all.
    """
    ranked, not_comp = [], []
    for raw in listings:
        n = raw if "price_per_m2_try" in raw else normalize_listing(raw)
        ppm, basis = price_per_m2(n)
        row = {"id": n.get("id"), "portal": n.get("portal"),
               "title": n.get("title"), "purpose": n.get("purpose"),
               "price_try": n.get("price_try"),
               "area_net_m2": n.get("area_net_m2"),
               "area_brut_m2": n.get("area_brut_m2"),
               "price_per_m2_try": ppm, "price_per_m2_basis": basis}
        if n.get("price_try") is not None and n["price_try"] <= BAIT_PRICE_MAX_TRY:
            row["reason"] = "bait price (TPS-01) — not a real price"
            not_comp.append(row)
        elif ppm is None:
            row["reason"] = "no TRY price or no area"
            not_comp.append(row)
        else:
            ranked.append(row)
    ranked.sort(key=lambda r: (r["price_per_m2_basis"] != "net",
                               r["price_per_m2_try"]))
    return {"ranked": ranked, "not_comparable": not_comp}


# ------------------------------------------------------------------ CLI ----

def _load_json(path):
    if path == "-":
        return json.load(sys.stdin)
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _emit(payload, as_json):
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(payload)


def _listing_text(n):
    lines = [f"{n.get('title') or 'listing'} "
             f"({n.get('portal') or '?'} · {n.get('purpose')})"]
    if n.get("price_try"):
        lines.append(f"  fiyat: {format_money(n['price_try'])}")
    elif n.get("price_raw"):
        lines.append(f"  fiyat: {n['price_raw']} (çözülemedi)")
    if n.get("rooms"):
        lines.append(f"  oda: {n['rooms']}")
    area = n.get("area_net_m2") or n.get("area_brut_m2") or n.get("area_unspecified_m2")
    if area:
        basis = ("net" if n.get("area_net_m2") else
                 "brüt" if n.get("area_brut_m2") else "?")
        lines.append(f"  alan: {area:g} m² ({basis})")
    ppm, basis = price_per_m2(n)
    if ppm:
        lines.append(f"  m² fiyatı: {format_money(ppm)} ({basis})")
    if n.get("aidat_try"):
        lines.append(f"  aidat: {format_money(n['aidat_try'])}/ay")
    if n.get("parse_notes"):
        for note in n["parse_notes"]:
            lines.append(f"  not: {note}")
    return "\n".join(lines)


def _check_text(n, flags, comparables_note):
    lines = [_listing_text(n), ""]
    errors = [f for f in flags if f["severity"] == "error"]
    warnings = [f for f in flags if f["severity"] == "warning"]
    if not flags:
        lines.append("✓ temiz — bu listede bulgu yok (yine de tapu/iskânı görmeden kapora ödemeyin).")
    else:
        lines.append(f"{len(errors)} hata, {len(warnings)} uyarı:")
        for f in flags:
            mark = "✗" if f["severity"] == "error" else "!"
            lines.append(f"{mark} [{f['rule']}] {f['message']}")
            if f.get("fix"):
                lines.append(f"  → {f['fix']}")
    if comparables_note:
        lines.append(comparables_note)
    return "\n".join(lines)


def _compare_text(result):
    lines = []
    for i, row in enumerate(result["ranked"], 1):
        lines.append(
            f"{i}. {format_money(row['price_per_m2_try'])}/m² ({row['price_per_m2_basis']}) — "
            f"{format_money(row['price_try'])} · "
            f"{row.get('title') or row.get('id') or '?'} "
            f"({row.get('portal') or '?'})")
    for row in result["not_comparable"]:
        lines.append(f"— kıyaslanamaz ({row.get('reason')}): "
                     f"{row.get('title') or row.get('id') or '?'}")
    return "\n".join(lines) if lines else "kıyaslanacak ilan yok"


def _cost_text(kind, breakdown):
    lines = []
    if kind == "buy":
        lines = [
            f"fiyat: {format_money(breakdown['price_try'])}",
            f"tapu harcı (%4): {format_money(breakdown['tapu_harci_try'])}",
            f"hizmet bedeli (alıcı %2): {format_money(breakdown['commission_try'])}",
            f"  + KDV (%20): {format_money(breakdown['commission_kdv_try'])}",
            f"DASK: {format_money(breakdown['dask_try'])}",
            f"diğer: {format_money(breakdown['extras_try'])}",
            f"TOPLAM: {format_money(breakdown['total_try'])} "
            f"(fiyatın %{breakdown['over_headline_pct']} üzerinde)",
        ]
    else:
        lines = [
            f"kira: {format_money(breakdown['monthly_rent_try'])}/ay",
            f"depozito (istenen): {format_money(breakdown['deposit_asked_try'])} "
            f"(yasal tavan: {format_money(breakdown['deposit_lawful_max_try'])})",
            f"hizmet bedeli: {format_money(breakdown['commission_try'])} "
            f"+ KDV {format_money(breakdown['commission_kdv_try'])}",
            f"aidat: {format_money(breakdown['aidat_monthly_try'])}/ay",
            f"ilk gün ödenecek: {format_money(breakdown['upfront_try'])}",
            f"ilk yıl toplam: {format_money(breakdown['first_year_try'])}",
            f"aylık devam: {format_money(breakdown['monthly_ongoing_try'])}",
        ]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="turkish_property.py",
        description="Normalise, check, compare and price Turkish property listings.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("normalize", help="normalise listings to the canonical shape")
    p.add_argument("input", help="JSON file with one listing or a list (use - for stdin)")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("check", help="flag trap patterns TPS-01..TPS-10 in one listing")
    p.add_argument("input", help="JSON file with one listing (use - for stdin)")
    p.add_argument("--comparables", help="JSON file with a list of listings for TPS-10")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("compare", help="rank listings by price/m²")
    p.add_argument("input", help="JSON file with a list of listings (use - for stdin)")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("cost", help="full transaction cost of one listing")
    p.add_argument("kind", choices=["buy", "rent"])
    p.add_argument("input", help="JSON file with one listing (use - for stdin)")
    p.add_argument("--dask", type=int, default=0, help="DASK premium in TRY (buy only)")
    p.add_argument("--extras", type=int, default=0, help="other one-off costs in TRY (buy only)")
    p.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    try:
        data = _load_json(args.input)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot read {args.input}: {exc}", file=sys.stderr)
        return 2

    if args.cmd == "normalize":
        items = data if isinstance(data, list) else [data]
        try:
            out = [normalize_listing(d) for d in items]
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(out, ensure_ascii=False, indent=2))
        else:
            print("\n\n".join(_listing_text(n) for n in out))
        return 0

    if args.cmd == "check":
        try:
            n = normalize_listing(data)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        comparables, note = None, ""
        if args.comparables:
            try:
                comp_raw = _load_json(args.comparables)
            except (OSError, json.JSONDecodeError) as exc:
                print(f"error: cannot read {args.comparables}: {exc}", file=sys.stderr)
                return 2
            comp_list = comp_raw if isinstance(comp_raw, list) else [comp_raw]
            comparables = [normalize_listing(c) for c in comp_list]
        else:
            note = "(TPS-10 atlandı: karşılaştırma kümesi verilmedi — --comparables ile verin.)"
        flags = check_listing(n, comparables)
        if args.json:
            print(json.dumps({"listing": n, "flags": flags},
                             ensure_ascii=False, indent=2))
        else:
            print(_check_text(n, flags, note))
        return 1 if flags else 0

    if args.cmd == "compare":
        items = data if isinstance(data, list) else [data]
        result = compare_listings(items)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(_compare_text(result))
        return 0

    if args.cmd == "cost":
        try:
            n = normalize_listing(data)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        try:
            if args.kind == "buy":
                breakdown = total_cost_buy(n, dask_try=args.dask, extras_try=args.extras)
            else:
                breakdown = total_cost_rent(n)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(breakdown, ensure_ascii=False, indent=2))
        else:
            print(_cost_text(args.kind, breakdown))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
