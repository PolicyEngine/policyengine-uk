"""Regression cases for State Pension split applicability and cache storage."""

from importlib.metadata import version

import numpy as np
import pytest
from policyengine_core.experimental.memory_config import MemoryConfig
from policyengine_core.periods import period
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import Person, Scenario, Variable, YEAR
from policyengine_uk.tests.test_state_pension_components import situation
from policyengine_uk.utils.supplied_inputs import stored_as_input, supplied_input

YEAR_2024 = 2024
BASIC = "basic_state_pension"
ADDON = "additional_state_pension"
SHARE_INPUT = "state_pension_flat_share"
ADDON_INPUT = "state_pension_addon_weekly_base"
CACHE_CONTRACT = "State Pension split cache-reset contract.*reset_calculations"


def basic_situation(*, pair=True):
    data = situation(70, "BASIC", 100, YEAR_2024)
    if pair:
        data["people"]["person"].update(
            {SHARE_INPUT: {YEAR_2024: 0}, ADDON_INPUT: {YEAR_2024: 100}}
        )
    return data


def cache_basic(sim, when=YEAR_2024):
    sim.get_holder(BASIC).put_in_cache(
        np.array([5200], dtype=np.float32), period(when), sim.branch_name
    )


def disk_simulation(*, pair=True, variables_to_drop=None):
    def configure(sim):
        sim.memory_config = MemoryConfig(0, variables_to_drop=variables_to_drop)

    return Simulation(
        situation=basic_situation(pair=pair),
        scenario=Scenario(applied_before_data_load=True, simulation_modifier=configure),
    )


@pytest.mark.parametrize("target", ["simulation", "clone", "branch"])
def test_raw_component_write_cannot_mix_cached_siblings(target):
    sim = Simulation(situation=basic_situation())
    assert sim.calculate(ADDON, YEAR_2024).tolist() == [5200]
    if target == "clone":
        sim = sim.clone()
    elif target == "branch":
        sim = sim.get_branch("pension_probe")
    cache_basic(sim)
    with pytest.raises(RuntimeError, match=CACHE_CONTRACT):
        sim.calculate("state_pension", YEAR_2024)


def test_deleting_a_supplied_component_refreshes_cached_siblings():
    sim = Simulation(situation=basic_situation())
    sim.set_input(BASIC, YEAR_2024, [5200])
    assert sim.calculate(ADDON, YEAR_2024).tolist() == [0]
    sim.delete_arrays(BASIC, YEAR_2024)
    assert sim.calculate(BASIC, YEAR_2024).tolist() == [0]
    assert sim.calculate("state_pension", YEAR_2024).tolist() == [5200]


class BranchComponentProbe(Reform):
    def apply(self):
        class branch_component_probe(Variable):
            label = "Gross pension after a branch component write"
            value_type = float
            entity = Person
            definition_period = YEAR

            def formula(person, period, parameters):
                person(ADDON, period)
                branch = person.simulation.get_branch("pension_probe")
                branch.set_input(BASIC, period, [5200])
                return branch.calculate("state_pension", period)

        self.add_variable(branch_component_probe)


def test_branch_write_during_parent_formula_cannot_mix_cached_siblings():
    sim = Simulation(situation=basic_situation(), reform=BranchComponentProbe)
    with pytest.raises(RuntimeError, match=CACHE_CONTRACT):
        sim.calculate("branch_component_probe", YEAR_2024)


class DeleteComponentProbe(Reform):
    def apply(self):
        class delete_component_probe(Variable):
            label = "Gross pension after a component deletion"
            value_type = float
            entity = Person
            definition_period = YEAR

            def formula(person, period, parameters):
                person("state_pension", period)
                person.simulation.delete_arrays(BASIC, period)
                return person("state_pension", period)

        self.add_variable(delete_component_probe)


