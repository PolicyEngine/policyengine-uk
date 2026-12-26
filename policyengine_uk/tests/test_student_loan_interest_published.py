"""Student loan interest rates against the rates charged each month (#3247).

The Student Loans Company publishes each plan's past rates by date:

- https://www.gov.uk/guidance/how-interest-is-calculated-plan-1
- https://www.gov.uk/guidance/how-interest-is-calculated-plan-2
- https://www.gov.uk/guidance/how-interest-is-calculated-postgraduate-loan
- https://www.gov.uk/guidance/how-interest-is-calculated-plan-5

The model's rate for a tax year is the average of the twelve months from April.
"""

from fractions import Fraction

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

# Plan 2: the first month of each rate, and the lowest and highest rate charged
# (per cent). The two are equal while a cap is below RPI.
PLAN_2_RATES = {
    "2014-09": (2.5, 5.5),
    "2015-09": (0.9, 3.9),
    "2016-09": (1.6, 4.6),
    "2017-09": (3.1, 6.1),
    "2018-09": (3.3, 6.3),
    "2019-09": (2.4, 5.4),
    "2020-09": (2.6, 5.6),
    "2021-07": (2.6, 5.3),
    "2021-09": (1.5, 4.2),
    "2021-10": (1.5, 4.1),
    "2022-01": (1.5, 4.4),
    "2022-03": (1.5, 4.5),
    "2022-09": (6.3, 6.3),
    "2022-12": (6.5, 6.5),
    "2023-03": (6.9, 6.9),
    "2023-06": (7.1, 7.1),
    "2023-09": (7.3, 7.3),
    "2023-12": (7.5, 7.5),
    "2024-01": (7.6, 7.6),
    "2024-03": (7.7, 7.7),
    "2024-04": (7.8, 7.8),
    "2024-06": (7.9, 7.9),
    "2024-08": (8.0, 8.0),
    "2024-09": (4.3, 7.3),
    "2025-09": (3.2, 6.2),
}
# Plans 1 and 4: the rate charged on the 6th of each month from April to March.
PLAN_1_RATES = {
    2015: [1.5] * 5 + [0.9] * 7,
    2016: [0.9] * 5 + [1.25] * 7,
    2017: [1.25] * 8 + [1.5] * 4,
    2018: [1.5] * 5 + [1.75] * 7,
    2019: [1.75] * 12,
    2020: [1.75] + [1.1] * 11,
    2021: [1.1] * 10 + [1.25, 1.5],
    2022: [1.5] * 5 + [2.75, 2.75, 3.25, 4.0, 4.0, 4.5, 5.0],
    2023: [5.0, 5.25, 5.25, 5.5, 6.0] + [6.25] * 7,
    2024: [6.25] * 5 + [4.3] * 7,
    2025: [4.3] * 5 + [3.2] * 7,
}


def published_plan_2(year, highest):
    months = [f"{year}-{month:02d}" for month in range(4, 13)]
    months += [f"{year + 1}-{month:02d}" for month in range(1, 4)]
    rates = [
        PLAN_2_RATES[max(start for start in PLAN_2_RATES if start <= month)][highest]
        for month in months
    ]
    return sum(rates) / 1200


def rate(variable, year, pay=20_000, reform=None, **inputs):
    inputs = {"age": 30, "employment_income": pay, **inputs}
    situation = {
        "people": {"adult": {name: {year: value} for name, value in inputs.items()}},
        "benunits": {"benunit": {"members": ["adult"]}},
        "households": {"household": {"members": ["adult"]}},
    }
    return Simulation(situation=situation, reform=reform).calculate(variable, year)[0]


@pytest.mark.parametrize("year", range(2015, 2026))
def test_plan_2_rates_are_the_published_ones(year):
    # £20,000 is below every lower threshold and £100,000 above every upper one.
    lowest = rate("plan_2_interest_rate", year)
    highest = rate(
        "plan_2_interest_rate", year, pay=100_000, is_in_plan_2_course_period=False
    )
    assert lowest == pytest.approx(published_plan_2(year, 0), abs=1e-6)
    # Until 5 April 2016 the highest rate ended with the tax year in which a
    # borrower's course ended. After that the rate was RPI alone at any income
    # (reg. 21A(3) as it stood).
    charged = published_plan_2(year, 1 if year >= 2016 else 0)
    assert highest == pytest.approx(charged, abs=1e-6)
    # Until that tax year ends, the highest rate is charged at any income.
    on_course = rate("plan_2_interest_rate", year, is_in_plan_2_course_period=True)
    assert on_course == pytest.approx(published_plan_2(year, 1), abs=1e-6)


