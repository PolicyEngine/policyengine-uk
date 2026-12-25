import base64, json, zlib


def pack(rows):
    """Lines short enough for the log, read back by unpack."""
    text = base64.b85encode(zlib.compress(json.dumps(rows, separators=(",", ":")).encode(), 9)).decode()
    # Keep blanks and log filters away from the payload.
    lines = [f"Z|{i:03d}|{text[k:k+380]}" for i, k in enumerate(range(0, len(text), 380))]
    assert len(lines) <= 80, len(lines)
    return "T\n" + "\n".join(lines)
import random

import pytest

YEARS = (2016, 2018, 2021, 2025, 2026, 2029)
SWITCH = "gov.contrib.abolish_domestic_rates"


def family(r):
    n = r.choice([1, 1, 2])
    people = []
    for i in range(n):
        p = {"age": r.choice([19, 24, 30, 40, 55, 66, 69, 70, 71, 75, 82])}
        if r.random() < 0.55:
            p["employment_income"] = r.choice([0, 3_000, 9_000, 14_000, 22_000, 30_000, 60_000])
        if r.random() < 0.12:
            p["self_employment_income"] = r.choice([-2_000, 0, 8_000])
        if r.random() < 0.25:
            p["private_pension_income"] = r.choice([0, 1_500, 12_000])
        if r.random() < 0.25:
            p["council_tax_benefit_reported"] = r.choice([-50, 0, 300, 900, 1_200, 1_600])
        if r.random() < 0.12:
            p["housing_benefit_reported"] = r.choice([360, 2_000])
            p["housing_benefit_report_is_rate_rebate_only"] = r.random() < 0.6
        people.append(p)
    for _ in range(r.choice([0, 0, 1, 2, 3])):
        people.append({"age": r.choice([0, 5, 12, 17])})
    return {"people": people, "uc": r.random() < 0.6}


def homes(year, n=110):
    r = random.Random(360100 + year)
    out = []
    for _ in range(n):
        region = r.choice(["NORTHERN_IRELAND"] * 8 + ["WALES", "LONDON", "SCOTLAND"])
        ni = region == "NORTHERN_IRELAND"
        out.append(
            {
                "region": region,
                "tenure": r.choice(["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"]),
                "rates": r.choice([-100, 0, 0.01, 640, 1_200, 1_200, 2_900]) if ni else 0,
                "council_tax": 0 if ni else 1_500,
                "families": [family(r) for _ in range(r.choice([1, 1, 1, 2]))],
            }
        )
    return out


def situation(year, drawn):
    people, benunits, households = {}, {}, {}
    for i, h in enumerate(drawn):
        members = []
        for k, f in enumerate(h["families"]):
            names = []
            for j, p in enumerate(f["people"]):
                name = f"p{i}_{k}_{j}"
                people[name] = {key: {year: v} for key, v in p.items()}
                names.append(name)
            members += names
            benunits[f"b{i}_{k}"] = {"members": names, "would_claim_uc": {year: f["uc"]}}
        rent = 5_200 if h["tenure"].startswith("RENT") else 0
        households[f"h{i}"] = {
            "members": members,
            "region": {year: h["region"]},
            "tenure_type": {year: h["tenure"]},
            "rent": {year: rent},
            "council_tax": {year: h["council_tax"]},
            "domestic_rates": {year: h["rates"]},
            "tv_licence": {year: 0},
        }
    return {"people": people, "benunits": benunits, "households": households}


HOME = ["household_net_income", "household_tax", "gov_balance", "hbai_household_net_income", "gov_tax", "household_benefits"]
BRANCH_HOME = ["domestic_rates_less_reliefs", "domestic_rates_payable", "lone_pensioner_allowance", "council_tax_reduction"]
FAMILY = ["council_tax_benefit"]
PARTS = [
    "universal_credit_rate_relief",
    "universal_credit_pre_benefit_cap",
    "uc_benefit_cap_reduction_after_floor",
    "uc_maximum_amount",
    "uc_earned_income_before_work_allowance",
    "uc_work_allowance",
    "uc_unearned_income",
    "housing_benefit",
    "share_of_household_rent",
]


def pence(values):
    return [round(float(x) * 100) for x in values]


