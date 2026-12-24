"""Best Start Foods in every year since it began (issue #3441).

SSI 2019/193 regulations 8, 10 and 13, with the rates and income limits of SSI
2021/221, 2022/129 and 2023/111. SSI 2023/371 ended the limits on 26 February
2024. The expected credit comes from ``expected`` below, which works from
calendar dates and shares no code with the model. Like the model, it counts 52
weeks in a year and an equal share of them in each month from the 6th.
"""

import datetime

import numpy as np
import pytest

from policyengine_uk import Simulation

D = datetime.date
INF = float("inf")
# From each date: the weekly rate, the limits on monthly Universal Credit earned
# income, weekly Housing Benefit income, and annual tax credit income without and
# with Working Tax Credit, and a young parent's child's age limit.
TERMS = [
    (D(2019, 8, 12), 4.25, 610, 311, 16_190, 7_320, 1),
    (D(2021, 8, 1), 4.50, 625, 317, 16_480, 7_500, 1),
    (D(2022, 4, 1), 4.50, 660, 328, 17_005, 7_920, 1),
    (D(2023, 4, 3), 4.95, 726, 358, 18_725, 8_717, 1),
    (D(2024, 2, 26), 4.95, INF, INF, INF, INF, 3),
    (D(2024, 4, 1), 5.30, INF, INF, INF, INF, 3),
    (D(2025, 4, 1), 5.40, INF, INF, INF, INF, 3),
    (D(2026, 4, 1), 5.60, INF, INF, INF, INF, 3),
]
NONE = {
    name: 0
    for name in (
        "universal_credit",
        "housing_benefit",
        "child_tax_credit",
        "working_tax_credit",
        "pension_credit",
        "income_support",
    )
}
WEEKS_IN_MONTH = 52 / 12


