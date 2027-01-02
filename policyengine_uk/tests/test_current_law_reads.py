"""How formulas, response helpers and dynamics read current law.

A simulation built with a reform compares with a current-law simulation. The
model reads it only through policyengine-core's declared calls
(``compares_with_current_law``, ``current_law``, ``supplied_current_law_value``,
``current_law_system`` and ``current_law_simulation``), not through the
deprecated ``baseline`` alias, so that:

1. the variables whose current-law values other formulas read are known: each
   declares ``current_law_read``;
2. a traced run reports, on each calculation, the current-law calls its formula
   made; and
3. a run given the values a finished current-law run calculated uses them, and
   does not calculate them again.
"""

import numpy as np
import pytest
from policyengine_core.simulations.current_law_values import (
    export_current_law_values,
)

from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.dynamics.progression import calculate_relative_income_change
from policyengine_uk.model_api import Scenario
from policyengine_uk.tests.test_behavioral_responses import (
    BASIC_RATE_RISE,
    LABOUR_SUPPLY_CASES,
    simulate_dynamics,
)
from policyengine_uk.tests.test_behavioral_responses import (
    YEAR as DYNAMICS_YEAR,
)
from policyengine_uk.tests.test_uc_tax_free_childcare_choice import (
    DEDUCTION,
    TAPER_CUT,
    couple_with_childcare,
)
from policyengine_uk.tests.test_uc_tax_free_childcare_choice import (
    YEAR as CHILDCARE_YEAR,
)
from policyengine_uk.tests.test_uc_tax_free_childcare_choice import (
    situation as childcare_situation,
)

YEAR = 2026

CURRENT_LAW_READS = {
    "universal_credit_pre_benefit_cap",
    "pension_credit",
    "in_receipt_of_guarantee_credit",
    "in_receipt_of_savings_credit_only",
    "salary_sacrifice_returned_to_income",
    "salary_sacrifice_broad_base_haircut",
    "salary_sacrifice_pension_ni_excess",
}

# The calls a formula may read current law with. A read of the deprecated
# alias is recorded as a call named "baseline".
DECLARED_CALLS = {
    "compares_with_current_law",
    "current_law",
    "current_law_simulation",
    "current_law_system",
    "supplied_current_law_value",
}


def from_2026(**changes):
    return {
        parameter: {"2026-01-01.2100-12-31": value}
        for parameter, value in changes.items()
    }


# Each reform switches on at least one formula that reads current law.
PENSION_CREDIT_FREEZE = "pension_credit_freeze"
EMPLOYER_NI_RATE_RISE = "employer_ni_main_rate_plus_1pp"
REFORMS = {
    "uc_taper_50": from_2026(
        **{"gov.dwp.universal_credit.means_test.reduction_rate": 0.5}
    ),
    PENSION_CREDIT_FREEZE: from_2026(**{"gov.contrib.freeze_pension_credit": True}),
    EMPLOYER_NI_RATE_RISE: from_2026(
        **{"gov.hmrc.national_insurance.class_1.employer_scale[1].rate": 0.16}
    ),
    "cgt_higher_rate_plus_4pp": from_2026(**{"gov.hmrc.cgt.higher_rate": 0.28}),
    "basic_rate_plus_2pp_with_labour_supply_responses": from_2026(
        **{
            "gov.hmrc.income_tax.rates.uk[0].rate": 0.22,
            "gov.simulation.labour_supply_responses.substitution_elasticity": 0.25,
            "gov.simulation.labour_supply_responses.income_elasticity": -0.05,
        }
    ),
}

# These ask whether the simulation compares with current law under any reform.
READERS_UNDER_EVERY_REFORM = [
    "uc_award_carries_deductions",
    "baseline_employer_cost",
    "employer_ni_fixed_employer_cost_change",
    "employment_income_behavioral_response",
    "relative_income_change",
    "relative_wage_change",
    "capital_gains_behavioural_response",
    "relative_capital_gains_retention_rate_change",
]
# These read the freeze parameter first.
READERS_UNDER_THE_FREEZE = [
    "pension_credit",
    "in_receipt_of_guarantee_credit",
    "in_receipt_of_savings_credit_only",
    "esa_income_eligible",
]

# The formulas here that make a subset of the reform simulation's households
# (utils.household_subset): the property allowance choice, the Marriage
# Allowance election, and the tax that pensioner Council Tax Reduction deducts:
# its limit compares only claims with pay beside other income, and its part on
# other income only claims with income that the scheme leaves out.
FORMULAS_SUBSETTING_THE_REFORM_SIMULATION = {
    "uses_property_allowance",
    "makes_marriage_allowance_election",
    "council_tax_reduction_income_tax_on_other_counted_income",
    "council_tax_reduction_tax_deduction",
}

