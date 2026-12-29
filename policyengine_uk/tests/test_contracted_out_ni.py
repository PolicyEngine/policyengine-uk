"""Salary-related contracting out, Pension Schemes Act 1993 s.41, 6 April 2015."""

import numpy as np
import pytest

from policyengine_uk import Simulation


def simulation(pay, year=2015, age=40, contracted=True, director=False, profits=0):
    person = {
        "age": {year: age},
        "employment_income": {year: pay},
        "self_employment_income": {year: profits},
        "is_full_year_category_a_director": {year: director},
    }
    if contracted is not None:
        person["is_in_contracted_out_pension_scheme"] = {year: contracted}
    return Simulation(
        situation={
            "people": {"worker": person},
            "benunits": {"family": {"members": ["worker"]}},
            "households": {"home": {"members": ["worker"], "region": {year: "LONDON"}}},
        }
    )


def contributions(pay, year=2015, **kwargs):
    sim = simulation(pay, year, **kwargs)
    return tuple(
        float(sim.calculate(f"ni_class_1_{side}", year)[0])
        for side in ("employee", "employer")
    )


def test_employee_on_30000_in_2015():
    # Rebate base = 30,000 - 12 × 486. The employer threshold is 8,112.
    assert contributions(30_000) == pytest.approx((2_294.448, 2_198.832), abs=0.005)


def test_default():
    assert contributions(30_000, contracted=None) == pytest.approx(
        (2_632.80, 3_020.544), abs=0.005
    )


@pytest.mark.parametrize("limit", [5_824, 8_060, 8_112, 40_040, 42_380, 42_385])
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_limits(limit, offset):
    # The model uses 52 weekly limits (UEL £42,380). Also check the
    # statutory annual UEL (£42,385). Only the rebate changes here.
    pay = limit + offset
    band = min(max(pay - 5_832, 0), 34_212)
    primary = 0.12 * max(min(pay, 42_380) - 8_060, 0)
    additional = 0.02 * max(pay - 42_380, 0)
    secondary = 0.138 * max(pay - 8_112, 0)
    employee, employer = contributions(pay)
    assert employee == pytest.approx(
        max(primary - 0.014 * band, 0) + additional, abs=0.005
    )
    # Section 41(1C)-(1D) gives the employer the entire unused credit.
    assert employee + employer == pytest.approx(
        primary + additional + secondary - 0.048 * band, abs=0.005
    )


@pytest.mark.parametrize("year, contracted", [(2015, False), (2016, True)])
def test_ordinary_rates(year, contracted):
    assert contributions(30_000, year, contracted=contracted) == pytest.approx(
        (2_632.80, 3_020.544), abs=0.005
    )


def test_over_state_pension_age():
    assert contributions(30_000, age=70) == pytest.approx((0, 3_020.544), abs=0.005)


def test_director():
    assert contributions(30_000, director=True) == pytest.approx(
        (2_294.336, 2_198.56), abs=0.005
    )


def test_under_21_zero_secondary_rate():
    # SSCBA s.9A(6) preserves liability even at 0%.
    assert contributions(30_000, age=19) == pytest.approx(
        (2_294.448, -821.712), abs=0.005
    )


def test_class_4_maximum_uses_unreduced_primary():
    # SI 2001/1004 reg 100(4). At the upper profits limit, Step Four
    # includes one spare week of Class 2 (53 less 52 weeks).
    sim = simulation(30_000, profits=42_385)
    band = 42_385 - 8_060
    step_four = band * 0.09 + 2.80 - 2_632.80
    maximum = step_four + (band - step_four / 0.09) * 0.02
    assert float(sim.calculate("ni_class_4", 2015)[0]) == pytest.approx(
        maximum, abs=0.005
    )


@pytest.mark.parametrize("paid", [1_283.49, 2_632.80])
def test_entered_primary(paid):
    # Reduced election (5.85% of £21,940) or ordinary contribution.
    sim = simulation(30_000, age=59)
    sim.set_input("ni_class_1_employee_primary", 2015, [paid])
    assert sim.calculate("ni_class_1_employee", 2015)[0] == pytest.approx(
        paid, abs=0.005
    )


