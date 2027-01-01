"""Share earnings-tax counterfactuals across the means tests that read them."""

import copy
import pickle

import numpy as np
import pytest

from policyengine_core import periods
from policyengine_core.reforms import Reform
from policyengine_core.simulations import SimulationBuilder
from policyengine_uk import Simulation
from policyengine_uk.model_api import Person, Variable
from policyengine_uk.model_api import YEAR as ANNUAL
from policyengine_uk.tests.test_marriage_allowance_election_reforms import (
    RELINQUISHING_LANDLORD,
    couple,
)
from policyengine_uk.tests.test_uc_non_dep_pension_credit import YEAR, mixed_families
from policyengine_uk.utils.legacy_means_test_tax import TAXED_BUT_NOT_COUNTED_BENEFITS
from policyengine_uk.utils.measurement_branches import drop_calculated_years
from policyengine_uk.utils.scenario import Scenario
from policyengine_uk.utils.shared_calculations import SharedCalculations
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    PRE_CHARGE_TAX,
    income_tax_with_inputs_zeroed,
    person_variable_with_inputs,
    person_variable_with_inputs_zeroed,
)


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

# SPC Regs 2002 reg. 17A(2)(h) and (i) make statutory sick, maternity and
# paternity pay earnings of an employed earner, so the tax on them is tax on
# employed earnings and both counterfactuals remove them with wages.
EMPLOYED_EARNINGS = (
    "employment_income",
    "statutory_sick_pay",
    "statutory_maternity_pay_received",
    "statutory_paternity_pay_received",
)


def earnings_families():
    situation = mixed_families()
    for name, wages, profit in (
        ("tenant", 18_000, 1_000),
        ("pc_older", 1_000, 2_000),
        ("pc_younger", 0, 100),
        ("working_non_dep", 10_000, 0),
        ("renter_older", 1_000, 1_000),
        ("renter_younger", 0, 0),
    ):
        situation["people"][name]["employment_income"] = {YEAR: wages}
        situation["people"][name]["self_employment_income"] = {YEAR: profit}
    situation["people"]["pc_older"]["statutory_sick_pay"] = {YEAR: 500}
    return situation


def count_counterfactuals(monkeypatch, sim):
    variable = sim.tax_benefit_system.variables[
        "pension_credit_income_tax_without_earnings"
    ]
    namespace = variable.get_formula(YEAR).__globals__
    original = namespace["income_tax_with_inputs_zeroed"]
    calls = []

    def counted(simulation, period, variables):
        calls.append((simulation.branch_name, tuple(variables)))
        return original(simulation, period, variables)

    monkeypatch.setitem(namespace, "income_tax_with_inputs_zeroed", counted)
    return calls


@pytest.mark.parametrize("first", ["pension_credit", "household_net_income"])
def test_full_calculation_reuses_two_earnings_tax_counterfactuals(monkeypatch, first):
    sim = Simulation(situation=earnings_families())
    calls = count_counterfactuals(monkeypatch, sim)
    sim.calculate(first, YEAR)
    sim.calculate("household_net_income", YEAR)
    sim.calculate("pension_credit", YEAR)
    # Employed earnings (wages and statutory sick pay) and self-employment
    # are present. The UC housing non-dependant check shares the two
    # counterfactuals with ordinary PC.
    assert calls == [
        ("default", EMPLOYED_EARNINGS),
        ("default", EMPLOYED_EARNINGS + ("self_employment_income",)),
    ]
    assert sim.branches == {}


