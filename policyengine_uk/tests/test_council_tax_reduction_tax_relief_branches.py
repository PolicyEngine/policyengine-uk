"""Pensioner CTR tax allocation retains baseline income-tested entitlement.

England SI2012/2885 Sch1para17(13), Wales WSI2013/3029 Sch1para11(13),
Scotland SSI2012/319reg31(12): deduct tax payable on counted income. Earnings
retain the documented Pension Credit top-slice convention. Disregarded income
must not create a new PTA, PA or Marriage Allowance in the remaining tax.
"""

import copy
import gc

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2027
VARIABLE = "council_tax_reduction_income_tax_on_other_counted_income"
TAX = "income_tax_before_winter_fuel_payment_charge"
BRANCH = "council_tax_reduction_other_counted_income"
PTA_SWITCH = "gov.hmrc.income_tax.reliefs.pension_tax_allowance.in_effect"


def situation(cases=None, years=(YEAR,)):
    cases = cases or [{"state_pension": 13_036, "savings_interest_income": 600}]
    result = {"people": {}, "benunits": {}, "households": {}}
    for index, supplied in enumerate(cases):
        inputs = dict(supplied)
        region = inputs.pop("region", "NORTH_WEST")
        name = f"person{index + 1}"
        result["people"][name] = {
            "age": {year: 70 for year in years},
            **{
                variable: {year: value for year in years}
                for variable, value in inputs.items()
            },
        }
        result["benunits"][f"benunit{index + 1}"] = {"members": [name]}
        result["households"][f"household{index + 1}"] = {
            "members": [name],
            "region": {year: region for year in years},
            "council_tax": {year: 2_000 for year in years},
        }
    return result


def values(simulation, variable=VARIABLE, year=YEAR):
    return np.asarray(simulation.calculate(variable, year)).copy()


def namespace(simulation):
    return (
        simulation.tax_benefit_system.variables[VARIABLE].get_formula(YEAR).__globals__
    )


def capture_ctr_branches(monkeypatch, simulation):
    branches = []
    simulation_type = type(simulation)
    original = simulation_type.get_branch

    def captured(current, name, *args, **kwargs):
        branch = original(current, name, *args, **kwargs)
        if current is simulation and name.startswith(BRANCH):
            branches.append(branch)
        return branch

    monkeypatch.setattr(simulation_type, "get_branch", captured)
    return branches


def capture_ctr_tax_snapshots(monkeypatch, simulation):
    """Read completed tax values while the owned branch is still alive."""
    snapshots = []
    population_type = type(simulation.populations["person"])
    original = population_type.__call__

    def captured(population, variable, period=None, *args, **kwargs):
        result = original(population, variable, period, *args, **kwargs)
        branch = population.simulation
        if variable == TAX and branch.branch_name.startswith(BRANCH):
            snapshot = {"branch_name": branch.branch_name}
            for name in (
                "total_income",
                "income_tax_pre_charges",
                "pension_tax_allowance",
                "property_income",
                "property_finance_cost_relief",
            ):
                array = branch.get_array(name, period)
                snapshot[name] = None if array is None else np.asarray(array).copy()
            snapshots.append(snapshot)
        return result

    monkeypatch.setattr(population_type, "__call__", captured)
    return snapshots


@pytest.mark.parametrize("region", ["NORTH_WEST", "WALES", "SCOTLAND"])
def test_ineligible_pta_does_not_change_the_actual_issue_award_or_net_income(region):
    """PTA changes neither actual tax nor CTR when actual income excludes it."""
    case = {"state_pension": 13_036, "savings_interest_income": 600, "region": region}
    law = Simulation(situation=situation([case]))
    without = Simulation(
        situation=situation([case]), reform={PTA_SWITCH: {str(YEAR): False}}
    )
    assert values(law, "pension_tax_allowance")[0] == 0
    assert values(without, "council_tax_reduction")[0] > 0
    for variable in (
        "income_tax",
        VARIABLE,
        "council_tax_reduction",
        "household_net_income",
    ):
        np.testing.assert_allclose(
            values(law, variable), values(without, variable), atol=0.01, rtol=0
        )
    assert law.branches == without.branches == {}


