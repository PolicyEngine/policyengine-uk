"""Synthetic checks for the Scottish UC childcare deduction (SSI 2021/249)."""

import math
import warnings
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

CHILDCARE = "gov.local_authorities.scotland.council_tax_reduction.working_age.childcare"
ONE = f"{CHILDCARE}.universal_credit_maximum_one_child"
TWO = f"{CHILDCARE}.universal_credit_maximum_two_or_more_children"
UC_RATE = "gov.dwp.universal_credit.elements.childcare.coverage_rate"
UC_MAXIMUM = "gov.dwp.universal_credit.elements.childcare.cap"
CTR_RATE = f"{CHILDCARE}.universal_credit_costs_covered"
DEDUCTION = "council_tax_reduction_working_age_childcare_deduction"


def family_simulation(year, weekly_by_family, reform=None):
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
        benunits[f"family_{i}"] = {
            "members": members,
            "council_tax_reduction_working_age_has_universal_credit": {year: True},
            "uc_childcare_element": {year: sum(costs) * 52 * 0.85},
        }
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
def test_universal_credit_claims_had_no_deduction_before_april_2022(year):
    # SSI 2012/303 reg 28(1A) disapplied the childcare rule for an applicant
    # with an award of Universal Credit.
    assert deductions(year, FAMILIES) == pytest.approx([0, 0, 0], abs=0.01)


def test_june_limits_depend_on_children_with_charges_in_each_family():
    one = (88 * 175 + 278 * 258) * 52 / 366
    two = (88 * 300 + 278 * 442) * 52 / 366
    assert deductions(2023, FAMILIES) == pytest.approx([one, two, 0], abs=0.01)


def test_weekly_charges_round_half_a_penny_up():
    # Reg 78(3) step 4. Half-even rounding would give £200.62.
    expected = (88 * 175 + 278 * 200.63) * 52 / 366
    assert deduction(200.625) == pytest.approx(expected, abs=0.01)


def uc_deductions(year, families, reform=None, *, monthly_awards=None):
    """Deductions for families with yearly costs in pence, one per child.

    Universal Credit calculates each childcare element, unless
    ``monthly_awards`` supplies them in pence a month."""
    people, benunits, households = {}, {}, {}
    for i, costs in enumerate(families):
        members = [f"parent_{i}"] + [f"child_{i}_{j}" for j in range(len(costs))]
        people[members[0]] = {"age": {year: 35}}
        for child, pence in zip(members[1:], costs):
            people[child] = {
                "age": {year: 5},
                "childcare_expenses": {year: pence / 100},
            }
        benunits[f"family_{i}"] = {
            "members": members,
            "council_tax_reduction_working_age_has_universal_credit": {year: True},
            "uc_childcare_element_claimed": {year: True},
        }
        if monthly_awards is not None:
            award = monthly_awards[i] * 12 / 100
            benunits[f"family_{i}"]["uc_childcare_element"] = {year: award}
        households[f"home_{i}"] = {
            "members": members,
            "country": {year: "SCOTLAND"},
            "region": {year: "SCOTLAND"},
        }
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform).calculate(DEDUCTION, year)


def exact_weekly_pence(award, ctr_rate=Fraction(85, 100)):
    """Reg 78(3): yearly pence over the covered share and 52, halves up."""
    return math.floor(award / ctr_rate / 52 + Fraction(1, 2))


# Limits that never bind, so the deduction is 52 of the rounded weekly charges.
NO_LIMITS = {ONE: 1_000_000, TWO: 1_000_000}


