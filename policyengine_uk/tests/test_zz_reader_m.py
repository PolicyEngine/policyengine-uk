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
            kind = r.choice((["none", "dla", "dla"] if nation == "NORTHERN_IRELAND" and year < 2017 else ["none", "pip", "pip", "dla", "dla"]) + (["adp"] if nation == "SCOTLAND" and year >= 2022 else []))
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
                d.update(adp_daily_living_category=p["a"], adp_mobility_category=p["b"], has_transferred_to_adp=True)
            if p["kind"] == "dla":
                d.update(dla_sc_category=p["a"], dla_m_category=p["b"])
            s["people"][n] = {k: {year: v} for k, v in d.items()}
        s["benunits"][f"b{i}"] = {
            "members": names, "would_claim_uc": {year: False},
            "claims_universal_credit": {year: False},
            "would_claim_uc_at_legacy_closure": {year: False},
        }
        d = {"country": h["nation"], "tenure_type": h["tenure"], "rent": h["rent"], "num_bedrooms": h["rooms"]}
        if h["nation"] == "SCOTLAND":
            d["region"] = "SCOTLAND"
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


def hand_cases():
    esa = dict(age=45, esa_contrib_reported=7186.40, housing_benefit_reported=1)
    pip = dict(pip_m_category="STANDARD", is_disabled_for_benefits=True)
    c = "RENT_FROM_COUNCIL"
    en = dict(local_authority="MAIDSTONE", tenure_type=c, rent=6000, num_bedrooms=1)
    sc = dict(country="SCOTLAND", region="SCOTLAND", tenure_type=c, rent=6000, num_bedrooms=1)
    work = dict(employment_income=5200, hours_worked=8 * 52)
    old = {2015: 109.30 - 0.05, 2019: 73.10 + 38.55, 2022: 77 + 40.60, 2026: 95.55 + 50.35}
    out = [
        ("A esa+pip+flag", 2024, [{**esa, **pip}], en, {}),
        ("A2 esa+pip no flag", 2024, [{**esa, "pip_m_category": "STANDARD"}], en, {}),
        ("A3 esa only", 2024, [esa], en, {}),
        ("A4 wrag post17", 2024, [{**esa, **pip, "esa_includes_support_component": False, "esa_contrib_reported": 4706}], en, {}),
        ("A4w wrag post17 flag 8h 5200", 2024, [{**esa, **pip, **work, "esa_includes_support_component": False, "esa_contrib_reported": 4706}], en, {}),
        ("A5n esa+pip no flag 8h 5200", 2024, [{**esa, **work, "pip_m_category": "STANDARD"}], en, {}),
        ("A5 esa+pip+flag 8h 5200", 2024, [{**esa, **pip, **work}], en, {}),
        ("A6 esa+ADP mob", 2024, [{**esa, "adp_mobility_category": "STANDARD", "has_transferred_to_adp": True}], sc, {}),
        ("A7 esa+pip DL std flag", 2024, [{**esa, "pip_dl_category": "STANDARD", "is_disabled_for_benefits": True}], en, {}),
        ("A8 couple both esa+flag", 2024, [{**esa, **pip}, {**esa, "housing_benefit_reported": 0}], en, {}),
        ("A9 main phase entered, no esa in pay, pip+flag", 2024, [dict(age=45, housing_benefit_reported=1, private_pension_income=7186.40, **pip)], en, dict(housing_benefit_has_main_phase_esa=True)),
        ("B IS lone parent child 5 pip mob", 2024, [dict(age=30, income_support_reported=100, pip_m_category="STANDARD"), dict(age=5, birth_year=2019)], sc, {}),
        ("C student partner pip mob", 2025, [dict(age=30, in_HE=True), dict(age=31, pip_m_category="STANDARD")], en, {}),
        ("C2 student partner pip flag", 2025, [dict(age=30, in_HE=True), dict(age=31, pip_m_category="STANDARD", is_disabled_for_benefits=True)], en, {}),
        ("E mixed age, older has DLA+flag", 2018, [dict(age=58, housing_benefit_reported=1, is_claimant_or_partner=True, employment_income=12000, hours_worked=1040), dict(age=72, is_claimant_or_partner=True, dla_m_category="LOWER", is_disabled_for_benefits=True)], en, {}),
        ("F lone parent 1 child 3 bed no TC", 2024, [dict(age=35, employment_income=12000, hours_worked=1040, housing_benefit_reported=1), dict(age=8)], {**en, "rent": 8000, "num_bedrooms": 3}, {}),
        ("G pip worker 16h 1 bed", 2024, [dict(age=41, employment_income=10000, hours_worked=832, pip_m_category="STANDARD", housing_benefit_reported=1, working_tax_credit_reported=1)], {**en, "rent": 12480}, {}),
        ("H negative rent", 2024, [dict(age=41, housing_benefit_reported=1)], {**en, "rent": -100, "num_bedrooms": 3}, {}),
        ("I zero pip amounts", 2024, [dict(age=41, employment_income=10000, hours_worked=832, pip=0, dla=-1, housing_benefit_reported=1, working_tax_credit_reported=1)], {**en, "rent": 12480}, {}),
    ]
    for y, w in old.items():
        out.append((f"A esa+pip+flag {y}", y, [{**esa, **pip, "esa_contrib_reported": round(52 * w, 2)}], en, {}))
    return out


def test_hand():
    import pytest

    from policyengine_uk import Simulation

    names = ["housing_benefit_entitlement", "housing_benefit_applicable_amount", "housing_benefit_applied_standard_earnings_disregard", "housing_benefit_applicable_income", "disability_premium", "enhanced_disability_premium", "working_tax_credit", "income_support", "winter_heating_payment", "maintenance_loan", "council_tax_reduction", "household_net_income"]
    lines = ["BEGINH", "| ".join(n[:22] for n in names)]
    for label, year, people, home, family in hand_cases():
        m = [f"p{i}" for i in range(len(people))]
        fam = {"would_claim_uc": False, "claims_universal_credit": False, "would_claim_uc_at_legacy_closure": False, **family}
        s = {
            "people": {n: {k: {year: v} for k, v in p.items() if k != "birth_year"} for n, p in zip(m, people)},
            "benunits": {"b": {"members": m, **{k: {year: v} for k, v in fam.items()}}},
            "households": {"h": {"members": m, **{k: {year: v} for k, v in home.items()}}},
        }
        sim = Simulation(situation=s)
        vals = []
        for n in names:
            try:
                vals.append(f"{float(sim.calculate(n, year).sum()):.2f}")
            except Exception as e:
                vals.append(type(e).__name__)
        lines.append(f"{label}: " + "| ".join(vals))
    pytest.fail("\n".join(lines + ["ENDH"]), pytrace=False)