@pytest.mark.parametrize("year", range(2017, 2026))
def test_postgraduate_rates_are_the_published_ones(year):
    # Postgraduate loans bear Plan 2's highest rate whatever the income.
    assert rate("postgraduate_interest_rate", year) == pytest.approx(
        published_plan_2(year, 1), abs=1e-6
    )


@pytest.mark.parametrize("year", [2024, 2025])
def test_plan_5_rates_are_the_published_ones(year):
    # Eligible courses start from 1 August 2023. Rates reset each September.
    assert rate("plan_5_interest_rate", year, pay=100_000) == pytest.approx(
        published_plan_2(year, 0), abs=1e-6
    )


@pytest.mark.parametrize("variable", ["plan_1_interest_rate", "plan_4_interest_rate"])
@pytest.mark.parametrize("year", PLAN_1_RATES)
def test_plan_1_and_4_rates_are_close_to_the_published_ones(variable, year):
    # The model's Bank Rate is an average over each calendar year, so it misses
    # the dates of the changes within a year.
    published = sum(PLAN_1_RATES[year]) / 1200
    assert rate(variable, year) == pytest.approx(published, abs=0.002)


def test_rates_for_2026_have_the_new_cap_from_september():
    # RPI rose 3.2% to March 2025 and 4.1% to March 2026. From September 2026
    # to August 2027 rates above RPI are capped at 6% (regs. 21A(4A), 21B(1A)).
    rpi_only = (5 * 0.032 + 7 * 0.041) / 12
    highest = (5 * 0.062 + 7 * 0.06) / 12
    assert rate("plan_5_interest_rate", 2026) == pytest.approx(rpi_only, abs=1e-6)
    assert rate("plan_2_interest_rate", 2026) == pytest.approx(rpi_only, abs=1e-6)
    assert rate("plan_2_interest_rate", 2026, pay=100_000) == pytest.approx(
        highest, abs=1e-6
    )
    assert rate("postgraduate_interest_rate", 2026) == pytest.approx(highest, abs=1e-6)


def test_unpublished_march_rpi_follows_calendar_year_rpi():
    # Five months at 4.1%, then seven at 5%, the growth this reform sets.
    reform = {"gov.economic_assumptions.yoy_growth.obr.rpi": {"2027": 0.05}}
    assert rate("plan_5_interest_rate", 2027, reform=reform) == pytest.approx(
        (5 * 0.041 + 7 * 0.05) / 12, abs=1e-6
    )
    # Postgraduate loans: the 6% cap to August, then 8%.
    assert rate("postgraduate_interest_rate", 2027, reform=reform) == pytest.approx(
        (5 * 0.06 + 7 * 0.08) / 12, abs=1e-6
    )


def test_the_6_per_cent_cap_leaves_rates_of_rpi_alone():
    # Reg. 21A(4A) does not name the rate at or below the lower threshold, and
    # there is no such cap on Plan 5 (reg. 21C).
    march_rpi = "gov.hmrc.student_loans.interest_rates.rpi_to_march"
    reform = {march_rpi: {"2026": 0.07}}
    assert rate("plan_2_interest_rate", 2026, reform=reform) == pytest.approx(
        0.07, abs=1e-6
    )
    assert rate("plan_5_interest_rate", 2026, reform=reform) == pytest.approx(
        0.07, abs=1e-6
    )
    # Above the threshold: 10% for five months, then 6%.
    assert rate(
        "plan_2_interest_rate", 2026, pay=100_000, reform=reform
    ) == pytest.approx((5 * 0.10 + 7 * 0.06) / 12, abs=1e-6)


