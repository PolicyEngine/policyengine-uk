"""Income Tax loss stock, supplied-year provenance and public cache APIs.

The conservation test follows actual income deductions, including amounts
that fall within the personal allowance. It does not count a tax saving as
loss consumption or assume that Income Tax and Class 4 stocks are equal.
"""

from functools import lru_cache
from unittest.mock import patch

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from policyengine_core import periods
from policyengine_core.reforms import Reform

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.utils.supplied_inputs import (
    set_model_value,
    supplied_input_periods,
)


@lru_cache(maxsize=1)
def model_template():
    """Load source once; give every generated world independent model state."""
    return CountryTaxBenefitSystem()


@pytest.fixture(scope="module", autouse=True)
def clear_model_template_cache():
    yield
    model_template.cache_clear()


def household_of(people):
    return {
        "people": people,
        "benunits": {f"{name}_family": {"members": [name]} for name in people},
        "households": {f"{name}_home": {"members": [name]} for name in people},
    }


def simulation(person):
    # Match the repository's cloned_uk_tax_benefit_system fixture. The UK
    # wrapper constructs its system internally, rather than accepting Core's
    # tax_benefit_system constructor keyword.
    with patch(
        "policyengine_uk.simulation.CountryTaxBenefitSystem",
        side_effect=model_template().clone,
    ):
        return Simulation(situation=household_of({"person": person}))


def value(sim, name, year):
    return float(sim.calculate(name, year)[0])


def history():
    return {
        "age": {2024: 40},
        "taxable_social_security_income": {2024: 0},
        "employment_income": {2024: 0, 2025: 0, 2026: 0},
        "self_employment_income": {2024: 0, 2025: 2_000, 2026: 5_000},
        "trading_loss": {2024: 10_000},
        "trading_allowance_deduction": {2024: 0, 2025: 0, 2026: 0},
    }


@settings(max_examples=20, deadline=None, derandomize=True)
@given(
    st.lists(
        st.tuples(
            st.integers(0, 80_000),  # Profit before losses.
            st.integers(0, 120_000),  # Current loss in the eligible trade pool.
            st.integers(0, 180_000),  # Other income.
        ),
        min_size=2,
        max_size=5,
    ),
    st.one_of(st.none(), st.tuples(st.integers(0, 4), st.integers(0, 100_000))),
)
def test_deductions_and_remaining_stock_conserve_each_loss_segment(years, reset):
    calendar = list(range(2024, 2024 + len(years)))
    person = {
        "age": {2024: 40},
        "taxable_social_security_income": {2024: 0},
        "self_employment_income": dict(zip(calendar, [x[0] for x in years])),
        "trading_loss": dict(zip(calendar, [x[1] for x in years])),
        "employment_income": dict(zip(calendar, [x[2] for x in years])),
        "trading_allowance_deduction": dict.fromkeys(calendar, 0),
    }
    reset_index = None if reset is None else reset[0] % len(years)
    if reset is not None:
        person["loss_relief"] = {calendar[reset_index]: reset[1]}
    sim = simulation(person)
    # Request the latest stock first: cached calculation order must not
    # become an input or cause a recursive spiral through the allowance.
    value(sim, "loss_relief", calendar[-1] + 1)
    available = used = expected_opening = 0
    for index, (year, (profit, loss, pay)) in enumerate(zip(calendar, years)):
        if index == reset_index:
            available, used, expected_opening = reset[1], 0, reset[1]
        opening = value(sim, "loss_relief", year)
        assert opening == expected_opening
        absorbed = min(opening, profit)
        taxable = profit - absorbed
        income = pay + taxable
        # The s.24A cap restores s.83 relief; available income stays net of it.
        general = min(loss, max(50_000, (pay + profit) * 0.25), income)
        assert value(sim, "taxable_self_employment_income", year) == taxable
        assert value(sim, "trade_loss_relief_against_general_income", year) == general
        available += loss
        used += absorbed + general
        expected_opening = available - used
        # A supplied next-year balance overrides this segment's derived carry.
        next_opening = reset[1] if index + 1 == reset_index else expected_opening
        assert value(sim, "loss_relief", year + 1) == next_opening
        assert expected_opening >= 0


@pytest.mark.parametrize("order", [(2026, 2024, 2025), (2024, 2025, 2026)])
def test_opening_stock_is_independent_of_calculation_order(order):
    sim = simulation(history())
    expected = {2024: 0, 2025: 10_000, 2026: 8_000}
    for year in order:
        assert value(sim, "loss_relief", year) == expected[year]
    recorded = supplied_input_periods(sim.populations["person"], "loss_relief")
    assert recorded == []


def test_a_zero_reset_on_a_branch_does_not_change_the_parent():
    sim = simulation(history())
    assert value(sim, "loss_relief", 2026) == 8_000
    branch = sim.get_branch("external_loss_use")
    branch.set_input("loss_relief", 2025, np.array([0.0]))
    assert value(branch, "loss_relief", 2026) == 0
    assert value(sim, "loss_relief", 2026) == 8_000
    assert supplied_input_periods(sim.populations["person"], "loss_relief") == []


def test_replacing_a_clones_loss_does_not_change_the_original():
    sim = simulation(history())
    clone = sim.clone()
    clone.set_input("trading_loss", 2024, np.array([6_000.0]))
    assert value(sim, "loss_relief", 2026) == 8_000
    assert value(clone, "loss_relief", 2026) == 4_000