def test_earnings_tax_reuse_preserves_calculation_order_and_changed_inputs():
    pc_first = Simulation(situation=earnings_families())
    income_first = Simulation(situation=earnings_families())
    pc_first.calculate("pension_credit", YEAR)
    income_first.calculate("household_net_income", YEAR)
    outputs = (
        "household_net_income",
        "pension_credit",
        "pension_credit_income",
        "pension_credit_employment_income_tax",
        "pension_credit_self_employment_income_tax",
        "uc_non_dep_receives_pension_credit",
        "universal_credit",
    )
    for name in outputs:
        np.testing.assert_allclose(
            pc_first.calculate(name, YEAR),
            income_first.calculate(name, YEAR),
            atol=0.01,
            rtol=0,
        )
    wages = [18_000, 50_000, 0, 10_000, 1_000, 0]
    pc_first.set_input("employment_income", YEAR, wages)
    pc_first.drop_computed_arrays()
    changed_situation = earnings_families()
    changed_situation["people"]["pc_older"]["employment_income"] = {YEAR: 50_000}
    fresh = Simulation(situation=changed_situation)
    for name in outputs:
        np.testing.assert_allclose(
            pc_first.calculate(name, YEAR),
            fresh.calculate(name, YEAR),
            atol=0.01,
            rtol=0,
        )
    assert not pc_first.calculate("uc_non_dep_receives_pension_credit", YEAR)[1]
    assert pc_first.branches == {}


def test_unearned_income_counterfactual_preserves_qualifying_payroll_giving():
    """Zeroing pension income leaves the employee's valid donation in place."""
    year = 2024
    sim = Simulation(
        situation={
            "people": {
                "person1": {
                    "age": {year: 60},
                    "employment_income": {year: 20_000},
                    "payroll_giving": {year: 1_200},
                    "private_pension_income": {year: 1_000},
                }
            },
            "benunits": {
                "family": {
                    "members": ["person1"],
                    "is_married": {year: False},
                    "would_claim_uc": {year: False},
                }
            },
            "households": {
                "household": {
                    "members": ["person1"],
                    "country": {year: "ENGLAND"},
                    "region": {year: "LONDON"},
                }
            },
        }
    )
    # ITEPA s713 still applies because the employment remains. At the
    # 2024 basic rate, actual tax is (20000-1200+1000-12570)*20%=1446.
    np.testing.assert_allclose(
        sim.calculate("income_tax_before_winter_fuel_payment_charge", year),
        [1_446],
        atol=0.01,
        rtol=0,
    )
    tax_without_pension = income_tax_with_inputs_zeroed(
        sim, periods.period(year), ["private_pension_income"]
    )
    # Removing only pension gives (20000-1200-12570)*20%=1246. Clearing
    # payroll giving as well would incorrectly produce1486.
    np.testing.assert_allclose(tax_without_pension, [1_246], atol=0.01, rtol=0)
    assert sim.branches == {}


@pytest.mark.parametrize(
    "variables, person_mask, expected",
    [
        (EMPLOYED_EARNINGS, None, [0, 0, 0, 0, 0, 0]),
        (
            EMPLOYED_EARNINGS,
            [True, False, False, False, False, False],
            [0, 100, 0, 500, 0, 0],
        ),
        (
            ["employment_income"],
            [True, False, False, False, False, False],
            [1_200, 100, 0, 500, 0, 0],
        ),
    ],
)
def test_payroll_giving_counterfactual_respects_selected_people_and_sources(
    variables, person_mask, expected
):
    """Remove a donation only with its employee's full employment sources."""
    sim = Simulation(situation=earnings_families())
    donations = [1_200, 100, 0, 500, 0, 0]
    sim.set_input("payroll_giving", YEAR, donations)
    result = person_variable_with_inputs_zeroed(
        sim,
        periods.period(YEAR),
        variables,
        lambda person, period: person("payroll_giving", period),
        person_mask=None if person_mask is None else np.array(person_mask),
    )
    np.testing.assert_array_equal(result, expected)
    np.testing.assert_array_equal(sim.calculate("payroll_giving", YEAR), donations)
    assert sim.branches == {}


ALL_EARNINGS = EMPLOYED_EARNINGS + ("self_employment_income",)
# What a pensioner Council Tax Reduction claim leaves out beside earnings.
UNCOUNTED_INCOME = (
    "benefits_in_kind",
    "dividend_income",
    "income_tax_charges",
    "other_investment_income",
    "overseas_property_income",
    "property_income",
    "savings_interest_income",
    "scottish_carer_supplement",
)
CLAIM_YEAR = 2026


