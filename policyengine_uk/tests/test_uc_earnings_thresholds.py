"""The Universal Credit earnings thresholds against a rule written out by hand.

Regulation 90 of the Universal Credit Regulations 2013 sets a claimant's
threshold as the pay for a number of weekly hours at a minimum wage rate, and
regulation 99(6) sets the administrative earnings threshold. The model reads
both on 6 October. The tables here are transcribed from the amending
regulations, not read from the parameter files, and the thresholds are worked
out in exact fractions.
"""

import math
import random
from fractions import Fraction

import numpy as np
import pytest
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.system import system

# The hourly rates in force on 6 October of each year: apprentice, under 18,
# 18 to 20, 21 to 22, 23 to 24, and 25 or over.
RATES = {
    2015: ("3.30", "3.87", "5.30", "6.70", "6.70", "6.70"),  # S.I. 2015/1724
    2016: ("3.40", "4.00", "5.55", "6.95", "6.95", "7.20"),  # S.I. 2016/68, 953
    2017: ("3.50", "4.05", "5.60", "7.05", "7.05", "7.50"),  # S.I. 2017/465
    2018: ("3.70", "4.20", "5.90", "7.38", "7.38", "7.83"),  # S.I. 2018/455
    2019: ("3.90", "4.35", "6.15", "7.70", "7.70", "8.21"),  # S.I. 2019/603
    2020: ("4.15", "4.55", "6.45", "8.20", "8.20", "8.72"),  # S.I. 2020/338
    2021: ("4.30", "4.62", "6.56", "8.36", "8.91", "8.91"),  # S.I. 2021/329
    2022: ("4.81", "4.81", "6.83", "9.18", "9.50", "9.50"),  # S.I. 2022/382
    2023: ("5.28", "5.28", "7.49", "10.18", "10.42", "10.42"),  # S.I. 2023/354
    2024: ("6.40", "6.40", "8.60", "11.44", "11.44", "11.44"),  # S.I. 2024/432
    2025: ("7.55", "7.55", "10.00", "12.21", "12.21", "12.21"),  # S.I. 2025/401
    2026: ("8.00", "8.00", "10.85", "12.71", "12.71", "12.71"),  # S.I. 2026/357
}
AGES = (17, 20, 22, 24, 30)
# 16.4 hours at 7.50 (2017) and 16.2 and 27.3 at 10.00 (2025) make a whole
# number of pounds a month. 16.3 at 10.42 (2023) and 27.38 at 12.71 (2026) are
# less than a tenth of a penny short of one.
HOURS = ("16", "16.2", "16.3", "16.4", "25", "27.3", "27.38", "30", "33.33", "35")

# The year's pay that reaches the administrative threshold, for one claimant
# and for a couple.
ADMINISTRATIVE = {
    2015: ("4061.20", "6492.20"),  # 73.10 + 5 and 114.85 + 10 a week
    2016: ("4056", "6492"),
    2017: ("4056", "6492"),
    2018: ("4056", "6492"),
    2019: ("4056", "6492"),
    2020: ("4116", "6588"),  # 74.35 + 5 and 116.80 + 10
    2021: ("4140", "6624"),  # 74.70 + 5 and 117.40 + 10
    2022: ("5928", "9384"),  # 12 and 19 hours
    2023: ("8124", "12996"),  # 15 and 24 hours
    2024: ("10704", "17244"),  # 18 and 29 hours
    2025: ("11424", "18408"),
    2026: ("11892", "19164"),
}


def year_in_pence(rate, hours, year):
    """The year's pay, in pence, that just reaches the threshold."""
    weekly = Fraction(rate) * Fraction(hours)
    if year == 2015:
        # Weekly, to the nearest penny.
        return math.floor(weekly * 100 + Fraction(1, 2)) * 52
    # Monthly, with any fraction of a pound disregarded.
    return math.floor(weekly * 52 / 12) * 12 * 100


def simulate(families, year, reform=None):
    """One benefit unit and household for each list of people."""
    people, benunits, households = {}, {}, {}
    for number, family in enumerate(families):
        names = []
        for place, person in enumerate(family):
            name = f"p{number}_{place}"
            people[name] = {
                key: {year: value}
                for key, value in {
                    "is_uc_claimant": True,
                    "uc_is_ineligible_partner": False,
                    **person,
                }.items()
            }
            names.append(name)
        benunits[f"b{number}"] = {"members": names, "is_uc_entitled": {year: True}}
        households[f"h{number}"] = {"members": names}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


