"""Rises and falls in income that tax credits ignore.

Tax Credits Act 2002 s. 7(3) with SI 2002/2008 reg. 5: a rise of up to £2,500
(£5,000 in 2015-16) and a fall of up to £2,500. Households are made up and
every amount is worked out by hand.
"""

import pandas as pd
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset

REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
PREVIOUS = "tax_credits_previous_year_income"
RELEVANT = "tax_credits_relevant_income"
DISREGARD = "gov.dwp.tax_credits.means_test.income_change_disregard"


def simulate(families, year=2024, together=False, reform=None):
    """families: (adults' pay, previous year's income or None, unit inputs).

    Each adult works 30 hours and each family has a child of 8."""
    people, units, homes = {}, {}, {}
    everyone = []
    for i, (pays, previous, extra) in enumerate(families):
        adults = [f"adult{i}_{j}" for j in range(len(pays))]
        for name, pay in zip(adults, pays):
            people[name] = {
                "age": {year: 35},
                "is_claimant_or_partner": {year: True},
                "hours_worked": {year: 30 * 52},
                "employment_income": {year: pay},
            }
        for credit in ["working", "child"]:
            people[adults[0]][f"{credit}_tax_credit_reported"] = {year: 1}
        people[f"child{i}"] = {
            "age": {year: 8},
            "date_of_birth": {year: (year - 8) * 10_000 + 501},
        }
        members = [*adults, f"child{i}"]
        units[f"family{i}"] = {
            "members": members,
            "would_claim_uc": {year: False},
            **{name: {year: value} for name, value in extra.items()},
        }
        if previous is not None:
            units[f"family{i}"][PREVIOUS] = {year: previous}
        homes[f"home{i}"] = {
            "members": members,
            "region": {year: REGIONS[i % len(REGIONS)]},
        }
        everyone += members
    if together:
        homes = {"home": {"members": everyone}}
    return Simulation(
        situation={"people": people, "benunits": units, "households": homes},
        reform=reform,
    )


def test_household_in_the_issue():
    # A lone parent on £24,000, after £20,000, after £30,000 and with no
    # previous income given. The most is £2,435 + £2,500 + £1,015 = £5,950 of
    # Working Tax Credit and £545 + £3,455 = £4,000 of Child Tax Credit.
    simulation = simulate(
        [([24_000], 20_000, {}), ([24_000], 30_000, {}), ([24_000], None, {})]
    )
    assert simulation.calculate(RELEVANT, 2024).tolist() == [21_500, 26_500, 24_000]
    # £5,950 - 41% x (£21,500 - £7,955) = £396.55. Child Tax Credit is whole up
    # to £7,955 + £5,950 / 41% = £22,467.20.
    # £9,950 - 41% x (£26,500 - £7,955) = £2,346.55.
    # £9,950 - 41% x (£24,000 - £7,955) = £3,371.55.
    assert simulation.calculate("tax_credits", 2024).tolist() == pytest.approx(
        [4_396.55, 2_346.55, 3_371.55], abs=0.01
    )


def test_a_rise_of_5_000_pounds_in_2015_16():
    simulation = simulate([([20_000], 15_000, {}), ([20_000], None, {})], 2015)
    # The most is £4,780 + £3,325 = £8,105, and 41% of £15,000 - £6,420 comes
    # off: £3,517.80. Reading £20,000 takes off £2,050 more.
    assert simulation.calculate("tax_credits", 2015).tolist() == pytest.approx(
        [4_587.20, 2_537.20], abs=0.01
    )


@pytest.mark.parametrize("year", range(2015, 2025))
def test_limits_in_each_year_and_nation(year):
    rise = 5_000 if year == 2015 else 2_500
    now = 30_000
    cases = {
        now - rise - 1: now - rise,
        now - rise: now - rise,
        now - rise + 1: now - rise + 1,
        now: now,
        now + 2_499: now + 2_499,
        now + 2_500: now + 2_500,
        now + 2_501: now + 2_500,
        0: now - rise,
        # Not known, and an amount that can't be an income.
        -1: now,
        -500: now,
    }
    families = [([now], previous, {}) for previous in cases for _ in REGIONS]
    relevant = simulate(families, year).calculate(RELEVANT, year)
    assert relevant.tolist() == [x for x in cases.values() for _ in REGIONS]


def test_a_fall_to_nothing():
    simulation = simulate([([0], 20_000, {}), ([0], 1_000, {}), ([0], 0, {})])
    assert simulation.calculate(RELEVANT, 2024).tolist() == [2_500, 1_000, 0]


def test_a_couple_compares_joint_income_and_a_second_family_keeps_its_own():
    # £12,000 + £11,000 after £20,000: £20,500. The families that share the
    # home give no previous income, or their own.
    families = [
        ([12_000, 11_000], 20_000, {}),
        ([23_000], None, {}),
        ([9_000], 11_000, {}),
    ]
    simulation = simulate(families, together=True)
    assert simulation.calculate(RELEVANT, 2024).tolist() == [20_500, 23_000, 11_000]


def test_income_support_still_lifts_the_test():
    simulation = simulate([([24_000], 30_000, {"income_support": 1_000})])
    assert simulation.calculate("tax_credits_applicable_income", 2024)[0] == 0


def test_an_amount_given_for_one_year_does_not_reach_the_next():
    simulation = simulate([([24_000], 20_000, {})], 2022)
    assert simulation.calculate(RELEVANT, 2022)[0] == 21_500
    later = simulation.calculate("tax_credits_current_year_income", 2023)
    assert simulation.calculate(RELEVANT, 2023)[0] == later[0] > 0


