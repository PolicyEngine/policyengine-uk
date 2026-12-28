"""Throwaway check, not for merging: 200 made-up homes, ordinary uses, fresh against reused."""

import gc
import threading
import types
import warnings

import numpy as np
import pandas as pd
import pytest

from policyengine_core.reforms import Reform

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data.dataset_schema import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.model_api import YEAR, Household, Scenario, Variable
from policyengine_uk.utils import prepared_baseline as helper

ALLOWANCE = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
WAGES = "employment_income_before_lsr"
YEARS = (2024, 2025, 2026, 2027, 2030)
OUTPUTS = (
    "household_net_income", "income_tax", "national_insurance", "universal_credit", "pension_credit",
    "housing_benefit", "child_benefit", "state_pension", "capital_gains_tax", "household_tax",
    "household_benefits", "gov_balance", "in_relative_poverty_bhc", "in_poverty_ahc", "household_income_decile",
    "vat", "council_tax_benefit",
)


def homes(path, count=200, seed=90210, several=False):
    rng = np.random.default_rng(seed)
    adults, children = rng.integers(1, 4, count), rng.integers(0, 5, count)
    size = adults + children
    home = np.repeat(np.arange(1, count + 1), size)
    place = np.concatenate([np.arange(n) for n in size])
    adult = place < np.repeat(adults, size)
    third = place == 2
    people = len(home)
    # A third adult is a family of their own.
    unit = home * 10 + (adult & third)
    old = np.repeat(rng.random(count) < 0.3, size)
    units = np.unique(unit)

    def money(share, low, top, who):
        return np.where(who & (rng.random(people) < share), rng.integers(low, top, people), 0) * 1.0

    age = np.where(adult, np.where(old, rng.integers(66, 95, people), rng.integers(18, 66, people)),
                   rng.integers(0, 18, people))
    person = pd.DataFrame({
        "person_id": np.arange(1, people + 1), "person_benunit_id": unit, "person_household_id": home * 100,
        "age": age, "is_parent": adult & ~third & (np.repeat(children, size) > 0),
        "gender": rng.choice(["MALE", "FEMALE"], people),
        "employment_income": money(0.7, 0, 160_000, adult & ~old),
        "self_employment_income": money(0.2, -8_000, 60_000, adult),
        "private_pension_income": money(0.6, 0, 40_000, adult & old),
        "state_pension_reported": money(0.9, 3_000, 12_000, adult & old),
        "savings_interest_income": money(0.4, 0, 9_000, adult),
        "dividend_income": money(0.2, 0, 30_000, adult),
        "property_income": money(0.1, 0, 20_000, adult),
        "employee_pension_contributions": money(0.4, 0, 6_000, adult & ~old),
        "capital_gains": money(0.2, 0, 90_000, adult),
        "pip_dl_category": np.where(adult & (rng.random(people) < 0.1), "STANDARD", "NONE"),
    })
    benunit = pd.DataFrame({"benunit_id": units, "would_claim_uc": rng.random(len(units)) < 0.7,
                            "would_claim_pc": rng.random(len(units)) < 0.6})
    household = pd.DataFrame({
        "household_id": np.arange(1, count + 1) * 100, "household_weight": rng.integers(1, 9_000, count) * 1.0,
        "region": rng.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "SOUTH_WEST"], count),
        "tenure_type": rng.choice(["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY", "RENT_FROM_HA"], count),
        "rent": rng.integers(0, 16_000, count) * 1.0, "council_tax": rng.integers(0, 3_500, count) * 1.0,
        "full_rate_vat_consumption": rng.integers(0, 25_000, count) * 1.0,
    })
    data = [UKSingleYearDataset(person=person, benunit=benunit, household=household, fiscal_year=2024)]
    if several:
        for year in range(2025, 2028):
            p = person.copy()
            p["employment_income"] = (p.employment_income * rng.random(people) * 2).round()
            data.append(UKSingleYearDataset(person=p, benunit=benunit, household=household, fiscal_year=year))
        UKMultiYearDataset(datasets=data).save(str(path))
    else:
        data[0].save(str(path))
    return path


def stored(world):
    return {
        (name, *map(str, key if isinstance(key, tuple) else (key,))): np.asarray(value)
        for population in world.populations.values()
        for name, holder in population._holders.items()
        for key, value in holder._memory_storage._arrays.items()
    }


def same(one, two):
    assert type(one) is type(two)
    np.testing.assert_array_equal(np.asarray(one), np.asarray(two), strict=True)
    if np.asarray(one).dtype.kind in "biuf":
        assert one.sum() == two.sum() or (np.isnan(one.sum()) and np.isnan(two.sum()))


