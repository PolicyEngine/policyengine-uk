"""Statutory pay in the tax credit income test, SI 2002/2006 reg 4(1)(g), (h).

Households are made up, and every expected amount is worked out by hand.
"""

import pytest
from policyengine_uk import Simulation

INCOME = "tax_credits_current_year_income"


def simulate(*adults, year=2024, country="ENGLAND", children=1, reform=None, **unit):
    """One family: each adult is a dict of yearly inputs, then children of 8."""
    people = {
        f"adult{i}": {
            "age": {year: 35},
            **{k: v if isinstance(v, dict) else {year: v} for k, v in facts.items()},
        }
        for i, facts in enumerate(adults, 1)
    }
    for i in range(1, children + 1):
        people[f"child{i}"] = {
            "age": {year: 8},
            "date_of_birth": {year: (year - 8) * 10_000 + 405},
        }
    people["adult1"]["child_tax_credit_reported"] = {year: 1}
    members = list(people)
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": members,
                    "would_claim_uc": {year: False},
                    **{k: {year: v} for k, v in unit.items()},
                }
            },
            "households": {"home": {"members": members, "country": {year: country}}},
        },
        reform=reform,
    )


def income(*adults, year=2024, **options):
    return float(simulate(*adults, year=year, **options).calculate(INCOME, year)[0])


@pytest.mark.parametrize("year", range(2015, 2025))
@pytest.mark.parametrize(
    "country", ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
)
def test_sick_pay_counts_in_full(year, country):
    pay = {"employment_income": 20_000, "statutory_sick_pay": 1_000}
    assert income(pay, year=year, country=country) == pytest.approx(21_000)


def test_the_household_of_issue_3271():
    # £20,000 of pay, £1,000 of sick pay, less £100 of Payroll Giving. The
    # issue's £500 of pension contributions is regulation 3(7)(c), apart.
    pay = {
        "employment_income": 20_000,
        "statutory_sick_pay": 1_000,
        "payroll_giving": 100,
    }
    assert income(pay) == pytest.approx(20_900)


def test_sick_pay_reduces_child_tax_credit():
    # 2024-25: £547.50 + £3,456.55 = £4,004.05 for a child born before 6 April 2017.
    # The threshold is £19,995 and the rate 41%. £20,000 of pay takes off
    # £2.05; with £1,000 of sick pay, 41% of £1,005 = £412.05.
    pay = {"employment_income": 20_000, "hours_worked": 0}
    plain = simulate(pay, would_claim_CTC=True)
    sick = simulate({**pay, "statutory_sick_pay": 1_000}, would_claim_CTC=True)
    name = "child_tax_credit"
    assert plain.calculate(name, 2024)[0] == pytest.approx(4_002.00, abs=0.01)
    assert sick.calculate(name, 2024)[0] == pytest.approx(3_592.00, abs=0.01)


@pytest.mark.parametrize(
    "year, rate",
    [
        (2015, 139.58),
        (2016, 139.58),
        (2017, 140.98),
        (2018, 145.18),
        (2019, 148.68),
        (2020, 151.20),
        (2021, 151.97),
        (2022, 156.66),
        (2023, 172.48),
        (2024, 184.03),
    ],
)
def test_ten_weeks_at_the_flat_rate(year, rate):
    # With no weeks given, ten weeks' pay is read as ten weeks.
    pay = {"statutory_maternity_pay": 10 * rate}
    assert income(pay, year=year) == pytest.approx(10 * (rate - 100), abs=0.01)


@pytest.mark.parametrize(
    "facts, counted",
    [
        # All 39 weeks at £184.03 are £7,177.17, less £3,900.
        ({"statutory_maternity_pay": 7_177.17}, 3_277.17),
        # More than that means some weeks above the flat rate: still 39 weeks.
        ({"statutory_maternity_pay": 9_000}, 5_100),
        # Two weeks of paternity pay: £368.06 - £200. At most two weeks.
        ({"statutory_paternity_pay": 368.06}, 168.06),
        ({"statutory_paternity_pay": 700}, 500),
        # Weeks given by the caller: 12 at £100 exactly, a penny more a week,
        # and £90 a week, which is all left out.
        ({"statutory_maternity_pay": 1_200, "statutory_maternity_pay_weeks": 12}, 0),
        (
            {"statutory_maternity_pay": 1_200.12, "statutory_maternity_pay_weeks": 12},
            0.12,
        ),
        ({"statutory_maternity_pay": 1_080, "statutory_maternity_pay_weeks": 12}, 0),
        # One payment below £100 a week does not reduce the other.
        (
            {
                "statutory_maternity_pay": 500,
                "statutory_maternity_pay_weeks": 10,
                "statutory_paternity_pay": 368.06,
            },
            168.06,
        ),
        # Nothing, and negative entries.
        ({"statutory_maternity_pay": 0, "statutory_paternity_pay": 0}, 0),
        ({"statutory_maternity_pay": -500}, 0),
        # Negative weeks mean not given: 500 - 100 x 500 / 184.03 = 228.31.
        (
            {"statutory_maternity_pay": 500, "statutory_maternity_pay_weeks": -3},
            228.31,
        ),
        ({"statutory_maternity_pay": 500, "statutory_maternity_pay_weeks": 0}, 500),
        # 39 weeks at £110.70, 90% of the £123 earnings limit: £10.70 a week.
        (
            {"statutory_maternity_pay": 4_317.30, "statutory_maternity_pay_weeks": 39},
            417.30,
        ),
        # Only the first 20 weeks fall in the year: 6 at £540 and 14 at
        # £184.03 are £5,816.42, less £2,000.
        (
            {"statutory_maternity_pay": 5_816.42, "statutory_maternity_pay_weeks": 20},
            3_816.42,
        ),
    ],
)
def test_parental_pay_above_100_pounds_a_week(facts, counted):
    total = income({"employment_income": 10_000, **facts})
    assert total == pytest.approx(10_000 + counted, abs=0.01)


