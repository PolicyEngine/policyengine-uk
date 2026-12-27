"""Payments that follow a Universal Credit award for only some of 2021-22.

The £20 uplift was in the six assessment periods that end before 6 October
2021, and the 55% taper in the five from 6 November. So a family can have an
award in the first six, in the last five, or in all but October's. What such an
award opens or closes is due by its weeks, months, terms or day. Some homes keep one
test for the year (uc_counts_the_whole_year).

Each amount is worked out by hand: monthly amounts to the penny (UC Regulations
2013 reg. 6(1)), and pay after 2021-22's income tax and National Insurance.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.uc_award_periods import (
    awarded_between,
    paid_after,
    weeks_with_award,
)

YEAR = 2021
CARER = "uc_has_regular_and_substantial_caring_responsibilities"
SPRING = [True] * 6 + [False] * 6
WINTER = [False] * 7 + [True] * 5
NOT_OCTOBER = [True] * 6 + [False] + [True] * 5


def simulate(home, families, reform=None):
    """``families`` are (people, family values); everyone shares one home."""
    people, benunits, members = {}, {}, []
    for number, (persons, values) in enumerate(families):
        names = [f"p{number}_{i}" for i in range(len(persons))]
        for name, person in zip(names, persons):
            people[name] = {k: {YEAR: v} for k, v in person.items()}
        benunits[f"family{number}"] = {
            "members": names,
            **{k: {YEAR: v} for k, v in values.items()},
        }
        members += names
    return Simulation(
        situation={
            "people": people,
            "benunits": benunits,
            "households": {
                "home": {
                    "members": members,
                    **{k: {YEAR: v} for k, v in home.items()},
                }
            },
        },
        reform=reform,
    )


def amounts(simulation, names):
    return {
        name: float(simulation.calculate(name, YEAR, map_to="household")[0])
        for name in names
    }


def worker(pay, age=35, hours=37.5, **more):
    return {"age": age, "employment_income": pay, "weekly_hours": hours, **more}


OWNED = {"tenure_type": "OWNED_OUTRIGHT", "council_tax": 1_500}
CLAIMS = {"would_claim_uc": True}
OTHERS = {"would_claim_uc": False}


def council_rent(rent, **more):
    return {
        "tenure_type": "RENT_FROM_COUNCIL",
        "rent": rent,
        "council_tax": 1_500,
        **more,
    }


def worker_with_childcare(pay, cost, **more):
    child = {"age": 1, "months_since_last_birthday": 4, "childcare_expenses": cost}
    return [worker(pay, 38), {**child, **more}]


HOMES = {
    # Net pay is 1,924.84 a month. From November 799.00 - 55% x (1,924.84 -
    # 557) = 46.69, five times. 151 days are 22 weeks, at £10 for each child.
    "Scottish Child Payment from November": (
        {"region": "SCOTLAND", **OWNED},
        [([worker(28_600), {"age": 3}, {"age": 1}], CLAIMS)],
        {"universal_credit": 233.45, "scottish_child_payment": 440},
    ),
    # A pension of 1,000 a month leaves 509.91 + 2 x 237.08 + 86.67 - 1,000 =
    # 70.74, less 5.04 in the first of six months, and nothing without the uplift.
    # The 183 days touch 27 weeks.
    "Scottish Child Payment until October": (
        {"region": "SCOTLAND", **OWNED},
        [
            (
                [
                    {"age": 35, "private_pension_income": 12_000},
                    {"age": 35},
                    {"age": 3},
                    {"age": 1},
                ],
                CLAIMS,
            )
        ],
        {"universal_credit": 419.40, "scottish_child_payment": 540},
    ),
    # On Universal Credit, Housing Benefit pays the £14,000 of rent in full (SI
    # 2006/213 reg. 2(3B)); without it, £1,644.44. 5/12 and 7/12 of the year.
    "Housing Benefit in temporary accommodation": (
        {"region": "LONDON", **council_rent(14_000)},
        [
            (
                [worker(31_500), {"age": 8}, {"age": 5}],
                {"in_specified_or_temporary_accommodation": True, **CLAIMS},
            )
        ],
        {"housing_benefit": 5 / 12 * 14_000 + 7 / 12 * 1_644.44},
    ),
    # 1,279.85 a month is left of the pay. From November 324.84 + 237.08 + 483.33 -
    # 55% x (1,279.85 - 335), less 525 of widowed parent's allowance, is 0.58, and with
    # 63% there is nothing. So the child, who turned two in September, has a place from
    # January. The hours of one term are worth 1,573.20.
    "A place for a two-year-old from January": (
        {"region": "NORTH_WEST", **council_rent(5_800)},
        [
            (
                [
                    worker(17_200, widowed_parents_allowance=6_300),
                    {"age": 2, "months_since_last_birthday": 5},
                ],
                CLAIMS,
            )
        ],
        {"universal_credit": 5 * 0.58, "targeted_childcare_entitlement": 1_573.20},
    ),
    # The same pension, and a child of two all year: 52 weeks at £4.25, from April
    # to the two months after the last award.
    "Best Start Foods for two months after an award": (
        {"region": "SCOTLAND", **OWNED},
        [
            (
                [
                    {"age": 35, "private_pension_income": 12_000},
                    {"age": 35},
                    {"age": 3},
                    {"age": 1, "months_since_last_birthday": 11},
                ],
                CLAIMS,
            )
        ],
        {"best_start_foods": 8 / 12 * 52 * 4.25},
    ),
    # A baby born on 12 April 2021: the last day to apply is 12 October, before
    # the first award. By the year the family got £606.
    "Best Start Grant for a baby born too early": (
        {"region": "SCOTLAND", **OWNED},
        [
            (
                [
                    worker(26_700),
                    {"age": 35},
                    {"age": 0, "months_since_last_birthday": 5.8},
                ],
                CLAIMS,
            )
        ],
        {"best_start_grant": 0, "scottish_child_payment": 220},
    ),
    # The same with a baby born on 6 July.
    "Best Start Grant for a baby born in July": (
        {"region": "SCOTLAND", **OWNED},
        [
            (
                [
                    worker(26_700),
                    {"age": 35},
                    {"age": 0, "months_since_last_birthday": 3},
                ],
                CLAIMS,
            )
        ],
        {"best_start_grant": 606, "scottish_child_payment": 220},
    ),
    # Net pay is 500 a month. 1,645.25 less 63% x 207 is 1,514.84, with the
    # uplift 1,601.51, and from November 1,554.50. With 91.65 of Child Benefit
    # only the first is above the cap of 1,666.67, by 26.49, six times.
    "The benefit cap in the months with the uplift": (
        {"region": "NORTH_WEST", **council_rent(13_000)},
        [([worker(6_000, hours=14), {"age": 3}], CLAIMS)],
        {"universal_credit": 6 * 1_575.02 + 1_514.84 + 5 * 1_554.50},
    ),
}


# Homes that keep the result of one test for the year: (home, families, amounts).
CARED_FOR = {"age": 80, "state_pension_reported": 7_000, "aa_category": "HIGHER"}
CARING = {"pip_dl_category": "STANDARD", CARER: True}
MIXED_AGE = [worker(20_300, 60), {"age": 68, "state_pension_reported": 2_000}]
WALES = {"region": "WALES", "tenure_type": "OWNED_OUTRIGHT", "council_tax": 3_420}
KEPT = {
    # The son's award would last until October. By the year he has none: 63% of
    # 10,850 less tax is more than 324.84 + 163.73 a month and the uplift. So his
    # mother has the severe disability addition all year.
    "A carer and the person cared for": (
        {"region": "NORTH_WEST", **OWNED},
        [([CARED_FOR], OTHERS), ([worker(10_850, 50, 20, **CARING)], CLAIMS)],
        {"universal_credit": 0, "pension_credit": 5_708.80},
    ),
    # An award would end the pension-age reduction, and what the council gives in
    # its place isn't known.
    "A couple either side of pension age": (
        {"region": "NORTH_WEST", **council_rent(6_000, council_tax=1_800)},
        [(MIXED_AGE, CLAIMS)],
        {"universal_credit": 0, "council_tax_benefit": 1_113.13},
    ),
    # A claim would bring 1,972.91, and end the top-up of 20% of 7,960 and 1,324.27
    # of Council Tax Reduction.
    "Tax-Free Childcare and Council Tax Reduction": (
        WALES,
        [(worker_with_childcare(33_690, 7_960), CLAIMS)],
        {
            "universal_credit": 0,
            "tax_free_childcare": 1_592,
            "council_tax_benefit": 1_840.65,
        },
    ),
}


@pytest.mark.parametrize("name", KEPT)
def test_a_home_that_keeps_one_test_for_the_year(name):
    home, families, expected = KEPT[name]
    simulation = simulate(home, families)
    assert simulation.calculate("uc_counts_the_whole_year", YEAR).all()
    assert amounts(simulation, expected) == pytest.approx(expected, abs=0.05)
    # Next to them, in the same simulation, another home is tested by period.
    awards = simulation.calculate("uc_income_reduction", YEAR)
    assert (awards <= simulation.calculate("uc_maximum_amount", YEAR)).all()


@pytest.mark.parametrize("council_tax, kept", [(1_811, False), (1_813, True)])
def test_a_first_award_against_the_council_tax_reduction_it_could_cost(
    council_tax, kept
):
    """Net pay is 1,935.48 a month, and the maximum 324.84 + 282.50 + 237.08 = 844.42
    without the third child. With the uplift 931.09 - 63% x 1,420.48 is 36.19, or 30.18
    in the first month, and from November 844.42 - 55% x 1,378.48 is 86.26: 642.43 in
    eleven months. By the year there is no award, and on a bill of 2,530 a reduction
    of 1,419.29. It falls with the bill, and 11/12 of 700.83 is 642.43."""
    children = [{"age": 4}, {"age": 7}, {"age": 9}]
    simulation = simulate(
        {**WALES, "council_tax": council_tax},
        [([worker(28_770, 26), *children], CLAIMS)],
    )
    assert simulation.calculate("uc_counts_the_whole_year", YEAR)[0] == kept
    paid = amounts(simulation, ["universal_credit", "council_tax_benefit"])
    assert paid["universal_credit"] == pytest.approx(0 if kept else 642.43, abs=0.01)
    if kept:
        reduction = 1_419.29 - (2_530 - council_tax)
        assert paid["council_tax_benefit"] == pytest.approx(reduction, abs=0.02)


@pytest.mark.parametrize("name", HOMES)
def test_a_payment_that_follows_the_award(name):
    home, families, expected = HOMES[name]
    paid = amounts(simulate(home, families), expected)
    assert paid == pytest.approx(expected, abs=0.05)


def test_income_that_reaches_the_maximum_to_the_half_penny():
    """A tenant in Scotland with children of 3 and 1 and rent of 5,744.52. From
    November 55% x (2,658.10 - 335) is 1,277.705, or 1,277.71: the whole of 324.84
    + 2 x 237.08 + 478.71. Two pence a month less leaves two pence, five times."""
    paid = []
    for month in (2_658.10, 2_658.08):
        families = [
            (
                [{"age": 40}, {"age": 3}, {"age": 1}],
                {"uc_earned_income_before_work_allowance": month * 12, **CLAIMS},
            )
        ]
        simulation = simulate(
            {"region": "SCOTLAND", **council_rent(5_744.52, council_tax=0)}, families
        )
        names = ["universal_credit", "scottish_child_payment"]
        paid.append(amounts(simulation, names))
    assert paid[0] == {"universal_credit": 0, "scottish_child_payment": 0}
    assert paid[1] == pytest.approx(
        {"universal_credit": 0.10, "scottish_child_payment": 440}, abs=0.005
    )


def test_an_award_with_nothing_taken_off_is_in_whole_pence():
    """Rent of £4,100 is 341.67 a month, and 324.84 + 341.67 = 666.51. Six months
    have the uplift of 86.67, and the first is 1.62 less. Without the rounding in
    each month the year comes to four pence less."""
    simulation = simulate(
        {"region": "NORTH_WEST", **council_rent(4_100)}, [([{"age": 40}], CLAIMS)]
    )
    paid = amounts(simulation, ["universal_credit"])
    assert paid["universal_credit"] == pytest.approx(
        12 * 666.51 + 6 * 86.67 - 1.62, abs=0.005
    )


def test_the_same_tenant_with_pay():
    """41,733 of pay in Scotland leaves 2,658.10 a month."""
    families = [([worker(41_733, 40), {"age": 3}, {"age": 1}], CLAIMS)]
    simulation = simulate({"region": "SCOTLAND", **council_rent(5_744.52)}, families)
    names = ["universal_credit", "scottish_child_payment"]
    assert amounts(simulation, names) == {name: 0 for name in names}


@pytest.mark.parametrize("claims_reduction", [True, False])
def test_oxford_whose_bands_of_the_year_are_not_known(claims_reduction):
    """The council gave no reduction from £403 a week in 2021-22, but the model has
    its bands of 2025-26: the whole bill up to £500. 509.91 + 282.50 + 237.08 +
    343.63 + 747 of rent is 2,120.12 a month, and the uplift is 520.02: 499.26 a
    week over the year, and all of the £1,500. A home that claims keeps that. By the
    month the uplift would take it to 509.26, and its end back down again.

    A family that doesn't claim has nothing to keep: its first month is 6.75 less, at
    the rates of 2020-21."""
    couple = [
        {"age": 35, "uc_limited_capability_for_WRA": True},
        {"age": 35},
        {"age": 8},
        {"age": 6},
    ]
    values = {"would_claim_council_tax_reduction": claims_reduction, **CLAIMS}
    home = {"region": "SOUTH_EAST", "local_authority": "OXFORD", **council_rent(8_964)}
    paid = amounts(
        simulate(home, [(couple, values)]), ["universal_credit", "council_tax_benefit"]
    )
    year = 12 * 2_120.12 + 520.02
    assert paid == pytest.approx(
        {
            "universal_credit": year if claims_reduction else year - 6.75,
            "council_tax_benefit": 1_500 if claims_reduction else 0,
        },
        abs=0.05,
    )


@pytest.mark.parametrize(
    "of_family, person",
    [
        # An award the user enters counts for the year.
        ({"universal_credit": 200}, {}),
        # So does an award of another benefit in SSI 2020/351 reg. 14.
        ({}, {"child_tax_credit_reported": 2_000}),
    ],
)
def test_what_keeps_the_scottish_child_payment_all_year(of_family, person):
    values = {"would_claim_uc": not person, **of_family}
    families = [([worker(16_000, **person), {"age": 3}, {"age": 1}], values)]
    simulation = simulate({"region": "SCOTLAND", **OWNED}, families)
    paid = amounts(simulation, ["scottish_child_payment"])
    assert paid["scottish_child_payment"] == pytest.approx(2 * 520)


def test_a_reform_keeps_the_parts_of_the_year():
    """A taper of 40% all year leaves an award in every period; 63% leaves none
    from October, so what follows the award ends too."""
    home, families, _ = HOMES["Scottish Child Payment from November"]
    rate = "gov.dwp.universal_credit.means_test.reduction_rate"
    for value, expected in ((0.4, 1_040), (0.63, 0)):
        simulation = simulate(home, families, {rate: {"2021": value}})
        paid = amounts(simulation, ["scottish_child_payment", "council_tax_benefit"])
        assert paid["scottish_child_payment"] == pytest.approx(expected)


@pytest.mark.parametrize("name", ["universal_credit", "uc_income_reduction"])
def test_an_entered_award_counts_for_the_year(name):
    """The year's 63% then applies, for this tenant and for anyone else in the
    simulation, who has 63% of the year's income off too."""
    home = {"region": "SCOTLAND", **council_rent(6_000)}
    families = [
        ([worker(20_000), {"age": 3}], {name: 1_200, **CLAIMS}),
        ([{"age": 24}], CLAIMS),
    ]
    simulation = simulate(home, families)
    assert not simulation.calculate("uc_counts_the_whole_year", YEAR).any()
    reduction = simulation.calculate("uc_income_reduction", YEAR)
    assert reduction[1] == 0
    if name == "universal_credit":
        earned = simulation.calculate("uc_earned_income", YEAR)
        assert reduction[0] == pytest.approx(0.63 * earned[0], abs=0.01)


