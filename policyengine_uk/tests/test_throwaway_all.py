"""Throwaway: every variable, a simulation after a transfer against a new one."""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset

RISE = {"gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {"2025": 0.16}}
TAX = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2025": 0.25}}


def data(count, first, seed):
    rng = np.random.default_rng(seed)
    ids = first + np.arange(count)
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": rng.integers(5, 95, count).clip(18),
                "gender": rng.choice(["MALE", "FEMALE"], count),
                "employment_income": rng.choice([0, 12_570, 30_000, 120_000], count).astype("float32"),
                "savings_interest_income": rng.choice([0.0, 1_000.0], count),
                "state_pension_reported": rng.choice([0.0, 5_200.0], count),
                "self_employment_income": rng.choice([0.0, 5_000.0], count),
                "capital_gains": rng.choice([0.0, 9_000.0], count),
                "months_since_last_birthday": 0,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": rng.uniform(1, 9, count),
                "region": rng.choice(["LONDON", "WALES", "SCOTLAND"], count),
                "tenure_type": rng.choice(["RENT_PRIVATELY", "OWNED_OUTRIGHT"], count),
                "rent": 6_000.0,
                "council_tax": 1_500.0,
            }
        ),
        fiscal_year=2025,
    )


def read(simulation):
    out = {}
    for name, variable in simulation.tax_benefit_system.variables.items():
        for year in (2025, 2027):
            try:
                out[name, year] = np.asarray(simulation.calculate(name, year))
            except Exception as error:
                out[name, year] = f"{type(error).__name__}: {error}"[:150]
    return out


def differ(a, b):
    lines = []
    for key in a:
        x, y = a[key], b[key]
        if isinstance(x, str) or isinstance(y, str):
            if not (isinstance(x, str) and isinstance(y, str)):
                lines.append(f"{key}: {str(x)[:120]} | {str(y)[:120]}")
        elif not np.array_equal(x, y):
            lines.append(f"{key}: {x[:4]} | {y[:4]}")
    return lines


@pytest.mark.parametrize("own", [None, RISE, TAX], ids=["law", "ni", "tax"])
@pytest.mark.parametrize("donors", [None, RISE], ids=["law", "ni"])
def test_print(own, donors):
    donor = Simulation(dataset=data(12, 1, 0), reform=donors)
    before = read(donor)
    recipient = Simulation(dataset=data(5, 101, 1), reform=own)
    recipient.build_from_populations(donor.populations)
    fresh = Simulation(dataset=data(12, 1, 0), reform=own)
    lines = []
    for label, a, b in (
        ("recipient", recipient, fresh),
        ("baseline", recipient.baseline, fresh.baseline),
        ("second", recipient.baseline.baseline, fresh.baseline.baseline),
    ):
        if b is None:
            assert a is None
            continue
        got, want = read(a), read(b)
        errors = sum(isinstance(v, str) for v in want.values())
        lines += [f"{label}: {len(got)} read, {errors} errors in the new one"]
        lines += differ(got, want)[:12]
    later = read(donor)
    lines += ["donor moved:", *differ(later, before)[:5]]
    for year in (2025, 2027):
        frames = [
            UKSingleYearDataset.from_simulation(each, year)
            for each in (recipient, donor, fresh)
        ]
        for table in ("person", "benunit", "household"):
            r, d, f = (getattr(frame, table) for frame in frames)
            lines.append(
                f"{year} {table}: donor only {sorted(set(d) - set(r))}, "
                f"recipient only {sorted(set(r) - set(d))}, unequal to donor's "
                f"{[c for c in r if c in d and not r[c].equals(d[c])][:6]}"
            )
        reloaded = read(Simulation(dataset=frames[0], reform=own))
        lines += [f"reload {year}:", *differ(reloaded, read(recipient))[:12]]
    raise AssertionError("\nE   ".join(["", *lines]))
