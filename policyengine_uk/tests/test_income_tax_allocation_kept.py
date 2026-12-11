"""The allocation of allowances (utils.income_tax_allocation) works out its
inputs and the least-tax share once for a population and period: the savings
and dividend deductions take one part of the share each, and the Marriage
Allowance rate test reads the same inputs. A kept value is used again only
while nothing it was worked out from can have changed (see ``KEPT``)."""

import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.utils import income_tax_allocation as allocation
from policyengine_uk.utils.aggregate_impact.guard import discard_formula_results

YEAR = 2026
OUTPUTS = [
    "received_allowances_savings_income",
    "received_allowances_dividend_income",
    "meets_marriage_allowance_income_conditions",
    "income_tax",
]
# A rise in the personal allowance, dated to the year.
REFORM = {
    "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
        "2026-01-01.2026-12-31": 14_000
    }
}


class Counted:
    """A simulation reduced to policyengine-core's counts."""

    def __init__(self, parent=None):
        self._input_epoch = 0
        self._inputs_set = 0
        self.parent_branch = parent


class People:
    """A population reduced to what ``_once`` reads: the arrays the
    simulation holds and its simulation."""

    def __init__(self, simulation, arrays):
        self.simulation = simulation
        self.arrays = arrays

    def __call__(self, variable, period):
        return self.arrays[variable]


def test_a_kept_value_is_used_only_while_what_it_read_stands():
    parent = Counted()
    simulation = Counted(parent)
    arrays = {variable: np.zeros(2) for variable in allocation.WATCHED}
    people = People(simulation, arrays)
    runs = []
    income_tax = object()

    def once(parameters=income_tax, period=YEAR):
        def calculate():
            runs.append(period)
            return len(runs)

        return allocation._once(people, "share", period, parameters, calculate)

    assert once() == 1
    assert once() == 1  # kept
    simulation._inputs_set += 1  # an input stored
    assert once() == 2
    assert once() == 2
    simulation._input_epoch += 1  # values dropped
    assert once() == 3
    parent._inputs_set += 1  # an input stored in the branch it was made from
    assert once() == 4
    arrays["net_income"] = np.zeros(2)  # worked out again, as a new array
    assert once() == 5
    assert once(parameters=object()) == 6  # the parameters changed
    assert once(period=YEAR + 1) == 7
    assert once() == 8  # the latest period only
    assert once() == 8
    del simulation._input_epoch  # a core that keeps no counts
    assert once() == 9
    assert once() == 10


def situation(savings):
    return {
        "people": {
            "you": {
                "age": {YEAR: 45},
                "employment_income": {YEAR: 4_000.0},
                "savings_interest_income": {YEAR: savings},
                "dividend_income": {YEAR: 11_000.0},
            },
            "partner": {"age": {YEAR: 44}, "employment_income": {YEAR: 30_000.0}},
        },
        "benunits": {
            "benunit": {"members": ["you", "partner"], "is_married": {YEAR: True}}
        },
        "households": {"household": {"members": ["you", "partner"]}},
    }


def outputs(simulation):
    return {
        variable: np.asarray(simulation.calculate(variable, YEAR)).tolist()
        for variable in OUTPUTS
    }


def test_the_share_follows_each_change_to_what_it_reads():
    simulation = Simulation(situation=situation(6_000.0))
    before = outputs(simulation)

    # An input stored: savings beyond the starting rate band and the
    # personal savings allowance, so the tax changes.
    simulation.set_input("savings_interest_income", YEAR, [20_000.0, 0.0])
    changed = outputs(simulation)
    assert changed == outputs(Simulation(situation=situation(20_000.0)))
    assert changed != before

    # A reform applied to the built simulation, which clears its cache.
    simulation.apply_reform(REFORM)
    reformed = outputs(simulation)
    assert reformed == outputs(Simulation(situation=situation(20_000.0), reform=REFORM))
    assert reformed != changed

    # The aggregate impact guard's reset, then the year again.
    assert discard_formula_results(simulation)
    assert outputs(simulation) == reformed


def test_the_share_and_its_inputs_are_worked_out_once(monkeypatch):
    searches, inputs = [], []
    least_tax_deductions = allocation.least_tax_deductions
    worked_out = allocation._inputs

    def counted_search(*args, **kwargs):
        searches.append(1)
        return least_tax_deductions(*args, **kwargs)

    def counted_inputs(person, period, income_tax):
        if person.simulation.branch_name == "default":
            inputs.append(1)
        return worked_out(person, period, income_tax)

    monkeypatch.setattr(allocation, "least_tax_deductions", counted_search)
    monkeypatch.setattr(allocation, "_inputs", counted_inputs)
    # One person, so no election and no branch: every search is the
    # simulation's own.
    alone = situation(6_000.0)
    alone["people"].pop("partner")
    for group in ("benunits", "households"):
        for unit in alone[group].values():
            unit["members"] = ["you"]
    alone["benunits"]["benunit"].pop("is_married")
    simulation = Simulation(situation=alone)
    for variable in OUTPUTS[:3]:
        simulation.calculate(variable, YEAR)
    assert len(searches) == 1
    assert len(inputs) == 1
    people = simulation.populations["person"]
    kept = people.__dict__[allocation.KEPT]
    assert set(kept) == {"inputs", "share"}
    # What the default simulation reads is what a population call returns:
    # the array the simulation holds.
    assert people("net_income", YEAR) is simulation.get_array("net_income", YEAR)