def test_a_real_partial_pta_has_the_ordinary_ctr_taper_effect():
    """A genuine £44 relief lowers tax44 and CTR8.80, leaving net income35.20 higher."""
    case = {"state_pension": 13_036, "savings_interest_income": 150.40}
    law = Simulation(situation=situation([case]))
    without = Simulation(
        situation=situation([case]), reform={PTA_SWITCH: {str(YEAR): False}}
    )
    assert values(law, "pension_tax_allowance")[0] == pytest.approx(44, abs=0.01)
    assert values(without, "council_tax_reduction")[0] > 0
    assert values(without, "income_tax")[0] - values(law, "income_tax")[
        0
    ] == pytest.approx(44, abs=0.01)
    assert values(law, "council_tax_reduction")[0] - values(
        without, "council_tax_reduction"
    )[0] == pytest.approx(-8.80, abs=0.01)
    assert values(law, "household_net_income")[0] - values(
        without, "household_net_income"
    )[0] == pytest.approx(35.20, abs=0.01)


def test_batched_regions_and_reliefs_do_not_share_entitlement_arrays():
    """Each independent household uses its own region, taper and earnings split."""
    cases = [
        {"state_pension": 13_036, "savings_interest_income": 600},
        {"state_pension": 13_036, "savings_interest_income": 150.40, "region": "WALES"},
        {"state_pension": 13_036, "savings_interest_income": 600, "region": "SCOTLAND"},
        {
            "state_pension": 13_036,
            "employment_income": 600,
            "savings_interest_income": 100,
        },
        {"state_pension": 13_036},
        {"private_pension_income": 20_000, "savings_interest_income": 100_000},
    ]
    simulation = Simulation(situation=situation(cases))
    np.testing.assert_allclose(
        values(simulation), [93.20, 49.20, 88.54, 32.40, 0, 3_486], atol=0.01, rtol=0
    )
    assert simulation.branches == {}


@pytest.mark.parametrize("first", [VARIABLE, "household_net_income", "pension_credit"])
def test_calculation_order_preserves_actual_tax_inputs_and_parent_state(first):
    """CTR's disposable income-test inputs never become inputs of the parent."""
    supplied = situation(
        [
            {
                "state_pension": 13_036,
                "employment_income": 600,
                "savings_interest_income": 100,
            }
        ]
    )
    simulation = Simulation(situation=copy.deepcopy(supplied))
    fresh = Simulation(situation=copy.deepcopy(supplied))
    original_inputs = list(simulation.input_variables)
    original_savings = values(simulation, "savings_interest_income")
    values(simulation, first)
    for variable in (
        VARIABLE,
        TAX,
        "personal_allowance",
        "total_income",
        "pension_tax_allowance",
        "pension_credit_income_tax_without_earnings",
        "pension_credit_employment_income_tax",
        "council_tax_reduction",
        "household_net_income",
    ):
        np.testing.assert_allclose(
            values(simulation, variable),
            values(fresh, variable),
            atol=0.01,
            rtol=0,
            err_msg=variable,
        )
    assert simulation.input_variables == original_inputs
    np.testing.assert_array_equal(
        values(simulation, "savings_interest_income"), original_savings
    )
    assert simulation.branches == fresh.branches == {}


@pytest.mark.parametrize(
    "variable, supplied, expected",
    [
        ("personal_allowance", 12_000, 207.20),
        ("pension_tax_allowance", 20, 73.20),
        ("marriage_allowance", 100, 73.20),
        ("total_income", 13_036, 0),
        (TAX, 777, 777),
    ],
)
def test_explicit_formula_overrides_survive_counterfactuals(
    variable, supplied, expected
):
    """set_input overrides remain authoritative, including a supplied tax total."""
    simulation = Simulation(situation=situation())
    values(simulation, VARIABLE)
    simulation.set_input(variable, YEAR, [supplied])
    simulation.drop_computed_arrays()
    assert values(simulation)[0] == pytest.approx(expected, abs=0.01)
    assert values(simulation, variable)[0] == pytest.approx(supplied, abs=0.01)
    assert simulation.branches == {}


def test_changed_sources_and_relief_inputs_match_fresh_calculations():
    """Recalculating after set_input cannot reuse a stale income-test fact."""
    simulation = Simulation(situation=situation())
    assert values(simulation)[0] == pytest.approx(93.20, abs=0.01)
    simulation.set_input("savings_interest_income", YEAR, [100])
    simulation.drop_computed_arrays()
    fresh = Simulation(
        situation=situation([{"state_pension": 13_036, "savings_interest_income": 100}])
    )
    np.testing.assert_allclose(values(simulation), values(fresh), atol=0.01, rtol=0)
    assert values(simulation)[0] == pytest.approx(32.40, abs=0.01)
    simulation.set_input("personal_allowance", YEAR, [12_600])
    simulation.drop_computed_arrays()
    fresh.set_input("personal_allowance", YEAR, [12_600])
    fresh.drop_computed_arrays()
    np.testing.assert_allclose(values(simulation), values(fresh), atol=0.01, rtol=0)
    assert values(simulation)[0] == pytest.approx(26.40, abs=0.01)
    assert simulation.branches == fresh.branches == {}


