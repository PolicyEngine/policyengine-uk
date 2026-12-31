"""Critical workers whose extra work because of coronavirus took them over
£100,000 in 2020-21 kept their childcare support up to £150,000.

Tax-Free Childcare: SI 2015/448 reg. 15(1A) and (1B), from 21 July 2020. Without
coronavirus the worker's adjusted net income would have been no more than
£100,000. Three three-month declarations begin from that day in the year, so a
family has at most three quarters of the yearly £2,000 for each child.

30 hours in England: SI 2016/1257 reg. 4(5A), from 31 July 2020. The income over
£100,000 is mainly from work because of coronavirus. Hours begin with the term
after a declaration (reg. 35), so in September 2020.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

EXTRA = "coronavirus_critical_worker_extra_income"
TOP_UP = "tax_free_childcare"
HOURS = "extended_childcare_entitlement"
# 20% of £10,000 is £2,000, the most for a year.
YEAR, THREE_PERIODS = 2_000, 1_500
# 15 hours above the universal 15, 38 weeks, £5.88 an hour, in three terms or two.
THREE_TERMS, TWO_TERMS = 3_351.60, 2_234.40


def adult(pay, extra=0, **inputs):
    return {
        "age": 35,
        "employment_income": pay,
        EXTRA: extra,
        "is_claimant_or_partner": True,
        **inputs,
    }


def child(year=2020, **inputs):
    """Three all year, with £10,000 of childcare."""
    return {
        "age": 3,
        "date_of_birth": (year - 3) * 10_000 + 115,
        "childcare_expenses": 10_000,
        "is_claimant_or_partner": False,
        **inputs,
    }


def simulate(families, year=2020, regions=None):
    """One simulation of many households, each a list of benefit units, each a
    list of people. Returns a function giving each benefit unit's total."""
    people, benunits, households = {}, {}, {}
    for h, units in enumerate(families):
        members = []
        for b, unit in enumerate(units):
            names = [f"p{h}_{b}_{i}" for i in range(len(unit))]
            for name, inputs in zip(names, unit):
                people[name] = {k: {year: v} for k, v in inputs.items()}
            benunits[f"b{h}_{b}"] = {"members": names}
            members += names
        region = regions[h] if regions else "LONDON"
        households[f"h{h}"] = {"members": members, "region": {year: region}}
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    return lambda variable: np.asarray(
        simulation.calculate(variable, year, map_to="benunit")
    )


def test_a_critical_worker_on_110_000():
    """£15,000 of the £110,000 is extra, so £95,000 without coronavirus."""
    total = simulate([[[adult(110_000, 15_000), child()]]])
    assert total(TOP_UP) == pytest.approx([THREE_PERIODS])
    assert total(HOURS) == pytest.approx([TWO_TERMS], abs=0.01)
    # What the family weighs against a Universal Credit award is the same.
    without = "tax_free_childcare_without_universal_credit"
    assert total(without) == pytest.approx([THREE_PERIODS])


@pytest.mark.parametrize(
    "pay, extra, top_up, hours",
    [
        # Not over £100,000: nothing changes.
        (100_000, 0, YEAR, THREE_TERMS),
        (90_000, 15_000, YEAR, THREE_TERMS),
        (99_000, -5_000, YEAR, THREE_TERMS),
        # Not a critical worker.
        (100_000.01, 0, 0, 0),
        (110_000, 0, 0, 0),
        (110_000, -15_000, 0, 0),
        # £100,000 without the extra, and a penny over.
        (100_000.01, 0.01, THREE_PERIODS, TWO_TERMS),
        (110_000, 10_000, THREE_PERIODS, TWO_TERMS),
        (110_000, 9_999.99, 0, TWO_TERMS),
        (140_000.01, 40_000.01, THREE_PERIODS, TWO_TERMS),
        (140_000.02, 40_000.01, 0, TWO_TERMS),
        # The extra is half of the £20,000 over the limit, and a penny more.
        (120_000, 10_000, 0, 0),
        (120_000, 10_000.01, 0, TWO_TERMS),
        # £150,000, and a penny over.
        (150_000, 50_000, THREE_PERIODS, TWO_TERMS),
        (150_000.01, 50_000.01, 0, 0),
        (150_000.01, 150_000.01, 0, 0),
    ],
)
def test_each_limit_to_the_penny(pay, extra, top_up, hours):
    total = simulate([[[adult(pay, extra), child()]]])
    assert total(TOP_UP) == pytest.approx([top_up])
    assert total(HOURS) == pytest.approx([hours], abs=0.01)


def test_three_quarters_of_what_each_child_would_have_in_a_year():
    children = [
        # 20% of £4,000 is £800, and of £20,000 is £4,000.
        child(childcare_expenses=4_000),
        child(childcare_expenses=20_000, is_disabled_for_benefits=True),
        child(childcare_expenses=0),
        child(childcare_expenses=-4_000),
    ]
    families = [[[adult(110_000, 15_000), *children]]]
    families += [[[adult(110_000, 15_000), one]] for one in children]
    assert simulate(families)(TOP_UP) == pytest.approx([3_600, 600, 3_000, 0, 0])


