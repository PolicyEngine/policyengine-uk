"""What a family gives up when it takes Tax-Free Childcare instead of claiming
Universal Credit.

An award brings other money with it: Scottish Child Payment, the means-tested
Cost of Living Payments of 2022-23 and 2023-24 (Social Security (Additional
Payments) Acts 2022 and 2023, s. 1) and Scotland's Winter Heating Payment (SSI
2023/16 regs 4 and 9). A declaration for Tax-Free Childcare takes away a
student's Childcare Grant (SI 2011/1986 reg. 45(3B)). The family takes the
top-up only if its household has more with it than with the claim.

A child on a disability benefit brings Universal Credit's disabled child
amount (SI 2013/376 reg. 24), so the award is weighed with it.
"""

import itertools

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.household_subset import (
    TAKEN_FROM_WHOLE_POPULATION,
    WHOLE_POPULATION,
    WHOLE_POPULATION_VARIABLES,
)

CHOICE = "forgoes_universal_credit_for_tax_free_childcare"
NET = "household_net_income"
AWARD, TOP_UP = "universal_credit", "tax_free_childcare"


def parent(pay, age=39, hours_worked=1_900, **inputs):
    return dict(
        age=age,
        employment_income=pay,
        hours_worked=hours_worked,
        is_parent=True,
        is_claimant_or_partner=True,
        **inputs,
    )


def child(age, born, spending, **inputs):
    return dict(
        age=age,
        date_of_birth=born,
        childcare_expenses=spending,
        is_parent=False,
        is_claimant_or_partner=False,
        **inputs,
    )


def simulate(year, homes, variables, choice=None):
    """One simulation of many homes. Each is (region, families), with the inputs
    of the household after them if there are any, and a family is (people, inputs
    of the benefit unit). ``choice`` enters whether every
    family forgoes the award. Returns each variable's total in each home."""
    people, benunits, households = {}, {}, {}
    for h, (region, families, *home) in enumerate(homes):
        members = []
        for f, (family, inputs) in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(family))]
            for name, person in zip(names, family):
                people[name] = {k: {year: v} for k, v in person.items()}
            inputs = dict(inputs)
            if choice is not None:
                inputs[CHOICE] = choice
            benunits[f"b{h}_{f}"] = {
                "members": names,
                **{k: {year: v} for k, v in inputs.items()},
            }
            members += names
        home = dict(*home, region=region)
        households[f"h{h}"] = {
            "members": members,
            **{k: {year: v} for k, v in home.items()},
        }
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    return {
        name: np.asarray(simulation.calculate(name, year, map_to="household"))
        for name in variables
    }


def one(year, region, people, variables, **inputs):
    result = simulate(year, [(region, [(people, inputs)])], variables)
    return [float(result[name][0]) for name in variables]


SCOTLAND_2022 = [
    parent(65_200, childcare_grant_full_time_student=False),
    child(11, 20110505, 20_000, dla_sc_category="MIDDLE"),
    child(6, 20160901, 20_000),
]
SCOTLAND_2026 = [
    parent(47_050, childcare_grant_full_time_student=False),
    parent(14_000, age=37),
    child(6, 20200901, 12_000, dla_m_category="LOWER"),
]


def test_a_cost_of_living_payment_is_weighed_with_the_award():
    """Scotland, 2022-23. The claim brings 4,778.27 of Universal Credit, 1,000
    of Scottish Child Payment, 650 of Cost of Living Payment and 50 of Winter
    Heating Payment: 6,478.27, more than 6,000 of top-up."""
    award, top_up, scottish, living, heating, net = one(
        2022,
        "SCOTLAND",
        SCOTLAND_2022,
        [
            AWARD,
            TOP_UP,
            "scottish_child_payment",
            "cost_of_living_means_tested_payment",
            "winter_heating_payment",
            NET,
        ],
    )
    assert [award, scottish, living, heating] == pytest.approx(
        [4_778.27, 1_000, 650, 50], abs=0.01
    )
    assert top_up == 0
    assert net == pytest.approx(54_268.23, abs=0.01)