# Families that make each formula read current-law values, not only ask
# whether the simulation compares: one claiming Universal Credit, one claiming
# Pension Credit, a couple whose claim to income-related ESA stays open, so
# that its eligibility depends on their Pension Credit, and a landlord choosing
# whether to use the property allowance, whose choice is worked out on a
# branch holding only their household.
FAMILIES = {
    "universal_credit": dict(
        adults=[dict(age=30, employment_income=6_000)],
        would_claim_uc=True,
        would_claim_pc=False,
    ),
    "pension_credit": dict(
        adults=[dict(age=70, private_pension_income=8_000)],
        would_claim_uc=False,
        would_claim_pc=True,
    ),
    "esa": dict(
        adults=[dict(age=55, esa_income_reported=5_000), dict(age=50)],
        would_claim_uc=False,
        would_claim_uc_at_legacy_closure=False,
    ),
    "landlord": dict(
        adults=[
            dict(
                age=70,
                property_rental_income=2_000,
                property_income=2_000,
                property_finance_costs=1_500,
                private_pension_income=33_500,
            )
        ],
        would_claim_uc=False,
        would_claim_pc=True,
    ),
}


def families_in_england():
    people, benunits, households = {}, {}, {}
    for name, family in FAMILIES.items():
        members = []
        for number, adult in enumerate(family["adults"]):
            member = f"{name}_adult_{number}"
            members.append(member)
            people[member] = {
                variable: {YEAR: value} for variable, value in adult.items()
            }
        benunits[name] = {
            "members": members,
            **{
                variable: {YEAR: value}
                for variable, value in family.items()
                if variable != "adults"
            },
        }
        households[name] = {"members": members, "country": {YEAR: "ENGLAND"}}
    return {"people": people, "benunits": benunits, "households": households}


def trace_nodes(simulation):
    """Every calculation the simulation and its branches traced."""
    waiting = list(simulation.tracer.trees)
    while waiting:
        node = waiting.pop()
        yield node
        waiting.extend(node.children)


def current_law_calls(node):
    return {call.call for call in node.current_law_calls}


def test_the_registered_current_law_reads():
    variables = CountryTaxBenefitSystem().variables
    assert {
        name for name, variable in variables.items() if variable.current_law_read
    } == CURRENT_LAW_READS


@pytest.mark.parametrize("reform", REFORMS)
def test_each_moved_reader_reports_declared_calls(reform):
    readers = list(READERS_UNDER_EVERY_REFORM)
    if reform == PENSION_CREDIT_FREEZE:
        readers += READERS_UNDER_THE_FREEZE
    simulation = Simulation(
        situation=families_in_england(), reform=REFORMS[reform], trace=True
    )
    for variable in [*readers, "household_net_income"]:
        simulation.calculate(variable, YEAR)

    reads_the_alias = set()
    reports_a_declared_call = set()
    employer_ni_comparisons_reading_pay = 0
    for node in trace_nodes(simulation):
        calls = current_law_calls(node)
        if "baseline" in calls:
            reads_the_alias.add(node.name)
        if node.formula_ran and calls & DECLARED_CALLS:
            reports_a_declared_call.add(node.name)
        if node.name == "employer_ni_fixed_employer_cost_change":
            employer_ni_comparisons_reading_pay += "employment_income_before_lsr" in {
                child.name for child in node.children
            }

    assert reads_the_alias & set(readers) == set()
    assert set(readers) - reports_a_declared_call == set()
    # The formula compares the two employer NI schedules first, so it reads
    # pay, and current law's salary sacrifice terms, only where a reform
    # changes the charge.
    assert (employer_ni_comparisons_reading_pay > 0) == (
        reform == EMPLOYER_NI_RATE_RISE
    )
    # A subset of the households (utils.household_subset) still reads the
    # current-law simulation it restricts through the alias, so only the
    # formulas that make one of the reform simulation may read it.
    assert reads_the_alias - FORMULAS_SUBSETTING_THE_REFORM_SIMULATION == set()


