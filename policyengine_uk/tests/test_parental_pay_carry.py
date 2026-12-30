"""Earlier parental pay stops in households and can carry in data."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_parental_pay_periods import Leave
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
    "pay,suffix,weeks,cash",
    [(SMP, "_later_weeks", 23, 5000), (SPP, "_paid_weeks", 1, 187.18)],
)
def test_only_complete_current_facts_pay_after_household_cash_expires(
    pay, suffix, weeks, cash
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
    # Employment and earnings can carry over from 2025 for the same leave
    # (input_carry_over.yaml), so the first two have complete facts too. A
    # missing qualifying year pays nothing, and neither do earnings below the
    # limit. At £129, 90% is £116.10. At £500 the £194.32 weekly maximum applies.
    expected = [weeks * 194.32] * 3 + [0, weeks * 116.10, 0, 0, 0, 0]
    assert values(sim, pay + "_received", 2026) == pytest.approx(expected, abs=0.01)
    for person, amount in zip(people, expected, strict=True):
        single = simulate_as_entered(2026, alone([person]))
        assert values(single, pay + "_received", 2026) == pytest.approx(
            [amount], abs=0.01
        )


@pytest.mark.parametrize("current", [False, True])
def test_before_calculation_only_current_cash_is_paid(current):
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
    # Before 2015 only entered cash counts, here 23 x £138.18 or nothing.
    assert values(sim, SMP + "_received", 2014) == pytest.approx(
        [3178.14 if current else 0], abs=0.01
    )


def test_last_years_allowance_does_not_block_this_years_pay():
    parent = mother(
        500,
        first=0,
        later=23,
        statutory_maternity_pay={2025: 5000},
        statutory_maternity_pay_qualifying_year=2026,
        maternity_allowance_reported={2025: 7300.02},
    )
    sim = simulate_as_entered(2026, alone([parent]))
    # Only the 23 later weeks at the 2026 flat rate are due.
    assert values(sim, SMP + "_received", 2026) == pytest.approx(
        [23 * 194.32], abs=0.01
    )


@pytest.mark.parametrize("pay,parent,weeks", [(SMP, mother, 39), (SPP, father, 2)])
def test_unsupported_qualifying_year_is_missing(pay, parent, weeks):
    people = [
        parent(120, **{pay + "_qualifying_year": year}) for year in (-1, 2013, 2014)
    ]
    sim = simulate_as_entered(2026, alone(people))
    assert values(sim, pay + "_received", 2026) == pytest.approx(
        [0, 0, weeks * 108], abs=0.01
    )


class ReportedLeave(Leave):
    """Two employees with cash in 2025 and leave details in 2026."""

    def __init__(self, pay, cash, earnings, allowance=None):
        super().__init__()
        self.pay = pay
        self.cash = cash
        self.earnings = earnings
        self.allowance = allowance

    def load_dataset(self):
        data = {
            name: rows
            for name, rows in super().load_dataset().items()
            if not name.startswith(SMP)
        }
        pay = self.pay
        data[pay] = {"2025": np.array(self.cash)}
        if self.allowance is not None:
            data["maternity_allowance_reported"] = {"2025": np.array(self.allowance)}
        data[pay + "_average_weekly_earnings"] = {"2026": np.array(self.earnings)}
        data[pay + "_continuous_employment"] = {"2026": np.array([True, True])}
        data[pay + "_qualifying_year"] = {"2026": np.array([2026, 2026])}
        if pay == SMP:
            data[pay + "_earnings_related_weeks"] = {"2026": np.array([0, 0])}
            data[pay + "_later_weeks"] = {"2026": np.array([23, 23])}
        else:
            data[pay + "_paid_weeks"] = {"2026": np.array([1, 1])}
        return data


@pytest.mark.parametrize(
    "pay,cash,carried,weeks", [(SMP, 5000, 5155.49, 23), (SPP, 187.18, 193, 1)]
)
def test_in_data_neighbours_earnings_do_not_erase_carried_pay(
    pay, cash, carried, weeks
):
    data = ReportedLeave(pay, [cash, cash], [0, 500], [0, 0])
    sim = Simulation(dataset=data)
    # CPI grows the first employee's cash. Only the second has complete facts.
    assert values(sim, pay + "_received", 2026) == pytest.approx(
        [carried, weeks * 194.32], abs=0.01
    )


def test_in_data_carried_allowance_blocks_calculation_and_preserves_cash():
    data = ReportedLeave(SMP, [5000, 0], [500, 500])
    sim = Simulation(dataset=data)
    # Enter the receipt after the build so Core uses the same CPI index
    # ratio as for the earlier household entry, without a projected column.
    sim.set_input("maternity_allowance_reported", 2025, [7300.02, 7300.02])
    assert values(sim, "maternity_allowance", 2026) == pytest.approx(
        [7527.03, 7527.03], abs=0.01
    )
    assert values(sim, SMP + "_received", 2026) == pytest.approx([5155.49, 0], abs=0.01)


def test_projected_allowance_column_also_prevents_calculated_pay():
    data = ReportedLeave(SMP, [5000, 0], [500, 500], [7300.02, 7300.02])
    sim = Simulation(dataset=data)
    # Dataset columns use the 2026 year-on-year CPI projection of 3.11%.
    assert values(sim, "maternity_allowance", 2026) == pytest.approx(
        [7300.02 * 1.0311] * 2, abs=0.01
    )
    assert values(sim, SMP + "_received", 2026) == pytest.approx([5155.49, 0], abs=0.01)