@pytest.mark.parametrize("elapsed, months", [(8, 2), (9, 3), (10, 4)])
def test_turning_sixteen(elapsed, months):
    sim = simulation(30_000, age=15)
    sim.set_input("months_since_last_birthday", 2015, [elapsed])
    credit = months * 2_014 * 0.034
    # Three months give £205.428 after rounding the monthly limit
    # (the annual-limit calculation gives £205.50).
    assert sim.calculate("ni_class_1_employer", 2015)[0] == pytest.approx(
        -credit, abs=0.005
    )
    assert sim.calculate("ni_class_1_employee", 2015)[0] == pytest.approx(
        months * (219.40 - 2_014 * 0.014), abs=0.005
    )


@pytest.mark.parametrize(
    "monthly, band",
    [
        (485, 0),
        (486, 0),
        (487, 1),
        (3_336, 2_850),
        (3_337, 2_851),
        (3_338, 2_851),
    ],
)
def test_monthly_limits(monthly, band):
    employee, employer = contributions(12 * monthly)
    primary = max(0, 12 * monthly - 8_060) * 0.12
    secondary = max(0, 12 * monthly - 8_112) * 0.138
    assert employee + employer == pytest.approx(
        primary + secondary - 12 * band * 0.048, abs=0.005
    )
    assert employee == pytest.approx(max(0, primary - 12 * band * 0.014), abs=0.005)


@pytest.mark.parametrize("sick_pay", [0, 1_000])
def test_esa_permitted_work(sick_pay):
    sim = simulation(9_000)
    sim.set_input("employee_pension_contributions", 2015, [6_960])
    sim.set_input("statutory_sick_pay", 2015, [sick_pay])
    sim.set_input("weekly_hours", 2015, [15])
    # NI = £112.80 less 1.4% of £3,168.
    assert sim.calculate("esa_exempt_work_earnings", 2015)[0] == pytest.approx(
        (9_000 - 68.448 - 3_480) / 52, abs=0.0001
    )
    assert sim.calculate("esa_income_claimant_remunerative_work", 2015)[0]


@pytest.mark.parametrize(
    "pay, cost, new_pay",
    [
        (7_000, 7_000 - 0.048 * 1_168, 7_000),
        # P + 20% (P - 8,112) - 3.4% (P - 5,832) = 32,198.832.
        (30_000, 32_198.832, 28_836.14),
        (
            45_000,
            45_000 + 0.138 * 36_888 - 0.034 * 34_212,
            45_000 - 0.062 * 36_888 / 1.2,
        ),
    ],
)
def test_member_cost_under_rate_reform(pay, cost, new_pay):
    sim = simulation(pay)
    assert sim.calculate("adjusted_employer_cost", 2015)[0] == pytest.approx(
        cost, abs=0.01
    )
    sim = Simulation(
        situation={
            "people": {
                "worker": {
                    "age": {2015: 40},
                    "employment_income": {2015: pay},
                    "is_in_contracted_out_pension_scheme": {2015: True},
                }
            },
            "benunits": {"family": {"members": ["worker"]}},
            "households": {"home": {"members": ["worker"]}},
        },
        reform={
            "gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {"2015": 0.20}
        },
    )
    assert sim.calculate("employment_income", 2015)[0] == pytest.approx(
        new_pay, abs=0.01
    )
    for name in ("baseline_employer_cost", "adjusted_employer_cost", "employer_cost"):
        assert sim.calculate(name, 2015)[0] == pytest.approx(cost, abs=0.01)


@pytest.mark.parametrize(
    "director, lower, upper", [(False, 5832, 40044), (True, 5824, 40040)]
)
@pytest.mark.parametrize("offset", [-0.01, 0, 0.01])
def test_member_cost_limits(director, lower, upper, offset):
    # At the crossover the main contribution absorbs the entire employee rebate.
    crossover = (0.12 * 8060 - 0.014 * lower) / 0.106
    for limit in (lower, 8060, 8112, crossover, upper, 42380):
        pay = limit + offset
        band = min(pay, upper) - min(pay, lower)
        unused = max(0.014 * band - 0.12 * max(pay - 8060, 0), 0)
        cost = pay + 0.138 * max(pay - 8112, 0) - 0.034 * band - unused
        sim = simulation(pay, director=director)
        assert sim.calculate("adjusted_employer_cost", 2015)[0] == pytest.approx(
            cost, abs=0.01
        )