def means_tested_claims():
    """A worker, a trader with a lodger, and two pensioners with wages and
    savings interest, one of them living with another trader. The lodger's
    rent and the first pensioner's interest bear tax without any earnings."""
    people = {
        "worker": {"age": 40, "employment_income": 20_000},
        "trader": {
            "age": 45,
            "self_employment_income": 9_000,
            "sublet_income": 30_000,
        },
        "pensioner": {
            "age": 70,
            "employment_income": 9_000,
            "state_pension_reported": 9_000,
            "savings_interest_income": 12_000,
        },
        "pensioner_with_trader": {
            "age": 72,
            "employment_income": 9_000,
            "state_pension_reported": 9_000,
            "savings_interest_income": 4_000,
        },
        "other_trader": {"age": 50, "self_employment_income": 5_000},
    }
    households = {
        "worker": ["worker"],
        "trader": ["trader"],
        "pensioner": ["pensioner"],
        "shared": ["pensioner_with_trader", "other_trader"],
    }
    return {
        "people": {
            name: {variable: {CLAIM_YEAR: value} for variable, value in amounts.items()}
            for name, amounts in people.items()
        },
        "benunits": {name: {"members": [name]} for name in people},
        "households": {
            name: {
                "members": members,
                "council_tax": {CLAIM_YEAR: 1_500},
                "rent": {CLAIM_YEAR: 6_000},
                "tenure_type": {CLAIM_YEAR: "RENT_FROM_COUNCIL"},
                "region": {CLAIM_YEAR: "LONDON"},
            }
            for name, members in households.items()
        },
    }


def record_calculations(monkeypatch):
    """The inputs each new calculation replaces, and the simulation it is for."""
    calculations = {}
    get_branch = Simulation.get_branch
    set_input = Simulation.set_input

    def recorded_get_branch(simulation, name="branch", clone_system=False):
        branch = get_branch(simulation, name, clone_system)
        if name.startswith("means_test_adjusted_inputs"):
            calculations[branch] = (simulation.branch_name, [])
        return branch

    def recorded_set_input(simulation, variable, period, value):
        if simulation in calculations:
            calculations[simulation][1].append(variable)
        return set_input(simulation, variable, period, value)

    monkeypatch.setattr(Simulation, "get_branch", recorded_get_branch)
    monkeypatch.setattr(Simulation, "set_input", recorded_set_input)
    return calculations


def replaced_inputs(calculations):
    """Sorted, since the order in which formulas ask does not matter here."""
    return sorted((owner, tuple(sorted(inputs))) for owner, inputs in calculations)


def with_supplements(inputs):
    """Every calculation also sets the supplements to what people get."""
    return {*inputs, *TAXED_BUT_NOT_COUNTED_BENEFITS}


def test_council_tax_reduction_reuses_pension_credits_tax_without_earnings(
    monkeypatch,
):
    calculations = record_calculations(monkeypatch)
    sim = Simulation(situation=means_tested_claims())
    # policyengine.py asks for its outputs one at a time, so Universal Credit
    # (with Pension Credit's tax) finishes before Council Tax Reduction starts.
    sim.calculate("universal_credit", CLAIM_YEAR)
    sim.calculate("household_benefits", CLAIM_YEAR)
    assert replaced_inputs(calculations.values()) == replaced_inputs(
        ("default", with_supplements(inputs))
        for inputs in (
            EMPLOYED_EARNINGS,
            ALL_EARNINGS,
            EMPLOYED_EARNINGS + UNCOUNTED_INCOME,
            ALL_EARNINGS + UNCOUNTED_INCOME,
        )
    )
    assert sim.branches == {}


def test_one_calculation_answers_every_output_for_the_same_inputs(monkeypatch):
    calculations = record_calculations(monkeypatch)
    outputs = (
        "pension_credit_income_tax_without_earnings",
        "rent_a_room_income_tax_without_earnings",
        "legacy_means_test_uncounted_income_tax_without_earnings",
    )
    alone = {
        name: Simulation(situation=means_tested_claims()).calculate(name, CLAIM_YEAR)
        for name in outputs
    }
    assert all(values.any() for values in alone.values())
    calculations.clear()
    sim = Simulation(situation=means_tested_claims())
    for name in outputs:
        np.testing.assert_array_equal(
            sim.calculate(name, CLAIM_YEAR), alone[name], err_msg=name
        )
    # Pension Credit first takes tax without wages, for the people who trade.
    assert replaced_inputs(calculations.values()) == replaced_inputs(
        ("default", with_supplements(inputs))
        for inputs in (EMPLOYED_EARNINGS, ALL_EARNINGS)
    )


