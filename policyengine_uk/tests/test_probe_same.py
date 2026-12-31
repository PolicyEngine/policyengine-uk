"""Probe: a digest of every variable on random homes, to compare two commits. Every test ends in a deliberate failure that shows the digest."""

import hashlib
import time

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

YEAR, LIMIT = 2015, 450
RATE = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2020-01-01.2100-12-31": 0.21}}
CGT = {"gov.hmrc.cgt.basic_rate": {"2020-01-01.2100-12-31": 0.2}}
MONEY = dict(
    employment_income=[0, 0, 9_000, 12_570, 20_000, 38_000, 50_270, 99_000, 160_000],
    self_employment_income=[0, 0, 0, 0, 3_000, 15_000, 70_000],
    private_pension_income=[0, 0, 0, 8_000, 24_000, 35_100],
    savings_interest_income=[0, 0, 500, 4_000],
    dividend_income=[0, 0, 0, 1_500, 30_000],
    property_income=[0, 0, 0, 1_900, 11_000],
    gift_aid=[0, 0, 400, 5_000, 20_000],
    capital_gains=[0, 0, 0, 3_500, 25_000, 400_000],
    capital_gains_badr=[0, 0, 0, 10_000],
    capital_gains_residential_property=[0, 0, 0, 8_000],
    capital_gains_carried_interest=[0, 0, 0, 0, 20_000],
    charitable_investment_gifts=[0, 0, 0, 2_000],
)


def homes(count, seed):
    rng = np.random.default_rng(seed)
    person, benunit, household = [], [], []
    for h in range(count):
        household.append(
            dict(
                household_id=h,
                household_weight=float(rng.lognormal(0, 1)) * 1_000,
                region=str(rng.choice(["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST"])),
                council_tax=float(rng.choice([0, 1_200, 2_400])),
                rent=float(rng.choice([0, 0, 6_000, 12_000])),
            )
        )
        for _ in range(rng.integers(1, 3)):
            b = len(benunit)
            benunit.append(dict(benunit_id=b, claims_all_entitled_benefits=bool(rng.random() < 0.5)))
            married = rng.random() < 0.6
            adults = 2 if married else 1
            benunit[-1]["is_married"] = bool(married)
            base = int(rng.choice([24, 40, 55, 64, 68, 88]))
            for k in range(adults + int(rng.integers(0, 3)) * (base < 60)):
                row = dict(person_id=len(person), person_benunit_id=b, person_household_id=h)
                child = k >= adults
                row["age"] = float(rng.integers(0, 16) if child else base - k)
                for name, values in MONEY.items():
                    row[name] = 0.0 if child else float(rng.choice(values))
                person.append(row)
    return pd.DataFrame(person), pd.DataFrame(benunit), pd.DataFrame(household)


def from_tables(year, seed, reform):
    person, benunit, household = homes(150, seed)
    data = UKSingleYearDataset(person=person, benunit=benunit, household=household, fiscal_year=year)
    return Microsimulation(dataset=UKMultiYearDataset(datasets=[data]), reform=reform)


def from_entries(year, seed, reform):
    """Homes entered by hand, where each amount is left out for some people."""
    person, benunit, household = homes(8, seed)
    rng = np.random.default_rng(seed + 1)
    people = {}
    for row in person.to_dict("records"):
        kept = {k: {year: row[k]} for k in MONEY if rng.random() < 0.6}
        people[f"p{row['person_id']}"] = {"age": {year: row["age"]}, **kept}
    units = {
        f"b{r['benunit_id']}": {
            "members": [f"p{i}" for i in person.person_id[person.person_benunit_id == r["benunit_id"]]],
            "is_married": {year: r["is_married"]},
        }
        for r in benunit.to_dict("records")
    }
    places = {
        f"h{r['household_id']}": {
            "members": [f"p{i}" for i in person.person_id[person.person_household_id == r["household_id"]]],
            **{k: {year: r[k]} for k in ("region", "rent", "council_tax") if rng.random() < 0.7},
        }
        for r in household.to_dict("records")
    }
    return Simulation(situation=dict(people=people, benunits=units, households=places), reform=reform)


FIRST = [
    "household_net_income", "gov_tax", "gov_spending", "gov_balance", "income_tax",
    "capital_gains_tax", "gift_aid_charge", "marriage_allowance",
    "makes_marriage_allowance_election", "uses_property_allowance", "national_insurance",
    "universal_credit", "housing_benefit", "pension_credit",
]


def digest(simulation, year):
    """A running digest after the main results and after every 250 variables. It stops after LIMIT seconds."""
    start, total, errors, moved, marks = time.time(), hashlib.sha256(), 0, 0, []
    names = sorted(simulation.tax_benefit_system.variables)
    names = [n for n in FIRST if n in names] + [n for n in names if n not in FIRST]
    for count, name in enumerate(names, 1):
        if time.time() - start > LIMIT:
            marks.append(f"stopped@{count}:{name}")
            break
        try:
            values = np.asarray(simulation.calculate(name, year))
            if values.dtype == object or values.dtype.kind in "US":
                raw = "|".join(map(str, values)).encode()
            else:
                raw = values.tobytes()
                moved += bool(np.any(values))
        except Exception as error:  # the same error must come on both sides
            errors += 1
            raw = type(error).__name__.encode()
        total.update(name.encode() + raw)
        if count == len(FIRST) or count % 250 == 0 or count == len(names):
            marks.append(f"{count}:{total.hexdigest()[:8]}")
    gift = np.asarray(simulation.calculate("gift_aid_charge", year))
    gains = np.asarray(simulation.calculate("capital_gains_tax", year))
    return (
        " ".join(marks) + f" err{errors} nonzero{moved} "
        f"charged{int((gift > 0).sum())} cgt{int((gains > 0).sum())} | {time.time() - start:.0f}s"
    )


@pytest.mark.parametrize("kind", [from_tables, from_entries])
@pytest.mark.parametrize("reform", [None, RATE, CGT], ids=["law", "rate", "cgt"])
def test_digest(kind, reform):
    simulation = kind(YEAR, 4006, reform)
    pytest.fail(digest(simulation, YEAR))
