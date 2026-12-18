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
    original_delete = type(simulation).delete_arrays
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
        return original_delete(current, *args, **kwargs)

    monkeypatch.setattr(population_type, "__call__", fails_on_final_tax)
    monkeypatch.setattr(type(simulation), "delete_arrays", fails_on_cache_release)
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


PC_WITHOUT_EMPLOYMENT = "pension_credit_income_tax_without_employment_income"
PC_WITHOUT_EARNINGS = "pension_credit_income_tax_without_earnings"


def shared_baseline_situation(*, self_employment=0, years=(YEAR,), couple=False):
    supplied = situation(
        [
            {
                "state_pension": 13_036,
                "employment_income": 600,
                "self_employment_income": self_employment,
                "savings_interest_income": 100,
            }
        ],
        years=years,
    )
    if couple:
        supplied["people"]["partner"] = {
            "age": {year: 70 for year in years},
            "employment_income": {year: 0 for year in years},
            "self_employment_income": {year: 0 for year in years},
            "private_pension_income": {year: 9_000 for year in years},
            "savings_interest_income": {year: 0 for year in years},
        }
        supplied["benunits"]["benunit1"]["members"].append("partner")
        supplied["households"]["household1"]["members"].append("partner")
    for person in supplied["people"].values():
        for source in (
            "employment_income",
            "self_employment_income",
            "statutory_sick_pay",
            "statutory_maternity_pay",
            "statutory_paternity_pay",
        ):
            person.setdefault(source, {year: 0 for year in years})
    return supplied