def test_a_supplied_current_law_award_is_used_without_calculating_it():
    case = childcare_situation(
        couple_with_childcare(58_000.0, name="new", **DEDUCTION),
        couple_with_childcare(40_000.0, name="existing", **DEDUCTION),
        couple_with_childcare(100_000.0, name="none", **DEDUCTION),
    )
    current = Simulation(situation=case)
    # A simulation without a reform holds a copy of itself, made before
    # anything was assigned, which compares with nothing: core exports values
    # only from such a simulation.
    values = export_current_law_values(current.current_law_simulation(), CHILDCARE_YEAR)

    reform = Simulation(situation=case, reform=TAPER_CUT, trace=True)
    reform.supply_current_law_values(values)
    carries_deductions = reform.calculate("uc_award_carries_deductions", CHILDCARE_YEAR)

    # As test_households_with_and_without_a_baseline_award_in_one_simulation
    # finds without supplied values.
    assert list(carries_deductions) == [False, True, True]
    # The formula asks for the supplied award and for no simulation to
    # calculate one with. The current-law simulation holding no award would not
    # show that: without a supplied award the formula calculates it on a
    # branch holding some of the households, and drops the branch.
    calls = set().union(
        *(
            current_law_calls(node)
            for node in trace_nodes(reform)
            if node.name == "uc_award_carries_deductions"
        )
    )
    assert calls == {"compares_with_current_law", "supplied_current_law_value"}
    award = reform.current_law_simulation().get_holder(
        "universal_credit_pre_benefit_cap"
    )
    assert list(award.get_known_periods()) == []


# What apply_dynamics returned for each case with the OBR assumptions on and the
# basic rate at 30%, and employment income after it, when the dynamics still
# read the deprecated alias. A later correction to a 2025 rule changes them too:
# then check that nothing else did, and record what simulate_dynamics returns.
RECORDED_DYNAMICS = {
    "parent with two children": {
        "employment_income": [19748.1171875, 0.0, 0.0],
        "progression": {
            "deriv_baseline": [0.3240000009536743],
            "deriv_scenario": [0.27900001406669617],
            "deriv_rel_change": [-0.13888883590698242],
            "deriv_abs_change": [-0.04499998688697815],
            "person_id": [0.0],
            "wage_gross": [13.333333015441895],
            "wage_baseline": [4.319999694824219],
            "wage_scenario": [3.7200000286102295],
            "wage_rel_change": [-0.13888883590698242],
            "wage_abs_change": [-0.5999996662139893],
            "income_baseline": [0.0],
            "income_scenario": [0.0],
            "income_rel_change": [-0.012471572495996952],
            "income_abs_change": [0.0],
            "income_elasticity": [-0.037],
            "substitution_elasticity": [0.094],
            "employment_income": [20000.0],
            "hours_per_week": [28.846153259277344],
            "substitution_response": [-261.11100146484375],
            "income_response": [9.228963928222656],
            "total_response": [-251.88203753662108],
            "substitution_response_ftes": [-0.010042730621251031],
            "income_response_ftes": [0.000354960143863804],
            "total_response_ftes": [-0.009687770477387227],
        },
    },
    "married couple with two children": {
        "employment_income": [24534.630859375, 17040.673828125, 0.0, 0.0],
        "progression": {
            "deriv_baseline": [0.7200000286102295, 0.7200000286102295],
            "deriv_scenario": [0.6200000047683716, 0.6200000047683716],
            "deriv_rel_change": [-0.1388888955116272, -0.1388888955116272],
            "deriv_abs_change": [-0.10000002384185791, -0.10000002384185791],
            "person_id": [0.0, 0.0],
            "wage_gross": [13.88888931274414, 15.0],
            "wage_baseline": [10.000000953674316, 10.800000190734863],
            "wage_scenario": [8.611111640930176, 9.300000190734863],
            "wage_rel_change": [-0.1388888955116272, -0.1388888955116272],
            "wage_abs_change": [-1.3888893127441406, -1.5],
            "income_baseline": [0.0, 0.0],
            "income_scenario": [0.0, 0.0],
            "income_rel_change": [-0.044371794909238815, -0.044371794909238815],
            "income_abs_change": [0.0, 0.0],
            "income_elasticity": [-0.05, -0.173],
            "substitution_elasticity": [0.15, 0.439],
            "employment_income": [25000.0, 18000.0],
            "hours_per_week": [34.61538314819336, 23.076923370361328],
            "substitution_response": [-520.8333618164062, -1097.5],
            "income_response": [55.46474609375, 138.17377166748045],
            "total_response": [-465.36861572265616, -959.3262283325196],
            "substitution_response_ftes": [-0.019230769467345622, -0.03752136799847638],
            "income_response_ftes": [0.0020479289997359118, 0.004723889689724814],
            "total_response_ftes": [-0.01718284046760971, -0.032797478308751564],
        },
    },
    "lone parent": {
        "employment_income": [11944.99609375, 0.0, 0.0],
        "progression": {
            "deriv_baseline": [0.39579999446868896],
            "deriv_scenario": [0.3765000104904175],
            "deriv_rel_change": [-0.048761963844299316],
            "deriv_abs_change": [-0.019299983978271484],
            "person_id": [0.0],
            "wage_gross": [15.0],
            "wage_baseline": [5.936999797821045],
            "wage_scenario": [5.647500038146973],
            "wage_rel_change": [-0.048761963844299316],
            "wage_abs_change": [-0.28949975967407227],
            "income_baseline": [0.0],
            "income_scenario": [0.0],
            "income_rel_change": [0.0],
            "income_abs_change": [0.0],
            "income_elasticity": [-0.037],
            "substitution_elasticity": [0.094],
            "employment_income": [12000.0],
            "hours_per_week": [15.384614944458008],
            "substitution_response": [-55.003494140625],
            "income_response": [-0.0],
            "total_response": [-55.003494140625],
            "substitution_response_ftes": [-0.001880461284340595],
            "income_response_ftes": [-0.0],
            "total_response_ftes": [-0.001880461284340595],
        },
    },
    "high earner": {
        "employment_income": [100274.953125],
        "progression": {
            "deriv_baseline": [0.3799999952316284],
            "deriv_scenario": [0.3799999952316284],
            "deriv_rel_change": [0.0],
            "deriv_abs_change": [0.0],
            "person_id": [0.0],
            "wage_gross": [45.45454406738281],
            "wage_baseline": [17.27272605895996],
            "wage_scenario": [17.27272605895996],
            "wage_rel_change": [0.0],
            "wage_abs_change": [0.0],
            "income_baseline": [0.0],
            "income_scenario": [0.0],
            "income_rel_change": [-0.05499041825532913],
            "income_abs_change": [0.0],
            "income_elasticity": [-0.05],
            "substitution_elasticity": [0.15],
            "employment_income": [100000.0],
            "hours_per_week": [42.30769348144531],
            "substitution_response": [0.0],
            "income_response": [274.952099609375],
            "total_response": [274.952099609375],
            "substitution_response_ftes": [0.0],
            "income_response_ftes": [0.0031020237739608687],
            "total_response_ftes": [0.0031020237739608687],
        },
    },
    "zero income and hours": {
        "employment_income": [0.0],
        "progression": {
            "deriv_baseline": [0.44999998807907104],
            "deriv_scenario": [0.44999998807907104],
            "deriv_rel_change": [0.0],
            "deriv_abs_change": [0.0],
            "person_id": [0.0],
            "wage_gross": [0.0],
            "wage_baseline": [0.0],
            "wage_scenario": [0.0],
            "wage_rel_change": [0.0],
            "wage_abs_change": [0.0],
            "income_baseline": [0.0],
            "income_scenario": [0.0],
            "income_rel_change": [0.0],
            "income_abs_change": [0.0],
            "income_elasticity": [-0.05],
            "substitution_elasticity": [0.15],
            "employment_income": [0.0],
            "hours_per_week": [0.0],
            "substitution_response": [0.0],
            "income_response": [-0.0],
            "total_response": [0.0],
            "substitution_response_ftes": [0.0],
            "income_response_ftes": [-0.0],
            "total_response_ftes": [0.0],
        },
    },
}


