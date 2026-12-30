"""Tax credits compare this year's income with last year's (TCA 2002 s.7(3)).

SI 2002/2008 reg 5 sets the change that is ignored: a rise of £5,000 in 2015-16
and £2,500 from 2016-17, and a fall of £2,500. This year's income is after the
claimants' grossed-up Gift Aid and gross member pension contributions (SI 2002/2006
reg 3(7)(b) and (c)), whether or not last year's is entered. An entered current
income is used as it stands. Households are made up, and every expected amount is
worked out by hand. Each element is rounded up to the penny by the day (SI
2002/2008 regs 7 and 8): in 2024-25, with 365 days, £3,456.55 and £547.50 for a
child and the family, £2,438.20 and £2,500.25 for a worker and a lone parent, and
£1,018.35 for 30 hours of work.
"""

import io

import numpy as np
import pandas as pd
import pytest
from policyengine_uk import Simulation

PREVIOUS = "tax_credits_previous_year_income"
CURRENT = "tax_credits_current_year_income"
RELEVANT = "tax_credits_relevant_income"
APPLICABLE = "tax_credits_applicable_income"


def household(*families, year=2024, country="ENGLAND", birthday=None):
    """One home. Each family is (adult inputs, family inputs, children's ages)."""
    people, benunits = {}, {}
    for i, (adult, unit, ages) in enumerate(families):
        people[f"adult{i}"] = {
            "age": {year: 35},
            "child_tax_credit_reported": {year: 1},
            **{k: {year: v} for k, v in adult.items()},
        }
        children = [f"child{i}_{j}" for j in range(len(ages))]
        for child, age in zip(children, ages, strict=True):
            people[child] = {"age": {year: age}}
        if birthday is not None:
            for member in [f"adult{i}", *children]:
                people[member]["months_since_last_birthday"] = {year: birthday}
        benunits[f"family{i}"] = {
            "members": [f"adult{i}", *children],
            "would_claim_CTC": {year: True},
            "would_claim_WTC": {year: True},
            "would_claim_uc": {year: False},
            **{
                k: v if isinstance(v, dict) else {year: v}
                for k, v in unit.items()
                if v is not None
            },
        }
    return Simulation(
        situation={
            "people": people,
            "benunits": benunits,
            "households": {
                "home": {"members": list(people), "country": {year: country}}
            },
        }
    )


def lone_parent(pay, previous=None, year=2024, ages=(8,), country="ENGLAND", **adult):
    family = ({"employment_income": pay, **adult}, {PREVIOUS: previous}, ages)
    return household(family, year=year, country=country)


def test_sick_pay_on_top_of_last_years_pay():
    # £20,000 of pay in both years, and £1,000 of sick pay this year. The rise
    # of £1,000 is ignored: £4,004.05 less 41% of (£20,000 - £19,995).
    sick = {"statutory_sick_pay": 1_000}
    entered = lone_parent(20_000, previous=20_000, **sick)
    assert entered.calculate(CURRENT, 2024)[0] == 21_000
    assert entered.calculate(APPLICABLE, 2024)[0] == 20_000
    assert entered.calculate("child_tax_credit", 2024)[0] == pytest.approx(
        4_002.00, abs=0.01
    )
    # Not entered: £4,004.05 less 41% of (£21,000 - £19,995).
    assert lone_parent(20_000, **sick).calculate("child_tax_credit", 2024)[
        0
    ] == pytest.approx(3_592.00, abs=0.01)


@pytest.mark.parametrize(
    "previous, pay, relevant, award",
    [
        # £5,956.80 of Working Tax Credit and £4,004.05 of Child Tax Credit, less
        # 41% of the relevant income above £7,955.
        # Working Tax Credit is gone at £22,483.79, the lowest income that
        # leaves none, and Child Tax Credit falls from there (reg 8(3)):
        # 41% of £16.21 is £6.64, and of £1,516.21 is £621.64.
        (20_000, 24_000, 21_500, 4_407.40),
        (24_000, 20_000, 22_500, 3_997.41),
        (None, 24_000, 24_000, 3_382.41),
        (None, 20_000, 20_000, 5_022.40),
    ],
)
def test_the_households_of_issue_3464(previous, pay, relevant, award):
    work = {"hours_worked": 30 * 52, "working_tax_credit_reported": 1}
    sim = lone_parent(pay, previous=previous, **work)
    assert sim.calculate(RELEVANT, 2024)[0] == relevant
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(award, abs=0.01)


