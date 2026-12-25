"""Throwaway: 2015-16 limits against exact fractions, with many kinds of income."""

from fractions import Fraction
from math import ceil, floor

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

PLUS = ["employment_income", "dividend_income", "self_employment_income", "private_pension_income",
        "property_income", "savings_interest_income", "other_investment_income", "state_pension"]
MINUS = ["employment_expenses", "capital_allowances", "property_finance_costs", "trading_loss", "gift_aid",
         "personal_pension_contributions", "employee_pension_contributions", "deficiency_relief",
         "blind_persons_allowance"]


def draw(rng, target, kinds):
    while True:
        e = dict.fromkeys(PLUS + MINUS, 0)
        for name in PLUS[1:]:
            if name in kinds or name == "dividend_income":
                e[name] = int(rng.integers(0, 3_000_000))
        if "self_employment_income" in kinds:
            e["capital_allowances"] = int(rng.integers(0, e["self_employment_income"] + 1))
        if "property_income" in kinds:
            e["property_finance_costs"] = int(rng.integers(0, e["property_income"] + 1))
        if "deficiency_relief" in kinds:
            e["deficiency_relief"] = int(rng.integers(0, e["dividend_income"] + 1))
        for name, top in dict(employment_expenses=300_000, trading_loss=900_000, gift_aid=700_000,
                              personal_pension_contributions=1_500_000, employee_pension_contributions=1_500_000,
                              blind_persons_allowance=1).items():
            if name in kinds:
                e[name] = int(rng.integers(0, top)) if top > 1 else 229_000
        ani = parts(e)[0]
        e["employment_income"] = floor(100 * target - ani) + int(rng.integers(-1, 3))
        earnings = e["employment_income"] - e["employment_expenses"]
        relief = e["personal_pension_contributions"] + e["employee_pension_contributions"]
        if e["employment_income"] <= 0 or earnings < relief or e["employment_income"] >= 13_107_200:
            continue
        return e


def parts(e):
    taxed = sum(e[n] for n in PLUS if n != "dividend_income") + Fraction(10 * e["dividend_income"], 9)
    taxed -= sum(e[n] for n in MINUS if n not in ("gift_aid", "blind_persons_allowance"))
    gift = Fraction(5 * e["gift_aid"], 4)
    return taxed - gift, taxed, gift


@pytest.mark.parametrize("seed,pa,limit", [(1, 10_600, 31_785), (2, 10_600, 31_785), (3, 11_100, 33_000)])
def test_fuzz(seed, pa, limit):
    rng = np.random.default_rng(seed)
    optional = PLUS[2:] + ["employment_expenses", "trading_loss", "gift_aid", "personal_pension_contributions",
                           "employee_pension_contributions", "deficiency_relief", "blind_persons_allowance"]
    people, benunits, households, expected = {}, {}, {}, []
    year = 2015
    for i in range(700):
        odd = i % 10 == 9
        kids = [{"age": 5}]
        members, answer = [], []
        base = [pa + limit, 50_000 + 100 * int(rng.integers(1, 101)), 100_000 + 2 * int(rng.integers(1, 10_000)), 150_000]
        t = [int(rng.choice(base)) for _ in range(2)]
        if rng.random() < 0.5:
            t[1] = t[0]
        for age, target in zip((45, 40), t):
            kinds = set(rng.choice(optional, int(rng.integers(0, 6)), replace=False))
            e = draw(rng, target, kinds)
            ani, taxed, gift = (x / 100 for x in parts(e))
            allowance = max(0, ceil(pa - max(0, ani - 100_000) / 2))
            above = taxed - allowance - Fraction(e["blind_persons_allowance"], 100)
            within = above - gift
            band = "NONE" if above <= 0 else "BASIC" if within <= limit else "HIGHER" if within <= 150_000 else "ADDITIONAL"
            entered = {k: v / 100 for k, v in e.items() if v}
            if odd:
                entered["employment_income"] += 1 / 300
            members.append({"age": age, "makes_marriage_allowance_election": False, **entered})
            answer.append([allowance, bool(within <= limit), band, ani])
        payer = 0 if answer[0][3] >= answer[1][3] else 1
        for j, a in enumerate(answer):
            points = min(100, floor(max(0, a[3] - 50_000) / 100))
            a[3] = 11 * points if j == payer else 0
        order = (0, 1) if rng.random() < 0.5 else (1, 0)
        names = [f"p{i}_{j}" for j in range(3)]
        for name, m in zip(names, [members[order[0]], members[order[1]], *kids]):
            people[name] = {k: {year: v} for k, v in m.items()}
        benunits[f"b{i}"] = dict(members=names, is_married={year: True}, child_benefit={year: 1_100})
        households[f"h{i}"] = dict(members=names, country={year: ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"][i % 4]})
        expected += [None if odd else answer[j] for j in order]
    scenario = None
    if pa != 10_600:
        it = "gov.hmrc.income_tax."
        scenario = Scenario(parameter_changes={
            it + "allowances.personal_allowance.amount": {"year:2015:15": pa},
            it + "rates.uk[1].threshold": {"year:2015:15": limit},
            it + "rates.dividends[1].threshold": {"year:2015:15": limit},
        })
    sim = Simulation(situation=dict(people=people, benunits=benunits, households=households), scenario=scenario)
    adults = np.arange(3 * 700) % 3 < 2
    who = [p for i, p in enumerate(people) if i % 3 < 2]
    report = []
    for c, v in enumerate(["personal_allowance", "meets_marriage_allowance_income_conditions", "tax_band", "CB_HITC"]):
        got = sim.calculate(v, year)
        got = np.asarray(got, dtype=str) if v == "tax_band" else np.asarray(got)
        wrong = [(people[w], g, x[c]) for w, g, x in zip(who, got[adults], expected) if x is not None and g != x[c]]
        print("##", seed, v, len(wrong), "wrong of", sum(x is not None for x in expected))
        report += [(v, len(wrong), str(w)[:500]) for w in wrong[:2]]
    assert not report, report