def count_real_tax_formula_evaluations(monkeypatch, simulation, supplied, request):
    """Observe original formula code without computed reads or formula replacement.

    Strong branch references are confined to these small synthetic fixtures.
    The separate GC/cache-release tests do not install this observer.
    """
    import sys

    from policyengine_core.periods import period as model_period

    years = {
        str(year)
        for person in supplied["people"].values()
        for values_by_year in person.values()
        for year in values_by_year
    }
    source_names = {
        year: tuple(
            namespace(simulation)["employed_earnings_sources"](
                simulation.tax_benefit_system.parameters, model_period(year)
            )
        )
        + ("self_employment_income",)
        for year in years
    }
    watched = set().union(*source_names.values(), {"savings_interest_income"})
    inputs = {
        (year, name): (
            None
            if any(
                int(year) not in person.get(name, {})
                for person in supplied["people"].values()
            )
            else np.array(
                [person[name][int(year)] for person in supplied["people"].values()]
            )
        )
        for year in years
        for name in watched
    }
    events = []
    branches = {
        id(simulation): {
            "branch": simulation,
            "owner": "parent",
            "direct": True,
            "ordinal": 0,
            "parent_id": None,
            "caller": "fixture",
            "inputs": inputs,
            "writes": {},
            "lineage": [{"branch_id": id(simulation), "parent_id": None}],
            "native_trial": None,
        }
    }
    creating = []
    pending = {}
    original_get_branch = type(simulation).get_branch
    original_set_input = type(simulation).set_input
    pc_globals = (
        simulation.tax_benefit_system.variables[PC_WITHOUT_EARNINGS]
        .get_formula(model_period(str(YEAR)))
        .__globals__
    )
    pc_code = pc_globals["person_variable_with_inputs"].__code__
    ctr_code = namespace(simulation)["income_tax_on_other_counted_income"].__code__
    election_codes = {
        simulation.tax_benefit_system.variables["makes_marriage_allowance_election"]
        .get_formula(model_period(year))
        .__globals__["tax_position"]
        .__code__
        for year in years
    }

    def copied(values):
        return {
            key: None if value is None else value.copy()
            for key, value in values.items()
        }

    def capture_branch(current, name, *args, **kwargs):
        caller = sys._getframe(1)
        parent = branches.get(id(current))
        owner = parent["owner"] if parent is not None else "unknown"
        if current is simulation:
            owner = (
                "ctr"
                if caller.f_code is ctr_code
                else "pc"
                if caller.f_code is pc_code and caller.f_locals.get("output") == TAX
                else "other"
            )
        native_trial = None
        if caller.f_code in election_codes:
            native_trial = {
                "period": str(caller.f_locals["period"]),
                "relinquished": np.asanyarray(caller.f_locals["relinquished"]).copy(),
                "receivable": (
                    None
                    if caller.f_locals["receivable"] is None
                    else np.asanyarray(caller.f_locals["receivable"]).copy()
                ),
            }
        creation = {
            "parent": parent,
            "parent_id": id(current),
            "owner": owner,
            "caller": caller.f_code.co_name,
            "native_trial": native_trial,
        }
        creating.append(creation)
        try:
            branch = original_get_branch(current, name, *args, **kwargs)
        finally:
            creating.pop()
        if parent is not None and id(branch) not in branches:
            known = copied(parent["inputs"])
            initial_writes = pending.pop(id(branch), None)
            if initial_writes is not None:
                known.update(initial_writes["inputs"])
            branches[id(branch)] = {
                "branch": branch,
                "owner": owner,
                "direct": current is simulation,
                "ordinal": len(branches),
                "parent_id": id(current),
                "caller": creation["caller"],
                "inputs": known,
                "writes": {}
                if initial_writes is None
                else copied(initial_writes["inputs"]),
                "lineage": parent["lineage"]
                + [
                    {
                        "branch_id": id(branch),
                        "parent_id": id(current),
                        "native_election_creator": native_trial is not None,
                    }
                ],
                "native_trial": native_trial,
            }
        return branch

    def capture_input(current, variable_name, period, value):
        result = original_set_input(current, variable_name, period, value)
        recorded = branches.get(id(current))
        key = (str(period), variable_name)
        observed = np.asanyarray(value).copy()
        if recorded is not None:
            recorded["inputs"][key] = observed
            recorded["writes"][key] = observed.copy()
        elif creating:
            created = pending.setdefault(id(current), {"branch": current, "inputs": {}})
            created["inputs"][key] = observed
        return result

    monkeypatch.setattr(type(simulation), "get_branch", capture_branch)
    monkeypatch.setattr(type(simulation), "set_input", capture_input)
    formula_codes = {
        formula.__code__
        for formula in simulation.tax_benefit_system.variables[TAX].formulas.values()
    } | {ctr_code}
    active = {}

    def profile(frame, event, result):
        if frame.f_code not in formula_codes:
            return
        if event == "call":
            person = frame.f_locals.get("person")
            current = (
                frame.f_locals["simulation"] if person is None else person.simulation
            )
            period = str(frame.f_locals["period"])
            recorded = branches.get(
                id(current),
                {
                    "owner": "unknown",
                    "direct": False,
                    "ordinal": None,
                    "parent_id": None,
                    "caller": "unknown",
                    "inputs": {},
                    "writes": {},
                    "lineage": [],
                    "native_trial": None,
                },
            )
            known = recorded["inputs"]
            sources = source_names.get(period)
            earnings = [known.get((period, name)) for name in sources or ()]
            interest = known.get((period, "savings_interest_income"))
            unknown = (
                sources is None
                or interest is None
                or any(array is None for array in earnings)
            )
            zero_earnings = not unknown and all(not np.any(array) for array in earnings)
            phase = (
                "helper"
                if frame.f_code is ctr_code
                else "unknown"
                if unknown
                else "baseline"
                if zero_earnings and np.any(interest)
                else "residual"
                if zero_earnings and not np.any(interest)
                else "other"
            )
            income_phase = phase
            trial = recorded["native_trial"]
            trial_state = None
            if trial is not None:
                writes = recorded["writes"]
                election = writes.get((period, "makes_marriage_allowance_election"))
                relinquished = writes.get((period, "marriage_allowance_relinquished"))
                receivable = writes.get(
                    (period, "marriage_allowance_if_income_conditions_met")
                )
                lineage = recorded["lineage"]
                qualified = (
                    trial["period"] == period
                    and bool(lineage)
                    and lineage[0]["branch_id"] == id(simulation)
                    and lineage[-1]["branch_id"] == id(current)
                    and all(
                        child["parent_id"] == parent["branch_id"]
                        for parent, child in zip(lineage, lineage[1:])
                    )
                    and election is not None
                    and not np.any(election)
                    and relinquished is not None
                    and np.array_equal(relinquished, trial["relinquished"])
                    and (
                        receivable is None
                        if trial["receivable"] is None
                        else receivable is not None
                        and np.array_equal(receivable, trial["receivable"])
                    )
                )
                phase = (
                    "election_trial" if qualified and not unknown else "unknown_trial"
                )
                if qualified:
                    trial_state = {
                        "kind": (
                            "receiving"
                            if receivable is not None
                            else "relinquishing"
                            if np.any(relinquished)
                            else "without_election"
                        ),
                        "election": election.tolist(),
                        "relinquished": relinquished.tolist(),
                        "receivable": None
                        if receivable is None
                        else receivable.tolist(),
                    }
            elif recorded["caller"] == "tax_position":
                # A matching name alone cannot qualify an unfamiliar definition.
                phase = "unknown_trial"
            entry = {
                "owner": recorded["owner"],
                "direct": recorded["direct"],
                "phase": phase,
                "income_phase": income_phase,
                "election_trial": trial_state,
                "lineage": recorded["lineage"],
                "branch": current.branch_name,
                "branch_id": id(current),
                "parent_id": recorded["parent_id"],
                "creation_ordinal": recorded["ordinal"],
                "creation_caller": recorded["caller"],
                "period": period,
                "outcome": "entered",
                "known_inputs": {
                    name: None if values is None else values.tolist()
                    for (year, name), values in known.items()
                    if year == period
                },
            }
            events.append(entry)
            active[id(frame)] = entry
        elif event == "return":
            entry = active.pop(id(frame), None)
            if entry is not None:
                # The tax body returns an array. A None return is retained as
                # unresolved/unwound, never relabelled as a successful retry.
                entry["outcome"] = (
                    "returned" if result is not None else "unwound_or_none"
                )
                entry["return_type"] = type(result).__name__

    previous = sys.getprofile()
    request.addfinalizer(lambda: sys.setprofile(previous))
    sys.setprofile(profile)
    return events