@pytest.mark.parametrize("previous, award", [(None, 978.10), (18_000, 0)])
def test_a_large_fall_with_and_without_last_years_income(previous, award):
    # A worker on 30 hours whose pay falls from £18,000 to £14,000. £3,456.55 less
    # 41% of (£14,000 - £7,955) is £978.10. Last year's income is the fact that
    # decides: with £2,500 of the fall ignored, £16,500 leaves nothing (£3,456.55
    # less £3,503.45).
    worker = {
        "employment_income": 14_000,
        "hours_worked": 30 * 52,
        "working_tax_credit_reported": 1,
        "child_tax_credit_reported": 0,
    }
    sim = household((worker, {PREVIOUS: previous}, ()))
    assert sim.calculate("working_tax_credit", 2024)[0] == pytest.approx(
        award, abs=0.01
    )


@pytest.mark.parametrize(
    "year, previous, pay, relevant",
    [
        # A rise of the set amount is ignored, and a pound more counts.
        (2015, 20_000, 25_000, 20_000),
        (2015, 20_000, 25_001, 20_001),
        (2016, 20_000, 22_500, 20_000),
        (2016, 20_000, 22_501, 20_001),
        (2024, 20_000, 22_500, 20_000),
        (2024, 20_000, 22_501, 20_001),
        # The same for a fall.
        (2015, 20_000, 17_500, 20_000),
        (2015, 20_000, 17_499, 19_999),
        (2016, 20_000, 17_500, 20_000),
        (2016, 20_000, 17_499, 19_999),
        (2024, 20_000, 17_500, 20_000),
        (2024, 20_000, 17_499, 19_999),
        (2024, 20_000, 0, 2_500),
        # An income of nothing last year is an entry.
        (2024, 0, 2_000, 0),
        (2024, 0, 20_000, 17_500),
        (2024, 0, 0, 0),
        # A negative amount is not.
        (2024, -1, 20_000, 20_000),
        (2024, -0.01, 20_000, 20_000),
        (2024, None, 20_000, 20_000),
        # The pennies stay whole.
        (2024, 10_000, 17_000.37, 14_500.37),
    ],
)
def test_relevant_income(year, previous, pay, relevant):
    sim = lone_parent(pay, previous=previous, year=year)
    assert sim.calculate(RELEVANT, year)[0] == np.float32(relevant)


def test_an_entry_does_not_reach_another_family():
    pay = {"employment_income": 24_000.37}
    entered = household((pay, {PREVIOUS: 20_000}, (8,)), (pay, {}, (8,)))
    without = household((pay, {}, (8,)), (pay, {}, (8,)))
    relevant = entered.calculate(RELEVANT, 2024)
    assert relevant[0] == np.float32(21_500.37)
    assert relevant[1] == entered.calculate(CURRENT, 2024)[1]
    award = entered.calculate("tax_credits", 2024)
    assert award[0] > award[1] == without.calculate("tax_credits", 2024)[1]


def test_an_entry_applies_to_its_own_year():
    pay = {"employment_income": {2023: 24_000, 2024: 24_000}}
    sim = Simulation(
        situation={
            "people": {"adult": {"age": {2023: 35}, **pay}},
            "benunits": {"family": {"members": ["adult"], PREVIOUS: {2023: 20_000}}},
            "households": {"home": {"members": ["adult"]}},
        }
    )
    assert sim.calculate(RELEVANT, 2023)[0] == 21_500
    assert sim.calculate(PREVIOUS, 2024)[0] == -1
    assert sim.calculate(RELEVANT, 2024)[0] == 24_000


def test_pension_credit_still_lifts_the_income_test():
    pensioner = {"age": 70, "state_pension": 5_000}
    sim = household((pensioner, {PREVIOUS: 30_000}, (8,)), year=2023)
    assert sim.calculate("pension_credit", 2023)[0] > 0
    # £5,000 less the £300 disregard, plus the fall disregard.
    assert sim.calculate(RELEVANT, 2023)[0] == 7_200
    assert sim.calculate(APPLICABLE, 2023)[0] == 0


@pytest.mark.parametrize("previous, paid", [(18_725, True), (18_726, False)])
def test_best_start_foods_reads_the_relevant_income(previous, paid):
    # SSI 2019/193 reg 10(3) takes "relevant income" from s.7(3). In 2023-24
    # Child Tax Credit alone qualifies up to £18,725.
    sim = lone_parent(20_000, previous=previous, year=2023, country="SCOTLAND")
    assert sim.calculate("best_start_foods_qualifying_benefit", 2023)[0] == paid


