"""Throwaway check, not for merging: made-up homes only."""

import collections
import copy
import functools
import logging
import re
import threading
import types
import warnings
import weakref

import numpy as np
import pandas as pd
import pytest

from policyengine_core.reforms import Reform

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data.dataset_schema import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.model_api import YEAR, BenUnit, Household, Person, Scenario, Variable, add
from policyengine_uk.utils import prepared_baseline as helper

ALLOWANCE = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
WAGES = "employment_income_before_lsr"


def homes(path, count, seed=281226, years=(2025,)):
    rng = np.random.default_rng(seed)
    kinds = rng.choice(6, count, p=[0.2, 0.2, 0.2, 0.15, 0.15, 0.1])
    rows = []
    for home, kind in enumerate(kinds, 1):
        # single, couple, lone parent, couple with children, pensioners, sharers
        adults = {0: 1, 1: 2, 2: 1, 3: 2, 4: int(rng.integers(1, 3)), 5: 3}[int(kind)]
        children = int(rng.integers(1, 5)) if kind in (2, 3) else 0
        for a in range(adults):
            unit = home * 10 + (a if kind == 5 else 0)
            rows.append((home, unit, True, int(rng.integers(66, 96) if kind == 4 else rng.integers(18, 66))))
        rows += [(home, home * 10, False, int(rng.integers(0, 18))) for _ in range(children)]
    base = pd.DataFrame(rows, columns=["home", "unit", "adult", "age"])
    n = len(base)
    adult, old = base.adult.to_numpy(), base.age.to_numpy() >= 66
    parent = adult & base.home.isin(base.home[~base.adult]).to_numpy()

    def money(share, low, high, who):
        return np.where(who & (rng.random(n) < share), rng.integers(low, high, n), 0).astype(float)

    person = pd.DataFrame({
        "person_id": np.arange(n) * 3 + 7,
        "person_benunit_id": base.unit, "person_household_id": base.home * 1000,
        "age": base.age, "is_parent": parent,
        "gender": rng.choice(["MALE", "FEMALE"], n),
        "employment_income": money(0.75, 2_000, 180_000, adult & ~old),
        "self_employment_income": money(0.15, -12_000, 90_000, adult),
        "private_pension_income": money(0.7, 0, 45_000, old),
        "state_pension_reported": money(0.95, 2_500, 13_000, old),
        "savings_interest_income": money(0.5, 0, 12_000, adult),
        "dividend_income": money(0.2, 0, 60_000, adult),
        "property_income": money(0.15, 0, 25_000, adult),
        "gift_aid": money(0.1, 0, 3_000, adult),
        "employee_pension_contributions": money(0.4, 0, 9_000, adult & ~old),
        "capital_gains": money(0.2, -5_000, 120_000, adult),
        "hours_worked": money(0.7, 200, 2_400, adult & ~old),
        "childcare_expenses": money(0.3, 0, 9_000, ~adult),
        "is_disabled_for_benefits": adult & (rng.random(n) < 0.12),
        "pip_dl_category": np.where(adult & ~old & (rng.random(n) < 0.12), "ENHANCED", "NONE"),
    })
    units = np.unique(base.unit)
    benunit = pd.DataFrame({
        "benunit_id": units, "would_claim_uc": rng.random(len(units)) < 0.75,
        "would_claim_pc": rng.random(len(units)) < 0.65, "would_claim_child_benefit": rng.random(len(units)) < 0.9,
    })
    household = pd.DataFrame({
        "household_id": np.arange(1, count + 1) * 1000,
        "household_weight": (rng.random(count) * 7_000).round(2),
        "region": rng.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "SOUTH_EAST", "NORTH_WEST"], count),
        "tenure_type": rng.choice(["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"], count),
        "rent": rng.integers(0, 18_000, count).astype(float),
        "council_tax": rng.integers(500, 4_500, count).astype(float),
        "mortgage_interest_repayment": rng.integers(0, 9_000, count).astype(float),
        "main_residence_value": rng.integers(80_000, 900_000, count).astype(float),
        "full_rate_vat_consumption": rng.integers(0, 30_000, count).astype(float),
    })
    data = []
    for year in years:
        table = person.copy()
        if year != years[0]:
            table["employment_income"] = (table.employment_income * (0.4 + rng.random(n) * 1.4)).round(2)
        data.append(UKSingleYearDataset(person=table, benunit=benunit.copy(), household=household.copy(), fiscal_year=year))
    (data[0] if len(years) == 1 else UKMultiYearDataset(datasets=data)).save(str(path))
    return path


