"""Synthetic checks for the Scottish UC childcare deduction (SSI 2021/249)."""

import warnings
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st
from policyengine_core.reforms import set_parameter

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils import dated_reforms
from policyengine_uk.utils.scenario import Scenario
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age.council_tax_reduction_working_age_childcare_deduction import (
    _weekly_uc_charges,
)

CHILDCARE = "gov.local_authorities.scotland.council_tax_reduction.working_age.childcare"
ONE = f"{CHILDCARE}.universal_credit_maximum_one_child"
TWO = f"{CHILDCARE}.universal_credit_maximum_two_or_more_children"
UC_RATE = "gov.dwp.universal_credit.elements.childcare.coverage_rate"
DEDUCTION = "council_tax_reduction_working_age_childcare_deduction"


def family_simulation(year, weekly_by_family, reform=None, *, calculate_element=False):
    """Build Scottish families with one cost per child."""
    people, benunits, households = {}, {}, {}
    for i, costs in enumerate(weekly_by_family):
        parent = f"parent_{i}"
        members = [parent]
        people[parent] = {"age": {year: 35}}
        for j, weekly in enumerate(costs):
            child = f"child_{i}_{j}"
            members.append(child)
            people[child] = {
                "age": {year: 5 + j},
                "childcare_expenses": {year: weekly * 52},
            }
        family = {
            "members": members,
            "council_tax_reduction_working_age_has_universal_credit": {year: True},
        }
        if calculate_element:
            family["uc_childcare_element_claimed"] = {year: True}
        else:
            family["uc_childcare_element"] = {year: sum(costs) * 52 * 0.85}
        benunits[f"family_{i}"] = family
        households[f"home_{i}"] = {
            "members": members,
            "country": {year: "SCOTLAND"},
            "region": {year: "SCOTLAND"},
        }
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


def deductions(year, weekly_by_family, reform=None):
    sim = family_simulation(year, weekly_by_family, reform)
    return sim.calculate(DEDUCTION, year)


def deduction(weekly, reform=None):
    return deductions(2023, [(weekly,)], reform)[0]


# Hold the number of children fixed. Only the number with charges varies.
FAMILIES = [(600, 0), (300, 300), (0, 0)]


@pytest.mark.parametrize("year", [2015, 2020, 2021])
def test_backdating_preserves_the_previous_model_limits(year):
    # Check the model's backdating convention from its first year, 2015.
    assert deductions(year, FAMILIES) == pytest.approx(
        [175 * 52, 300 * 52, 0], abs=0.01
    )


def test_june_limits_depend_on_children_with_charges_in_each_family():
    one = (88 * 175 + 278 * 258) * 52 / 366
    two = (88 * 300 + 278 * 442) * 52 / 366
    assert deductions(2023, FAMILIES) == pytest.approx([one, two, 0], abs=0.01)


def test_weekly_charges_round_half_a_penny_up():
    # Reg 78(3) step 4. Half-even rounding would give £200.62.
    expected = (88 * 175 + 278 * 200.63) * 52 / 366
    assert deduction(200.625) == pytest.approx(expected, abs=0.01)


def test_weekly_charges_match_decimal_half_up():
    # Every half penny through £600, plus £0.001 either side of every tie.
    penny = Decimal("0.01")
    offsets = [Decimal(s) for s in ("0.004", "0.005", "0.006", "0.010")]
    weekly = [pence * penny + offset for pence in range(60_000) for offset in offsets]
    expected = [float(w.quantize(penny, rounding=ROUND_HALF_UP)) for w in weekly]
    annual_expenses = np.array([float(w * 52) for w in weekly])
    element = (annual_expenses * 0.85).astype(np.float32)
    pence = np.round(annual_expenses * 100).astype(np.int64)
    np.testing.assert_array_equal(
        _weekly_uc_charges(element, pence, 0.85, 0.85), expected
    )


@pytest.mark.parametrize("children", [1, 2, 3])
def test_every_whole_penny_of_expenses_rounds_as_in_exact_arithmetic(children):
    # Core stores each child's expenses, and then the element, as float32.
    # £26,000 a year is above the highest limit, £497 a week.
    total = np.arange(2_600_001)
    rng = np.random.default_rng(children)
    cuts = np.sort((rng.random((children - 1, total.size)) * total).astype(int), axis=0)
    parts = np.diff(np.vstack([0 * total, cuts, total]), axis=0)
    stored = (parts / 100).astype(np.float32).astype(float).sum(axis=0)
    element = (stored * 0.85).astype(np.float32)
    # Weekly pence, halves up, in whole numbers.
    expected = (2 * total + 52) // 104
    actual = np.round(_weekly_uc_charges(element, total, 0.85, 0.85) * 100)
    np.testing.assert_array_equal(actual, expected)