def test_the_winter_heating_payment_is_weighed_with_the_award():
    """Scotland, 2026-27. The claim brings 925.05 of Universal Credit, 1,466.40
    of Scottish Child Payment and 62 of Winter Heating Payment: 2,453.45, more
    than 2,400 of top-up."""
    award, top_up, scottish, heating, net = one(
        2026,
        "SCOTLAND",
        SCOTLAND_2026,
        [AWARD, TOP_UP, "scottish_child_payment", "winter_heating_payment", NET],
    )
    assert [award, scottish, heating] == pytest.approx([925.05, 1_466.40, 62], abs=0.01)
    assert top_up == 0
    assert net == pytest.approx(55_518.10, abs=0.01)


@pytest.mark.parametrize("pay, takes_top_up", [(46_000, False), (49_000, True)])
def test_either_side_of_the_limit_in_2022_23(pay, takes_top_up):
    """A lone parent in London with 10,000 of childcare for a child of 13 on
    middle rate care: a top-up of 2,000. The award has the lower disabled child
    amount, 12 x 132.89 = 1,594.68. The most it can be is 4,018.92 + 3,480 +
    7,756.20 + 1,594.68 = 16,849.80, and 55% of earnings after tax, National
    Insurance and the work allowance comes off. On 46,000 that leaves 1,641.14,
    which with a Cost of Living Payment of 650 beats the top-up. On 49,000 it
    leaves 539.77."""
    award = 16_849.80 - 0.55 * (
        pay - 0.2 * (pay - 12_570) - 0.1325 * (pay - 9_880) - 6_876
    )
    people = [parent(pay), child(13, 20090505, 10_000, dla_sc_category="MIDDLE")]
    result = one(
        2022,
        "LONDON",
        people,
        [AWARD, TOP_UP, "cost_of_living_means_tested_payment"],
    )
    expected = [0, 2_000, 0] if takes_top_up else [award, 0, 650]
    assert result == pytest.approx(expected, abs=0.05)
    assert (award + 650 < 2_000) == takes_top_up


@pytest.mark.parametrize(
    "year, pay, by_law, payments, unsure, takes_top_up",
    [
        (2022, 41_000, 1_627.02, 650, 0, False),
        (2022, 41_150, 1_571.52, 650, 0, True),
        (2022, 41_700, 1_368.03, 650, 0, True),
        (2022, 42_000, 1_257.03, 650, 0, True),
        (2022, 43_000, 887.04, 650, 0, True),
        (2023, 42_000, 2_108.11, 900, 301, False),
        (2023, 43_000, 1_731.36, 900, 301, True),
        (2023, 43_300, 1_618.34, 900, 301, True),
        (2023, 45_050, 959.02, 900, 301, True),
    ],
)
def test_a_close_call_when_national_insurance_was_cut(
    year, pay, by_law, payments, unsure, takes_top_up
):
    """A lone parent in London with 10,000 of childcare for a child of 6 who is
    not disabled, a top-up of 2,000. ``by_law`` is the award worked out month
    by month with that month's National Insurance, and with last year's rates in
    the period from 6 April. The threshold rose in July 2022, and the rate fell in
    November 2022 and January 2024. The model charges April's National Insurance
    and pays April's new rates all year, so its award is up to 290 higher. ``unsure`` is the
    Cost of Living Payment of April 2023, which needed an award in the winter
    before. The family leaves the top-up only if the claim is ahead by more
    than those two together, so its result is nearer to the law than the
    top-up."""
    award, top_up, living = one(
        year,
        "LONDON",
        [parent(pay), child(6, (year - 6) * 10_000 + 505, 10_000)],
        [AWARD, TOP_UP, "cost_of_living_means_tested_payment"],
    )
    if takes_top_up:
        assert [award, top_up, living] == pytest.approx([0, 2_000, 0], abs=0.01)
    else:
        assert by_law < award < by_law + 290
        assert [top_up, living] == [0, payments]
        too_high = award - by_law + unsure
        assert by_law + payments - unsure - 2_000 > too_high


