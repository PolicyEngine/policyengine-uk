"""Throwaway check, not for merging: 200 made-up homes, fresh against reused."""

import time

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.model_api import Scenario
from policyengine_uk.utils import prepared_baseline as helper

YEARS = (2025, 2026, 2027, 2028)
OUTPUTS = (
    "household_net_income",
    "income_tax",
    "national_insurance",
    "universal_credit",
    "pension_credit",
    "housing_benefit",
    "child_benefit",
    "council_tax_benefit",
    "household_tax",
    "household_benefits",
    "gov_balance",
    "in_relative_poverty_bhc",
)
SCENARIOS = {
    "no change": lambda: Scenario(),
    "allowance": lambda: Scenario(
        parameter_changes={
            "gov.hmrc.income_tax.allowances.personal_allowance.amount": 10_000,
            "gov.dwp.universal_credit.means_test.reduction_rate": 0.45,
        }
    ),
    "dated rates": lambda: Scenario.from_reform(
        {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.22, "2028": 0.25}}
    ),
}


def homes(path, count=200):
    rng = np.random.default_rng(2862)
    adults, children = rng.integers(1, 3, count), rng.integers(0, 4, count)
    size = adults + children
    home = np.repeat(np.arange(1, count + 1), size)
    place = np.concatenate([np.arange(n) for n in size])
    adult = place < np.repeat(adults, size)
    people = len(home)
    old = np.repeat(rng.random(count) < 0.25, size)

    def money(share, top, who):
        return np.where(who & (rng.random(people) < share), rng.integers(0, top, people), 0) * 1.0

    age = np.where(adult, np.where(old, rng.integers(66, 95, people), rng.integers(19, 66, people)), rng.integers(0, 16, people))
    person = pd.DataFrame(
        {
            "person_id": np.arange(1, people + 1),
            "person_benunit_id": home * 10,
            "person_household_id": home * 100,
            "age": age,
            "is_parent": adult & (np.repeat(children, size) > 0),
            "employment_income": money(0.7, 130_000, adult & ~old),
            "self_employment_income": money(0.2, 60_000, adult),
            "private_pension_income": money(0.6, 30_000, adult & old),
            "savings_interest_income": money(0.3, 4_000, adult),
            "dividend_income": money(0.1, 20_000, adult),
            "employee_pension_contributions": money(0.4, 4_000, adult & ~old),
            "capital_gains_before_response": money(0.1, 50_000, adult),
        }
    )
    benunit = pd.DataFrame(
        {
            "benunit_id": np.arange(1, count + 1) * 10,
            "would_claim_uc": rng.random(count) < 0.7,
        }
    )
    household = pd.DataFrame(
        {
            "household_id": np.arange(1, count + 1) * 100,
            "household_weight": rng.integers(1, 5_000, count) * 1.0,
            "region": rng.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"], count),
            "tenure_type": rng.choice(["OWNED_OUTRIGHT", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"], count),
            "rent": rng.integers(0, 14_000, count) * 1.0,
            "council_tax": rng.integers(0, 3_000, count) * 1.0,
            "full_rate_vat_consumption": rng.integers(0, 20_000, count) * 1.0,
        }
    )
    UKSingleYearDataset(person=person, benunit=benunit, household=household, fiscal_year=2025).save(str(path))
    return path


def stored(world):
    return {
        (name, str(period)): np.asarray(holder.get_array(period))
        for population in world.populations.values()
        for name, holder in population._holders.items()
        for period in holder.get_known_periods()
    }


@pytest.mark.parametrize("cls", [Simulation, Microsimulation])
@pytest.mark.parametrize("name", SCENARIOS)
def test_homes(tmp_path, cls, name):
    path = homes(tmp_path / "homes.h5")
    prepared = cls.prepare_baseline(dataset=path)
    # A consumer that changes its own baseline comes first.
    spoiler = cls(dataset=path, scenario=SCENARIOS["allowance"](), prepared_baseline=prepared).baseline
    for parameter in spoiler.tax_benefit_system.parameters.gov.hmrc.get_descendants():
        for bracket in getattr(parameter, "brackets", ()):
            for history in bracket.loaded_values.values():
                history.clear()
        if hasattr(parameter, "annualised"):
            parameter.annualised.update(start="2015-01-01", value=0)
    spoiler.set_input("employment_income_before_lsr", 2026, np.zeros(spoiler.person.count))
    fresh = cls(dataset=path, scenario=SCENARIOS[name]())
    reused = cls(dataset=path, scenario=SCENARIOS[name](), prepared_baseline=prepared)
    checked = 0
    for a, b in ((fresh, reused), (fresh.baseline, reused.baseline), (fresh.baseline.baseline, reused.baseline.baseline)):
        for year in YEARS:
            for variable in OUTPUTS:
                one, two = a.calculate(variable, year), b.calculate(variable, year)
                assert type(one) is type(two)
                np.testing.assert_array_equal(np.asarray(one), np.asarray(two), strict=True)
                assert one.sum() == two.sum()
        left, right = stored(a), stored(b)
        assert left.keys() == right.keys()
        for key in left:
            np.testing.assert_array_equal(left[key], right[key], strict=True, err_msg=str(key))
        checked += len(left)
    changed = not np.array_equal(np.asarray(fresh.calculate("income_tax", 2026)), np.asarray(fresh.baseline.calculate("income_tax", 2026)))
    assert changed == (name != "no change")
    assert checked > 5_000, checked
    if name == "allowance":
        tax = np.asarray(fresh.baseline.calculate("income_tax", 2026)).sum()
        (tmp_path / "x").write_text(f"{checked} {tax}")


def test_time_is_reported(tmp_path):
    path = homes(tmp_path / "homes.h5")
    lines = []

    def timed(label, act):
        start = time.perf_counter()
        result = act()
        lines.append(f"{label} {time.perf_counter() - start:.2f}s")
        return result

    Simulation(dataset=path)
    timed("no scenario", lambda: Simulation(dataset=path))
    timed("fresh", lambda: Simulation(dataset=path, scenario=SCENARIOS["allowance"]()))
    whole = getattr(helper, "_require_own_parts", None)
    if whole:
        helper._require_own_parts = lambda *_: None
    prepared = timed("prepare", lambda: Simulation.prepare_baseline(dataset=path))
    if whole:
        helper._require_own_parts = whole
    for _ in range(2):
        timed("reused", lambda: Simulation(dataset=path, scenario=SCENARIOS["allowance"](), prepared_baseline=prepared))
    source = prepared._simulation
    timed("copy", lambda: helper._independent_copy(source))
    if hasattr(helper, "_require_own_parts"):
        memo = {}
        copied = helper._independent_copy(source, memo)
        try:
            timed("check", lambda: whole(copied, memo))
        except TypeError as error:
            lines.append(str(error))
        lines.append(f"{len(memo)} pairs")
        import inspect

        text = inspect.getsource(helper._require_own_parts).replace("raise TypeError(", "problems.append(")
        problems, names = [], dict(vars(helper))
        names["problems"] = problems
        exec(text, names)
        names["_require_own_parts"](copied, memo)
        lines.append(f"problems {sorted(set(problems))[:20]} {len(problems)}")
    lines.append(f"branches {len(source.branches)} {len(source.baseline.branches)}")
    raise AssertionError("; ".join(lines))


def test_time_alone(tmp_path):
    import cProfile
    import gc
    import io
    import pstats

    path = homes(tmp_path / "homes.h5")
    lines = []

    def timed(label, act, times=3):
        taken = []
        for _ in range(times):
            gc.collect()
            start = time.perf_counter()
            result = act()
            taken.append(time.perf_counter() - start)
        lines.append(f"{label} {' '.join(f'{t:.2f}' for t in taken)}")
        return result

    Simulation(dataset=path)
    timed("no scenario", lambda: Simulation(dataset=path))
    timed("fresh", lambda: Simulation(dataset=path, scenario=SCENARIOS["allowance"]()))
    prepared = timed("prepare", lambda: Simulation.prepare_baseline(dataset=path), 2)
    timed(
        "reused",
        lambda: Simulation(
            dataset=path, scenario=SCENARIOS["allowance"](), prepared_baseline=prepared
        ),
    )
    source = prepared._simulation
    timed("copy", lambda: helper._independent_copy(source))
    timed(
        "validate",
        lambda: helper._identity(path, False, None, Simulation, Simulation._baseline_options),
    )
    timed("shared code", lambda: helper._shared_code(source))
    profile = cProfile.Profile()
    profile.enable()
    helper._independent_copy(source)
    profile.disable()
    out = io.StringIO()
    pstats.Stats(profile, stream=out).sort_stats("cumulative").print_stats(28)
    raise AssertionError(
        "; ".join(lines) + " ;; " + "\nE   ".join(out.getvalue().split("\n")[:45])
    )
