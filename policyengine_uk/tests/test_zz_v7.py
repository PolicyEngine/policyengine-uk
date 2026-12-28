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

ATOMS = (type(None), str, int, float, complex, bytes, np.generic, np.dtype, types.ModuleType, types.CodeType,
         types.BuiltinFunctionType, types.MemberDescriptorType, types.GetSetDescriptorType, types.WrapperDescriptorType)


def pairs_of(a, b, path):
    """The parts of two like objects, side by side."""
    if isinstance(a, dict):
        if all(isinstance(key, ATOMS) for key in (*a, *b)):
            for key in a.keys() & b.keys():
                yield a[key], b[key], f"{path}[{str(key)[:40]}]"
            return
        for i, (one, two) in enumerate(zip(list(a.items()), list(b.items()))):
            name = str(one[0])[:40]
            yield one[0], two[0], f"{path}<key {name}>"
            yield one[1], two[1], f"{path}[{name}]"
    elif isinstance(a, (list, tuple, collections.deque)):
        for i, (one, two) in enumerate(zip(list(a), list(b))):
            yield one, two, f"{path}[{i}]"
    if isinstance(a, types.FunctionType):
        for name in ("__closure__", "__defaults__", "__kwdefaults__", "__dict__"):
            yield getattr(a, name), getattr(b, name), f"{path}.{name}"
        return
    if isinstance(a, types.CellType):
        yield a.cell_contents, b.cell_contents, f"{path}.cell"
        return
    if isinstance(a, types.MethodType):
        yield a.__func__, b.__func__, f"{path}.func"
        yield a.__self__, b.__self__, f"{path}.self"
        return
    if isinstance(a, weakref.ref):
        yield a(), b(), f"{path}()"
        return
    if hasattr(a, "__dict__") and not isinstance(a, type):
        yield vars(a), vars(b), path + "."
    for descriptor in helper._slots(type(a)):
        try:
            one = descriptor.__get__(a)
        except AttributeError:
            one = "missing"
        try:
            two = descriptor.__get__(b)
        except AttributeError:
            two = "missing"
        if descriptor.__name__ != "__weakref__":
            yield one, two, f"{path}.{descriptor.__name__}"


def unlike(first, second):
    """Where two object graphs differ: in type, value, order, size or in what is one object."""
    said, there, back, keep = [], {}, {}, []
    pending, count = [(first, second, "")], 0
    while pending:
        a, b, path = pending.pop()
        count += 1
        if type(a) is not type(b) and type(a).__qualname__ != type(b).__qualname__:
            said.append(f"type {path}: {type(a).__name__} {type(b).__name__}")
            continue
        if isinstance(a, ATOMS):
            if a is not b and not (a == b or a != a and b != b):
                said.append(f"value {path}: {str(a)[:40]} {str(b)[:40]}")
            continue
        if isinstance(a, type):
            if a.__qualname__ != b.__qualname__:
                said.append(f"class {path}")
            continue
        mutable = not isinstance(a, (tuple, frozenset, types.FunctionType, types.CellType))
        if id(a) in there:
            if mutable and there[id(a)] != id(b):
                said.append(f"one object, now two {path}: {type(a).__name__}")
            continue
        if mutable and id(b) in back:
            said.append(f"two objects, now one {path}: {type(a).__name__}")
        there[id(a)], back[id(b)] = id(b), id(a)
        keep.append((a, b))
        if isinstance(a, np.ndarray):
            if a.dtype != b.dtype or a.shape != b.shape:
                said.append(f"array {path}")
            elif a.dtype.hasobject:
                pending.append((a.ravel().tolist(), b.ravel().tolist(), path + "~"))
            elif a.tobytes() != b.tobytes() or a.flags.writeable != b.flags.writeable:
                said.append(f"array {path} {a.flags.writeable} {b.flags.writeable}")
            continue
        if isinstance(a, (pd.DataFrame, pd.Series, pd.Index)):
            if not a.equals(b) or str(a.attrs if hasattr(a, "attrs") else "") != str(b.attrs if hasattr(b, "attrs") else ""):
                said.append(f"table {path}")
            continue
        if isinstance(a, types.FunctionType) and a.__code__ != b.__code__:
            said.append(f"code {path}")
        if isinstance(a, (dict, list, tuple, set, frozenset, collections.deque)) and len(a) != len(b):
            said.append(f"size {path}: {len(a)} {len(b)} {sorted(map(str, set(a) ^ set(b)))[:6] if isinstance(a, (dict, set)) else ''}")
            if not isinstance(a, dict):
                continue
        if isinstance(a, (set, frozenset)):
            if all(isinstance(x, ATOMS + (tuple,)) for x in a) and a != b:
                said.append(f"set {path}")
            continue
        pending += pairs_of(a, b, path[-150:])
    return said, count


CHANGE = {"gov.hmrc.income_tax.rates.uk[0].rate": 0.25}


def report(label, first, second):
    said, count = unlike(first, second)
    said = [s for s in said if not ("_store_history" in s or "_sequence_numbers" in s) or not s.startswith("value")]
    kinds = collections.Counter(re.sub(r"\d+", "#", s)[:230] for s in said)
    return [f"E {label}: {count} pairs, {len(said)} differ"] + [f"E    {n} x {s}" for s, n in kinds.most_common(12)]




