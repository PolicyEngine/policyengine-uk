"""An input a caller sets later reaches the stored health elements (#2798).

The Universal Credit rebalancing works out ``uc_LCWRA_element`` for each year
from 2026-27 to 2032-33 when a simulation is built, and stores it as an input
that reforms keep. When an input changes, the simulation works out again who
gets each stored element and at which rate, so an edited simulation gives what
a new one with the same inputs gives.

The amounts are those of the Universal Credit Regulations 2013 reg. 36 for
2026-27 (SI 2026/113 reg. 3(3)): a standard allowance of £424.90 a month for a
single claimant aged 25 or over, a protected LCWRA element of £429.80 and a
new-claimant element of £217.26. The claimant has no earnings, savings,
children or rent, so the award is the allowance plus any element.
"""

import warnings

import numpy as np
import pandas as pd
import pytest
from policyengine_core.periods import period

import policyengine_uk.scenarios.uc_reform as uc_reform
from policyengine_uk import Scenario, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.utils.dependencies import delete_and_hold_the_rest

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
ELEMENT = "uc_LCWRA_element"
DISABLED = "is_disabled_for_benefits"
STATUS = "uc_receives_new_claimant_health_element"
PROTECTED_AMOUNT = "gov.dwp.universal_credit.rebalancing.protected_health_element"
FORMULA_AMOUNT = "gov.dwp.universal_credit.elements.disabled.amount"
RESPONSE = "employment_income_behavioral_response"
INCOME_ELASTICITY = "gov.simulation.labour_supply_responses.income_elasticity"
BASIC_RATE = "gov.hmrc.income_tax.rates.uk[0].rate"

ALLOWANCE = 424.90 * 12
PROTECTED = 429.80 * 12
NEW_CLAIMANT = 217.26 * 12


def situation(disabled):
    """A single adult aged 40, whose 2025 facts carry over to later years."""
    return {
        "people": {"adult": {"age": {2025: 40}, DISABLED: {2025: disabled}}},
        "benunits": {"benunit": {"members": ["adult"]}},
        "households": {"household": {"members": ["adult"]}},
    }


def built(disabled=False, **kwargs):
    return Simulation(situation=situation(disabled), **kwargs)


def value(simulation, variable, year=YEAR):
    return float(np.asarray(simulation.calculate(variable, year))[0])


def set_the_same_age(simulation):
    """An input change that leaves every fact as it was."""
    simulation.set_input("age", 2025, [40])


def assert_award(simulation, element):
    assert value(simulation, ELEMENT) == pytest.approx(element, abs=0.01)
    assert value(simulation, "universal_credit") == pytest.approx(
        ALLOWANCE + element, abs=0.01
    )


def assert_same_as_new(simulation, new):
    for year in uc_reform.REBALANCING_YEARS:
        for variable in (ELEMENT, "universal_credit"):
            assert value(simulation, variable, year) == value(new, variable, year)


def test_a_simulation_nobody_edits_pays_the_protected_amount_in_every_stored_year():
    # The protected amount never falls: Universal Credit Act 2025 s. 4(2) and
    # (4)(a) to 2029-30, and Social Security Administration Act 1992 s. 150(2),
    # which provides only for increases, after that.
    simulation = built(True)
    assert_award(simulation, PROTECTED)
    for owner in (simulation, simulation.baseline):
        for year in uc_reform.REBALANCING_YEARS:
            assert value(owner, ELEMENT, year) >= PROTECTED - 0.01, year


def employee_reform(changes):
    """An employee earning £20,000 with the protected element, under a reform."""
    people = situation(True)
    people["people"]["adult"]["employment_income"] = {YEAR: 20_000}
    return Simulation(situation=people, scenario=Scenario(parameter_changes=changes))


@pytest.mark.parametrize("basic_rate", [None, 0.25])
def test_the_labour_supply_response_counts_the_stored_elements(basic_rate):
    # When a reform sets only the elasticity, no income changes, so nobody
    # responds. A higher basic rate lowers income, and a negative income
    # elasticity then raises earnings. Working the elements out again must not
    # change either answer: a response measured without them would see a fall
    # of £2,550.48, the protected amount less the new-claimant amount.
    changes = {INCOME_ELASTICITY: {str(YEAR): -0.1}}
    if basic_rate is not None:
        changes[BASIC_RATE] = {str(YEAR): basic_rate}
    simulation = employee_reform(changes)
    response = value(simulation, RESPONSE)
    if basic_rate is None:
        assert response == pytest.approx(0, abs=0.01)
    else:
        assert response > 0
    simulation.reset_calculations()
    assert value(simulation, RESPONSE) == pytest.approx(response, abs=0.01)
    set_the_same_age(simulation)
    assert value(simulation, RESPONSE) == pytest.approx(response, abs=0.01)
    assert value(simulation, ELEMENT) == pytest.approx(PROTECTED, abs=0.01)


def test_measuring_a_response_does_not_work_the_elements_out_again(monkeypatch):
    # The measurement sets earnings on a branch of the baseline. That is not an
    # edit by a caller, so it must not repeat the work for every stored year.
    simulation = employee_reform(
        {INCOME_ELASTICITY: {str(YEAR): -0.1}, BASIC_RATE: {str(YEAR): 0.25}}
    )
    refresh = uc_reform.refresh_rebalanced_awards
    refreshed = []

    def record(sim):
        refreshed.append(sim.branch_name)
        refresh(sim)

    monkeypatch.setattr(uc_reform, "refresh_rebalanced_awards", record)
    assert value(simulation, RESPONSE) > 0
    assert refreshed == []
    set_the_same_age(simulation)
    assert value(simulation, RESPONSE) > 0
    assert refreshed == ["default"]