def assert_one_shared_baseline(events):
    from collections import Counter
    import json

    assert not [
        event
        for event in events
        if event["phase"]
        not in {"helper", "baseline", "residual", "other", "election_trial"}
        or event["owner"] == "unknown"
    ], events
    assert all(event["outcome"] == "returned" for event in events), events
    trials = [event for event in events if event["phase"] == "election_trial"]
    grouped_trials = {}
    for event in trials:
        key = (event["parent_id"], event["period"])
        grouped_trials.setdefault(key, []).append(event)
    for group in grouped_trials.values():
        # Count every body return: a repeated state fails rather than deduplicates.
        assert Counter(event["election_trial"]["kind"] for event in group) == {
            "without_election": 1,
            "relinquishing": 1,
            "receiving": 1,
        }, events
        assert all(
            event["election_trial"]["election"]
            == [False] * len(event["election_trial"]["relinquished"])
            for event in group
        ), events
    print(
        "REAL_TAX_WORK_ACCOUNTING",
        json.dumps(
            {
                "completed_by_owner_and_phase": {
                    str(key): value
                    for key, value in Counter(
                        (event["owner"], event["phase"]) for event in events
                    ).items()
                },
                "completed_election_trials": len(trials),
                "trial_states": [event["election_trial"] for event in trials],
            },
            sort_keys=True,
        ),
    )
    assert not [
        event
        for event in events
        if event["owner"] == "ctr" and event["phase"] == "other"
    ], events
    completed_baselines = [
        event
        for event in events
        if event["phase"] == "baseline" and event["outcome"] == "returned"
    ]
    assert len(completed_baselines) == 1, events
    assert completed_baselines[0]["owner"] == "pc", events
    assert completed_baselines[0]["direct"], events
    # Only qualified native election trials are separate from ordinary baselines.
    # Every other CTR descendant remains subject to the zero-baseline assertion.
    assert not [
        event
        for event in events
        if event["owner"] == "ctr"
        and event["phase"] == "baseline"
        and event["outcome"] == "returned"
    ], events
    successful_helpers = [
        event
        for event in events
        if event["phase"] == "helper" and event["outcome"] == "returned"
    ]
    assert successful_helpers, events
    residuals = [
        event
        for event in events
        if event["owner"] == "ctr"
        and event["phase"] == "residual"
        and event["outcome"] == "returned"
    ]
    assert len(residuals) == len(successful_helpers), events