@pytest.mark.parametrize(
    "case",
    [case for case in LABOUR_SUPPLY_CASES if case["obr"]],
    ids=lambda case: case["name"],
)
def test_apply_dynamics_is_unchanged(case):
    recorded = RECORDED_DYNAMICS[case["name"]]
    simulation, dynamics = simulate_dynamics(case["situation"], True, BASIC_RATE_RISE)

    progression = dynamics.progression
    assert list(progression.columns) == list(recorded["progression"])
    for column, values in recorded["progression"].items():
        np.testing.assert_allclose(
            np.asarray(progression[column], dtype=float),
            values,
            rtol=1e-9,
            atol=1e-9,
            err_msg=column,
        )
    np.testing.assert_allclose(
        np.asarray(simulation.calculate("employment_income", DYNAMICS_YEAR)),
        recorded["employment_income"],
        rtol=1e-9,
        atol=1e-9,
    )


def test_relative_income_change_is_measured_against_current_law():
    # apply_dynamics hands its progression step an income change it has already
    # worked out, so test_apply_dynamics_is_unchanged never runs this one.
    situation = next(
        case["situation"]
        for case in LABOUR_SUPPLY_CASES
        if case["name"] == "high earner"
    )
    reform = Microsimulation(
        situation=situation, scenario=Scenario(parameter_changes=BASIC_RATE_RISE)
    )
    change = calculate_relative_income_change(
        reform, "household_net_income", DYNAMICS_YEAR
    )

    current_law = Microsimulation(situation=situation).calculate(
        "household_net_income", DYNAMICS_YEAR, map_to="person"
    )
    np.testing.assert_array_equal(change.baseline, np.asarray(current_law))
    assert (change.scenario < change.baseline).all()
    np.testing.assert_allclose(
        change.rel_change, change.scenario / change.baseline - 1, rtol=1e-4
    )