def test_the_rebalancing_run_again_stores_the_amounts_set_since():
    simulation = built(True)
    Scenario(parameter_changes={PROTECTED_AMOUNT: 500}).apply(simulation)
    uc_reform.add_universal_credit_reform(simulation)
    for _ in range(2):
        for year in uc_reform.REBALANCING_YEARS:
            assert value(simulation, ELEMENT, year) == pytest.approx(500 * 12)
        set_the_same_age(simulation)


def test_the_rebalancing_run_again_after_an_edit_keeps_the_edit():
    simulation = built()
    simulation.set_input(DISABLED, 2025, [True])
    uc_reform.add_universal_credit_reform(simulation)
    assert_award(simulation, PROTECTED)


@pytest.mark.parametrize("disabled", [True, False])
def test_an_input_set_later_reaches_the_stored_elements(disabled):
    default = built(not disabled)
    named = default.get_branch("edited")
    untouched = default.get_branch("untouched")
    before, after = (0, PROTECTED) if disabled else (PROTECTED, 0)
    for simulation in (default, named, untouched):
        assert_award(simulation, before)
    for simulation in (default, named):
        simulation.set_input(DISABLED, 2025, [disabled])
    new = built(disabled)
    for simulation in (default, default.clone(), named, new):
        assert_award(simulation, after)
        assert_same_as_new(simulation, new)
    assert_award(untouched, before)


def test_a_status_set_later_changes_the_rate():
    simulation = built(True)
    assert_award(simulation, PROTECTED)
    simulation.set_input(STATUS, YEAR, [True])
    assert_award(simulation, NEW_CLAIMANT)


def test_an_input_a_scenario_modifier_sets_reaches_the_stored_elements():
    simulation = built(
        scenario=Scenario(
            simulation_modifier=lambda sim: sim.set_input(DISABLED, 2025, [True])
        )
    )
    assert_award(simulation, PROTECTED)
    assert_award(simulation.baseline, 0)


def test_an_element_the_caller_set_stays():
    simulation = built()
    simulation.set_input(ELEMENT, YEAR, [3_000.0])
    simulation.set_input(DISABLED, 2025, [True])
    assert_award(simulation, 3_000)
    assert value(simulation, ELEMENT, YEAR + 1) == value(built(True), ELEMENT, YEAR + 1)


def test_an_unrelated_input_leaves_the_amounts_read_at_build():
    # A parameter edited after the build does not reach the stored awards, and
    # an input that has nothing to do with them does not bring it in.
    simulation = built(True)
    Scenario(parameter_changes={PROTECTED_AMOUNT: 500}).apply(simulation)
    assert_award(simulation, PROTECTED)
    set_the_same_age(simulation)
    assert_award(simulation, PROTECTED)


def test_a_formula_amount_set_to_nil_leaves_the_stored_elements():
    # A reform to this parameter does not reach the years the rebalancing sets
    # (the model warns about it), whether or not an input changes later.
    simulation = built(True)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", uc_reform.UCHealthElementOverrideWarning)
        Scenario(parameter_changes={FORMULA_AMOUNT: 0}).apply(simulation)
    assert_award(simulation, PROTECTED)
    set_the_same_age(simulation)
    assert_award(simulation, PROTECTED)


def test_a_dependency_branch_holds_the_stored_elements():
    # The dependency tools delete one value and hold every other one.
    simulation = built(True)
    branch = simulation.get_branch("held")
    assert_award(branch, PROTECTED)
    delete_and_hold_the_rest(branch, DISABLED, period(2025))
    assert_award(branch, PROTECTED)


def test_a_holder_input_reaches_the_stored_elements_after_a_reset():
    simulation = built()
    assert_award(simulation, 0)
    simulation.get_holder(DISABLED).set_input(period(2025), [True])
    simulation.reset_calculations()
    assert_award(simulation, PROTECTED)


def test_a_failed_refresh_keeps_the_awards_and_runs_again(monkeypatch):
    simulation = built()
    simulation.set_input(DISABLED, 2025, [True])

    def fail(*args):
        raise RuntimeError("synthetic failure")

    with monkeypatch.context() as context:
        context.setattr(uc_reform, "_rebalanced_award", fail)
        with pytest.raises(RuntimeError, match="synthetic failure"):
            simulation.calculate(ELEMENT, YEAR)
    stored = simulation.get_holder(ELEMENT).get_array(period(YEAR))
    np.testing.assert_array_equal(stored, [0])
    assert simulation.branches == {}
    assert_award(simulation, PROTECTED)


def test_an_input_set_on_a_subsample_reaches_the_stored_elements():
    ids = np.arange(1, 5)
    data = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": 40,
                DISABLED: False,
            }
        ),
        # Give the status, so that no draw decides the rate.
        benunit=pd.DataFrame({"benunit_id": ids, STATUS: False}),
        household=pd.DataFrame(
            {"household_id": ids, "household_weight": 1.0, "region": "WALES"}
        ),
        fiscal_year=YEAR,
    )
    simulation = Simulation(dataset=UKMultiYearDataset(datasets=[data]))
    simulation.subsample(n=2, seed=0, time_period=YEAR)
    elements = np.asarray(simulation.calculate(ELEMENT, YEAR))
    np.testing.assert_array_equal(elements, np.zeros(len(elements)))
    simulation.set_input(DISABLED, YEAR, np.ones(len(elements), dtype=bool))
    np.testing.assert_allclose(
        np.asarray(simulation.calculate(ELEMENT, YEAR)), PROTECTED, atol=0.01
    )