def test_deletion_during_a_formula_cannot_read_cached_gross():
    sim = Simulation(situation=basic_situation(), reform=DeleteComponentProbe)
    sim.set_input(BASIC, YEAR_2024, [1000])
    with pytest.raises(RuntimeError, match=CACHE_CONTRACT):
        sim.calculate("delete_component_probe", YEAR_2024)
    assert sim.calculate("state_pension", YEAR_2024).tolist() == [5200]


def test_reset_after_a_raw_component_write_allows_the_cap_split():
    sim = Simulation(situation=basic_situation())
    assert sim.calculate(ADDON, YEAR_2024).tolist() == [5200]
    cache_basic(sim)
    sim.reset_calculations()
    assert sim.calculate(BASIC, YEAR_2024).tolist() == [5200]
    assert sim.calculate(ADDON, YEAR_2024).tolist() == [0]
    assert sim.calculate("state_pension", YEAR_2024).tolist() == [5200]


def test_disk_override_is_visible_at_a_shifted_day():
    # Keep the read of a shifted period separate from writing its result.
    # Core 3.37.1 and 3.37.2 reject new cache keys that lose the day.
    sim = disk_simulation(variables_to_drop=[ADDON])
    stored = period("year:2024-07")
    queried = period("year:2024-07-15")
    sim.set_input("state_pension_type", stored, ["BASIC"])
    sim.set_input("is_SP_age", stored, [True])
    # Flush the public writes before the unrecorded override.
    assert sim.calculate("is_SP_age", stored).tolist() == [True]
    cache_basic(sim, stored)
    holder = sim.get_holder(BASIC)
    assert holder._disk_storage.has(queried, sim.branch_name)
    assert sim.calculate(BASIC, queried).tolist() == [5200]
    assert sim.calculate(ADDON, queried).tolist() == [0]


@pytest.mark.skipif(
    version("policyengine-core") != "3.34.9",
    reason="The tested later Core versions can enumerate disk keys with underscores.",
)
def test_disk_override_on_underscore_branch():
    # The cap path with no pair should also work with an underscore on disk.
    for pair in (False, True):
        sim = disk_simulation(pair=pair)
        sim.calculate("is_SP_age", YEAR_2024)
        branch = sim.get_branch("foo_bar")
        cache_basic(branch)
        assert branch.get_holder(BASIC)._disk_storage.has(
            period(YEAR_2024), branch.branch_name
        )
        assert branch.calculate(BASIC, YEAR_2024).tolist() == [5200]
        assert branch.calculate(ADDON, YEAR_2024).tolist() == [0]


def test_default_named_child_ignores_intermediate_override():
    sim = Simulation(situation=basic_situation())
    parent = sim.get_branch("intermediate")
    parent.set_input(BASIC, YEAR_2024, [1])
    assert parent.calculate(BASIC, YEAR_2024).tolist() == [1]
    child = parent.get_branch("default")
    assert child.calculate(ADDON, YEAR_2024).tolist() == [5200]
    assert child.calculate(BASIC, YEAR_2024).tolist() == [0]
    assert child.calculate("state_pension", YEAR_2024).tolist() == [5200]
    assert not stored_as_input(child.persons, BASIC, period(YEAR_2024))


def test_default_named_child_ignores_intermediate_split_inputs():
    sim = Simulation(situation=basic_situation(pair=False))
    parent = sim.get_branch("intermediate")
    parent.set_input(SHARE_INPUT, YEAR_2024, [0])
    parent.set_input(ADDON_INPUT, YEAR_2024, [100])
    assert parent.calculate(ADDON, YEAR_2024).tolist() == [5200]
    child = parent.get_branch("default")
    assert supplied_input(child.persons, SHARE_INPUT, period(YEAR_2024)) is None
    assert supplied_input(child.persons, ADDON_INPUT, period(YEAR_2024)) is None
    assert child.calculate(BASIC, YEAR_2024).tolist() == [5200]
    assert child.calculate(ADDON, YEAR_2024).tolist() == [0]