def test_year_specific_facts_do_not_leak_between_pta_periods():
    """PTA is inactive2026/2030, unavailable2027, and tax-capped2028 here."""
    years = (2026, 2027, 2028, 2030)
    simulation = Simulation(situation=situation(years=years))
    expected = {2026: 93.20, 2027: 93.20, 2028: 0, 2030: 93.20}
    for year in reversed(years):
        assert values(simulation, year=year)[0] == pytest.approx(
            expected[year], abs=0.01
        )
        assert values(simulation, "total_income", year)[0] == pytest.approx(
            13_636, abs=0.01
        )
    for year in years:
        assert values(simulation, year=year)[0] == pytest.approx(
            expected[year], abs=0.01
        )
    assert simulation.branches == {}


def test_remaining_step5_tax_recomputes_the_pta_cap(monkeypatch):
    """A94entitlement is capped to0 after property leaves no taxable income."""
    simulation = Simulation(
        situation=situation(
            [
                {
                    "private_pension_income": 12_000,
                    "property_income": 1_000,
                    "uses_property_allowance": False,
                }
            ]
        )
    )
    assert values(simulation, "pension_tax_allowance")[0] == pytest.approx(94, abs=0.01)
    assert values(simulation, TAX)[0] == pytest.approx(9.20, abs=0.01)
    captured = capture_ctr_tax_snapshots(monkeypatch, simulation)
    assert values(simulation)[0] == 0
    remaining = [item for item in captured if np.all(item["property_income"] == 0)]
    assert remaining
    for item in remaining:
        assert item["branch_name"].startswith(BRANCH)
        assert item["total_income"][0] == pytest.approx(13_000, abs=0.01)
        assert item["income_tax_pre_charges"][0] == 0
        assert item["pension_tax_allowance"][0] == 0
        assert item["property_income"][0] == 0
    assert values(simulation, "property_income")[0] == pytest.approx(1_000, abs=0.01)
    assert simulation.branches == {}


def test_property_finance_reduction_disappears_with_its_profit(monkeypatch):
    """Freezing global relief facts does not preserve a property-linked credit."""
    simulation = Simulation(
        situation=situation(
            [
                {
                    "state_pension": 13_000,
                    "property_income": 100,
                    "property_finance_costs": 100,
                    "uses_property_allowance": False,
                }
            ]
        )
    )
    assert values(simulation, "property_finance_cost_relief")[0] == pytest.approx(
        24, abs=0.01
    )
    captured = capture_ctr_tax_snapshots(monkeypatch, simulation)
    assert values(simulation)[0] == pytest.approx(13.20, abs=0.01)
    remaining = [item for item in captured if np.all(item["property_income"] == 0)]
    assert remaining
    assert all(item["property_finance_cost_relief"][0] == 0 for item in remaining)
    assert simulation.branches == {}


@pytest.mark.parametrize("earnings", [0, 600])
def test_no_uncounted_income_reuses_the_existing_pc_branch(monkeypatch, earnings):
    """NoCTRbranch is allocated when its extra removal is unnecessary."""
    simulation = Simulation(
        situation=situation([{"state_pension": 13_036, "employment_income": earnings}])
    )
    captured = capture_ctr_branches(monkeypatch, simulation)
    expected = values(simulation, "pension_credit_income_tax_without_earnings")
    np.testing.assert_array_equal(values(simulation), expected)
    assert captured == []
    assert simulation.branches == {}


@pytest.mark.parametrize("from_named_branch", [False, True])
def test_branch_name_collisions_preserve_the_existing_branch(from_named_branch):
    """A sibling or currentbranch with the chosenname is never overwritten."""
    parent = Simulation(situation=situation())
    existing = parent.get_branch(BRANCH)
    target = existing if from_named_branch else parent
    assert values(target)[0] == pytest.approx(93.20, abs=0.01)
    assert parent.branches == {BRANCH: existing}
    assert existing.branches == {}
    del parent.branches[BRANCH]


