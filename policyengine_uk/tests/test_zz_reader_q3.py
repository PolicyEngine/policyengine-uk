"""Throwaway: the loan against a separate sum from the Regulations."""
import random
from datetime import date
from fractions import Fraction as F

import numpy as np
import pytest

from policyengine_uk import Simulation

S = "support_for_mortgage_interest_"
# SPC Regs Sch. II para. 14 as in force on 15 April of each year.
LAW = {
    2018: ([139, 204, 265, 354, 439], [1525, 3500, 4805, 7865, 8955, 9830]),
    2019: ([143, 209, 272, 363, 451], [1560, 3585, 4920, 8055, 9170, 10065]),
    2020: ([149, 217, 283, 377, 469], [1585, 3645, 5005, 8190, 9325, 10235]),
    2021: ([149, 217, 283, 377, 469], [1595, 3665, 5030, 8230, 9370, 10285]),
    2022: ([154, 224, 292, 389, 484], [1645, 3780, 5185, 8485, 9660, 10605]),
    2023: ([162, 236, 308, 410, 511], [1810, 4160, 5710, 9340, 10635, 11675]),
    2024: ([176, 256, 334, 445, 554], [1930, 4440, 6095, 9965, 11350, 12455]),
    2025: ([183, 266, 348, 463, 577], [1965, 4515, 6200, 10135, 11545, 12665]),
    2026: ([192, 279, 365, 485, 605], [2040, 4685, 6435, 10520, 11985, 13145]),
}
RATES = [(date(2018, 4, 6), F(261, 10000)), (date(2021, 4, 12), F(209, 10000)),
         (date(2023, 5, 10), F(265, 10000)), (date(2023, 12, 11), F(316, 10000)),
         (date(2024, 9, 9), F(366, 10000))]


def weekly(year, income):
    edges, pence = LAW[year]
    return pence[sum(F(income) / 52 >= e for e in edges)]


def loan_for(year, capped, yearly_off, wait_months, until=F(1)):
    """Pence: each day's rate, less the year's deductions, from the wait's end."""
    first = date(year, 4, 6)
    days = (date(year + 1, 4, 6) - first).days
    total = F(0)
    for n in range(days):
        day = first.toordinal() + n
        rate = [r for d, r in RATES if d.toordinal() <= day][-1]
        part = max(F(0), min(F(n + 1, days), until) - max(F(n, days), F(wait_months) / 12))
        total += part * max(F(0), capped * rate - yearly_off)
    return total


def build(homes, year):
    people, units, households = {}, {}, {}
    for h, home in enumerate(homes):
        inside = []
        for f, fam in enumerate(home["families"]):
            names = []
            for i, person in enumerate(fam["people"]):
                n = f"p{h}_{f}_{i}"
                names.append(n)
                people[n] = {k: {year: v} for k, v in person.items()}
            inside += names
            units[f"b{h}_{f}"] = {"members": names, **{k: {year: v} for k, v in fam["unit"].items()}}
        households[f"h{h}"] = {"members": inside, **{k: {year: v} for k, v in home["house"].items()}}
    return Simulation(situation=dict(people=people, benunits=units, households=households))


P0 = dict(age=40, weekly_hours=0, employment_income=0, self_employment_income=0, private_pension_income=0,
          esa_income_reported=0, esa_includes_support_component=False,
          is_away_on_armed_forces_operations=False, current_education="NOT_IN_EDUCATION",
          rent_paid_as_lodger=0, householder_relationship="UNKNOWN", is_blind=False,
          is_household_head=False, is_claimant_or_partner=True)
U0 = {"income_support": 0, "would_claim_uc": False, "would_claim_pc": False,
      "would_claim_housing_benefit": False, "share_of_household_rent": 0.0,
      S + "loan_capital": 0, S + "months_on_benefit": 12,
      S + "insurance_payments": 0, S + "higher_limit_override": -1,
      "claimant_or_partner_esa_income": 0, "claimant_or_partner_jsa_income": 0, "esa_income": 0}
HOUSE = dict(region="SOUTH_EAST", tenure_type="OWNED_WITH_MORTGAGE")


def fam(people, **unit):
    return dict(people=[{**P0, **p} for p in people], unit={**U0, **unit})