@pytest.mark.parametrize(
    "pay, by_law, takes_top_up", [(39_000, 2_899.81, False), (46_000, 0, True)]
)
def test_a_close_call_after_the_taper_cut_of_november_2021(pay, by_law, takes_top_up):
    """A lone parent in London with 10,000 of childcare for a child of 13 on middle
    rate Disability Living Allowance, a top-up of 2,000. The taper fell to 55% and
    the work allowances rose for the five periods that ended on or after 24 November
    2021 (SI 2021/1283 reg. 1(2)). On 39,000 the award is 209.14 for six periods, 122.47
    for one and 305.58 for five, less 5.40 in the first, which has the rates of
    2020-21: 1.62 for a single person, 1.25 and 0.64 for the child and 63% of 3 of
    work allowance. At April's values all year it would be 1,989.62, and the top-up would
    look 10 better."""
    award, top_up = one(
        2021,
        "LONDON",
        [parent(pay), child(13, 20080505, 10_000, dla_sc_category="MIDDLE")],
        [AWARD, TOP_UP],
    )
    if takes_top_up:
        assert [award, top_up] == pytest.approx([0, 2_000], abs=0.01)
    else:
        assert top_up == 0
        assert award == pytest.approx(by_law, abs=0.01)


def test_half_of_2021_22_on_each():
    """The same parent on 42,000. A month's extra 250 leaves 170 after 20% tax and 12%
    National Insurance, so each period has 107.10 less at 63% and 93.50 less at 55%.
    From April to October the claim brings about 607 and a half year's top-up is
    1,000. From October it brings 15.37 and five times 212.08."""
    award, top_up, half = one(
        2021,
        "LONDON",
        [parent(42_000), child(13, 20080505, 10_000, dla_sc_category="MIDDLE")],
        [AWARD, TOP_UP, "uc_half_year_forgone"],
    )
    assert half == 1
    assert top_up == pytest.approx(1_000, abs=0.01)
    assert award == pytest.approx(15.37 + 5 * 212.08, abs=0.05)


def test_no_national_insurance_cut_for_someone_over_pension_age():
    """A parent of 68 pays no National Insurance, so its cuts don't make the model's
    award too high. By law the claim is worth 2,722 and 650 of Cost of Living
    Payments, 172 more than the top-up of 3,200."""
    family = [
        parent(31_200, age=68),
        parent(9_000),
        child(13, 20090505, 16_000, dla_sc_category="MIDDLE"),
    ]
    award, top_up, living = one(
        2022, "LONDON", family, [AWARD, TOP_UP, "cost_of_living_means_tested_payment"]
    )
    assert [top_up, living] == [0, 650]
    assert award + living > 3_200


@pytest.mark.parametrize(
    "pay, takes_top_up, award", [(28_000, False, 598.51), (29_222, True, 0)]
)
def test_an_award_that_ended_in_july_2022(pay, takes_top_up, award):
    """A lone parent in London with 2,000 of childcare for a child of 6: a
    top-up of 400. On 29,222 the award is 12.49 a month until June. From July
    the National Insurance threshold is 225 a month higher, so 55% of 29.81
    more earnings come off and nothing is left. The family then has no award
    in the month that brings the second Cost of Living Payment: 37.47 + 326 is
    less than 400, although the model's award for the year is 150. On 28,000
    an award is left in every month, and 650 comes with it."""
    result = one(
        2022,
        "LONDON",
        [parent(pay), child(6, 20160505, 2_000)],
        [AWARD, TOP_UP, "cost_of_living_means_tested_payment"],
    )
    expected = [0, 400, 0] if takes_top_up else [award, 0, 650]
    assert result == pytest.approx(expected, abs=0.05)


