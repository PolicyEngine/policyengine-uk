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


