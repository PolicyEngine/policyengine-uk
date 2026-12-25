"""Income Tax loss stock, supplied-year provenance and public cache APIs.

The conservation test follows actual income deductions, including amounts
that fall within the personal allowance. It does not count a tax saving as
loss consumption or assume that Income Tax and Class 4 stocks are equal.
"""

from fractions import Fraction
from functools import lru_cache
from unittest.mock import patch

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from policyengine_core import periods
from policyengine_core.errors import ParameterNotFoundError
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


def axis(name, person, year, low, high, count=2):
    return {
        "name": name,
        "index": person,
        "period": str(year),
        "min": low,
        "max": high,
        "count": count,
    }


@pytest.mark.parametrize(
    "ann, bob, axes",
    [
        # Ann's opening balance comes from an axis, and Bob's loss from his inputs.
        (None, {}, [[axis("loss_relief", 0, 2025, 0, 7_000)]]),
        # The reverse, and with the loss falling as the axis rises.
        (7_000, {2024: 0}, [[axis("trading_loss", 1, 2024, 5_000, 10_000)]]),
        (7_000, {2024: 0}, [[axis("trading_loss", 1, 2024, 5_000, 0)]]),
        # Both from axes: beside each other, and across each other.
        (
            None,
            {2024: 0},
            [
                [
                    axis("loss_relief", 0, 2025, 0, 7_000),
                    axis("trading_loss", 1, 2024, 0, 9_000),
                ]
            ],
        ),
        (
            None,
            {2024: 0},
            [
                [axis("employment_income", 0, 2024, 0, 9_000)],
                [axis("loss_relief", 0, 2025, 0, 7_000)],
                [axis("trading_loss", 1, 2024, 5_000, 0, count=1)],
            ],
        ),
    ],
)
def test_an_axis_cannot_erase_another_persons_loss(ann, bob, axes):
    situation = two_traders(ann, None)
    situation["people"]["ann"].pop("trading_loss")
    if bob:
        situation["people"]["bob"]["trading_loss"] = bob
    situation["axes"] = axes
    with pytest.raises(ValueError, match="for bob, who has an earlier trading loss"):
        Simulation(situation=situation)


def shared_home(people):
    names = list(people)
    situation = household_of(people)
    situation["households"] = {"home": {"members": names}}
    return situation


AGES = axis("age", 0, 2026, 30, 31)


@pytest.mark.parametrize("beside", [[], [[AGES]]], ids=["alone", "crossed"])
@pytest.mark.parametrize("index", [-1, -2, 2, 3, "1", 0.5])
@pytest.mark.parametrize("name", ["loss_relief", "trading_loss"])
def test_an_axis_index_must_be_a_persons_place(name, index, beside):
    # The engine would set one copy of a person only, or nobody.
    situation = two_traders(7_000, 10_000)
    situation["axes"] = [[axis(name, index, 2025, 5_000, 5_000, count=1)]] + beside
    with pytest.raises(ValueError, match="from 0 to 1"):
        Simulation(situation=situation)


@pytest.mark.parametrize("beside", [[], [[AGES]]], ids=["alone", "crossed"])
@pytest.mark.parametrize("name", ["loss_relief", "trading_loss"])
def test_a_loss_axis_beside_a_households_is_refused(name, beside):
    # The engine would step by household, and set both people's amounts.
    situation = shared_home(two_traders(7_000, 10_000)["people"])
    situation["axes"] = [
        [axis("rent", 0, 2026, 0, 0, count=1), axis(name, 0, 2025, 5_000, 5_000, 1)]
    ] + beside
    with pytest.raises(ValueError, match="which belongs to a household"):
        Simulation(situation=situation)


@pytest.mark.parametrize("homes", [{}, {"home": {"members": ["ann"]}}, None])
def test_a_loss_axis_beside_a_households_counts_the_homes(homes):
    # Nobody has to be listed in a home. With none listed the engine makes one
    # for everybody; with Ann's listed it makes another for Bob.
    situation = two_traders(7_000, 10_000)
    situation["households"] = homes
    if homes is None:
        del situation["households"]
    situation["axes"] = [
        [
            axis("rent", 0, 2025, 0, 100),
            axis("loss_relief", 1, 2025, 10_000, 11_000),
        ]
    ]
    if homes:
        sim = Simulation(situation=situation)
        np.testing.assert_array_equal(
            sim.calculate("loss_relief", 2025), [7_000, 10_000, 7_000, 11_000]
        )
    else:
        with pytest.raises(ValueError, match="not as many of those as people"):
            Simulation(situation=situation)