def test_a_larger_top_up_does_not_beat_a_better_claim():
    """London, 2022-23: a lone parent on 48,700 with 4,000 of childcare for a
    child of 13 on middle rate care and 2,000 for one of 3. The benefit raises
    the top-up from 400 to 1,200 and the award from nothing to 928.67. By law,
    month by month, the award is 677.91, which with 650 of Cost of Living
    Payments is 128 more than the top-up."""
    award, top_up = one(
        2022,
        "LONDON",
        [
            parent(48_700),
            child(13, 20090505, 4_000, dla_sc_category="MIDDLE"),
            child(3, 20190505, 2_000),
        ],
        [AWARD, TOP_UP],
    )
    assert award == pytest.approx(928.67, abs=0.05)
    assert top_up == 0


def test_an_award_that_began_in_june_2023():
    """Scotland, 2023-24: a lone parent on 74,900 with 16,000 of childcare for a
    child of 13 on highest rate care. Until June 2023 the childcare limit for
    one child was 646.35 a month, and the award was nil. From then it was
    950.92. The model's award is 941 for the year, but ten months
    pay 1,188, and with Scottish Child Payment and a Cost of Living Payment
    that is more than a top-up of 3,200."""
    award, top_up = one(
        2023,
        "SCOTLAND",
        [
            parent(74_900),
            child(13, 20100505, 16_000, dla_sc_category="HIGHER"),
        ],
        [AWARD, TOP_UP],
    )
    assert award == pytest.approx(941, abs=1)
    assert top_up == 0


def lone_parent_of_a_child_on_the_highest_rate(pay, region="LONDON", age=13, **home):
    """2026-27: the award, the top-up and the Warm Home Discount, with 10,000 of
    childcare for a child on highest rate care, whose award has the higher
    disabled child amount on main as well."""
    people = [
        parent(pay),
        child(age, (2026 - age) * 10_000 + 505, 10_000, dla_sc_category="HIGHER"),
    ]
    return one(2026, region, people, [AWARD, TOP_UP, "warm_home_discount"], **home)


@pytest.mark.parametrize(
    "pay, award, takes_top_up",
    [
        (65_440, 2_001.91, False),
        (65_455, 1_997.13, False),
        (65_760, 1_899.83, False),
        (65_900, 1_855.17, False),
        (65_950, 1_839.22, True),
        (66_100, 1_791.37, True),
    ],
)
def test_the_warm_home_discount_goes_with_the_award(pay, award, takes_top_up):
    """The top-up is 2,000, only because the benefit makes a child of 13
    disabled. It beats the award from 65,447 of pay, but the family would lose
    a discount of 150 with the claim, so it takes the top-up only from 65,917.

    The award: 5,098.80 + 4,222.56 + 8,500 + 6,176.52 = 23,997.88, less 55% of
    pay after 40% tax, 2% National Insurance and the work allowance."""
    tax = 7_540 + 0.4 * (pay - 50_270)
    insurance = 0.08 * (50_270 - 12_570) + 0.02 * (pay - 50_270)
    by_law = 23_997.88 - 0.55 * (pay - tax - insurance - 8_520)
    assert award == pytest.approx(by_law, abs=0.5)
    assert (by_law + 150 < 2_000) == takes_top_up
    result = lone_parent_of_a_child_on_the_highest_rate(pay)
    expected = [0, 2_000, 0] if takes_top_up else [by_law, 0, 150]
    assert result == pytest.approx(expected, abs=0.5)


def test_where_the_warm_home_discount_does_not_hold_the_claim():
    """A child of 6 has a top-up of 2,000 without the benefit too, so the choice
    goes by household net income, as it does for a child without one."""
    result = lone_parent_of_a_child_on_the_highest_rate(64_100, age=6)
    assert result == pytest.approx([0, 2_000, 0], abs=0.01)
    people = [parent(45_700), child(6, 20200505, 10_000)]
    result = one(2026, "LONDON", people, [AWARD, TOP_UP, "warm_home_discount"])
    assert result == pytest.approx([0, 2_000, 0], abs=0.01)