@pytest.mark.parametrize("cleanup_raises", [False, True])
def test_branch_is_removed_when_the_final_tax_calculation_raises(
    monkeypatch, cleanup_raises
):
    """Calculation or cleanup failure cannot leave the owned branch registered."""
    simulation = Simulation(situation=situation())
    population_type = type(simulation.populations["person"])
    original = population_type.__call__
    original_drop = type(simulation).drop_computed_arrays
    original_inputs = list(simulation.input_variables)
    tax_failed = False

    def fails_on_final_tax(population, variable, *args, **kwargs):
        nonlocal tax_failed
        if variable == TAX and population.simulation.branch_name.startswith(BRANCH):
            tax_failed = True
            raise RuntimeError("controlled final-tax failure")
        return original(population, variable, *args, **kwargs)

    def fails_on_cache_release(current, *args, **kwargs):
        if cleanup_raises and tax_failed and current.branch_name.startswith(BRANCH):
            raise RuntimeError("controlled cache-release failure")
        return original_drop(current, *args, **kwargs)

    monkeypatch.setattr(population_type, "__call__", fails_on_final_tax)
    monkeypatch.setattr(
        type(simulation), "drop_computed_arrays", fails_on_cache_release
    )
    error = "cache-release" if cleanup_raises else "final-tax"
    with pytest.raises(RuntimeError, match=f"controlled {error} failure"):
        values(simulation)
    assert simulation.branches == {}
    assert simulation.input_variables == original_inputs
    assert values(simulation, "savings_interest_income")[0] == 600


def test_available_tax_ceiling_reaches_the_actual_scottish_ctr_award():
    """A one-pound over-allocation would inflate this genuine award by twenty pence."""
    year = 2026
    case = {
        "private_pension_income": 15_000,
        "property_income": 100,
        "property_finance_costs": 100,
        "uses_property_allowance": False,
        "region": "SCOTLAND",
    }
    law = Simulation(situation=situation([case], years=(year,)))
    uncapped = Simulation(situation=situation([case], years=(year,)))
    # Only the paired control supplies the old461.70intermediate. The actual
    # law case keeps natural age, region, income and eligibility inputs.
    uncapped.set_input(VARIABLE, year, [461.70])
    assert values(law, TAX, year)[0] == pytest.approx(460.70, abs=0.01)
    assert values(law, year=year)[0] == pytest.approx(460.70, abs=0.01)
    actual = values(law, "council_tax_reduction", year)[0]
    assert 0 < actual < 2_000
    assert values(uncapped, "council_tax_reduction", year)[0] - actual == pytest.approx(
        0.20, abs=0.01
    )
    assert law.branches == uncapped.branches == {}


def computed_cache_entries(simulation):
    """Inspect cached-period metadata without materializing copy-on-read arrays."""
    entries = set()
    for variable in simulation.get_memory_usage()["by_variable"]:
        holder = simulation.get_holder(variable)
        for branch_name, period in holder.get_known_branch_periods():
            if holder.is_derived(period, branch_name):
                entries.add((variable, branch_name, str(period)))
    return sorted(entries)


def test_disposed_tax_branches_release_computed_caches_with_gc_disabled(monkeypatch):
    """Core frames or cycles may retain a disposed branch, but not its tax cache."""
    simulation = Simulation(situation=situation())
    simulation.set_input("personal_allowance", YEAR, [12_000])
    simulation.drop_computed_arrays()
    primed = {
        variable: values(simulation, variable)
        for variable in ("personal_allowance", "savings_interest_income", TAX)
    }
    parent_arrays = {
        variable: simulation.get_array(variable, YEAR) for variable in primed
    }
    original_inputs = list(simulation.input_variables)
    captured = capture_ctr_branches(monkeypatch, simulation)
    gc_was_enabled = gc.isenabled()
    gc.disable()
    try:
        returned = np.asarray(simulation.calculate(VARIABLE, YEAR))
        np.testing.assert_allclose(returned, [207.20], atol=0.01, rtol=0)
        assert simulation.branches == {}
        assert simulation.input_variables == original_inputs
        for variable, expected in primed.items():
            np.testing.assert_array_equal(parent_arrays[variable], expected)
            np.testing.assert_array_equal(values(simulation, variable), expected)
        # Retain every owned child deliberately. A public registry deletion
        # alone cannot free its buffers while frames or cycles still refer to it.
        assert captured
        for branch in captured:
            assert computed_cache_entries(branch) == []
            assert not getattr(branch, "_fast_cache", {})
        np.testing.assert_allclose(returned, [207.20], atol=0.01, rtol=0)
    finally:
        if gc_was_enabled:
            gc.enable()