def stored(world):
    return {
        (name, *map(str, key if isinstance(key, tuple) else (key,))): np.asarray(value)
        for population in world.populations.values()
        for name, holder in population._holders.items()
        for key, value in holder._memory_storage._arrays.items()
    }


def lower(world, value=10_000):
    world.tax_benefit_system.parameters.get_child(ALLOWANCE).update(period="year:2025:5", value=value)
    world.tax_benefit_system.reset_parameter_caches()
    world.drop_computed_arrays()


def wide(path, count, numbers, texts, many=(2025,)):
    """Homes with ``numbers`` numeric and ``texts`` text columns that the model really reads as inputs."""
    from policyengine_uk.tax_benefit_system import CountryTaxBenefitSystem

    homes(path, count, years=many)
    data = UKMultiYearDataset(str(path)) if len(many) > 1 else UKSingleYearDataset(str(path))
    system = CountryTaxBenefitSystem()
    rng = np.random.default_rng(5)
    tables = [data[y] for y in many] if len(many) > 1 else [data]
    added = {"number": 0, "text": 0}
    for name, variable in sorted(system.variables.items()):
        if variable.formulas or getattr(variable, "adds", None) or variable.definition_period != "year":
            continue
        entity = variable.entity.key
        kind = "text" if variable.value_type.__name__ == "Enum" else "number" if variable.value_type is float else None
        if kind is None or added[kind] >= (texts if kind == "text" else numbers) or "weight" in name or name.startswith("gov") or name in ("capital_gains_before_response", WAGES):
            continue
        used = False
        for single in tables:
            table = getattr(single, entity)
            if name in table.columns:
                break
            n = len(table)
            if kind == "text":
                table[name] = rng.choice([x.name for x in variable.possible_values], n)
            else:
                table[name] = np.where(rng.random(n) < 0.1, rng.integers(0, 500, n), 0).astype(float)
            used = True
        added[kind] += used
    data.save(str(path))
    return added


def main(mode, path, uses):
    import json
    import resource
    import time

    warnings.simplefilter("ignore")

    def use(i, **options):
        t0 = time.perf_counter()
        world = Microsimulation(dataset=path, scenario=Scenario(parameter_changes={ALLOWANCE: 9_000 + 200 * i}), warn_on_missing_takeup_inputs=False, **options)
        del world
        return round(time.perf_counter() - t0, 1)

    out, options = {"mode": mode}, {}
    out["first"] = use(9)
    if mode == "reused":
        t = time.perf_counter()
        options["prepared_baseline"] = Microsimulation.prepare_baseline(dataset=path)
        out["prepare"] = round(time.perf_counter() - t, 1)
    out["build"] = [use(i, **options) for i in range(int(uses))]
    out["gb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1)
    print("@" + json.dumps(out), flush=True)


def test_time(tmp_path):
    import subprocess
    import sys

    lines = []
    for count, numbers, texts, years in ((20_000, 80, 20, (2025,)), (50_000, 80, 20, (2025,)), (20_000, 80, 20, (2025, 2026, 2027, 2028, 2029))):
        path = tmp_path / f"h{count}{len(years)}.h5"
        try:
            added = wide(path, count, numbers, texts, years)
        except Exception as error:
            lines.append(f"{count} {len(years)} years: {error!r}"[:300])
            continue
        lines.append(f"{count} homes, {len(years)} years, added {added}, {path.stat().st_size // 1_000_000} MB")
        for mode in ("fresh", "reused", "reused", "fresh"):
            done = subprocess.run([sys.executable, __file__, mode, str(path), "4"], capture_output=True, text=True)
            lines += [x for x in done.stdout.splitlines() if x.startswith("@")] or [f"{mode} rc {done.returncode} " + done.stderr[-300:].replace("\n", " | ")]
    raise AssertionError("\n".join("E " + x for x in lines))


if __name__ == "__main__":
    import sys

    main(*sys.argv[1:])
