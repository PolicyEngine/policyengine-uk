"""Check a supplied split built for a NONE row after its type changes."""

import re
import warnings

import numpy as np
import pytest
from policyengine_core.periods import period as period_
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Variable
from policyengine_uk.tests.test_state_pension_legal_split import (
    ADDON_WEEKLY,
    FLAT_SHARE,
    WEEKS_IN_YEAR,
    calculate,
    flat_rates,
    parts,
    pensioner,
    split_ignored,
    year_dataset,
)
from policyengine_uk.utils.state_pension import state_pension_split_applies

S1_PERSON = pensioner(64, 150)
S1_YEARS = (2024, 2026, 2030)
S2_PERSON = pensioner(63, 100)
S2_YEARS = (2015, 2017, 2021)


class TreatEveryoneAsFemale(Reform):
    def apply(self):
        class is_male(Variable):
            value_type = bool
            entity = Person
            definition_period = YEAR

            def formula(person, period, parameters):
                return np.zeros(person.count, dtype=bool)

        self.update_variable(is_male)


def s1(inputs=None, *, cause=True):
    sim = Simulation(dataset=year_dataset([S1_PERSON], 2024, person_inputs=inputs))
    if cause:
        sim.set_input("is_SP_age", 2024, [True])
    return sim


def s2(inputs=None, *, cause=True):
    return Simulation(
        dataset=year_dataset([S2_PERSON], 2015, person_inputs=inputs),
        reform=TreatEveryoneAsFemale if cause else None,
    )


def none_split(person):
    return {FLAT_SHARE: [0], ADDON_WEEKLY: [person["weekly"]]}


def split_applies(sim, year):
    period = period_(year)
    # The helper is called from a formula in the model. In that context,
    # Simulation.calculate returns the pension type as an EnumArray.
    sim.tracer.record_calculation_start("state_pension_split_applies", period)
    try:
        return bool(state_pension_split_applies(sim.populations["person"], period)[0])
    finally:
        sim.tracer.record_calculation_end()


def observe(sim, years):
    types = [calculate(sim, "state_pension_type", year)[0] for year in years]
    payments = np.array(
        [
            [*parts(sim, year)[:3, 0], calculate(sim, "state_pension", year)[0]]
            for year in years
        ]
    )
    uses_split = [split_applies(sim, year) for year in years]
    return types, payments, uses_split


def assert_silent_retype(build, person, years, retyped, flat_component):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        cap_types, cap, cap_uses_split = observe(build(), years)
        supplied_types, supplied, supplied_uses_split = observe(
            build(none_split(person)), years
        )
    assert not split_ignored(caught)

    # The single-year dataset holds age fixed. Both runs are under pension
    # age again in the later years, so the cap split pays zero there.
    assert supplied_types == cap_types == [retyped, "NONE", "NONE"]
    assert cap_uses_split == [False, False, False]
    assert supplied_uses_split == [True, False, False]
    annual = person["weekly"] * WEEKS_IN_YEAR
    expected = np.zeros((len(years), 4))
    expected[0, [flat_component, 3]] = annual
    np.testing.assert_array_equal(cap, expected)
    np.testing.assert_array_equal(supplied[0], [0, 0, annual, annual])
    np.testing.assert_array_equal(supplied[1:], expected[1:])


def test_s1_scenario_input_silently_retypes_none():
    assert_silent_retype(s1, S1_PERSON, S1_YEARS, "NEW", flat_component=1)


def test_s2_is_male_reform_silently_retypes_none():
    assert_silent_retype(s2, S2_PERSON, S2_YEARS, "BASIC", flat_component=0)


def assert_positive_share_raises(build, person, years, retyped):
    data_year = years[0]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        cap = build()
        types, _, _ = observe(cap, years)
        assert types[0] == retyped
        rate = flat_rates(cap, data_year)[retyped]
        flat = min(person["weekly"], rate)
        inputs = {FLAT_SHARE: [flat / rate], ADDON_WEEKLY: [person["weekly"] - flat]}
        assert inputs[FLAT_SHARE][0] > 0
        error = (
            f"{FLAT_SHARE} at row 0 in {data_year} must be between zero and the share "
            "of the legislated full rate covered by the report, capped at one."
        )
        # The UC rebalancing calculation reaches pension during construction,
        # while the data-year type is still NONE.
        with pytest.raises(ValueError, match=f"^{re.escape(error)}$"):
            build(inputs)
    assert not split_ignored(caught)


def test_c1_positive_share_raises():
    assert_positive_share_raises(s1, S1_PERSON, S1_YEARS, "NEW")


def test_c2_positive_share_raises():
    assert_positive_share_raises(s2, S2_PERSON, S2_YEARS, "BASIC")


@pytest.mark.parametrize(
    "build, person, years",
    [(s1, S1_PERSON, S1_YEARS), (s2, S2_PERSON, S2_YEARS)],
    ids=["s1", "s2"],
)
def test_split_without_retype(build, person, years):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        cap_types, cap, cap_uses_split = observe(build(cause=False), years)
        supplied_types, supplied, supplied_uses_split = observe(
            build(none_split(person), cause=False), years
        )
    assert not split_ignored(caught)
    assert supplied_types == cap_types == ["NONE"] * len(years)
    assert supplied_uses_split == cap_uses_split == [False] * len(years)
    np.testing.assert_array_equal(cap, np.zeros((len(years), 4)))
    np.testing.assert_array_equal(supplied, cap)
