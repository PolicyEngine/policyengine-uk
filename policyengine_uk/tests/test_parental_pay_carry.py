"""Cash carried from a previous year when leave facts are incomplete."""

import pytest

from policyengine_uk.tests.test_statutory_parental_pay_calculated import (
    SMP,
    SPP,
    alone,
    father,
    mother,
    simulate_as_entered,
    values,
)


@pytest.mark.parametrize(
    "pay,suffix,weeks,cash,carried",
    [(SMP, "_later_weeks", 23, 5000, 5155.49), (SPP, "_paid_weeks", 1, 187.18, 193)],
)
def test_neighbours_earnings_do_not_erase_carried_pay(
    pay, suffix, weeks, cash, carried
):
    earnings = pay + "_average_weekly_earnings"
    employed = pay + "_continuous_employment"
    prior = {
        "age": 32,
        pay: {2025: cash},
        earnings: {2025: 500},
        employed: {2025: True},
        pay + suffix: weeks,
        pay + "_qualifying_year": 2026,
    }
    if pay == SMP:
        # Maternity pay is worked out once both numbers of weeks are entered.
        prior[SMP + "_earnings_related_weeks"] = 0
    people = [
        {**prior, employed: True},
        {**prior, earnings: 500},
        {**prior, earnings: 500, employed: True},
        {**prior, earnings: 128.99, employed: True},
        {**prior, earnings: 129, employed: True},
        {**prior, earnings: 500, employed: False},
        *[
            {**prior, earnings: 500, employed: True, pay + "_qualifying_year": year}
            for year in (0, -1, 2013)
        ],
    ]
    sim = simulate_as_entered(2026, alone(people))
    # Complete facts below the earnings limit establish nil entitlement.
    # The first two keep 2025 earnings or continuous employment for the same
    # birth (input_carry_over.yaml), so both have complete facts for 2026.
    expected = [
        weeks * 194.32,
        weeks * 194.32,
        weeks * 194.32,
        0,
        weeks * 116.10,
        carried,
        carried,
        carried,
        carried,
    ]
    assert values(sim, pay + "_received", 2026) == pytest.approx(expected, abs=0.01)
    for person, amount in zip(people, expected, strict=True):
        single = simulate_as_entered(2026, alone([person]))
        assert values(single, pay + "_received", 2026) == pytest.approx(
            [amount], abs=0.01
        )


@pytest.mark.parametrize("current", [False, True])
def test_before_calculation_only_current_cash_replaces_carried_pay(current):
    cash = {2013: 5000}
    if current:
        cash[2014] = 23 * 138.18
    parent = mother(
        500,
        first=0,
        later=23,
        statutory_maternity_pay=cash,
        statutory_maternity_pay_qualifying_year=2014,
    )
    sim = simulate_as_entered(2014, alone([parent]))
    # The carried pay rises by consumer prices: £5,000 x 1.0147.
    assert values(sim, SMP + "_received", 2014) == pytest.approx(
        [3178.14 if current else 5073.50], abs=0.01
    )


def test_carried_allowance_prevents_replacing_cash():
    parent = mother(
        500,
        first=0,
        later=23,
        statutory_maternity_pay={2025: 5000},
        statutory_maternity_pay_qualifying_year=2026,
        maternity_allowance_reported={2025: 7300.02},
    )
    sim = simulate_as_entered(2026, alone([parent]))
    assert values(sim, SMP + "_received", 2026) == pytest.approx([5155.49], abs=0.01)


@pytest.mark.parametrize("pay,parent,weeks", [(SMP, mother, 39), (SPP, father, 2)])
def test_unsupported_qualifying_year_is_missing(pay, parent, weeks):
    people = [
        parent(120, **{pay + "_qualifying_year": year}) for year in (-1, 2013, 2014)
    ]
    sim = simulate_as_entered(2026, alone(people))
    assert values(sim, pay + "_received", 2026) == pytest.approx(
        [0, 0, weeks * 108], abs=0.01
    )