@pytest.mark.parametrize("replacing_first", [True, False])
def test_a_supplied_tax_is_not_shared_with_a_calculation_that_replaces_it(
    replacing_first,
):
    supplied = [1_000, 2_000, 3_000, 4_000, 5_000]
    sim = Simulation(situation=means_tested_claims())
    sim.set_input(PRE_CHARGE_TAX, CLAIM_YEAR, supplied)
    period = periods.period(CLAIM_YEAR)

    def replacing():
        return income_tax_with_inputs_zeroed(sim, period, ALL_EARNINGS)

    def keeping():
        return person_variable_with_inputs_zeroed(
            sim, period, ALL_EARNINGS, PRE_CHARGE_TAX
        )

    if replacing_first:
        calculated, kept = replacing(), keeping()
    else:
        kept, calculated = keeping(), replacing()
    np.testing.assert_array_equal(kept, supplied)
    unsupplied = Simulation(situation=means_tested_claims())
    np.testing.assert_array_equal(
        calculated, income_tax_with_inputs_zeroed(unsupplied, period, ALL_EARNINGS)
    )


def charge_on_letting(tax_first):
    """A charge on anyone with pay: half their rent above their net income
    without it. It works out their tax without pay too, before or after."""

    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = ANNUAL

        def formula(person, period, parameters):
            simulation = person.simulation
            pay = ["employment_income"]
            earns = person("employment_income", period) > 0
            if not earns.any():
                return np.zeros(person.count)
            if tax_first:
                income_tax_with_inputs_zeroed(simulation, period, pay)
            net = person_variable_with_inputs_zeroed(
                simulation, period, pay, "net_income"
            )
            if not tax_first:
                income_tax_with_inputs_zeroed(simulation, period, pay)
            rent = person("property_rental_income", period)
            return 0.5 * np.maximum(0, rent - net)

    class ChargeOnLetting(Reform):
        def apply(self):
            self.update_variable(income_tax_charges)

    return ChargeOnLetting


@pytest.mark.parametrize("tax_first", [True, False])
def test_a_choice_being_compared_is_kept_only_for_the_callers_that_keep_it(tax_first):
    """While the couple's options are compared, tax without pay keeps the
    property allowance choice being compared. Net income without pay makes its
    own, so the two need calculations of their own."""
    sim = couple(RELINQUISHING_LANDLORD, charge_on_letting(tax_first))
    # The first spouse gives up 1,260 of allowance: (11,000 + 2,000 - 1,000 -
    # 11,310) * 20% = 138, and half of 2,000 of rent less 1,700 of net income
    # is 150. The second pays (30,000 - 12,570) * 20% - 252 = 3,234.
    np.testing.assert_allclose(
        sim.calculate("income_tax", 2026), [288, 3_234], atol=0.01, rtol=0
    )
    np.testing.assert_array_equal(
        sim.calculate("makes_marriage_allowance_election", 2026), [True, False]
    )


def tax_without_earnings(sim, year=CLAIM_YEAR):
    return income_tax_with_inputs_zeroed(sim, periods.period(year), ALL_EARNINGS)


PENSIONS = [0, 0, 30_000, 0, 0]


def set_pension(sim):
    sim.set_input("private_pension_income", CLAIM_YEAR, PENSIONS)


def set_pension_on_holder(sim):
    sim.get_holder("private_pension_income").set_input(
        periods.period(CLAIM_YEAR), np.array(PENSIONS)
    )


def delete_savings_interest(sim):
    sim.delete_arrays("savings_interest_income")


def delete_savings_interest_on_holder(sim):
    sim.get_holder("savings_interest_income").delete_arrays()


def edit_basic_rate(sim):
    sim.tax_benefit_system.parameters.gov.hmrc.income_tax.rates.uk[0].rate.update(
        start=periods.instant("2020-01-01"), value=0.4
    )


def edit_basic_rate_and_drop_values(sim):
    edit_basic_rate(sim)
    sim.drop_computed_arrays()


