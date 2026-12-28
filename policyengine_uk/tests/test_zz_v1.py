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


def scenario():
    return Scenario(parameter_changes={"gov.hmrc.income_tax.rates.uk[0].rate": 0.25})


class levy(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "levy"

    def formula(person, period, parameters):
        return 0.03 * person("employment_income", period) + parameters(period).gov.hmrc.income_tax.allowances.personal_allowance.amount


class child_benefit(Variable):
    def formula(benunit, period, parameters):
        return benunit.nb_persons() * 1_000.0


class Both(Reform):
    def apply(self):
        self.add_variable(levy)
        self.update_variable(child_benefit)
        self.neutralize_variable("council_tax_benefit")


def with_rate(rate):
    class levy(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "levy"

        def formula(person, period, parameters):
            return rate * person("employment_income", period)

    class made(Reform):
        def apply(self):
            self.add_variable(levy)

    return made


def with_table(table):
    class levy(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "levy"

        def formula(person, period, parameters):
            return table[period.start.year] * person("employment_income", period)

    class made(Reform):
        def apply(self):
            self.add_variable(levy)

    return made


def wrap(sim, name, factor):
    original = sim.tax_benefit_system.get_variable(name)
    formula = original.get_formula("2026")

    def scaled(entity, period, parameters):
        return formula(entity, period, parameters) * factor

    changed = type(name, (Variable,), {"formula": scaled})
    sim.tax_benefit_system.update_variable(changed)


def wrap_definition(sim):
    original = sim.tax_benefit_system.get_variable("income_tax")

    class income_tax(Variable):
        def formula(person, period, parameters):
            return original.get_formula(period)(person, period, parameters) + 100

    sim.tax_benefit_system.update_variable(income_tax)


def wrap_adds(sim):
    original = sim.tax_benefit_system.get_variable("household_benefits")

    class household_benefits(Variable):
        adds = None
        subtracts = None

        def formula(household, period, parameters):
            return add(household, period, original.adds) if isinstance(original.adds, list) else original.adds

    sim.tax_benefit_system.update_variable(household_benefits)


def log(sim):
    sim.log = logging.getLogger("my.model")
    sim.log.setLevel(logging.INFO)


def raised(sim):
    sim.raised = sim.clone()
    sim.raised.set_input(WAGES, 2026, np.full(sim.person.count, 50_000.0))


def temporary_branch(sim):
    branch = sim.get_branch("x")
    branch.set_input(WAGES, 2026, np.full(sim.person.count, 50_000.0))
    sim.kept = np.asarray(branch.calculate("income_tax", 2026)).copy()
    del sim.branches["x"]


class Helper:
    def __init__(self, sim):
        self.sim = sim
        self.results = {}

    def tax(self, year):
        return self.sim.calculate("income_tax", year)


def assorted(sim):
    sim.assorted = [
        re.compile("a+"), collections.defaultdict(list), collections.Counter("aab"), collections.OrderedDict(a=[1]),
        collections.deque([1]), types.SimpleNamespace(a=[1]), pd.Timestamp("2026-01-01"), pd.Series([1.0], index=pd.period_range("2026", periods=1)),
        np.random.default_rng(1), np.random.RandomState(1), functools.partial(print, 1),
        collections.namedtuple("P", "a b")([1], sim.tax_benefit_system.parameters), {"a", "b"}, slice(1, 2), range(3),
    ]


def edit_definitions(sim):
    system = sim.tax_benefit_system
    system.variables["household_net_income"].adds = ["household_market_income", "household_benefits"]
    system.variables["income_tax"].metadata_note = {"seen": [1]}
    system.variables["child_benefit"].default_value = 3
    system.parameters.get_child(ALLOWANCE).metadata["mine"] = ["x"]
    lower(sim, 11_000)


INCOME = "household_net_income"
none = lambda w: 0.0
# name: (what the constructor does after building, what is read from the baseline)
CASES = {
    "weighted series": (lambda s: setattr(s, "income", s.calculate(INCOME, 2026)), lambda w: [type(w.income).__name__, w.income.sum(), w.income.mean(), w.income.gini()] if hasattr(w.income, "gini") else w.income.sum()),
    "weighted table": (lambda s: setattr(s, "table", s.calculate_dataframe(["income_tax", "age"], 2026)), lambda w: [type(w.table).__name__, w.table["income_tax"].sum(), np.asarray(w.table.sum())]),
    "plain table": (lambda s: setattr(s, "table", pd.DataFrame({"a": np.asarray(s.calculate("income_tax", 2026))})), lambda w: w.table.a.sum()),
    "decile groups": (lambda s: setattr(s, "g", pd.Series(np.asarray(s.calculate(INCOME, 2026))).groupby(np.arange(s.household.count) % 3)), lambda w: np.asarray(w.g.sum())),
    "logger": (log, lambda w: w.log.name),
    "reform dict": (lambda s: s.apply_reform({ALLOWANCE: {"2025-01-01.2030-12-31": 10_000}}), none),
    "reform class": (lambda s: s.apply_reform(Both), lambda w: np.asarray(w.calculate("levy", 2026))),
    "reform with a number": (lambda s: s.apply_reform(with_rate(0.02)), lambda w: np.asarray(w.calculate("levy", 2026))),
    "reform with a dict": (lambda s: s.apply_reform(with_table({2026: 0.02, 2027: 0.03})), lambda w: np.asarray(w.calculate("levy", 2026))),
    "wrapped formula": (lambda s: wrap(s, "income_tax", 1.1), none),
    "wrapped definition": (wrap_definition, none),
    "wrapped adds": (wrap_adds, none),
    "marriage reform": (lambda s: s.apply_parameter_changes({"gov.contrib.conservatives.cb_hitc_household": True}), none),
    "parameter changes": (lambda s: s.apply_parameter_changes({ALLOWANCE: 9_000}), none),
    "raised clone": (raised, lambda w: np.asarray(w.raised.calculate("income_tax", 2026))),
    "temporary branch": (temporary_branch, lambda w: w.kept),
    "helper": (lambda s: setattr(s, "helper", Helper(s)), lambda w: np.asarray(w.helper.tax(2026))),
    "helper with a proxy": (lambda s: setattr(s, "helper", Helper(weakref.proxy(s))), lambda w: np.asarray(w.helper.tax(2026))),
    "assorted": (assorted, lambda w: [w.assorted[8].random(), w.assorted[11].b is w.tax_benefit_system.parameters, sorted(w.assorted[12])]),
    "edited definitions": (edit_definitions, lambda w: [w.tax_benefit_system.variables["child_benefit"].default_value]),
    "year table": (lambda s: setattr(s, "table", s.dataset[2026].person), lambda w: w.table is w.dataset[2026].person),
    "kept scenario": (lambda s: setattr(s, "policy", Scenario.from_reform({ALLOWANCE: 9_000})), none),
    "kept reform scenario": (lambda s: setattr(s, "policy", Scenario.from_reform(Both)), none),
    "kept modifier": (lambda s: setattr(s, "policy", Scenario(simulation_modifier=lower)), none),
    "input": (lambda s: s.set_input(WAGES, 2026, np.arange(s.person.count) * 1_000.0), none),
    "calculated": (lambda s: s.calculate(INCOME, 2027), none),
    "rates on a date": (lambda s: setattr(s, "rates", s.tax_benefit_system.parameters("2026-01-01").gov.hmrc.income_tax.rates.uk), lambda w: w.rates.calc(np.array([60_000.0]))),
    "derived": (lambda s: s.derivative("income_tax", WAGES, 2026) if hasattr(s, "derivative") else None, none),
    "neutralized": (lambda s: s.tax_benefit_system.neutralize_variable("child_benefit"), none),
    "own simulation": (lambda s: setattr(s, "example", Simulation(situation={"people": {"a": {"age": {"2026": 40}, "employment_income": {"2026": 30_000}}}})), lambda w: np.asarray(w.example.calculate("income_tax", 2026))),
}


class Keeper(Microsimulation):
    act = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        type(self).act(self)


def readings(world, read):
    out = [read(world)]
    for year in (2026, 2027):
        for variable in (INCOME, "income_tax", "universal_credit", "child_benefit", "household_benefits"):
            result = world.calculate(variable, year)
            out += [np.asarray(result), float(result.sum())]
    return out


def differ(one, two):
    if isinstance(one, (list, tuple)):
        return len(one) != len(two) or any(differ(a, b) for a, b in zip(one, two))
    if isinstance(one, np.ndarray):
        return one.dtype != two.dtype or not np.array_equal(one, two)
    return one != two


@pytest.mark.parametrize("name", CASES)
def test_case(tmp_path, name):
    warnings.simplefilter("ignore")
    act, read = CASES[name]
    cls = type("Kept", (Keeper,), {"act": staticmethod(act)})
    path = homes(tmp_path / "h.h5", 25)

    def baseline(token):
        return cls(dataset=path, scenario=scenario(), prepared_baseline=token).baseline

    try:
        fresh = baseline(None)
        want = readings(fresh, read)
        lower(fresh)
        want += readings(fresh, read)
    except Exception as error:
        raise AssertionError(f"CASE {name}: ordinary use fails: {error!r}"[:300]) from None
    try:
        token = cls.prepare_baseline(dataset=path)
    except Exception as error:
        raise AssertionError(f"CASE {name}: refused: {type(error).__name__} {error}"[:300]) from None
    for turn in range(2):
        try:
            world = baseline(token)
            got = readings(world, read)
            lower(world)
            got += readings(world, read)
        except Exception as error:
            raise AssertionError(f"CASE {name}: use fails: {error!r}"[:300]) from None
        wrong = [i for i, (a, b) in enumerate(zip(want, got, strict=True)) if differ(a, b)]
        if wrong:
            i = wrong[0]
            raise AssertionError(f"CASE {name}: DIFFERENT turn {turn} at {wrong}: {str(want[i])[:90]} | {str(got[i])[:90]}")