@pytest.mark.parametrize("previous, met", [(16_190, True), (16_191, False)])
def test_targeted_childcare_reads_the_income_of_the_award(previous, met):
    # SI 2014/2147 reg 1(2): Working Tax Credit "by virtue of an award which
    # is based on an annual income not exceeding £16,190".
    work = {"hours_worked": 30 * 52, "working_tax_credit_reported": 1}
    sim = lone_parent(18_000, previous=previous, ages=(2,), **work)
    name = "meets_working_tax_credit_criteria_for_targeted_childcare_entitlement"
    assert sim.calculate(name, 2024)[0] == met


@pytest.mark.parametrize("previous, payment", [(25_000, 900), (None, 0)])
def test_cost_of_living_payments_of_2023_24(previous, payment):
    # Pay of £27,500 and £1,500 of sick pay after £25,000 last year. Relevant
    # income of £26,500 leaves an award: £3,780.78 less 41% of £7,775 is £593.03.
    # This year's £29,000 leaves none. The model uses the annual award for
    # all three payments. Section 3 of the Social Security (Additional
    # Payments) Act 2023 tests a payment in each qualifying period separately.
    sim = lone_parent(27_500, previous=previous, year=2023, statutory_sick_pay=1_500)
    assert sim.calculate("cost_of_living_means_tested_payment", 2023)[0] == payment


@pytest.mark.parametrize(
    "pay, previous, relevant, targeted, extended, award",
    [
        # £160 / 0.8 = £200 comes off this year's pay. After a large fall £2,500 is
        # added. Working Tax Credit is £4,938.45 less 41% of the income above
        # £7,955, rounded down to the penny.
        # 41% of £8,095 is £3,318.95.
        (13_750, 17_500, 16_050, 4_719.60, 0, 1_619.50),
        # 41% of £8,234.99, £8,235 and £8,235.01: £3,376.34, £3,376.35, £3,376.35.
        (13_889.99, 17_500, 16_189.99, 4_719.60, 0, 1_562.11),
        (13_890, 17_500, 16_190, 4_719.60, 0, 1_562.10),
        (13_890.01, 17_500, 16_190.01, 0, 4_719.60, 1_562.10),
        # Not entered: the gift comes off all the same. 41% of £5,595 is £2,293.95.
        (13_750, None, 13_550, 4_719.60, 0, 2_644.50),
        (16_390, None, 16_190, 4_719.60, 0, 1_562.10),
        (16_390.01, None, 16_190.01, 0, 4_719.60, 1_562.10),
        # Last year's entry already excludes last year's gross gift. 41% of £6,045
        # is £2,478.45.
        (13_750, 14_000, 14_000, 4_719.60, 0, 2_460.00),
    ],
)
def test_gift_aid_and_three_terms_of_childcare(
    pay, previous, relevant, targeted, extended, award
):
    # Three terms are 570 hours at £8.28.
    adult = {
        "employment_income": pay,
        "hours_worked": 1_040,
        "gift_aid": 160,
        "statutory_sick_pay": 0,
        "working_tax_credit_reported": 1,
    }
    unit = {
        PREVIOUS: previous,
        "would_claim_targeted_childcare": True,
        "would_claim_extended_childcare": bool(extended),
    }
    sim = household((adult, unit, (2,)), birthday=7)
    assert sim.calculate("targeted_childcare_entitlement", 2024)[1] == pytest.approx(
        targeted
    )
    assert sim.calculate("extended_childcare_entitlement", 2024)[0] == pytest.approx(
        extended
    )
    assert sim.calculate(CURRENT, 2024)[0] == np.float32(pay - 200)
    assert sim.calculate(RELEVANT, 2024)[0] == np.float32(relevant)
    assert sim.calculate("working_tax_credit", 2024)[0] == pytest.approx(
        award, abs=0.001
    )


@pytest.mark.parametrize("pay, eligible", [(15_689.99, True), (15_690.01, False)])
def test_member_pension_comes_off_before_the_comparison(pay, eligible):
    sim = lone_parent(
        pay,
        previous=20_000,
        ages=(2,),
        employee_pension_contributions=2_000,
        hours_worked=1_040,
        working_tax_credit_reported=1,
    )
    # Pay less £2,000 is over £2,500 below last year's £20,000, so £2,500 is added.
    assert sim.calculate(CURRENT, 2024)[0] == np.float32(pay - 2_000)
    assert sim.calculate(RELEVANT, 2024)[0] == np.float32(pay - 2_000 + 2_500)
    name = "meets_working_tax_credit_criteria_for_targeted_childcare_entitlement"
    assert sim.calculate(name, 2024)[0] == eligible


