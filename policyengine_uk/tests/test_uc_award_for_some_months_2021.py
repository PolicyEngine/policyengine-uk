"""Payments that follow a Universal Credit award for only some of 2021-22.

The £20 uplift was in the six assessment periods that end before 6 October
2021, and the 55% taper in the five from 6 November. So a family can have an
award in the first six, in the last five, or in all but October's. What such an
award opens or closes is due by its weeks, quarters, terms or day.

Each amount is worked out by hand: monthly amounts to the penny (UC Regulations
2013 reg. 6(1)), and pay after 2021-22's income tax and National Insurance.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.uc_award_periods import (
    awarded_between,
    count_quarters_without,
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
    # 324.84 + 282.50 + 237.08 + 85% of 333.33 is 1,127.75, less 55% x
    # (2,444.09 - 557): 89.85, five times. The top-up is 20% of £4,000 in the
    # two quarters without an award. By the year the family lost all of it.
    "Tax-Free Childcare until October, then Universal Credit": (
        {"region": "SCOTLAND", **OWNED},
        [
            (
                [
                    worker(37_900),
                    {"age": 3, "childcare_expenses": 4_000},
                    {"age": 2},
                    {"age": 7},
                ],
                CLAIMS,
            )
        ],
        {
            "universal_credit": 449.25,
            "tax_free_childcare": 400,
            "scottish_child_payment": 440,
        },
    ),
    # 324.84 + 282.50 + 85% of 666.67 is 1,174.01. With the uplift and 63% x (2,380
    # - 515) the award is 85.73, or 80.97 in the first month: 509.62, less than the
    # £800 of top-up for the same half year. From November 55% x (2,380 - 557) leaves
    # 171.36, five times 856.80: more than the £800 for the other half.
    "Tax-Free Childcare for one half of the year by choice": (
        {"region": "NORTH_WEST", **OWNED},
        [
            (
                [worker(35_000), {"age": 5, "childcare_expenses": 8_000}],
                {"uc_earned_income_before_work_allowance": 12 * 2_380, **CLAIMS},
            )
        ],
        {"universal_credit": 856.80, "tax_free_childcare": 800},
    ),
    # An award would bring 1,972.91, and end the top-up of 20% of 7,960 and 1,324.27
    # of Council Tax Reduction. By the year the parent makes no claim, and here too.
    "Tax-Free Childcare all year, since a claim would cost more than it brings": (
        {"region": "WALES", "tenure_type": "OWNED_OUTRIGHT", "council_tax": 3_420},
        [
            (
                [
                    worker(33_690, 38),
                    {
                        "age": 1,
                        "months_since_last_birthday": 4,
                        "childcare_expenses": 7_960,
                    },
                ],
                CLAIMS,
            )
        ],
        {
            "universal_credit": 0,
            "tax_free_childcare": 1_592,
            "council_tax_benefit": 1_840.65,
        },
    ),
    # 324.84 + 282.50 + 163.73 + 85% of 750 is 1,408.57. By the year 63% x (2,600 -
    # 515) leaves 138.36 a month, less than the 150 of top-up. From October the award
    # is worth more than half the top-up, but it has the carer element, which would
    # end the mother's severe disability addition: no claim here either.
    "Tax-Free Childcare all year for a carer": (
        {"region": "NORTH_WEST", **OWNED},
        [
            (
                [{"age": 80, "state_pension_reported": 7_000, "aa_category": "HIGHER"}],
                OTHERS,
            ),
            (
                [
                    worker(38_000, pip_dl_category="STANDARD", **{CARER: True}),
                    {"age": 2, "childcare_expenses": 9_000},
                ],
                {"uc_earned_income_before_work_allowance": 12 * 2_600, **CLAIMS},
            ),
        ],
        {"tax_free_childcare": 1_800, "pension_credit": 5_708.80},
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
    # With Universal Credit the pension-age scheme doesn't cover the couple, and
    # the model simulates no other in the North West. £1,113.13 is the
    # reduction without an award, and £300 what the couple reports.
    "Council Tax Reduction for a couple either side of pension age": (
        {"region": "NORTH_WEST", **council_rent(6_000, council_tax=1_800)},
        [
            (
                [
                    worker(20_300, 60, council_tax_benefit_reported=300),
                    {"age": 68, "state_pension_reported": 2_000},
                ],
                CLAIMS,
            )
        ],
        {"council_tax_benefit": 7 / 12 * 1_113.13 + 5 / 12 * 300},
    ),
    # With nothing reported the council's other scheme isn't known, so the year
    # stays as one: no award, and the reduction all year.
    "The same couple with no reported reduction": (
        {"region": "NORTH_WEST", **council_rent(6_000, council_tax=1_800)},
        [([worker(20_300, 60), {"age": 68, "state_pension_reported": 2_000}], CLAIMS)],
        {"council_tax_benefit": 1_113.13, "universal_credit": 0},
    ),
    # The son's award has the carer element until October, so his mother has no
    # severe disability addition then (£67.30 a week, half the year). He gets
    # Personal Independence Payment, so he is no bar to it in the other half.
    "Pension Credit and a carer's Universal Credit": (
        {"region": "NORTH_WEST", **OWNED},
        [
            (
                [{"age": 80, "state_pension_reported": 7_000, "aa_category": "HIGHER"}],
                OTHERS,
            ),
            (
                [worker(10_850, 50, 20, pip_dl_category="STANDARD", **{CARER: True})],
                CLAIMS,
            ),
        ],
        {"pension_credit": 5_708.80 - 67.30 * 52 / 2},
    ),
    # The carer's award ends in October, and with it what barred the parent from
    # the severe disability premium of £67.30. £74.70 + £67.30 less £100 of pension
    # leaves £42 a week of Income Support for half the year. 182 days are 26 weeks
    # of Scottish Child Payment, not 52.
    "Income Support that opens in October": (
        {"region": "SCOTLAND", **OWNED},
        [
            (
                [
                    {
                        "age": 35,
                        "pip_dl_category": "STANDARD",
                        "private_pension_income": 5_200,
                        "income_support_reported": 2_000,
                    },
                    {"age": 3},
                ],
                OTHERS,
            ),
            (
                [worker(10_850, 30, 20, pip_dl_category="STANDARD", **{CARER: True})],
                CLAIMS,
            ),
        ],
        {"income_support": 42 * 52 / 2, "scottish_child_payment": 260},
    ),
    # £814.33 a month, all of it tapered: 63% is 513.03 and 55% is 447.88, against
    # 488.57 and 86.67 of uplift. So the son has an award in all months but
    # October. In that month his mother has the severe disability addition: £244.40
    # a week and the most Savings Credit, £14.04, less her £11,500. Her TV licence
    # is free in that month. In the qualifying week in September she isn't on
    # Pension Credit, so she and her sister have £150 each. By the year she had
    # £300 and the whole licence.
    "A free TV licence and winter fuel with Pension Credit in October": (
        {"region": "NORTH_WEST", **OWNED},
        [
            (
                [
                    {
                        "age": 88,
                        "state_pension_reported": 7_000,
                        "private_pension_income": 4_500,
                        "aa_category": "HIGHER",
                    }
                ],
                OTHERS,
            ),
            (
                [
                    {
                        "age": 82,
                        "state_pension_reported": 9_300,
                        "private_pension_income": 6_000,
                        "aa_category": "HIGHER",
                    }
                ],
                OTHERS,
            ),
            (
                [worker(9_800, 50, 20, pip_dl_category="STANDARD", **{CARER: True})],
                CLAIMS,
            ),
        ],
        {
            "pension_credit": (258.44 * 52 - 11_500) / 12,
            "tv_licence": 11 / 12 * 159,
            "winter_fuel_allowance": 300,
        },
    ),
    # The same mother and son in Northern Ireland. In the week of 13 December he has
    # an award and she has no Pension Credit: one payment of £200.
    "Northern Ireland's Energy Payment and Pension Credit in October": (
        {"region": "NORTHERN_IRELAND", "tenure_type": "OWNED_OUTRIGHT"},
        [
            (
                [
                    {
                        "age": 88,
                        "state_pension_reported": 7_000,
                        "private_pension_income": 4_500,
                        "aa_category": "HIGHER",
                    }
                ],
                OTHERS,
            ),
            (
                [worker(9_800, 50, 20, pip_dl_category="STANDARD", **{CARER: True})],
                CLAIMS,
            ),
        ],
        {
            "pension_credit": (258.44 * 52 - 11_500) / 12,
            "northern_ireland_energy_payment": 200,
        },
    ),
    # The same son. His mother of 67 works: £2,005 of Working Tax Credit less 41% of
    # what she earns above £6,565. In October she has Pension Credit, and nothing is
    # taken off.
    "Working Tax Credit without an income test in October": (
        {"region": "NORTH_WEST", **OWNED},
        [
            (
                [
                    worker(
                        10_000,
                        67,
                        16,
                        pip_dl_category="STANDARD",
                        working_tax_credit_reported=3_000,
                    )
                ],
                OTHERS,
            ),
            (
                [worker(9_800, 40, 20, pip_dl_category="STANDARD", **{CARER: True})],
                CLAIMS,
            ),
        ],
        {"working_tax_credit": 2_005 - 11 / 12 * 0.41 * 3_435},
    ),
    # A couple either side of pension age, each with a disability benefit, can have
    # £117.40 + 152.90 a week and two severe disability premiums of £67.30, less £7,000
    # of State Pension. While the son has an award, until October, it is one premium.
    "Income-related ESA and a carer's Universal Credit": (
        {"region": "NORTH_WEST", **OWNED},
        [
            (
                [
                    {
                        "age": 60,
                        "pip_dl_category": "STANDARD",
                        "esa_income_reported": 17_000,
                    },
                    {
                        "age": 70,
                        "aa_category": "HIGHER",
                        "state_pension_reported": 7_000,
                    },
                ],
                OTHERS,
            ),
            (
                [worker(10_850, 35, 20, pip_dl_category="STANDARD", **{CARER: True})],
                CLAIMS,
            ),
        ],
        {"esa_income": (270.30 + 1.5 * 67.30) * 52 - 7_000},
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
    # One parent works, the other cares, earns too much for Carer's Allowance
    # and too little for the 30 hours. The carer element opens the place, from
    # the term after the first award: one of the child's three.
    "Thirty hours of childcare through the carer element": (
        {"region": "NORTH_WEST", **OWNED},
        [
            (
                [
                    worker(21_200),
                    worker(6_900, hours=14, **{CARER: True}),
                    {"age": 3, "months_since_last_birthday": 7},
                ],
                CLAIMS,
            )
        ],
        {"extended_childcare_entitlement": 1_117.20},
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
            {"region": "SCOTLAND", **council_rent(5_744.52)}, families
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


@pytest.mark.parametrize("age, one_year", [(35, True), (80, False)])
def test_oxford_and_the_pension_age_scheme(age, one_year):
    """The son's £10,850 of pay leaves an award until October. His parent's claim is
    under Oxford's own scheme at 35, and under the national one at 80."""
    home = {"region": "SOUTH_EAST", "local_authority": "OXFORD", **OWNED}
    families = [
        ([{"age": age}], OTHERS),
        ([worker(10_850, 24, 20, pip_dl_category="STANDARD", **{CARER: True})], CLAIMS),
    ]
    simulation = simulate(home, families)
    kept = simulation.calculate("uc_counts_the_whole_year", YEAR)
    assert kept.tolist() == [one_year, one_year]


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
    """No rate or allowance is then taken by assessment period: 12 x 293, and the
    year's 63%, for this tenant and for anyone else in the simulation."""
    home = {"region": "SCOTLAND", **council_rent(6_000)}
    families = [
        ([worker(20_000), {"age": 3}], {name: 1_200, **CLAIMS}),
        ([{"age": 24}], CLAIMS),
    ]
    simulation = simulate(home, families)
    assert simulation.calculate("uc_work_allowance", YEAR)[0] == 12 * 293
    assert not simulation.calculate("uc_april_rates_adjustment", YEAR).any()
    if name == "universal_credit":
        earned = simulation.calculate("uc_earned_income", YEAR)
        reduction = simulation.calculate("uc_income_reduction", YEAR)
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
        (
            "income_support",
            {"income_support_entitlement": 900, "legacy_benefits_closed": False},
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
    "periods, weeks, quarters",
    [
        ([False] * 12, 0, 4),
        (SPRING, 27, 2),
        (WINTER, 22, 2),
        (NOT_OCTOBER, 49, 0),
        ([True] * 12, 52, 0),
    ],
)
def test_weeks_and_quarters(periods, weeks, quarters):
    """6 April to 5 October has 183 days, and 6 November to 5 April 151."""
    assert weeks_with_award(by_family(periods), YEAR) == [weeks]
    assert count_quarters_without(by_family(periods)) == [quarters]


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
