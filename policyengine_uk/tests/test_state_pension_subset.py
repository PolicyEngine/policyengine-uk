"""Synthetic household regressions for State Pension split cache decisions."""

from copy import copy
from types import SimpleNamespace

import numpy as np
import pytest
from hypothesis import given, strategies as st
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.state_pension import _record_split_decision


YEAR = 2024


def situation():
    return {
        "people": {
            "a": {
                "age": {YEAR: 70},
                "state_pension_type": {YEAR: "BASIC"},
                "state_pension_reported": {YEAR: 5_200},
                "state_pension_flat_share": {YEAR: 0},
                "state_pension_addon_weekly_base": {YEAR: 100},
                "property_rental_income": {YEAR: 800},
                "property_income": {YEAR: 800},
                "property_finance_costs": {YEAR: 200},
            },
            "b": {"age": {YEAR: 50}, "employment_income": {YEAR: 30_000}},
            "c": {"age": {YEAR: 40}, "employment_income": {YEAR: 20_000}},
        },
        "benunits": {
            "bu": {"members": ["a", "b"], "is_married": {YEAR: True}},
            "bu2": {"members": ["c"]},
        },
        "households": {"hh": {"members": ["a", "b"]}, "hh2": {"members": ["c"]}},
    }


def test_property_allowance_after_reset():
    sim = Simulation(situation=situation())
    first = sim.calculate("household_net_income", YEAR).copy()
    sim.reset_calculations()
    again = sim.calculate("household_net_income", YEAR)
    fresh = Simulation(situation=situation()).calculate("household_net_income", YEAR)
    np.testing.assert_array_equal(again, first)
    np.testing.assert_array_equal(again, fresh)


def test_property_allowance_after_component_deletion():
    sim = Simulation(situation=situation())
    first = sim.calculate("household_net_income", YEAR).copy()
    sim.delete_arrays("additional_state_pension", YEAR)
    np.testing.assert_array_equal(sim.calculate("household_net_income", YEAR), first)


def test_property_allowance_with_labour_supply_responses():
    reform = {
        "gov.simulation.labour_supply_responses.income_elasticity": {
            "2024-01-01.2100-12-31": -0.05
        },
        "gov.simulation.labour_supply_responses.substitution_elasticity": {
            "2024-01-01.2100-12-31": 0.25
        },
        "gov.hmrc.income_tax.rates.uk[0].rate": {"2024-01-01.2100-12-31": 0.21},
    }
    sim = Simulation(situation=situation(), reform=reform)
    together = sim.calculate("household_net_income", YEAR)
    assert sim.calculate("employment_income_behavioral_response", YEAR).any()
    home = situation()
    del home["people"]["c"], home["benunits"]["bu2"], home["households"]["hh2"]
    alone = Simulation(situation=home, reform=reform)
    np.testing.assert_allclose(
        together[:1], alone.calculate("household_net_income", YEAR), atol=0.01, rtol=0
    )


@pytest.mark.parametrize("keep", [[True, False, False], [False, False, True]])
def test_subset_matches_whole_and_keeps_its_own_guard(keep):
    sim = Simulation(situation=situation())
    sim.calculate("basic_state_pension", YEAR)
    parent_record = sim._state_pension_split_decisions.copy()
    sibling = sim.get_branch("sibling")

    with household_subset(sim, "sample", np.array(keep)) as subset:
        assert subset.person is not None
        branch = subset.simulation
        name = "additional_state_pension"
        # Neither simulation has calculated this component yet.
        actual = branch.calculate(name, YEAR)
        whole = sim.calculate(name, YEAR)
        assert whole[0] > 0
        np.testing.assert_array_equal(actual, subset.take(whole))

        # A raw override conflicts with this subset's own decision, even
        # when none of its people qualified for the supplied split.
        branch.get_holder("basic_state_pension").put_in_cache(
            np.zeros_like(actual), period(YEAR), branch.branch_name
        )
        with pytest.raises(RuntimeError, match="split cache-reset contract"):
            branch.calculate("new_state_pension", YEAR)

    for other in (sim, sibling):
        assert other._state_pension_split_decisions == parent_record
        np.testing.assert_array_equal(other.calculate(name, YEAR), whole)


@given(st.lists(st.integers() | st.text(), min_size=3, max_size=3, unique=True))
def test_decisions_follow_ordered_ids_and_period(ids):
    people = SimpleNamespace(ids=ids[:2])
    sim = SimpleNamespace(branch_name="default", populations={"person": people})
    used = (2, np.packbits([True, False]).tobytes())
    _record_split_decision(sim, YEAR, used)
    _record_split_decision(sim, YEAR + 1, "no eligible rows")
    for selection in (ids[1::-1], ids[1:]):
        people.ids[:] = selection
        _record_split_decision(sim, YEAR, "no eligible rows")
    people.ids = np.array(ids[:2], dtype=object)
    with pytest.raises(RuntimeError, match="split cache-reset contract"):
        _record_split_decision(sim, YEAR, "no eligible rows")


@pytest.mark.parametrize(
    "ids",
    [
        np.array([2**63, 2**63 + 1], dtype=np.uint64),
        np.array(["a", "b"], dtype=str),
    ],
)
def test_decisions_snapshot_numpy_ids_across_clones(ids):
    people = SimpleNamespace(ids=ids)
    sim = SimpleNamespace(branch_name="default", populations={"person": people})
    original = ids.tolist()
    _record_split_decision(sim, YEAR, "no eligible rows")
    sibling = copy(sim)
    _record_split_decision(sibling, YEAR + 1, "no eligible rows")
    # Recording a second period on a clone must leave the parent untouched.
    _record_split_decision(sim, YEAR + 1, "component")
    with pytest.raises(RuntimeError, match="split cache-reset contract"):
        _record_split_decision(sibling, YEAR + 1, "component")
    people.ids[:] = ids[::-1].copy()
    _record_split_decision(sim, YEAR, "component")
    people.ids = original
    with pytest.raises(RuntimeError, match="split cache-reset contract"):
        _record_split_decision(sim, YEAR, "component")