def test_interest_is_zero_when_rpi_falls():
    march_rpi = "gov.hmrc.student_loans.interest_rates.rpi_to_march"
    reform = {march_rpi: {"2026": -0.01}}
    assert rate("plan_5_interest_rate", 2026, reform=reform) == 0


@pytest.mark.parametrize(
    "year, rpi, expected",
    [
        # Caps: 7.8% in April and May 2024, 7.9% in June and July, 8% in August.
        # Reg. 20BA(2) caps a rate at least 0.1 points above the cap.
        (2024, 0.0785, 0.0785),
        (2024, 0.0789, 0.0789),
        (2024, 0.0789995, 0.0789995),
        # Exactly 0.1 points above in April and May.
        (2024, 0.079, (2 * 0.078 + 10 * 0.079) / 12),
        (2024, 0.0795, (2 * 0.078 + 10 * 0.0795) / 12),
        # Caps: 6.9% in April and May 2023, 7.1% to August and 7.3% to November.
        # Until then reg. 20B capped any higher rate, 0.05 points included.
        (2023, 0.0735, (2 * 0.069 + 3 * 0.071 + 3 * 0.073 + 4 * 0.0735) / 12),
    ],
)
def test_the_market_rate_cap_applies_from_its_trigger(year, rpi, expected):
    rates = "gov.hmrc.student_loans.interest_rates"
    lowest = {f"{rates}.rpi_to_march": {str(year): rpi}}
    for variable in ("plan_2_interest_rate", "plan_5_interest_rate"):
        assert rate(variable, year, reform=lowest) == pytest.approx(expected, abs=1e-6)
    # The same rates with the 3 points that these borrowers are charged.
    highest = {f"{rates}.rpi_to_march": {str(year): rpi - 0.03}}
    assert rate(
        "plan_2_interest_rate", year, pay=100_000, reform=highest
    ) == pytest.approx(expected, abs=1e-6)
    assert rate("postgraduate_interest_rate", year, reform=highest) == pytest.approx(
        expected, abs=1e-6
    )


@pytest.mark.parametrize(
    "pay, rpi, april_and_may",
    [
        # 3 x (pay - 27,295) / (49,130 - 27,295) points are added to RPI. In April
        # and May the cap is 7.8%, so it applies to a rate of at least 7.9%.
        # £28,750: 0.1999 points, so 7.8999%.
        (28_750, 0.077, None),
        # £28,751: 0.2000 points, a little over.
        (28_751, 0.077, 0.078),
        # £28,386.75: 0.15 points, exactly at the trigger. Then a penny less.
        (28_386.75, 0.0775, 0.078),
        (28_386.74, 0.0775, None),
    ],
)
def test_the_trigger_is_exact_for_an_income_between_the_thresholds(
    pay, rpi, april_and_may
):
    reform = {
        "gov.hmrc.student_loans.interest_rates.rpi_to_march": {"2024": rpi},
    }
    charged = rpi + 0.03 * (pay - 27_295) / (49_130 - 27_295)
    first_two = charged if april_and_may is None else april_and_may
    assert rate("plan_2_interest_rate", 2024, pay=pay, reform=reform) == pytest.approx(
        (2 * first_two + 10 * charged) / 12, abs=1e-8
    )


@pytest.mark.parametrize(
    "year, rpi, pay, pension, interest, expected",
    [
        # £28,386.75 in 2024-25, exactly at the trigger: 7.75% plus 0.15 points.
        (2024, 0.0775, 17_455.86, 5_883.53, 5_047.36, (2 * 0.078 + 10 * 0.079) / 12),
        # £29,385 in 2026-27, exactly the lower threshold: no 6% cap.
        (2026, 0.07, 15_497.69, 10_793.91, 3_093.40, 0.07),
    ],
)
def test_an_income_in_three_parts_counts_to_the_penny(
    year, rpi, pay, pension, interest, expected
):
    # Added in 32 bits, the parts come to £28,386.748 and £29,385.002.
    situation = {
        "people": {
            "adult": {
                "age": {year: 30},
                "employment_income": {year: pay},
                "private_pension_income": {year: pension},
                "savings_interest_income": {year: interest},
                "files_tax_return": {year: True},
            }
        },
        "benunits": {"benunit": {"members": ["adult"]}},
        "households": {"household": {"members": ["adult"]}},
    }
    reform = {
        "gov.hmrc.student_loans.interest_rates.rpi_to_march": {str(year): rpi},
    }
    rates = Simulation(situation=situation, reform=reform).calculate(
        "plan_2_interest_rate", year
    )
    assert rates[0] == pytest.approx(expected, abs=1e-8)