def test_the_childcare_grant_is_weighed_with_the_top_up():
    """2023-24, a full-time student on 25,000 with two children on middle rate
    care and 20,000 of childcare for each, who claims Universal Credit without
    its childcare element. The award is 12 x (368.74 + 315 + 269.58 + 2 x
    146.31) = 14,951.28 less 55% of 25,000 - 2,486 - 1,491.60 - 7,572:
    7,553.56, less than a top-up of 8,000. The grant is not refused for the
    award itself, so the claim keeps both."""
    student = parent(
        25_000,
        childcare_grant_full_time_student=True,
        childcare_grant_student_finance_eligible=True,
    )
    people = [
        student,
        child(13, 20100505, 20_000, dla_sc_category="MIDDLE"),
        child(10, 20130505, 20_000, dla_sc_category="MIDDLE"),
    ]
    award, top_up, grant = one(
        2023,
        "LONDON",
        people,
        [AWARD, TOP_UP, "childcare_grant"],
        would_claim_uc_childcare=False,
    )
    assert award == pytest.approx(7_553.56, abs=0.05)
    assert grant > 0
    assert top_up == 0


def test_a_family_that_does_not_claim_has_no_choice_to_make():
    for inputs, takes_top_up in (
        (dict(would_claim_uc=False), True),
        (dict(would_claim_tfc=False), False),
    ):
        award, top_up, forgoes = one(
            2022, "SCOTLAND", SCOTLAND_2022, [AWARD, TOP_UP, CHOICE], **inputs
        )
        assert (top_up > 0) == takes_top_up
        assert (award > 0) != takes_top_up
        assert forgoes == 0


def grid():
    """Lone parents, couples and two families in a home around the pay at
    which the choice turns, in the two nations where most hangs on it."""
    homes = []
    for region, pay, spending, disability in itertools.product(
        ("LONDON", "SCOTLAND"),
        (12_000, 36_000, 42_000, 48_000, 60_000),
        (5_000, 20_000),
        ({}, dict(dla_sc_category="MIDDLE")),
    ):
        lone = ([parent(pay), child(6, 0, spending, **disability)], {})
        couple = (
            [
                parent(pay * 0.7),
                parent(pay * 0.6, age=37),
                child(6, 0, spending, **disability),
                child(2, 0, spending),
            ],
            {},
        )
        homes += [(region, [lone]), (region, [couple]), (region, [lone, couple])]
    return homes


@pytest.mark.parametrize("year", [2022, 2023, 2026])
def test_no_choice_leaves_a_home_with_less_than_the_claim(year):
    """The choice gives each home at least what it has when all its families
    claim, and what the top-up brings where that is more. A lone family's
    choice is the better of the two wherever its top-up beats its award.

    In 2022-23 and 2023-24 the model's award is too high by what National
    Insurance was cut within the year, so a family may keep a top-up that the
    model puts up to 1,000 below the claim."""
    homes = [
        (
            region,
            [
                (
                    [
                        {
                            **person,
                            **(
                                {"date_of_birth": (year - person["age"]) * 10_000 + 201}
                                if "date_of_birth" in person
                                else {}
                            ),
                        }
                        for person in people
                    ],
                    inputs,
                )
                for people, inputs in families
            ],
        )
        for region, families in grid()
    ]
    chosen = simulate(year, homes, [NET, CHOICE])
    claims = simulate(year, homes, [NET], choice=False)[NET]
    forgoes = simulate(year, homes, [NET], choice=True)[NET]
    alone = np.array([len(families) == 1 for _, families in homes])
    takes_top_up = chosen[CHOICE] > 0
    assert 0 < takes_top_up.sum() < len(homes)
    short = chosen[NET] < claims - 0.02
    assert not (short & ~takes_top_up).any()
    most = {2022: 1_000, 2023: 1_000}.get(year, 0)
    assert (chosen[NET][short] > claims[short] - most).all()
    gains = takes_top_up & ~short
    assert (chosen[NET][gains] > claims[gains]).all()
    assert chosen[NET][alone & takes_top_up] == pytest.approx(
        forgoes[alone & takes_top_up], abs=0.02
    )


