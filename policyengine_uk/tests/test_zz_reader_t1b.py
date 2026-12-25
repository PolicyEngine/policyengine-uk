"""Throwaway reader's test: prints a table and fails on purpose. Not for merging."""

import math
from fractions import Fraction as F

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.tests.test_zz_reader_t1 import OUT, draw, sim

SYS = CountryTaxBenefitSystem()
V = "housing_costs_minimum_guarantee_addition"
COST = "pension_credit_eligible_housing_costs"


def home(year, adult, others=None, same_unit=False, owner=None, fam=None, house=None, cost=150, claim=False):
    ppl = {"owner": {"age": 70, "state_pension": 200 * 52, "is_household_head": True, **(owner or {})}, "adult": {"is_household_head": False, **adult}, **(others or {})}
    rest = list(ppl)[1:]
    bus = {"o": {"members": ["owner"] + (rest if same_unit else []), "claims_all_entitled_benefits": True, COST: cost * 52.0}}
    if not same_unit:
        bus["x"] = {"members": rest, "claims_all_entitled_benefits": claim, **(fam or {})}
    return sim((ppl, bus, {"h": {"members": list(ppl), "region": "NORTH_EAST", "tenure_type": "OWNED_OUTRIGHT", "council_tax": 1500.0, **(house or {})}}), year)


def line(name, s, year, cost=150):
    a = s.calculate(V, year)[0] / 52
    hb = s.calculate("household_benefits_individual_non_dep_deduction", year) / 52
    return f"HOME {name}: addition {a:.2f} deduction {cost - a:.2f}; Housing Benefit rule {np.round(hb, 2).tolist()}; PC {s.calculate('pension_credit', year)[0] / 52:.2f}"


def test_more():
    rows = []
    w7 = {"age": 45, "weekly_hours": 35, "employment_income": 700 * 52}
    for y in (2026, 2030):
        s = home(y, {"age": 72, "weekly_hours": 35, "employment_income": 200 * 52}, {"wife": {"age": 71}}, claim=True)
        rows.append(line(f"{y} couple 72 and 71, one works 35h for 200, their Pension Credit {s.calculate('pension_credit', y)[1] / 52:.2f} payee {s.calculate('is_on_pension_credit', y).tolist()}", s, y))
        s = home(y, {"age": 71}, {"wife": {"age": 72, "weekly_hours": 35, "employment_income": 200 * 52}}, claim=True)
        rows.append(line(f"{y} same, other partner works, PC {s.calculate('pension_credit', y)[1] / 52:.2f} payee {s.calculate('is_on_pension_credit', y).tolist()}", s, y))
    # No flags at all, as a user would type it: couple and grown-up child in one family.
    ppl = {"mum": {"age": 72, "state_pension": 150 * 52}, "dad": {"age": 74, "state_pension": 150 * 52}, "son": w7}
    for split in (0, 1):
        bus = {"o": {"members": ["mum", "dad"] if split else ["mum", "dad", "son"], "claims_all_entitled_benefits": True, COST: 60 * 52.0}}
        if split:
            bus["x"] = {"members": ["son"]}
        s = sim((ppl, bus, {"h": {"members": list(ppl), "region": "NORTH_EAST", "tenure_type": "OWNED_OUTRIGHT"}}), 2026)
        rows.append(line(f"couple and son 45, no flags, son {'own family' if split else 'same family'}; claimant or partner {s.calculate('is_claimant_or_partner', 2026).tolist()}", s, 2026, cost=60))
    # The close relative against the same son paying nothing, whole home.
    for nm, a in (("friend lodger", {"householder_relationship": "NOT_CLOSE_RELATIVE", "rent_paid_as_lodger": 4160}), ("son lodger", {"householder_relationship": "CLOSE_RELATIVE", "rent_paid_as_lodger": 4160})):
        s = home(2026, {**w7, **a})
        rows.append(line(f"{nm}: Pension Credit income {s.calculate('pension_credit_income', 2026)[0] / 52:.2f} savings credit {s.calculate('savings_credit', 2026)[0] / 52:.2f} net {s.calculate('household_net_income', 2026)[0]:.2f}", s, 2026))
    # A lodger's grown-up daughter who pays nothing: paragraph 1(6)(c).
    ppl = {"owner": {"age": 70, "state_pension": 10400, "is_household_head": True}, "lodger": {"age": 50, "rent_paid_as_lodger": 4160}, "girl": {"age": 24, "weekly_hours": 35, "employment_income": 300 * 52}}
    s = sim((ppl, {"o": {"members": ["owner"], "claims_all_entitled_benefits": True, COST: 7800.0}, "l": {"members": ["lodger"]}, "g": {"members": ["girl"]}}, {"h": {"members": list(ppl), "region": "NORTH_EAST", "tenure_type": "OWNED_OUTRIGHT"}}), 2026)
    rows.append(line("lodger's grown-up daughter on 300, own family", s, 2026))
    # Tax credits: what a report does.
    for y in (2017, 2023):
        for rep in (0, 1):
            kids = {"k1": {"age": 6}, "k2": {"age": 4}}
            a = {"age": 38, "weekly_hours": 35, "employment_income": 200 * 52}
            if rep:
                a.update(child_tax_credit_reported=52.0, working_tax_credit_reported=52.0)
            s = home(y, a, kids, claim=True, fam={"would_claim_uc": False})
            rows.append(line(f"{y} two children reported {rep}: CTC {s.calculate('child_tax_credit', y)[1] / 52:.2f} WTC {s.calculate('working_tax_credit', y)[1] / 52:.2f}", s, y))
    # Shared owner with an unemployed son: the double deduction in cash.
    for rep in (0, 1):
        o = {"housing_benefit_reported": 100.0} if rep else {}
        s = home(2026, {"age": 45}, owner=o, house={"rent": 100 * 52.0, "tenure_type": "RENT_FROM_HA"}, cost=30)
        rows.append(line(f"shared owner rent 100 costs 30, son not working, HB {s.calculate('housing_benefit', 2026)[0] / 52:.2f} its deduction {s.calculate('housing_benefit_non_dep_deductions', 2026)[0] / 52:.2f} reported {rep}", s, 2026, cost=30))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
