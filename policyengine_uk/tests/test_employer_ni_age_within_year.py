"""Employer Class 1 National Insurance when an age limit falls inside the year.

SSCBA 1992 ss. 6(1), 9A and 9B test the earner's age when earnings are paid:
nothing is due under 16, and earnings up to the upper secondary threshold are
zero-rated under 21 (from 2015-16), or for an apprentice under 25 (from
2016-17). The model spreads pay evenly over the month ends from April to March.

Worked case, 2025-26, pay of £30,000 (£2,500 a month). On a payday when no zero
rate applies the model charges 15% x (2,500 - 5,000 / 12) = £312.50, and
£3,750 over twelve. Turning 21 on 6 October 2025 leaves six paydays (October to
March): £1,875. Turning 21 on 6 November leaves five: £1,562.50.

Regulation 11 instead sets £417 monthly, giving £312.45 per payment.
We calculate statutory monthly charges and isolate the annual approximation.
"""

import datetime

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

# SI 2001/1004 reg 11(3A)-(3C), each April version. Ordinary and upper
# limits for monthly and yearly earnings periods. AUST equals UST from 2016.
LAW = {
    2015: (676, 3_532, 8_112, 42_385),
    2016: (676, 3_583, 8_112, 43_000),
    2017: (680, 3_750, 8_164, 45_000),
    2018: (702, 3_863, 8_424, 46_350),
    2019: (719, 4_167, 8_632, 50_000),
    2020: (732, 4_167, 8_788, 50_000),
    2021: (737, 4_189, 8_840, 50_270),
    2022: (758, 4_189, 9_100, 50_270),
    2023: (758, 4_189, 9_100, 50_270),
    2024: (758, 4_189, 9_100, 50_270),
    2025: (417, 4_189, 5_000, 50_270),
    2026: (417, 4_189, 5_000, 50_270),
}
# Reg 10(e), before the model switched to the annual UST.
WEEKLY_UPPER = {2015: 815, 2016: 827, 2017: 866, 2018: 892, 2019: 962, 2020: 962}
COUNTRIES = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
RATE = "gov.hmrc.national_insurance.class_1.employer_scale[1].rate"
PROPERTY_SETTINGS = settings(
    max_examples=12,
    deadline=None,
    derandomize=True,
    suppress_health_check=list(HealthCheck),
)


def age_on(birth, day):
    # A 29 February birthday falls on the 28th in other years, as everywhere in
    # the model (policyengine_uk.utils.dates.add_months_to_yyyymmdd).
    if (birth.month, birth.day) == (2, 29):
        birth = birth.replace(day=28)
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def paydays(year):
    firsts = [datetime.date(year, month, 1) for month in range(5, 13)]
    firsts += [datetime.date(year + 1, month, 1) for month in range(1, 5)]
    return [first - datetime.timedelta(days=1) for first in firsts]


def payday_charges(year, birth, pay, apprentice):
    """Return statutory monthly NI and the annualised model comparison."""
    monthly, upper_monthly, annual, upper_annual = LAW[year]
    dates = paydays(year)

    def band(day):
        age = age_on(birth, day)
        if age < 16:
            return None
        return age < 21 or (year >= 2016 and apprentice and age < 25)

    split = band(dates[0]) != band(dates[-1])
    statutory_pence = 0
    annualised = 0
    for index, payday in enumerate(dates):
        upper = band(payday)
        if upper is None:
            continue
        # Levy Act 2021 s.5 and Repeal Act 2022 s.2.
        basis_points = 1500 if year >= 2025 else 1380
        if year == 2022 and payday < datetime.date(2022, 11, 6):
            basis_points = 1505
        # Equal whole-penny payments, remainder on the first paydays.
        pennies, extra = divmod(pay * 100, 12)
        limit = upper_monthly if upper else monthly
        taxable = max(pennies + (index < extra) - 100 * limit, 0)
        # Reg 12(1) rounds exact halfpennies down.
        statutory_pence += (taxable * basis_points + 4999) // 10000

        # #1807 retains April's rate outside split years.
        if year == 2022 and not split:
            basis_points = 1505
        start = annual
        if upper:
            start = 52 * WEEKLY_UPPER[year] if year in WEEKLY_UPPER else upper_annual
            if band(dates[0]) is None:
                if year == 2015:
                    start = upper_annual
                elif 2017 <= year <= 2020:
                    start = 12 * upper_monthly
        annualised += basis_points * max(pay - start, 0) / 120_000
    return statutory_pence / 100, annualised