@pytest.mark.parametrize("first", ["rent", "age"])
def test_one_person_without_a_name_may_have_a_loss_axis(first):
    situation = {
        "person": {"trading_loss": {2024: 9_000}},
        "household": {"members": ["person"]},
        "axes": [
            [
                axis(first, 0, 2025, 30, 31),
                axis("loss_relief", 0, 2025, 1_000, 2_000),
            ]
        ],
    }
    sim = Simulation(situation=situation)
    np.testing.assert_array_equal(sim.calculate("loss_relief", 2025), [1_000, 2_000])


@pytest.mark.parametrize("home", [household_of, shared_home])
@pytest.mark.parametrize(
    "axes",
    [
        # One point, crossed with a second axis on either side.
        [[axis("loss_relief", 1, 2026, 10_000, 99_000, count=1)], [AGES]],
        [[AGES], [axis("loss_relief", 1, 2026, 10_000, 99_000, count=1)]],
        # The same variable for both people, beside and across each other.
        [
            [
                axis("loss_relief", 0, 2026, 7_000, 1_000),
                axis("loss_relief", 1, 2026, 10_000, 11_000),
            ]
        ],
        [
            [axis("loss_relief", 0, 2026, 7_000, 1_000)],
            [axis("loss_relief", 1, 2026, 10_000, 14_000, count=3)],
        ],
        # The two variables, with a third person's variable first.
        [
            [
                AGES,
                axis("trading_loss", 1, 2025, 0, 9_000),
                axis("loss_relief", 1, 2026, 0, 8_000),
            ]
        ],
        # Across an axis over the household.
        [
            [axis("rent", 0, 2026, 0, 100)],
            [axis("loss_relief", 1, 2026, 10_000, 11_000)],
        ],
        # Another spelling of the year, and none of the inputs' own amounts.
        [[axis("loss_relief", 1, "year:2026", 10_000, 11_000)]],
    ],
    ids=[
        "one point first",
        "one point last",
        "beside",
        "across",
        "both variables",
        "household across",
        "spelling",
    ],
)
def test_each_point_of_an_axis_is_a_simulation_without_axes(home, axes):
    def people():
        return {
            "ann": {"age": {2026: 30}, "loss_relief": {2026: 7_000}},
            "bob": {"trading_loss": {2025: 10_000}, "loss_relief": {2026: 10_000}},
        }

    outputs = [("trading_loss", 2025), ("loss_relief", 2026), ("loss_relief", 2027)]
    situation = home(people())
    situation["axes"] = axes
    together = Simulation(situation=situation)
    counts = [group[0]["count"] for group in axes]
    # The engine lays the points out as numpy's meshgrid does.
    meshes = np.meshgrid(*[np.arange(count) for count in counts])
    for cell in range(int(np.prod(counts))):
        alone = home(people())
        for group, mesh in zip(axes, meshes):
            point = mesh.ravel()[cell]
            for each in group:
                steps = max(group[0]["count"] - 1, 1)
                amount = each["min"] + point * (each["max"] - each["min"]) / steps
                table = "households" if each["name"] == "rent" else "people"
                member = list(alone[table].values())[each["index"]]
                member.setdefault(each["name"], {})[int(each["period"][-4:])] = amount
        single = Simulation(situation=alone)
        for name, year in outputs:
            np.testing.assert_array_equal(
                np.asarray(together.calculate(name, year))[2 * cell : 2 * cell + 2],
                single.calculate(name, year),
            )


def test_an_axis_without_a_period_sets_the_default_years_balance():
    situation = two_traders(None, None)
    situation["people"]["bob"]["trading_loss"] = {2015: 10_000}
    without_period = axis("loss_relief", 0, 2025, 0, 7_000)
    del without_period["period"]
    situation["axes"] = [[without_period]]
    with pytest.raises(ValueError, match="for bob, who has an earlier trading loss"):
        Simulation(situation=situation)


