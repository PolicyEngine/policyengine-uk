"""Hand calculations for the employee NI deduction in the carer earnings test."""

import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation


def carer(year, country="ENGLAND", reform=None, **inputs):
    person = {"age": 45, "care_hours": 40, **inputs}
    return Simulation(
        reform=reform,
        situation={
            "people": {"carer": {k: {year: v} for k, v in person.items()}},
            "benunits": {"family": {"members": ["carer"]}},
            "households": {"home": {"members": ["carer"], "country": {year: country}}},
        },
    )


class NoEmployeeNI(Reform):
    def apply(self):
        self.neutralize_variable("ni_class_1_employee")


SCALE = "gov.hmrc.national_insurance.class_1.employee_scale"


@pytest.mark.parametrize(
    "reform,paid,deduction",
    [
        (None, 594.40, 12 * 49.49),
        ({SCALE + "[1].rate": {"2025": 0.20}}, 1486.01, 1486.01),
        (NoEmployeeNI, 0, 0),
        ({SCALE + "[1].threshold": {"2025": 250}}, 560, 560),
    ],
)
def test_employee_ni_reform(reform, paid, deduction):
    # £20,000 less 52 × £241.73 (or £250) for liability. Without reform
    # the deduction uses (£20,000 / 12 - £1,048) × 8% per month.
    sim = carer(
        "2025",
        reform=reform,
        employment_income=20000,
        employee_pension_contributions=4000,
    )
    assert sim.calculate("ni_class_1_employee", 2025)[0] == pytest.approx(
        paid, abs=0.005
    )
    # PAYE on £16,000, then half the employee pension.
    assert sim.calculate("carers_allowance_earnings", 2025)[0] == pytest.approx(
        20000 - 686 - 2000 - deduction, abs=0.005
    )


def test_director_rounds_combined_bands():
    # £38,362 × 12.73% + £0.10 × 2.73% = £4,883.48533.
    sim = carer(
        "2022",
        employment_income=50270.10,
        employee_pension_contributions=40000,
        is_full_year_category_a_director=True,
    )
    assert sim.calculate("carers_allowance_earnings", 2022)[0] == pytest.approx(
        50270.10 - 20000 - 4883.49, abs=0.002
    )


def test_carer_at_the_limit():
    # Annual director band: (12,258 - 11,908) x 12.73% = 44.555 -> 44.55.
    sim = carer(
        "2022",
        employment_income=12258,
        personal_pension_contributions=10697.86,
        is_full_year_category_a_director=True,
    )
    assert sim.calculate("carers_allowance", 2022)[0] == 0
    assert sim.calculate("carers_allowance_earnings", 2022)[0] == pytest.approx(
        132.01 * 52, abs=0.001
    )
    assert sim.calculate("ni_class_1_employee", 2022)[0] == pytest.approx(
        44.555, abs=0.0001
    )


def test_monthly_deduction():
    # (13,462.89 - 1048 x 12) x 8% / 12 -> 5.91 each month.
    sim = carer(
        "2025", employment_income=13462.89, personal_pension_contributions=6040.72
    )
    assert sim.calculate("carers_allowance", 2025)[0] == 0
    assert sim.calculate("carers_allowance_earnings", 2025)[0] == pytest.approx(
        13462.89 - 178.578 - 12 * 5.91 - 3020.36, abs=0.001
    )


@pytest.mark.parametrize(
    "year,limit,rate,pay,monthly_ni,country",
    [
        # (9,000.40 - 672 x 12) x 12% / 12 = 9.364.
        ("2015", 110, 62.10, 9000.40, 9.36, "ENGLAND"),
        ("2024", 151, 81.90, 13462.89, 5.91, "ENGLAND"),
        ("2026", 204, 86.45, 13462.89, 5.91, "ENGLAND"),
        ("2026", 204, 86.45, 13462.89, 5.91, "SCOTLAND"),
    ],
)
@pytest.mark.parametrize("pence", [-1, 0, 1])
def test_weekly_boundary(year, limit, rate, pay, monthly_ni, country, pence):
    # Net-pay contributions leave no taxable pay above the allowance.
    net = 52 * (limit + pence / 100)
    pension = round(2 * (pay - monthly_ni * 12 - net), 2)
    sim = carer(
        year, country, employment_income=pay, employee_pension_contributions=pension
    )
    benefit = "carer_support_payment" if country == "SCOTLAND" else "carers_allowance"
    assert sim.calculate("carers_allowance_earnings", year)[0] == pytest.approx(
        net, abs=0.001
    )
    assert sim.calculate(benefit, year)[0] == pytest.approx(
        52 * rate if pence <= 0 else 0, abs=0.001
    )


def test_trader():
    sim = carer(
        "2026", self_employment_income=15000, personal_pension_contributions=7700
    )
    assert sim.calculate("carers_allowance_earnings", 2026)[0] == pytest.approx(
        15000 - (15000 - 12570) * 0.26 - 3850, abs=0.001
    )


