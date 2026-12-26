"""Tax credits compare this year's income with last year's (TCA 2002 s.7(3)).

SI 2002/2008 reg 5 sets the change that is ignored: a rise of £5,000 in 2015-16
and £2,500 from 2016-17, and a fall of £2,500. Households are made up, and every
expected amount is worked out by hand from the annual rates. The law rounds
each element up by the day, which adds up to £11 a year to an award here, so
the awards have a tolerance.
"""

import numpy as np
import pytest
from policyengine_uk import Simulation

PREVIOUS = "tax_credits_previous_year_income"
CURRENT = "tax_credits_current_year_income"
RELEVANT = "tax_credits_relevant_income"
APPLICABLE = "tax_credits_applicable_income"
DAILY_ROUNDING = 15


def household(*families, year=2024, country="ENGLAND"):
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
    # of £1,000 is ignored: £4,000 less 41% of (£20,000 - £19,995).
    sick = {"statutory_sick_pay": 1_000}
    entered = lone_parent(20_000, previous=20_000, **sick)
    assert entered.calculate(CURRENT, 2024)[0] == 21_000
    assert entered.calculate(APPLICABLE, 2024)[0] == 20_000
    assert entered.calculate("child_tax_credit", 2024)[0] == pytest.approx(
        3_997.95, abs=DAILY_ROUNDING
    )
    # Not entered: £4,000 less 41% of (£21,000 - £19,995).
    assert lone_parent(20_000, **sick).calculate("child_tax_credit", 2024)[
        0
    ] == pytest.approx(3_587.95, abs=DAILY_ROUNDING)


@pytest.mark.parametrize(
    "previous, pay, relevant, award",
    [
        # £5,950 of Working Tax Credit and £4,000 of Child Tax Credit, less
        # 41% of the relevant income above £7,955.
        (20_000, 24_000, 21_500, 4_396.55),
        (24_000, 20_000, 22_500, 3_986.55),
        (None, 24_000, 24_000, 3_371.55),
        (None, 20_000, 20_000, 5_011.55),
    ],
)
def test_the_households_of_issue_3464(previous, pay, relevant, award):
    work = {"hours_worked": 30 * 52, "working_tax_credit_reported": 1}
    sim = lone_parent(pay, previous=previous, **work)
    assert sim.calculate(RELEVANT, 2024)[0] == relevant
    assert sim.calculate("tax_credits", 2024)[0] == pytest.approx(
        award, abs=DAILY_ROUNDING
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
    # income of £26,500 leaves an award: £3,780 less 41% of £7,775 is £592.25.
    # This year's £29,000 leaves none.
    sim = lone_parent(27_500, previous=previous, year=2023, statutory_sick_pay=1_500)
    assert sim.calculate("cost_of_living_means_tested_payment", 2023)[0] == payment