def test_an_axis_may_leave_out_people_with_nothing_to_lose():
    situation = two_traders(None, None)
    # The axis replaces Bob's £10,000 loss with none.
    situation["axes"] = [
        [
            axis("loss_relief", 0, 2025, 0, 7_000),
            axis("trading_loss", 1, 2024, 0, 0),
        ]
    ]
    sim = Simulation(situation=situation)
    np.testing.assert_array_equal(sim.calculate("loss_relief", 2025), [0, 0, 7_000, 0])
    # A one-point axis stands at its minimum, whatever its maximum.
    situation["axes"][0] = [
        axis("loss_relief", 0, 2025, 7_000, 9_000, count=1),
        axis("trading_loss", 1, 2024, 0, 10_000, count=1),
    ]
    sim = Simulation(situation=situation)
    np.testing.assert_array_equal(sim.calculate("loss_relief", 2025), [7_000, 0])


def test_an_axis_can_give_the_missing_opening_balance():
    situation = two_traders(7_000, None)
    situation["axes"] = [[axis("loss_relief", 1, 2025, 0, 10_000)]]
    sim = Simulation(situation=situation)
    np.testing.assert_array_equal(
        sim.calculate("loss_relief", 2026), [5_000, 0, 5_000, 8_000]
    )


def test_opening_balances_and_losses_may_be_text():
    situation = two_traders("7000", None)
    situation["people"]["bob"]["trading_loss"] = {2024: "0"}
    sim = Simulation(situation=situation)
    np.testing.assert_array_equal(sim.calculate("loss_relief", 2025), [7_000, 0])
    situation["people"]["bob"]["trading_loss"] = {2024: "10000"}
    with pytest.raises(ValueError, match="for bob, who has an earlier trading loss"):
        Simulation(situation=situation)


@pytest.mark.parametrize("name", ["loss_relief", "trading_loss"])
def test_two_spellings_of_a_year_cannot_erase_an_amount(name):
    situation = two_traders(None, None)
    situation["people"]["ann"][name] = {2024: 7_000}
    situation["people"]["bob"][name] = {"year:2024": 3_000}
    with pytest.raises(ValueError, match="Write 2024 for everyone"):
        Simulation(situation=situation)


@pytest.mark.parametrize("when", ["2025-01", "2025-01-01", "year:2025:2", "2025-04"])
@pytest.mark.parametrize("name", ["loss_relief", "trading_loss"])
def test_a_period_other_than_one_year_is_refused(name, when):
    # The engine would store January for the whole year, for everyone.
    situation = two_traders(None, None)
    situation["people"]["ann"][name] = {when: 7_000}
    with pytest.raises(ValueError, match="for ann is given for .* one whole year"):
        Simulation(situation=situation)
    situation = two_traders(None, None)
    situation["axes"] = [[axis(name, 0, when, 0, 7_000)]]
    with pytest.raises(ValueError, match="for ann is given for .* one whole year"):
        Simulation(situation=situation)


def test_a_later_balance_may_omit_someone_whose_own_balance_was_zero():
    # Bob's zero for 2025 already replaces his loss, so nothing is lost in 2026.
    situation = two_traders(7_000, 0)
    situation["people"]["ann"]["loss_relief"][2026] = 1_000
    sim = Simulation(situation=situation)
    np.testing.assert_array_equal(sim.calculate("loss_relief", 2026), [1_000, 0])
    situation["people"]["bob"]["loss_relief"] = {2025: 500}
    with pytest.raises(ValueError, match="for bob, who has an earlier trading loss"):
        Simulation(situation=situation)


@pytest.mark.parametrize("others_loss", [0, 5_000])
def test_a_loss_the_model_cannot_work_out_does_not_restore_a_used_one(others_loss):
    situation = household_of(
        {
            "ann": {
                "age": {2014: 40},
                "loss_relief": {2014: 7_000},
                "self_employment_income": {2014: 3_000, 2015: 8_000},
                "trading_allowance_deduction": {2014: 0, 2015: 0},
            },
            "bob": {
                "age": {2014: 40},
                "loss_relief": {2014: 0},
                "trading_loss": {2014: others_loss},
            },
        }
    )
    sim = Simulation(situation=situation)
    # Ann's 3,000 profit used 3,000 of her 7,000, whatever Bob lost.
    assert value(sim, "taxable_self_employment_income", 2014) == 0
    assert value(sim, "loss_relief", 2015) == 4_000
    assert value(sim, "taxable_self_employment_income", 2015) == 4_000