@pytest.mark.parametrize("payment, weeks", [("maternity", 10), ("paternity", 2)])
def test_weeks_given_for_one_person_leave_others_estimated(payment, weeks):
    # Everyone has flat-rate pay, so £84.03 a week counts. One person says
    # so, a partner and another family don't.
    name = f"statutory_{payment}_pay"
    pay = {name: {2024: weeks * 184.03}}
    situation = {
        "people": {
            "a": {**pay, f"{name}_weeks": {2024: weeks}},
            "b": pay,
            "c": pay,
        },
        "benunits": {"one": {"members": ["a", "b"]}, "two": {"members": ["c"]}},
        "households": {"h1": {"members": ["a", "b"]}, "h2": {"members": ["c"]}},
    }
    counted = weeks * 84.03
    totals = Simulation(situation=situation).calculate(INCOME, 2024)
    assert totals.tolist() == pytest.approx([2 * counted, counted], abs=0.01)


def test_given_weeks_and_pay_stop_with_their_year():
    """One birth is paid for once in a household (#3286), and its weeks don't
    count against pay entered for the next year: ten weeks at £184.03 in
    2024-25, with no weeks given, are £1,840.30 - £1,000. The 30 weeks of the
    year before would leave nothing."""
    pay = {"statutory_maternity_pay": 3_000, "statutory_maternity_pay_weeks": 30}
    sim = simulate(pay, year=2023)
    assert [sim.calculate(INCOME, year)[0] for year in (2023, 2024)] == [0, 0]
    sim = simulate(
        {**pay, "statutory_maternity_pay": {2023: 3_000, 2024: 1_840.30}}, year=2023
    )
    assert sim.calculate(INCOME, 2024)[0] == pytest.approx(840.30, abs=0.01)


def test_a_couple_adds_both_and_a_child_does_not_count():
    # £12,000 + £15,000 + £1,000 of sick pay + (£368.06 - £200).
    mother = {"employment_income": 12_000, "statutory_sick_pay": 1_000}
    father = {"employment_income": 15_000, "statutory_paternity_pay": 368.06}
    sim = simulate(mother, father)
    assert sim.calculate(INCOME, 2024)[0] == pytest.approx(28_168.06, abs=0.01)

    year = 2024
    people = {
        "parent": {"age": {year: 40}, "employment_income": {year: 12_000}},
        "teenager": {"age": {year: 17}, "statutory_sick_pay": {year: 900}},
        "neighbour": {"age": {year: 30}, "statutory_sick_pay": {year: 700}},
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {"members": ["parent", "teenager"]},
                "other": {"members": ["neighbour"]},
            },
            "households": {"home": {"members": list(people)}},
        }
    )
    assert sim.calculate(INCOME, year).tolist() == pytest.approx([12_000, 700])


def test_the_300_pounds_for_other_income_does_not_cover_statutory_pay():
    # £200 of interest is within Step One's £300; sick pay is Step Two.
    pay = {"statutory_sick_pay": 150, "savings_interest_income": 200}
    assert income(pay) == pytest.approx(150)


def test_a_reform_of_the_weekly_amount():
    root = "gov.dwp.tax_credits.means_test.statutory_parental_pay"
    pay = {"statutory_maternity_pay": 1_840.30}
    # Ten weeks at £184.03, with £150 a week left out: £340.30.
    reform = {f"{root}.weekly_disregard": {"2024-01-01.2025-12-31": 150}}
    assert income(pay, reform=reform) == pytest.approx(340.30, abs=0.01)


def test_other_income_measures_are_unchanged():
    # Income tax already counted statutory pay in full: £14,000 less the
    # personal allowance of £12,570, at 20%.
    sim = simulate({"employment_income": 10_000, "statutory_maternity_pay": 4_000})
    assert sim.calculate("income_tax", 2024)[0] == pytest.approx(286, abs=0.01)
