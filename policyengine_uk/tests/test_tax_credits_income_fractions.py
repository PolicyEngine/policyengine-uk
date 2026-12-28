"""Maternity pay beside deductions, and fractions of a penny, in tax credit income.

A gift of whole pence can gross up to a fraction of a penny: £80.01 is
£100.0125 (SI 2002/2006 reg 3(7)(b); ITA 2007 s. 414). The regulations say what
to do with it once. For the taper, the income is "rounded down to the nearest
penny" (SI 2002/2008 regs 7(3) and 8(3), Step 5). The two childcare criteria
ask for an income "not exceeding £16,190" (SI 2014/2147 reg 1(2)) and round
nothing, so £16,190.0025 is over.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

YEAR = 2024
INCOME = "tax_credits_current_year_income"
CHILD = "meets_child_tax_credit_criteria_for_targeted_childcare_entitlement"
WORKING = "meets_working_tax_credit_criteria_for_targeted_childcare_entitlement"


def simulate(claimants, **awards):
    """A claimant with a two-year-old for each entry, each in a home of its own."""
    people, benunits, households = {}, {}, {}
    for i, inputs in enumerate(claimants):
        members = [f"claimant_{i}", f"child_{i}"]
        people[members[0]] = {
            **{name: {YEAR: value} for name, value in {"age": 30, **inputs}.items()},
        }
        people[members[1]] = {"age": {YEAR: 2}}
        benunits[f"family_{i}"] = {
            "members": members,
            **{name: {YEAR: value} for name, value in awards.items()},
        }
        households[f"home_{i}"] = {"members": members, "region": {YEAR: "LONDON"}}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


def meets_criteria(claimants):
    """Whether each meets the criterion of the credit they get."""
    child = simulate(claimants, child_tax_credit=3_000, working_tax_credit=0)
    working = simulate(claimants, child_tax_credit=0, working_tax_credit=2_000)
    return (
        list(np.asarray(child.calculate(CHILD, YEAR))),
        list(np.asarray(working.calculate(WORKING, YEAR))),
    )


def mother(pay):
    """£1,800 of statutory maternity pay over ten weeks counts as £800, and
    £800 of gross pension contributions comes off."""
    return {
        "employment_income": pay,
        "statutory_maternity_pay": 1_800,
        "statutory_maternity_pay_weeks": 10,
        "personal_pension_contributions": 800,
    }


def test_maternity_pay_and_pension_contributions_count_together():
    # Income is the pay: + 800 - 800. Main adds the 800 and takes nothing off:
    # 16,991 / 16,990 / 16,989.99, and meets neither criterion for any of them.
    claimants = [mother(16_191), mother(16_190), mother(16_189.99), mother(16_190.01)]
    income = simulate(claimants).calculate(INCOME, YEAR)
    np.testing.assert_allclose(
        np.asarray(income), [16_191, 16_190, 16_189.99, 16_190.01], atol=0.001
    )
    expected = [False, True, True, False]
    assert meets_criteria(claimants) == (expected, expected)


def donor(pay, gift):
    return {"employment_income": pay, "gift_aid": gift}


def test_a_fraction_of_a_penny_over_the_ceiling_is_over():
    # Main takes no gift off, so each has over £16,290 and meets neither.
    cases = [
        # 16,290.04 - 80.03 / 0.8 = 16,190.0025.
        (donor(16_290.04, 80.03), False),
        # 16,290.03 - 100.025 = 16,190.005 and 16,290.02 - 100.0125 = 16,190.0075.
        (donor(16_290.03, 80.02), False),
        (donor(16_290.02, 80.01), False),
        # A penny less of pay is under: 16,189.9925, 16,189.995 and 16,189.9975.
        (donor(16_290.03, 80.03), True),
        (donor(16_290.02, 80.02), True),
        (donor(16_290.01, 80.01), True),
        # 16,290 - 80 / 0.8 = 16,190.
        (donor(16_290, 80), True),
        (donor(16_290.01, 80), False),
    ]
    expected = [within for _, within in cases]
    assert meets_criteria([claimant for claimant, _ in cases]) == (expected, expected)


def test_income_is_rounded_down_to_the_penny_for_the_taper():
    # Child Tax Credit alone tapers from £19,995 in 2024-25. Main takes no gift
    # off, so it reduces each by 41% of about £100: £41.00 for the first.
    cases = [
        # 20,095.02 - 100.0125 = 19,995.0075, rounded down to the threshold.
        (donor(20_095.02, 80.01), 0),
        (donor(20_095.03, 80.02), 0),
        (donor(20_095.04, 80.03), 0),
        # 19,995.0175 is rounded down to 19,995.01. 41% of that penny is
        # rounded down too (SI 2002/2008 reg 8(3), Step 6), and so is 41% of
        # two pence. 41% of three is 1.23, so a penny.
        (donor(20_095.03, 80.01), 0),
        (donor(20_095, 80), 0),
        (donor(20_095.01, 80), 0),
        (donor(20_095.02, 80), 0),
        (donor(20_095.03, 80), 0.01),
        # 19,995.0275 counts as two pence over, 19,995.0375 as three.
        (donor(20_095.04, 80.01), 0),
        (donor(20_095.05, 80.01), 0.01),
        (donor(20_094.99, 80), 0),
        # 20,195.0275 - 19,995 is 200.02 once rounded down. 41% is 82.0082.
        (donor(20_295.04, 80.01), 82),
    ]
    simulation = simulate(
        [claimant for claimant, _ in cases], CTC_maximum_rate=3_000, WTC_maximum_rate=0
    )
    np.testing.assert_allclose(
        np.asarray(simulation.calculate("tax_credits_reduction", YEAR)),
        [reduction for _, reduction in cases],
        atol=0.0001,
    )


def test_negative_sick_pay_does_not_lower_the_income():
    # Main takes the 500 off: 9,500.
    claimants = [
        {"employment_income": 10_000, "statutory_sick_pay": pay} for pay in (-500, 500)
    ]
    income = np.asarray(simulate(claimants).calculate(INCOME, YEAR))
    np.testing.assert_allclose(income, [10_000, 10_500], atol=0.001)


def test_drawn_gifts_beside_exact_fractions():
    """Pay that puts the income within a few pence of each limit, with gifts of
    any number of pence. The expected income is an exact fraction."""
    rng = np.random.default_rng(2859)
    for limit in (16_190, 19_995):
        gifts = rng.integers(1, 100_000, 300)
        highest = 3 if limit == 16_190 else 9
        pay = np.round(limit * 100 + gifts * 1.25) + rng.integers(-2, highest, 300)
        claimants = [donor(p / 100, g / 100) for p, g in zip(pay, gifts)]
        # In quarters of a penny, which are whole numbers.
        income = 4 * pay.astype(int) - 5 * gifts
        if limit == 16_190:
            within = list(income <= 4 * 1_619_000)
            assert any(within) and not all(within)
            assert meets_criteria(claimants) == (within, within)
        else:
            simulation = simulate(claimants, CTC_maximum_rate=3_000, WTC_maximum_rate=0)
            over = np.maximum(income // 4 - 1_999_500, 0)
            # 41% of the pence over, rounded down to the penny.
            assert set(over * 41 // 100) == {0, 1, 2, 3}
            np.testing.assert_allclose(
                np.asarray(simulation.calculate("tax_credits_reduction", YEAR)),
                over * 41 // 100 / 100,
                atol=0.0001,
            )


def test_a_reported_state_pension_counts_to_the_penny():
    """The model splits the reported amount into the basic and the additional
    pension in 32 bits. £9,622.22 and £6,867.78 less the £300 are £16,190."""
    rng = np.random.default_rng(16_190)
    known = [962_222, 665_729, 1_063_413]
    pensions = np.concatenate([known, rng.integers(100_000, 1_150_000, 297)])
    pennies = np.where(np.arange(300) < 3, 0, rng.integers(-1, 2, 300))
    claimants = [
        {
            "age": 70,
            "state_pension_reported": pension / 100,
            "private_pension_income": (1_649_000 + penny - pension) / 100,
        }
        for pension, penny in zip(pensions, pennies)
    ]
    within = list(pennies <= 0)
    assert meets_criteria(claimants) == (within, within)
