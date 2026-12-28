"""State Pension splits supplied for overlapping or equivalent periods."""

from itertools import product

import numpy as np
import pytest
from policyengine_core.holders.helpers import get_stored_input
from policyengine_core.periods import period as period_
from policyengine_core.simulations.simulation_builder import SimulationBuilder

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.tests.test_state_pension_components import BSP, situation
from policyengine_uk.utils import state_pension

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

SHARE = "state_pension_flat_share"
ADDON = "state_pension_addon_weekly_base"
FITTED = "state_pension_split_type"


def pensioner(when, weekly):
    person = situation(75, "BASIC", weekly, 2024)["people"]["person"]
    person.update({SHARE: {when: 0}, ADDON: {when: weekly}, FITTED: {2024: "BASIC"}})
    return person


def household(first, second):
    return {
        "people": {"first": first, "second": second},
        "benunits": {"unit": {"members": ["first", "second"]}},
        "households": {"home": {"members": ["first", "second"]}},
    }


@pytest.mark.parametrize("raise_basic_rate", [False, True])
def test_split_for_twelve_months_from_january(raise_basic_rate):
    # SSCBA 1992 s 44(3) separates basic and additional pension. With a zero
    # basic share, even a 10% rise on £169.50 (SI 2024/242 art 4(2)) adds
    # nothing. The additional pension alone pays £160 × 52 = £8,320.
    data = household(pensioner("month:2024-01:12", 160), {"age": {2024: 40}})
    reform = {BSP: {"2024-01-01.2024-12-31": 186.45}} if raise_basic_rate else None
    sim = Simulation(situation=data, reform=reform)
    np.testing.assert_array_equal(sim.calculate("state_pension", 2024), [8320, 0])
    np.testing.assert_array_equal(sim.calculate("basic_state_pension", 2024), [0, 0])
    np.testing.assert_array_equal(
        sim.calculate("additional_state_pension", 2024), [8320, 0]
    )


def test_overlapping_periods_keep_each_pensioners_own_amount():
    # SSCBA 1992 s 44(3). Both basic shares are zero, leaving the full
    # £160 and £150 per week as additional pension for 52 weeks.
    data = household(pensioner("month:2024-01:24", 160), pensioner("2024-01", 150))
    sim = Simulation(situation=data)
    np.testing.assert_array_equal(
        sim.calculate("additional_state_pension", 2024), [8320, 7800]
    )


def test_january_split_takes_precedence_over_twenty_four_months():
    # Core's set_input_dispatch_by_period keeps the January input for 2024.
    # The second person's £160 a week is all additional pension under
    # SSCBA 1992 s 44(3)(b), giving £160 × 52 = £8,320.
    data = household(pensioner("month:2024-01:24", 0), pensioner("2024-01", 160))
    sim = Simulation(situation=data)
    np.testing.assert_array_equal(
        sim.calculate("additional_state_pension", 2024), [0, 8320]
    )


@pytest.mark.parametrize(
    "first, second",
    [
        ("2024", "month:2024-01:12"),
        ("month:2024-01:12", "month:2024-01:12"),
        ("month:2024-01:12", "2024"),
    ],
)
def test_each_way_of_writing_one_year_keeps_both_splits(first, second):
    # Core reads month:2024-01:12 as 2024 and keeps both people's amounts.
    # That is £160 × 52 = £8,320 and £150 × 52 = £7,800 of additional pension.
    data = household(pensioner(first, 160), pensioner(second, 150))
    sim = Simulation(situation=data)
    np.testing.assert_array_equal(
        sim.calculate("additional_state_pension", 2024), [8320, 7800]
    )


@pytest.mark.parametrize(
    "axis, stored_amounts",
    [
        ({"period": "2024"}, [100, 0, 160, 0]),
        ({"period": "year:2024"}, [100, 0, 160, 0]),
        ({"period": "month:2024-01:12"}, [100, 0, 160, 0]),
        # Core reads no index as the first person.
        ({"period": "2024", "index": None}, [100, 0, 160, 0]),
        ({"period": "2024", "index": 1}, [0, 100, 0, 160]),
    ],
)
def test_an_axis_on_a_split_marks_the_person_it_varies(axis, stored_amounts):
    # Two cells of two people. Only the varied person has an amount in each.
    data = {
        "people": {"first": {}, "second": {}},
        "axes": [[dict(name=ADDON, min=100, max=160, count=2, **axis)]],
    }
    builder = SimulationBuilder()
    sim = builder.build_from_dict(system, data)
    state_pension.record_split_omissions(sim.persons, data, builder)
    stored = get_stored_input(sim.get_holder(ADDON), period_("2024"), "default")
    np.testing.assert_array_equal(stored, stored_amounts)
    np.testing.assert_array_equal(
        state_pension.split_amount_rows(sim.persons, ADDON, period_("2024"), stored),
        np.array(stored_amounts) > 0,
    )


def test_supplied_rows_match_core_for_every_period_order():
    # All 5² + 5³ orders, including repeated spellings. A distinct nonzero
    # amount identifies each person's row.
    periods = (
        "2024",
        "2024-01",
        "month:2024-01:12",
        "month:2024-01:24",
        "month:2024-07:12",
    )
    for count in (2, 3):
        amounts = np.arange(1, count + 1)
        for order in product(periods, repeat=count):
            data = {
                "people": {
                    f"p{i}": {ADDON: {when: i}} for i, when in enumerate(order, start=1)
                }
            }
            builder = SimulationBuilder()
            sim = builder.build_from_entities(system, data)
            state_pension.record_split_omissions(sim.persons, data, builder)
            holder = sim.get_holder(ADDON)
            years = holder.get_known_periods()
            assert years
            for when in years:
                stored = get_stored_input(holder, when, "default")
                rows = state_pension.split_amount_rows(sim.persons, ADDON, when, stored)
                np.testing.assert_array_equal(
                    rows, stored == amounts, err_msg=f"{order} at {when}"
                )