def test_weekly_charges_do_not_round_up_two_float32_spacings_below_a_tie():
    # Both half-penny ties have exactly representable elements at different scales.
    pence = (np.array([11.875, 200.625]) * 52 * 100).astype(np.int64)
    elements = (pence * 0.85 / 100).astype(np.float32)
    step = np.spacing(elements)
    np.testing.assert_array_equal(
        _weekly_uc_charges(elements - step, pence, 0.85, 0.85), [11.88, 200.63]
    )
    np.testing.assert_array_equal(
        _weekly_uc_charges(elements - 2 * step, pence, 0.85, 0.85), [11.87, 200.62]
    )


@settings(max_examples=300, derandomize=True)
@given(
    expenses=st.lists(st.integers(1, 3_000_000), min_size=1, max_size=2),
    monthly=st.none() | st.integers(0, 300_000),
    rates=st.sampled_from([(85, 85), (90, 85), (90, 75)]),
)
@example(expenses=[1_041_588], monthly=73_779, rates=(85, 85))
@example(expenses=[1_560_000, 1_560_000], monthly=None, rates=(85, 85))
@example(expenses=[2_000_000], monthly=None, rates=(90, 85))
# Equal rates and annual expenses congruent to 26 modulo 52 give exact ties.
@example(expenses=[7_202], monthly=None, rates=(85, 85))
@example(expenses=[1_040_026, 520_000], monthly=None, rates=(85, 85))
# With the two rates reformed, these give 12,002.4 and 12,000.6 pence.
@example(expenses=[520_104], monthly=None, rates=(90, 75))
@example(expenses=[520_026], monthly=None, rates=(90, 75))
def test_weekly_charges_match_fraction_oracle(expenses, monthly, rates):
    # All inputs are in pence. Use the 2026 UC monthly maxima.
    uc, ctr = (Fraction(rate, 100) for rate in rates)
    cap = (107_109 if len(expenses) == 1 else 183_616) * 12
    award = min(uc * sum(expenses), cap) if monthly is None else monthly * 12
    weekly = award / ctr / 52
    expected = int(weekly + Fraction(1, 2))

    # Reproduce Core's separate float32 storage of expenses and the award.
    stored = np.array([amount / 100 for amount in expenses], dtype=np.float32)
    element = min(stored.sum(dtype=float) * float(uc), cap / 100)
    if monthly is not None:
        element = monthly * 12 / 100
    element = np.array([element], dtype=np.float32)
    pence = np.array([sum(expenses)], dtype=np.int64)
    actual = _weekly_uc_charges(element, pence, float(uc), float(ctr))
    assert actual[0] == expected / 100


def test_reformed_uc_and_ctr_rates_are_both_used_for_expense_derived_ties():
    # £5,200.65 × 0.90 / 0.75 / 52 = £120.015.
    reform = {UC_RATE: 0.9, f"{CHILDCARE}.universal_credit_costs_covered": 0.75}
    sim = family_simulation(2026, [(5_200.65 / 52,)], reform, calculate_element=True)
    assert sim.calculate(DEDUCTION, 2026)[0] == pytest.approx(120.02 * 52, abs=0.01)


@pytest.mark.parametrize("path, costs", [(ONE, (200,)), (TWO, (100, 100))])
@pytest.mark.parametrize("start", [None, "2023-03-31"])
def test_set_parameter_limit_in_force_on_1_april(path, costs, start):
    reform = set_parameter(path, 190, start=start)
    assert deductions(2023, [costs], reform)[0] == pytest.approx(190 * 52, abs=0.01)


@pytest.mark.parametrize("path, costs", [(ONE, (200,)), (TWO, (100, 100))])
def test_scenario_limit_for_all_periods(path, costs):
    sim = family_simulation(2023, [costs])
    Scenario(parameter_changes={path: 190}).apply(sim)
    assert sim.calculate(DEDUCTION, 2023)[0] == pytest.approx(190 * 52, abs=0.01)


def test_projected_april_rates_limit_the_deduction():
    index = system.parameters.gov.benefit_uprating_cpi
    growth = index("2027-04-01") / index("2026-04-01")
    expected = [290 * growth * 52, 497 * growth * 52, 0]
    assert deductions(2027, FAMILIES) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "period, year, expected",
    [
        # A single New Year's Day falls in the preceding Scottish financial year.
        ("2025-01-01", 2024, (364 * 275 + 400) * 52 / 365),
        ("2025-01-01", 2025, 280 * 52),
        # A dated January start covers the last 90 days of the Scottish year.
        ("2025-01-01.2100-12-31", 2024, (275 * 275 + 90 * 400) * 52 / 365),
        # A bare year in a reform dict runs from 6 April through 5 April.
        ("2025", 2024, 275 * 52),
        ("2025", 2025, (5 * 280 + 360 * 400) * 52 / 365),
        ("2025", 2026, (5 * 400 + 360 * 290) * 52 / 365),
        # Specify both dates for a reform covering exactly one Scottish year.
        ("2025-04-01.2026-03-31", 2025, 400 * 52),
        ("2025-04-01.2026-03-31", 2026, 290 * 52),
    ],
)
def test_reform_dates_determine_which_days_use_the_changed_limit(
    period, year, expected
):
    actual = deductions(year, [(600,)], reform={ONE: {period: 400}})
    assert actual[0] == pytest.approx(expected, abs=0.01)