def wages(sim, year=2026):
    sim.set_input(WAGES, year, np.arange(sim.person.count) * 1_000.0)


def after_reading(sim):
    sim.calculate("household_net_income", 2026)
    wages(sim)


def inner_too(sim):
    wages(sim)
    wages(sim.baseline, 2027)


def set_and_delete(sim):
    sim.set_input("employment_income", 2026, np.full(sim.person.count, 20_000.0))
    sim.delete_arrays("child_benefit")


def other_inputs(sim):
    sim.set_input("capital_gains_before_response", 2026, np.full(sim.person.count, 30_000.0))
    sim.set_input("employee_pension_contributions_reported", 2026, np.full(sim.person.count, 1_000.0))
    sim.set_input("state_pension_reported", 2027, np.full(sim.person.count, 5_000.0))
    sim.set_input("household_weight", 2026, np.full(sim.household.count, 3.0))


def wrap(name, factor):
    def act(sim):
        original = sim.tax_benefit_system.get_variable(name)
        first = next(iter(original.formulas.values()))

        def formula(entity, period, parameters):
            return first(entity, period, parameters) * factor

        sim.tax_benefit_system.update_variable(type(name, (Variable,), {"formula": formula}))

    return act


def wrap_definition(name):
    def act(sim):
        original = sim.tax_benefit_system.get_variable(name)

        def formula(entity, period, parameters):
            return original.get_formula(period)(entity, period, parameters) + 100

        sim.tax_benefit_system.update_variable(type(name, (Variable,), {"formula": formula}))

    return act


CASES = {
    "input": wages, "input after reading": after_reading, "inner too": inner_too, "set and delete": set_and_delete,
    "other inputs": other_inputs, "wrapped formula": wrap("personal_allowance", 1.1), "wrapped definition": wrap_definition("personal_allowance"),
}
READ = ("household_net_income", "income_tax", "ni_class_1_employee", "universal_credit", "capital_gains_tax", "pension_credit")


class Keeper(Microsimulation):
    act = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        type(self).act(self)


@pytest.mark.parametrize("name", CASES)
@briefly
def test_case(tmp_path, name):
    warnings.simplefilter("ignore")
    cls = type("Kept", (Keeper,), {"act": staticmethod(CASES[name])})
    path = homes(tmp_path / "h.h5", 30)

    def build(token):
        return cls(dataset=path, scenario=Scenario(parameter_changes={"gov.hmrc.income_tax.rates.uk[0].rate": 0.25}), prepared_baseline=token).baseline

    token = cls.prepare_baseline(dataset=path)
    lower(build(token), 1_000)
    fresh, reused = build(None), build(token)
    lines = report("before use", fresh, reused)
    for turn in range(2):
        for one, two in ((fresh, reused), (fresh.baseline, reused.baseline)):
            for year in (2025, 2026, 2027):
                for variable in READ:
                    a, b = one.calculate(variable, year), two.calculate(variable, year)
                    np.testing.assert_array_equal(np.asarray(a), np.asarray(b), strict=True)
                    assert a.sum() == b.sum()
            left, right = stored(one), stored(two)
            assert left.keys() == right.keys()
            for key in left:
                np.testing.assert_array_equal(left[key], right[key], strict=True, err_msg=str(key))
        lower(fresh, 10_000)
        lower(reused, 10_000)
    wrong = [line for line in lines[1:] if " x value " in line and "store_history" not in line]
    assert not wrong, "\n".join(wrong)


class ByAttribute(Microsimulation):
    allowance = 9_000

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_parameter_changes({ALLOWANCE: self.allowance})


OUTSIDE = types.SimpleNamespace(rate=[0.1])


class LooksOutside(Microsimulation):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.outside = weakref.ref(OUTSIDE)


@briefly
def test_notes(tmp_path):
    path = homes(tmp_path / "h.h5", 20)
    said = []

    def tax(cls, token):
        return float(cls(dataset=path, scenario=Scenario(parameter_changes={"gov.hmrc.income_tax.rates.uk[0].rate": 0.25}), prepared_baseline=token).baseline.calculate("income_tax", 2026).sum())

    token = ByAttribute.prepare_baseline(dataset=path)
    said.append(("before", tax(ByAttribute, None), tax(ByAttribute, token)))
    ByAttribute.allowance = 11_000
    said.append(("attribute changed", tax(ByAttribute, None), tax(ByAttribute, token)))
    try:
        LooksOutside.prepare_baseline(dataset=path)
        said.append("weak reference to something outside: accepted")
    except ValueError as error:
        said.append(str(error))
    raise AssertionError(f"NOTES {said}")


@briefly
@pytest.mark.parametrize("cls", [Simulation, Microsimulation])
def test_sixty(tmp_path, cls):
    """What the model itself says about these homes, without a prepared baseline."""
    path = homes(tmp_path / "h.h5", 60)
    world = cls(dataset=path)
    for year in (2025, 2026, 2027):
        for variable in READ:
            world.calculate(variable, year)