def add_months(day, months):
    month = day.month - 1 + months
    return D(day.year + month // 12, month % 12 + 1, day.day)


def in_months(day):
    """Months, each from the 6th to the 5th, with part months by their days."""
    start = add_months(day.replace(day=6), 0 if day.day >= 6 else -1)
    length = (add_months(start, 1) - start).days
    return 12 * start.year + start.month + (day - start).days / length


def overlap(first, last, start, end):
    return max(in_months(min(last, end)) - in_months(max(first, start)), 0)


def parts_of(year):
    """The parts of the year with their terms. Terms from 1 to 5 April start with
    the model's year, on 6 April."""
    start, end = D(year, 4, 6), D(year + 1, 4, 6)
    days = [
        day.replace(day=6) if day.month == 4 and day.day < 6 else day
        for day, *_ in TERMS
    ]
    for day, next_day, terms in zip(days, [*days[1:], end], TERMS):
        first, last = max(day, start), min(next_day, end)
        if first < last:
            yield first, last, terms[1:]


def qualifies(inputs, terms):
    _, uc_limit, hb_limit, ctc_limit, both_limit, _ = terms
    has = {name: inputs.get(name, 0) > 0 for name in NONE}
    credit_income = inputs.get("tax_credits_applicable_income", 0)
    return (
        has["income_support"]
        or has["pension_credit"]
        or has["universal_credit"]
        and inputs.get("uc_earned_income_before_work_allowance", 0) <= 12 * uc_limit
        or has["housing_benefit"]
        and inputs.get("housing_benefit_applicable_income", 0) <= 52 * hb_limit
        or has["child_tax_credit"]
        and credit_income <= (both_limit if has["working_tax_credit"] else ctc_limit)
        or has["working_tax_credit"]
        and both_limit == INF
    )


def expected(year, birth, inputs, young_parent=False):
    credit = 0
    for start, end, terms in parts_of(year):
        limit = 3 if qualifies(inputs, terms) else terms[-1] if young_parent else 0
        last = add_months(birth, 12 * limit)
        one = min(last, add_months(birth, 12))
        months = overlap(birth, last, start, end) + overlap(birth, one, start, end)
        credit += terms[0] * WEEKS_IN_MONTH * months
    return credit


def simulate(year, families, region="SCOTLAND", reform=None, together=False):
    """``families`` is a list of (parent's inputs, children's births, benefit unit
    inputs), each in its own household unless ``together``."""
    snapshot = D(year, 10, 6)
    people, benunits, households = {}, {}, {}
    for f, (parent, births, inputs) in enumerate(families):
        names = [f"f{f}p"]
        people[names[0]] = {
            key: {year: value} for key, value in {"age": 30, **parent}.items()
        }
        for i, birth in enumerate(births):
            names.append(f"f{f}c{i}")
            had_birthday = (birth.month, birth.day) <= (snapshot.month, snapshot.day)
            people[names[-1]] = {
                "age": {year: year - birth.year - (not had_birthday)},
                "date_of_birth": {year: int(birth.strftime("%Y%m%d"))},
            }
        benunits[f"b{f}"] = {
            "members": names,
            **{key: {year: value} for key, value in {**NONE, **inputs}.items()},
        }
        households[f"h{f}"] = {"members": names, "region": {year: region}}
    if together:
        households = {"h": {"members": list(people), "region": {year: region}}}
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


def credits(year, families, **options):
    return simulate(year, families, **options).calculate("best_start_foods", year)


ON_UC = {"universal_credit": 1_000}


@pytest.mark.parametrize("year", range(2018, 2027))
def test_drawn_families(year):
    rng = np.random.default_rng(year)
    families, amounts = [], []
    limits = next(iter(parts_of(year)), (0, 0, TERMS[0][1:]))[2]
    for _ in range(120):
        inputs = {}
        kind = rng.choice(["universal_credit", "housing_benefit", "credits", "none"])
        # Income just under, at or over the limit when the year begins.
        step = float(rng.choice([-500, -0.01, 0, 0.01, 500]))
        if kind == "universal_credit" and rng.random() < 0.8:
            top = 12 * min(limits[1], 726)
            inputs = {kind: 500, "uc_earned_income_before_work_allowance": top + step}
        elif kind == "housing_benefit":
            top = 52 * min(limits[2], 358)
            inputs = {kind: 500, "housing_benefit_applicable_income": top + step}
        elif kind == "credits":
            has_child, has_work = [(1, 0), (1, 1), (0, 1)][rng.integers(3)]
            top = min(limits[4], 8_717) if has_work else min(limits[3], 18_725)
            inputs = {
                "child_tax_credit": 500 * has_child,
                "working_tax_credit": 500 * has_work,
                "tax_credits_applicable_income": top + step,
            }
        births = [
            (D(year, 10, 6) - datetime.timedelta(int(days))).replace(day=int(day))
            for days, day in zip(rng.integers(0, 1_500, 2), rng.integers(1, 6, 2))
        ]
        parent = {"age": int(rng.choice([17, 18, 30]))}
        families.append((parent, births, inputs))
        amounts += [0] + [
            expected(year, birth, inputs, parent["age"] < 18) for birth in births
        ]
    # Leap days move a birthday within its month by up to 0.03 days here. A whole
    # day is worth at least £0.60.
    np.testing.assert_allclose(credits(year, families), amounts, atol=0.25)
    assert year < 2019 or max(amounts) > 100


def test_baby_and_one_year_old():
    # 2020-21: 52 x £8.50 + 52 x £4.25 = £663. 2023-24: 52 x (£9.90 + £4.95) =
    # £772.20. 2024-25: 52 x (£10.60 + £5.30) = £826.80.
    for year, total in {2020: 663, 2023: 772.20, 2024: 826.80}.items():
        births = [D(year, 4, 6), D(year - 2, 5, 6)]
        amounts = credits(year, [({}, births, ON_UC)])
        np.testing.assert_allclose(amounts.sum(), total, atol=0.02)


@pytest.mark.parametrize(
    "year, monthly_earnings, weekly_income, credit_income, both_income",
    [
        (2020, 610, 311, 16_190, 7_320),
        (2022, 660, 328, 17_005, 7_920),
    ],
)
def test_each_income_limit_to_the_penny(
    year, monthly_earnings, weekly_income, credit_income, both_income
):
    # At the limit the family qualifies. A penny over, it doesn't.
    cases = []
    for over in (0, 0.01):
        cases += [
            {
                "universal_credit": 1,
                "uc_earned_income_before_work_allowance": 12 * monthly_earnings + over,
            },
            {
                "housing_benefit": 1,
                "housing_benefit_applicable_income": 52 * weekly_income + over,
            },
            {
                "child_tax_credit": 1,
                "tax_credits_applicable_income": credit_income + over,
            },
            {
                "child_tax_credit": 1,
                "working_tax_credit": 1,
                "tax_credits_applicable_income": both_income + over,
            },
        ]
    birth = [D(year - 2, 5, 6)]
    amounts = credits(year, [({}, birth, inputs) for inputs in cases])[1::2]
    full = 52 * {2020: 4.25, 2022: 4.50}[year]
    np.testing.assert_allclose(amounts, [full] * 4 + [0] * 4, atol=0.01)


def test_limits_do_not_bind_other_benefits_or_later_years():
    birth = [D(2019, 5, 6)]
    rich = {
        "uc_earned_income_before_work_allowance": 90_000,
        "tax_credits_applicable_income": 90_000,
        "housing_benefit_applicable_income": 90_000,
    }
    for benefit in ("income_support", "pension_credit"):
        amounts = credits(2021, [({}, birth, {benefit: 1, **rich})])
        # 3 months and 26 of 31 days at £4.25, then the rest of the year at £4.50.
        months = 3 + 26 / 31
        total = WEEKS_IN_MONTH * (months * 4.25 + (12 - months) * 4.50)
        np.testing.assert_allclose(amounts, [0, total], atol=0.01)
    birth = [D(2022, 5, 6)]
    for benefit in ("universal_credit", "housing_benefit", "working_tax_credit"):
        amounts = credits(2024, [({}, birth, {benefit: 1, **rich})])
        np.testing.assert_allclose(amounts, [0, 52 * 5.30], atol=0.01)


def test_limits_end_on_26_february_2024():
    # Earned income of £2,000 a month. 26 February is 20 of 29 days into the month
    # from the 6th, so 1 month and 9/29 of the year are left.
    inputs = {**ON_UC, "uc_earned_income_before_work_allowance": 24_000}
    amounts = credits(2023, [({}, [D(2022, 5, 6)], inputs)])
    np.testing.assert_allclose(
        amounts, [0, 4.95 * WEEKS_IN_MONTH * (1 + 9 / 29)], atol=0.01
    )


def test_parent_under_18_without_a_benefit():
    # Until 26 February 2024 the child qualified until one. Then until three.
    births = [D(2020, 4, 6), D(2019, 4, 6)]
    amounts = credits(2020, [({"age": 17}, births, {})])
    np.testing.assert_allclose(amounts, [0, 442, 0], atol=0.01)
    amounts = credits(2025, [({"age": 17}, [D(2023, 5, 6)], {})])
    np.testing.assert_allclose(amounts, [0, 52 * 5.40], atol=0.01)


def test_premature_baby_of_a_parent_under_18():
    # Born two months before the date it was due: 14 months at the higher rate.
    family = ({"age": 17}, [D(2019, 8, 6)], {})
    simulation = simulate(2020, [family])
    simulation.set_input(
        "best_start_foods_estimated_delivery_date", 2020, np.array([0, 20191006])
    )
    np.testing.assert_allclose(
        simulation.calculate("best_start_foods", 2020),
        [0, 6 * WEEKS_IN_MONTH * 8.50],
        atol=0.01,
    )


def test_pregnancy_weeks():
    pregnant = {"best_start_foods_pregnancy_paid_weeks": 12}
    # £4.25 x 12, the average of the year's two rates in 2021-22, and no more
    # weeks than the scheme ran in its first year.
    np.testing.assert_allclose(credits(2020, [(pregnant, [], ON_UC)]), [51], atol=0.01)
    months = 3 + 26 / 31
    average = (months * 4.25 + (12 - months) * 4.50) / 12
    np.testing.assert_allclose(
        credits(2021, [(pregnant, [], ON_UC)]), [12 * average], atol=0.01
    )
    all_year = {"best_start_foods_pregnancy_paid_weeks": 52}
    weeks = (7 + 25 / 31) * WEEKS_IN_MONTH
    np.testing.assert_allclose(
        credits(2019, [(all_year, [], ON_UC)]), [weeks * 4.25], atol=0.01
    )


def test_healthy_start_vouchers():
    # Reported vouchers stand in for the scheme in 2019-20. From 2020-21 in
    # Scotland the same report is Best Start Foods.
    birth = [D(2018, 5, 6)]
    family = [({"healthy_start_vouchers": 161}, birth, ON_UC)]
    simulation = simulate(2019, family)
    vouchers = "healthy_start_vouchers_in_income"
    np.testing.assert_allclose(simulation.calculate("best_start_foods", 2019), 0)
    np.testing.assert_allclose(simulation.calculate(vouchers, 2019), [161, 0])
    simulation = simulate(2020, family)
    np.testing.assert_allclose(
        simulation.calculate("best_start_foods", 2020), [0, 221], atol=0.01
    )
    np.testing.assert_allclose(simulation.calculate(vouchers, 2020), 0)
    simulation = simulate(2020, family, region="LONDON")
    np.testing.assert_allclose(simulation.calculate("best_start_foods", 2020), 0)
    np.testing.assert_allclose(simulation.calculate(vouchers, 2020), [161, 0])


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_only_in_scotland(region):
    amounts = credits(2021, [({}, [D(2020, 5, 6)], ON_UC)], region=region)
    np.testing.assert_allclose(amounts, 0)


def test_another_family_in_the_home_does_not_share_the_benefit():
    births = [D(2019, 4, 6)]
    families = [({}, births, {}), ({}, births, ON_UC)]
    amounts = credits(2020, families, together=True)
    np.testing.assert_allclose(amounts, [0, 0, 0, 221], atol=0.01)


def test_reforms():
    path = "gov.social_security_scotland.best_start_foods"
    # A child who turns one as the year begins. £10 a week all year.
    births = [D(2019, 4, 6)]
    reform = {f"{path}.basic_rate": {"2020": 10}}
    amounts = credits(2020, [({}, births, ON_UC)], reform=reform)
    np.testing.assert_allclose(amounts, [0, 520], atol=0.01)
    reform = {f"{path}.basic_rate": {"2026": 10}}
    amounts = credits(2026, [({}, [D(2025, 4, 6)], ON_UC)], reform=reform)
    np.testing.assert_allclose(amounts, [0, 520], atol=0.01)
    # A higher limit lets in a family with earned income of £1,000 a month.
    inputs = {**ON_UC, "uc_earned_income_before_work_allowance": 12_000}
    reform = {f"{path}.income_limit.universal_credit": {"2020": 1_000}}
    np.testing.assert_allclose(credits(2020, [({}, births, inputs)]), 0)
    amounts = credits(2020, [({}, births, inputs)], reform=reform)
    np.testing.assert_allclose(amounts, [0, 221], atol=0.01)