OWNERS = {
    "IS": lambda: fam([dict(age=50)], income_support=4000, **{S + "loan_capital": 200_000}),
    "JSA": lambda: fam([dict(age=50)], claimant_or_partner_jsa_income=4000, **{S + "loan_capital": 200_000}),
    "ESA": lambda: fam([dict(age=50)], claimant_or_partner_esa_income=4000, esa_income=4000, **{S + "loan_capital": 200_000}),
    "PC": lambda: fam([dict(age=75)], would_claim_pc=True, **{S + "loan_capital": 200_000, S + "higher_limit_override": 1}),
}
KIDS = {
    "none": (lambda: None, 0),
    "worker 40k": (lambda: fam([dict(age=30, employment_income=40_000, weekly_hours=38)]), 6),
    "worker 40k on operations": (lambda: fam([dict(age=30, employment_income=40_000, weekly_hours=38, is_away_on_armed_forces_operations=True)]), 6),
    "22 on ESA, assessment phase": (lambda: fam([dict(age=22, esa_income_reported=3700)], claimant_or_partner_esa_income=3700, esa_income=3700), 0),
    "22 on ESA, support group": (lambda: fam([dict(age=22, esa_income_reported=3700, esa_includes_support_component=True)], claimant_or_partner_esa_income=3700, esa_income=3700), 1),
    "26 on ESA, assessment phase": (lambda: fam([dict(age=26, esa_income_reported=3700)], claimant_or_partner_esa_income=3700, esa_income=3700), 1),
    "22 on UC, no pay": (lambda: fam([dict(age=22)], would_claim_uc=True), 0),
    "26 on UC, no pay": (lambda: fam([dict(age=26)], would_claim_uc=True), 1),
    "22 no work no benefit": (lambda: fam([dict(age=22)]), 1),
    "20 student": (lambda: fam([dict(age=20, current_education="TERTIARY")]), 0),
    "17": (lambda: fam([dict(age=17)]), 0),
    "18 no work": (lambda: fam([dict(age=18)]), 1),
    "sister 78 on PC": (lambda: fam([dict(age=78)], would_claim_pc=True), 0),
    "couple 40k+10k": (lambda: fam([dict(age=30, employment_income=40_000, weekly_hours=38), dict(age=30, employment_income=10_000, weekly_hours=20)]), 6),
    "lodger": (lambda: fam([dict(age=30, employment_income=40_000, weekly_hours=38, rent_paid_as_lodger=4000)]), 0),
    "nephew paying rent, relative": (lambda: fam([dict(age=30, employment_income=40_000, weekly_hours=38, rent_paid_as_lodger=4000, householder_relationship="CLOSE_RELATIVE")]), 6),
}


@pytest.mark.parametrize("year", [2019, 2025])
def test_who_brings_a_deduction(year):
    rows, bad = [], []
    homes, right = [], []
    for o, owner in OWNERS.items():
        for k, (kid, level) in KIDS.items():
            a, b = owner(), kid()
            a["people"][0]["is_household_head"] = True
            homes.append(dict(families=[a] + ([b] if b else []), house=HOUSE))
            off = 0 if not level else 52 * LAW[year][1][level - 1]
            right.append((o, k, loan_for(year, F(200_000_00), off, 0), off))
    # one by one and all together
    alone = [build([h], year).calculate(S + "loan", year)[0] for h in homes]
    sim = build(homes, year)
    together, at = [], 0
    got = sim.calculate(S + "loan", year)
    ded = sim.calculate(S + "non_dependant_deductions", year)
    for h, home in enumerate(homes):
        o, k, r, off = right[h]
        line = f"{year} {o:4} {k:30} law {float(r)/100:9.2f} alone {alone[h]:9.2f} together {got[at]:9.2f} ded {ded[at]:9.2f} lawded {off/100:9.2f}"
        flag = abs(float(r) / 100 - alone[h]) > 0.02 or abs(alone[h] - got[at]) > 0.005
        rows.append(line + ("  <<<" if flag else ""))
        at += len(home["families"])
    pytest.fail("\n".join(rows))