@pytest.mark.parametrize(
    "costs, monthly, reform, expected",
    [
        # £17,260.32 / 0.85 / 52 = £390.50498. Covered costs of £17,260.321
        # would give £390.505, but the family supplies its award.
        ((1_015_313, 1_015_313), 143_836, {}, 390.50),
        # £8,853.48 / 0.85 / 52 = £200.30498, with costs of £200.305 a week.
        ((1_041_586,), 73_779, {}, 200.30),
        # A supplied £3,467.88 / (2/3) / 52 = £100.035.
        ((600_000,), 28_899, {CTR_RATE: 2 / 3}, 100.04),
        # Two-thirds of £6,632.32 / 0.85 / 52 = £100.034992.
        ((663_232,), None, {UC_RATE: 2 / 3}, 100.03),
        # Covered costs of £8,853.481 are below the £8,853.483 maximum.
        ((1_041_586,), None, {f"{UC_MAXIMUM}.1": 737.79025}, 200.31),
        # The same maximum binds: £8,853.483 / 0.85 / 52 = £200.305045.
        ((1_050_000,), None, {f"{UC_MAXIMUM}.1": 737.79025}, 200.31),
        # Covered costs equal the £8,849.061 maximum: £200.205 a week.
        ((1_041_066,), None, {f"{UC_MAXIMUM}.1": 737.42175}, 200.21),
        # £5,200.65 x 0.90 / 0.75 / 52 = £120.015.
        ((520_065,), None, {UC_RATE: 0.9, CTR_RATE: 0.75}, 120.02),
    ],
)
def test_weekly_charge_uses_the_award_universal_credit_pays(
    costs, monthly, reform, expected
):
    actual = uc_deductions(
        2024,
        [costs],
        {**NO_LIMITS, **reform},
        monthly_awards=None if monthly is None else [monthly],
    )
    assert actual[0] == pytest.approx(expected * 52, abs=0.01)


# Yearly costs that make the weekly charge an exact half penny at equal rates:
# 26 more than a multiple of 52 pence. The largest reach the UC maximum.
HALF_PENNIES = [(pence,) for pence in range(26, 2_600_000, 52 * 97)]


@pytest.mark.parametrize(
    "uc_rate, ctr_rate",
    [
        (Fraction(85, 100), Fraction(85, 100)),
        (Fraction(90, 100), Fraction(75, 100)),
        (Fraction(2, 3), Fraction(85, 100)),
    ],
)
@settings(max_examples=3, deadline=None, derandomize=True)
@given(
    families=st.lists(
        st.lists(st.integers(1, 3_000_000), min_size=1, max_size=3).map(tuple),
        min_size=100,
        max_size=200,
    )
)
def test_weekly_charges_match_exact_fractions(uc_rate, ctr_rate, families):
    families = families + HALF_PENNIES
    # The 2026 UC maxima, in pence a year.
    awards = [
        min(uc_rate * sum(costs), (107_109 if len(costs) == 1 else 183_616) * 12)
        for costs in families
    ]
    expected = [exact_weekly_pence(award, ctr_rate) for award in awards]
    reform = {**NO_LIMITS, UC_RATE: float(uc_rate), CTR_RATE: float(ctr_rate)}
    actual = np.round(uc_deductions(2026, families, reform) / 52 * 100)
    np.testing.assert_array_equal(actual, expected)


@settings(max_examples=3, deadline=None, derandomize=True)
@given(
    awards=st.lists(
        st.tuples(st.integers(1, 3_000_000), st.integers(0, 300_000)),
        min_size=100,
        max_size=200,
    )
)
def test_supplied_awards_match_exact_fractions_whatever_the_costs(awards):
    # Add awards within a penny of 85% of the costs.
    awards = awards + [
        (costs, round(costs * 0.85 / 12)) for (costs,) in HALF_PENNIES if costs < 10**6
    ]
    costs, monthly = zip(*awards)
    expected = [exact_weekly_pence(Fraction(award * 12)) for award in monthly]
    actual = uc_deductions(
        2026, [(cost,) for cost in costs], NO_LIMITS, monthly_awards=monthly
    )
    np.testing.assert_array_equal(np.round(actual / 52 * 100), expected)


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


@pytest.mark.parametrize(
    "path",
    [
        UC_RATE,
        "gov.hmrc.cgt.basic_rate",
        "gov.dwp.universal_credit.means_test.surplus_earnings_disregard",
    ],
)
def test_applying_july_override_still_requires_january_for_other_parameters(path):
    # The CGT basic rate is annualised with fiscal_year_blend. The surplus
    # earnings disregard preserves its calendar dates.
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