@pytest.mark.parametrize("pay, met", [(16_390, True), (16_390.01, False)])
def test_ctc_only_childcare_uses_income_after_gift_aid(pay, met):
    # The £200 gross gift leaves £16,190, the limit, and a penny over it.
    sim = lone_parent(pay, ages=(2,), gift_aid=160, hours_worked=0)
    assert sim.calculate(CURRENT, 2024)[0] == np.float32(pay - 200)
    name = "meets_child_tax_credit_criteria_for_targeted_childcare_entitlement"
    assert sim.calculate(name, 2024)[0] == met


@pytest.mark.parametrize("previous, relevant", [(0, 17_400), (None, 19_900)])
def test_gifts_and_pensions_of_joint_claimants_only(previous, relevant):
    # £21,000 less gross gifts of £100 and £200 and contributions of £500 and £300
    # is £19,900. The child's gift and contribution are not the claimants'. After
    # a rise from nothing, £2,500 of it is ignored.
    people = {
        "a": {
            "age": {2024: 35},
            "employment_income": {2024: 21_000},
            "gift_aid": {2024: 80},
            "employee_pension_contributions": {2024: 500},
        },
        "b": {
            "age": {2024: 37},
            "gift_aid": {2024: 160},
            "personal_pension_contributions": {2024: 300},
        },
        "child": {
            "age": {2024: 8},
            "gift_aid": {2024: 40},
            "personal_pension_contributions": {2024: 400},
        },
    }
    members = {"members": list(people)}
    entry = {} if previous is None else {PREVIOUS: {2024: previous}}
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {**members, **entry}},
            "households": {"home": members.copy()},
        }
    )
    assert sim.calculate(CURRENT, 2024)[0] == 19_900
    assert sim.calculate(RELEVANT, 2024)[0] == relevant


def test_pension_after_large_fall():
    sim = lone_parent(22_000, previous=30_000, employee_pension_contributions=2_000)
    assert sim.calculate(CURRENT, 2024)[0] == 20_000
    assert sim.calculate(RELEVANT, 2024)[0] == 22_500
    # £4,004.05 less 41% of (£22,500 - £19,995).
    assert sim.calculate("child_tax_credit", 2024)[0] == pytest.approx(
        2_977.00, abs=0.01
    )


@pytest.mark.parametrize(
    "previous, targeted, extended", [(None, 4_719.60, 0), (17_500, 0, 4_719.60)]
)
def test_three_terms_can_switch_between_childcare_routes(previous, targeted, extended):
    # 570 hours at £8.28. Without Gift Aid the comparison uses £16,250.
    adult = {
        "employment_income": 13_750,
        "hours_worked": 1_040,
        "working_tax_credit_reported": 1,
        "statutory_sick_pay": 0,
    }
    unit = {
        PREVIOUS: previous,
        "would_claim_targeted_childcare": True,
        "would_claim_extended_childcare": True,
    }
    sim = household((adult, unit, (2,)), birthday=7)
    assert sim.calculate("targeted_childcare_entitlement", 2024)[1] == pytest.approx(
        targeted
    )
    assert sim.calculate("extended_childcare_entitlement", 2024)[0] == pytest.approx(
        extended
    )