def test_special_homes():
    rows = []
    def show(tag, home, year, *names):
        sim = build([home], year)
        rows.append(f"{tag} {year}: " + "; ".join(f"{n.replace(S,'')} {np.round(np.asarray(sim.calculate(n, year),float),2).tolist()}" for n in names))
    L, D, H = S + "loan", S + "non_dependant_deductions", S + "higher_limit_applies"
    debt = S + "loan_capital"
    # adult co-owner in the mother's own family
    inside = fam([dict(age=75, is_household_head=True), dict(age=40, employment_income=40_000, weekly_hours=38, is_claimant_or_partner=False)], would_claim_pc=True, **{debt: 100_000})
    show("son co-owner inside mother's unit", dict(families=[inside], house=HOUSE), 2026, L, D)
    out = [fam([dict(age=75, is_household_head=True)], would_claim_pc=True, **{debt: 50_000}), fam([dict(age=40, employment_income=40_000, weekly_hours=38)], **{debt: 50_000})]
    show("son co-owner own unit", dict(families=out, house=HOUSE), 2026, L, D)
    # not claiming UC but entitled
    show("40, no income, doesn't claim", dict(families=[fam([dict(age=40)], **{debt: 100_000})], house=HOUSE), 2026, L, "universal_credit", "is_uc_entitled")
    show("40, claims", dict(families=[fam([dict(age=40)], would_claim_uc=True, **{debt: 100_000})], house=HOUSE), 2026, L, "universal_credit", "is_uc_entitled")
    show("75, no income, doesn't claim", dict(families=[fam([dict(age=75)], **{debt: 100_000})], house=HOUSE), 2026, L, "pension_credit")
    for y in (2018, 2020, 2026):
        show("mixed-age couple 70/58, would claim both", dict(families=[fam([dict(age=70), dict(age=58)], would_claim_uc=True, would_claim_pc=True, **{debt: 200_000})], house=HOUSE), y, L, H, "universal_credit", "pension_credit")
    # PC income around the guarantee
    for inc in (12_000, 13_000, 14_000, 15_000, 16_000, 20_000):
        show(f"75 pension {inc}", dict(families=[fam([dict(age=75, private_pension_income=inc)], would_claim_pc=True, **{debt: 100_000})], house=HOUSE), 2026, L, "pension_credit", "pension_credit_income", "minimum_guarantee")
    # UC earner before and after April 2023, second earner, pension
    for y in (2022, 2023, 2026):
        show("UC couple one earns 6k", dict(families=[fam([dict(age=40), dict(age=39, employment_income=6000, weekly_hours=10)], would_claim_uc=True, **{debt: 200_000})], house=HOUSE), y, L, "universal_credit")
        show("UC with private pension 2k", dict(families=[fam([dict(age=60, private_pension_income=2000)], would_claim_uc=True, **{debt: 200_000})], house=HOUSE), y, L, "universal_credit")
        show("UC self-employed loss", dict(families=[fam([dict(age=40, self_employment_income=-3000, weekly_hours=30)], would_claim_uc=True, **{debt: 200_000})], house=HOUSE), y, L, "universal_credit")
    for cap in (-5, 0, 0.01, 99_999.99, 100_000, 100_000.01, 199_999.99, 200_000, 200_000.02, 1e9, float("inf")):
        show(f"PC debt {cap}", dict(families=[fam([dict(age=75)], would_claim_pc=True, **{debt: cap})], house=HOUSE), 2026, L)
        show(f"UC debt {cap}", dict(families=[fam([dict(age=40)], would_claim_uc=True, **{debt: cap})], house=HOUSE), 2026, L)
    # three owners, tenants of some
    w = dict(age=35, employment_income=40_000, weekly_hours=35)
    a = lambda s, d, **k: fam([dict(age=75, **k)], would_claim_pc=True, share_of_household_rent=s, **{debt: d})
    show("3 owners 50/30/20, worker tenant of 1st", dict(families=[a(.5, 50_000), a(0., 30_000), a(0., 20_000), fam([w], share_of_household_rent=.5)], house=HOUSE), 2026, L, D)
    show("3 owners, worker tenant of nobody", dict(families=[a(0., 50_000), a(0., 30_000), a(0., 20_000), fam([w])], house=HOUSE), 2026, L, D)
    show("2 owners, worker tenant + his friend not", dict(families=[a(.5, 50_000), a(0., 50_000), fam([w], share_of_household_rent=.5), fam([w])], house=HOUSE), 2026, L, D)
    show("2 owners one UC", dict(families=[a(0., 50_000), fam([dict(age=50)], would_claim_uc=True, **{debt: 50_000}), fam([w])], house=HOUSE), 2026, L, D)
    show("2 owners, one blind", dict(families=[a(0., 50_000, is_blind=True), a(0., 50_000), fam([w])], house=HOUSE), 2026, L, D)
    show("co-owner without debt", dict(families=[a(0., 100_000), fam([w])], house=HOUSE), 2026, L, D)
    pytest.fail("\n".join(rows))