def test_two_families_in_a_home_choose_as_they_would_alone():
    """The choice of one does not carry over to the other, whichever comes
    first, or to another home in the same simulation."""
    claims = (SCOTLAND_2022, {})
    takes_top_up = (
        [parent(75_000, age=40), child(6, 20160901, 10_000), child(3, 20190501, 9_000)],
        {},
    )
    alone = simulate(
        2022,
        [("SCOTLAND", [claims]), ("SCOTLAND", [takes_top_up])],
        [AWARD, TOP_UP],
    )
    together = simulate(
        2022,
        [
            ("SCOTLAND", [claims, takes_top_up]),
            ("SCOTLAND", [takes_top_up, claims]),
        ],
        [AWARD, TOP_UP],
    )
    assert alone[AWARD][0] > 0 and alone[TOP_UP][0] == 0
    assert alone[TOP_UP][1] > 0
    for name in (AWARD, TOP_UP):
        assert together[name] == pytest.approx([alone[name].sum()] * 2, abs=0.01)


def test_only_homes_with_a_choice_are_compared(monkeypatch):
    """Each side of the comparison is worked out for the two homes whose
    top-up beats an award, not for the other two, and reads nothing beyond
    them: no weighted rank or total, which would come out different."""
    sides, worked_out = [], set()
    set_input, run_formula = Simulation.set_input, Simulation._run_formula

    def recording(simulation, name, period, value):
        if name == CHOICE:
            sides.append(len(value))
        return set_input(simulation, name, period, value)

    def watching(simulation, variable, population, period):
        if getattr(simulation, WHOLE_POPULATION, None) is not None:
            worked_out.add(variable.name)
        return run_formula(simulation, variable, population, period)

    monkeypatch.setattr(Simulation, "set_input", recording)
    monkeypatch.setattr(Simulation, "_run_formula", watching)
    no_top_up = [parent(30_000), child(6, 20160901, 0)]
    no_award = [parent(95_000), child(6, 20160901, 5_000)]
    homes = [no_top_up, SCOTLAND_2022, no_award, SCOTLAND_2022]
    result = simulate(2022, [("SCOTLAND", [(x, {})]) for x in homes], [CHOICE])
    assert result[CHOICE].tolist() == [0, 0, 0, 0]
    assert sides and set(sides) == {2}, sides
    assert "cost_of_living_support_payment" in worked_out
    assert not worked_out & (WHOLE_POPULATION_VARIABLES - TAKEN_FROM_WHOLE_POPULATION)


def test_a_debt_does_not_move_the_choice():
    """Deductions repay what the family owes whether or not it claims, so a
    deduction from the award doesn't turn it to the top-up."""
    result = simulate(
        2022,
        [
            ("SCOTLAND", [(SCOTLAND_2022, inputs)])
            for inputs in (
                {},
                dict(
                    uc_deduction_random_draw=0.0,
                    uc_latent_deduction_rate=0.15,
                    uc_deduction_combination="ADVANCE_ONLY",
                ),
            )
        ],
        [CHOICE, "uc_deductions", AWARD],
    )
    assert result[CHOICE].tolist() == [0, 0]
    assert result["uc_deductions"][0] == 0
    assert result["uc_deductions"][1] > 6_478.27 - 6_000
    assert result[AWARD].sum() == pytest.approx(
        2 * 4_778.27 - result["uc_deductions"][1], abs=0.02
    )


