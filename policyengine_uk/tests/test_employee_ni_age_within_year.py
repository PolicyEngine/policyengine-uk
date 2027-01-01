"""Employee Class 1 National Insurance when an age limit falls inside the year.

SSCBA 1992 s.6(1) charges earnings paid to an earner over 16, and s.6(3) stops
primary contributions on earnings paid "after he attains pensionable age". The
model spreads pay evenly over the month ends from April to March.

Worked case, 2025-26, pay of £30,000 (£2,500 a month). A month's contribution is
8% x (2,500 - 12,570 / 12) = £116.20. Reaching 66 on 6 October 2025 leaves six
paydays before it (April to September): £697.20. A month later leaves seven:
£813.40.

The property test compares the model with a payday-by-payday calculation from
the date of birth, written with datetime and the statutory amounts below.
"""

import datetime

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

# Tax year: annual primary threshold, annual upper earnings limit, main rate.
# The rate above the limit is 2%. 2022-23 and 2023-24 changed rates in the year
# (#1807), so they are left out.
LAW = {
    2015: (155 * 52, 815 * 52, 0.12),
    2016: (155 * 52, 827 * 52, 0.12),
    2017: (157 * 52, 866 * 52, 0.12),
    2018: (162 * 52, 892 * 52, 0.12),
    2019: (166 * 52, 962 * 52, 0.12),
    2020: (183 * 52, 962 * 52, 0.12),
    2021: (184 * 52, 50_270, 0.12),
    2024: (12_570, 50_270, 0.08),
    2025: (12_570, 50_270, 0.08),
    2026: (12_570, 50_270, 0.08),
}
COUNTRIES = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
PROPERTY_SETTINGS = settings(
    max_examples=12,
    deadline=None,
    derandomize=True,
    suppress_health_check=list(HealthCheck),
)
D = datetime.date


def age_on(birth, day):
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def paydays(year):
    firsts = [D(year, month, 1) for month in range(5, 13)]
    firsts += [D(year + 1, month, 1) for month in range(1, 5)]
    return [first - datetime.timedelta(days=1) for first in firsts]


def months_liable(year, birth):
    """Paydays from 16 up to State Pension age, for a birth from 6 October 1954
    to 5 April 1960, whose pensionable age is 66 (Pensions Act 1995 Sch 4), or
    one too late to reach it."""
    return sum(16 <= age_on(birth, payday) < 66 for payday in paydays(year))


def month_charge(year, pay):
    threshold, limit, rate = LAW[year]
    main = max(min(pay, limit) - threshold, 0)
    return (rate * main + 0.02 * max(pay - limit, 0)) / 12


