"""Class 1 rates under the Health and Social Care Levy in 2022-23.

The Health and Social Care Levy Act 2021 s.5(2) raised three Class 1
percentages for the tax year 2022-23 by 1.25 points: the main primary
percentage from 12% to 13.25%, the additional primary percentage from
2% to 3.25% and the secondary percentage from 13.8% to 15.05%. The Health
and Social Care Levy (Repeal) Act 2022 s.2(1) kept the higher rates only
for payments of earnings before 6 November 2022. Schedule paragraph 5(3)
gives directors annual rates of 12.73% main primary, 2.73% additional
primary and 14.53% secondary.

The model uses the main primary and secondary rates at its 30 April
snapshot. The ordinary monthly additional contribution uses the dated
rate at month end.

Invariants, checked on the parameter files as stored:

1. Statutory window: for any date d, the employer rate is 15.05% if and only
   if 6 April 2022 <= d < 6 November 2022, and the employee main rate is
   13.25% on exactly the same dates. The employee additional rate is
   3.25% in that window and 2% at other times.
2. Same dates: in the 2022-23 tax year all three rates change on the same
   dates, 6 April and 6 November 2022.
3. Same uplift: inside the window each rate is 1.25 points above its value on
   5 April 2022.
4. Annual equivalent: the day-weighted average of each rate over 2022-23,
   computed exactly, rounds to the Repeal Act's directors' rate.
   fiscal_year_average gives the same figure (differential).

And on the model:

5. Snapshot convention: for the main and secondary rates from 2015
   to 2030 each annual rate is the stored rate at 30 April. Model year 2022 is
   15.05% and 13.25%. The 2021 and 2023 rates are 13.8% and 12%.
"""

import datetime
from fractions import Fraction
from pathlib import Path

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st
from policyengine_core.parameters import load_parameter_file

import policyengine_uk
from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.utils.parameters import fiscal_year_average

RATES = (
    Path(policyengine_uk.__file__).parent
    / "parameters"
    / "gov"
    / "hmrc"
    / "national_insurance"
    / "class_1"
)
EMPLOYER_FILE = RATES / "employer_scale.yaml"
EMPLOYEE_MAIN_FILE = RATES / "employee_scale.yaml"

LEVY_START = datetime.date(2022, 4, 6)  # HSCL Act 2021 s.5(1): tax year 2022-23
LEVY_END = datetime.date(2022, 11, 6)  # Repeal Act 2022 s.2(1)
TAX_YEAR_END = datetime.date(2023, 4, 6)

EMPLOYER_LEVY_RATE = Fraction("0.1505")  # s.5(2)(b)
EMPLOYEE_LEVY_RATE = Fraction("0.1325")  # s.5(2)(a)(i)
UPLIFT = Fraction("0.0125")
# Repeal Act 2022 Sch para 5(3), as percentages.
EMPLOYER_DIRECTORS_RATE = Fraction("14.53")
EMPLOYEE_DIRECTORS_RATE = Fraction("12.73")


@pytest.fixture(scope="module")
def employer():
    return load_parameter_file(str(EMPLOYER_FILE), "employer").brackets[1].rate


@pytest.fixture(scope="module")
def employee_main():
    return load_parameter_file(str(EMPLOYEE_MAIN_FILE), "main").brackets[1].rate


@pytest.fixture(scope="module")
def employee_additional():
    return load_parameter_file(str(EMPLOYEE_MAIN_FILE), "additional").brackets[2].rate


@pytest.fixture(scope="module")
def system():
    return CountryTaxBenefitSystem()


def rate_on(param, date):
    """The stored rate in force on a date, as an exact fraction."""
    return Fraction(str(param(date.isoformat())))


def change_dates(param, start, end):
    """Dates in [start, end) on which the stored rate takes a new value."""
    dates = []
    for value_at_instant in param.values_list:
        date = datetime.date.fromisoformat(value_at_instant.instant_str)
        if not start <= date < end:
            continue
        if rate_on(param, date) != rate_on(param, date - datetime.timedelta(days=1)):
            dates.append(date)
    return sorted(dates)


def exact_annual_percentage(param, start, end):
    """Day-weighted average of the stored rate over [start, end), in percent."""
    total = Fraction(0)
    day = start
    while day < end:
        total += rate_on(param, day)
        day += datetime.timedelta(days=1)
    return 100 * total / (end - start).days