def test_couples_and_other_families():
    critical = adult(110_000, 15_000)
    ordinary = adult(30_000)
    # A lone parent's pay that leaves no Universal Credit, which bars the top-up.
    alone = adult(60_000)
    over = adult(110_000)
    families = [
        # The limit is each person's, so both must meet it.
        [[critical, ordinary, child()]],
        [[ordinary, critical, child()]],
        [[critical, critical, child()]],
        [[critical, over, child()]],
        [[ordinary, over, child()]],
        # A partner's extra income is not the other's.
        [[over, adult(30_000, 15_000), child()]],
        # Two families in one household.
        [[critical, child()], [over, child()]],
        [[alone, child()], [critical, child()]],
        # An extra amount entered for the child does nothing.
        [[over, child(**{EXTRA: 15_000})]],
        [[alone, child(**{EXTRA: 15_000})]],
    ]
    total = simulate(families)
    some, none, full = (
        (THREE_PERIODS, TWO_TERMS),
        (0, 0),
        (YEAR, THREE_TERMS),
    )
    expected = [some, some, some, none, none, none]
    expected += [some, none, full, some, none, full]
    assert total(TOP_UP) == pytest.approx([top_up for top_up, _ in expected])
    assert total(HOURS) == pytest.approx([hours for _, hours in expected], abs=0.01)


