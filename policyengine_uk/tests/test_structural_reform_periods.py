"""Structural reforms switched on by a parameter apply only in its years.

Issue #1800: a switch read once, when the simulation is built, applied to every
year or to none. The policy YAML tests name a reform class directly, so they
do not use the switches. These cases build a Simulation from a dictionary of
dated changes, or from the same changes as a Scenario, and check the years
inside and outside them.

At £80,000 and £0, the expanded Marriage Allowance transfers £1,260 (10% of
£12,570, rounded up to £10) and saves £252 at 20%. It is a tax reduction, so
the earner's taxable income stays the same.
"""

import copy
import math

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.model_api import YEAR, Person, Reform, Variable
from policyengine_uk.reforms.cps.marriage_tax_reforms import (
    create_expanded_ma_reform,
    expanded_ma_reform,
    marriage_neutral_it_reform,
)
from policyengine_uk.reforms.reforms import apply_period_aware_reform
from policyengine_uk.utils.scenario import Scenario


YEARS = (2025, 2026, 2027)
CPS = "gov.contrib.cps.marriage_tax_reforms"
EXPAND = f"{CPS}.expanded_ma.remove_income_condition"
MA_RATE = f"{CPS}.expanded_ma.ma_rate"
MA_CHILD_AGE = f"{CPS}.expanded_ma.max_child_age"
NEUTRAL = f"{CPS}.marriage_neutral_it.neutralise_income_tax"
HOUSEHOLD_HICBC = "gov.contrib.conservatives.cb_hitc_household"
SCP = "gov.contrib.scotland.scottish_child_payment.in_effect"
FY2026 = "2026-04-06.2027-04-05"


@pytest.fixture(params=("dict", "scenario"))
def route(request):
    return request.param


def annual(value, years=YEARS):
    return {year: value for year in years}


def construct(situation, changes=None, route="dict"):
    kwargs = {"situation": copy.deepcopy(situation)}
    if changes:
        if route == "dict":
            kwargs["reform"] = changes
        else:
            kwargs["scenario"] = Scenario.from_reform(changes)
    simulation = Simulation(**kwargs)
    assert simulation.default_input_period == 2025
    return simulation


