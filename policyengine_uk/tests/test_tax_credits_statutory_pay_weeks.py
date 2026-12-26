"""Weeks of statutory pay belong to the pay they were entered with (#3700).

SI 2002/2006 reg 4(1)(h) leaves out £100 of maternity or paternity pay for each
week of it. Households are made up, and expected amounts are worked by hand.
"""

import pytest
from policyengine_uk import Simulation

INCOME = "tax_credits_current_year_income"
COUNTED = "tax_credits_statutory_parental_pay"
MATERNITY = "statutory_maternity_pay"
MATERNITY_WEEKS = "statutory_maternity_pay_weeks"


def simulate(*families):
    """Each family is a list of people, each with inputs by year."""
    people, units = {}, {}
    for i, family in enumerate(families):
        members = [f"person{i}_{j}" for j in range(len(family))]
        people.update(zip(members, family))
        units[f"unit{i}"] = {"members": members}
    return Simulation(
        situation={"people": people, "benunits": units, "households": units}
    )


def counted(sim, year, person=0):
    return float(sim.calculate(COUNTED, year)[person])


def estimate(pay, rate, most_weeks=39):
    """What counts with no weeks entered: flat-rate weeks are assumed."""
    return pay - 100 * min(pay / rate, most_weeks)


def test_weeks_entered_for_one_year_do_not_cover_the_next_years_new_pay():
    # One week in 2023-24, then 38 weeks at £180 in 2024-25. The estimate is
    # £6,840 - 100 x 6,840 / 184.03 = £3,123.21. By law it is 38 x £80.
    couple = [
        {"age": {2023: 35}, "employment_income": {2023: 15_000, 2024: 15_000}},
        {
            "age": {2023: 32},
            MATERNITY: {2023: 180, 2024: 6_840},
            MATERNITY_WEEKS: {2023: 1},
        },
    ]
    sim = simulate(couple)
    assert sim.calculate(INCOME, 2023)[0] == pytest.approx(15_080, abs=0.01)
    assert sim.calculate(INCOME, 2024)[0] == pytest.approx(18_123.21, abs=0.01)
    couple[1][MATERNITY_WEEKS][2024] = 38
    assert simulate(couple).calculate(INCOME, 2024)[0] == pytest.approx(18_040)


@pytest.mark.parametrize(
    "payment, weeks, most_weeks", [("maternity", 30, 39), ("paternity", 1, 2)]
)
def test_weeks_stay_with_the_pay_they_were_entered_with(payment, weeks, most_weeks):
    # Pay and weeks for 2021 carry to 2022. New pay in 2023 has no weeks, and
    # carries to 2024 without any.
    name = f"statutory_{payment}_pay"
    pay = 120 * weeks
    person = {name: {2021: pay, 2023: 2 * pay}, f"{name}_weeks": {2021: weeks}}
    sim = simulate([person])
    assert counted(sim, 2021) == pytest.approx(20 * weeks, abs=0.01)
    carried = float(sim.calculate(name, 2022)[0])
    assert carried > pay
    assert counted(sim, 2022) == pytest.approx(carried - 100 * weeks, abs=0.01)
    for year, rate in ((2023, 172.48), (2024, 184.03)):
        later = float(sim.calculate(name, year)[0])
        assert counted(sim, year) == pytest.approx(
            estimate(later, rate, most_weeks), abs=0.01
        )


def test_the_latest_weeks_count_for_pay_that_carries():
    # 2024's pay is carried from 2022. Its weeks were corrected for 2023.
    person = {MATERNITY: {2022: 6_000}, MATERNITY_WEEKS: {2022: 39, 2023: 25}}
    sim = simulate([person])
    assert counted(sim, 2022) == pytest.approx(2_100, abs=0.01)
    for year in (2023, 2024):
        pay = float(sim.calculate(MATERNITY, year)[0])
        assert counted(sim, year) == pytest.approx(pay - 2_500, abs=0.01)


def test_weeks_entered_before_the_pay_do_not_count():
    person = {MATERNITY: {2024: 1_840.30}, MATERNITY_WEEKS: {2023: 2}}
    # Ten weeks at the flat rate of £184.03.
    assert counted(simulate([person]), 2024) == pytest.approx(840.30, abs=0.01)