def test_the_top_up_is_for_the_whole_uk_and_the_hours_for_england():
    regions = ["SOUTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
    total = simulate([[[adult(110_000, 15_000), child()]]] * 4, regions=regions)
    assert total(TOP_UP) == pytest.approx([THREE_PERIODS] * 4)
    assert total(HOURS) == pytest.approx([TWO_TERMS, 0, 0, 0], abs=0.01)


@pytest.mark.parametrize("year", [y for y in range(2015, 2027) if y != 2020])
def test_other_years_keep_the_ordinary_limit(year):
    total = simulate(
        [
            [[adult(110_000, 15_000), child(year)]],
            [[adult(100_000, 15_000), child(year)]],
            [[adult(100_000), child(year)]],
        ],
        year,
    )
    for variable in (TOP_UP, HOURS):
        exception, extra, ordinary = total(variable)
        assert exception == 0
        assert extra == ordinary


def test_extra_pay_preserves_usual_family_roles():
    kid = child(is_disabled_for_benefits=True, childcare_expenses=20_000)
    del kid["is_claimant_or_partner"]
    # The usual age gap rule treats the younger adult as a child only at 48.
    for age in (48, 42):
        parent = {"age": age, "employment_income": 110_000, EXTRA: 15_000}
        other = {"age": 23, "employment_income": 110_000}
        total = simulate([[[parent, other, kid]]])
        assert total(TOP_UP)[0] == pytest.approx(3_000 if age == 48 else 0, abs=0.01)
        assert total(HOURS)[0] == pytest.approx(TWO_TERMS if age == 48 else 0, abs=0.01)

    # Supplying only the son’s role leaves the claimant flag false too.
    other["is_claimant_or_partner"] = False
    total = simulate([[[parent, other, kid]]])
    assert total(TOP_UP)[0] == pytest.approx(0, abs=0.01)
    assert total(HOURS)[0] == pytest.approx(0, abs=0.01)


def test_income_parts_on_either_side_of_the_limits():
    # Pay plus a pension: keep the pennies separate before adding them.
    cases = [
        (99_999.99, 1, YEAR, THREE_TERMS),
        (100_000.01, 1, THREE_PERIODS, TWO_TERMS),
        (119_999.99, 10_000, 0, TWO_TERMS),
        (120_000.01, 10_000, 0, 0),
        (139_999.99, 40_000, THREE_PERIODS, TWO_TERMS),
        (140_000.01, 40_000, 0, TWO_TERMS),
        (140_000.02, 40_000.01, 0, TWO_TERMS),
        (140_000.01, 20_000.01, 0, TWO_TERMS),
        (149_999.99, 50_000, THREE_PERIODS, TWO_TERMS),
        (150_000.01, 50_001, 0, 0),
    ]
    families = []
    for income, extra, _, _ in cases:
        pay = min(income, 100_000)
        worker = adult(pay, extra, private_pension_income=round(income - pay, 2))
        families.append([[worker, child()]])
    total = simulate(families)
    assert total(TOP_UP) == pytest.approx([case[2] for case in cases], abs=0.01)
    assert total(HOURS) == pytest.approx([case[3] for case in cases], abs=0.01)


def test_last_week_of_eligibility_in_the_first_declaration():
    # 21 July to 5 September inclusive: 47 of 92 days. Reg 12(3)
    # counts through the following day for the maximum.
    families = []
    expected = []
    for age, multiplier in ((11, 1), (16, 2)):
        for spend, days in ((10_000, 47), (20_000, 48)):
            kid = child(
                age=age,
                date_of_birth=(2020 - age) * 10_000 + 115,
                is_disabled_for_benefits=age == 16,
                childcare_expenses=spend * multiplier,
            )
            families.append([[adult(110_000, 15_000), kid]])
            expected.append(500 * multiplier * days / 92)
    total = simulate(families)
    for award in (TOP_UP, "tax_free_childcare_without_universal_credit"):
        assert total(award) == pytest.approx(expected, abs=0.01)


def test_pension_alone_cannot_supply_extra_earnings():
    carer = adult(0, 20_000, carers_allowance=3_500, private_pension_income=110_000)
    assert simulate([[[adult(30_000), carer, child()]]])(HOURS)[0] == 0


def test_a_partner_on_a_listed_benefit_needs_the_limit_too():
    """SI 2016/1257 reg. 9 let one parent be on Carer's Allowance beside a
    working one, and reg. 4(7) tested both against the income limit."""
    carer = dict(carers_allowance=3_500, private_pension_income=90_000)
    families = [
        [[adult(30_000), adult(20_000, extra, **carer), child()]]
        for extra in (0, 20_000)
    ]
    assert simulate(families)(HOURS) == pytest.approx([0, TWO_TERMS], abs=0.01)


def test_a_parent_on_leave_from_critical_work():
    """The minimum income is waived for a parent on leave, for a child other
    than the new one. The income limit is not."""
    leave = dict(tax_free_childcare_qualifying_temporary_absence=True)
    families = [
        [[adult(110_000, extra, **leave), child(is_child_parental_leave_is_for=new)]]
        for extra, new in ((0, False), (15_000, False), (15_000, True))
    ]
    # Pay of £110,000 also meets the minimum income, so the hours don't rest on
    # the leave, and the new child has them too.
    hours = simulate(families)(HOURS)
    assert hours == pytest.approx([0, TWO_TERMS, TWO_TERMS], abs=0.01)


def test_extra_pay_does_not_turn_an_adult_son_into_a_partner():
    kid = child()
    del kid["is_claimant_or_partner"]
    mother = {"age": 48, "employment_income": 60_000}
    son = {"age": 23, "employment_income": 110_000, EXTRA: 15_000}
    for explicit in (False, True):
        if explicit:
            mother["is_claimant_or_partner"] = True
            son["is_claimant_or_partner"] = False
        total = simulate([[[mother, son, kid]]])
        assert total(TOP_UP) == pytest.approx([YEAR], abs=0.01)
        assert total(HOURS) == pytest.approx([THREE_TERMS], abs=0.01)


def test_foster_and_own_child_share_the_critical_worker_limit():
    cases = [
        (95_000, 0, THREE_TERMS),
        (99_999.99, 0, THREE_TERMS),
        (100_000, 0, THREE_TERMS),
        (100_000.01, 0.01, TWO_TERMS),
        (110_000, 4_999.99, 0),
        (110_000, 5_000, 0),
        (110_000, 5_000.01, TWO_TERMS),
        (110_000, 15_000, TWO_TERMS),
        (149_999.99, 50_000, TWO_TERMS),
        (150_000, 50_000, TWO_TERMS),
        (150_000.01, 50_000, 0),
    ]
    foster = child(
        is_looked_after_by_local_authority=True,
        foster_child_work_agreed_for_free_hours=True,
    )
    total = simulate(
        [
            [[adult(pay, extra, is_foster_parent=True), child(), foster]]
            for pay, extra, _ in cases
        ]
    )
    assert total(HOURS) == pytest.approx([2 * hours for _, _, hours in cases], abs=0.01)


def test_supplied_child_share_scales_the_three_periods():
    kid = child(tax_free_childcare_child_share_of_year=0.5)
    total = simulate([[[adult(110_000, 15_000), kid]]])
    assert total(TOP_UP) == pytest.approx([THREE_PERIODS / 2], abs=0.01)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_taxable_basic_income_counts_towards_income_without_extra_work():
    # £110,000 less £15,000 leaves room for £5,000 of taxable basic income.
    people = {
        name: {key: {2020: value} for key, value in facts.items()}
        for name, facts in (("parent", adult(110_000, 15_000)), ("child", child()))
    }
    axis = dict(name="basic_income", min=4_999.99, max=5_000.01, count=3, period=2020)
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": list(people)}},
            "households": {
                "home": {"members": list(people), "region": {2020: "LONDON"}}
            },
            "axes": [[axis]],
        },
        reform={
            "gov.contrib.ubi_center.basic_income.interactions.include_in_taxable_income": {
                "2020-01-01.2020-12-31": True
            }
        },
    )
    assert simulation.calculate(TOP_UP, 2020, map_to="benunit") == pytest.approx(
        [THREE_PERIODS, THREE_PERIODS, 0], abs=0.01
    )
    assert simulation.calculate(HOURS, 2020, map_to="benunit") == pytest.approx(
        [TWO_TERMS] * 3, abs=0.01
    )
