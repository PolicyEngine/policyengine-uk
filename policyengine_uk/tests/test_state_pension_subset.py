"""Synthetic household regressions for State Pension split cache decisions."""

from copy import copy
from types import SimpleNamespace

import numpy as np
import pytest
from hypothesis import given, strategies as st
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.utils.household_subset import WHOLE_POPULATION, household_subset
from policyengine_uk.utils.state_pension import _record_split_decision


YEAR = 2024


def situation():
    return {
        "people": {
            "a": {
                "age": {YEAR: 70},
                "state_pension_type": {YEAR: "BASIC"},
                "state_pension_reported": {YEAR: 5_200},
                "state_pension_split_type": {YEAR: "BASIC"},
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


@pytest.mark.parametrize("copies", [1, 3])
def test_a_dropped_subset_keeps_no_split_decision(copies):
    # Each decision holds the subset's identifiers and positions, which would
    # stay in memory until the calculation that made the subset ends.
    sim = Simulation(situation=situation())
    in_the_couple = np.array([True, True, False])
    with household_subset(sim, "test", in_the_couple, copies) as subset:
        branch = subset.simulation
        branch.calculate("basic_state_pension", YEAR)
        assert branch._state_pension_split_decisions
    assert "_state_pension_split_decisions" not in vars(branch)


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


def test_warm_subset_rejects_conflict_with_inherited_decision():
    sim = Simulation(situation=situation())
    sim.calculate("basic_state_pension", YEAR)
    sim.get_holder("new_state_pension").put_in_cache(
        np.zeros(3, np.float32), period(YEAR), "default"
    )
    with household_subset(sim, "s", np.array([True, False, False])) as subset:
        assert subset.person is not None
        branch = subset.simulation
        with pytest.raises(RuntimeError, match="split cache-reset contract"):
            branch.calculate("additional_state_pension", YEAR)
    with pytest.raises(RuntimeError, match="split cache-reset contract"):
        sim.calculate("additional_state_pension", YEAR)


@pytest.mark.parametrize(
    "keep, expected",
    [
        pytest.param([True, False, False], [5_200, 0], id="eligible"),
        pytest.param([False, False, True], [0], id="ineligible"),
    ],
)
def test_warm_subset_preserves_pension_components(keep, expected):
    sim = Simulation(situation=situation())
    basic = sim.calculate("basic_state_pension", YEAR)
    with household_subset(sim, "s", np.array(keep)) as subset:
        assert subset.person is not None
        branch = subset.simulation
        np.testing.assert_array_equal(
            branch.calculate("basic_state_pension", YEAR), subset.take(basic)
        )
        np.testing.assert_array_equal(
            branch.calculate("additional_state_pension", YEAR), expected
        )


def test_nested_route_checks_snapshot_of_inherited_decisions():
    def restrict(source, name, kept):
        branch = copy(source)
        branch.branch_name = name
        branch.parent_branch = source
        positions = np.array(kept)
        ids = source.populations["person"].ids[positions]
        branch.populations = {"person": SimpleNamespace(ids=ids)}
        setattr(branch, WHOLE_POPULATION, (source, {"person": positions}))
        return branch

    parent = SimpleNamespace(
        branch_name="default",
        populations={"person": SimpleNamespace(ids=np.array(["a", "b", "c", "d"]))},
    )
    _record_split_decision(parent, YEAR, (4, np.packbits([0, 1, 0, 0]).tobytes()))
    _record_split_decision(parent, YEAR + 1, "reform")
    subset = restrict(parent, "subset", [1, 2, 3])
    nested = restrict(subset, "nested", [0, 1])
    route = copy(nested)
    route.branch_name = "route"
    route.parent_branch = nested

    # The parent refreshes its own records after the route inherited the old ones.
    del parent._state_pension_split_decisions
    _record_split_decision(parent, YEAR, "component")
    _record_split_decision(parent, YEAR + 2, "component")
    _record_split_decision(route, YEAR, (2, np.packbits([1, 0]).tobytes()))
    _record_split_decision(route, YEAR + 1, "reform")
    _record_split_decision(route, YEAR + 2, "no eligible rows")
    for year in (YEAR, YEAR + 1, YEAR + 2):
        with pytest.raises(RuntimeError, match="split cache-reset contract"):
            _record_split_decision(route, year, "component")
    del route._state_pension_split_decisions
    _record_split_decision(route, YEAR, "component")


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
        np.array([np.nan, 1.0]),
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


def test_decisions_keep_exact_ids_across_numeric_dtypes():
    original = [2**63, 2**63 + 1]
    people = SimpleNamespace(ids=np.array(original, dtype=np.uint64))
    sim = SimpleNamespace(branch_name="default", populations={"person": people})
    _record_split_decision(sim, YEAR, "no eligible rows")
    people.ids = np.array(original, dtype=np.float64)
    _record_split_decision(sim, YEAR, "component")
    people.ids = original
    with pytest.raises(RuntimeError, match="split cache-reset contract"):
        _record_split_decision(sim, period(YEAR), "component")


@given(st.lists(st.tuples(st.booleans(), st.booleans()), min_size=9, max_size=65))
def test_inherited_split_uses_only_kept_bits_across_bytes(rows):
    def decision(mask):
        if not mask.any():
            return "no eligible rows"
        return mask.size, np.packbits(mask).tobytes()

    ids = np.arange(len(rows))
    uses, keep = np.array(rows).T
    keep[0] = keep[-1] = True
    parent = SimpleNamespace(
        branch_name="default", populations={"person": SimpleNamespace(ids=ids)}
    )
    _record_split_decision(parent, YEAR, decision(uses))
    subset = copy(parent)
    subset.branch_name = "subset"
    subset.parent_branch = parent
    subset.populations = {"person": SimpleNamespace(ids=ids[keep])}
    setattr(subset, WHOLE_POPULATION, (parent, {"person": np.flatnonzero(keep)}))
    expected = uses[keep]
    wrong = expected.copy()
    wrong[-1] = ~wrong[-1]
    # Check the inherited record before the subset records any decision of its own.
    with pytest.raises(RuntimeError, match="split cache-reset contract"):
        _record_split_decision(subset, YEAR, decision(wrong))
    _record_split_decision(subset, YEAR, decision(expected))