@pytest.mark.parametrize("rpi", ["0.05", "0.0755", "0.077", "0.0789"])
def test_the_trigger_is_exact_for_every_whole_pound(rpi):
    # Caps of April to August 2024, and none from September. Each rate is worked
    # out in fractions, so no expected rate falls on the wrong side of a limit.
    caps = [Fraction(cap) for cap in ("0.078", "0.078", "0.079", "0.079", "0.08")]
    trigger = Fraction("0.001")
    lowest, highest = 25_000, 55_000
    situation = {
        "people": {"adult": {"age": {2024: 30}}},
        "benunits": {"benunit": {"members": ["adult"]}},
        "households": {"household": {"members": ["adult"]}},
        "axes": [
            [
                {
                    "name": "employment_income",
                    "period": 2024,
                    "min": lowest,
                    "max": highest,
                    "count": highest - lowest + 1,
                }
            ]
        ],
    }
    reform = {
        "gov.hmrc.student_loans.interest_rates.rpi_to_march": {"2024": float(rpi)},
    }
    rates = Simulation(situation=situation, reform=reform).calculate(
        "plan_2_interest_rate", 2024
    )
    expected = []
    for pay in range(lowest, highest + 1):
        share = Fraction(pay - 27_295, 49_130 - 27_295)
        charged = Fraction(rpi) + Fraction("0.03") * min(max(share, 0), 1)
        months = [cap if charged - cap >= trigger else charged for cap in caps]
        expected.append(float((sum(months) + 7 * charged) / 12))
    np.testing.assert_allclose(rates, expected, rtol=0, atol=1e-8)


@pytest.mark.parametrize(
    "pay, additional_rate, expected",
    [
        # Reg. 21A(4A) covers a borrower by income, so one above the threshold of
        # £29,385 is covered even if a reform adds nothing to RPI.
        (40_000, 0, (5 * 0.07 + 7 * 0.06) / 12),
        (100_000, 0, (5 * 0.07 + 7 * 0.06) / 12),
        (29_385.01, 0, (5 * 0.07 + 7 * 0.06) / 12),
        # At the threshold the rate is RPI alone, with no cap.
        (29_385, 0, 0.07),
        (29_385, 0.03, 0.07),
    ],
)
def test_the_6_per_cent_cap_covers_borrowers_by_income(pay, additional_rate, expected):
    rates = "gov.hmrc.student_loans.interest_rates"
    reform = {
        f"{rates}.rpi_to_march": {"2026": 0.07},
        f"{rates}.plan_2.additional_rate": {"2026": additional_rate},
    }
    assert rate("plan_2_interest_rate", 2026, pay=pay, reform=reform) == pytest.approx(
        expected, abs=1e-8
    )


def test_march_rpi_ends_with_a_null_after_the_last_published_figure():
    # A figure at the end would apply to every later year, and the calendar-year
    # stand-in would never be used.
    entries = system.parameters.gov.hmrc.student_loans.interest_rates.rpi_to_march
    figures = {entry.instant_str: entry.value for entry in entries.values_list}
    last = max(figures)
    assert figures.pop(last) is None
    assert None not in figures.values()
    assert last == f"{int(max(figures)[:4]) + 1}-09-01"


TAXABLE_PARTS = (
    "taxable_employment_income",
    "taxable_pension_income",
    "taxable_self_employment_income",
    "taxable_property_income",
    "taxable_savings_interest_income",
    "taxable_dividend_income",
    "taxable_miscellaneous_income",
)