def test_parameters_read_by_date_exist_and_keep_calendar_dates():
    for path in dated_reforms.PARAMETERS_READ_BY_DATE:
        assert system.parameters.get_child(path).metadata["preserve_calendar_dates"]


@pytest.mark.parametrize(
    "year, expected",
    [
        (2024, [(334 * 275 + 31 * 400) * 52 / 365, (334 * 471 + 31 * 500) * 52 / 365]),
        (2025, [280 * 52, 479 * 52]),
    ],
)
def test_january_override_applies_only_to_that_month(year, expected):
    reform = {ONE: {"2025-01": 400}, TWO: {"2025-01": 500}}
    with warnings.catch_warnings():
        warnings.simplefilter("error", dated_reforms.ReformPeriodWarning)
        actual = deductions(year, [(600,), (300, 300)], reform=reform)
    assert actual == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "year, expected",
    [(2022, (275 * 175 + 90 * 400) * 52 / 365), (2023, 400 * 52)],
)
def test_scalar_reform_starts_on_new_years_day_2023(year, expected):
    actual = deductions(year, [(600,)], reform={ONE: 400})
    assert actual[0] == pytest.approx(expected, abs=0.01)


@settings(max_examples=8, deadline=None, derandomize=True)
@given(weekly=st.integers(0, 500))
@example(weekly=0)
@example(weekly=100)
@example(weekly=175)
@example(weekly=258)
def test_uniform_charges_cannot_exceed_cost_or_either_period_limit(weekly):
    # Reg 42(4)(a) and SSI 2023/197 reg 2(2)(a). A single average cap
    # would allow too much for a weekly cost between £175 and £258.
    expected = (88 * min(weekly, 175) + 278 * min(weekly, 258)) * 52 / 366
    actual = deduction(weekly)
    assert 0 <= actual <= weekly * 52 + 0.01
    assert actual == pytest.approx(expected, abs=0.01)


def test_bounded_reform_changes_only_july():
    # July has 31 days. The June rate resumes on 1 August.
    actual = deduction(400, reform={ONE: {"2023-07-01.2023-07-31": 200}})
    expected = (88 * 175 + 31 * 200 + 247 * 258) * 52 / 366
    assert actual == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "path, costs, old, limit",
    [(ONE, (200,), 175, 180), (TWO, (200, 200), 300, 350)],
)
@pytest.mark.parametrize(
    "key, start, stop",
    [
        ("2023-07", "2023-07-01", "2023-07-31"),
        ("2023-06-15", "2023-06-15", "2023-06-15"),
        ("2023-07-01.2023-07-31", "2023-07-01", "2023-07-31"),
    ],
)
def test_applying_dated_limit_matches_construction(
    path, costs, old, limit, key, start, stop
):
    override = dated_reforms.LegacyOverride(path, key, limit)
    bounds = dated_reforms.legacy_override_bounds(override, system.parameters)
    assert tuple(map(str, bounds)) == (start, stop)

    # The June day replaces one of the 88 days at the old limit. In July
    # the costs are below the new limit for the other 247 days.
    weekly = sum(costs)
    if start == "2023-06-15":
        expected = (87 * old + limit + 278 * weekly) * 52 / 366
    else:
        expected = (88 * old + 31 * limit + 247 * weekly) * 52 / 366
    reform = {path: {key: limit}}
    constructed = deductions(2023, [costs], reform)[0]
    assert constructed == pytest.approx(expected, abs=0.01)

    sim = family_simulation(2023, [costs])
    Scenario.from_reform(reform).apply(sim)
    assert sim.calculate(DEDUCTION, 2023)[0] == constructed


@pytest.mark.parametrize("path", [UC_RATE, "gov.hmrc.cgt.basic_rate"])
def test_applying_july_override_still_requires_january_for_annual_parameters(path):
    # The CGT basic rate is annualised with fiscal_year_blend.
    sim = family_simulation(2023, [(200,)])
    with pytest.raises(ValueError, match="the key contains no 1 January annual value"):
        Scenario.from_reform({path: {"2023-07": 0.9}}).apply(sim)


@pytest.mark.parametrize(
    "path, old, june, april, last",
    [(ONE, 175, 258, 275, 290), (TWO, 300, 442, 471, 497)],
)
def test_weekly_rates_keep_their_dates_through_projection(path, old, june, april, last):
    cap = system.parameters.get_child(path)
    assert cap("2023-06-27") == old
    assert cap("2023-06-28") == cap("2024-03-31") == june
    assert cap("2024-04-01") == april
    assert cap("2027-03-31") == last
    index = system.parameters.gov.benefit_uprating_cpi
    growth = index("2027-04-01") / index("2026-04-01")
    assert cap("2027-04-01") == pytest.approx(last * growth)