@pytest.mark.parametrize("entered", [False, True])
@pytest.mark.parametrize(
    "pay, gift, pension, current, previous, net, compared, award, award_compared",
    [
        # Child Tax Credit is £4,004.05 less 41% of the income above £19,995, rounded
        # down to the penny. The first award is without last year's income.
        # £240 grosses up to £300. A £300 fall is ignored: 41% of £1,705 is £699.05,
        # and of £2,005 is £822.05.
        (22_000, 240, 0, None, 22_000, 21_700, 22_000, 3_305.00, 3_182.00),
        # A fall of £6,300: £2,500 is added. 41% of £4,205 is £1,724.05.
        (22_000, 240, 0, None, 28_000, 21_700, 24_200, 3_305.00, 2_280.00),
        # £200 and £2,000 come off, which leaves less than £19,995. After the fall,
        # 41% of £2,305 is £945.05.
        (22_000, 160, 2_000, None, 30_000, 19_800, 22_300, 4_004.05, 3_059.00),
        # Net income £2,500 above last year's, and a penny more. 41% of £5
        # and of £5.01 is £2.05, and of £2,505 and £2,505.01 is £1,027.05.
        (25_000, 160, 2_300, None, 20_000, 22_500, 20_000, 2_977.00, 4_002.00),
        (25_000.01, 160, 2_300, None, 20_000, 22_500.01, 20_000.01, 2_977.00, 4_002.00),
        # An entered income is after both deductions, and nothing more comes off,
        # even if it isn't pay less the two. 41% of £3,005 is £1,232.05.
        (26_000, 0, 4_000, 22_000, 22_000, 22_000, 22_000, 3_182.00, 3_182.00),
        (26_200, 160, 4_000, 23_000, 23_000, 23_000, 23_000, 2_772.00, 2_772.00),
        # An entered income £2,500 below last year's, and a penny more. 41% of
        # £4,505 is £1,847.05.
        (26_200, 160, 4_000, 22_000, 24_500, 22_000, 24_500, 3_182.00, 2_157.00),
        (26_200, 160, 4_000, 22_000, 24_500.01, 22_000, 24_500, 3_182.00, 2_157.00),
        # A pound inside the limit: 41% of £4,504 is £1,846.64.
        (26_200, 160, 4_000, 22_000, 24_499, 22_000, 24_499, 3_182.00, 2_157.41),
    ],
)
def test_deductions_with_and_without_last_years_income(
    entered, pay, gift, pension, current, previous, net, compared, award, award_compared
):
    adult = {
        "employment_income": pay,
        "gift_aid": gift,
        "employee_pension_contributions": pension,
    }
    unit = {CURRENT: current, PREVIOUS: previous if entered else None}
    sim = household((adult, unit, (8,)))
    assert sim.calculate(CURRENT, 2024)[0] == np.float32(net)
    assert sim.calculate(RELEVANT, 2024)[0] == np.float32(compared if entered else net)
    assert sim.calculate("child_tax_credit", 2024)[0] == pytest.approx(
        award_compared if entered else award, abs=0.001
    )


@pytest.mark.parametrize("override", [False, True])
def test_comparison_after_csv_round_trip(override):
    # Two families share a home. Only the first reports last year's income. Each has
    # £22,000 less a £200 gross gift and £2,000 of contributions, £19,800, in both
    # years, or an entered £19,000 in 2023. £2,500 of the first's fall is ignored.
    inputs = {
        "person_id__2023": [1, 2],
        "person_benunit_id__2023": [1, 2],
        "person_household_id__2023": [1, 1],
        "age__2023": [35, 36],
        "employment_income__2023": [22_000, 22_000],
        "employment_income__2024": [22_000, 22_000],
        "gift_aid__2023": [160, 160],
        "gift_aid__2024": [160, 160],
        "employee_pension_contributions__2023": [2_000, 2_000],
        "employee_pension_contributions__2024": [2_000, 2_000],
        f"{PREVIOUS}__2023": [30_000, -1],
    }
    if override:
        inputs[f"{CURRENT}__2023"] = [19_000, 19_000]
    sim = Simulation(dataset=pd.DataFrame(inputs))
    saved = sim.to_input_dataframe().to_csv(index=False)
    reloaded = Simulation(dataset=pd.read_csv(io.StringIO(saved)))
    for model in (sim, reloaded):
        assert model.calculate(RELEVANT, 2023).tolist() == (
            [21_500, 19_000] if override else [22_300, 19_800]
        )
        assert model.calculate(PREVIOUS, 2024).tolist() == [-1, -1]
        assert model.calculate(RELEVANT, 2024).tolist() == [19_800, 19_800]


@pytest.mark.parametrize(
    "year, country, limit, criterion",
    [
        (2023, "SCOTLAND", 18_725, "best_start_foods_qualifying_benefit"),
        (
            2024,
            "ENGLAND",
            16_190,
            "meets_working_tax_credit_criteria_for_targeted_childcare_entitlement",
        ),
    ],
)
def test_each_family_in_a_home_has_its_own_gift_and_last_years_income(
    year, country, limit, criterion
):
    adult = {"employment_income": limit + 1}
    if country == "ENGLAND":
        adult.update(hours_worked=1_040, working_tax_credit_reported=1)
    giver = {**adult, "gift_aid": 160}
    # The £200 gross gift leaves £199 under the limit. For the first family that is
    # exactly £2,500 more than last year's income, which then counts. The second
    # has no entry. The third gave nothing, so it is £1 over the limit.
    sim = household(
        (giver, {PREVIOUS: limit - 2_699}, (2,)),
        (giver, {}, (2,)),
        (adult, {}, (2,)),
        year=year,
        country=country,
    )
    assert sim.calculate(CURRENT, year).tolist() == [
        limit - 199,
        limit - 199,
        limit + 1,
    ]
    assert sim.calculate(RELEVANT, year).tolist() == [
        limit - 2_699,
        limit - 199,
        limit + 1,
    ]
    assert sim.calculate(criterion, year).tolist() == [True, True, False]
