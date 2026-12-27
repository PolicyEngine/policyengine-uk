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
        (None, 891.60, 9 * 74.24 + 3 * 61.87),
        ({SCALE + "[1].rate": {"2023": 0.20}}, 1486.01, 1486.01),
        (NoEmployeeNI, 0, 0),
        ({SCALE + "[1].threshold": {"2023": 250}}, 840, 840),
    ],
)
def test_employee_ni_reform(reform, paid, deduction):
    # £20,000 less 52 × £241.73 (or £250) for liability. Without reform
    # the deduction uses (£20,000 / 12 - £1,048) × 12% for nine months and
    # 10% for three.
    sim = carer(
        "2023",
        reform=reform,
        employment_income=20000,
        employee_pension_contributions=4000,
    )
    assert sim.calculate("ni_class_1_employee", 2023)[0] == pytest.approx(
        paid, abs=0.005
    )
    # PAYE on £16,000, then half the employee pension.
    assert sim.calculate("carers_allowance_earnings", 2023)[0] == pytest.approx(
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
    # £1,100 a month with £500 a month of care charges. Payroll takes
    # 3 x £36.70, 4 x £6.89 and 5 x £6.24 = £168.86. Tax is 20% of £630.
    # Net earnings are £132.79 a week, over the £132 limit.
    sim = carer("2022", employment_income=13200, carers_allowance_care_charges=6000)
    assert sim.calculate("carers_allowance_earnings", 2022)[0] == pytest.approx(
        13200 - 126 - 168.86 - 6000, abs=0.001
    )
    assert sim.calculate("carers_allowance", 2022)[0] == 0


@pytest.mark.parametrize(
    "year,limit,rate,annual_ni",
    [
        ("2022", 132, 69.70, 3 * 36.70 + 4 * 6.89 + 5 * 6.24),
        ("2023", 139, 76.75, 9 * 6.24 + 3 * 5.20),
    ],
)
@pytest.mark.parametrize("country", ["ENGLAND", "SCOTLAND"])
@pytest.mark.parametrize("pence", [-1, 0, 1])
def test_weekly_boundary(year, limit, rate, annual_ni, country, pence):
    # £1,100 a month. Net-pay contributions leave no taxable pay above the
    # allowance.
    net = 52 * (limit + pence / 100)
    pension = round(2 * (13200 - annual_ni - net), 2)
    sim = carer(
        year, country, employment_income=13200, employee_pension_contributions=pension
    )
    assert sim.calculate("carers_allowance_earnings", year)[0] == pytest.approx(
        net, abs=0.001
    )
    assert sim.calculate("carers_allowance", year)[0] == pytest.approx(
        52 * rate if pence <= 0 else 0, abs=0.001
    )


def test_trader():
    sim = carer(
        "2026", self_employment_income=15000, personal_pension_contributions=7700
    )
    assert sim.calculate("carers_allowance_earnings", 2026)[0] == pytest.approx(
        15000 - (15000 - 12570) * 0.26 - 3850, abs=0.001
    )


@pytest.mark.parametrize(
    "pay,annual_ni",
    [
        # Pay above £1,048 x 12, times 12% / 12 and then 10% / 12.
        (13469.49, 9 * 8.93 + 3 * 7.45),  # £8.9349 and £7.44575
        (13469.50, 9 * 8.93 + 3 * 7.45),  # £8.935 exactly and £7.4458...
        (13469.60, 9 * 8.94 + 3 * 7.45),  # £8.936 and £7.4467
    ],
)
def test_monthly_halfpenny(pay, annual_ni):
    sim = carer("2023", employment_income=pay, employee_pension_contributions=6000)
    assert sim.calculate("carers_allowance_earnings", 2023)[0] == pytest.approx(
        pay - annual_ni - 3000, abs=0.001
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
    sim = carer("2023", employment_income=60000, employee_pension_contributions=48000)
    ni = 9 * (376.92 + 16.22) + 3 * (314.10 + 16.22)
    assert sim.calculate("carers_allowance_earnings", 2023)[0] == pytest.approx(
        60000 - ni - 24000, abs=0.001
    )


def test_unverified_monthly_thresholds_keep_liability():
    sim = carer(
        "2027", employment_income=13463.28, employee_pension_contributions=5566.56
    )
    assert sim.calculate("carers_allowance_earnings", 2027)[0] == pytest.approx(
        13463.28 - (13463.28 - 241.73 * 52) * 0.08 - 2783.28, abs=0.001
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
@pytest.mark.parametrize("year", ["2023", "2026"])
def test_entered_contributions(year, inputs, ni):
    sim = carer(
        year,
        employment_income=13463.28,
        employee_pension_contributions=5566.56,
        **inputs,
    )
    assert sim.calculate("carers_allowance_earnings", year)[0] == pytest.approx(
        13463.28 - ni - 2783.28, abs=0.001
    )
    assert sim.calculate("carers_allowance", year)[0] == (
        pytest.approx(4495.40 if (year, ni) == ("2026", 72) else 0, abs=0.001)
    )


@pytest.mark.parametrize(
    "inputs,ni",
    [
        ({"ni_class_1_employee_primary": 2400}, 2400 + 12 * 16.22),
        ({"ni_class_1_employee_additional": 120}, 9 * 376.92 + 3 * 314.10 + 120),
    ],
)
def test_one_entered_band(inputs, ni):
    # £5,000 per month. Only estimate the missing band.
    sim = carer(
        "2023", employment_income=60000, employee_pension_contributions=48000, **inputs
    )
    assert sim.calculate("carers_allowance_earnings", 2023)[0] == pytest.approx(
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


# Homes with the same pay and pension contributions whose payroll differs. The
# law's award depends on the contributions actually paid. Without that entry
# the award is the one in the fourth place of each row.
PAYROLLS = [
    (2015, 9363.12, 6973.20, 3229.20),
    (2017, 9360, 6367.92, 0),
    (2019, 11300.40, 9166.72, 0),
    (2020, 12230.60, 10496.33, 0),
    (2026, 13440, 5524.56, 4495.40),
]


@pytest.mark.parametrize("year,pay,pension,award", PAYROLLS)
def test_award_without_actual_contributions(year, pay, pension, award):
    # Right for the weekly, two-job and director payrolls below.
    sim = carer(
        str(year), employment_income=pay, employee_pension_contributions=pension
    )
    assert sim.calculate("carers_allowance", year)[0] == pytest.approx(award, abs=0.001)


@pytest.mark.parametrize(
    "year,ni,earnings,award",
    [
        # Weekly pay. £25.06 × 12% rounds to £3.01, £23 × 12% to £2.76.
        (2015, 3.01 * 52, 5720, 3229.20),
        (2017, 2.76 * 52, 6032.52, 0),
        # Two equal jobs with unrelated employers. Neither reaches the
        # primary threshold, so only half the work pension comes off.
        (2019, 0, 6717.04, 0),
        (2020, 0, 6982.435, 0),
        # A director all year. (£13,440 - £12,570) × 8%.
        (2026, 69.60, 10608.12, 4495.40),
        # £900 and £1,340 in turn. Only the six £1,340 months exceed £1,048.
        # Regulation 8(3) averages a cycle like this one.
        (2026, 6 * 23.36, 10537.56, 4495.40),
        # The same pay in one job in twelve equal months.
        (2015, 12 * 12.99, 5720.64, 0),
        (2017, 12 * 12, 6032.04, 3260.40),
        (2019, 12 * 26.72, 6396.40, 3439.80),
        (2020, 12 * 27.27, 6655.195, 3497),
        (2026, 12 * 5.76, 10608.60, 0),
    ],
)
def test_actual_payroll_deduction(year, ni, earnings, award):
    pay, pension = next(row[1:3] for row in PAYROLLS if row[0] == year)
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
    "ni,award",
    [
        # Twelve payments of £1,131. £83 × 12% nine times, then × 10%.
        (None, 0),
        (9 * 9.96 + 3 * 8.30, 0),
        # Known limit. Thirteen payments of £1,044 over the £967 threshold.
        # £77 × 12% ten times, then × 10%. The entry restores the award.
        (10 * 9.24 + 3 * 7.70, 3991),
    ],
)
def test_four_weekly_pay_in_2023(ni, award):
    entry = {} if ni is None else {"ni_class_1_employee": ni}
    sim = carer(
        "2023",
        employment_income=13572,
        carers_allowance_care_charges=6027.84,
        **entry,
    )
    deduction = 114.54 if ni is None else ni
    assert sim.calculate("carers_allowance_earnings", 2023)[0] == pytest.approx(
        13572 - 200.40 - deduction - 6027.84, abs=0.001
    )
    assert sim.calculate("carers_allowance", 2023)[0] == pytest.approx(award, abs=0.001)


def test_a_declared_director_leaves_others_alone():
    # Two families with the same pay in 2026-27. The director's £69.60 leaves
    # £204.01 a week. The other carer keeps the modelled £69.6032.
    people = {
        name: {
            "age": {"2026": 45},
            "care_hours": {"2026": 40},
            "employment_income": {"2026": 13440},
            "employee_pension_contributions": {"2026": 5523.76},
            "is_full_year_category_a_director": {"2026": name == "director"},
        }
        for name in ("director", "employee")
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {name: {"members": [name]} for name in people},
            "households": {
                name: {"members": [name], "country": {"2026": "ENGLAND"}}
                for name in people
            },
        }
    )
    assert sim.calculate("carers_allowance", 2026).tolist() == pytest.approx(
        [0, 4495.40], abs=0.001
    )


@pytest.mark.parametrize("director", [False, True])
def test_directors_after_the_checked_years(director):
    sim = carer(
        "2027",
        employment_income=13440,
        employee_pension_contributions=5523.76,
        is_full_year_category_a_director=director,
    )
    assert sim.calculate("carers_allowance_earnings", 2027)[0] == pytest.approx(
        13440 - 69.6032 - 2761.88, abs=0.001
    )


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