def simulate(year, people, reform=None, inputs=None):
    """people: (date of birth, pay, apprentice), each in their own household.
    ``inputs`` go to every one of them."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, (birth, pay, apprentice) in enumerate(people):
        situation["people"][f"p{i}"] = {
            "age": {year: age_on(birth, datetime.date(year, 10, 6))},
            "date_of_birth": {year: int(birth.strftime("%Y%m%d"))},
            "employment_income": {year: pay},
            "is_apprentice": {year: apprentice},
            **{name: {year: value} for name, value in (inputs or {}).items()},
        }
        situation["benunits"][f"b{i}"] = {"members": [f"p{i}"]}
        situation["households"][f"h{i}"] = {
            "members": [f"p{i}"],
            "country": {year: COUNTRIES[i % 4]},
        }
    return Simulation(situation=situation, reform=reform)


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


D = datetime.date
CASES = [
    # date of birth, apprentice, pay, employer NI in 2025-26
    (D(2004, 10, 6), False, 30_000, 1_875.00),  # 6 paydays at 21
    (D(2004, 11, 6), False, 30_000, 1_562.50),  # 5 paydays at 21
    (D(2000, 10, 6), True, 30_000, 1_875.00),  # apprentice turning 25
    (D(2000, 11, 6), True, 30_000, 1_562.50),
    (D(2004, 4, 6), False, 30_000, 3_750.00),  # 21 all year
    (D(2005, 4, 6), False, 30_000, 0),  # 20 all year
    (D(2004, 10, 31), False, 30_000, 1_875.00),  # 21 on the October payday
    (D(2004, 11, 1), False, 30_000, 1_562.50),  # a day after it
    (D(2005, 3, 31), False, 30_000, 312.50),  # 21 on the last payday
    (D(2005, 4, 1), False, 30_000, 0),  # after the last payday
    # Turning 16: 15% x (60,270 - 50,270) / 12 = 125 a payday from then on.
    (D(2009, 10, 6), False, 60_270, 750.00),
    (D(2009, 11, 6), False, 60_270, 625.00),
    # An apprentice who turns 21 keeps the apprentice zero rate.
    (D(2004, 10, 6), True, 30_000, 0),
    # Pay at and around the secondary threshold, and none.
    (D(2004, 10, 6), False, 5_000, 0),
    (D(2004, 10, 6), False, 5_012, 0.90),  # 6 x 15% x 1
    (D(2004, 10, 6), False, 0, 0),
    (D(2004, 10, 6), False, -500, 0),
]


def test_employer_ni_follows_each_payday():
    simulation = simulate(2025, [(birth, pay, app) for birth, app, pay, _ in CASES])
    result = values(simulation, "ni_class_1_employer", 2025)
    np.testing.assert_allclose(result, [case[-1] for case in CASES], atol=0.01)


def test_apprentice_before_relief_keeps_full_year_precision():
    # s.9B began in 2016. Splitting April-October from November-March
    # introduces a float32 difference even though both use £8,112.
    simulation = simulate(2015, [(D(1990, 11, 6), 40_000, True)])
    charge = values(simulation, "ni_class_1_employer", 2015)
    assert charge[0] == np.float32(0.138) * np.float32(40_000 - 8_112)


def test_levy_repeal_during_apprentice_birthday_year():
    # Seven apprentice payments before repeal, four after, then March at 25.
    cases = [(D(1980, 3, 27), 95_376, False), (D(1998, 3, 27), 95_376, True)]
    expected = (
        (7 * 0.1505 + 4 * 0.138) * (95_376 - 50_270) + 0.138 * (95_376 - 9_100)
    ) / 12
    simulation = simulate(2022, cases)
    charge = values(simulation, "ni_class_1_employer", 2022)
    # A full-year adult still uses April's rate (#1807).
    assert charge[0] == np.float32(0.1505) * np.float32(95_376 - 9_100)
    assert charge[1] == pytest.approx(expected, abs=0.01)


def test_levy_repeal_in_employer_costs():
    cases = [(D(1998, 3, 27), 95_376, True)]
    simulation = simulate(2022, cases, reform={RATE: {"2022": 0.16}})
    # £7,026.98 using annual limits, as worked above.
    for variable in (
        "baseline_employer_cost",
        "adjusted_employer_cost",
        "employer_cost",
    ):
        assert values(simulation, variable, 2022)[0] == pytest.approx(
            102_402.98, abs=0.02
        )


def test_child_below_annual_upper_limit():
    # SI 2001/1004 reg 11(3B), £3,532 monthly and £42,385 annually.
    cases = [(D(1999, 10, 16), pay, False) for pay in (42_384, 42_385)]
    simulation = simulate(2015, cases)
    np.testing.assert_array_equal(
        values(simulation, "ni_class_1_employer", 2015), [0, 0]
    )


@pytest.mark.parametrize(
    "year,birth,pay,app,legal,model",
    [
        (2015, D(1999, 10, 16), 42_384, False, 0, 0),
        (2016, D(2000, 9, 15), 43_008, False, 0.98, 0.322),
        (2017, D(2001, 9, 21), 45_060, False, 4.83, 4.83),
        (2018, D(2002, 7, 11), 46_476, True, 12.42, 12.42),
        (2019, D(2003, 8, 22), 50_064, False, 5.52, 5.52),
        (2020, D(2004, 6, 6), 50_124, False, 13.80, 13.80),
        (2021, D(2000, 11, 6), 8_844, False, 0, 0.23),
        (2025, D(2000, 10, 7), 5_004, True, 0, 0.30),
        (2022, D(1998, 3, 27), 95_376, True, 7_027.29, 7_026.98),
        (2025, D(2004, 11, 6), 5_004, False, 0, 0.25),
        (2025, D(2004, 11, 6), 30_000, False, 1_562.25, 1_562.50),
        (2025, D(2004, 10, 6), 30_000, False, 1_874.70, 1_875),
    ],
)
def test_monthly_law_and_annual_approximation(year, birth, pay, app, legal, model):
    case = (birth, pay, app)
    assert payday_charges(year, *case) == pytest.approx((legal, model), abs=0.01)
    result = values(simulate(year, [case]), "ni_class_1_employer", year)
    assert result[0] == pytest.approx(model, abs=0.01)


def test_couple_members_keep_their_own_birthdays():
    situation = {
        "people": {
            "younger": {
                "age": {2025: 20},
                "date_of_birth": {2025: 20041106},
                "employment_income": {2025: 30_000},
            },
            "older": {
                "age": {2025: 40},
                "employment_income": {2025: 30_000},
            },
        },
        "benunits": {"b": {"members": ["younger", "older"]}},
        "households": {"h": {"members": ["younger", "older"]}},
    }
    result = values(Simulation(situation=situation), "ni_class_1_employer", 2025)
    np.testing.assert_allclose(result, [1_562.50, 3_750], atol=0.01)


people = st.lists(
    st.tuples(
        st.integers(14, 26),
        st.integers(0, 365),
        st.one_of(st.integers(0, 90_000), st.sampled_from([5_000, 9_100, 50_270])),
        st.booleans(),
    ),
    min_size=8,
    max_size=24,
)


@pytest.mark.parametrize("year", range(2015, 2027))
@PROPERTY_SETTINGS
@given(drawn=people)
def test_employer_ni_matches_payday_calculation(year, drawn):
    cases = [
        (D(year - age, 10, 6) - datetime.timedelta(days=days), pay, apprentice)
        for age, days, pay, apprentice in drawn
    ]
    result = values(simulate(year, cases), "ni_class_1_employer", year)
    expected = [payday_charges(year, *case)[1] for case in cases]
    np.testing.assert_allclose(result, expected, atol=0.03)


def test_salary_sacrifice_excess_follows_each_payday():
    # 2029-30: a £5,000 sacrifice is £3,000 over the £2,000 cap. Turning 21 on
    # 6 October 2029 leaves six paydays: 15% x 3,000 / 2 = £225.
    simulation = simulate(2029, [(D(2008, 10, 6), 30_000, False)])
    simulation.set_input(
        "pension_contributions_via_salary_sacrifice", 2029, np.array([5_000.0])
    )
    result = values(simulation, "salary_sacrifice_pension_ni_employer", 2029)
    assert result[0] == pytest.approx(225, abs=0.01)


def test_rate_rise_holds_employer_cost_across_a_birthday():
    # The rate rises from 15% to 16%. Turning 21 on 6 October 2025, half the
    # year is charged above £5,000 and half above the upper secondary
    # threshold. At £30,000, cost is 30,000 + 1,875 = £31,875, and pay P
    # solves P + 0.08 x (P - 5,000) = 31,875, so P = 32,275 / 1.08 = £29,884.26.
    # At £80,000 both halves are charged, so both sides of the equation bend.
    birth = D(2004, 10, 6)
    simulation = simulate(
        2025,
        [(birth, pay, False) for pay in (30_000, 5_000, 50_300, 80_000)],
        reform={RATE: {"2025": 0.16}},
    )
    baseline = values(simulation, "baseline_employer_cost", 2025)
    adjusted = values(simulation, "adjusted_employer_cost", 2025)
    cost = values(simulation, "employer_cost", 2025)
    pay = values(simulation, "employment_income", 2025)
    upper = 966.73 * 52
    assert baseline[0] == pytest.approx(31_875, abs=0.01)
    assert pay[0] == pytest.approx(32_275 / 1.08, abs=0.01)
    assert baseline[3] == pytest.approx(
        80_000 + 0.075 * 75_000 + 0.075 * (80_000 - upper), abs=0.02
    )
    np.testing.assert_allclose(adjusted, baseline, atol=0.02)
    np.testing.assert_allclose(cost, baseline, atol=0.02)


def test_no_pay_change_for_a_child_with_no_employer_ni():
    # Under 16 all year, no contributions are due before or after the rise.
    simulation = simulate(
        2025, [(D(2010, 5, 1), 60_000, False)], reform={RATE: {"2025": 0.16}}
    )
    change = values(simulation, "employer_ni_fixed_employer_cost_change", 2025)
    assert change[0] == 0


def test_a_29_february_birthday_falls_on_the_28_february_payday():
    # 2024-25: 13.8% x (30,000 - 9,100) / 12 = 240.35 for February and March.
    simulation = simulate(2024, [(D(2004, 2, 29), 30_000, False)])
    result = values(simulation, "ni_class_1_employer", 2024)
    assert result[0] == pytest.approx(480.70, abs=0.01)


def test_a_negative_rate_holds_employer_cost():
    # A 5% subsidy above £5,000. At 40, cost is 30,000 + 3,750 = £33,750, and
    # pay P solves P - 0.05 x (P - 5,000) = 33,750: 33,500 / 0.95 = £35,263.16.
    people = [(D(1985, 1, 1), 30_000, False), (D(2004, 10, 6), 80_000, False)]
    simulation = simulate(2025, people, reform={RATE: {"2025": -0.05}})
    pay = values(simulation, "employment_income", 2025)
    assert pay[0] == pytest.approx(33_500 / 0.95, abs=0.01)
    np.testing.assert_allclose(
        values(simulation, "adjusted_employer_cost", 2025),
        values(simulation, "baseline_employer_cost", 2025),
        atol=0.02,
    )


def test_an_upper_threshold_reform_moves_nobody_outside_its_band():
    simulation = simulate(
        2025,
        [(D(1985, 1, 1), 123_456, False)],
        reform={
            "gov.hmrc.national_insurance.class_1.thresholds.upper_secondary_threshold": {
                "2025": 500
            }
        },
    )
    change = values(simulation, "employer_ni_fixed_employer_cost_change", 2025)
    assert change[0] == 0


def test_upper_threshold_reform_in_mixed_households():
    adults = [
        (D(1985, 1, 1), pay, False) for pay in (123_456, 234_567, 999_999, 2_000_001)
    ]
    simulation = simulate(
        2025,
        [(D(2004, 10, 1), 30_000, False), *adults],
        reform={
            "gov.hmrc.national_insurance.class_1.thresholds.upper_secondary_threshold": {
                "2025": 500
            }
        },
    )
    change = values(simulation, "employer_ni_fixed_employer_cost_change", 2025)
    # Six months on £4,000 more taxable pay, with both bands now marginal.
    assert change[0] == pytest.approx(-300 / 1.15, abs=0.01)
    np.testing.assert_array_equal(change[1:], 0)


def test_full_year_salary_sacrifice_preserves_incremental_charge():
    simulation = simulate(
        2029, [(D(1980, 5, 1), pay, False) for pay in (500_000, 10_000_000)]
    )
    simulation.set_input(
        "pension_contributions_via_salary_sacrifice", 2029, np.array([5_001.0, 5_001.0])
    )
    result = values(simulation, "salary_sacrifice_pension_ni_employer", 2029)
    np.testing.assert_array_equal(result, np.float32(0.15) * np.float32(5_001 - 2_000))


@pytest.mark.parametrize("reform", [None, {RATE: {"2015": 0.16}}])
def test_six_eligible_paydays_either_side_of_october_sixth(reform):
    cases = [(D(1999, 10, day), 42_384, False) for day in (5, 6, 7)]
    simulation = simulate(2015, cases, reform)
    for variable in ("ni_class_1_employer", "employer_ni_fixed_employer_cost_change"):
        np.testing.assert_array_equal(values(simulation, variable, 2015), 0)


def test_birthday_by_first_payday_keeps_april_rate():
    # #1807: £20,900 at April's 15.05%, despite repeal in November.
    cases = [(D(2001, 4, day), 30_000, False) for day in (7, 30)]
    simulation = simulate(2022, cases)
    for case in cases:
        assert payday_charges(2022, *case)[0] == 3_037.19
    np.testing.assert_allclose(
        values(simulation, "ni_class_1_employer", 2022), 3_145.45, atol=0.01
    )


@pytest.mark.parametrize("apprentice", [False, True])
@pytest.mark.parametrize("veteran,site", [(True, False), (False, True), (True, True)])
def test_elected_relief_beside_a_birthday(veteran, site, apprentice):
    """With a claim no birthday splits the year: the model takes the age of the
    year and the highest limit at that age.

    The limits are £966.73 x 52 = £50,269.96 by age, £50,270 for a veteran and
    £25,000 at a special tax site (NIC Act 2022 s.8). By law an election applies
    instead of the zero rate by age. So the model's £1,459.51 at 16 with a site
    claim isn't the law's: six payments of £5,000 above £2,083 are £2,625.30.
    """
    pay = 60_000
    births = [datetime.date(2025 - age, 10, 6) for age in (16, 21, 25, 40)]
    people = [(birth, pay, apprentice) for birth in births]
    by_age = 966.73 * 52
    elected = 50_270 if veteran else 25_000
    young = max(by_age, elected)
    # (paydays, limit) for each person, from April to March.
    expected = [
        [(12, young)],
        [(12, young if apprentice else elected)],
        [(12, elected)],
        [(12, elected)],
    ]
    due = [
        sum(0.15 * n / 12 * (pay - limit) for n, limit in person) for person in expected
    ]
    simulation = simulate(
        2025,
        people,
        inputs={
            "claims_veteran_employer_ni_relief": veteran,
            "claims_special_tax_site_employer_ni_relief": site,
        },
    )
    charge = simulation.calculate("ni_class_1_employer", 2025)
    np.testing.assert_allclose(charge, due, atol=0.01)
    cost = simulation.calculate("adjusted_employer_cost", 2025)
    np.testing.assert_allclose(cost, pay + np.array(due), atol=0.01)


@pytest.mark.parametrize(
    "birth,pay,apprentice,charge",
    [
        # 12 x 15% x (£60,000 - £25,000) / 12, and so on. By monthly limits of
        # £2,083 the law has £5,250.60, £1,650.60 and £3,790.80.
        (D(2004, 10, 6), 60_000, False, 5_250.00),
        (D(2000, 10, 6), 36_000, True, 1_650.00),
        (D(2004, 10, 6), 50_268, False, 3_790.20),
    ],
)
def test_a_claim_for_the_year_beats_the_zero_rate_by_age(
    birth, pay, apprentice, charge
):
    """A site claim on every payment (s.1(1)(c)), and the same person without."""
    claims = {"claims_special_tax_site_employer_ni_relief": True}
    people = [(birth, pay, apprentice)]
    claimed = simulate(2025, people, inputs=claims)
    assert values(claimed, "ni_class_1_employer", 2025) == pytest.approx(
        [charge], abs=0.01
    )
    # Without a claim, six paydays have the limit by age and six £5,000.
    without = 0.15 / 2 * (max(pay - 966.73 * 52, 0) + pay - 5_000)
    assert values(simulate(2025, people), "ni_class_1_employer", 2025) == (
        pytest.approx([without], abs=0.01)
    )


@pytest.mark.parametrize("year", [2022, 2025, 2027])
def test_a_claim_gives_one_charge_for_the_year(year):
    """Every birthday from the 15th to the 26th, in each month of the tax year:
    age of the year, one limit, no split."""
    births = [
        datetime.date(year + (month < 4) - age, month, 20)
        for age in range(15, 27)
        for month in range(1, 13)
    ]
    people = [(birth, 60_000, i % 2 == 0) for i, birth in enumerate(births)]
    for claim in ("veteran", "special_tax_site"):
        claims = {f"claims_{claim}_employer_ni_relief": True}
        simulation = simulate(year, people, inputs=claims)
        parameters = simulation.tax_benefit_system.parameters(f"{year}-04-30")
        rate = parameters.gov.hmrc.national_insurance.class_1.employer_scale.rates[1]
        limit = values(simulation, "ni_class_1_employer_threshold", year)
        due = values(simulation, "age", year) >= 16
        np.testing.assert_allclose(
            values(simulation, "ni_class_1_employer", year),
            due * rate * np.maximum(60_000 - limit, 0),
            atol=0.01,
        )


@pytest.mark.parametrize("claim, limit", [("special_tax_site", 0), ("veteran", 270)])
def test_a_claim_in_the_year_of_a_sixteenth_birthday_keeps_one_cost(claim, limit):
    """Sixteen on 6 November 2025, £60,000, a 16% rate from 2025.

    Employer cost counts the contributions above the highest limit whatever the
    age: £966.73 x 52 = £50,269.96 by age (£50,270 for a veteran). So 60,000 +
    15% x 9,730.04 = £61,459.51, and pay falls to (61,459.51 + 16% x 50,269.96)
    / 1.16 = £59,916.12. The charge itself is nil at the age of the year.
    """
    start = 50_270 if limit else 966.73 * 52
    cost = 60_000 + 0.15 * (60_000 - start)
    claims = {f"claims_{claim}_employer_ni_relief": True}
    people = [(D(2009, 11, 6), 60_000, False)]
    simulation = simulate(2025, people, {RATE: {"2025": 0.16}}, inputs=claims)
    pay = (cost + 0.16 * start) / 1.16
    for variable, expected in {
        "ni_class_1_employer": 0,
        "baseline_employer_cost": cost,
        "adjusted_employer_cost": cost,
        "employer_ni_fixed_employer_cost_change": pay - 60_000,
        "employment_income": pay,
    }.items():
        actual = simulation.calculate(variable, 2025)[0]
        assert actual == pytest.approx(expected, abs=0.02), variable


def test_a_claim_leaves_other_people_alone():
    births = [D(2004, 10, 6), D(2009, 10, 6), D(1985, 1, 1)]
    people = [(birth, 60_000, False) for birth in births]
    alone = values(simulate(2025, people), "ni_class_1_employer", 2025)
    site = "claims_special_tax_site_employer_ni_relief"
    beside = simulate(2025, [(births[0], 60_000, False), *people])
    beside.set_input(site, 2025, np.array([True, False, False, False]))
    charges = values(beside, "ni_class_1_employer", 2025)
    np.testing.assert_array_equal(charges[1:], alone)
    assert charges[0] == pytest.approx(5_250, abs=0.01)


def test_elected_relief_beside_a_birthday_at_a_fixed_cost():
    """A 16% rate from 2026 keeps the employer's cost: pay falls instead."""
    birth = datetime.date(2005, 10, 6)
    claims = {"claims_special_tax_site_employer_ni_relief": True}
    simulation = simulate(
        2026, [(birth, 60_000, False)], {RATE: {"2026": 0.16}}, inputs=claims
    )
    # The claim holds all year, beside a 21st birthday on 6 October 2026 too.
    cost = 60_000 + 0.15 * (60_000 - 25_000)
    pay = (cost + 0.16 * 25_000) / 1.16
    for variable, expected in {
        "baseline_employer_cost": cost,
        "adjusted_employer_cost": cost,
        "employment_income": pay,
    }.items():
        actual = simulation.calculate(variable, 2026)[0]
        assert actual == pytest.approx(expected, abs=0.02), variable