def test_rounding_up_restores_award():
    # (13,469.50 - 12,576) x 8% / 12 = 5.9569... -> 5.96.
    sim = carer(
        "2026", employment_income=13469.50, employee_pension_contributions=5578.96
    )
    assert sim.calculate("carers_allowance_earnings", 2026)[0] == pytest.approx(
        10608.50, abs=0.001
    )
    assert sim.calculate("carers_allowance", 2026)[0] == pytest.approx(
        86.45 * 52, abs=0.001
    )


def test_monthly_halfpenny():
    # (13,469.25 - 12,576) x 8% / 12 = 5.955 exactly.
    sim = carer("2026", employment_income=13469.25, employee_pension_contributions=6000)
    assert sim.calculate("carers_allowance_earnings", 2026)[0] == pytest.approx(
        13469.25 - 12 * 5.95 - 3000, abs=0.001
    )


def test_supplied_director_deduction():
    sim = carer(
        "2022",
        employment_income=12258,
        ni_class_1_employee=120,
        is_full_year_category_a_director=True,
    )
    assert sim.calculate("carers_allowance_earnings", 2022)[0] == pytest.approx(
        12258 - 120, abs=0.001
    )


@pytest.mark.parametrize(
    "year,country,pay,pension,earnings,award",
    [
        # (£831.35 - £680) × 12% = £18.162 per month.
        ("2017", "ENGLAND", 9976.20, 7452.48, 6032.04, 3260.40),
        # (£1,121.94 - £1,048) × 8% = £5.9152 per month.
        ("2026", "ENGLAND", 13463.28, 5566.56, 10608.96, 0),
        ("2026", "SCOTLAND", 13463.28, 5566.56, 10608.96, 0),
    ],
)
def test_monthly_earnings_limit(year, country, pay, pension, earnings, award):
    sim = carer(
        year, country, employment_income=pay, employee_pension_contributions=pension
    )
    benefit = "carer_support_payment" if country == "SCOTLAND" else "carers_allowance"
    assert sim.calculate(benefit, year)[0] == pytest.approx(award, abs=0.001)
    assert sim.calculate("carers_allowance_earnings", year)[0] == pytest.approx(
        earnings, abs=0.001
    )


@pytest.mark.parametrize(
    "year,annual_ni",
    [
        # Monthly pay £1,100. July 2022 changes the threshold and November the rate.
        ("2022", 3 * 36.70 + 4 * 6.89 + 5 * 6.24),
        # The rate falls from 12% to 10% in January 2024.
        ("2023", 9 * 6.24 + 3 * 5.20),
    ],
)
def test_monthly_changes(year, annual_ni):
    sim = carer(year, employment_income=13200, employee_pension_contributions=2400)
    assert sim.calculate("carers_allowance_earnings", year)[0] == pytest.approx(
        13200 - annual_ni - 1200, abs=0.001
    )


def test_monthly_upper_limit():
    # £5,000 a month, with no PAYE after net-pay pension contributions.
    sim = carer("2026", employment_income=60000, employee_pension_contributions=48000)
    ni = (4189 - 1048) * 0.08 + (5000 - 4189) * 0.02
    assert sim.calculate("carers_allowance_earnings", 2026)[0] == pytest.approx(
        60000 - 12 * ni - 24000, abs=0.001
    )


def test_unverified_monthly_thresholds_keep_liability():
    sim = carer(
        "2027", employment_income=13463.28, employee_pension_contributions=5566.56
    )
    assert sim.calculate("carers_allowance_earnings", 2027)[0] == pytest.approx(
        13463.28 - (13463.28 - 241.73 * 52) * 0.08 - 2783.28, abs=0.001
    )


@pytest.mark.parametrize(
    "pay,pension,monthly_ni",
    [(13463.21, 6000, 5.91), (13463.50, 5566.96, 5.92)],
)
def test_monthly_pay_near_rounding_boundary(pay, pension, monthly_ni):
    # At 8% above £1,048 these give £5.91473... and £5.91666...
    sim = carer("2026", employment_income=pay, employee_pension_contributions=pension)
    earnings = pay - monthly_ni * 12 - pension / 2
    assert sim.calculate("carers_allowance_earnings", 2026)[0] == pytest.approx(
        earnings, abs=0.001
    )
    assert sim.calculate("carers_allowance", 2026)[0] == pytest.approx(
        4495.40 if earnings < 204.01 * 52 else 0, abs=0.001
    )


@pytest.mark.parametrize(
    "inputs,ni",
    [
        ({"ni_class_1_employee_primary": 71.04}, 71.04),
        ({"ni_class_1_employee": 71.04}, 71.04),
        ({"ni_class_1_employee_primary": 60}, 60),
        ({"ni_class_1_employee_primary": 60, "ni_class_1_employee_additional": 12}, 72),
        ({"ni_class_1_employee": 71.04, "ni_class_1_employee_primary": 60}, 71.04),
    ],
)
def test_entered_contributions(inputs, ni):
    sim = carer(
        "2026",
        employment_income=13463.28,
        employee_pension_contributions=5566.56,
        **inputs,
    )
    assert sim.calculate("carers_allowance_earnings", 2026)[0] == pytest.approx(
        13463.28 - ni - 2783.28, abs=0.001
    )
    assert sim.calculate("carers_allowance", 2026)[0] == (
        pytest.approx(4495.40 if ni == 72 else 0, abs=0.001)
    )


