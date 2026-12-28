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


def briefly(test):
    """Any error as a few lines."""
    @functools.wraps(test)
    def run(*args, **kwargs):
        import traceback
        try:
            return test(*args, **kwargs)
        except AssertionError:
            raise
        except Exception as error:
            frames = traceback.extract_tb(error.__traceback__)
            where = "\n".join(f"E {f.filename[-60:]}:{f.lineno} {f.name}: {str(f.line)[:110]}" for f in frames[-9:])
            raise AssertionError(f"{error!r}"[:200] + "\n" + where) from None
    return run

YEARS = (2025, 2026, 2027, 2028, 2029)
OUTPUTS = (
    "household_net_income", "income_tax", "national_insurance", "universal_credit", "pension_credit", "housing_benefit",
    "child_benefit", "capital_gains_tax", "household_tax", "household_benefits", "gov_balance", "in_poverty_bhc",
    "equiv_household_net_income", "household_income_decile", "vat", "stamp_duty_land_tax", "tax_credits",
)
RATE = "gov.hmrc.income_tax.rates.uk[0].rate"


class income_tax(Variable):
    def formula(person, period, parameters):
        return 0.3 * np.maximum(person("employment_income", period) - parameters(period).gov.hmrc.income_tax.allowances.personal_allowance.amount, 0)


class Structural(Reform):
    def apply(self):
        self.update_variable(income_tax)
        self.neutralize_variable("child_benefit")
        self.modify_parameters(Structural.edit)

    @staticmethod
    def edit(parameters):
        parameters.get_child(ALLOWANCE).update(period="year:2026:3", value=8_000)
        return parameters


def both_sides(simulation):
    """A modifier that changes the reform and the counterfactual it is compared with."""
    lower(simulation.baseline, 11_000)
    simulation.baseline.apply_reform({"gov.hmrc.child_benefit.amount.eldest": {"2026-01-01.2027-12-31": 40}})
    simulation.set_input(WAGES, 2027, np.asarray(simulation.calculate(WAGES, 2027)) * 1.1)


def before(simulation):
    simulation.tax_benefit_system.parameters.gov.economic_assumptions.yoy_growth.obr.average_earnings.update(period="year:2026:2", value=0.08)


SCENARIOS = {
    "rates": lambda: Scenario(parameter_changes={RATE: {"2026": 0.23, "2028": 0.27}, "gov.contrib.conservatives.cb_hitc_household": True, "gov.dwp.universal_credit.means_test.reduction_rate": 0.5}),
    "structural": lambda: Scenario.from_reform(Structural),
    "both sides": lambda: Scenario(simulation_modifier=both_sides),
    "before the data": lambda: Scenario(simulation_modifier=before, applied_before_data_load=True),
}


def spoil(world):
    """A consumer that changes much of its own baseline in place."""
    world.calculate("household_net_income", 2026)
    for each in (world, world.baseline):
        system = each.tax_benefit_system
        for part in list(system.parameters.gov.get_descendants()):
            try:
                history = getattr(part, "values_list", None) or ()
            except ValueError:
                continue
            for value in history:
                if isinstance(value.value, list):
                    value.value.clear()
        for variable in system.variables.values():
            for name in ("adds", "subtracts", "reference"):
                if isinstance(getattr(variable, name, None), (list, dict)):
                    getattr(variable, name).clear()
        for population in each.populations.values():
            for holder in population._holders.values():
                for array in holder._memory_storage._arrays.values():
                    if isinstance(array, np.ndarray) and array.flags.writeable and array.dtype.kind in "fiu":
                        array[...] = 1
        each.apply_reform(Structural)


@pytest.mark.parametrize("cls", [Simulation, Microsimulation])
@pytest.mark.parametrize("name", SCENARIOS)
@briefly
def test_homes(tmp_path, cls, name):
    warnings.simplefilter("ignore")
    path = homes(tmp_path / "h.h5", 240, years=YEARS if name in ("rates", "both sides") else (2025,))
    prepared = cls.prepare_baseline(dataset=path)

    def build(which, token):
        return cls(dataset=path, scenario=SCENARIOS[which](), prepared_baseline=token)

    for first in SCENARIOS:
        if first != name:
            spoil(build(first, prepared).baseline)
    fresh, reused = build(name, None), build(name, prepared)
    arrays = 0
    for one, two in ((fresh, reused), (fresh.baseline, reused.baseline), (fresh.baseline.baseline, reused.baseline.baseline)):
        for year in YEARS:
            for variable in OUTPUTS:
                a, b = one.calculate(variable, year), two.calculate(variable, year)
                assert type(a) is type(b)
                np.testing.assert_array_equal(np.asarray(a), np.asarray(b), strict=True)
                if cls is Microsimulation:
                    np.testing.assert_array_equal(a.weights, b.weights)
                    assert a.sum() == b.sum()
        left, right = stored(one), stored(two)
        assert left.keys() == right.keys()
        for key in left:
            np.testing.assert_array_equal(left[key], right[key], strict=True, err_msg=str(key))
        arrays += len(left)
    assert not np.array_equal(np.asarray(fresh.calculate("household_net_income", 2026)), np.asarray(fresh.baseline.calculate("household_net_income", 2026)))
    assert arrays > 5_000, arrays
