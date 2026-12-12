"""Properties of fiscal-year Housing Benefit accommodation date integration.

D1. No change, no segments: when none of the seven monetary parameters
    changes, one full-year segment gives the direct unsegmented award.
D2. Convex combination: the annual award is between the segment awards and
    equals their independently calculated elapsed-day-weighted mean.
D3. Bounds: with nonnegative eligible rent and non-dependant deductions,
    entitlement is between zero and eligible rent.
D4. Monotonicity: without the additional disregard, raising accommodation
    never lowers the annual award. With it, the award can fall, as the law
    intends: the additional disregard applies only where net earnings reach
    the standard, accommodation, childcare and additional amounts together
    (HB Regs 2006 Sch. 4 para. 17(1) and (3), as SI 2026/978 reg. 2 amends
    them; NI Sch. 5 para. 17 and SR 2026/157 reg. 2). At net earnings of
    1,149.20, standard 260 and no childcare, raising later accommodation from
    zero to one penny removes the 889.20 additional disregard, and the annual
    award falls from 10,400 to 10,110.22. A regression pins that case.
D5. Day count: 2026-27 has 182 days before 5 October and 183 from that
    date, totalling 365; inspect production segments, not just a calendar.

Routing the rent of specified or temporary accommodation, for generated
families with in_specified_or_temporary_accommodation (one or two adults, up
to four children, any tenure, rent, capital, earnings, region and reported
award, with or without a Universal Credit claim or a closed legacy benefit),
in 2025-26 to 2027-28:

R1. Universal Credit leaves the rent out: uc_housing_costs_element is nil
    (UC Regs 2013 Sch 1 paras 3(h), 3(i), 3A and 3B; NI: SR 2016/216 Sch 1
    paras 3(e), 3(ea), 4 and 4A).
R2. Housing Benefit eligibility doesn't depend on whether the family claims
    Universal Credit or DWP closed its legacy benefits (SI 2014/1230 regs
    6A(2), 8(3) and 46(2); NI: SR 2016/226 regs 4A(2), 6(3) and 47(2)): it
    equals the tenure and capital tests alone.
R3. With both awards, the Universal Credit cap reads Housing Benefit as nil
    (UC Regs 2013 reg 80(2A)): the reduction equals that of the same family
    with its Housing Benefit set to nil. The Housing Benefit cap makes no
    reduction (HB Regs 2006 reg 75F(1)(g)), so Housing Benefit equals its
    amount before the cap.
R5. Take-up: in a hand-entered situation, the status never changes
    would_claim_housing_benefit. With the status true, false or unset,
    take-up equals claims_all_entitled_benefits or a Housing Benefit report.
R6. No lost help with the claim: a family with the status and
    would_claim_housing_benefit that passes the tenure and capital tests
    (housing_benefit_eligible) never ends up with neither Housing Benefit
    nor a housing costs element, except where the Housing Benefit means test
    takes its entitlement to nil (housing_benefit_entitlement). The Housing
    Benefit cap can't take it to nil: it leaves the 50 pence weekly minimum.
R7. No help without the claim: a hand-entered family with the status that
    reports one of the seven means-tested benefits and no Housing Benefit,
    with take-up left to the formula, gets neither Housing Benefit nor a
    housing costs element, since it claims only what it reports and
    Universal Credit leaves the rent out.

Fixture-scale populations hold annual incomes, rent and circumstances
constant. The direct oracle implements the earnings cap, residual childcare
limit, additional earnings test, income floor, threshold and award floor
independently of the production helpers. It uses calendar dates independently
of the production weights. All seven rates, family shapes, negative net
earnings, permitted work, childcare and tax credits are exercised.
"""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_core.periods import period as make_period
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation
from policyengine_uk.system import system
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_applicable_income import (
    hb_income_before_deductions,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_applicable_income_disregard import (
    hb_segment_deductions,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_specified_or_temporary_accommodation_disregard import (
    hb_accommodation_segments,
)


PREFIX = (
    "gov.dwp.housing_benefit.means_test.income_disregard."
    "specified_or_temporary_accommodation"
)
RATES = {
    ("single", "younger"): 61.41,
    ("single", "older"): 77.73,
    ("lone_parent", "younger"): 61.41,
    ("lone_parent", "older"): 77.73,
    ("couple", "minors"): 97.33,
    ("couple", "younger"): 61.53,
    ("couple", "older"): 119.70,
}
AGES = {"minors": 17, "younger": 23, "older": 30}
TOLERANCE = 0.01
PROPERTY_SETTINGS = settings(
    max_examples=5,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)


def case(**overrides):
    result = dict(
        family="single",
        age="older",
        net=1_000,
        other=0,
        special=False,
        permitted=0,
        childcare=0,
        credits=0,
        worker=False,
        passported=False,
        rent=10_400,
        applicable=500,
        non_dep=0,
    )
    result.update(overrides)
    return result


@st.composite
def families(draw):
    family, age = draw(st.sampled_from(list(RATES)))
    return case(
        family=family,
        age=age,
        net=draw(st.integers(-1_000, 30_000)),
        other=draw(st.integers(0, 20_000)),
        special=draw(st.booleans()),
        permitted=draw(st.sampled_from([0, 520, 1_040, 1_300, 9_542])),
        childcare=draw(st.integers(0, 20_000)) if family == "lone_parent" else 0,
        credits=draw(st.integers(0, 5_000)),
        worker=draw(st.booleans()),
        rent=draw(st.integers(0, 30_000)),
        applicable=draw(st.integers(0, 15_000)),
        non_dep=draw(st.integers(0, 5_000)),
    )


EDGE_CASES = [case(family=family, age=age) for family, age in RATES]
EDGE_CASES += [
    case(net=-100, rent=0),
    case(net=30_000, rent=100),
    case(family="lone_parent", net=10_000, childcare=20_000, credits=500),
    case(net=1_149.20, worker=True),
    case(net=1_149.21, worker=True, permitted=520),
]
POPULATIONS = st.lists(families(), min_size=1, max_size=24)


def calculate(
    units, year=2026, rates=None, withdrawal_rate=None, minimum_weekly_amount=None
):
    people, benunits, households = {}, {}, {}
    for i, unit in enumerate(units):
        adults = 2 if unit["family"] == "couple" else 1
        children = int(unit["family"] == "lone_parent")
        members = []
        for j in range(adults + children):
            name = f"p{i}_{j}"
            gross = max(1, unit["net"]) if j == 0 else 0
            people[name] = {
                "age": {year: AGES[unit["age"]] if j < adults else 8},
                "is_claimant_or_partner": {year: j < adults},
                "employment_income": {year: gross},
                "income_tax_before_winter_fuel_payment_charge": {
                    year: gross - unit["net"] if j == 0 else 0
                },
                "national_insurance": {year: 0},
                "pension_contributions": {year: 0},
                "private_pension_income": {year: unit["other"] if j == 0 else 0},
                "childcare_expenses": {year: unit["childcare"] if j == 0 else 0},
            }
            members.append(name)
        inputs = {
            "housing_benefit_net_earnings": unit["net"],
            "housing_benefit_special_earnings_disregard_eligible": unit["special"],
            "housing_benefit_permitted_work_disregard": unit["permitted"],
            "meets_housing_benefit_additional_earnings_disregard_conditions": unit[
                "worker"
            ],
            "housing_benefit_applicable_amount": unit["applicable"],
            "benunit_rent": unit["rent"],
            "housing_benefit_non_dep_deductions": unit["non_dep"],
            "housing_benefit_meals_deduction": 0,
            "housing_benefit_tariff_income": 0,
            "LHA_eligible": False,
            "in_specified_or_temporary_accommodation": True,
            "housing_benefit_on_passporting_benefit": unit["passported"],
            "housing_benefit_pension_age_regulations_apply": False,
            "working_tax_credit": unit["credits"],
            "child_tax_credit": 0,
            "tax_credits": unit["credits"],
            "income_support": 0,
            "jsa_income": 0,
            "esa_income": 0,
        }
        benunits[f"b{i}"] = {
            "members": members,
            **{name: {year: value} for name, value in inputs.items()},
        }
        households[f"h{i}"] = {"members": members}
    situation = {"people": people, "benunits": benunits, "households": households}
    overrides = {
        f"{PREFIX}.{family}.{age}": {f"2026-10-05.{year + 1}-04-05": value}
        for (family, age), value in (rates or {}).items()
    }
    if withdrawal_rate is not None:
        overrides["gov.dwp.housing_benefit.means_test.withdrawal_rate"] = {
            f"{year}-01-01.{year}-12-31": withdrawal_rate
        }
    if minimum_weekly_amount is not None:
        overrides["gov.dwp.housing_benefit.minimum_weekly_amount"] = {
            f"{year}-01-01.{year}-12-31": minimum_weekly_amount
        }
    model = Reform.from_dict(overrides)(system) if overrides else system
    sim = Simulation(tax_benefit_system=model, situation=situation)
    return sim, np.asarray(
        sim.calculate("housing_benefit_entitlement", year), dtype=float
    )


def direct_award(unit, weekly, year=2026):
    """Independent complete award for a full, unweighted weekly rate."""

    def decimal(value):
        return Decimal(str(value))

    hb = system.parameters(year).gov.dwp.housing_benefit
    p = hb.means_test
    standard_rates = p.income_disregard
    earnings = decimal(unit["net"])
    net = max(0, earnings)
    credits = decimal(unit["credits"])
    lone_parent = unit["family"] == "lone_parent"
    selected = min(
        net,
        52
        * decimal(
            standard_rates.lone_parent
            if lone_parent
            else standard_rates.special
            if unit["special"]
            else standard_rates.couple
            if unit["family"] == "couple"
            else standard_rates.single
        ),
    )
    standard = (
        min(net, max(decimal(unit["permitted"]), selected if lone_parent else 0))
        if unit["permitted"] > 0
        else selected
    )
    accommodation = min(max(0, decimal(weekly) * 52), max(0, net - standard))
    cap = system.parameters(
        year
    ).gov.dwp.tax_credits.working_tax_credit.elements.childcare_1
    charges = min(decimal(unit["childcare"]), decimal(cap) * 52) if lone_parent else 0
    childcare = min(charges, max(0, net - standard - accommodation) + credits)
    additional = decimal(standard_rates.worker) * 52
    if not unit["worker"] or round(net * 100) < round(
        (standard + accommodation + childcare + additional) * 100
    ):
        additional = 0
    income = max(
        0,
        earnings
        + decimal(unit["other"])
        + credits
        - standard
        - accommodation
        - childcare
        - additional,
    )
    amount = max(
        Decimal(0),
        decimal(unit["rent"])
        - decimal(unit["non_dep"])
        - decimal(p.withdrawal_rate) * max(0, income - decimal(unit["applicable"])),
    )
    weekly_amount = (amount / 52).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return float(amount) if weekly_amount >= decimal(hb.minimum_weekly_amount) else 0


def segments(sim, year):
    return list(
        hb_accommodation_segments(
            sim.benunit, make_period(year), sim.tax_benefit_system.parameters
        )
    )


@PROPERTY_SETTINGS
@given(units=POPULATIONS)
@example(units=EDGE_CASES)
def test_d1_no_change_no_segments(units):
    sim, awards = calculate(units, year=2027)
    schedule = sim.tax_benefit_system.parameters.gov.dwp.housing_benefit.means_test.income_disregard.specified_or_temporary_accommodation
    for family, age in RATES:
        leaf = schedule.children[family].children[age]
        assert not any(
            "2027-04-06" < v.instant_str < "2028-04-06" for v in leaf.values_list
        )
    actual_segments = segments(sim, 2027)
    assert len(actual_segments) == 1
    assert actual_segments[0][1] == 1
    expected = [direct_award(u, RATES[u["family"], u["age"]], 2027) for u in units]
    np.testing.assert_allclose(awards, expected, atol=TOLERANCE, rtol=0)


@PROPERTY_SETTINGS
@given(units=POPULATIONS)
@example(units=EDGE_CASES)
def test_d2_convex_combination(units):
    _, awards = calculate(units)
    before_days = (date(2026, 10, 5) - date(2026, 4, 6)).days
    after_days = (date(2027, 4, 6) - date(2026, 10, 5)).days
    before = np.array([direct_award(u, 0) for u in units])
    after = np.array([direct_award(u, RATES[u["family"], u["age"]]) for u in units])
    expected = (before * before_days + after * after_days) / (before_days + after_days)
    np.testing.assert_allclose(awards, expected, atol=TOLERANCE, rtol=0)
    assert np.all(awards >= np.minimum(before, after) - TOLERANCE)
    assert np.all(awards <= np.maximum(before, after) + TOLERANCE)


def _exact_accommodation_taper_ties():
    # Each extra pound of earnings withdraws exactly 65p of extra rent.
    # Three rents per earnings level put a penny on either side of the tie.
    penny_offsets = (-1, 0, 1)
    cases = [
        (6_745 + n, Decimal(2_613 + 65 * n) / 100, False, Decimal(0), penny_offsets)
        for n in (0, 7, 100, 2_047, 4_096, 17_000)
    ]
    cases.extend(
        (earnings, Decimal(rent), True, Decimal(applicable), offsets)
        for earnings, rent, applicable, offsets in (
            # Exact nil withdrawal in the late segment. The old calculation
            # subtracted a small taper from the maximum before weighting.
            (13_954, "25.75", "6320.40", (0,)),
            # The old widened amount qualifies but overpays before weighting.
            (13_953, "4133.35", "0", (0,)),
            (13_954, "4134", "0", penny_offsets),
            (14_954, "4784", "0", penny_offsets),
            # The old annual amount was below the threshold, but the old
            # direct oracle's sequential subtraction put it above.
            (13_931, "4119.05", "0", (0,)),
        )
    )
    units, before, after = [], [], []
    for earnings, tie_rent, worker, applicable, offsets in cases:
        before_income = Decimal(earnings) - 52 * (
            10 + (Decimal("17.10") if worker else 0)
        )
        after_income = before_income - 52 * Decimal("119.70")
        for pennies in offsets:
            offset = Decimal(pennies) / 100
            rent = tie_rent + offset
            before_residual = max(
                0, rent - Decimal("0.65") * (before_income - applicable)
            )
            after_residual = rent - Decimal("0.65") * max(0, after_income - applicable)
            assert before_residual == 0
            if applicable:
                assert after_income == applicable
                assert after_residual == rent
            else:
                assert after_residual == Decimal("25.74") + offset
            weekly = (after_residual / 52).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            before.append(before_residual)
            after.append(after_residual if weekly >= Decimal("0.50") else 0)
            units.append(
                case(
                    family="couple",
                    age="older",
                    net=earnings,
                    worker=worker,
                    rent=float(rent),
                    applicable=float(applicable),
                )
            )
    return units, before, after


def test_d1_exact_accommodation_taper_ties():
    units, _, _ = _exact_accommodation_taper_ties()
    test_d1_no_change_no_segments.hypothesis.inner_test(units=units)


def test_d2_exact_accommodation_taper_ties():
    units, _, _ = _exact_accommodation_taper_ties()
    test_d2_convex_combination.hypothesis.inner_test(units=units)


@pytest.mark.parametrize("year", [2027, 2026])
def test_accommodation_exact_taper_tie_oracle(year):
    units, before, after = _exact_accommodation_taper_ties()
    assert [direct_award(unit, 0, year) for unit in units] == before
    expected = [float(amount) for amount in after]
    actual = [direct_award(unit, 119.70, year) for unit in units]
    np.testing.assert_allclose(actual, expected, atol=0.000001, rtol=0)


@pytest.mark.parametrize("year", [2027, 2026])
def test_accommodation_exact_taper_tie_awards(year):
    units, before, after = _exact_accommodation_taper_ties()
    share = Decimal(183) / 365 if year == 2026 else Decimal(1)
    if year == 2026:
        _, early_awards = calculate(units, year=year, rates={("couple", "older"): 0})
        np.testing.assert_array_equal(early_awards, before)
    expected = np.array([float(amount * share) for amount in after], dtype=np.float32)
    sim, _ = calculate(units, year=year)
    stored = sim.calculate("housing_benefit_entitlement", year)
    assert stored.dtype == np.float32
    # Check the £6,745/£26.13 tie separately as well as in the mixed vector.
    tie_index = 1
    _, isolated = calculate([units[tie_index]], year=year)
    np.testing.assert_array_equal(
        np.concatenate([stored, isolated]),
        np.append(expected, expected[tie_index]),
    )


@pytest.mark.parametrize("year", [2027, 2026])
def test_accommodation_fractional_disregard(year):
    # The ordinary standard amounts differ by family. Reform the scheduled
    # accommodation component so the total is £999 and just either side.
    units = [
        case(net=1_000, applicable=0, rent=26.39, family="couple"),
        case(net=1_000, applicable=0, rent=26.39),
        case(net=1_000, applicable=0, rent=26.39, age="younger"),
    ]
    totals = [Decimal(value) for value in ("999", "999.00000002", "998.99999998")]
    rates = {
        (unit["family"], unit["age"]): float((total - standard) / 52)
        for unit, total, standard in zip(units, totals, (520, 260, 260), strict=True)
    }
    sim, stored = calculate(units, year=year, rates=rates)
    share = Decimal(183) / 365 if year == 2026 else Decimal(1)
    expected = []
    for total in totals:
        residual = Decimal("26.39") - Decimal("0.65") * (1_000 - total)
        weekly = (residual / 52).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        expected.append(float(residual * share) if weekly >= Decimal("0.50") else 0)
    np.testing.assert_array_equal(stored, np.array(expected, dtype=np.float32))

    period = make_period(year)
    model = sim.tax_benefit_system
    formula = model.get_variable("housing_benefit_entitlement").get_formula(period)
    raw = formula(sim.benunit, period, model.parameters)
    # The two payable values share a storage bucket. Inspect the formula
    # before storage to verify that the fractional disregard still matters.
    assert raw[1] > raw[0]


def test_two_row_withdrawal_rate_broadcast():
    # Core accepts a list on the scalar parameter leaf. A two-row population
    # preserves the existing NumPy broadcast, including zero withdrawal.
    unit = case(net=0, other=1, applicable=0, rent=26.39)
    _, stored = calculate([unit, unit], withdrawal_rate=[0, 0.65])
    np.testing.assert_array_equal(stored, np.array([26.39, 25.74], dtype=np.float32))


def test_ambiguous_stored_income_uses_native_taper():
    # Both cent amounts encode as £202,000.015625. Picking the nearest
    # cent (£202,000.02) would leave £25.737 and refuse both awards.
    # Without that inference, the native withdrawal is £131,300 and
    # the £131,325.75 rent leaves £25.75.
    units = [
        case(net=0, other=income, applicable=0, rent=131_325.75)
        for income in (202_000.01, 202_000.02)
    ]
    sim, awards = calculate(units, year=2027)
    income = sim.calculate("housing_benefit_applicable_income", 2027)
    assert income.dtype == np.float32
    np.testing.assert_array_equal(income, 202_000.015625)
    np.testing.assert_array_equal(awards, [25.75, 25.75])


def test_fractional_weekly_minimum_reform():
    # A rounded weekly award must reach 51p to satisfy a 50.1p minimum.
    # The residuals after a £0.65 taper are £26.25, £26.26 and £26.27.
    units = [
        case(net=0, other=1, applicable=0, rent=rent) for rent in (26.90, 26.91, 26.92)
    ]
    _, awards = calculate(units, minimum_weekly_amount=0.501)
    np.testing.assert_allclose(awards, [0, 26.26, 26.27], atol=0.00001, rtol=0)


@PROPERTY_SETTINGS
@given(units=POPULATIONS)
@example(units=EDGE_CASES)
def test_d3_bounds(units):
    _, awards = calculate(units)
    assert np.all(awards >= 0)
    assert np.all(awards <= np.array([u["rent"] for u in units]) + TOLERANCE)


@PROPERTY_SETTINGS
@given(units=POPULATIONS, bump=st.integers(1, 100_000))
@example(units=EDGE_CASES, bump=100)
def test_d4_monotonicity_without_additional_disregard(units, bump):
    units = [{**u, "worker": False} for u in units]
    _, before = calculate(units)
    _, after = calculate(
        units, rates={key: value + bump / 100 for key, value in RATES.items()}
    )
    assert np.all(after >= before - TOLERANCE)


def test_d4_a_penny_of_accommodation_can_switch_off_the_additional_disregard():
    # Net earnings of 1,149.20 equal the 260 standard plus the 889.20
    # additional disregard, so the additional disregard applies with no
    # accommodation amount and stops applying with a penny of it. The later
    # rate is reformed to a penny a year so that only the threshold moves.
    unit = case(net=1_149.20, worker=True, applicable=0)
    _, before = calculate([unit], rates={key: 0 for key in RATES})
    _, after = calculate([unit], rates={key: 0.01 / 52 for key in RATES})
    assert before[0] == pytest.approx(10_400, abs=TOLERANCE)
    assert after[0] == pytest.approx(10_110.22, abs=TOLERANCE)
    # The later segment loses the whole additional disregard: its award is
    # 10,400 less the 65% taper on 1,149.20 - 260 - 0.01 = 889.19 of income.
    later = direct_award(unit, 0.01 / 52)
    assert later == pytest.approx(10_400 - 0.65 * 889.19, abs=TOLERANCE)
    before_days = (date(2026, 10, 5) - date(2026, 4, 6)).days
    after_days = (date(2027, 4, 6) - date(2026, 10, 5)).days
    expected = (direct_award(unit, 0) * before_days + later * after_days) / (
        before_days + after_days
    )
    assert after[0] == pytest.approx(expected, abs=TOLERANCE)


@PROPERTY_SETTINGS
@given(units=POPULATIONS)
@example(units=EDGE_CASES)
def test_d5_day_count(units):
    sim, _ = calculate(units)
    actual_segments = segments(sim, 2026)
    assert len(actual_segments) == 2
    days = [share * 365 for _, share in actual_segments]
    assert days == pytest.approx([182, 183], abs=1e-10)
    assert sum(days) == pytest.approx(365, abs=1e-10)
    np.testing.assert_array_equal(actual_segments[0][0], np.zeros(len(units)))
    np.testing.assert_allclose(
        actual_segments[1][0],
        [52 * RATES[u["family"], u["age"]] for u in units],
        atol=TOLERANCE,
        rtol=0,
    )


ROUTE_SETTINGS = settings(
    max_examples=10,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
ROUTE_YEARS = (2025, 2026, 2027)
ROUTE_REGIONS = ["LONDON", "NORTH_WEST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
ROUTE_TENURES = [
    "RENT_FROM_COUNCIL",
    "RENT_FROM_HA",
    "RENT_PRIVATELY",
    "OWNED_OUTRIGHT",
]


@st.composite
def accommodation_families(draw):
    # The draws lean towards renting families on low incomes with children,
    # so that most receive both awards and some reach the benefit cap.
    return dict(
        adults=draw(st.integers(1, 2)),
        children=draw(st.sampled_from([0, 1, 3, 4, 4, 5])),
        age=draw(st.sampled_from([22, 30, 30, 45, 63, 70])),
        region=draw(st.sampled_from(ROUTE_REGIONS)),
        tenure=draw(st.sampled_from(ROUTE_TENURES + ROUTE_TENURES[:2] * 2)),
        rent=draw(st.sampled_from([0, 4_000, 12_000, 12_000, 30_000])),
        capital=draw(st.sampled_from([0, 0, 0, 7_000, 15_999, 16_001, 30_000])),
        earnings=draw(st.sampled_from([0, 0, 6_000, 20_000])),
        hb_reported=draw(st.sampled_from([0, 5_000])),
        esa_reported=draw(st.sampled_from([0, 5_000])),
        wtc_reported=draw(st.sampled_from([0, 2_000])),
        would_claim_uc=draw(st.booleans()),
        claim_at_closure=draw(st.booleans()),
        claims_all=draw(st.booleans()),
    )


ROUTE_POPULATIONS = st.lists(accommodation_families(), min_size=1, max_size=12)


def accommodation_simulation(units, year, benunit_overrides=None, status=True):
    """One household per family, each in specified or temporary accommodation
    unless status is False. With status None, the situation leaves the input
    unset.

    benunit_overrides maps a benefit unit variable to a value every family
    receives as an input, in place of the formula. A family whose
    claims_all is None leaves claims_all_entitled_benefits to its formula.
    """
    people, benunits, households = {}, {}, {}
    for i, unit in enumerate(units):
        members = []
        for j in range(unit["adults"] + unit["children"]):
            name = f"r{i}_{j}"
            adult = j < unit["adults"]
            people[name] = {
                "age": {year: unit["age"] if adult else 6 + j},
                "employment_income": {year: unit["earnings"] if j == 0 else 0},
                "housing_benefit_reported": {
                    year: unit["hb_reported"] if j == 0 else 0
                },
                "esa_income_reported": {year: unit["esa_reported"] if j == 0 else 0},
                "working_tax_credit_reported": {
                    year: unit["wtc_reported"] if j == 0 else 0
                },
            }
            members.append(name)
        benunit = {
            "members": members,
            "would_claim_uc": {year: unit["would_claim_uc"]},
            "would_claim_uc_at_legacy_closure": {year: unit["claim_at_closure"]},
        }
        if status is not None:
            benunit["in_specified_or_temporary_accommodation"] = {year: status}
        if unit["claims_all"] is not None:
            benunit["claims_all_entitled_benefits"] = {year: unit["claims_all"]}
        for variable, value in (benunit_overrides or {}).items():
            benunit[variable] = {year: value}
        benunits[f"b{i}"] = benunit
        households[f"h{i}"] = {
            "members": list(members),
            "region": {year: unit["region"]},
            "tenure_type": {year: unit["tenure"]},
            "rent": {year: unit["rent"]},
            "savings": {year: unit["capital"]},
        }
    return Simulation(
        tax_benefit_system=system,
        situation=dict(people=people, benunits=benunits, households=households),
    )


@ROUTE_SETTINGS
@given(units=ROUTE_POPULATIONS, year=st.sampled_from(ROUTE_YEARS))
def test_r1_universal_credit_leaves_the_rent_out(units, year):
    sim = accommodation_simulation(units, year)
    np.testing.assert_array_equal(
        sim.calculate("uc_housing_costs_element", year), np.zeros(len(units))
    )


@ROUTE_SETTINGS
@given(units=ROUTE_POPULATIONS, year=st.sampled_from(ROUTE_YEARS))
def test_r2_eligibility_ignores_the_claim_and_the_closure(units, year):
    natural = accommodation_simulation(units, year)
    tenure_and_capital = natural.calculate("housing_benefit_eligible", year)
    # The tenure and capital tests, read from the same simulation.
    social = natural.populations["benunit"].any(
        natural.calculate("in_social_housing", year)
    )
    lha = natural.calculate("LHA_eligible", year)
    capital = natural.calculate("housing_benefit_assessable_capital", year)
    pension_regulations = natural.calculate(
        "housing_benefit_pension_age_regulations_apply", year
    )
    hb_capital = system.parameters(year).gov.dwp.housing_benefit.means_test.capital
    limit = np.where(
        pension_regulations,
        hb_capital.pension_age.limit,
        hb_capital.working_age.limit,
    )
    np.testing.assert_array_equal(
        tenure_and_capital, (social | lha) & (capital <= limit)
    )
    for claims in (False, True):
        for closed in (False, True):
            forced = accommodation_simulation(
                units,
                year,
                {
                    "claims_universal_credit": claims,
                    "legacy_benefits_closed": closed,
                },
            )
            np.testing.assert_array_equal(
                forced.calculate("housing_benefit_eligible", year),
                tenure_and_capital,
            )


@ROUTE_SETTINGS
@given(units=ROUTE_POPULATIONS, year=st.sampled_from(ROUTE_YEARS))
def test_r3_with_both_awards_only_the_universal_credit_cap_applies(units, year):
    sim = accommodation_simulation(units, year)
    uc = sim.calculate("universal_credit_pre_benefit_cap", year)
    hb = sim.calculate("housing_benefit_pre_benefit_cap", year)
    both = (uc > 0) & (hb > 0)
    without_hb = accommodation_simulation(
        units, year, {"housing_benefit_pre_benefit_cap": 0.0}
    )
    np.testing.assert_allclose(
        sim.calculate("uc_benefit_cap_reduction", year)[both],
        without_hb.calculate("uc_benefit_cap_reduction", year)[both],
        atol=TOLERANCE,
        rtol=0,
    )
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_benefit_cap_reduction", year)[both], 0
    )
    np.testing.assert_allclose(
        sim.calculate("housing_benefit", year)[both], hb[both], atol=TOLERANCE, rtol=0
    )


@ROUTE_SETTINGS
@given(units=ROUTE_POPULATIONS, year=st.sampled_from(ROUTE_YEARS))
def test_r5_the_status_never_changes_take_up(units, year):
    for status in (True, False, None):
        sim = accommodation_simulation(units, year, status=status)
        reported = (
            sim.populations["benunit"].sum(
                sim.calculate("housing_benefit_reported", year)
            )
            > 0
        )
        np.testing.assert_array_equal(
            sim.calculate("would_claim_housing_benefit", year),
            sim.calculate("claims_all_entitled_benefits", year) | reported,
        )


@ROUTE_SETTINGS
@given(units=ROUTE_POPULATIONS, year=st.sampled_from(ROUTE_YEARS))
def test_r6_an_eligible_family_that_claims_keeps_help_with_the_rent(units, year):
    sim = accommodation_simulation(units, year, {"would_claim_housing_benefit": True})
    eligible = sim.calculate("housing_benefit_eligible", year)
    # The one exception: the means test takes Housing Benefit to nil.
    means_tested = sim.calculate("housing_benefit_entitlement", year) > 0
    helped = (sim.calculate("housing_benefit", year) > 0) | (
        sim.calculate("uc_housing_costs_element", year) > 0
    )
    assert not np.any(eligible & means_tested & ~helped)


@ROUTE_SETTINGS
@given(units=ROUTE_POPULATIONS, year=st.sampled_from(ROUTE_YEARS))
def test_r7_a_family_that_reports_another_benefit_gets_no_help_with_the_rent(
    units, year
):
    # Each family reports income-related ESA or Working Tax Credit and no
    # Housing Benefit, and claims_all_entitled_benefits and
    # would_claim_housing_benefit follow their formulas.
    units = [
        {
            **unit,
            "hb_reported": 0,
            "claims_all": None,
            "esa_reported": unit["esa_reported"]
            or (0 if unit["wtc_reported"] else 5_000),
        }
        for unit in units
    ]
    sim = accommodation_simulation(units, year)
    np.testing.assert_array_equal(
        sim.calculate("would_claim_housing_benefit", year),
        np.zeros(len(units), dtype=bool),
    )
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit", year), np.zeros(len(units))
    )
    np.testing.assert_array_equal(
        sim.calculate("uc_housing_costs_element", year), np.zeros(len(units))
    )


@pytest.mark.parametrize(
    ("year", "payable_share"),
    [
        pytest.param(2026, 183 / 365, id="segmented"),
        pytest.param(2027, 1, id="full-year"),
    ],
)
def test_accommodation_minimum_rounds_before_weighting(year, payable_share):
    # The standard £260 disregard leaves £740 earnings. The later
    # accommodation disregard removes those earnings and leaves £505 other
    # income, £5 over the applicable amount. £29 rent less £3.25 taper is
    # £25.75, which rounds to 50p weekly and is paid at its original value.
    unit = case(other=505, rent=29)
    _, awards = calculate([unit], year=year)
    np.testing.assert_allclose(awards, [25.75 * payable_share], atol=0.00001, rtol=0)
    assert direct_award(unit, 0, year) == 0
    assert direct_award(unit, 77.73, year) == 25.75


@pytest.mark.parametrize(
    ("direction", "payable"),
    [
        pytest.param(0, False, id="binary64-predecessor"),
        pytest.param(25.74, True, id="binary64-tie"),
        pytest.param(np.inf, True, id="binary64-successor"),
    ],
)
def test_genuine_binary64_taper_boundary_before_storage(direction, payable):
    # £1 exact excess and £26 rent let a rate reform set the wide award to
    # any of the adjacent binary64 values. All three share one storage bucket.
    target = np.nextafter(np.float64(25.74), np.float64(direction))
    rate = float(26 - target)
    assert 26 - rate == target
    assert np.float32(target) == np.float32(25.74)
    # A passported neighbour retains nil annual income. Forcing either
    # row down the other's path would change one of their payability results.
    sim, _ = calculate(
        [
            case(net=0, other=1, rent=26, applicable=0),
            case(net=0, other=1, rent=25.74, applicable=0, passported=True),
            # £741 early excess exhausts the rent. The £740 of earnings
            # still counted then are disregarded in the later segment.
            case(net=1_000, other=1, rent=26, applicable=0),
        ],
        withdrawal_rate=rate,
    )
    weighted_disregard = np.float32((260 * 182 + 1_000 * 183) / 365)
    _assert_wide_rebuilt_income(
        sim,
        expected_annual=[1, 0, np.float32(1_001 - weighted_disregard)],
        expected_rebuilt=([1, 1, 741], [1, 1, 1]),
    )
    period = make_period(2026)
    parameters = sim.tax_benefit_system.parameters
    assert parameters(period).gov.dwp.housing_benefit.means_test.withdrawal_rate == rate
    variable = sim.tax_benefit_system.get_variable("housing_benefit_entitlement")
    raw = variable.get_formula(period)(sim.benunit, period, parameters)
    expected = (182 / 365 * target + 183 / 365 * target) if payable else 0
    # Weighting only the later share preserves the distinction between
    # the two payable binary64 inputs that the two-share sum loses.
    later_only = 183 / 365 * target if payable else 0
    assert raw.dtype == np.float64
    # The passported row pays the recovered nominal rent before storage.
    # Previously the raw award was the promoted float32 encoding instead.
    nominal_rent = float(Decimal("25.74"))
    weighted_tie = 182 / 365 * nominal_rent + 183 / 365 * nominal_rent
    tie = np.float32(nominal_rent)
    np.testing.assert_array_equal(raw, [expected, weighted_tie, later_only])
    # Core stores each payable pair in a single binary32 bucket.
    stored = sim.calculate("housing_benefit_entitlement", period)
    assert stored.dtype == np.float32
    np.testing.assert_array_equal(
        stored, [tie if payable else 0, tie, np.float32(later_only)]
    )


def _assert_wide_rebuilt_income(sim, expected_annual=1, expected_rebuilt=(1, 1)):
    period = make_period(2026)
    parameters = sim.tax_benefit_system.parameters
    annual = sim.calculate("housing_benefit_applicable_income", period)
    assert annual.dtype == np.float32
    np.testing.assert_array_equal(annual, expected_annual)
    retain = sim.calculate("housing_benefit_on_passporting_benefit", period)
    before = hb_income_before_deductions(sim.benunit, period, parameters)
    actual_segments = segments(sim, 2026)
    assert len(actual_segments) == 2
    for (accommodation, _), expected in zip(
        actual_segments, expected_rebuilt, strict=True
    ):
        # The first segment has integer rates of zero and the second has
        # fractional rates. Either dtype promotes binary32 on subtraction.
        assert np.result_type(annual, accommodation) == np.float64
        disregard, wtc, childcare = hb_segment_deductions(
            sim.benunit, period, parameters, accommodation
        )
        rebuilt = np.maximum(0, before - disregard - wtc - childcare)
        assert rebuilt.dtype == np.float64
        np.testing.assert_array_equal(rebuilt, expected)
        selected = np.where(retain, annual, rebuilt)
        assert selected.dtype == np.float64
        np.testing.assert_array_equal(
            selected, np.where(retain, expected_annual, expected)
        )


def test_zero_withdrawal_uses_stored_maximum_with_wide_income():
    tie = np.float32(25.74)
    rents = [
        np.nextafter(tie, np.float32(0)),
        tie,
        np.nextafter(tie, np.float32(np.inf)),
    ]
    sim, stored = calculate(
        [case(net=0, other=1, rent=float(rent), applicable=0) for rent in rents],
        withdrawal_rate=0,
    )
    _assert_wide_rebuilt_income(sim)
    np.testing.assert_array_equal(stored, [0, tie, rents[2]])