def test_a_data_set_for_one_year_does_not_carry_the_amount_forward():
    data = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "employment_income": [24_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1], PREVIOUS: [20_000.0]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["LONDON"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "rent": [0.0],
                "council_tax": [0.0],
            }
        ),
        fiscal_year=2022,
    )
    simulation = Simulation(dataset=data)
    assert simulation.calculate(RELEVANT, 2022)[0] == 21_500
    current = simulation.calculate("tax_credits_current_year_income", 2023)[0]
    assert simulation.calculate(RELEVANT, 2023)[0] == current > 0


def test_an_amount_entered_for_two_years_counts_in_both():
    simulation = simulate([([24_000], None, {})], 2022)
    simulation.set_input(PREVIOUS, "year:2022:2", [20_000])
    for year in [2022, 2023]:
        now = simulation.calculate("tax_credits_current_year_income", year)[0]
        assert simulation.calculate(RELEVANT, year)[0] == pytest.approx(now - 2_500)


def test_childcare_for_two_year_olds_still_reads_the_current_year():
    simulation = simulate([([15_000], 30_000, {})])
    simulation.set_input("age", 2024, [35, 2])
    simulation.set_input("date_of_birth", 2024, [19890101, 20220101])
    assert simulation.calculate(RELEVANT, 2024)[0] == 17_500
    # Current income is below £16,190 while relevant income exceeds it.
    assert simulation.calculate(
        "meets_working_tax_credit_criteria_for_targeted_childcare_entitlement", 2024
    )[0]
    assert simulation.calculate("targeted_childcare_entitlement_eligible", 2024)[0]
    income = simulation.calculate("tax_credits_current_year_income", 2024)
    assert income[0] == 15_000


def test_claimant_pensions_before_the_fall_disregard():
    sim = simulate([([24_000], 30_000, {})] * 2)
    sim.set_input("personal_pension_contributions", 2024, [2_500, 0, 5_000, 0])
    assert sim.calculate(RELEVANT, 2024).tolist() == [24_000, 21_500]
    assert sim.calculate("tax_credits", 2024).tolist() == pytest.approx(
        [3_371.55, 4_396.55], abs=0.01
    )


def test_single_year_inside_a_longer_entry():
    sim = simulate([([24_000], None, {})])
    sim.set_input(PREVIOUS, "year:2022:3", [20_000])
    sim.set_input(PREVIOUS, 2023, [30_000])
    assert sim.calculate(PREVIOUS, 2023)[0] == 30_000
    assert sim.calculate(PREVIOUS, 2024)[0] == 20_000
    assert sim.calculate(RELEVANT, 2024)[0] == 21_500
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(4_396.55, abs=0.01)


@pytest.mark.parametrize(
    "pay, credit, payment",
    [
        (29_665, 34.76, 1_388.40),
        (29_686, 26.15, 1_388.40),
        (29_687, 0, 0),
        (29_700, 0, 0),
    ],
)
def test_daily_rates_at_the_scottish_payment_boundary(pay, credit, payment):
    # £4,004.05 less 41% of income above £22,483.79, taper rounded down.
    sim = simulate([([pay], 35_000, {})])
    sim.set_input("region", 2024, ["SCOTLAND"])
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(credit, abs=0.01)
    assert sim.calculate("child_tax_credit", 2024)[0] == pytest.approx(credit, abs=0.01)
    assert sim.calculate("scottish_child_payment", 2024)[1] == pytest.approx(
        payment, abs=0.01
    )


def test_minimum_can_increase_the_gain_beyond_the_taper():
    # £8,105 - 41% of (£21,154 - £6,420). Interest is below £300.
    sim = simulate([([26_154], 21_154, {}), ([26_154], None, {})], 2015)
    sim.set_input("savings_interest_income", 2015, [299, 0, 299, 0])
    assert sim.calculate("tax_credits", 2015).tolist() == pytest.approx(
        [2_064.06, 0], abs=0.01
    )
    sim = simulate([([32_200], 25_000, {}), ([29_700], 35_000, {})])
    sim.set_input("region", 2024, ["SCOTLAND", "NORTHERN_IRELAND"])
    assert sim.calculate("tax_credits", 2024).tolist() == pytest.approx(
        [1_034.55, 0], abs=0.01
    )
    assert sim.calculate("scottish_child_payment", 2024)[1] == pytest.approx(
        1_388.40, abs=0.01
    )


def test_a_reform_to_the_disregards():
    families = [([24_000], 15_000, {}), ([24_000], 40_000, {})]
    reform = {f"{DISREGARD}.rise": {"2024": 4_000}, f"{DISREGARD}.fall": {"2024": 0}}
    relevant = simulate(families, reform=reform).calculate(RELEVANT, 2024)
    assert relevant.tolist() == [20_000, 24_000]


def section_7_3(now, before, rise, fall):
    """The section's paragraphs (a) to (e) in turn."""
    if now > before:
        return before if now - before <= rise else now - rise
    if before > now:
        return before if before - now <= fall else now + fall
    return now


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    year=st.integers(2015, 2024),
    incomes=st.lists(
        st.tuples(
            st.integers(0, 60_000), st.none() | st.integers(-10, 60_000), st.booleans()
        ),
        min_size=20,
        max_size=60,
    ),
)
def test_drawn_families(year, incomes):
    families = [
        ([now // 2, now - now // 2] if couple else [now], before, {})
        for now, before, couple in incomes
    ]
    relevant = simulate(families, year).calculate(RELEVANT, year)
    rise = 5_000 if year == 2015 else 2_500
    assert relevant.tolist() == [
        now if before is None or before < 0 else section_7_3(now, before, rise, 2_500)
        for now, before, _ in incomes
    ]