def compare(a, b, years=YEARS, inner=True):
    pairs = [(a, b), (a.baseline, b.baseline)]
    if inner and getattr(a.baseline, "baseline", None) is not None:
        pairs.append((a.baseline.baseline, b.baseline.baseline))
    count = 0
    for one, two in pairs:
        for year in years:
            for variable in OUTPUTS:
                same(one.calculate(variable, year), two.calculate(variable, year))
        left, right = stored(one), stored(two)
        assert left.keys() == right.keys()
        for key in left:
            np.testing.assert_array_equal(left[key], right[key], strict=True, err_msg=str(key))
        count += len(left)
        assert sorted(one.input_variables) == sorted(two.input_variables)
    return count


class levy(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    label = "levy"

    def formula(household, period, parameters):
        return 0.01 * household("household_net_income", period)


class InPlace(Reform):
    def apply(self):
        self.modify_parameters(self.edit)
        self.add_variable(levy)
        self.neutralize_variable("child_benefit")

    @staticmethod
    def edit(parameters):
        parameters.get_child(ALLOWANCE).update(period="year:2025:4", value=9_000)
        parameters.gov.hmrc.income_tax.rates.uk.brackets[1].threshold.update(period="year:2025:4", value=20_000)
        return parameters


def touch_both(simulation):
    """A modifier that edits its own simulation and its baseline in place."""
    for world, value in ((simulation, 9_000), (simulation.baseline, 12_000)):
        world.tax_benefit_system.parameters.get_child(ALLOWANCE).update(period="year:2026:1", value=value)
        world.tax_benefit_system.reset_parameter_caches()
        world.set_input(WAGES, 2026, np.full(world.person.count, 40_000.0))


SCENARIOS = {
    "in place": lambda: Scenario.from_reform(InPlace),
    "modifier": lambda: Scenario(simulation_modifier=touch_both),
    "growth": lambda: Scenario(parameter_changes={
        "gov.economic_assumptions.yoy_growth.obr.average_earnings": {"2026": 0.1}, ALLOWANCE: 10_000}),
    "responses": lambda: Scenario(parameter_changes={
        "gov.simulation.labour_supply_responses.substitution_elasticity": 0.25,
        "gov.simulation.labour_supply_responses.income_elasticity": -0.05,
        "gov.hmrc.income_tax.rates.uk[0].rate": 0.25}),
}


def build(cls, path, name, token):
    return cls(dataset=path, scenario=SCENARIOS[name](), prepared_baseline=token)


@pytest.mark.parametrize("cls", [Simulation, Microsimulation])
@pytest.mark.parametrize("name", SCENARIOS)
def test_same(tmp_path, cls, name):
    path = homes(tmp_path / "h.h5", several=name == "in place")
    prepared = cls.prepare_baseline(dataset=path)
    # Consumers that change things in place come first.
    for first in ("modifier", "in place"):
        spoiler = build(cls, path, first, prepared).baseline
        spoiler.apply_reform(InPlace)
        spoiler.calculate("household_net_income", 2026)
        for variable in spoiler.tax_benefit_system.variables.values():
            for attribute in ("adds", "subtracts", "reference", "metadata"):
                part = getattr(variable, attribute, None)
                if isinstance(part, (list, dict)):
                    part.clear()
        for year in spoiler.dataset.datasets.values():
            for table in year.tables:
                table.iloc[:, -1] = table.iloc[0, -1]
                table.index.name = "spoiled"
    fresh, reused = build(cls, path, name, None), build(cls, path, name, prepared)
    if name == "in place":
        same(fresh.calculate("levy", 2026), reused.calculate("levy", 2026))
    assert compare(fresh, reused) > 1_000
    for year in fresh.baseline.dataset.datasets:
        for one, two in zip(fresh.baseline.dataset[year].tables, reused.baseline.dataset[year].tables):
            pd.testing.assert_frame_equal(one, two)
            assert one.index.name == two.index.name


@pytest.mark.parametrize("cls", [Simulation, Microsimulation])
def test_uses_of_the_result(tmp_path, cls):
    """Branches, new inputs, a new reform, a smaller sample and an export of the baseline."""
    path = homes(tmp_path / "h.h5")
    prepared = cls.prepare_baseline(dataset=path)
    outcomes = []
    for token in (None, prepared):
        world = build(cls, path, "growth", token)
        got = []
        base = world.baseline
        got.append(base.calculate("income_tax", 2026))
        branch = base.get_branch("more", clone_system=True)
        branch.set_input(WAGES, 2026, np.full(base.person.count, 60_000.0))
        got.append(branch.calculate("income_tax", 2026))
        got.append(base.calculate("marginal_tax_rate", 2026))
        got.append(base.clone().calculate("universal_credit", 2027))
        got.append(base.to_input_dataframe())
        base.set_input(WAGES, 2026, np.full(base.person.count, 30_000.0))
        got.append(base.calculate("household_net_income", 2026))
        got.append(world.calculate("household_net_income", 2026))
        base.apply_reform(InPlace)
        got.append(base.calculate("income_tax", 2026))
        got.append(base.changed_from_baseline)
        got.append(base.baseline.calculate("income_tax", 2026))
        other = build(cls, path, "growth", token)
        other.subsample(n=50, seed="a")
        got.append(other.calculate("household_net_income", 2026))
        got.append(other.baseline.calculate("household_net_income", 2026))
        got.append(other.baseline.dataset[2026].person)
        got.append(other.calculate("household_id", 2026))
        outcomes.append(got)
    for one, two in zip(*outcomes, strict=True):
        if isinstance(one, pd.DataFrame):
            pd.testing.assert_frame_equal(one, two)
        elif isinstance(one, bool):
            assert one == two
        else:
            same(one, two)


def test_failures_then_a_second_try(tmp_path, monkeypatch):
    path = homes(tmp_path / "h.h5", count=20)
    prepared = Microsimulation.prepare_baseline(dataset=path)
    fresh = build(Microsimulation, path, "growth", None)

    def stop(simulation):
        simulation.baseline.tax_benefit_system.parameters.get_child(ALLOWANCE).update(period="year:2026:1", value=1)
        raise RuntimeError("stop")

    with pytest.raises(RuntimeError):
        Microsimulation(dataset=path, scenario=Scenario(simulation_modifier=stop), prepared_baseline=prepared)
    original = helper._match
    calls = []

    def half(source, clone, memo):
        calls.append(1)
        if len(calls) == 2:
            raise MemoryError("half way")
        return original(source, clone, memo)

    monkeypatch.setattr(helper, "_match", half)
    with pytest.raises(MemoryError):
        build(Microsimulation, path, "growth", prepared)
    monkeypatch.setattr(helper, "_match", original)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(Warning):
            build(Microsimulation, path, "growth", prepared)
    with pytest.raises(TypeError):
        Microsimulation(dataset=path, scenario=Scenario(), prepared_baseline=prepared, nonsense=1)
    results = []

    def elsewhere():
        results.append(build(Microsimulation, path, "growth", prepared))

    thread = threading.Thread(target=elsewhere)
    thread.start()
    thread.join()
    compare(fresh, results[0], years=(2026,))


def test_many_threads(tmp_path):
    path = homes(tmp_path / "h.h5", count=20)
    prepared = Simulation.prepare_baseline(dataset=path)
    results, refused, other = [], [], []

    def work():
        done = 0
        while done < 2:
            try:
                results.append(build(Simulation, path, "in place", prepared))
                done += 1
            except ValueError as error:
                (refused if "another thread" in str(error) else other).append(str(error))
                threading.Event().wait(0.2)
            except Exception as error:
                other.append(repr(error))
                return

    threads = [threading.Thread(target=work) for _ in range(3)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not other, other[:2]
    assert refused and len(results) == 6
    fresh = build(Simulation, path, "in place", None)
    for each in results:
        compare(fresh, each, years=(2026,))


PLAIN = (str, int, float, bytes, bool, type(None), type, types.ModuleType, np.dtype, np.generic, types.CodeType,
         types.BuiltinFunctionType, types.GetSetDescriptorType, types.MemberDescriptorType)


def reach(root):
    """Everything reachable by the collector's own links, through functions' closures but not their modules."""
    found, pending = {}, [(root, "")]
    while pending:
        item, path = pending.pop()
        if isinstance(item, PLAIN) or id(item) in found:
            continue
        found[id(item)] = (item, path)
        if isinstance(item, types.FunctionType):
            links = [*(item.__closure__ or ()), item.__defaults__, item.__kwdefaults__, item.__dict__]
        else:
            links = gc.get_referents(item)
            if isinstance(item, np.ndarray) and item.dtype.hasobject:
                links += item.ravel().tolist()
        if len(path) < 160:
            path = f"{path}>{type(item).__name__}"
        pending += [(link, path) for link in links]
    return found


def test_what_two_consumers_share(tmp_path):
    path = homes(tmp_path / "h.h5", count=20)
    prepared = Microsimulation.prepare_baseline(dataset=path)
    one, two = (build(Microsimulation, path, "growth", prepared).baseline for _ in range(2))
    for each in (one, two):
        each.calculate("household_net_income", 2026)
    left, right = reach(one), reach(two)
    kinds = {}
    for key in left.keys() & right.keys():
        item, where = left[key]
        if isinstance(item, (types.FunctionType, types.CellType)):
            continue
        if isinstance(item, (tuple, frozenset)) and not item:
            continue
        kinds.setdefault(type(item).__name__, []).append(where[-110:])
    text = "\n".join(f"E SHARED {kind} {len(places)} {places[0]}" for kind, places in sorted(kinds.items()))
    assert False, f"\nE REACHED {len(left)}\n{text}"
