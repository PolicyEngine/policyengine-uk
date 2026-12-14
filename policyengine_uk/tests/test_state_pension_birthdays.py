"""Birthday placements beyond the last projected dataset year."""

import numpy as np
import pytest

from policyengine_uk import Microsimulation
from policyengine_uk.data import UKMultiYearDataset
from policyengine_uk.tests.test_state_pension_components import (
    calculate,
    projected_simulation,
    year_dataset,
)
from policyengine_uk.tests.test_state_pension_legal_split import (
    parts,
    pensioner,
    split_for_records,
)


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize("supplied", [True, False], ids=["pair", "no-pair"])
def test_subsample_birthday_after_projection(supplied):
    # In 2033 the full population draws nine months, placing the first
    # man's 65th birthday in January 2016. A one-person draw puts it on
    # 6 April 2016, the first day of the new State Pension.
    people = [pensioner(82, 160), pensioner(82, 180)]
    people[0]["months"] = 8
    inputs = split_for_records(people, ["BASIC", "BASIC"]) if supplied else {}
    sim = projected_simulation(people, person_inputs=inputs)
    birthday = "months_since_last_birthday"
    year = 2033
    assert calculate(sim, birthday, 2032)[0] == 8
    full = parts(sim, year)[:, 0]
    assert calculate(sim, "state_pension_type", year)[0] == "BASIC"
    months = calculate(sim, birthday, year)[0]
    sim.subsample(n=1, seed=0)
    assert calculate(sim, "person_id", year).tolist() == [0]
    if supplied:
        assert calculate(sim, "state_pension_type", year).tolist() == ["BASIC"]
        assert calculate(sim, birthday, year)[0] == months == 9
        np.testing.assert_array_equal(parts(sim, year)[:, 0], full)
    else:
        assert months == 9
        assert calculate(sim, birthday, year)[0] == 6
        assert calculate(sim, "state_pension_type", year).tolist() == ["NEW"]


@pytest.mark.parametrize("year", [2026, 2033])
def test_zero_pair_does_not_change_childcare_terms(year):
    people = [{**pensioner(0, 0), "months": 11}]
    observed = year_dataset(
        people, 2024, person_inputs=split_for_records(people, ["NONE"])
    )
    if year == 2026:
        later = year_dataset(people, year)
        later.person = later.person.drop(columns="months_since_last_birthday")
        observed = UKMultiYearDataset(datasets=[observed, later])
    sim = Microsimulation(dataset=observed)
    assert calculate(sim, "extended_childcare_entitlement_term_share", year)[0] == 0
    assert calculate(sim, "months_since_last_birthday", year)[0] == 6


def test_disabled_split_leaves_projected_birthday_alone():
    people = [pensioner(75, 200)]
    results = []
    for inputs in ({}, split_for_records(people, ["BASIC"])):
        observed = year_dataset(people, 2024, person_inputs=inputs)
        later = year_dataset(people, 2026)
        later.person = later.person.drop(columns="months_since_last_birthday")
        sim = Microsimulation(dataset=UKMultiYearDataset(datasets=[observed, later]))
        sim.set_input("months_since_last_birthday", 2024, [9])
        results.append(parts(sim, 2026))
    assert results[0][1, 0] > 0
    np.testing.assert_array_equal(*results)


def test_default_pair_keeps_untouched_pension_after_projection():
    people = [{**pensioner(82, 160), "months": 8}]
    unpaired = projected_simulation(people)
    defaults = {
        name: calculate(unpaired, name, 2024)
        for name in ("state_pension_flat_share", "state_pension_addon_weekly_base")
    }
    paired = projected_simulation(people, person_inputs=defaults)
    assert calculate(unpaired, "state_pension_type", 2033).tolist() == ["NEW"]
    np.testing.assert_array_equal(parts(paired, 2033), parts(unpaired, 2033))