@pytest.mark.parametrize("variable", ["trading_loss", "loss_relief"])
def test_deleted_inputs_do_not_reappear_as_supplied_history(variable):
    person = history()
    if variable == "loss_relief":
        person.pop("trading_loss")
        person["loss_relief"] = {2024: 10_000}
    sim = simulation(person)
    sim.delete_arrays(variable, 2024)
    assert value(sim, "loss_relief", 2026) == 0
    assert supplied_input_periods(sim.populations["person"], variable) == []


def test_model_written_loss_is_not_a_new_supplied_loss():
    sim = simulation(history())
    set_model_value(sim, "trading_loss", periods.period(2025), np.array([9_000.0]))
    assert value(sim, "loss_relief", 2026) == 8_000
    assert value(sim, "trade_loss_relief_against_general_income", 2025) == 0


def test_neutralizing_the_loss_removes_automatic_carry_forward():
    class neutralize_loss(Reform):
        def apply(self):
            self.neutralize_variable("trading_loss")

    sim = simulation(history())
    assert value(sim, "loss_relief", 2026) == 8_000
    sim.apply_reform(neutralize_loss)
    assert value(sim, "loss_relief", 2026) == 0


def test_monthly_reads_preserve_the_annual_opening_stock():
    sim = simulation(history())
    # The 10,000 loss less 2,000 used in 2025 leaves 8,000 opening stock.
    assert value(sim, "loss_relief", 2026) == 8_000
    assert value(sim, "loss_relief", "2026-01") == 8_000
    assert value(sim, "loss_relief", "2026-12") == 8_000


def two_traders(first_opening, second_opening):
    people = {}
    for name, opening in (("ann", first_opening), ("bob", second_opening)):
        people[name] = history()
        if opening is not None:
            people[name]["loss_relief"] = {2025: opening}
    return household_of(people)


@pytest.mark.parametrize("opening", [7_000, 0])
def test_one_persons_opening_balance_cannot_erase_anothers_loss(opening):
    # Core stores an input for everyone at once, so Bob would read as zero
    # and lose the £10,000 the model carries forward for him.
    with pytest.raises(ValueError, match="for bob, who has an earlier trading loss"):
        Simulation(situation=two_traders(opening, None))


def test_opening_balances_given_for_everyone_are_kept():
    sim = Simulation(situation=two_traders(7_000, 10_000))
    np.testing.assert_array_equal(sim.calculate("loss_relief", 2025), [7_000, 10_000])
    # Each has £2,000 of 2025 profit to cover, then £5,000 in 2026.
    np.testing.assert_array_equal(sim.calculate("loss_relief", 2026), [5_000, 8_000])
    np.testing.assert_array_equal(
        sim.calculate("taxable_self_employment_income", 2026), [0, 0]
    )
    np.testing.assert_array_equal(sim.calculate("loss_relief", 2027), [0, 3_000])


@pytest.mark.parametrize("others_loss", [{}, {2024: 0}, {2025: 10_000}, {2026: 10_000}])
def test_an_opening_balance_may_omit_people_with_no_earlier_loss(others_loss):
    situation = two_traders(7_000, None)
    situation["people"]["bob"]["trading_loss"] = others_loss
    sim = Simulation(situation=situation)
    np.testing.assert_array_equal(sim.calculate("loss_relief", 2025), [7_000, 0])


def test_a_reset_does_not_evaluate_the_years_it_replaces():
    # 2010 has no Carer's Allowance age, so working that year out fails.
    sim = simulation(
        {
            "age": {2010: 30},
            "trading_loss": {2010: 5_000},
            "loss_relief": {2025: 0},
        }
    )
    assert value(sim, "loss_relief", 2026) == 0


@pytest.mark.parametrize("loss_year", [2010, 2014])
@pytest.mark.parametrize(
    "supplied, opening",
    [({}, 0), ({2015: 5_000}, 5_000), ({2025: 0}, 0), ({2026: 3_000}, 3_000)],
)
def test_a_loss_from_before_the_models_years_does_not_stop_later_ones(
    loss_year, supplied, opening
):
    # Income Tax reads benefits, and their formulas read years before a reset.
    person = {
        "age": {2010: 30},
        "trading_loss": {loss_year: 5_000},
        "employment_income": {2010: 0, 2026: 40_000},
    }
    if supplied:
        person["loss_relief"] = supplied
    sim = simulation(person)
    # The loss cannot be set against pay: 27,430 at 20%.
    assert value(sim, "income_tax", 2026) == 5_486
    assert value(sim, "loss_relief", 2026) == opening
    assert np.isfinite(value(sim, "household_net_income", 2026))


def test_a_zero_loss_does_not_start_a_history():
    sim = simulation({"age": {2010: 30}, "trading_loss": {2010: 0, 2025: 5_000}})
    assert value(sim, "loss_relief", 2026) == 5_000


def test_each_year_is_worked_out_once():
    def calculations(years):
        sim = simulation({"age": {2025: 40}, "trading_loss": {2025: 5_000}})
        count = 0
        calculate = sim.calculate

        def counted(*args, **kwargs):
            nonlocal count
            count += 1
            return calculate(*args, **kwargs)

        sim.calculate = counted
        assert value(sim, "loss_relief", 2025 + years) == 5_000
        return count

    # Replaying each year's history would make this about four times.
    assert calculations(40) < 2.5 * calculations(20)