def test_member_turns_21_in_october():
    sim = simulation(30_000, age=21)
    sim.set_input("date_of_birth", 2015, [19941006])
    # Six paydays above the ordinary threshold, twelve qualifying for credit.
    cost = 30_000 + 0.138 * (30_000 - 8_112) / 2 - 0.034 * 24_168
    for name in ("employer_cost", "adjusted_employer_cost"):
        assert sim.calculate(name, 2015)[0] == pytest.approx(cost, abs=0.01)


@pytest.mark.parametrize("contracted", [False, True])
def test_carers_allowance_counts_the_lower_contribution(contracted):
    """A smaller contribution leaves more pay against the limit of £110 a week.

    £13,000 less income tax of 20% x (13,000 - 10,600) = £480, half of £12,466
    of pension contributions, and Class 1 of 12% x (13,000 - 8,060) = £592.80 is
    £5,694.20, or £109.50 a week. The rebate of 1.4% x (13,000 - 5,832) =
    £100.35 makes it £5,794.55, or £111.43, and the allowance of £62.10 a week
    ends.
    """
    sim = simulation(13_000, contracted=contracted)
    sim.set_input("personal_pension_contributions", 2015, np.array([12_466.0]))
    sim.set_input("care_hours", 2015, np.array([40.0]))
    allowance = sim.calculate("carers_allowance", 2015)[0]
    assert allowance == pytest.approx(0 if contracted else 62.10 * 52, abs=0.01)


def test_negative_primary_rate_outside_scheme():
    sim = Simulation(
        situation={
            "people": {
                "worker": {"age": {2015: 40}, "employment_income": {2015: 30_000}}
            },
            "benunits": {"family": {"members": ["worker"]}},
            "households": {"home": {"members": ["worker"]}},
        },
        reform={
            "gov.hmrc.national_insurance.class_1.employee_scale[1].rate": {
                "2015": -0.01
            }
        },
    )
    # No s.41 set-off. The two rates apply above £8,060 and £8,112.
    assert sim.calculate("ni_class_1_employee", 2015)[0] == pytest.approx(
        -219.40, abs=0.01
    )
    assert sim.calculate("ni_class_1_employer", 2015)[0] == pytest.approx(
        3_020.544, abs=0.01
    )


def test_reduced_entry_does_not_replace_regulation_100_primary():
    sim = simulation(8_400, profits=60_000)
    sim.set_input("ni_class_2", 2015, [0.0])
    sim.set_input("ni_class_1_employee_primary", 2015, [4.32])
    # Step Four uses £3,237.65 less 12% of (£8,400 - 12 x £672).
    assert sim.calculate("ni_class_4", 2015)[0] == pytest.approx(3_197.33, abs=0.01)


@pytest.mark.parametrize(
    "pay, paid, expected",
    [
        (12_000, 0, 3_441.55),  # Two unrelated £500 jobs.
        (36_000, 1_819.74, 2_028.37),  # Six months at £6,000.
        (18_000, 1_464.96, 2_304.31),  # Six months at £3,000.
        (32_000, 1_823.05, 2_025.80),  # Eleven £2,000 months and one £10,000.
        (18_000, 1_676.16, 2_140.05),  # Unreduced six-month entries.
        (36_000, 2_059.20, 1_842.13),
    ],
)
def test_irregular_primary(pay, paid, expected):
    # Step Four = 3,092.05 - paid. Add 2% of max(34,325 - Step Four / 9%, 0)
    # and £352.30, capped at ordinary Class 4 of £3,441.55.
    sim = simulation(pay, profits=60_000)
    sim.set_input("ni_class_1_employee_primary", 2015, [paid])
    assert sim.calculate("ni_class_4", 2015)[0] == pytest.approx(expected, abs=0.01)


def test_two_jobs_below_threshold():
    sim = simulation(12_000, profits=60_000)
    sim.set_input("ni_class_1_employee_primary", 2015, [0.0])
    sim.set_input("ni_class_2", 2015, [0.0])
    # £240.48 is main's known error. Unrelated employers have separate thresholds.
    assert sim.calculate("ni_class_4", 2015)[0] == pytest.approx(3_441.55, abs=0.01)
    assert sim.calculate("ni_class_1_employer", 2015)[0] == pytest.approx(
        0.138 * 3_888 - 0.048 * 6_168, abs=0.01
    )