def edit_basic_rate_and_reset(sim):
    edit_basic_rate(sim)
    sim.reset_calculations()


def edit_basic_rate_and_delete_the_tax(sim):
    edit_basic_rate(sim)
    sim.delete_arrays(PRE_CHARGE_TAX)


def reform_basic_rate(sim):
    sim.apply_reform(
        {"gov.hmrc.income_tax.rates.uk[0].rate": {"2020-01-01.2040-12-31": 0.4}}
    )


def without_savings_interest():
    situation = means_tested_claims()
    situation["people"]["pensioner"]["savings_interest_income"][CLAIM_YEAR] = 0
    return situation


def rebuild_from_situation(sim):
    sim.build_from_situation(without_savings_interest())


def rebuild_from_populations(sim):
    other = Simulation(situation=without_savings_interest())
    sim.build_from_populations(other.populations)


@pytest.mark.parametrize(
    "change",
    [
        set_pension,
        set_pension_on_holder,
        delete_savings_interest,
        delete_savings_interest_on_holder,
        edit_basic_rate_and_drop_values,
        edit_basic_rate_and_reset,
        edit_basic_rate_and_delete_the_tax,
        reform_basic_rate,
        rebuild_from_situation,
        rebuild_from_populations,
    ],
)
def test_a_changed_simulation_calculates_the_tax_again(change):
    sim = Simulation(situation=means_tested_claims())
    before = tax_without_earnings(sim)
    change(sim)
    after = tax_without_earnings(sim)
    changed = Simulation(situation=means_tested_claims())
    change(changed)
    assert not np.array_equal(before, after)
    np.testing.assert_array_equal(after, tax_without_earnings(changed))


@pytest.mark.parametrize(
    "change", [set_pension, set_pension_on_holder, delete_savings_interest]
)
def test_cores_own_simulation_calculates_the_tax_again(change):
    """Core's YAML test runner builds core's simulation, which does not forget
    shared calculations when its inputs change. So it must keep none."""
    system = Simulation(situation=means_tested_claims()).tax_benefit_system
    sim = SimulationBuilder().build_from_dict(system, means_tested_claims())
    assert not isinstance(sim, Simulation)
    before = tax_without_earnings(sim)
    np.testing.assert_array_equal(
        before, tax_without_earnings(Simulation(situation=means_tested_claims()))
    )
    change(sim)
    expected = Simulation(situation=means_tested_claims())
    change(expected)
    after = tax_without_earnings(sim)
    np.testing.assert_array_equal(after, tax_without_earnings(expected))
    assert (after != before).any()


def test_a_modifier_that_calculates_before_its_change_leaves_no_old_tax():
    def change(sim):
        sim.tax_benefit_system.neutralize_variable("savings_interest_income")

    def calculate_then_change(sim):
        assert tax_without_earnings(sim).any()
        change(sim)

    after, expected = (
        tax_without_earnings(
            Simulation(
                situation=means_tested_claims(),
                scenario=Scenario(simulation_modifier=modifier),
            )
        )
        for modifier in (calculate_then_change, change)
    )
    np.testing.assert_array_equal(after, expected)


@pytest.mark.parametrize(
    "separate",
    [lambda sim: sim.get_branch("higher_pension"), lambda sim: sim.clone()],
    ids=["branch", "clone"],
)
def test_a_copy_of_a_simulation_does_not_share_its_calculations(monkeypatch, separate):
    calculations = record_calculations(monkeypatch)
    sim = Simulation(situation=means_tested_claims())
    before = tax_without_earnings(sim)
    other = separate(sim)
    set_pension(other)
    assert tax_without_earnings(other)[2] > before[2]
    assert len(calculations) == 2
    # The other's change leaves this simulation's calculation in place.
    np.testing.assert_array_equal(tax_without_earnings(sim), before)
    assert len(calculations) == 2


def test_a_deep_copy_or_pickle_starts_without_shared_calculations():
    kept = SharedCalculations({"replacement": np.zeros(5)})
    assert copy.deepcopy(kept) == pickle.loads(pickle.dumps(kept)) == {}
    assert list(kept) == ["replacement"]