# Invariant 1: statutory window.
@settings(max_examples=200, deadline=None, derandomize=True)
@given(
    date=st.dates(
        min_value=datetime.date(2015, 4, 6),
        max_value=datetime.date(2031, 4, 5),
    )
)
@example(date=datetime.date(2022, 4, 1))
@example(date=datetime.date(2022, 4, 5))
@example(date=datetime.date(2022, 4, 6))
@example(date=datetime.date(2022, 4, 30))
@example(date=datetime.date(2022, 11, 5))
@example(date=datetime.date(2022, 11, 6))
@example(date=datetime.date(2023, 4, 5))
def test_levy_rates_apply_only_in_the_statutory_window(
    employer, employee_main, employee_additional, date
):
    in_window = LEVY_START <= date < LEVY_END
    assert (rate_on(employer, date) == EMPLOYER_LEVY_RATE) == in_window
    assert (rate_on(employee_main, date) == EMPLOYEE_LEVY_RATE) == in_window
    expected_additional = Fraction("0.0325") if in_window else Fraction("0.02")
    assert rate_on(employee_additional, date) == expected_additional


# Invariant 2: same dates.
def test_employer_and_employee_rates_change_on_the_levy_dates(
    employer, employee_main, employee_additional
):
    employer_dates = change_dates(employer, LEVY_START, TAX_YEAR_END)
    employee_dates = change_dates(employee_main, LEVY_START, TAX_YEAR_END)
    additional_dates = change_dates(employee_additional, LEVY_START, TAX_YEAR_END)
    assert (
        employer_dates == employee_dates == additional_dates == [LEVY_START, LEVY_END]
    )


# Invariant 3: same uplift.
@pytest.mark.parametrize(
    "date",
    [LEVY_START, datetime.date(2022, 7, 6), LEVY_END - datetime.timedelta(days=1)],
)
def test_levy_adds_one_and_a_quarter_points_to_each_rate(
    employer, employee_main, employee_additional, date
):
    day_before = LEVY_START - datetime.timedelta(days=1)
    for param in (employer, employee_main, employee_additional):
        assert rate_on(param, date) - rate_on(param, day_before) == UPLIFT


# Invariant 4: annual equivalent, exact and via fiscal_year_average.
@pytest.mark.parametrize(
    "param_name, directors_rate",
    [
        ("employer", EMPLOYER_DIRECTORS_RATE),
        ("employee_main", EMPLOYEE_DIRECTORS_RATE),
        ("employee_additional", Fraction("2.73")),
    ],
)
def test_annual_average_matches_the_directors_rate(request, param_name, directors_rate):
    param = request.getfixturevalue(param_name)
    exact = exact_annual_percentage(param, LEVY_START, TAX_YEAR_END)
    assert round(exact, 2) == directors_rate
    assert 100 * fiscal_year_average(param, 2022) == pytest.approx(
        float(exact), abs=1e-9
    )


# Invariant 5: same convention.
def model_rates(system, year):
    class_1 = system.get_parameters_at_instant(
        str(year)
    ).gov.hmrc.national_insurance.class_1
    return (
        class_1.employer_scale.components[1].rate,
        class_1.employee_scale.components[1].rate,
    )


def test_neither_rate_is_blended(system):
    class_1 = system.parameters.gov.hmrc.national_insurance.class_1
    for scale in (class_1.employer_scale, class_1.employee_scale):
        param = scale.brackets[1].rate
        assert not (param.metadata or {}).get("fiscal_year_blend", False)


@pytest.mark.parametrize("year", range(2015, 2031))
def test_model_year_rate_is_the_rate_at_30_april(system, employer, employee_main, year):
    model_employer, model_employee = model_rates(system, year)
    sample = datetime.date(year, 4, 30)
    assert Fraction(str(model_employer)) == rate_on(employer, sample)
    assert Fraction(str(model_employee)) == rate_on(employee_main, sample)


@pytest.mark.parametrize(
    "year, employer_rate, employee_rate",
    [
        (2021, "0.138", "0.12"),
        (2022, "0.1505", "0.1325"),
        (2023, "0.138", "0.12"),
    ],
)
def test_model_year_2022_carries_the_levy_on_both_sides(
    system, year, employer_rate, employee_rate
):
    model_employer, model_employee = model_rates(system, year)
    assert Fraction(str(model_employer)) == Fraction(employer_rate)
    assert Fraction(str(model_employee)) == Fraction(employee_rate)


def test_additional_rate_keeps_payment_dates_through_processing():
    system = CountryTaxBenefitSystem()
    system.reset_parameters()
    for processed in (False, True):
        if processed:
            system.process_parameters()
        class_1 = system.parameters.gov.hmrc.national_insurance.class_1
        rate = class_1.employee_scale.brackets[2].rate
        for day, expected in (
            ("2022-04-05", 0.02),
            ("2022-04-06", 0.0325),
            ("2022-11-05", 0.0325),
            ("2022-11-06", 0.02),
            ("2023-04-06", 0.02),
            ("2024-01-06", 0.02),
            ("2024-04-03", 0.02),
            ("2024-04-04", 0.02),
            ("2024-04-05", 0.02),
            ("2024-04-06", 0.02),
        ):
            assert rate(day) == expected, (processed, day)
            assert class_1.employee_scale(day).components[2].rate == expected


