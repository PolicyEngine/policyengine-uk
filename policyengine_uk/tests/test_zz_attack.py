"""Throwaway check, not for merging: what a subclass keeps, fresh against reused."""

import collections
import copy
import functools
import logging
import weakref

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Scenario, Variable
from policyengine_uk.tests.test_prepared_baseline import local_data

ALLOWANCE = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
WAGES = "employment_income_before_lsr"


def reform():
    return Scenario(parameter_changes={ALLOWANCE: 11_000})


def own_variable(simulation, body):
    class own_tax(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "own tax"

        def formula(person, period, parameters):
            return body(person, period, parameters)

    simulation.tax_benefit_system.add_variable(own_tax)


def allowance(simulation):
    return simulation.tax_benefit_system.parameters.get_child(ALLOWANCE)


def lower(world):
    allowance(world).update(period="year:2026:1", value=10_000)
    world.tax_benefit_system.reset_parameter_caches()
    world.drop_computed_arrays()


def read(variable):
    return lambda world: np.asarray(world.calculate(variable, 2026)).tolist()


class Same:
    def __init__(self):
        self.rates = [0.2]

    def __deepcopy__(self, memo):
        return self


class Helper:
    __slots__ = ("simulation", "parameter", "extra")

    def __init__(self, simulation):
        self.simulation, self.parameter = simulation, allowance(simulation)
        self.extra = {"nested": ({"p": self.parameter},)}


CASES = {}


def case(function):
    CASES[function.__name__] = function()
    return function


@case
def formula_over_a_parameter():
    def make(s):
        p = allowance(s)
        own_variable(
            s, lambda person, period, _: 0.2 * np.maximum(person(WAGES, period) - p(period.start), 0)
        )

    return make, lower, read("own_tax")


@case
def formula_over_the_simulation():
    def make(s):
        own_variable(s, lambda person, period, _: 0.2 * s.calculate(WAGES, period))

    def poke(w):
        w.set_input(WAGES, 2026, np.full(w.person.count, 50_000.0))

    return make, poke, read("own_tax")


@case
def formula_over_a_kept_list():
    def make(s):
        rates = s.rates = [0.2]
        own_variable(s, lambda person, period, _: rates[0] * person(WAGES, period))

    def poke(w):
        w.rates[0] = 0.4
        w.drop_computed_arrays()

    return make, poke, read("own_tax")


@case
def branch_made_in_the_constructor():
    def make(s):
        s.get_branch("alt").set_input(WAGES, 2026, np.full(s.person.count, 50_000.0))

    return make, lambda w: None, lambda w: read("income_tax")(w.get_branch("alt"))


@case
def attribute_on_a_population():
    def make(s):
        s.person.note = [1]

    return make, lambda w: w.person.note.append(2), lambda w: w.person.note


@case
def attribute_on_a_holder():
    def make(s):
        s.person.get_holder(WAGES).note = [1]

    def note(w):
        return w.person.get_holder(WAGES).note

    return make, lambda w: note(w).append(2), note


@case
def stored_array():
    def make(s):
        s.kept = s.person.get_holder(WAGES).get_array("2026")

    def poke(w):
        w.kept[...] = 50_000
        w.drop_computed_arrays()

    return make, poke, read("income_tax")


@case
def view_of_a_stored_array():
    def make(s):
        s.kept = s.person.get_holder(WAGES).get_array("2026")[:]

    def poke(w):
        w.kept[...] = 50_000
        w.drop_computed_arrays()

    return make, poke, read("income_tax")


@case
def cached_method():
    def make(s):
        s.kept = functools.lru_cache(s.calculate)

    return make, lower, lambda w: np.asarray(w.kept("income_tax", 2026)).tolist()


@case
def cached_function_with_a_list():
    def make(s):
        s.kept = functools.lru_cache(lambda: [1])

    return make, lambda w: w.kept().append(2), lambda w: w.kept()


@case
def logger():
    def make(s):
        s.kept = logging.getLogger("check")

    return make, lambda w: None, lambda w: w.kept.name


@case
def object_that_copies_as_itself():
    def make(s):
        s.kept = Same()

    return make, lambda w: w.kept.rates.append(1), lambda w: w.kept.rates


@case
def class_made_in_the_constructor():
    def make(s):
        class Options:
            rates = [0.2]

        s.kept = Options

    return make, lambda w: w.kept.rates.append(1), lambda w: w.kept.rates


@case
def frame_of_parameters():
    def make(s):
        s.kept = pd.DataFrame({"p": [allowance(s)]})

    return make, lower, lambda w: float(w.kept.p[0]("2026-01-01"))


@case
def frame_of_lists():
    def make(s):
        s.kept = pd.DataFrame({"p": [[1]]})

    return make, lambda w: w.kept.p[0].append(2), lambda w: w.kept.p[0]


@case
def enum_array():
    def make(s):
        s.kept = s.calculate("region", 2026)
        s.raw = s.household.get_holder("region").get_array("2026")

    return make, lambda w: None, lambda w: (
        str(type(w.kept)), str(w.kept), str(type(w.raw)), str(w.raw.decode_to_str()), w.raw.flags.writeable,
        w.kept.flags.writeable,
    )


@case
def weak_keys():
    def make(s):
        s.kept = weakref.WeakKeyDictionary({s.person: 1})

    return make, lambda w: None, lambda w: w.kept.get(w.person)


@case
def containers_of_parameters():
    def make(s):
        p = allowance(s)
        s.kept = (
            {s: 1}, {s}, collections.deque([p]), collections.OrderedDict(p=p),
            collections.defaultdict(list, p=[p]), (p, [p]), np.array([p, None], dtype=object),
        )

    def found(w):
        p, k = allowance(w), w.kept
        return [k[0].get(w), w in k[1], k[2][0] is p, k[3]["p"] is p, k[4]["p"][0] is p, k[5][0] is p,
                k[5][1][0] is p, k[6][0] is p, float(p("2026-01-01"))]

    return make, lower, found


@case
def helper_with_slots():
    def make(s):
        s.kept = Helper(s)

    def found(w):
        h = w.kept
        return [h.simulation is w, h.parameter is allowance(w), h.extra["nested"][0]["p"] is h.parameter,
                np.asarray(h.simulation.calculate("income_tax", 2026)).tolist()]

    return make, lower, found


@case
def notes_on_the_law():
    def make(s):
        s.tax_benefit_system.variables["income_tax"].owner = s
        allowance(s).metadata["owner"] = s
        s.tax_benefit_system.note = {"owner": s}

    def found(w):
        t = w.tax_benefit_system
        return [t.variables["income_tax"].owner is w, allowance(w).metadata["owner"] is w, t.note["owner"] is w]

    return make, lambda w: None, found


@case
def dated_scale():
    def make(s):
        s.kept = s.tax_benefit_system.parameters("2026-01-01").gov.hmrc.income_tax.rates.uk

    return make, lower, lambda w: (type(w.kept).__name__, list(w.kept.rates), list(w.kept.thresholds))


@case
def random_generator():
    def make(s):
        s.kept = np.random.default_rng(1)

    return make, lambda w: w.kept.random(5), lambda w: w.kept.random(2).tolist()


@case
def system_kept_from_the_inner_baseline():
    def make(s):
        s.kept = [s.baseline.tax_benefit_system.parameters.get_child(ALLOWANCE), s.baseline.person, s.dataset]

    def found(w):
        return [w.kept[0] is allowance(w.baseline), w.kept[1] is w.baseline.person, w.kept[2] is w.dataset]

    return make, lambda w: None, found


@pytest.mark.parametrize("name", CASES)
def test_kept(tmp_path, name):
    make, poke, look = CASES[name]

    class Mine(Simulation):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            make(self)

    path = local_data(tmp_path / "a.h5", families=[(30_000, False)])
    try:
        prepared = Mine.prepare_baseline(dataset=path)
    except ValueError as error:
        print("REFUSED", name, str(error)[:200])
        return

    def world(token):
        return Mine(dataset=path, scenario=reform(), prepared_baseline=token).baseline

    def outcome(token, poked):
        w = world(token)
        try:
            if poked:
                poke(w)
            return copy.copy(look(w))
        except Exception as error:
            return f"{type(error).__name__}: {error}"[:150]

    fresh = [outcome(None, True), outcome(None, False)]
    reused = [outcome(prepared, True), outcome(prepared, False)]
    assert str(fresh) == str(reused), f"\nE {name} FRESH {fresh} REUSED {reused}"


def test_what_the_models_formulas_close_over(tmp_path):
    path = local_data(tmp_path / "a.h5", families=[(30_000, False)])
    s = Simulation(dataset=path)
    system, found = s.tax_benefit_system, collections.Counter()
    for name, variable in system.variables.items():
        for start, formula in variable.formulas.items():
            for cell in getattr(formula, "__closure__", None) or ():
                item = cell.cell_contents
                kind = type(item).__name__
                extra = ""
                if isinstance(item, Variable):
                    extra = f" {name} base={variable.baseline_variable is item} own={system.variables[name] is item}"
                elif not callable(item):
                    extra = f" {name} {str(item)[:60]}"
                found[kind + extra] += 1
    frame = s.dataset[2026].person
    index = [type(frame.index).__name__, type(frame.columns.values).__name__, pd.__version__,
             getattr(np.asarray(frame.index), "flags", None) and np.asarray(frame.index).flags.writeable,
             len(s.branches), len(s.baseline.branches)]
    try:
        frame.index.values[0] = 5
        index.append(("index took a write", list(frame.index)[:3]))
    except Exception as error:
        index.append(repr(error))
    try:
        frame.columns.values[0] = "x"
        index.append(("columns took a write", list(frame.columns)[:2]))
    except Exception as error:
        index.append(repr(error))
    assert False, f"\nE CLOSURES {dict(found)}\nE INDEX {index}"


def test_a_replaced_formula(tmp_path, monkeypatch):
    """A formula replaced on the model's class after the preparation: refused, or the same?"""
    import sys

    path = local_data(tmp_path / "a.h5", families=[(30_000, False)])
    prepared = Simulation.prepare_baseline(dataset=path)
    seen = {}

    def tax(token):
        try:
            return read("vat")(Simulation(dataset=path, scenario=reform(), prepared_baseline=token).baseline)
        except ValueError as error:
            return str(error)[:120]

    owners = {type(v) for v in [Simulation(dataset=path).tax_benefit_system.variables["vat"]]}
    owners |= {
        getattr(module, "vat")
        for name, module in list(sys.modules.items())
        if name.endswith("hmrc.vat") and hasattr(module, "vat")
    }
    for owner in owners:
        with monkeypatch.context() as patch:
            for name in [n for n in vars(owner) if n.startswith("formula")]:
                patch.setattr(owner, name, lambda household, period, parameters: 7 + 0 * household("rent", period))
            seen[f"{owner.__module__}"] = (tax(None), tax(prepared))
    assert False, f"\nE REPLACED {seen}"
