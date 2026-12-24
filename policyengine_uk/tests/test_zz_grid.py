"""An income-related ESA award that disable_simulated_benefits holds stays with
the person who reported it in the dataset year.

The reform pays the dataset year's reported award in every later year. Winter
Heating Payment (SSI 2023/16 reg 4(3)(e)(ii)) and the Cold Weather Payment (SI
1988/1724 reg 1A(3)(e)(ii)) ask about the group of the person whose award it
is, so a later year's reports must not move the award to somebody else.

Each household is a couple: "younger", 42, and "elder", 45, who is the head.
Neither works and there are no children, premiums or Universal Credit, so only
the support component of the person with the award can qualify them. In Scotland
the couple gets the Winter Heating Payment, and in the North East of England
£25 for one cold period.
"""

from itertools import product

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

YEARS = (2023, 2024, 2025)
# Regulation 9 of SSI 2023/16, as it stood in each winter.
WINTER_HEATING = {2023: 55.05, 2024: 58.75, 2025: 59.75}
COLD_PERIOD = 25
FROZEN = {"gov.contrib.policyengine.disable_simulated_benefits": True}
MEMBERS = ("younger", "elder")

# Who reports an award in 2023, 2024 and 2025.
REPORTERS = {
    "the same person every year": ("younger", "younger", "younger"),
    "the other person later": ("younger", "elder", "elder"),
    "nobody later": ("younger", "", ""),
    "nobody, then the other person": ("younger", "", "elder"),
    "both later": ("younger", "younger elder", "younger elder"),
    "the elder, then the younger": ("elder", "younger", "younger"),
    "the elder, then nobody": ("elder", "", ""),
    "both, then one": ("younger elder", "elder", "younger"),
    "both, then nobody": ("younger elder", "", ""),
}


def person(age, reports, couple=None, **inputs):
    """A person who reports £4,000 in each year that ``reports`` marks true."""
    couple = couple or [True] * len(reports)
    return [
        {
            "age": age,
            "is_claimant_or_partner": in_couple,
            "esa_income_reported": 4_000.0 if report else 0.0,
            **inputs,
        }
        for report, in_couple in zip(reports, couple)
    ]


def simulate(families, years=YEARS, reform=FROZEN, **benunit_inputs):
    """One simulation of every family, each a region and its people. The data
    cover ``years``, so the first of them is the dataset year."""

    def frames(i, year):
        people = [
            {
                "person_id": 10 * family + j,
                "person_benunit_id": family,
                "person_household_id": family,
                "current_education": "NOT_IN_EDUCATION",
                **member[i],
            }
            for family, (_, members) in enumerate(families, start=1)
            for j, member in enumerate(members)
        ]
        ids = range(1, len(families) + 1)
        return UKSingleYearDataset(
            person=pd.DataFrame(people),
            benunit=pd.DataFrame({"benunit_id": ids, **benunit_inputs}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "region": [region for region, _ in families],
                    "cold_weather_payment_periods": 1.0,
                }
            ),
            fiscal_year=year,
        )

    dataset = UKMultiYearDataset(
        datasets=[frames(i, year) for i, year in enumerate(years)]
    )
    return Simulation(dataset=dataset, reform=reform)


def payment(simulation, region, year):
    name = "winter_heating_payment" if region == "SCOTLAND" else "cold_weather_payment"
    return simulation.calculate(name, year)


def amount(region, year):
    return WINTER_HEATING[year] if region == "SCOTLAND" else COLD_PERIOD


import hashlib


def test_grid():
    grid = list(product(product((0, 1), repeat=6), range(4), range(3)))
    joins = {0: [True] * 3, 1: [False, True, True], 2: [True, False, False]}
    for region, uc in product(("SCOTLAND", "NORTH_EAST"), (False, True)):
        families = [
            (
                region,
                [
                    person(42, r[:3], couple=joins[m], esa_includes_support_component=bool(c & 1)),
                    person(45, r[3:], esa_includes_support_component=bool(c & 2)),
                ],
            )
            for r, c, m in grid
        ]
        s = simulate(families, would_claim_uc=uc)
        stable = np.array([len(set(r[:3])) == 1 and len(set(r[3:])) == 1 for r, c, m in grid])
        for year in YEARS:
            bits = payment(s, region, year) > 0
            text = np.packbits(bits).tobytes().hex()
            for k in range(0, len(text), 200):
                print("GRID", region[0], int(uc), year, k // 200, text[k : k + 200])
            digest = hashlib.sha256()
            for name in ("household_net_income", "household_benefits", "council_tax_reduction", "esa_income", "claimant_or_partner_esa_income", "winter_heating_payment", "cold_weather_payment"):
                v = s.calculate(name, year)
                digest.update(np.asarray(v)[stable].tobytes())
            on = s.calculate("is_on_income_related_esa", year)
            digest.update(np.asarray(on)[np.repeat(stable, 2)].tobytes())
            digest.update(np.asarray(s.calculate("esa_income_reported", year))[np.repeat(stable, 2)].tobytes())
            print("STABLE", region[0], int(uc), year, int(stable.sum()), digest.hexdigest()[:24])
            print("NET", region[0], int(uc), year, float(np.asarray(s.calculate("household_net_income", year)).sum()))
    raise SystemError("grid done")