def test_ordinary_additional_charge_only_on_pay_over_the_model_limit():
    # The model uses a weekly equivalent of the annual limit, not HMRC's
    # rounded monthly limit. Check all three earnings together each month.
    limit = 966.73 * 52 / 12
    years = (2022, 2023, 2024)
    people = {
        name: {
            "age": {year: 40 for year in years},
            "ni_class_1_income": {year: pay * 12 for year in years},
        }
        for name, pay in zip(("low", "at", "high"), (limit - 1, limit, limit + 1_000))
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {name: {"members": [name]} for name in people},
            "households": {"h": {"members": list(people)}},
        }
    )
    for month, charge in (
        ("2022-04", 32.50),
        ("2022-10", 32.50),
        ("2022-11", 20),
        ("2022-12", 20),
        ("2023-04", 20),
        ("2024-01", 20),
        ("2024-04", 20),
    ):
        additional = sim.calculate("ni_class_1_employee_additional", month)
        assert additional == pytest.approx([0, 0, charge], abs=0.01)
        total = sim.calculate("ni_class_1_employee", month)
        assert total - sim.calculate(
            "ni_class_1_employee_primary", month
        ) == pytest.approx([0, 0, charge], abs=0.01)


def test_one_year_additional_rate_reform_stays_in_its_tax_year():
    years = (2024, 2025)
    sim = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {year: 40 for year in years},
                    "ni_class_1_income": {year: 62_269.96 for year in years},
                    "salary_sacrifice_pension_ni_excess": {
                        year: 12_000 for year in years
                    },
                }
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
        },
        reform={
            "gov.hmrc.national_insurance.class_1.employee_scale[2].rate": {"2024": 0}
        },
    )
    # The £12,000 excess is exactly the pay above the model limit.
    for variable in (
        "ni_class_1_employee_additional",
        "salary_sacrifice_pension_ni_employee",
    ):
        charges = [sim.calculate(variable, year)[0] for year in years]
        assert charges == pytest.approx([0, 12_000 * 0.02], abs=0.01)


@pytest.mark.parametrize(
    "payday, model_month, saving",
    [
        ("2022-04-30", "2022-04", 32.50),
        ("2022-11-30", "2022-11", 20),
        ("2024-02-29", "2023-02", 20),
        ("2025-02-28", "2024-02", 20),
    ],
)
def test_esa_exempt_work_earnings_follow_the_exact_payday(payday, model_month, saving):
    year = int(model_month[:4])
    situation = {
        "people": {
            "p": {
                "age": {year: 40},
                # £1,000 above the model limit on each payday.
                "employment_income": {year: 62_269.96},
            }
        },
        "benunits": {"b": {"members": ["p"]}},
        "households": {"h": {"members": ["p"]}},
    }
    reform = {
        "gov.hmrc.national_insurance.class_1.employee_scale[2].rate": {
            f"{payday}.{payday}": 0
        }
    }
    baseline = Simulation(situation=situation)
    changed = Simulation(situation=situation, reform=reform)
    weekly = "esa_exempt_work_earnings"
    increase = changed.calculate(weekly, year)[0] - baseline.calculate(weekly, year)[0]
    assert increase == pytest.approx(saving / 52, abs=0.0002)
    # Swapping two paydays would leave the annual average unchanged.
    additional = "ni_class_1_employee_additional"
    assert baseline.calculate(additional, model_month)[0] == pytest.approx(
        saving, abs=0.01
    )
    assert changed.calculate(additional, model_month)[0] == 0


@pytest.mark.parametrize(
    "income, excess, baseline, extended",
    [
        (72_000, 12_000, 7 * 32.50 + 5 * 20, 8 * 32.50 + 4 * 20),
        # Only (£52,000 - £50,269.96) / 12 = £144.17 a month crosses the
        # limit. The other £2,269.96 a year stays at the 13.25% main rate.
        (52_000, 4_000, 347.99, 349.79),
    ],
)
def test_salary_sacrifice_uses_the_same_month_end_as_the_additional_charge(
    income, excess, baseline, extended
):
    # With steady earnings, sampling at month start simply swaps April and
    # November. Extend the levy through November to distinguish the two.
    extension = {
        "gov.hmrc.national_insurance.class_1.employee_scale[2].rate": {
            "2022-11-06.2022-11-30": 0.0325
        }
    }
    for reform, expected in ((None, baseline), (extension, extended)):
        sim = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {2022: 40},
                        "ni_class_1_income": {2022: income},
                        "salary_sacrifice_pension_ni_excess": {2022: excess},
                    }
                },
                "benunits": {"b": {"members": ["p"]}},
                "households": {"h": {"members": ["p"]}},
            },
            reform=reform,
        )
        charge = sim.calculate("salary_sacrifice_pension_ni_employee", 2022)
        assert charge[0] == pytest.approx(expected, abs=0.01)
