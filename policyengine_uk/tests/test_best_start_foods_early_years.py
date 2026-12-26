"""Best Start Foods from its start in August 2019 (issue #3441).

SSI 2019/193 regulation 13 sets the weekly rate (£4.25, £4.50 from 1 August
2021, £4.95 from 3 April 2023; double under age one) and regulation 10 the
income limits that SSI 2023/371 removed on 26 February 2024. The model reads
each tax year's values on 30 April and its year has 52 weeks.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

RATE = {2020: 4.25, 2021: 4.25, 2022: 4.50, 2023: 4.95, 2024: 5.30, 2026: 5.60}
# Universal Credit (month), Housing Benefit (week), child tax credit alone
# (year) and child tax credit with working tax credit (year).
LIMITS = {
    2020: (610, 311, 16_190, 7_320),
    2021: (610, 311, 16_190, 7_320),
    2022: (660, 328, 17_005, 7_920),
    2023: (726, 358, 18_725, 8_717),
}
ADULT = {"age": 30}
BABY = {"age": 0.5}  # born on 6 April, so under one for the whole year
TODDLER = {"age": 1.5}
AWARDS = (
    "universal_credit",
    "housing_benefit",
    "child_tax_credit",
    "working_tax_credit",
    "income_support",
    "pension_credit",
)


def simulate(year, families, region="SCOTLAND", reform=None, together=False):
    """``families`` is a list of (members, benefit unit inputs)."""
    people, benunits, households = {}, {}, {}
    for f, (members, inputs) in enumerate(families):
        names = [f"f{f}p{i}" for i in range(len(members))]
        for name, member in zip(names, members):
            people[name] = {key: {year: value} for key, value in member.items()}
        inputs = {**{award: 0 for award in AWARDS}, **inputs}
        benunits[f"b{f}"] = {
            "members": names,
            **{key: {year: value} for key, value in inputs.items()},
        }
        households[f"h{f}"] = {"members": names, "region": {year: region}}
    if together:
        households = {"h": {"members": list(people), "region": {year: region}}}
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


def credit(year, families, **options):
    """Best Start Foods for each family."""
    simulation = simulate(year, families, **options)
    return simulation.calculate("best_start_foods", year, map_to="benunit")


ON_UC = {"universal_credit": 1_000}


@pytest.mark.parametrize("year", sorted(RATE))
def test_each_year(year):
    families = [
        ([ADULT, BABY, TODDLER], ON_UC),
        ([ADULT, ADULT, TODDLER], ON_UC),
        ([{**ADULT, "best_start_foods_pregnancy_paid_weeks": 10}], ON_UC),
        ([ADULT, {"age": 3.5}], ON_UC),
        ([ADULT, TODDLER], {}),
    ]
    # A baby and a toddler: 104 + 52 basic weeks. 2020-21: £4.25 x 156 = £663.
    expected = np.array([156, 52, 10, 0, 0]) * RATE[year]
    np.testing.assert_allclose(credit(year, families), expected, atol=0.01)


@pytest.mark.parametrize("year", [2015, 2018])
def test_nothing_before_the_scheme(year):
    np.testing.assert_allclose(credit(year, [([ADULT, BABY], ON_UC)]), [0])


def test_first_year_runs_from_12_august_2019():
    # From 12 August 2019 to 5 April 2020 is 7 months and 25/31 of a month:
    # 7.80645 x 52 / 12 = 33.828 weeks of £4.25 = £143.77. A child who turned
    # three on 6 August 2019 gets nothing; the credit had not begun.
    families = [
        ([ADULT, TODDLER], ON_UC),
        ([ADULT, {"age": 3, "date_of_birth": 20160806}], ON_UC),
    ]
    np.testing.assert_allclose(credit(2019, families), [143.77, 0], atol=0.01)


@pytest.mark.parametrize("year", sorted(LIMITS))
def test_exact_income_limits(year):
    monthly, weekly, ctc_only, both = LIMITS[year]
    ctc = {"child_tax_credit": 500}
    ctc_and_wtc = {**ctc, "working_tax_credit": 500}
    hb = {"housing_benefit": 500}
    uc_income = "uc_earned_income_before_work_allowance"
    tax_credit_income = "tax_credits_current_year_income"
    hb_income = "housing_benefit_applicable_income"
    cases = [
        ({**ON_UC, uc_income: monthly * 12}, True),
        ({**ON_UC, uc_income: monthly * 12 + 1}, False),
        ({**hb, hb_income: weekly * 52}, True),
        ({**hb, hb_income: weekly * 52 + 1}, False),
        ({**ctc, tax_credit_income: ctc_only}, True),
        ({**ctc, tax_credit_income: ctc_only + 1}, False),
        ({**ctc_and_wtc, tax_credit_income: both}, True),
        ({**ctc_and_wtc, tax_credit_income: both + 1}, False),
        ({"working_tax_credit": 500, tax_credit_income: 0}, False),
        # Income Support and Pension Credit had no income limit.
        ({"income_support": 1, uc_income: 90_000}, True),
        ({"pension_credit": 1, uc_income: 90_000}, True),
    ]
    families = [([ADULT, TODDLER], inputs) for inputs, _ in cases]
    expected = [52 * RATE[year] * paid for _, paid in cases]
    np.testing.assert_allclose(credit(year, families), expected, atol=0.01)


def test_no_income_limits_from_2024():
    families = [
        ([ADULT, TODDLER], {**ON_UC, "uc_earned_income_before_work_allowance": 9e4}),
        ([ADULT, TODDLER], {"working_tax_credit": 500}),
    ]
    np.testing.assert_allclose(credit(2024, families), [275.60, 275.60], atol=0.01)


def test_joint_claimants_earnings_are_combined():
    # The limit was £660 a month in 2022-23. £400 a month each is £800.
    partner = {**ADULT, "employment_income": 4_800}
    families = [
        ([partner, ADULT, TODDLER], ON_UC),
        ([partner, partner, TODDLER], ON_UC),
    ]
    np.testing.assert_allclose(credit(2022, families), [234, 0], atol=0.01)


def test_young_parents():
    young = {"age": 17}
    families = [
        ([young, BABY], {}),
        ([young, TODDLER], {}),
        ([young, TODDLER], ON_UC),
        ([{"age": 18}, BABY], {}),
        # Turns one on 6 October: six months at double the rate, then nothing.
        ([young, {"age": 1, "months_since_last_birthday": 0}], {}),
    ]
    # 2023-24 at £4.95: without a benefit, only until the child is one.
    weeks = np.array([104, 0, 52, 0, 52])
    np.testing.assert_allclose(credit(2023, families), weeks * 4.95, atol=0.01)
    # From February 2024 until the child is three.
    weeks = np.array([104, 52, 52, 0, 78])
    np.testing.assert_allclose(credit(2024, families), weeks * 5.30, atol=0.01)


def test_the_no_public_funds_route_starts_in_2024():
    families = [([ADULT, TODDLER], {"best_start_foods_no_public_funds_eligible": True})]
    np.testing.assert_allclose(credit(2023, families), [0])
    np.testing.assert_allclose(credit(2024, families), [275.60], atol=0.01)


def test_dependent_parents_of_18_or_19_qualify_from_2024():
    dependent = {"best_start_qualifying_young_parent": True}
    families = [([{"age": 18}, BABY], dependent)]
    np.testing.assert_allclose(credit(2023, families), [0])
    # 104 x £5.30.
    np.testing.assert_allclose(credit(2024, families), [551.20], atol=0.01)


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_only_in_scotland(region):
    result = credit(2022, [([ADULT, BABY], ON_UC)], region=region)
    np.testing.assert_allclose(result, [0])


def test_a_second_family_does_not_share_the_benefit_or_the_income():
    rich = {**ADULT, "employment_income": 60_000}
    families = [([rich, TODDLER], {}), ([ADULT, TODDLER], ON_UC)]
    result = credit(2022, families, together=True)
    np.testing.assert_allclose(result, [0, 234], atol=0.01)


def paid_and_kept(year, families, **options):
    """Best Start Foods and the reported amount kept beside it, by person."""
    simulation = simulate(year, families, **options)
    names = ("best_start_foods", "healthy_start_vouchers_in_income")
    return [np.asarray(simulation.calculate(name, year), float) for name in names]


def born(date, age):
    return {"age": age, "date_of_birth": date}


def on_uc_earning(monthly):
    return {**ON_UC, "uc_earned_income_before_work_allowance": monthly * 12}


# What each family was paid by law, and reports. The model can't see why most
# of them qualify, so without the report it pays them less or nothing.
REPORTED_AWARDS = {
    # Healthy Start at £3.10 for 18 weeks, then 34 weeks of £4.25.
    "a toddler in the launch year": (2019, [TODDLER], ON_UC, 200.30),
    "born after the scheme began": (2019, [born(20190909, 0)], ON_UC, 30 * 8.50),
    # Children who moved over from Healthy Start by 31 March 2020 are paid
    # until they are four (regulation 20).
    "moved from Healthy Start": (2020, [born(20161214, 3)], ON_UC, 36 * 4.25),
    "twins who moved": (2020, [born(20170305, 3)] * 2, ON_UC, 48 * 8.50),
    # £600 and £700 in turn: one of the last two months is within £610.
    "uneven earnings": (2020, [BABY, TODDLER], on_uc_earning(650), 52 * 12.75),
    # The limit rose from £610 to £625 on 1 August 2021.
    "limit raised in August": (2021, [BABY, TODDLER], on_uc_earning(625), 35 * 13.50),
    "twins and a toddler": (
        2021,
        [BABY, BABY, TODDLER],
        on_uc_earning(625),
        35 * 22.50,
    ),
    # The limits ended on 26 February 2024.
    "limits ended": (2023, [born(20210328, 2)], on_uc_earning(750), 5 * 4.95),
}


@pytest.mark.parametrize("name", REPORTED_AWARDS)
def test_a_reported_award_is_kept(name):
    year, children, inputs, award = REPORTED_AWARDS[name]
    mother = {"age": 29, "healthy_start_vouchers": award}
    paid, kept = paid_and_kept(year, [([mother, *children], inputs)])
    assert paid.sum() + kept.sum() == pytest.approx(award, abs=0.01)


def test_reported_vouchers_are_not_counted_twice():
    def kept(year, reported, inputs=ON_UC, region="SCOTLAND"):
        mother = {**ADULT, "healthy_start_vouchers": reported}
        families = [([mother, BABY, TODDLER], inputs)]
        return paid_and_kept(year, families, region=region)[1][0]

    # 2020-21: the model pays £663. Only what is reported above it is kept.
    assert kept(2020, 662.99) == 0
    assert kept(2020, 663) == pytest.approx(0, abs=0.001)
    assert kept(2020, 663.50) == pytest.approx(0.50, abs=0.001)
    # Without Best Start Foods from the model the whole report is kept.
    for year in range(2019, 2024):
        assert kept(year, 200) == 0
        assert kept(year, 200, inputs={}) == 200
    # Before the scheme all is kept. From 2024-25 nothing is.
    for inputs in (ON_UC, {}):
        assert kept(2018, 200, inputs) == 200
        assert kept(2024, 2_000, inputs) == 0
        for region in ("LONDON", "WALES", "NORTHERN_IRELAND"):
            for year in (2018, 2019, 2022, 2024):
                assert kept(year, 200, inputs, region) == 200


def test_members_share_the_part_above_and_other_families_do_not():
    # 2022-23: the model pays the first family £4.50 x 52 = £234. It reports
    # £300 + £100, so £166 is kept: £124.50 and £41.50. The grandparent and
    # the second family with a report have no Best Start Foods.
    families = [
        (
            [
                {**ADULT, "healthy_start_vouchers": 300},
                {**ADULT, "healthy_start_vouchers": 100},
                TODDLER,
            ],
            ON_UC,
        ),
        ([{"age": 70}], {}),
        ([{**ADULT, "healthy_start_vouchers": 50}, TODDLER], {}),
    ]
    paid, kept = paid_and_kept(2022, families, together=True)
    np.testing.assert_allclose(paid, [0, 0, 234, 0, 0, 0], atol=0.01)
    np.testing.assert_allclose(kept, [124.50, 41.50, 0, 0, 50, 0], atol=0.01)


def test_reforms():
    path = "gov.social_security_scotland.best_start_foods"
    inputs = {**ON_UC, "uc_earned_income_before_work_allowance": 12_000}
    families = [([ADULT, TODDLER], inputs)]
    np.testing.assert_allclose(credit(2023, families), [0])
    reform = {f"{path}.income_limit.universal_credit": {"2023": 1_000}}
    result = credit(2023, families, reform=reform)
    np.testing.assert_allclose(result, [257.40], atol=0.01)
    reform = {f"{path}.basic_rate": {"2023": 10}}
    result = credit(2023, [([ADULT, TODDLER], ON_UC)], reform=reform)
    np.testing.assert_allclose(result, [520], atol=0.01)


@pytest.mark.parametrize("year", [2020, 2022, 2023, 2024])
def test_drawn_families(year):
    rng = np.random.default_rng(year)
    limit = LIMITS[year][0] * 12 if year in LIMITS else np.inf
    families, expected = [], []
    for _ in range(80):
        adults = rng.integers(20, 50, rng.integers(1, 3)).tolist()
        children = (rng.integers(0, 6, rng.integers(0, 4)) + 0.5).tolist()
        award = float(rng.choice([0, 0.01, 5_000]))
        income = float(rng.choice([-100, 0, 7_000, 8_000, 9_000, 30_000]))
        members = [{"age": age} for age in [*adults, *children]]
        inputs = {
            "universal_credit": award,
            "uc_earned_income_before_work_allowance": income,
        }
        families.append((members, inputs))
        weeks = 104 * children.count(0.5) + 52 * (
            children.count(1.5) + children.count(2.5)
        )
        expected.append(weeks * RATE[year] * (award > 0 and income <= limit))
    np.testing.assert_allclose(credit(year, families), expected, atol=0.02)


@pytest.mark.parametrize("year", range(2019, 2024))
def test_a_drawn_family_gets_the_larger_of_the_award_and_the_report(year):
    rng = np.random.default_rng(year)
    families = []
    for _ in range(60):
        adults = [
            {
                "age": int(rng.integers(20, 50)),
                "healthy_start_vouchers": float(rng.choice([0, 0, 90.5, 700, 1_500])),
            }
            for _ in range(rng.integers(1, 3))
        ]
        children = [{"age": age + 0.5} for age in rng.integers(0, 6, rng.integers(4))]
        inputs = on_uc_earning(float(rng.choice([0, 600, 800])))
        families.append(([*adults, *children], inputs))
    simulation = simulate(year, families)

    def family(name):
        return simulation.calculate(name, year, map_to="benunit").values

    paid, reported = family("best_start_foods"), family("healthy_start_vouchers")
    kept = family("healthy_start_vouchers_in_income")
    # The draw has reports above, below and without Best Start Foods, and none.
    assert ((0 < paid) & (paid < reported)).any()
    assert ((0 < reported) & (reported < paid)).any()
    assert ((paid == 0) & (reported > 0)).any()
    np.testing.assert_allclose(paid + kept, np.maximum(paid, reported), atol=0.01)
    np.testing.assert_array_equal(kept[reported == 0], 0)