def holds_arrays(branch):
    """Core refers to a branch until the calculation that made it ends, so a
    released branch has to give up its arrays itself."""
    return any(population._holders for population in branch.populations.values())


def test_a_simulation_keeps_the_calculations_of_one_year(monkeypatch):
    calculations = record_calculations(monkeypatch)
    sim = Simulation(situation=means_tested_claims())
    tax_without_earnings(sim)
    (first,) = calculations
    assert holds_arrays(first)
    tax_without_earnings(sim, CLAIM_YEAR + 1)
    assert not holds_arrays(first)
    tax_without_earnings(sim, CLAIM_YEAR + 1)
    assert len(calculations) == 2


def test_dropping_an_inputs_calculated_years_releases_the_calculations(monkeypatch):
    calculations = record_calculations(monkeypatch)
    sim = Simulation(situation=means_tested_claims())
    tax_without_earnings(sim)
    drop_calculated_years(sim, ["employment_income"])
    assert [holds_arrays(branch) for branch in calculations] == [False]


def test_a_new_trace_releases_the_calculations_of_the_last(monkeypatch):
    calculations = record_calculations(monkeypatch)
    sim = Simulation(situation=means_tested_claims())
    for _ in range(2):
        sim.trace = True
        tax_without_earnings(sim)
        sim.trace = False
    assert [holds_arrays(branch) for branch in calculations] == [False, True]


def test_an_edit_to_a_result_does_not_reach_the_next_caller():
    sim = Simulation(situation=means_tested_claims())
    result = tax_without_earnings(sim)
    expected = result.copy()
    assert expected.any()
    result[:] = 0
    np.testing.assert_array_equal(tax_without_earnings(sim), expected)


def test_a_function_can_return_several_results():
    sim = Simulation(situation=means_tested_claims())
    inputs = {variable: np.zeros(5) for variable in ALL_EARNINGS}

    def tax_and_age(person, period):
        return {"tax": person(PRE_CHARGE_TAX, period)}, person("age", period)

    def ask():
        return person_variable_with_inputs(
            sim, periods.period(CLAIM_YEAR), inputs, tax_and_age
        )

    amounts, ages = ask()
    expected = amounts["tax"].copy()
    assert expected.any() and ages.any()
    amounts["tax"][:] = 0
    np.testing.assert_array_equal(ask()[0]["tax"], expected)


@pytest.mark.parametrize(
    "change",
    [
        lambda branch, interest: branch.set_input(
            "savings_interest_income", CLAIM_YEAR, interest
        ),
        lambda branch, interest: branch.delete_arrays("savings_interest_income"),
    ],
    ids=["set", "delete"],
)
def test_a_branch_whose_inputs_its_caller_changed_is_not_shared(monkeypatch, change):
    calculations = record_calculations(monkeypatch)
    sim = Simulation(situation=means_tested_claims())
    inputs = {variable: np.zeros(5) for variable in ALL_EARNINGS}

    def tax_after_change(person, period):
        change(person.simulation, np.zeros(5))
        return person(PRE_CHARGE_TAX, period)

    changed = person_variable_with_inputs(
        sim,
        periods.period(CLAIM_YEAR),
        inputs,
        tax_after_change,
        recalculate=(PRE_CHARGE_TAX,),
    )
    unchanged = tax_without_earnings(sim)
    assert len(calculations) == 2
    assert changed[2] == 0 < unchanged[2]
    # The first caller gave its branch up, arrays included.
    assert [holds_arrays(branch) for branch in calculations] == [False, True]