def test_no_weeks_entered_as_nought_carry_with_the_pay():
    person = {MATERNITY: {2023: 500}, MATERNITY_WEEKS: {2023: 0}}
    sim = simulate([person])
    pay = float(sim.calculate(MATERNITY, 2024)[0])
    assert counted(sim, 2024) == pytest.approx(pay, abs=0.01)


@pytest.mark.parametrize("neighbour_weeks", [None, -1, 12])
def test_one_familys_weeks_do_not_change_anothers_result(neighbour_weeks):
    # Core stores -1 for everyone else when one person has weeks for a year.
    mother = {MATERNITY: {2023: 4_317.30}, MATERNITY_WEEKS: {2023: 39}}
    neighbour = {MATERNITY: {2023: 1_800}, MATERNITY_WEEKS: {2023: 10}}
    if neighbour_weeks is not None:
        neighbour[MATERNITY_WEEKS][2024] = neighbour_weeks
    alone = counted(simulate([mother]), 2024)
    pay = float(simulate([mother]).calculate(MATERNITY, 2024)[0])
    assert alone == pytest.approx(pay - 3_900, abs=0.01)
    assert counted(simulate([mother], [neighbour]), 2024) == alone
    assert counted(simulate([neighbour], [mother]), 2024, person=1) == alone


@pytest.mark.parametrize("change, keeps_weeks", [(0, True), (0.05, False), (-1, False)])
def test_carried_pay_can_be_set_again_with_one_persons_new_pay(change, keeps_weeks):
    # A caller who gives one person new pay sets the whole year's pay. The
    # second person's weeks stay if her pay, to the penny, is what it was.
    people = [
        [{MATERNITY: {2023: 3_000}, MATERNITY_WEEKS: {2023: 25}}],
        [{MATERNITY: {2023: 4_317.30}, MATERNITY_WEEKS: {2023: 39}}],
    ]
    pay = simulate(*people).calculate(MATERNITY, 2024)
    second = round(float(pay[1]), 2) + change
    sim = simulate(*people)
    sim.set_input(MATERNITY, 2024, [1_840.30, second])
    expected = second - 3_900 if keeps_weeks else estimate(second, 184.03)
    assert sim.calculate(COUNTED, 2024).tolist() == pytest.approx(
        [840.30, expected], abs=0.01
    )


def test_a_low_paid_mother_with_her_weeks_keeps_free_childcare():
    # 39 weeks at £110.70: £417.30 counts, so £15,417.30 is under the £16,190
    # limit. Without the weeks the estimate is £16,971.32, which is over it.
    year = 2024
    people = {
        "father": {
            "age": 35,
            "employment_income": 15_000,
            "hours_worked": 0,
            "child_tax_credit_reported": 1,
        },
        "mother": {"age": 32, "hours_worked": 0, MATERNITY: 4_317.30},
        "toddler": {"age": 2, "date_of_birth": 20220331},
        "baby": {"age": 0, "date_of_birth": 20240405},
    }
    results = {}
    for weeks in (-1, 39):
        people["mother"][MATERNITY_WEEKS] = weeks
        members = list(people)
        sim = Simulation(
            situation={
                "people": {
                    name: {key: {year: value} for key, value in facts.items()}
                    for name, facts in people.items()
                },
                "benunits": {
                    "family": {
                        "members": members,
                        "would_claim_uc": {year: False},
                        "would_claim_CTC": {year: True},
                        "would_claim_WTC": {year: False},
                    }
                },
                "households": {
                    "home": {
                        "members": members,
                        "region": {year: "LONDON"},
                        "tenure_type": {year: "OWNED_OUTRIGHT"},
                    }
                },
            }
        )
        results[weeks] = [
            float(sim.calculate(INCOME, year)[0]),
            float(sim.calculate("targeted_childcare_entitlement", year).sum()),
        ]
    assert results[39] == pytest.approx([15_417.30, 4_719.60], abs=0.01)
    assert results[-1] == pytest.approx([16_971.32, 0], abs=0.01)
