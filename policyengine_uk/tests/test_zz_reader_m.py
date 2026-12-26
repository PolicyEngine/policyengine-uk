"""Throwaway comparison of drawn homes. Not for merging."""

import base64
import struct
import zlib
from random import Random

YEARS = list(range(2015, 2027))
SUPPORT = {
    2015: 36.20, 2016: 36.20, 2017: 36.55, 2018: 36.55, 2019: 38.55, 2020: 39.20,
    2021: 39.40, 2022: 40.60, 2023: 44.70, 2024: 47.70, 2025: 48.50, 2026: 50.35,
}  # HB Regs 2006 Sch 3 para 26
PER_YEAR = 170


def draw(year):
    r = Random(990_000 + year)
    homes = []
    for i in range(PER_YEAR):
        nation = r.choice(["ENGLAND", "ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
        couple = r.random() < 0.35
        first = r.randint(19, 60)
        people = []
        for j in range(1 + couple):
            age = first if j == 0 else min(60, max(19, first + r.randint(-4, 4)))
            works = r.random() < (0.75 if j == 0 else 0.35)
            pay = r.choice([r.randint(1, 80) * 500, r.randint(10, 160) * 100]) if works else 0
            hours = r.choice([8, 15.9, 16, 16, 20, 24, 30, 37]) if works else 0
            kind = r.choice(["none", "pip", "pip", "dla", "dla"] + (["adp"] if nation == "SCOTLAND" and year >= 2022 else []))
            a, b = "NONE", "NONE"
            if kind in ("pip", "adp"):
                a, b = r.choice(["NONE", "STANDARD", "ENHANCED"]), r.choice(["NONE", "STANDARD", "ENHANCED"])
            if kind == "dla":
                a, b = r.choice(["NONE", "LOWER", "MIDDLE", "HIGHER"]), r.choice(["NONE", "LOWER", "HIGHER"])
            if (a, b) == ("NONE", "NONE"):
                kind = "none"
            flag = kind != "none" and r.random() < 0.3
            people.append(dict(age=age, pay=pay, hours=hours, kind=kind, a=a, b=b, flag=flag, esa=0))
        if not couple and people[0]["hours"] < 16 and people[0]["age"] >= 25 and r.random() < 0.6:
            people[0]["esa"] = r.randint(3500, 7000)
        homes.append(dict(
            nation=nation, people=people, rooms=r.choice([0, 1, 1, 2, 2, 3, 3]),
            rent=r.choice([0, r.randint(1, 300) * 100, r.randint(30, 120) * 100]),
            tenure=r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA"]),
        ))
    return homes


def situation(homes, year):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(homes):
        names = []
        for j, p in enumerate(h["people"]):
            n = f"p{i}_{j}"
            names.append(n)
            d = {
                "age": p["age"], "is_claimant_or_partner": True,
                "employment_income": p["pay"], "hours_worked": p["hours"] * 52,
                "is_disabled_for_benefits": p["flag"], "esa_contrib_reported": p["esa"],
                "housing_benefit_reported": int(j == 0),
                "working_tax_credit_reported": int(j == 0),
            }
            if p["kind"] == "pip":
                d.update(pip_dl_category=p["a"], pip_m_category=p["b"])
            if p["kind"] == "adp":
                d.update(adp_daily_living_category=p["a"], adp_mobility_category=p["b"])
            if p["kind"] == "dla":
                d.update(dla_sc_category=p["a"], dla_m_category=p["b"])
            s["people"][n] = {k: {year: v} for k, v in d.items()}
        s["benunits"][f"b{i}"] = {
            "members": names, "would_claim_uc": {year: False},
            "claims_universal_credit": {year: False},
            "would_claim_uc_at_legacy_closure": {year: False},
        }
        d = {"country": h["nation"], "tenure_type": h["tenure"], "rent": h["rent"], "num_bedrooms": h["rooms"]}
        if h["nation"] == "ENGLAND":
            d["local_authority"] = "MAIDSTONE"
        s["households"][f"h{i}"] = {"members": names, **{k: {year: v} for k, v in d.items()}}
    return s


def law(h, year, p, net, wtc_income):
    """HB Regs 2006 (B13, 71, 75, Sch 3, Sch 4) and WTC (SI 2002/2005)."""
    people, couple = h["people"], len(h["people"]) == 2
    award = [x["kind"] != "none" for x in people]
    disabled = [a or x["flag"] for a, x in zip(award, people)]
    t = p.gov.dwp.tax_credits
    wtc = 0
    if t.active:
        e = t.working_tax_credit.elements
        own = [d and x["hours"] >= 16 for d, x in zip(disabled, people)]
        if any(own) or any(x["age"] >= 25 and x["hours"] >= 30 for x in people) or any(x["age"] >= 60 and x["hours"] >= 16 for x in people):
            severe = [(x["kind"] in ("pip", "adp") and x["a"] == "ENHANCED") or (x["kind"] == "dla" and x["a"] == "HIGHER") for x in people]
            top = e.basic + e.couple * couple + e.worker * any(x["hours"] >= 30 for x in people) + e.disabled * sum(own) + e.severely_disabled * sum(severe)
            wtc = top - t.means_test.income_reduction_rate * max(0, wtc_income - t.means_test.income_threshold)
            wtc = wtc if wtc >= 26 else 0
    hb = p.gov.dwp.housing_benefit
    d = p.gov.dwp.disability_premia
    esa = people[0]["esa"] > 0
    dp = any(disabled) and not esa
    care = [(x["kind"] in ("pip", "adp") and x["a"] != "NONE") or (x["kind"] == "dla" and x["a"] in ("MIDDLE", "HIGHER")) for x in people]
    top_care = [(x["kind"] in ("pip", "adp") and x["a"] == "ENHANCED") or (x["kind"] == "dla" and x["a"] == "HIGHER") for x in people]
    sdp = all(care)
    edp = any(top_care) or esa
    oldest = max(x["age"] for x in people)
    if couple:
        aa = hb.allowances.couple.older + dp * d.disability_couple + edp * d.enhanced_couple + sdp * d.severe_couple
    else:
        aa = (hb.allowances.single.older if oldest >= 25 else hb.allowances.single.younger) + dp * d.disability_single + edp * d.enhanced_single + sdp * d.severe_single
        aa += esa * SUPPORT[year]
    std = 20 if dp or sdp or esa else 10 if couple else 5
    std = min(std * 52, net)
    more = 52 * hb.means_test.income_disregard.worker
    work = any(x["age"] >= 25 and x["hours"] >= 30 for x in people) or any(x["hours"] >= 16 and (z or esa) for x, z in zip(people, disabled))
    covers = net + 0.005 >= std + more
    income = net - std - (more if work and covers else 0) + sum(x["esa"] for x in people)
    income += max(0, wtc - (more if work and not covers else 0))
    spare = h["rooms"] - 1
    cut = 1 if h["nation"] == "NORTHERN_IRELAND" or spare <= 0 else 0.86 if spare == 1 else 0.75
    amount = h["rent"] * cut - 0.65 * max(0, income - 52 * aa)
    return (amount if amount >= 26 else 0), wtc


def test_table():
    import pytest

    from policyengine_uk import Simulation

    out = []
    for year in YEARS:
        homes = draw(year)
        sim = Simulation(situation=situation(homes, year))
        p = sim.tax_benefit_system.parameters(f"{year}-04-30")
        get = lambda name: [float(x) for x in sim.calculate(name, year)]
        hb, wtc, net = get("housing_benefit_entitlement"), get("working_tax_credit"), get("housing_benefit_net_earnings")
        for i, h in enumerate(homes):
            earned = sum(x["pay"] + x["esa"] for x in h["people"])
            lhb, lwtc = law(h, year, p, net[i], earned)
            out += [hb[i], hb[i] - lhb, wtc[i], wtc[i] - lwtc]
    cols = [out[k::4] for k in range(4)]
    raw = b"".join(struct.pack(f"<{len(c)}i", *[round(100 * v) for v in c]) for c in cols)
    raw = b"".join(raw[k::4] for k in range(4))
    text = base64.b85encode(zlib.compress(raw, 9)).decode()
    lines = [text[k:k + 380] for k in range(0, len(text), 380)]
    pytest.fail("\n".join([f"BEGIN {len(lines)}"] + [f"~{x}" for x in lines] + ["END"]), pytrace=False)