def money(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def equals(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=0, atol=0.01)


def couple(earnings=(80_000, 0), child=False, region="LONDON", years=YEARS):
    people = {}
    for index, income in enumerate(earnings):
        people[f"person{index + 1}"] = {
            "age": {year: year - (1985 + index) for year in years},
            "date_of_birth": annual((1985 + index) * 10_000 + 1006, years),
            "employment_income": annual(income, years),
            "marital_status": annual("MARRIED", years),
            "would_claim_marriage_allowance": annual(True, years),
        }
    if child:
        people["child1"] = {
            "age": {year: year - 2015 for year in years},
            "date_of_birth": annual(20151006, years),
            "employment_income": annual(0, years),
            "marital_status": annual("SINGLE", years),
            "would_claim_scp": annual(True, years),
        }
    members = list(people)
    return {
        "people": people,
        "benunits": {
            "benunit": {
                "members": members,
                "is_married": annual(True, years),
                "would_claim_child_benefit": annual(True, years),
                "child_benefit_opts_out": annual(False, years),
            }
        },
        "households": {
            "household": {"members": members, "region": annual(region, years)}
        },
    }


def scp_family(year, age=0, region="SCOTLAND", takes_up=True):
    """A parent and child whose 6 October birthdays agree with their ages."""
    return {
        "people": {
            "person1": {
                "age": {year: 40},
                "date_of_birth": {year: (year - 40) * 10_000 + 1006},
            },
            "child1": {
                "age": {year: age},
                "date_of_birth": {year: (year - age) * 10_000 + 1006},
                "would_claim_scp": {year: takes_up},
            },
        },
        "benunits": {
            "benunit": {
                "members": ["person1", "child1"],
                # A declared qualifying award; SCP itself is not overridden.
                "universal_credit": {year: 5_000},
            }
        },
        "households": {
            "household": {"members": ["person1", "child1"], "region": {year: region}}
        },
    }


def test_future_expanded_ma_applies_only_inside_interval(route):
    """£12,570 x 10%, rounded up to £10, is £1,260, which saves £252."""
    simulation = construct(couple(), {EXPAND: {FY2026: True}}, route)
    for year in YEARS:
        active = year == 2026
        equals(
            money(simulation, "marriage_allowance", year), [1_260 if active else 0, 0]
        )
        # £19,432 less 20% of the allowance, a Step 6 tax reduction.
        equals(money(simulation, "income_tax", year), [19_180 if active else 19_432, 0])


def test_expanded_ma_child_limit_follows_calculation_period():
    changes = {
        EXPAND: {"2025-04-06.2028-04-05": True},
        MA_CHILD_AGE: {"2025": 5, "2026": 15, "2027": 5},
    }
    simulation = construct(couple(child=True), changes)
    for year in YEARS:
        equals(
            money(simulation, "marriage_allowance", year),
            [1_260 if year == 2026 else 0, 0, 0],
        )


def test_expanded_ma_rate_only_later_change_preserves_off_year_statutory_cap(route):
    # Both spouses meet the statutory rate test at £40,000 and £0. A
    # rate-only reform must keep that test, rather than admit higher earners.
    simulation = construct(couple((40_000, 0)), {MA_RATE: {FY2026: 0.2}}, route)
    for year in YEARS:
        active = year == 2026
        # 20% of £12,570, rounded up to £10, is £2,520, which saves £504.
        equals(
            money(simulation, "marriage_allowance", year),
            [2_520 if active else 1_260, 0],
        )
        equals(
            money(simulation, "marriage_allowance_transferable_amount", year),
            [2_520 if active else 1_260] * 2,
        )
        equals(money(simulation, "income_tax", year), [4_982 if active else 5_234, 0])


def test_statutory_marriage_allowance_rate_alone_does_not_activate_cps():
    statutory = "gov.hmrc.income_tax.allowances.marriage_allowance.max"
    simulation = construct(couple(), {statutory: {FY2026: 0.0}})
    for year in YEARS:
        equals(money(simulation, "marriage_allowance", year), [0, 0])
        equals(money(simulation, "income_tax", year), [19_432, 0])


def test_marriage_neutral_income_tax_applies_only_inside_interval(route):
    simulation = construct(couple(), {NEUTRAL: {FY2026: True}}, route)
    for year in YEARS:
        active = year == 2026
        equals(
            money(simulation, "net_income", year),
            [40_000, 40_000] if active else [80_000, 0],
        )
        # Each spouse pays (40,000 - 12,570) x 20% = £5,486 after the split.
        equals(
            money(simulation, "income_tax", year),
            [5_486, 5_486] if active else [19_432, 0],
        )


def test_household_hicbc_applies_only_inside_interval(route):
    simulation = construct(
        couple((45_000, 45_000), child=True), {HOUSEHOLD_HICBC: {FY2026: True}}, route
    )
    for year in YEARS:
        child_benefit = float(money(simulation, "child_benefit", year).sum())
        assert child_benefit > 0
        # Neither earner reaches £60,000, but £90,000 together is over £80,000,
        # so the reform charges all of the Child Benefit, in whole pounds.
        expected = math.floor(round(child_benefit, 2)) if year == 2026 else 0
        assert money(simulation, "CB_HITC", year).sum() == pytest.approx(
            expected, abs=0.01
        )


def test_scp_activation_beyond_old_discovery_window(route):
    changes = {SCP: {"2035-04-06.2036-04-05": True}}
    for year in (2034, 2035, 2036):
        # Each independent household contains an explicitly dated under-one
        # child that year; no future DOB is assigned to an earlier year.
        simulation = construct(scp_family(year), changes, route)
        p = simulation.tax_benefit_system.parameters(year)
        weekly = (
            p.gov.contrib.scotland.scottish_child_payment.under_one
            if year == 2035
            else p.gov.social_security_scotland.scottish_child_payment.amount
        )
        equals(money(simulation, "scottish_child_payment", year), [0, 52 * weekly])


@pytest.mark.parametrize(
    "control", ("false", "age_one", "outside_scotland", "no_takeup")
)
def test_scp_off_age_location_and_takeup_controls(control):
    year = 2035
    changes = {SCP: {"2035-04-06.2036-04-05": control != "false"}}
    situation = scp_family(
        year,
        age=1 if control == "age_one" else 0,
        region="LONDON" if control == "outside_scotland" else "SCOTLAND",
        takes_up=control != "no_takeup",
    )
    simulation = construct(situation, changes)
    weekly = simulation.tax_benefit_system.parameters(
        year
    ).gov.social_security_scotland.scottish_child_payment.amount
    expected = 0 if control in ("outside_scotland", "no_takeup") else 52 * weekly
    equals(money(simulation, "scottish_child_payment", year), [0, expected])


def test_disjoint_true_false_true_intervals_restore_original_outputs():
    changes = {EXPAND: {"2025": True, "2026": False, "2027": True}}
    simulation = construct(couple(), changes)
    for year in YEARS:
        active = year != 2026
        equals(
            money(simulation, "marriage_allowance", year), [1_260 if active else 0, 0]
        )
        equals(money(simulation, "income_tax", year), [19_180 if active else 19_432, 0])


def test_reverse_query_order_baseline_instances_and_clones_are_isolated():
    simulation = construct(couple(), {EXPAND: {FY2026: True}})
    clone = simulation.clone()
    branch = simulation.get_branch("period_control", clone_system=True)
    for year in (2027, 2025, 2026):
        expected = [1_260 if year == 2026 else 0, 0]
        for item in (simulation, clone, branch):
            equals(money(item, "marriage_allowance", year), expected)
        equals(money(simulation.baseline, "marriage_allowance", year), [0, 0])
    fresh = construct(couple())
    equals(money(fresh, "marriage_allowance", 2026), [0, 0])
    # A branch's genuine user override stays branch-local.
    branch.set_input("employment_income", 2026, [60_000, 0])
    equals(money(simulation, "employment_income", 2026), [80_000, 0])
    equals(money(clone, "employment_income", 2026), [80_000, 0])


def test_independent_dated_switches_compose_without_losing_either():
    interval = "2027-04-06.2028-04-05"
    changes = {HOUSEHOLD_HICBC: {interval: True}, SCP: {interval: True}}
    for year in (2026, 2027, 2028):
        situation = couple(
            (45_000, 45_000), child=True, region="SCOTLAND", years=(year,)
        )
        situation["people"]["child1"].update(
            age={year: 0}, date_of_birth={year: year * 10_000 + 1006}
        )
        situation["benunits"]["benunit"]["universal_credit"] = {year: 5_000}
        simulation = construct(situation, changes)
        cb = float(money(simulation, "child_benefit", year).sum())
        expected_charge = math.floor(round(cb, 2)) if year == 2027 else 0
        assert money(simulation, "CB_HITC", year).sum() == pytest.approx(
            expected_charge, abs=0.01
        )
        p = simulation.tax_benefit_system.parameters(year)
        weekly = (
            p.gov.contrib.scotland.scottish_child_payment.under_one
            if year == 2027
            else p.gov.social_security_scotland.scottish_child_payment.amount
        )
        equals(money(simulation, "scottish_child_payment", year), [0, 0, 52 * weekly])


@pytest.mark.parametrize("kind", ("expanded_ma", "neutral"))
def test_direct_bypass_reform_interfaces_keep_their_existing_behavior(kind):
    reform = expanded_ma_reform if kind == "expanded_ma" else marriage_neutral_it_reform
    simulation = Simulation(situation=couple(), reform=reform)
    if kind == "expanded_ma":
        equals(money(simulation, "marriage_allowance", 2026), [1_260, 0])
        equals(money(simulation, "income_tax", 2026), [19_180, 0])
    else:
        equals(money(simulation, "net_income", 2026), [40_000, 40_000])
        equals(money(simulation, "income_tax", 2026), [5_486, 5_486])


@pytest.mark.parametrize(
    "history,expected",
    (
        ({"0000-01-01": False, "2026-01-01": True, "2027-01-01": None}, None),
        ({"0000-01-01": False, "2026-01-01": False}, False),
        ({"0000-01-01": False, "2026-01-01": True, "2027-01-01": False}, True),
    ),
    ids=("true_then_null_rejected", "all_false", "true_then_false_available"),
)
def test_structural_discovery_validates_complete_real_parameter_history(
    history, expected
):
    from policyengine_core.parameters import Parameter
    from policyengine_uk.reforms.reforms import finite_parameter_activation

    # A missing value is an error even where an earlier value is true.
    leaf = Parameter("structural_history_probe", data=history)
    assert [(entry.instant_str, entry.value) for entry in leaf.values_list] == sorted(
        history.items(), reverse=True
    )
    if expected is None:
        assert leaf._get_at_instant("2027-01-01") is None
        with pytest.raises(
            ValueError, match="^Structural reform parameter has no value at 2027-01-01$"
        ):
            finite_parameter_activation([leaf], lambda values: values[0])
    else:
        assert finite_parameter_activation([leaf], lambda values: values[0]) is expected


def share_sensitive_couple():
    """SHARE_COUPLE of test_marriage_allowance_cps_switch.py, in each year."""
    return {
        "people": {
            "recipient": {
                "age": annual(40),
                "employment_income": annual(40_000),
                "savings_interest_income": annual(9_000),
                "dividend_income": annual(1_570),
            },
            "partner": {"age": annual(40)},
        },
        "benunits": {
            "benunit": {
                "members": ["recipient", "partner"],
                "is_married": annual(True),
            }
        },
        "households": {"household": {"members": ["recipient", "partner"]}},
    }


@pytest.mark.parametrize(
    "construction_route, period_key",
    [
        pytest.param("dict", "2026", id="dict-year"),
        pytest.param("dict", "2026-01-01.2026-12-31", id="dict-calendar-interval"),
        pytest.param("scenario", "2026", id="scenario-year"),
        pytest.param(
            "scenario", "2026-01-01.2026-12-31", id="scenario-calendar-interval"
        ),
    ],
)
def test_expanded_ma_share_search_keeps_inactive_year_current_law(
    construction_route, period_key
):
    # Whether this recipient passes the statutory rate test turns on how their
    # reliefs are allocated, so the couple shows a leak that couple() cannot.
    situation = share_sensitive_couple()
    baseline = construct(situation)
    simulation = construct(situation, {EXPAND: {period_key: True}}, construction_route)
    direct_expansion = Simulation(
        situation=copy.deepcopy(situation), reform=expanded_ma_reform
    )
    variables = (
        "income_tax",
        "marriage_allowance",
        "marriage_allowance_reduction_at_stake",
        "marriage_allowance_transferable_amount",
    )
    # Ask for the active year first and return to it, so a stored result from
    # it would show in the other years.
    for year in (2026, 2025, 2027, 2026, 2025, 2027):
        actual = {name: money(simulation, name, year) for name in variables}
        control = direct_expansion if year == 2026 else baseline
        expected = {name: money(control, name, year) for name in variables}
        for name in variables:
            equals(actual[name], expected[name])
            equals(
                money(simulation.baseline, name, year),
                money(baseline, name, year),
            )
        if year == 2025:
            # Current law: £28,500 of pay and £8,500 of savings at 20%, £7,400,
            # before the £252 tax reduction.
            expected_recipient = (7_148, 1_260, 252, 1_260)
        elif year == 2026:
            # The reform's allocation of reliefs, at the 2026 dividend rates.
            expected_recipient = (7_124.025, 1_260, 0, 1_260)
        else:
            continue
        for name, value in zip(variables, expected_recipient):
            assert actual[name][0] == pytest.approx(value, abs=0.01)


def test_expanded_ma_transferable_amount_keeps_off_year_statutory_rate(route):
    """With a 5% statutory rate, off years transfer £630, not the reform's rate."""
    statutory = "gov.hmrc.income_tax.allowances.marriage_allowance.max"
    statutory_changes = {statutory: {"2025": 0.05, "2027": 0.05}}
    situation = couple((40_000, 0))
    unreformed = construct(situation)
    baseline = construct(situation, statutory_changes, route)
    simulation = construct(
        situation,
        {**statutory_changes, MA_RATE: {"2026": 0.2}},
        route,
    )
    for year in (2026, 2025, 2027, 2026, 2027, 2025):
        active = year == 2026
        equals(
            money(simulation, "marriage_allowance_transferable_amount", year),
            [2_520 if active else 630] * 2,
        )
        if not active:
            for name in ("marriage_allowance", "income_tax"):
                equals(money(simulation, name, year), money(baseline, name, year))
        for name in ("marriage_allowance_transferable_amount", "income_tax"):
            equals(
                money(simulation.baseline, name, year),
                money(unreformed, name, year),
            )


@pytest.mark.parametrize("rate", (0.2, 1.0), ids=("double-rate", "full-rate"))
def test_expanded_ma_rate_only_keeps_high_earner_income_condition(route, rate):
    """Changing only the rate cannot enable the separate CPS full transfer."""
    situation = couple()
    baseline = construct(situation)
    simulation = construct(situation, {MA_RATE: {"2026": rate}}, route)
    for year in (2026, 2025, 2027, 2026):
        np.testing.assert_array_equal(
            simulation.calculate("meets_marriage_allowance_income_conditions", year),
            [False, True],
        )
        np.testing.assert_array_equal(
            simulation.calculate("cps_uses_full_personal_allowance_transfer", year),
            [False, False],
        )
        equals(money(simulation, "cps_full_marriage_allowance", year), [0, 0])
        equals(money(simulation, "marriage_allowance", year), [0, 0])
        equals(
            money(simulation, "income_tax", year), money(baseline, "income_tax", year)
        )


def test_period_aware_reform_rejects_an_unrouted_existing_replacement():
    system = CountryTaxBenefitSystem()
    original_variables = system.variables.copy()
    # Every variable the expanded reform replaces except the transferable
    # amount, which would otherwise take the reform's rate in every year.
    routed_names = (
        "allowances",
        "marriage_allowance_tax_reduction",
        "meets_marriage_allowance_income_conditions",
        "marriage_allowance_reduction_at_stake",
        "income_tax_pre_charges",
        "income_tax_charges",
        "pension_contributions",
    )
    with pytest.raises(ValueError, match="marriage_allowance_transferable_amount"):
        apply_period_aware_reform(
            system,
            create_expanded_ma_reform(_parameter_driven=True),
            routed_names,
            lambda root, period: period.start.year == 2026,
        )
    assert system.variables.keys() == original_variables.keys()
    assert all(
        system.variables[name] is variable
        for name, variable in original_variables.items()
    )


def test_period_aware_reform_allows_a_new_helper_variable():
    class reform_helper(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Helper the reform adds"
        default_value = 123.0

    class marriage_allowance_transferable_amount(Variable):
        def formula(person, period):
            return person("reform_helper", period)

    class helper_reform(Reform):
        def apply(self):
            self.add_variable(reform_helper)
            self.update_variable(marriage_allowance_transferable_amount)

    class routed_reform(Reform):
        def apply(self):
            apply_period_aware_reform(
                self,
                helper_reform,
                ("marriage_allowance_transferable_amount",),
                lambda root, period: period.start.year == 2026,
            )

    situation = couple((40_000, 0))
    baseline = construct(situation)
    simulation = Simulation(situation=situation, reform=routed_reform)
    assert "reform_helper" not in baseline.tax_benefit_system.variables
    for year in (2026, 2025, 2027, 2026):
        expected = (
            [123, 123]
            if year == 2026
            else money(baseline, "marriage_allowance_transferable_amount", year)
        )
        equals(money(simulation, "reform_helper", year), [123, 123])
        equals(
            money(simulation, "marriage_allowance_transferable_amount", year), expected
        )


@pytest.mark.parametrize(
    "supplied_allowance", (None, 10_000), ids=("computed-pa", "supplied-pa")
)
def test_simultaneous_cps_reforms_keep_their_own_periods(route, supplied_allowance):
    years = (2025, 2026, 2027, 2028)
    situation = couple((20_000, 0), years=years)
    if supplied_allowance is not None:
        for person in situation["people"].values():
            person["personal_allowance"] = annual(supplied_allowance, years)
    baseline = construct(situation)
    simulation = construct(
        situation,
        {
            MA_RATE: {"2026": 0.2},
            NEUTRAL: {"2026-01-01.2027-12-31": True},
        },
        route,
    )
    for year in (2026, 2028, 2025, 2027, 2026, 2028):
        expanded = year == 2026
        neutral = year in (2026, 2027)
        np.testing.assert_array_equal(
            simulation.calculate("meets_expanded_ma_conditions", year), [expanded] * 2
        )
        np.testing.assert_array_equal(
            simulation.calculate("meets_ma_neutral_tax_conditions", year), [neutral] * 2
        )
        np.testing.assert_array_equal(
            simulation.calculate("cps_elects_to_split_income", year), [neutral] * 2
        )
        equals(
            money(simulation, "marriage_allowance_transferable_amount", year),
            [2_520 if expanded else 1_260] * 2,
        )
        if neutral:
            equals(money(simulation, "net_income", year), [10_000, 10_000])
            equals(money(simulation, "income_tax", year), [0, 0])
        else:
            assert money(baseline, "income_tax", year).sum() > 0
            for name in (
                "net_income",
                "adjusted_net_income",
                "allowances",
                "income_tax",
            ):
                equals(money(simulation, name, year), money(baseline, name, year))
        if supplied_allowance is not None:
            equals(
                money(simulation, "personal_allowance", year), [supplied_allowance] * 2
            )


def test_both_cps_switches_in_one_year_split_income_in_that_year_only():
    """With both switches on, a couple on £60,000 and £0 has £30,000 each.

    Each then pays (30,000 - 12,570) x 20% = £3,486. Giving up £1,260 of
    allowance would cost £252 and save £252, so neither spouse elects. In the
    other years the earner pays 37,700 x 20% + (60,000 - 50,270) x 40% =
    £11,432, and a higher-rate taxpayer cannot receive the allowance.
    """
    simulation = construct(
        couple((60_000, 0)), {EXPAND: {"2026": True}, NEUTRAL: {"2026": True}}
    )
    for year in (2026, 2025, 2027, 2026):
        active = year == 2026
        for name in (
            "meets_expanded_ma_conditions",
            "meets_ma_neutral_tax_conditions",
        ):
            np.testing.assert_array_equal(
                simulation.calculate(name, year), [active] * 2
            )
        equals(
            money(simulation, "net_income", year),
            [30_000, 30_000] if active else [60_000, 0],
        )
        equals(money(simulation, "marriage_allowance", year), [0, 0])
        equals(
            money(simulation, "income_tax", year),
            [3_486, 3_486] if active else [11_432, 0],
        )


def _whole_penny_error_situation():
    years = (2025, 2026, 2027, 2028)
    situation = couple((0, 0), years=years)
    for person in situation["people"].values():
        person["employment_income"] = annual(12.34, years)
        person["private_pension_income"] = annual(56.78, years)
        person["other_deductions"] = annual(0.12, years)
    return situation


@pytest.mark.parametrize("activation", ("dated", "parameter"))
def test_routed_compositions_keep_whole_penny_error_bounds(activation):
    from policyengine_core.parameters import ParameterNode
    from policyengine_core.periods import period as as_period

    from policyengine_uk.utils.income_tax_allocation import _held_error

    class composed_amount(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Controlled original whole-penny composition"
        adds = ["employment_income"]
        subtracts = ["other_deductions"]

    original = composed_amount

    class replacement(Reform):
        def apply(self):
            class composed_amount(Variable):
                adds = "error_bounds.parts"
                subtracts = ["other_deductions"]

            self.update_variable(composed_amount)

    def active(root, period):
        if activation == "parameter":
            return root(period).error_bounds.active
        return period.start.year in (2026, 2028)

    class setup(Reform):
        def apply(self):
            self.parameters.add_child(
                "error_bounds",
                ParameterNode(
                    "error_bounds",
                    data={
                        "active": {
                            "values": {
                                "2025-01-01": False,
                                "2026-01-01": True,
                                "2027-01-01": False,
                                "2028-01-01": True,
                            }
                        },
                        "parts": {
                            "values": {
                                "2025-01-01": ["private_pension_income"],
                                "2027-01-01": [
                                    "employment_income",
                                    "private_pension_income",
                                ],
                            }
                        },
                    },
                ),
            )
            self.add_variable(original)
            apply_period_aware_reform(self, replacement, ("composed_amount",), active)

    simulation = Simulation(situation=_whole_penny_error_situation(), reform=setup)
    person = simulation.populations["person"]
    expected = {2025: 12.22, 2026: 56.66, 2027: 12.22, 2028: 69.0}
    for year in (2026, 2025, 2028, 2027, 2026):
        period = as_period(year)
        actual = money(simulation, "composed_amount", year)
        np.testing.assert_allclose(actual, expected[year], atol=0.00001, rtol=0)
        income_tax = simulation.tax_benefit_system.parameters(
            period
        ).gov.hmrc.income_tax
        bound = _held_error(person, period, income_tax, "composed_amount", {})
        assert np.isfinite(bound).all()
        # The inputs are whole pence, so float32 moves either sum by less than
        # half a penny.
        assert (bound < 0.005).all()
        assert (np.abs(actual - expected[year]) <= bound + 1e-12).all()


def test_routed_unknown_dated_formulas_keep_conservative_error_bounds():
    from policyengine_core.parameters import ParameterNode
    from policyengine_core.periods import period as as_period

    from policyengine_uk.utils.income_tax_allocation import _held_error

    class formula_amount(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Controlled original amount before dated formulas"
        adds = ["employment_income"]

    original = formula_amount

    class replacement(Reform):
        def apply(self):
            class formula_amount(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR
                label = "Controlled unknown dated formula amount"

                def formula_2026(person, period):
                    return np.full(person.count, 7.0)

                def formula_2027(person, period):
                    return np.zeros(person.count)

                def formula_2028(person, period, parameters):
                    return np.full(person.count, parameters(period).error_bounds.amount)

            # A formula in place of a sum has no parts to bound.
            self.replace_variable(formula_amount)

    class setup(Reform):
        def apply(self):
            self.parameters.add_child(
                "error_bounds",
                ParameterNode(
                    "error_bounds",
                    data={"amount": {"values": {"2025-01-01": 9.0}}},
                ),
            )
            self.add_variable(original)
            apply_period_aware_reform(
                self,
                replacement,
                ("formula_amount",),
                lambda root, period: period.start.year >= 2026,
            )

    simulation = Simulation(situation=_whole_penny_error_situation(), reform=setup)
    person = simulation.populations["person"]
    for year, amount in ((2028, 9.0), (2027, 0.0), (2026, 7.0), (2025, 12.34)):
        equals(money(simulation, "formula_amount", year), [amount] * 2)
        if year == 2025:
            continue
        period = as_period(year)
        income_tax = simulation.tax_benefit_system.parameters(
            period
        ).gov.hmrc.income_tax
        bound = _held_error(person, period, income_tax, "formula_amount", {})
        if amount:
            assert np.isposinf(bound).all()
        else:
            np.testing.assert_array_equal(bound, [0.0, 0.0])

    # A supplied amount is still read in place of the formula.
    simulation.set_input("formula_amount", 2026, [7.89, 7.89])
    actual = money(simulation, "formula_amount", 2026)
    period = as_period(2026)
    income_tax = simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax
    bound = _held_error(person, period, income_tax, "formula_amount", {})
    assert np.isfinite(bound).all() and (bound < 0.005).all()
    assert (np.abs(actual - 7.89) <= bound + 1e-12).all()