def test_unknown_deductions_never_leave_a_loss_to_be_used_twice():
    # The model has no parameters for a deduction from 2005 profits.
    person = {
        "age": {2005: 30},
        "loss_relief": {2005: 7_000},
        "self_employment_income": {2005: 3_000, 2006: 0},
    }
    with pytest.warns(UserWarning, match="before any deductions"):
        assert value(simulation(person), "loss_relief", 2006) == 4_000


def test_a_missing_parameter_in_a_complete_year_is_an_error():
    sim = simulation({"age": {2016: 40}, "loss_relief": {2016: 7_000}})
    formula = sim.tax_benefit_system.get_variable("loss_relief").get_formula(2017)

    def missing(*args):
        raise ParameterNotFoundError("a deduction", "2016-01-01")

    with patch.dict(formula.__globals__, trading_profits_before_losses=missing):
        with pytest.raises(ParameterNotFoundError):
            value(sim, "loss_relief", 2017)


@pytest.mark.parametrize("years", [40, 160])
def test_the_history_is_searched_once(years):
    """A loss in every year costs a fixed number of reads for each year."""
    calendar = range(2025, 2025 + years)
    sim = simulation(
        {
            "age": {2025: 40},
            "trading_loss": dict.fromkeys(calendar, 5_000),
            "trade_loss_relief_against_general_income": dict.fromkeys(calendar, 0),
            "trading_allowance_deduction": dict.fromkeys(calendar, 0),
            "miscellaneous_income_trading_allowance_deduction": dict.fromkeys(
                calendar, 0
            ),
        }
    )
    end = 2025 + years
    formula = sim.tax_benefit_system.get_variable("loss_relief").get_formula(end)
    calls = {"supplied_input": 0, "supplied_input_periods": 0}

    def counted(name):
        original = formula.__globals__[name]

        def call(*args):
            calls[name] += 1
            return original(*args)

        return call

    with patch.dict(formula.__globals__, {name: counted(name) for name in calls}):
        assert value(sim, "loss_relief", end) == 5_000 * years
        # Each year reads its own loss, and the search for the start reads one.
        assert calls["supplied_input"] == years + 1
        # The request and the first year each look for a balance and a loss.
        assert calls["supplied_input_periods"] <= 4
        before = dict(calls)
        assert value(sim, "loss_relief", end - 1) == 5_000 * (years - 1)
        assert calls == before


LEDGER_YEARS = range(2010, 2041)


def ledger(entries):
    """One person's opening balances, taxable profits and general reliefs.

    Written by hand from ITA 2007 ss. 24A, 64, 83 and 84, in exact fractions.
    The model leaves out a loss made before 2015.
    """
    stock, rows = Fraction(0), {}
    for year in LEDGER_YEARS:
        entry = entries.get(year, {})
        stock = Fraction(entry.get("opening", stock))
        opening = stock
        allowance = Fraction(entry.get("allowance", 0))
        receipts = Fraction(entry.get("profit", 0))
        pay = Fraction(entry.get("pay", 0))
        profit = max(Fraction(0), receipts - allowance)
        absorbed = min(stock, profit)
        stock -= absorbed
        loss = 0 if allowance else Fraction(entry.get("loss", 0))
        if year < 2015:
            loss = Fraction(0)
        cap = max(Fraction(50_000), (pay + profit) / 4)
        relief = min(loss, cap, pay + profit - absorbed)
        stock += loss - relief
        rows[year] = opening, profit - absorbed, relief
    return rows


ENTRY = st.fixed_dictionaries(
    {},
    optional={
        "profit": st.integers(0, 20_000).map(lambda n: 4 * n),
        "loss": st.integers(1, 40_000).map(lambda n: 4 * n),
        "pay": st.integers(0, 75_000).map(lambda n: 4 * n),
        "allowance": st.just(1_000),
    },
)
BALANCE = st.integers(0, 20_000).map(lambda n: 4 * n)
HISTORIES = st.lists(
    st.dictionaries(st.sampled_from(LEDGER_YEARS), ENTRY, min_size=1, max_size=5),
    min_size=1,
    max_size=3,
)