def plan_2_borrowers(year, rpi, incomes):
    """Borrowers who file a tax return, so that every kind of income counts."""
    people = {
        str(i): {
            "age": {year: 30},
            "student_loan_plan": {year: "PLAN_2"},
            "files_tax_return": {year: True},
            "is_in_plan_2_course_period": {year: False},
            **{name: {year: amount} for name, amount in income.items()},
        }
        for i, income in enumerate(incomes)
    }
    groups = {name: {"members": [name]} for name in people}
    return Simulation(
        situation={"people": people, "benunits": groups, "households": groups},
        reform={"gov.hmrc.student_loans.interest_rates.rpi_to_march": {str(year): rpi}},
    )


@pytest.mark.parametrize(
    "year,rpi,split,single,expected",
    [
        (
            2024,
            0.064,
            dict(
                employment_income=34426.71,
                private_pension_income=1592.10,
                savings_interest_income=1172.67,
                dividend_income=1021.01,
            ),
            dict(employment_income=38212.49),
            # One penny below the April and May trigger.
            0.064 + 0.03 * (38212.49 - 27295) / 21835,
        ),
        (
            2026,
            0.07,
            dict(
                zip(
                    TAXABLE_PARTS,
                    [24108.54, 1193.29, 959.53, 1315.46, 256.62, 1276.46, 275.11],
                )
            ),
            dict(taxable_employment_income=29385.01),
            # One penny above the threshold, capped from September. The
            # thresholds are 52,885 - 29,385 = 23,500 apart.
            (5 * (0.07 + 0.03 * 0.01 / 23500) + 7 * 0.06) / 12,
        ),
    ],
)
def test_split_income_and_single_income_at_caps(year, rpi, split, single, expected):
    sim = plan_2_borrowers(year, rpi, [split, single])
    rates = [
        sim.calculate(name, year)
        for name in ("plan_2_interest_rate", "student_loan_interest_rate")
    ]
    np.testing.assert_allclose(rates, expected, rtol=0, atol=5e-9)
    np.testing.assert_array_equal(np.asarray(rates)[:, 0], np.asarray(rates)[:, 1])


@pytest.mark.parametrize(
    "year,rpi,limit", [(2024, 0.064, 3821250), (2026, 0.07, 2938500)]
)
def test_drawn_income_splits_match_single_income(year, rpi, limit):
    rng = np.random.default_rng(3247)
    incomes = []
    for total in range(limit - 2, limit + 3):
        for count in range(1, 8):
            drawn = 0
            while drawn < 20:
                cuts = sorted(rng.choice(total - 1, count - 1, replace=False) + 1)
                parts = np.diff([0, *cuts, total])
                # Unearned income of £2,000 or less doesn't count (reg. 29(4)(c)).
                if 0 < parts[3:].sum() <= 200_000:
                    continue
                incomes.append(dict(zip(TAXABLE_PARTS, parts / 100)))
                drawn += 1
    sim = plan_2_borrowers(year, rpi, incomes)
    rates = sim.calculate("plan_2_interest_rate", year).reshape(5, -1)
    np.testing.assert_array_equal(rates, np.broadcast_to(rates[:, :1], rates.shape))


@pytest.mark.parametrize(
    "inputs",
    [
        {"net_income": 29_385.01, "employment_income": 10_000},
        {
            "adjusted_net_income": 29_285.01,
            "gift_aid_grossed_up": 100,
            "pension_contributions_relief": 200,
        },
        {
            "net_income_before_trade_loss_relief": 30_385.01,
            "trade_loss_relief_against_general_income": 1_000,
        },
        {
            # Net of the donation, which counts for nobody who files a return.
            "taxable_employment_income": 29_585.01,
            "benefits_in_kind": 200,
            "payroll_giving": 100,
        },
    ],
)
def test_plan_2_interest_preserves_income_adjustments(inputs):
    # Each route gives £29,385.01 after adjustments, so September's cap applies.
    # The thresholds are 52,885 - 29,385 = 23,500 apart.
    sim = plan_2_borrowers(2026, 0.07, [inputs])
    expected = (5 * (0.07 + 0.03 * 0.01 / 23_500) + 7 * 0.06) / 12
    assert sim.calculate("plan_2_interest_rate", 2026)[0] == pytest.approx(
        expected, abs=5e-9
    )