@pytest.mark.parametrize("choice", [None, True, False])
def test_the_council_tax_reduction_that_an_award_ends(choice):
    """Wales, 2025-26: a couple of 70 and 55. Universal Credit is worth 250.12 and
    the Warm Home Discount 150, and it ends the older partner's Council Tax
    Reduction. The top-up on 1,000 of childcare is 200 and leaves it."""
    people = [
        parent(19_522, age=70),
        parent(15_561, age=55),
        child(3, 20220605, 1_000, dla_sc_category="MIDDLE"),
    ]
    names = [AWARD, TOP_UP, "council_tax_reduction"]
    home = ("WALES", [(people, {})], {"council_tax": 1_700})
    result = simulate(2025, [home], names, choice)
    award, top_up, reduction = [float(result[name][0]) for name in names]
    if choice is False:
        assert [award, top_up, reduction] == pytest.approx([250.12, 0, 0], abs=0.01)
    else:
        assert [award, top_up] == pytest.approx([0, 200], abs=0.01)
        assert reduction > 1_100


def test_a_parent_above_the_upper_earnings_limit_in_2022_23():
    """Scotland, 81,647 of pay and 7,200 of rent. The model's award is 580 for the
    year. By law it was 55.80 a month from April and 39.50 from July. On 6 November
    2022 the rates fell, also above the limit, so the award ended, and the Scottish
    Child Payment with it. The claim brings 1,595, less than the top-up of 2,000."""
    people = [
        parent(81_647, age=31),
        child(4, 20180105, 10_000, dla_sc_category="MIDDLE"),
        child(9, 20130105, 0),
    ]
    home = {"rent": 7_200, "tenure_type": "RENT_PRIVATELY", "council_tax": 1_700}
    names = [AWARD, TOP_UP]
    result = simulate(2022, [("SCOTLAND", [(people, {})], home)], names)
    award, top_up = [float(result[name][0]) for name in names]
    assert [award, top_up] == pytest.approx([0, 2_000], abs=0.01)


def test_an_award_that_begins_in_may():
    """Scotland, 2024-25. With last year's rates the award is nil until 6 May. The
    claim then brings 285 of Universal Credit, 1,255 of Scottish Child Payment and 59
    of Winter Heating Payment, 2 less than the top-up on 8,000 of childcare."""
    people = [
        parent(39_493, age=43),
        parent(11_189, age=33),
        child(3, 20210105, 8_000, dla_sc_category="MIDDLE"),
    ]
    award, top_up = one(2024, "SCOTLAND", people, [AWARD, TOP_UP])
    assert [award, top_up] == pytest.approx([0, 1_600], abs=0.01)


def test_the_first_cost_of_living_payment_needs_an_award_in_april_2022():
    """Wales, a couple of 55 and 68 with children of 15 and 3. The model's award is
    438. By law it is 166 and begins in May, so the first payment, 326, isn't due.
    The claim brings 490 with the second, and the top-up on 2,250 is 450. The claim
    in the model, 1,088, would be further from 490 than the top-up."""
    people = [
        parent(43_257, age=55),
        parent(11_945, age=68),
        child(15, 20070105, 0, dla_sc_category="MIDDLE"),
        child(3, 20190105, 2_250, dla_sc_category="HIGHER"),
    ]
    award, top_up = one(2022, "WALES", people, [AWARD, TOP_UP])
    assert [award, top_up] == pytest.approx([0, 450], abs=0.01)


def test_the_first_period_of_2023_24_has_last_years_rates():
    """London, a couple of 68 and 39. The model's award is 1,599.86. New rates began
    with the period from 6 May (SI 2023/316), so by law it is 1,476.42. The claim
    also brings 599 of Cost of Living Payments, or 900 with an award in the winter
    before. The top-up on 9,000 of childcare is 1,800."""
    people = [
        parent(35_625, age=68),
        parent(10_000, hours_worked=900),
        child(6, 20170105, 9_000, dla_sc_category="MIDDLE"),
    ]
    award, top_up = one(2023, "LONDON", people, [AWARD, TOP_UP])
    assert [award, top_up] == pytest.approx([0, 1_800], abs=0.01)