@pytest.mark.parametrize("entered_band", [True, False])
def test_alternating_primary(entered_band):
    sim = simulation(9_000, age=35)
    for i in range(12):
        month = f"2015-{i + 1:02}"
        sim.set_input("ni_class_1_employee_primary", month, [13.51 if i % 2 else 0.0])
        if entered_band:
            sim.set_input(
                "ni_class_1_contracted_out_earnings", month, [338 if i % 2 else 190]
            )
    # £676 and £824 alternate. Only the six zero entries pass on credit.
    ordinary = 888 * 0.138 - 3_168 * 0.034
    expected = ordinary - 6 * 0.014 * (190 if entered_band else 264)
    assert sim.calculate("ni_class_1_employer", 2015)[0] == pytest.approx(
        expected, abs=0.01
    )
    for name in ("baseline_employer_cost", "adjusted_employer_cost"):
        # The pay solver uses the band on candidate pay.
        assert sim.calculate(name, 2015)[0] == pytest.approx(
            9_000 + ordinary - 6 * 0.014 * 264, abs=0.01
        )


@pytest.mark.parametrize("entered", [True, False])
@pytest.mark.parametrize("pay", [8_064, 18_000, 40_040, 45_000])
def test_even_monthly_primary(pay, entered):
    sim = simulation(pay, profits=60_000)
    band = min(pay, 40_044) - 5_832
    if entered:
        # Regulation 11(2A), (3). Round the net payment each month.
        primary = 0.12 * (min(pay, 12 * 3_532) - 12 * 672)
        paid = 12 * round(max(primary - 0.014 * band, 0) / 12, 2)
        sim.set_input("ni_class_1_employee_primary", 2015, [paid])
    else:
        # Ordinary calculated contributions retain 52 weekly limits.
        primary = 0.12 * (min(pay, 42_380) - 8_060)
    step = max(3_092.05 - primary, 0)
    maximum = step + 0.02 * max(34_325 - step / 0.09, 0) + 352.30
    assert sim.calculate("ni_class_4", 2015)[0] == pytest.approx(
        min(maximum, 3_441.55), abs=0.01
    )
    secondary = 0.138 * max(pay - 8_112, 0) - 0.034 * band
    assert sim.calculate("ni_class_1_employer", 2015)[0] == pytest.approx(
        secondary - max(0.014 * band - primary, 0), abs=0.01
    )


def test_annual_director_primary():
    sim = simulation(8_064, director=True)
    sim.set_input("ni_class_1_employee_primary", 2015, [0.0])
    assert sim.calculate("ni_class_1_employer", 2015)[0] == pytest.approx(
        0.12 * 4 - 0.048 * (8_064 - 5_824), abs=0.01
    )


def test_entered_band_overrides_non_member_default():
    sim = simulation(30_000, contracted=False)
    sim.set_input("ni_class_1_contracted_out_earnings", 2015, [1_000.0])
    assert sim.calculate("ni_class_1_employee", 2015)[0] == pytest.approx(
        2_632.80 - 0.014 * 1_000, abs=0.01
    )


@pytest.mark.parametrize("year", [2014, 2016])
def test_no_rebate_outside_2015(year):
    sim = simulation(30_000, year)
    sim.set_input("ni_class_1_primary_liable", year, [True])
    sim.set_input("ni_class_1_employee_primary", year, [500.0])
    sim.set_input("ni_class_1_employee_additional", year, [0.0])
    assert sim.calculate("ni_class_1_employee", year)[0] == pytest.approx(500, abs=0.01)


def test_two_jobs_under_employer_rate_reform():
    sim = Simulation(
        situation={
            "people": {
                "worker": {
                    "age": {2015: 40},
                    "employment_income": {2015: 12_000},
                    "is_in_contracted_out_pension_scheme": {2015: True},
                }
            },
            "benunits": {"family": {"members": ["worker"]}},
            "households": {"home": {"members": ["worker"]}},
        },
        reform={
            "gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {"2015": 0.20}
        },
    )
    sim.set_input("ni_class_1_employee_primary", 2015, [0.0])
    # Both candidate and original pay imply positive NI in one job.
    # Keep the zero entry, so the marginal cost is 1 + 20% - 4.8%.
    pay = 12_000 - 0.062 * 3_888 / 1.152
    assert sim.calculate("employment_income", 2015)[0] == pytest.approx(pay, abs=0.01)
    for name in ("baseline_employer_cost", "adjusted_employer_cost", "employer_cost"):
        assert sim.calculate(name, 2015)[0] == pytest.approx(12_240.48, abs=0.01)