def test_a_couples_payroll_reports_do_not_repeat_the_calculation(monkeypatch):
    """The tax on each partner's other income is worked out on a branch that
    holds a property allowance choice of their own. Setting one partner's on
    the other's branch would make Core run the whole calculation again."""
    people = {
        "one": {
            "age": 58,
            "employment_income": 9_000,
            "employment_income_tax_paid": 600,
            "private_pension_income": 6_000,
        },
        "two": {
            "age": 58,
            "employment_income": 17_570,
            "employment_income_tax_paid": 800,
            "private_pension_income": 2_000,
            "property_income": 500,
            "property_rental_income": 500,
        },
    }
    sim = Simulation(
        situation={
            "people": {
                name: {
                    variable: {CLAIM_YEAR: value} for variable, value in amounts.items()
                }
                for name, amounts in people.items()
            },
            "benunits": {"couple": {"members": list(people)}},
            "households": {"home": {"members": list(people)}},
        }
    )
    runs = []
    run_formula = Simulation._run_formula

    def recorded_run_formula(simulation, variable, population, period):
        if simulation is sim:
            runs.append(variable.name)
        return run_formula(simulation, variable, population, period)

    monkeypatch.setattr(Simulation, "_run_formula", recorded_run_formula)
    sim.calculate("housing_benefit_applicable_income", CLAIM_YEAR)
    assert runs.count("housing_benefit_applicable_income") == 1


def test_a_callers_branch_of_the_same_name_stays():
    sim = Simulation(situation=means_tested_claims())
    before = tax_without_earnings(sim)
    mine = sim.get_branch("means_test_adjusted_inputs")
    np.testing.assert_array_equal(tax_without_earnings(sim), before)
    assert sim.branches == {"means_test_adjusted_inputs": mine}


def test_a_trace_sees_a_calculation_made_before_it_started():
    sim = Simulation(situation=means_tested_claims())
    tax_without_earnings(sim)
    sim.trace = True
    tax_without_earnings(sim)
    assert PRE_CHARGE_TAX in [node.name for node in sim.tracer.browse_trace()]


def test_a_calculation_that_fails_is_not_shared(monkeypatch):
    calculations = record_calculations(monkeypatch)
    sim = Simulation(situation=means_tested_claims())

    def fail(person, period):
        raise ValueError("no result")

    inputs = {variable: np.zeros(5) for variable in ALL_EARNINGS}
    with pytest.raises(ValueError, match="no result"):
        person_variable_with_inputs(
            sim,
            periods.period(CLAIM_YEAR),
            inputs,
            fail,
            recalculate=(PRE_CHARGE_TAX,),
        )
    assert sim.branches == {}
    tax_without_earnings(sim)
    assert len(calculations) == 2


# Each home is one benefit unit in one household, in 2026: its people's
# inputs, and whether they are married.
NARROWED_YEAR = 2026
EARNING_AND_OTHER_HOMES = {
    "worker_home": ({"worker": {"age": 40, "employment_income": 30_000}}, False),
    "trader_home": ({"trader": {"age": 45, "self_employment_income": 20_000}}, False),
    "pensioner_home": (
        {"pensioner": {"age": 70, "private_pension_income": 15_000}},
        False,
    ),
}
# Homes without earnings whose tax turns on something besides their own
# pay: the Child Benefit charge on dividends, and a pensioner landlord's
# property allowance and Marriage Allowance choices.
HOMES_WITH_CHOICES_AND_CHARGES = {
    "earning_parent_home": (
        {
            "earning_parent": {"age": 38, "employment_income": 70_000},
            "earning_parents_child": {"age": 5},
        },
        False,
    ),
    "investing_parent_home": (
        {
            "investing_parent": {"age": 45, "dividend_income": 70_000},
            "investing_parents_child": {"age": 7},
        },
        False,
    ),
    "pensioner_landlords_home": (
        {
            "pensioner_landlord": {
                "age": 70,
                "private_pension_income": 11_000,
                "property_income": 1_700,
                "property_rental_income": 2_000,
                "property_finance_costs": 100,
            },
            "pensioner_landlords_spouse": {
                "age": 68,
                "private_pension_income": 30_000,
            },
        },
        True,
    ),
}
BASIC_RATE_REFORM = {
    "gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2100-12-31": 0.20020042}
}


def homes_simulation(homes, reform=None, **supplied):
    """A simulation of ``homes``, with each person's ``supplied`` inputs
    (variable to amount, by person) added."""
    people, benunits, households = {}, {}, {}
    for home, (members, married) in homes.items():
        for name, inputs in members.items():
            people[name] = {
                variable: {NARROWED_YEAR: amount} for variable, amount in inputs.items()
            }
        benunits[f"{home}_family"] = {
            "members": list(members),
            "is_married": {NARROWED_YEAR: married},
        }
        households[home] = {"members": list(members)}
    for variable, amounts in supplied.items():
        for name, amount in amounts.items():
            people[name][variable] = {NARROWED_YEAR: amount}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