@pytest.mark.parametrize("year", RATES)
def test_the_rates_are_those_in_force_on_6_october(year):
    from policyengine_uk.utils.uc_earnings_threshold import minimum_wage_in_october

    by_age, apprentice = minimum_wage_in_october(period(year), system.parameters)
    expected = [float(rate) for rate in RATES[year]]
    assert apprentice == pytest.approx(expected[0])
    assert by_age.calc(np.array(AGES)) == pytest.approx(expected[1:])


@pytest.mark.parametrize("year", RATES)
def test_single_claimants_a_penny_either_side(year):
    """Every age band, whole and fractional hours, and an apprentice."""
    families, expected = [], []
    apprentice_rate, *rates = RATES[year]
    for hours in HOURS:
        cases = [
            ({"age": age}, year_in_pence(rate, hours, year))
            for age, rate in zip(AGES, rates)
        ]
        apprentice_hours = min(Fraction(hours), 30)
        cases.append(
            (
                {"age": 20, "is_apprentice": True},
                min(
                    year_in_pence(apprentice_rate, apprentice_hours, year),
                    year_in_pence(rates[1], hours, year),
                ),
            )
        )
        for person, threshold in cases:
            for pence in (-1, 0, 1):
                pay = (threshold + pence) / 100
                families.append(
                    [
                        {
                            **person,
                            "uc_expected_hours": float(hours),
                            "employment_income": pay,
                        }
                    ]
                )
                expected.append(pence >= 0)
    met = simulate(families, year).calculate("uc_meets_earnings_threshold", year)
    wrong = [f for f, m, e in zip(families, met, expected) if bool(m) != e]
    assert not wrong, (len(wrong), wrong[:5])


