"""Throwaway check, not for merging."""

import gc
import types

import numpy as np
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.model_api import YEAR, Person, Scenario, Variable, max_
from policyengine_uk.tests.test_prepared_baseline import local_data
from policyengine_uk.tests.test_zz_use import build, homes, reach

ALLOWANCE = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
WAGES = "employment_income_before_lsr"


class WithBasicRateTax(Microsimulation):
    """Adds a measure of its own, whose formula reads the allowance that it saved."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        allowance = self.allowance = self.tax_benefit_system.parameters.get_child(ALLOWANCE)

        class basic_rate_tax(Variable):
            value_type = float
            entity = Person
            definition_period = YEAR
            label = "basic rate tax on wages"

            def formula(person, period, parameters):
                return 0.2 * max_(person("employment_income", period) - allowance(period.start), 0)

        self.tax_benefit_system.add_variable(basic_rate_tax)


class WithARaise(Microsimulation):
    """Keeps a branch in which everybody earns £50,000."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.get_branch("raise").set_input(WAGES, 2026, np.full(self.person.count, 50_000.0))


def refused_or(cls, path, look):
    found = []
    for token in (False, True):
        try:
            prepared = cls.prepare_baseline(dataset=path) if token else None
        except ValueError as error:
            found.append(f"REFUSED {error}"[:260])
            continue
        world = cls(dataset=path, scenario=Scenario(parameter_changes={ALLOWANCE: 11_000}),
                    prepared_baseline=prepared).baseline
        found.append(look(world))
    return found


def test_formula(tmp_path):
    path = local_data(tmp_path / "a.h5", families=[(30_000, False)])

    def look(world):
        world.allowance.update(period="year:2026:1", value=10_000)
        world.tax_benefit_system.reset_parameter_caches()
        world.drop_computed_arrays()
        return [float(np.asarray(world.calculate(name, 2026))[0]) for name in ("basic_rate_tax", "income_tax")]

    assert False, f"\nE FORMULA {refused_or(WithBasicRateTax, path, look)}"


def test_branch(tmp_path):
    path = local_data(tmp_path / "a.h5", families=[(30_000, False)])

    def look(world):
        return [float(np.asarray(w.calculate("income_tax", 2026))[0]) for w in (world, world.get_branch("raise"))]

    assert False, f"\nE BRANCH {refused_or(WithARaise, path, look)}"


def test_shared_dicts(tmp_path):
    path = homes(tmp_path / "h.h5", count=20)
    prepared = Microsimulation.prepare_baseline(dataset=path)
    one, two = (build(Microsimulation, path, "growth", prepared).baseline for _ in range(2))
    left, right = reach(one), reach(two)
    shared = left.keys() & right.keys()
    functions = {id(v[0].__dict__) for v in left.values() if isinstance(v[0], types.FunctionType)}
    kinds = {}
    for key in shared:
        item = left[key][0]
        if isinstance(item, (dict, list, np.ndarray)) and key not in functions:
            owners = sorted({type(o).__name__ for o in gc.get_referrers(item) if id(o) in left})
            kinds.setdefault((type(item).__name__, *owners[:3]), []).append(str(item)[:70].replace("\n", " "))
    text = "\n".join(f"E SHARED {k} {len(v)} {v[0]}" for k, v in sorted(kinds.items()))
    assert False, f"\nE FUNCTIONS' OWN DICTS {len(functions & shared)}\n{text}"
