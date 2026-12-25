"""Throwaway: every variable for families, a simulation after a transfer against a new one."""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.savings_income_projection import GDP_PER_HEAD, OBR_SAVINGS_INCOME_2022_2025

NI = {"gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {"2023": 0.16}}
TAX = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2023": 0.25}}
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def families(first, seed, rule, count=6):
    rng = np.random.default_rng(seed)
    rows = []
    for h in range(count):
        hid = first + h
        adults = 1 + h % 2
        for i in range(adults + h % 3):
            child = i >= adults
            rows.append(
                dict(
                    person_id=hid * 10 + i,
                    person_benunit_id=hid,
                    person_household_id=hid,
                    age=int(rng.integers(1, 16)) if child else int(rng.integers(20, 85)),
                    gender=str(rng.choice(["MALE", "FEMALE"])),
                    employment_income=0.0 if child else float(rng.choice([0, 6_000, 12_570, 50_270, 125_140])),
                    self_employment_income=0.0 if child else float(rng.choice([-3_000, 0, 1_000, 8_000])),
                    savings_interest_income=0.0 if child else float(rng.choice([0, 1_000, 20_000])),
                    state_pension_reported=0.0 if child else float(rng.choice([0, 5_200])),
                    capital_gains=0.0 if child else float(rng.choice([0, 3_000, 90_000])),
                    childcare_expenses=float(rng.choice([0, 2_000])) if child else 0.0,
                    uc_limited_capability_for_WRA=bool(not child and rng.random() < 0.3),
                    hours_worked=0.0 if child else float(rng.choice([0, 900, 1_900])),
                    months_since_last_birthday=int(rng.integers(0, 12)),
                )
            )
    person = pd.DataFrame(rows).astype({"employment_income": "float32", "hours_worked": "float32"})
    ids = first + np.arange(count)
    return UKSingleYearDataset(
        person=person,
        benunit=pd.DataFrame({"benunit_id": ids, "would_claim_uc": True}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": rng.uniform(1, 9, count),
                "region": [REGIONS[h % 4] for h in range(count)],
                "tenure_type": [["RENT_PRIVATELY", "OWNED_OUTRIGHT", "RENT_FROM_COUNCIL"][h % 3] for h in range(count)],
                "rent": 6_000.0,
                "council_tax": 1_500.0,
            }
        ),
        fiscal_year=2023,
        savings_income_projection=rule,
    )


def situation():
    people = {
        "a": {"age": {2023: 41}, "employment_income": {2023: 9_000, 2026: 15_000}},
        "b": {"age": {2023: 38}, "self_employment_income": {2023: -500}},
        "c": {"age": {2023: 3}},
        "d": {"age": {2023: 79}, "state_pension_reported": {2023: 5_200}, "savings_interest_income": {2023: 4_000}},
    }
    return {
        "people": people,
        "benunits": {"x": {"members": ["a", "b", "c"]}, "y": {"members": ["d"]}},
        "households": {
            "h": {"members": ["a", "b", "c"], "region": {2023: "SCOTLAND"}, "rent": {2023: 7_000}},
            "k": {"members": ["d"], "region": {2023: "WALES"}, "council_tax": {2023: 1_200}},
        },
    }


KEY = """age employment_income self_employment_income savings_interest_income state_pension capital_gains capital_gains_tax income_tax
national_insurance universal_credit uc_LCWRA_element child_benefit pension_credit housing_benefit council_tax_benefit household_net_income
hbai_household_net_income household_weight in_poverty hours_worked marginal_tax_rate""".split()


def read(simulation, years=(2026,), names=None):
    out = {}
    for name in names or simulation.tax_benefit_system.variables:
        for year in years:
            try:
                out[name, year] = np.asarray(simulation.calculate(name, year))
            except Exception as error:
                out[name, year] = f"{type(error).__name__}: {error}"[:150]
    return out


def differ(a, b):
    lines = []
    for key in b:
        x, y = a.get(key), b[key]
        if isinstance(x, str) or isinstance(y, str) or x is None:
            if not (isinstance(x, str) and isinstance(y, str)):
                lines.append(f"{key}: {str(x)[:120]} | {str(y)[:120]}")
        elif not (np.array_equal(x, y) or (x.dtype.kind == "f" and np.array_equal(x, y, equal_nan=True))):
            lines.append(f"{key}: {x[:4]} | {y[:4]}")
    return lines


CASES = {
    "data-law-law": ("data", None, None, Simulation),
    "data-tax-ni": ("data", TAX, NI, Simulation),
    "data-law-tax-micro": ("data", None, TAX, Microsimulation),
    "situation-tax-law": ("situation", TAX, None, Simulation),
}


@pytest.mark.parametrize("case", CASES)
def test_print(case):
    source, own, donors, kind = CASES[case]

    def make(reform):
        given = (
            dict(dataset=families(1, 0, OBR_SAVINGS_INCOME_2022_2025))
            if source == "data"
            else dict(situation=situation())
        )
        return kind(**given, reform=reform)

    donor = make(donors)
    before = read(donor, (2023, 2026), KEY)
    recipient = kind(dataset=families(101, 1, GDP_PER_HEAD, 5), reform=own)
    for name in ("household_net_income", "state_pension", "capital_gains_tax", "marginal_tax_rate"):
        recipient.calculate(name, 2023)
    old = recipient.baseline
    old_before = np.asarray(old.calculate("household_net_income", 2026))
    recipient.build_from_populations(donor.populations)
    fresh = make(own)
    lines = [case]
    a, b = recipient, fresh
    level = 0
    while b is not None:
        got, want = read(a, (2024,) if level else (2026,)), read(b, (2024,) if level else (2026,))
        errors = [k for k, x in want.items() if isinstance(x, str)]
        lines += [f"level {level}: {len(want)} read, {len(errors)} errors in the new one", *differ(got, want)[:15]]
        a, b, level = a.baseline, b.baseline, level + 1
    lines += ["donor moved:", *differ(read(donor, (2023, 2026), KEY), before)[:5]]
    lines += [f"old baseline moved: {not np.array_equal(old_before, np.asarray(old.calculate('household_net_income', 2026)))}"]
    if source == "data":
        for year in (2023, 2026):
            reloaded = kind(dataset=UKSingleYearDataset.from_simulation(recipient, year), reform=own)
            as_new = kind(dataset=UKSingleYearDataset.from_simulation(fresh, year), reform=own)
            lines += [f"reload {year}: against a new simulation's reload", *differ(read(reloaded, (year, 2027), KEY), read(as_new, (year, 2027), KEY))[:15]]
            if year == 2023:
                lines += ["reload 2023 against recipient", *differ(read(reloaded, (2023, 2027), KEY), read(recipient, (2023, 2027), KEY))[:15]]
                lines += ["new one's reload 2023 against it", *differ(read(as_new, (2023, 2027), KEY), read(fresh, (2023, 2027), KEY))[:15]]
        recipient.subsample(n=4, seed=5, time_period=2023)
        fresh.subsample(n=4, seed=5, time_period=2023)
        lines += ["subsample", *differ(read(recipient, (2026,), KEY), read(fresh, (2026,), KEY))[:8]]
        lines += ["subsample baseline", *differ(read(recipient.baseline, (2026,), KEY), read(fresh.baseline, (2026,), KEY))[:8]]
    raise AssertionError("\nE   ".join(["", *lines]))