def described(entries):
    """A person's entries as inputs. Years without a loss or an opening
    balance are left out; other amounts are given as zero."""

    def given(name):
        return {year: entry[name] for year, entry in entries.items() if name in entry}

    def every_year(name):
        return {year: entries.get(year, {}).get(name, 0) for year in LEDGER_YEARS}

    return {
        "age": {2010: 25},
        "taxable_social_security_income": {2010: 0},
        "self_employment_income": every_year("profit"),
        "employment_income": every_year("pay"),
        "trading_allowance_deduction": every_year("allowance"),
        "trading_loss": given("loss"),
        "loss_relief": given("opening"),
    }


@settings(max_examples=60, deadline=None, derandomize=True)
@given(
    histories=HISTORIES,
    # Balances for everyone in a year, and perhaps one for a single person.
    balances=st.dictionaries(
        st.sampled_from(LEDGER_YEARS), st.tuples(BALANCE, BALANCE, BALANCE), max_size=2
    ),
    lone_balance=st.none()
    | st.tuples(st.integers(0, 2), st.sampled_from(LEDGER_YEARS), BALANCE),
    use_axis=st.sampled_from([True, True, False]),
    axis_on=st.tuples(
        st.sampled_from(["loss", "opening"]),
        st.integers(0, 2),
        st.sampled_from(LEDGER_YEARS),
        st.integers(1, 10_000),
    ),
    first_request=st.sampled_from(LEDGER_YEARS),
)
def test_people_in_one_simulation_keep_their_own_ledgers(
    histories, balances, lone_balance, use_axis, axis_on, first_request
):
    openings = [
        (n, year, amounts[n])
        for year, amounts in balances.items()
        for n in range(len(histories))
    ]
    if lone_balance is not None:
        n, year, amount = lone_balance
        openings.append((n % len(histories), year, amount))
    histories = [
        {year: dict(entry) for year, entry in entries.items()} for entries in histories
    ]
    for n, year, amount in openings:
        histories[n].setdefault(year, {})["opening"] = amount
    names = [f"person{n}" for n in range(len(histories))]
    situation = household_of(
        {name: described(entries) for name, entries in zip(names, histories)}
    )
    cells = [histories]
    if use_axis:
        name, index, year, step = axis_on
        index %= len(histories)
        variable = {"loss": "trading_loss", "opening": "loss_relief"}[name]
        situation["axes"] = [[axis(variable, index, year, 0, 8 * step, count=3)]]
        cells = [
            [
                {**entries, year: {**entries.get(year, {}), name: amount}}
                if n == index
                else entries
                for n, entries in enumerate(histories)
            ]
            for amount in (0, 4 * step, 8 * step)
        ]
    balance_years = {
        year
        for cell in cells
        for entries in cell
        for year, entry in entries.items()
        if "opening" in entry
    }
    try:
        with patch(
            "policyengine_uk.simulation.CountryTaxBenefitSystem",
            side_effect=model_template().clone,
        ):
            sim = Simulation(situation=situation)
    except ValueError as error:
        # Only where someone left out has an earlier loss or balance.
        assert "who has an earlier trading loss" in str(error)
        assert any(
            "opening" not in entries.get(year, {})
            and any(
                when < year and (entry.get("loss") or entry.get("opening"))
                for when, entry in entries.items()
            )
            for cell in cells
            for entries in cell
            for year in balance_years
        )
        return
    sim.calculate("loss_relief", first_request)
    expected = [ledger(entries) for cell in cells for entries in cell]
    for year in reversed(LEDGER_YEARS):
        # Profits and relief of a year with nothing in it are nil.
        busy = any(year in entries for cell in cells for entries in cell)
        variables = ["loss_relief"]
        if busy and year >= 2015:
            variables += [
                "taxable_self_employment_income",
                "trade_loss_relief_against_general_income",
            ]
        for column, variable in enumerate(variables):
            assert sim.calculate(variable, year).tolist() == [
                float(rows[year][column]) for rows in expected
            ], (variable, year)