@pytest.mark.parametrize(
    "name, given",
    [
        (
            "housing_benefit",
            {
                "housing_benefit_pre_benefit_cap": 900,
                "housing_benefit_benefit_cap_reduction": 0,
            },
        ),
    ],
)
def test_a_year_before_the_model_has_universal_credit(name, given):
    """The model has all of Universal Credit's rates from 2015. A payment of an
    earlier year doesn't ask for them."""
    simulation = Simulation(
        situation={
            "people": {"adult": {"age": {2014: 40}}},
            "benunits": {
                "family": {
                    "members": ["adult"],
                    **{variable: {2014: value} for variable, value in given.items()},
                }
            },
            "households": {"home": {"members": ["adult"]}},
        }
    )
    assert simulation.calculate(name, 2014).tolist() == [900]


def by_family(periods):
    return [np.array([on]) for on in periods]


@pytest.mark.parametrize(
    "periods, weeks",
    [
        ([False] * 12, 0),
        (SPRING, 27),
        (WINTER, 22),
        (NOT_OCTOBER, 49),
        ([True] * 12, 52),
    ],
)
def test_weeks(periods, weeks):
    """6 April to 5 October has 183 days, and 6 November to 5 April 151."""
    assert weeks_with_award(by_family(periods), YEAR) == [weeks]


@pytest.mark.parametrize(
    "periods, months",
    [(SPRING, 8), (WINTER, 4), (NOT_OCTOBER, 12), ([False] * 12, 0)],
)
def test_months_of_best_start_foods(periods, months):
    """SSI 2019/193 reg. 10(2): an award in the most recent complete assessment
    period or in the one before it."""
    assert sum(paid_after(by_family(periods))) == [months]


@pytest.mark.parametrize(
    "periods, first, last, open_",
    [
        # The last award's period ends on 5 October and the next on 5 November.
        (SPRING, 20211105, 20220401, True),
        (SPRING, 20211106, 20220401, False),
        (WINTER, 20210406, 20211105, False),
        (WINTER, 20210406, 20211106, True),
    ],
)
def test_a_window_to_apply(periods, first, last, open_):
    assert awarded_between(by_family(periods), YEAR, first, last) == [open_]