@pytest.mark.parametrize(
    "inputs,ni",
    [
        ({"ni_class_1_employee_primary": 2400}, 2400 + 12 * 16.22),
        ({"ni_class_1_employee_additional": 120}, 12 * 251.28 + 120),
    ],
)
def test_one_entered_band(inputs, ni):
    # £5,000 per month. Only estimate the missing band.
    sim = carer(
        "2026", employment_income=60000, employee_pension_contributions=48000, **inputs
    )
    assert sim.calculate("carers_allowance_earnings", 2026)[0] == pytest.approx(
        60000 - ni - 24000, abs=0.001
    )


def test_entered_director_primary():
    sim = carer(
        "2022",
        employment_income=12258,
        ni_class_1_employee_primary=120,
        is_full_year_category_a_director=True,
    )
    assert sim.calculate("carers_allowance_earnings", 2022)[0] == pytest.approx(
        12258 - 120, abs=0.001
    )


@pytest.mark.parametrize(
    "year,pay,pension,ni,earnings,award",
    [
        # Weekly pay. £25.06 × 12% rounds to £3.01, £23 × 12% to £2.76.
        (2015, 180.06 * 52, 6973.20, 3.01 * 52, 5720, 3229.20),
        (2017, 180 * 52, 6367.92, 2.76 * 52, 6032.52, 0),
        # Two equal jobs with unrelated employers. Neither reaches the
        # primary threshold, so only half the work pension comes off.
        (2019, 11300.40, 9166.72, 0, 6717.04, 0),
        (2020, 12230.60, 10496.33, 0, 6982.435, 0),
        # Director status omitted. (£13,440 - £12,570) × 8%.
        (2026, 13440, 5524.56, 69.60, 10608.12, 4495.40),
        # Alternating pay and a midyear fall. Only the six £1,340
        # months exceed £1,048. Each contributes £23.36.
        (2026, 13440, 5524.56, sum([0, 23.36] * 6), 10537.56, 4495.40),
        (2026, 13440, 5524.56, sum([23.36] * 6 + [0] * 6), 10537.56, 4495.40),
    ],
)
def test_actual_payroll_deduction(year, pay, pension, ni, earnings, award):
    if ni == 0:
        # Known limit for two jobs. Without an explicit zero, the one-job
        # estimate deducts NI and incorrectly awards all 52 weeks.
        estimated = carer(
            str(year), employment_income=pay, employee_pension_contributions=pension
        )
        weekly_rate = {2019: 66.15, 2020: 67.25}[year]
        assert estimated.calculate("carers_allowance", year)[0] == pytest.approx(
            52 * weekly_rate, abs=0.01
        )
    sim = carer(
        str(year),
        employment_income=pay,
        employee_pension_contributions=pension,
        ni_class_1_employee=ni,
    )
    assert sim.calculate("carers_allowance_earnings", year)[0] == pytest.approx(
        earnings, abs=0.001
    )
    assert sim.calculate("carers_allowance", year)[0] == pytest.approx(award, abs=0.001)


@pytest.mark.parametrize(
    "year,pension,earnings,award",
    [
        # Annual bands. (£13,440 - £9,568) × 12% = £464.64.
        (2021, 5524.56, 10213.08, 0),
        (2021, 12639.76, 6655.48, 3515.20),
        (2021, 12637.68, 6656.52, 0),
        # The 2023–24 director rate is 11.5% on £870.
        (2023, 5524.56, 10577.67, 0),
        # £69.60 in 2026–27. Weekly earnings £204 and £204.01.
        (2026, 5524.56, 10608.12, 4495.40),
        (2026, 5523.76, 10608.52, 0),
    ],
)
def test_annual_director_deduction(year, pension, earnings, award):
    sim = carer(
        str(year),
        employment_income=13440,
        employee_pension_contributions=pension,
        is_full_year_category_a_director=True,
    )
    assert sim.calculate("carers_allowance_earnings", year)[0] == pytest.approx(
        earnings, abs=0.001
    )
    assert sim.calculate("carers_allowance", year)[0] == pytest.approx(award, abs=0.001)


@pytest.mark.parametrize("pension,award", [(5524.56, 4495.40), (5523.60, 0)])
def test_northern_ireland_keeps_modelled_ni(pension, award):
    sim = carer(
        "2026",
        "NORTHERN_IRELAND",
        employment_income=13440,
        employee_pension_contributions=pension,
    )
    assert sim.calculate("carers_allowance_earnings", 2026)[0] == pytest.approx(
        13440 - pension / 2 - (13440 - 241.73 * 52) * 0.08, abs=0.001
    )
    assert sim.calculate("carers_allowance", 2026)[0] == pytest.approx(award, abs=0.001)