def request_pc_and_ctr(simulation, first, year=YEAR):
    order = (PC_WITHOUT_EARNINGS, VARIABLE)
    if first == VARIABLE:
        order = order[::-1]
    return {name: values(simulation, name, year) for name in order}


@pytest.mark.parametrize("first", [PC_WITHOUT_EARNINGS, VARIABLE])
@pytest.mark.parametrize("self_employment", [0, 4_000])
def test_pc_raw_tax_reuse_avoids_real_baseline_evaluation(
    monkeypatch, request, first, self_employment
):
    """Both consumers share one real baseline; residual tax still evaluates."""
    supplied = shared_baseline_situation(self_employment=self_employment)
    reference = Simulation(situation=copy.deepcopy(supplied))
    expected = request_pc_and_ctr(reference, first)
    simulation = Simulation(situation=copy.deepcopy(supplied))
    events = count_real_tax_formula_evaluations(
        monkeypatch, simulation, supplied, request
    )
    initial = request_pc_and_ctr(simulation, first)
    for name in expected:
        np.testing.assert_array_equal(initial[name], expected[name])
    import json

    print("OBSERVER_NUMERIC_CONTROL_MATCHED")
    print("REAL_TAX_FORMULA_EVENTS", json.dumps(events, sort_keys=True, default=str))
    assert_one_shared_baseline(events)
    events.clear()
    repeated = request_pc_and_ctr(simulation, first)
    print("UNCHANGED_READ_EVENTS", json.dumps(events, sort_keys=True, default=str))
    assert events == []
    for name in initial:
        np.testing.assert_array_equal(initial[name], repeated[name])
    assert simulation.branches == {}


@pytest.mark.parametrize("first", [PC_WITHOUT_EARNINGS, VARIABLE])
def test_shared_raw_tax_refreshes_after_inputs_and_across_periods(
    monkeypatch, request, first
):
    """Native cache invalidation owns each new input/period baseline."""
    years = (2026, 2027, 2028, 2030)
    supplied = shared_baseline_situation(years=years)
    simulation = Simulation(situation=copy.deepcopy(supplied))
    events = count_real_tax_formula_evaluations(
        monkeypatch, simulation, supplied, request
    )
    for year in reversed(years):
        events.clear()
        actual = request_pc_and_ctr(simulation, first, year)
        assert_one_shared_baseline(events)
        fresh = Simulation(situation=copy.deepcopy(supplied))
        for name, result in actual.items():
            np.testing.assert_allclose(
                result, values(fresh, name, year), atol=0.01, rtol=0
            )
    for name, amount, explicit_drop in (
        ("employment_income", 900, True),
        ("savings_interest_income", 150.40, False),
        ("personal_allowance", 12_600, True),
    ):
        simulation.set_input(name, YEAR, [amount])
        if explicit_drop:
            simulation.drop_computed_arrays()
        supplied["people"]["person1"][name] = {
            **supplied["people"]["person1"].get(name, {}),
            YEAR: amount,
        }
        events.clear()
        actual = request_pc_and_ctr(simulation, first)
        assert_one_shared_baseline(events)
        fresh = Simulation(situation=copy.deepcopy(supplied))
        for output, result in actual.items():
            np.testing.assert_allclose(result, values(fresh, output), atol=0.01, rtol=0)
    assert simulation.branches == {}