@pytest.mark.parametrize(
    "band, class_2, class_4, employer, cost",
    [
        (2_232, None, 3_441.55, -88.92, 8_146.44),
        (2_232, 0, 3_441.55, -88.92, 8_146.44),
        (None, None, 3_426.93, -75.96, 8_168.04),
    ],
)
def test_two_small_jobs(band, class_2, class_4, employer, cost):
    # £672 and £15 give no primary liability. Without the band this looks
    # like one £687 job with £21.60 primary and Step Four of £3,070.45.
    sim = simulation(8_244, age=35, profits=60_000)
    sim.set_input("ni_class_1_employee_primary", 2015, [0.0])
    if band is not None:
        sim.set_input("ni_class_1_contracted_out_earnings", 2015, [band])
    if class_2 is not None:
        sim.set_input("ni_class_2", 2015, [class_2])
    assert sim.calculate("ni_class_4", 2015)[0] == pytest.approx(class_4, abs=0.01)
    assert sim.calculate("ni_class_1_employer", 2015)[0] == pytest.approx(
        employer, abs=0.01
    )
    assert sim.calculate("adjusted_employer_cost", 2015)[0] == pytest.approx(
        cost, abs=0.01
    )


def test_two_jobs_at_pension_age():
    sim = simulation(8_250, age=65, profits=60_000)
    sim.set_input("date_of_birth", 2015, [19501006])
    sim.set_input("is_male", 2015, [True])
    sim.set_input("ni_class_1_employee_primary", 2015, [0.0])
    sim.set_input("ni_class_1_contracted_out_earnings", 2015, [2_232])
    sim.set_input("ni_class_2", 2015, [70])
    # Neither job exceeds £672. Case 1 gives £3,237.65 less £70.
    assert sim.calculate("ni_class_4", 2015)[0] == pytest.approx(3_167.65, abs=0.01)


@pytest.mark.parametrize("rate", [0.138, 0.1381, 0.20, 0.13])
@pytest.mark.parametrize("pay, paid", [(8_400, 4.32), (30_000, 2_293.92)])
def test_match_before_employer_response(rate, pay, paid):
    sim = Simulation(
        situation={
            "people": {
                "worker": {
                    "age": {2015: 35},
                    "employment_income": {2015: pay},
                    "self_employment_income": {2015: 60_000},
                    "is_in_contracted_out_pension_scheme": {2015: True},
                }
            },
            "benunits": {"family": {"members": ["worker"]}},
            "households": {"home": {"members": ["worker"], "region": {2015: "LONDON"}}},
        },
        reform={
            "gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {"2015": rate}
        },
    )
    sim.set_input("ni_class_1_employee_primary", 2015, [paid])
    # Hold pay + secondary less 3.4% of qualifying earnings fixed.
    new_pay = pay - (rate - 0.138) * (pay - 8_112) / (1 + rate - 0.034)
    step = 3_092.05 - 0.12 * (new_pay - 8_064)
    expected = step + 0.02 * (34_325 - step / 0.09) + 352.30
    assert sim.calculate("employment_income", 2015)[0] == pytest.approx(
        new_pay, abs=0.01
    )
    assert sim.calculate("ni_class_4", 2015)[0] == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "pay, paid, result, expected",
    [
        (8_400, 12 * (2.97 - 2.60), "ni_class_1_employer", -47.57),
        (30_000, 12 * (193.77 - 2.60), "ni_class_4", 1_396.37),
        (30_000, 2_294.24, "ni_class_4", 1_659.32),  # Weekly fallback.
    ],
)
def test_payroll_rounding(pay, paid, result, expected):
    sim = simulation(pay, age=35, profits=60_000)
    sim.set_input("ni_class_1_employee_primary", 2015, [paid])
    assert sim.calculate(result, 2015)[0] == pytest.approx(expected, abs=0.01)


def test_zero_payment_outside_single_rounding_window():
    # Two unrelated jobs at £672 and £24.63. A single job would give
    # £35.4672 less £35.38584. Neither actual job incurs primary NI.
    sim = simulation(8_359.56, profits=60_000)
    sim.set_input("ni_class_1_employee_primary", 2015, [0.0])
    assert sim.calculate("ni_class_4", 2015)[0] == pytest.approx(3_441.55, abs=0.01)
