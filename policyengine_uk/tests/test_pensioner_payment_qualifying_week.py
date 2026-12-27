"""Facts that the yearly entries can't show: a relevant benefit that wasn't paid
for the qualifying week, and a person who can't get a Winter Fuel Payment.

SI 2000/729 regs 2 and 3, as modified by SI 2022/813 and SI 2023/549. The
yearly entries give the amounts for a benefit paid all year. The individual
awards in ``winter_fuel_payment`` give the amounts in the other cases.
"""

import pytest

from policyengine_uk.tests.test_pensioner_cost_of_living_payment import (
    PAID_YEARS,
    PAYMENT,
    not_on_credit,
    on_credit,
    simulate,
)


def household_payments(homes, year):
    simulation = simulate(homes, year)
    paid = simulation.calculate(PAYMENT, year, map_to="household")
    support = simulation.calculate("cost_of_living_support_payment", year)
    means = simulation.calculate(
        "cost_of_living_means_tested_payment", year, map_to="household"
    )
    assert list(support - means) == pytest.approx(list(paid))
    return list(paid)


@pytest.mark.parametrize("year", PAID_YEARS)
def test_pension_credit_all_year_and_not_in_the_qualifying_week(year):
    # Unrelated people: some on Pension Credit in the year, the others sharing.
    counts = [(n, s) for n in range(1, 8) for s in (0, 1, 2) if n + s > 1]
    credit, sharer = on_credit(70), not_on_credit(70)
    homes = [[[credit]] * n + [[sharer]] * s for n, s in counts]
    # On Pension Credit in the qualifying week: £300 each, £150 for a sharer.
    assert household_payments(homes, year) == [300 * n + 150 * s for n, s in counts]
    # Not in that week: everybody shares, £100 of Winter Fuel Payment each.
    shared = [
        [[{**credit, "winter_fuel_payment": 100}]] * n
        + [[{**sharer, "winter_fuel_payment": 100}]] * s
        for n, s in counts
    ]
    assert household_payments(shared, year) == [150 * (n + s) for n, s in counts]


@pytest.mark.parametrize("year", PAID_YEARS)
def test_pension_credit_in_the_qualifying_week_for_some(year):
    # Reg 2(1): £200 with Pension Credit in the week, £100 for those who share.
    counts = [(k, n) for n in range(2, 8) for k in range(1, n)]
    homes = [
        [[{**on_credit(70), "winter_fuel_payment": 200}]] * k
        + [[{**on_credit(70), "winter_fuel_payment": 100}]] * (n - k)
        for k, n in counts
    ]
    assert household_payments(homes, year) == [
        300 * k + 150 * (n - k) for k, n in counts
    ]


@pytest.mark.parametrize("year", PAID_YEARS)
def test_a_sharer_in_hospital_for_more_than_a_year(year):
    # Reg 3(1)(a)(ii): no payment to the second person, £200 + £300 to the first.
    first, second = on_credit(70), not_on_credit(70)
    homes = [
        [[first], [second]],
        [
            [{**first, "winter_fuel_payment": 200}],
            [{**second, "winter_fuel_payment": 0}],
        ],
    ]
    assert household_payments(homes, year) == [450, 300]
    eligible = "winter_fuel_payment_eligible"
    home = [[{**first, eligible: True}], [{**second, eligible: False}]]
    assert household_payments([home], year) == [300]


@pytest.mark.parametrize("year", PAID_YEARS)
def test_three_recipients_with_one_award_left_out(year):
    # One full award and two shared ones: £300 + 2 x £150 = £600.
    full, shared = {"age": 70, "winter_fuel_payment": 200}, {"age": 71}
    entered = {**shared, "winter_fuel_payment": 100}
    homes = [[[full], [entered], [shared]], [[full], [entered], [entered]]]
    assert household_payments(homes, year) == [450, 600]