def test_follow():
    from policyengine_uk import Simulation

    lines = []
    dated = {"2000-01-01.2100-12-31": True}
    for year in (2016, 2018, 2021):
        inputs = situation(year, homes(year))
        off = Simulation(situation=inputs)
        on = Simulation(situation=inputs, reform={SWITCH: dated})
        calc = lambda s, v: s.calculate(v, year).astype(float)
        ni = off.calculate("region", year) == "NORTHERN_IRELAND"
        payable = calc(off, "domestic_rates_payable")
        gone = calc(off, "household_benefits") - calc(on, "household_benefits")
        net = calc(on, "household_net_income") - calc(off, "household_net_income")
        tax = calc(on, "household_tax") - calc(off, "household_tax")
        bal = calc(on, "gov_balance") - calc(off, "gov_balance")
        expect = ni * payable
        lines.append(
            f"{year} homes {len(ni)} NI {ni.sum()} net {abs(net - expect + gone).max():.3f} tax {abs(tax + expect).max():.3f}"
            f" balance {abs(bal + expect - gone).max():.3f} GB {abs(net[~ni]).max():.3f} gone max {gone.max():.2f} net min {net.min():.2f} moved {(abs(net) > 0.01).sum()}"
        )
    base = {"region": "NORTHERN_IRELAND", "tenure": "OWNED_OUTRIGHT", "council_tax": 0, "rates": 1_200}
    hb = {"housing_benefit_reported": 360, "housing_benefit_report_is_rate_rebate_only": True}
    fam = lambda uc, *people: {"people": list(people), "uc": uc}
    cases = {
        "UC, no HB": [fam(True, {"age": 35})],
        "UC and rate rebate 360": [fam(True, {"age": 35, **hb})],
        "UC pay 14000 child": [fam(True, {"age": 35, "employment_income": 14_000}, {"age": 10})],
        "same, rebate 360": [fam(True, {"age": 35, "employment_income": 14_000, **hb}, {"age": 10})],
        "no UC, report -50": [fam(False, {"age": 40, "employment_income": 30_000, "council_tax_benefit_reported": -50})],
        "75 alone, report -50": [fam(False, {"age": 75, "council_tax_benefit_reported": -50})],
        "75 alone": [fam(False, {"age": 75})],
        "75 alone, rebate 1500": [fam(False, {"age": 75, "housing_benefit_reported": 1_500, "housing_benefit_report_is_rate_rebate_only": True})],
        "75 and lodger 40": [fam(False, {"age": 75}), fam(False, {"age": 40})],
        "couple 66/60 report 600": [fam(False, {"age": 66, "council_tax_benefit_reported": 600}, {"age": 60})],
        "couple 67/40 UC": [fam(True, {"age": 67}, {"age": 40})],
        "pay 40000 report 1200": [fam(False, {"age": 40, "employment_income": 40_000, "council_tax_benefit_reported": 1_200})],
    }
    drawn = [dict(base, families=f) for f in cases.values()]
    names = ["domestic_rates_less_reliefs", "household_net_income", "household_tax", "household_benefits", "gov_balance"]
    table = {}
    for key, reform in {
        "off": None,
        "on": {SWITCH: True},
        "ct": {"gov.contrib.abolish_council_tax": True},
        "both": {SWITCH: True, "gov.contrib.abolish_council_tax": True},
        "pa": {"gov.hmrc.income_tax.allowances.personal_allowance.amount": 10_000},
        "pa+on": {SWITCH: True, "gov.hmrc.income_tax.allowances.personal_allowance.amount": 10_000},
    }.items():
        s = Simulation(situation=situation(2025, drawn), reform=reform)
        table[key] = {v: s.calculate(v, 2025) for v in names}
    for i, name in enumerate(cases):
        lines.append(
            name + " | bill " + f"{table['off'][names[0]][i]:.2f}" + " | net "
            + " ".join(f"{k} {table[k]['household_net_income'][i]:.2f}" for k in table)
            + " | ben " + " ".join(f"{k} {table[k]['household_benefits'][i]:.2f}" for k in ("off", "on", "ct", "both"))
        )
    pytest.fail("T\n" + "\n".join(lines), pytrace=False)