@pytest.mark.parametrize("intermediate", [PC_WITHOUT_EMPLOYMENT, PC_WITHOUT_EARNINGS])
@pytest.mark.parametrize("storage", ["supplied", "model", "inherited"])
def test_stored_pc_intermediate_keeps_original_ctr_pricing(intermediate, storage):
    """A stored PC intermediate is not a substitute for CTR's raw tax baseline."""
    simulation = Simulation(situation=situation())
    if storage == "model":
        from policyengine_uk.utils.supplied_inputs import set_model_value

        set_model_value(simulation, intermediate, YEAR, np.array([999.0]))
    else:
        simulation.set_input(intermediate, YEAR, [999.0])
    simulation.drop_computed_arrays()
    target = (
        simulation.get_branch("stored_pc_input")
        if storage == "inherited"
        else simulation
    )
    np.testing.assert_allclose(values(target), [93.20], atol=0.01, rtol=0)
    assert values(target, intermediate)[0] == 999
    assert target.branches == {}
    if target is not simulation:
        assert simulation.branches == {"stored_pc_input": target}
        del simulation.branches["stored_pc_input"]
    assert simulation.branches == {}


@pytest.mark.parametrize("intermediate", [PC_WITHOUT_EMPLOYMENT, PC_WITHOUT_EARNINGS])
@pytest.mark.parametrize("kind", ["neutralized", "dated_formula"])
def test_redefined_pc_intermediate_keeps_original_ctr_pricing(intermediate, kind):
    """Neutralized/dated PC methods do not change the ordinary CTR baseline."""
    from policyengine_uk.model_api import Reform, Variable

    def formula_2027_01_01(person, period, parameters):
        return person.filled_array(999)

    replacement = type(
        intermediate,
        (Variable,),
        {"formula_2027_01_01": formula_2027_01_01},
    )

    class changed_pc_method(Reform):
        def apply(self):
            if kind == "neutralized":
                self.neutralize_variable(intermediate)
            else:
                self.update_variable(replacement)

    simulation = Simulation(
        situation=situation(years=(2026, YEAR)), reform=changed_pc_method
    )
    for year in (YEAR, 2026):
        np.testing.assert_allclose(
            values(simulation, year=year), [93.20], atol=0.01, rtol=0
        )
    assert simulation.branches == {}


def test_shared_raw_tax_keeps_couple_reliefs_and_parameter_reforms(
    monkeypatch, request
):
    """The same array-only native result works for couples and changed parameters."""
    supplied = shared_baseline_situation(couple=True)
    fresh = Simulation(
        situation=copy.deepcopy(supplied),
        reform={PTA_SWITCH: {str(YEAR): False}},
    )
    expected = request_pc_and_ctr(fresh, VARIABLE)
    simulation = Simulation(
        situation=copy.deepcopy(supplied),
        reform={PTA_SWITCH: {str(YEAR): False}},
    )
    events = count_real_tax_formula_evaluations(
        monkeypatch, simulation, supplied, request
    )
    actual = request_pc_and_ctr(simulation, VARIABLE)
    assert_one_shared_baseline(events)
    for name, result in actual.items():
        np.testing.assert_allclose(result, expected[name], atol=0.01, rtol=0)
    # Allowance facts still evaluate their native election trials; these are
    # reported separately, never omitted from the completed-work accounting.
    events.clear()
    repeated = request_pc_and_ctr(simulation, VARIABLE)
    assert events == []
    for name, result in actual.items():
        np.testing.assert_array_equal(result, repeated[name])
    assert simulation.branches == {}


def test_raw_tax_reuse_preserves_mixed_tagged_and_ordinary_rows():
    """Part2 pricing and ordinary reuse keep their own rows in a mixed batch."""
    cases = [
        {
            "state_pension": 13_036,
            "employment_income": 600,
            "savings_interest_income": 100,
            "part_2_capital_income": 100,
            "part_2_capital_value": 12_000,
        },
        {
            "state_pension": 13_036,
            "employment_income": 600,
            "savings_interest_income": 100,
        },
    ]
    mixed = Simulation(situation=situation(cases))
    actual = values(mixed)
    expected = [values(Simulation(situation=situation([case])))[0] for case in cases]
    np.testing.assert_allclose(actual, expected, atol=0.01, rtol=0)
    np.testing.assert_array_equal(values(mixed, "part_2_capital_income"), [100, 0])
    assert mixed.branches == {}