def simulate(year, people, reform=None):
    """people: (date of birth, inputs), each in their own household."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, (birth, inputs) in enumerate(people):
        situation["people"][f"p{i}"] = {
            "age": {year: age_on(birth, D(year, 10, 6))},
            "date_of_birth": {year: int(birth.strftime("%Y%m%d"))},
            **{name: {year: value} for name, value in inputs.items()},
        }
        situation["benunits"][f"b{i}"] = {"members": [f"p{i}"]}
        situation["households"][f"h{i}"] = {
            "members": [f"p{i}"],
            "country": {year: COUNTRIES[i % 4]},
        }
    return Simulation(situation=situation, reform=reform)


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


CASES = [
    # date of birth, pay, employee Class 1 in 2025-26
    (D(1959, 10, 6), 30_000, 697.20),  # 6 paydays before 66
    (D(1959, 11, 6), 30_000, 813.40),  # 7
    (D(1959, 4, 6), 30_000, 0),  # over it all year
    (D(1959, 4, 30), 30_000, 0),  # 66 on the first payday
    (D(1959, 5, 1), 30_000, 116.20),  # the day after it
    (D(1960, 3, 31), 30_000, 1_278.20),  # 66 on the last payday: 11
    (D(1960, 4, 1), 30_000, 1_394.40),  # after the last payday
    (D(1985, 7, 1), 30_000, 1_394.40),
    # Turning 16, £15,000: 8% x (1,250 - 1,047.50) = 16.20 a payday.
    (D(2009, 10, 6), 15_000, 97.20),
    (D(2009, 11, 6), 15_000, 81.00),
    (D(2009, 10, 31), 15_000, 97.20),
    (D(2009, 11, 1), 15_000, 81.00),
    (D(2010, 4, 1), 15_000, 0),
    # Above the upper earnings limit: (3,016 + 2% x 9,730) / 2.
    (D(1959, 10, 6), 60_000, 1_605.30),
    # At the primary threshold, no pay, and a negative input.
    (D(1959, 10, 6), 12_570, 0),
    (D(1959, 10, 6), 0, 0),
    (D(1959, 10, 6), -500, 0),
]


def test_employee_ni_follows_each_payday():
    simulation = simulate(
        2025, [(birth, {"employment_income": pay}) for birth, pay, _ in CASES]
    )
    result = values(simulation, "ni_class_1_employee", 2025)
    np.testing.assert_allclose(result, [case[-1] for case in CASES], atol=0.01)


def test_whole_age_with_a_pension_age_during_the_year():
    # Age 66 in 2026-27 with no birthday given: born 6 April 1960, whose
    # pensionable age is 66 and 1 month, 6 May 2026. One payday before it.
    situation = {
        "people": {"p": {"age": {2026: 66}, "employment_income": {2026: 30_000}}}
    }
    result = values(Simulation(situation=situation), "ni_class_1_employee", 2026)
    assert result[0] == pytest.approx(116.20, abs=0.01)


def test_couple_members_keep_their_own_pension_ages():
    situation = {
        "people": {
            "older": {
                "age": {2025: 65},
                "date_of_birth": {2025: 19591106},
                "employment_income": {2025: 30_000},
            },
            "younger": {"age": {2025: 40}, "employment_income": {2025: 30_000}},
        },
        "benunits": {"b": {"members": ["older", "younger"]}},
        "households": {"h": {"members": ["older", "younger"]}},
    }
    result = values(Simulation(situation=situation), "ni_class_1_employee", 2025)
    np.testing.assert_allclose(result, [813.40, 1_394.40], atol=0.01)


people = st.lists(
    st.tuples(
        st.booleans(),
        st.integers(0, 730),
        st.one_of(st.integers(0, 90_000), st.sampled_from([12_570, 50_270])),
    ),
    min_size=8,
    max_size=24,
)


@PROPERTY_SETTINGS
@given(st.sampled_from(sorted(LAW)), people)
def test_employee_ni_matches_payday_calculation(year, drawn):
    cases = []
    for old, days, pay in drawn:
        # Births that reach 66 or 16 between six months before the tax year
        # and six months after it, where 66 is that person's pensionable age.
        old = old and 2021 <= year <= 2025
        birth = D(year - (66 if old else 16), 10, 6)
        birth += datetime.timedelta(days=days - 365)
        if old:
            birth = min(max(birth, D(1954, 10, 6)), D(1960, 4, 5))
        cases.append((birth, pay))
    simulation = simulate(
        year, [(birth, {"employment_income": pay}) for birth, pay in cases]
    )
    result = values(simulation, "ni_class_1_employee", year)
    expected = [
        months_liable(year, birth) * month_charge(year, pay) for birth, pay in cases
    ]
    np.testing.assert_allclose(result, expected, atol=0.03)


def test_class_4_maximum_counts_only_contributions_paid():
    # Reg 100(3) Step Four takes off the primary Class 1 paid. Born 6 October
    # 1959, £50,270 of pay and of profit in 2025-26. Class 1 for six paydays
    # is 6 x 8% x 37,700 / 12 = £1,508. Step Two is 6% x 37,700 = £2,262, so
    # Step Four is £754 (Case 2). Step Seven is 37,700 - 754 / 6% = 25,133.33,
    # and Step Eight 2% of it, £502.67. The maximum is £1,256.67.
    simulation = simulate(
        2025,
        [
            (
                D(1959, 10, 6),
                {"employment_income": 50_270, "self_employment_income": 50_270},
            )
        ],
    )
    assert values(simulation, "ni_class_1_employee", 2025)[0] == pytest.approx(
        1_508, abs=0.01
    )
    assert values(simulation, "ni_class_4", 2025)[0] == pytest.approx(
        1_256.67, abs=0.02
    )


def test_salary_sacrifice_excess_follows_each_payday():
    # 2029-30: a £5,000 sacrifice is £3,000 over the £2,000 cap. Turning 16 on
    # 6 October 2029 leaves six paydays: 8% x 3,000 / 2 = £120.
    simulation = simulate(
        2029,
        [
            (
                D(2013, 10, 6),
                {
                    "employment_income": 30_000,
                    "pension_contributions_via_salary_sacrifice": 5_000,
                },
            )
        ],
    )
    result = values(simulation, "salary_sacrifice_pension_ni_employee", 2029)
    assert result[0] == pytest.approx(120, abs=0.01)


def test_a_main_rate_reform_counts_the_same_paydays():
    simulation = simulate(
        2025,
        [(D(1959, 10, 6), {"employment_income": 30_000})],
        reform={
            "gov.hmrc.national_insurance.class_1.employee_scale[1].rate": {"2025": 0.1}
        },
    )
    result = values(simulation, "ni_class_1_employee", 2025)
    assert result[0] == pytest.approx(697.20 * 1.25, abs=0.01)


def test_a_supplied_pension_age_status_holds_all_year():
    simulation = simulate(
        2025,
        [
            (D(1959, 10, 6), {"employment_income": 30_000, "is_SP_age": False}),
            (D(1985, 7, 1), {"employment_income": 30_000, "is_SP_age": True}),
        ],
    )
    result = values(simulation, "ni_class_1_employee", 2025)
    np.testing.assert_allclose(result, [1_394.40, 0], atol=0.01)


def director(pay=30_000, **facts):
    return {
        "employment_income": pay,
        "is_full_year_category_a_director": True,
        **facts,
    }


@pytest.mark.parametrize(
    "year, birth, pay, expected",
    [
        # 66 on 6 October 2022: £15,000 is paid on the six paydays before, against
        # the director's whole threshold of £11,908.
        (2022, D(1956, 10, 6), 30_000, 0.1273 * (15_000 - 11_908)),
        # 66 on 6 March 2023: eleven paydays, £27,500.
        (2022, D(1957, 3, 6), 30_000, 0.1273 * (27_500 - 11_908)),
        # 16 on 6 October 2022: the six paydays after.
        (2022, D(2006, 10, 6), 30_000, 0.1273 * (15_000 - 11_908)),
        # £60,000 before the birthday passes the upper limit of £50,270.
        (
            2022,
            D(1956, 10, 6),
            120_000,
            0.1273 * (50_270 - 11_908) + 0.0273 * (60_000 - 50_270),
        ),
        # £11,900 before the birthday is under the threshold.
        (2022, D(1956, 10, 6), 23_800, 0),
        # 2023-24: 11.5% above £12,570.
        (2023, D(1957, 10, 6), 30_000, 0.115 * (15_000 - 12_570)),
        (2023, D(2007, 10, 6), 30_000, 0.115 * (15_000 - 12_570)),
        # Liable all year, and not at all.
        (2022, D(1980, 1, 1), 30_000, 0.1273 * (30_000 - 11_908)),
        (2022, D(1950, 1, 1), 30_000, 0),
        (2022, D(2010, 1, 1), 30_000, 0),
    ],
)
def test_a_director_pays_on_earnings_paid_at_the_ages_of_liability(
    year, birth, pay, expected
):
    # SSCBA 1992 s. 6(1) and (3) leave out earnings paid before 16 and after
    # pensionable age. The annual thresholds of a director stay whole.
    simulation = simulate(
        year, [(birth, director(pay)), (D(1985, 1, 1), {"employment_income": 30_000})]
    )
    result = values(simulation, "ni_class_1_employee", year)
    assert result[0] == pytest.approx(expected, abs=0.02)


@pytest.mark.parametrize(
    "year, birth",
    [(2022, D(1956, 10, 6)), (2022, D(2006, 10, 6)), (2023, D(1957, 10, 6))],
)
def test_a_directors_other_measures_follow_the_same_paydays(year, birth):
    # Income-related ESA takes the contributions paid off the pay.
    simulation = simulate(year, [(birth, director())])
    charge = values(simulation, "ni_class_1_employee", year)[0]
    tax = (30_000 - 12_570) * 0.2
    weekly = values(simulation, "esa_exempt_work_earnings", year)[0]
    assert weekly == pytest.approx((30_000 - tax - charge) / 52, abs=0.01)


def test_a_directors_salary_sacrifice_charge_follows_the_same_paydays():
    # Half of the £6,000 above the cap is paid before 6 October 2022, above the
    # threshold: 12.73% x 3,000.
    facts = director(salary_sacrifice_pension_ni_excess=6_000)
    simulation = simulate(2022, [(D(1956, 10, 6), facts)])
    result = values(simulation, "salary_sacrifice_pension_ni_employee", 2022)
    assert result[0] == pytest.approx(0.1273 * 3_000, abs=0.01)


def test_a_man_reaching_65_in_2016():
    # Pensions Act 1995 Sch 4 para 1 rule (1): a man born on 6 November 1951
    # attains pensionable age at 65, on 6 November 2016. Seven paydays at
    # 12% x (30,000 - 8,060) / 12 = 219.40.
    simulation = simulate(
        2016, [(D(1951, 11, 6), {"employment_income": 30_000, "is_male": True})]
    )
    result = values(simulation, "ni_class_1_employee", 2016)
    assert result[0] == pytest.approx(1_535.80, abs=0.01)


def test_esa_exempt_work_deducts_the_contributions_paid():
    # Born 6 December 1956, pay of £100,000 in 2022-23: eight paydays before
    # 66, seven of them at the 3.25% additional rate and one at 2%. Income tax
    # is 37,700 x 20% + 49,730 x 40% = 27,432, so the weekly figure is
    # (100,000 - 27,432 - Class 1) / 52. There, Class 1 is worked out on each
    # payday, with the monthly threshold of £823 until June and £1,048 from
    # July and £4,189 upper limit (SI 2001/1004 regs 11 and 12).
    # 3 x (445.995 + 134.6908) rounds per month to 3 x 580.69,
    # then 4 x (416.1825 + 134.6908) and 416.1825 + 82.8867.
    paydays = 3 * 580.69 + 4 * 550.87 + 499.07
    main = 8 * 0.1325 * (50_270 - 190 * 52) / 12
    additional = (7 * 0.0325 + 0.02) * (100_000 - 50_270) / 12
    simulation = simulate(2022, [(D(1956, 12, 6), {"employment_income": 100_000})])
    paid = values(simulation, "ni_class_1_employee", 2022)
    weekly = values(simulation, "esa_exempt_work_earnings", 2022)
    assert paid[0] == pytest.approx(main + additional, abs=0.02)
    assert weekly[0] == pytest.approx((100_000 - 27_432 - paydays) / 52, abs=0.001)


def test_minimum_income_floor_class_1_follows_each_payday():
    # With the option to deduct Class 1, the floor for 2025-26 is 35 hours a
    # week at £12.21: 35 x 12.21 x 52 = £22,222.20. Class 1 on it is 8% x
    # (22,222.20 - 12,570) = £772.18 a year, and seven paydays before 66 on
    # 6 November 2025 bear 7/12 of that, £450.44.
    simulation = simulate(
        2025,
        [
            (D(1959, 11, 6), {"self_employment_income": 5_000}),
            (D(1985, 7, 1), {"self_employment_income": 5_000}),
        ],
        reform={
            "gov.dwp.universal_credit.means_test.minimum_income_floor"
            ".self_employed_national_insurance": {"2025": False}
        },
    )
    result = values(simulation, "uc_minimum_income_floor_national_insurance", 2025)
    np.testing.assert_allclose(result, [450.44, 772.18], atol=0.01)


@pytest.mark.parametrize(
    "year, threshold, main_rate, extra_rate",
    [(2022, 11_908, 0.1273, 0.0273), (2023, 12_570, 0.115, 0.02)],
)
@pytest.mark.parametrize("pay", [30_000, 120_000])
def test_director_components_only_cover_liable_paydays(
    year, threshold, main_rate, extra_rate, pay
):
    # Six paydays each, on opposite sides of 6 October, then none.
    births = [D(year - age, 10, 6) for age in (16, 66, 70)]
    simulation = simulate(year, [(birth, director(pay)) for birth in births])
    liable_pay = pay / 2
    primary = main_rate * (min(liable_pay, 50_270) - threshold)
    additional = extra_rate * max(liable_pay - 50_270, 0)
    total = np.zeros(len(births))
    for component, charge in (("primary", primary), ("additional", additional)):
        name = f"ni_class_1_employee_{component}"
        annual = values(simulation, name, year)
        monthly = np.zeros(len(births))
        for payday in paydays(year):
            amount = values(simulation, name, f"{year}-{payday.month:02}")
            expected = [
                charge / 6 if 16 <= age_on(birth, payday) < 66 else 0
                for birth in births
            ]
            np.testing.assert_allclose(amount, expected, rtol=1e-6)
            monthly += amount
        np.testing.assert_allclose(monthly, annual, rtol=1e-6)
        total += annual
    np.testing.assert_allclose(
        total, values(simulation, "ni_class_1_employee", year), rtol=1e-6
    )