@pytest.mark.parametrize("year", RATES)
def test_couples_a_penny_either_side(year):
    """Drawn couples: both thresholds are added, and a partner who cannot
    claim adds 35 hours at the national living wage."""
    draw = random.Random(year)
    rates = RATES[year][1:]
    families, expected = [], []
    for number in range(150):
        family, thresholds = [], []
        for place in range(2):
            band = draw.randrange(len(AGES))
            hours, person = draw.choice(HOURS), {"age": AGES[band]}
            rate = rates[band]
            if draw.random() < 0.2:
                # Work preparation: 16 hours whatever the expected hours.
                person["uc_limited_capability_for_work"] = True
                person["uc_expected_hours"] = float(hours)
                hours = "16"
            elif place == 1 and draw.random() < 0.3:
                person["uc_is_ineligible_partner"] = True
                hours, rate = "35", rates[-1]
            else:
                person["uc_expected_hours"] = float(hours)
            family.append(person)
            thresholds.append(year_in_pence(rate, hours, year))
        total = sum(thresholds) + (number % 3) - 1
        first = draw.randrange(total + 1)
        pays = [first, total - first]
        for person, pay in zip(family, pays):
            person["employment_income"] = pay / 100
        families.append(family)
        for person, pay, threshold in zip(family, pays, thresholds):
            expected.append(
                not person.get("uc_is_ineligible_partner", False)
                and (pay >= threshold or total >= sum(thresholds))
            )
    met = simulate(families, year).calculate("uc_meets_earnings_threshold", year)
    wrong = [n // 2 for n, (m, e) in enumerate(zip(met, expected)) if bool(m) != e]
    assert not wrong, (len(wrong), [families[n] for n in wrong[:3]])


@pytest.mark.parametrize("year", ADMINISTRATIVE)
def test_administrative_threshold_a_penny_either_side(year):
    single, couple = (int(Fraction(pay) * 100) for pay in ADMINISTRATIVE[year])
    # From November 2015 until 26 September 2022 the amount for one claimant
    # was for single claimants only.
    own_counts = year == 2015 or year >= 2022
    families, expected = [], []
    for pence in (-1, 0, 1):
        families.append([{"age": 30, "employment_income": (single + pence) / 100}])
        expected.append(pence >= 0)
        # The second partner earns more than the amount for one claimant.
        pays = (1001, couple + pence - 1001)
        families.append([{"age": 30, "employment_income": pay / 100} for pay in pays])
        for pay in pays:
            expected.append(pence >= 0 or (own_counts and pay >= single))
    simulation = simulate(families, year)
    met = simulation.calculate("uc_meets_administrative_earnings_threshold", year)
    assert [bool(m) for m in met] == expected


@pytest.mark.parametrize(
    "year,key,rate,threshold",
    [
        # A change from the October rise on, which the yearly rate leaves out.
        (2016, "2016-10-01.2017-03-31", 9.0, 9.0),
        # A change part-way through a later year.
        (2026, "2026-07-01.2100-12-31", 15.0, 15.0),
        # A change after 6 October is too late for the year.
        (2026, "2026-11-01.2100-12-31", 15.0, 12.71),
        # A whole year, and 1 January alone, which also sets the yearly rate.
        (2016, "2016", 9.0, 9.0),
        (2026, "2026", 15.0, 15.0),
        (2026, "2026-01-01", 15.0, 15.0),
        (2016, "2016-01-01", 9.0, 9.0),
    ],
)
@pytest.mark.filterwarnings("ignore")
def test_a_reformed_wage_moves_the_threshold(year, key, rate, threshold):
    path = "gov.hmrc.minimum_wage.non_apprentice[4].amount"
    at = year_in_pence(str(threshold), "35", year)
    families = [
        [{"age": 30, "employment_income": (at + pence) / 100}] for pence in (-1, 0)
    ]
    met = simulate(families, year, {path: {key: rate}}).calculate(
        "uc_meets_earnings_threshold", year
    )
    assert [bool(m) for m in met] == [False, True]


@pytest.mark.filterwarnings("ignore")
def test_a_january_key_leaves_the_other_ages_on_their_october_rate():
    """A key for 1 January sets one age band's yearly rate. The band below
    keeps the rate of 1 October 2016."""
    path = "gov.hmrc.minimum_wage.non_apprentice[4].amount"
    families = [
        [{"age": age, "employment_income": (year_in_pence(rate, "35", 2016) + p) / 100}]
        for age, rate in ((30, "9"), (22, "6.95"))
        for p in (-1, 0)
    ]
    met = simulate(families, 2016, {path: {"2016-01-01": 9.0}}).calculate(
        "uc_meets_earnings_threshold", 2016
    )
    assert [bool(m) for m in met] == [False, True, False, True]


AGED_21_TO_22 = "gov.hmrc.minimum_wage.non_apprentice[2].amount"
APPRENTICE = "gov.hmrc.minimum_wage.apprentice"


@pytest.mark.parametrize(
    "year,path,changes,rate",
    [
        # A key for a day or a month that is not in January and does not cover
        # 6 October leaves the rate of 1 October.
        (2016, AGED_21_TO_22, {"2016-02-01": 9.0}, "6.95"),
        (2016, AGED_21_TO_22, {"2016-02": 9.0}, "6.95"),
        (2016, AGED_21_TO_22, {"2016-01-02": 9.0}, "6.95"),
        (2015, AGED_21_TO_22, {"2015-02": 9.0}, "6.70"),
        (2016, APPRENTICE, {"2016-02-01": 4.5}, "3.40"),
        (2016, APPRENTICE, {"2016-02": 4.5}, "3.40"),
        # One that covers 1 January sets the yearly rate and the threshold.
        (2016, AGED_21_TO_22, {"2016-01-01": 9.0}, "9"),
        (2016, AGED_21_TO_22, {"2016-01": 9.0}, "9"),
        (2015, AGED_21_TO_22, {"2015-01": 9.0}, "9"),
        (2016, APPRENTICE, {"2016-01-01": 4.5}, "4.50"),
        (2016, APPRENTICE, {"2016-01": 4.5}, "4.50"),
        # January still counts when February has the same rate.
        (2016, AGED_21_TO_22, {"2016-01": 9.0, "2016-02": 9.0}, "9"),
        (2016, APPRENTICE, {"2016-01": 4.5, "2016-02": 4.5}, "4.50"),
        # October's own key comes first.
        (2016, AGED_21_TO_22, {"2016-01": 9.0, "2016-10": 10.0}, "10"),
        (2016, AGED_21_TO_22, {"2016-10-06": 10.0}, "10"),
        # The yearly rate already is 6.70, so this key changes nothing.
        (2016, AGED_21_TO_22, {"2016-01-01": 6.7}, "6.95"),
        # A change later than the yearly rates that the model makes.
        (2080, AGED_21_TO_22, {"2080-07-01.2080-12-31": 100.0}, "100"),
        (2080, APPRENTICE, {"2080-07-01.2080-12-31": 30.0}, "30"),
    ],
)
@pytest.mark.filterwarnings("ignore")
def test_which_reform_keys_move_the_threshold(year, path, changes, rate):
    hours, person = "35", {"age": 22}
    if path == APPRENTICE:
        hours, person = "30", {"age": 22, "is_apprentice": True}
    at = year_in_pence(rate, hours, year)
    families = [
        [{**person, "employment_income": pay}] for pay in ((at - 1) / 100, at / 100)
    ]
    simulation = simulate(families, year, {path: changes})
    if year > 2028:
        # The model takes a small share off all pay from 2029-30, so the
        # earnings to compare are entered as they are after it.
        earnings = [(at - 1) / 100, at / 100]
        simulation.set_input("uc_gross_earned_income", year, earnings)
    met = simulation.calculate("uc_meets_earnings_threshold", year)
    assert [bool(m) for m in met] == [False, True]


@pytest.mark.parametrize(
    "path,value,weekly",
    [
        ("work_requirements", 5.0, "79.35"),
        ("work_requirements", 40.0, "114.35"),
        ("JSA", 200.0, "205"),
    ],
)
@pytest.mark.parametrize("key", ["2020", "2020-01", "2020-01-01"])
@pytest.mark.filterwarnings("ignore")
def test_a_yearly_key_moves_the_administrative_threshold_before_2022(
    path, value, weekly, key
):
    """The threshold was then a yearly allowance plus an addition, 74.35 + 5 a
    week in 2020-21. A key for the year, January or 1 January sets either."""
    path = {
        "work_requirements": "gov.dwp.universal_credit.work_requirements."
        "administrative_earnings_threshold.jobseekers_allowance_addition.single",
        "JSA": "gov.dwp.JSA.income.amount_over_25",
    }[path]
    at = year_in_pence(weekly, "1", 2020)
    families = [
        [{"age": 30, "employment_income": (at + pence) / 100}] for pence in (-1, 0)
    ]
    met = simulate(families, 2020, {path: {key: value}}).calculate(
        "uc_meets_administrative_earnings_threshold", 2020
    )
    assert [bool(m) for m in met] == [False, True]


def test_hours_that_storage_moves_are_read_as_entered():
    """16.4 hours at 7.50 are 533 a month exactly, though 16.4 is stored as a
    little less. 16.3 at 10.42 are 735.9993, so 735."""
    from policyengine_uk.utils.uc_earnings_threshold import year_at_hours_threshold

    hours = np.array([16.4, 16.3, 0], dtype=np.float32)
    rates = np.array([7.50, 10.42, 7.50])
    pence = year_at_hours_threshold(rates, hours, 2023)
    assert pence.tolist() == [533 * 1200, 735 * 1200, 0]
    assert year_at_hours_threshold(np.zeros(0), np.zeros(0), 2023).shape == (0,)


def reached(people, variable):
    values = simulate([[{"age": 30, **p}] for p in people], 2026).calculate(
        variable, 2026
    )
    return [bool(value) for value in values]


def test_large_parts_of_the_earnings_do_not_move_a_threshold():
    """The parts are stored as 32-bit numbers, which are up to a third of a
    penny out. Together they must still give the penny."""
    trade = [
        {
            "employment_income": 3_124.05 + pence / 100,
            "self_employment_income": 70_000.02,
            "trading_loss": 50_000.08,
        }
        for pence in (-1, 0, 1, 2)
    ]
    # 3,124.05 + 70,000.02 - 50,000.08 = 23,123.99, a penny below 1,927 x 12.
    assert reached(trade, "uc_meets_earnings_threshold") == [False, False, True, True]
    donor = [
        {
            "employment_income": 65_000.01 + pence / 100,
            "statutory_sick_pay": 1_000,
            "payroll_giving": 54_108.02,
        }
        for pence in (-1, 0, 1, 2)
    ]
    # 65,000.01 + 1,000 - 54,108.02 = 11,891.99, a penny below 991 x 12.
    assert reached(donor, "uc_meets_administrative_earnings_threshold") == [
        False,
        False,
        True,
        True,
    ]


def test_drawn_parts_of_the_earnings_a_penny_either_side():
    """Pay, a trade, its loss, other paid work, expenses and Payroll Giving in
    pounds and pence, which come to a penny below, at or a penny above."""
    rng = random.Random(223)
    for variable, at, self_employed in [
        ("uc_meets_earnings_threshold", 1_927 * 1200, True),
        ("uc_meets_administrative_earnings_threshold", 991 * 1200, False),
    ]:
        people, expected = [], []
        for _ in range(600):
            sick_pay = rng.randrange(6_000_00)
            expenses = rng.randrange(40_000_00)
            giving = rng.randrange(40_000_00)
            loss = rng.randrange(60_000_00) if self_employed else 0
            profit = loss + rng.randrange(at // 2) if self_employed else 0
            other = rng.randrange(at // 4) if self_employed else 0
            total = at + rng.choice((-1, 0, 1))
            pay = total - (profit - loss) - other - sick_pay + expenses + giving
            person = {
                "employment_income": pay,
                "statutory_sick_pay": sick_pay,
                "employment_expenses": expenses,
                "payroll_giving": giving,
                "self_employment_income": profit,
                "trading_loss": loss,
                "miscellaneous_income": other,
            }
            people.append(
                {
                    **{name: pence / 100 for name, pence in person.items()},
                    # So that the minimum income floor, which ends the
                    # requirements by itself, does not apply.
                    "uc_is_in_startup_period": True,
                }
            )
            expected.append(total >= at)
        assert reached(people, variable) == expected
