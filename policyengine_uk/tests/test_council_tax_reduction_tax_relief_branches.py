"""Income that pensioner Council Tax Reduction leaves out cannot create a relief.

England SI 2012/2885 Sch 1 para 17(13), Wales WSI 2013/3029 Sch 1 para 11(13)
and Scotland SSI 2012/319 reg 31(12) disregard the tax payable on counted
income. Earnings are the top slice, as for Pension Credit. The person still has
the income that the scheme leaves out, so the tax on the rest keeps their actual
Personal Allowance, Marriage Allowance and Pension Tax Allowance test.
"""

import copy

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2027
VARIABLE = "council_tax_reduction_income_tax_on_other_counted_income"
DEDUCTION = "council_tax_reduction_tax_deduction"
TAX = "income_tax_before_winter_fuel_payment_charge"
BRANCH = "means_test_adjusted_inputs"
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


@pytest.mark.parametrize("region", ["NORTH_WEST", "WALES", "SCOTLAND"])
def test_ineligible_pta_does_not_change_the_actual_issue_award_or_net_income(region):
    """The allowance changes neither tax nor the award when income rules it out."""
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
    """A £44 relief lowers tax by £44 and the award by £8.80, so net income rises £35.20."""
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
    """The reliefs held for the comparison never become inputs of the simulation."""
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
    """Supplied reliefs and tax stay in force on both sides of the comparison."""
    simulation = Simulation(situation=situation())
    values(simulation, VARIABLE)
    simulation.set_input(variable, YEAR, [supplied])
    simulation.drop_computed_arrays()
    assert values(simulation)[0] == pytest.approx(expected, abs=0.01)
    assert values(simulation, variable)[0] == pytest.approx(supplied, abs=0.01)
    assert simulation.branches == {}


def test_changed_sources_and_relief_inputs_match_fresh_calculations():
    """A calculation after set_input uses the new income and reliefs."""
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
    """The allowance is tapered away in 2027 and covers the tax in 2028.

    It does not apply in 2026 or 2030.
    """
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


def test_available_tax_ceiling_reaches_the_actual_scottish_ctr_award():
    """Only the £460.70 of tax payable comes off, even if a supplied share is more."""
    year = 2026
    case = {
        "private_pension_income": 15_000,
        "property_income": 100,
        "property_finance_costs": 100,
        "uses_property_allowance": False,
        "region": "SCOTLAND",
    }
    law = Simulation(situation=situation([case], years=(year,)))
    supplied = Simulation(situation=situation([case], years=(year,)))
    # The pension alone would bear £461.70. The other case keeps the model's
    # own calculation, which stops at the tax payable.
    supplied.set_input(VARIABLE, year, [461.70])
    assert values(law, TAX, year)[0] == pytest.approx(460.70, abs=0.01)
    assert values(law, year=year)[0] == pytest.approx(460.70, abs=0.01)
    assert 0 < values(law, "council_tax_reduction", year)[0] < 2_000
    for variable in (DEDUCTION, "council_tax_reduction"):
        assert values(supplied, variable, year) == pytest.approx(
            values(law, variable, year), abs=0.01
        )
    assert values(law, DEDUCTION, year)[0] == pytest.approx(460.70, abs=0.01)
    assert law.branches == supplied.branches == {}


def test_part_2_and_ordinary_claims_keep_their_own_rows():
    """Each claim gets the same result in a mixed batch as on its own."""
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


@pytest.mark.parametrize(
    "case, variable, expected_tax, evaluations",
    [
        ({"state_pension": 13_036}, VARIABLE, 0, 0),
        # One evaluation gives the tax and the reliefs, the other the tax
        # without the interest.
        (
            {"state_pension": 13_036, "savings_interest_income": 600},
            VARIABLE,
            93.20,
            2,
        ),
        # Pension Credit's tax without the wages is one more.
        (
            {
                "state_pension": 13_036,
                "employment_income": 600,
                "savings_interest_income": 600,
            },
            VARIABLE,
            93.20,
            3,
        ),
        # The £600 pension share left out needs one more: the tax without it.
        # The reliefs and the tax with it are the two calculations above.
        (
            {
                "private_pension_income": 13_636,
                "part_2_capital_income": 600,
                "part_2_capital_income_in_private_pension": 600,
                "part_2_capital_value": 10_000,
            },
            DEDUCTION,
            93.20,
            3,
        ),
    ],
    ids=["nothing_left_out", "interest", "wages_and_interest", "pension_share"],
)
def test_number_of_times_each_comparison_evaluates_the_tax_formula(
    monkeypatch, case, variable, expected_tax, evaluations
):
    """The second calculation holds the reliefs, so reading them adds none."""
    simulation = Simulation(situation=situation([case]))
    values(simulation, TAX)
    formulas = simulation.tax_benefit_system.variables[TAX].formulas
    [(start, original)] = formulas.items()
    branches = []

    def evaluated(person, period, parameters):
        tax = original(person, period, parameters)
        branches.append(person.simulation.branch_name)
        return tax

    monkeypatch.setitem(formulas, start, evaluated)
    assert values(simulation, variable)[0] == pytest.approx(expected_tax, abs=0.01)
    assert len([name for name in branches if name.startswith(BRANCH)]) == evaluations
    assert simulation.branches == {}


@pytest.mark.parametrize("from_named_branch", [False, True])
def test_a_comparison_leaves_a_branch_of_the_same_name_alone(from_named_branch):
    parent = Simulation(situation=situation())
    existing = parent.get_branch(BRANCH)
    target = existing if from_named_branch else parent
    assert values(target)[0] == pytest.approx(93.20, abs=0.01)
    assert parent.branches == {BRANCH: existing}
    assert existing.branches == {}


@pytest.mark.parametrize("failing", [1, 2])
def test_a_failed_comparison_leaves_no_branch_or_input(monkeypatch, failing):
    """Either of the two tax calculations can fail."""
    simulation = Simulation(situation=situation())
    population_type = type(simulation.populations["person"])
    original = population_type.__call__
    original_inputs = list(simulation.input_variables)
    calls = []

    def fails(population, variable, *args, **kwargs):
        if variable == TAX and population.simulation.branch_name.startswith(BRANCH):
            calls.append(variable)
            if len(calls) == failing:
                raise RuntimeError("the tax calculation failed")
        return original(population, variable, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(population_type, "__call__", fails)
        with pytest.raises(RuntimeError, match="the tax calculation failed"):
            values(simulation)
    assert simulation.branches == {}
    assert simulation.input_variables == original_inputs
    assert values(simulation)[0] == pytest.approx(93.20, abs=0.01)