def households_held(simulation):
    """The households that each calculation ``simulation`` keeps holds."""
    kept = simulation.__dict__.get("_shared_calculations", {})
    return sorted(
        sorted(branch.populations["household"].ids) for branch in kept.values()
    )


def calculate_both_pension_credit_taxes(simulation):
    for variable in (
        "pension_credit_income_tax_without_employment_income",
        "pension_credit_income_tax_without_earnings",
    ):
        simulation.calculate(variable, NARROWED_YEAR)


def test_tax_without_earnings_holds_only_the_households_whose_inputs_change():
    simulation = homes_simulation(EARNING_AND_OTHER_HOMES)
    calculate_both_pension_credit_taxes(simulation)
    # Without employed earnings only the worker's inputs change, and without
    # any earnings the trader's too. The pensioner's stay as they are.
    assert households_held(simulation) == [
        ["trader_home", "worker_home"],
        ["worker_home"],
    ]


def test_a_supplied_tax_keeps_its_household_in_the_calculation():
    # The calculations work the tax out again, while the simulation keeps the
    # amount supplied, so the pensioner's tax differs between them.
    simulation = homes_simulation(
        EARNING_AND_OTHER_HOMES, **{PRE_CHARGE_TAX: {"pensioner": 1_000}}
    )
    calculate_both_pension_credit_taxes(simulation)
    held = households_held(simulation)
    assert len(held) == 2
    assert all("pensioner_home" in households for households in held)


def tax_and_part_without_capital():
    from policyengine_uk.variables.gov.dwp.legacy_means_test_uncounted_income_tax_without_earnings import (
        _tax_and_part_without_capital,
    )

    return _tax_and_part_without_capital


@pytest.mark.parametrize(
    "reform", [None, BASIC_RATE_REFORM], ids=["current law", "basic rate reform"]
)
@pytest.mark.parametrize(
    "output, recalculate",
    [
        (PRE_CHARGE_TAX, (PRE_CHARGE_TAX,)),
        ("tax and part without capital", (PRE_CHARGE_TAX,)),
        ("CB_HITC", (PRE_CHARGE_TAX, "legacy_means_test_income_tax")),
    ],
    ids=["income tax", "tax and part without capital", "Child Benefit charge"],
)
def test_households_left_out_get_the_simulations_own_values(
    monkeypatch, reform, output, recalculate
):
    from policyengine_uk.variables.gov.dwp.pension_credit import (
        pension_credit_earnings_income_tax as earnings_tax,
    )

    if output == "tax and part without capital":
        output = tax_and_part_without_capital()
    homes = {**EARNING_AND_OTHER_HOMES, **HOMES_WITH_CHOICES_AND_CHARGES}

    def without_earnings(simulation):
        count = simulation.populations["person"].count
        inputs = dict.fromkeys(
            EMPLOYED_EARNINGS + ("self_employment_income",), np.zeros(count)
        )
        return person_variable_with_inputs(
            simulation,
            periods.period(NARROWED_YEAR),
            inputs,
            output,
            recalculate=recalculate,
        )

    narrowed = without_earnings(homes_simulation(homes, reform))
    everyone = homes_simulation(homes, reform)
    # Every household counts as changed, so the calculation holds them all.
    monkeypatch.setattr(
        earnings_tax,
        "changed_households",
        lambda simulation, *arguments: np.ones(
            simulation.populations["person"].count, dtype=bool
        ),
        raising=False,
    )
    whole = without_earnings(everyone)
    if isinstance(whole, tuple):
        assert len(narrowed) == len(whole)
        for narrowed_part, whole_part in zip(narrowed, whole):
            np.testing.assert_array_equal(narrowed_part, whole_part)
    else:
        np.testing.assert_array_equal(narrowed, whole)
    charge = everyone.calculate("CB_HITC", NARROWED_YEAR)
    # The household left out of the calculation pays the charge.
    assert (
        charge[list(everyone.populations["person"].ids).index("investing_parent")] > 0
    )
