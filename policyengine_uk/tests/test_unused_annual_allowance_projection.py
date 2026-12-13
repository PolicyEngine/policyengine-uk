"""A stored unused annual allowance is for its own year only (#2523).

Unused allowance carried forward (Finance Act 2004 s. 228A) comes from the
three tax years before the one it is for, a window that moves each year. So a
dataset's stored value stays in its own year, and each projected year uses the
variable's estimate instead of a copy.
"""

import copy

import numpy as np
import pandas as pd
import pytest

import policyengine_uk.simulation as simulation_module
from policyengine_uk import Microsimulation, Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.data.entity_contract import UKDatasetContractError

STORED = 50_000.0


def _dataset(stored=None, size=1, fiscal_year=2024):
    ids = np.arange(1, size + 1)
    person = {
        "person_id": ids,
        "person_benunit_id": ids,
        "person_household_id": ids,
        "age": 45,
        "employment_income": 100_000.0,
        "employer_pension_contributions": 70_000.0,
    }
    if stored is not None:
        person["unused_pension_annual_allowance"] = stored
    return UKSingleYearDataset(
        person=pd.DataFrame(person),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=fiscal_year,
    )


def test_projected_years_do_not_copy_a_stored_unused_allowance():
    extended = extend_single_year_dataset(_dataset(STORED), parameters, end_year=2027)

    assert extended[2024].person["unused_pension_annual_allowance"].tolist() == [STORED]
    for year in (2025, 2026, 2027):
        assert "unused_pension_annual_allowance" not in extended[year].person.columns


def test_a_projected_year_uses_the_estimate_not_the_stored_value():
    stored = Microsimulation(dataset=_dataset(STORED))
    estimated = Microsimulation(dataset=_dataset())

    assert stored.calculate("unused_pension_annual_allowance", 2024).values == (
        pytest.approx([STORED])
    )
    # Saving 70,000 a year, grown with pay, exceeds each earlier allowance, so
    # the estimate for 2026 carries nothing forward; a copy would give 50,000.
    assert stored.calculate(
        "unused_pension_annual_allowance", 2026
    ).values == pytest.approx(
        estimated.calculate("unused_pension_annual_allowance", 2026).values
    )
    assert stored.calculate("unused_pension_annual_allowance", 2026).values[0] == 0


def test_a_stored_allowance_does_not_reach_a_later_year_before_2020():
    extended = extend_single_year_dataset(
        _dataset(fiscal_year=2017), parameters, end_year=2019
    )
    extended[2018].person["unused_pension_annual_allowance"] = STORED

    extended.reset_uprating()

    simulation = Microsimulation(dataset=extended)
    unused = [
        simulation.calculate("unused_pension_annual_allowance", year).values[0]
        for year in (2017, 2018, 2019)
    ]
    assert unused == [0, STORED, 0]


def test_reset_leaves_projected_years_to_estimate_unused_allowance():
    extended = extend_single_year_dataset(_dataset(STORED), parameters, end_year=2026)

    extended.reset_uprating()

    for year in (2025, 2026):
        assert "unused_pension_annual_allowance" not in extended[year].person
    simulation = Microsimulation(dataset=extended)
    assert simulation.calculate("unused_pension_annual_allowance", 2026).values[0] == 0


def test_reset_keeps_each_years_unused_allowance_by_person_id():
    base = _dataset([STORED, 10_000.0], size=2)
    extended = extend_single_year_dataset(base, parameters, end_year=2025)
    later = extended[2025]
    later.person = later.person.iloc[::-1].reset_index(drop=True)
    later.person["unused_pension_annual_allowance"] = [20_000.0, 30_000.0]

    extended.reset_uprating()

    assert extended[2024].person["unused_pension_annual_allowance"].tolist() == [
        STORED,
        10_000.0,
    ]
    assert extended[2025].person["person_id"].tolist() == [1, 2]
    assert extended[2025].person["unused_pension_annual_allowance"].tolist() == [
        30_000.0,
        20_000.0,
    ]


@pytest.mark.parametrize("label", ["2026", 2026])
def test_reset_matches_people_when_a_year_label_was_edited(label):
    base = _dataset([STORED, 10_000.0], size=2)
    extended = extend_single_year_dataset(base, parameters, end_year=2025)
    later = extended[2025]
    later.person = later.person.iloc[::-1].reset_index(drop=True)
    later.person["unused_pension_annual_allowance"] = [20_000.0, 30_000.0]
    # The dataset still holds this year under 2024.
    extended[2024].time_period = label

    extended.reset_uprating()

    assert extended[2025].person["person_id"].tolist() == [1, 2]
    assert extended[2025].person["unused_pension_annual_allowance"].tolist() == [
        30_000.0,
        20_000.0,
    ]


def test_reset_refuses_an_allowance_stored_for_other_people():
    extended = extend_single_year_dataset(_dataset(), parameters, end_year=2026)
    extended[2026].person["person_id"] = 2
    extended[2026].person["unused_pension_annual_allowance"] = 20_000.0
    years = dict(extended.datasets)

    with pytest.raises(UKDatasetContractError):
        extended.reset_uprating()

    # It checks every year before it replaces any of them.
    assert all(extended[year] is kept for year, kept in years.items())


@pytest.mark.parametrize("repeated_in", [(2024,), (2026,), (2024, 2025)])
def test_reset_changes_no_year_when_one_stores_an_allowance_twice(repeated_in):
    extended = extend_single_year_dataset(_dataset(), parameters, end_year=2026)
    for year in repeated_in:
        for amount in (10_000.0 * (year - 2023), STORED):
            extended[year].person.insert(
                0, "unused_pension_annual_allowance", amount, allow_duplicates=True
            )
    years = dict(extended.datasets)

    with pytest.raises(ValueError, match="more than once"):
        extended.reset_uprating()

    assert all(extended[year] is kept for year, kept in years.items())


@pytest.mark.parametrize("shallow_copy", [False, True])
def test_reset_leaves_the_url_cache_to_current_law(monkeypatch, shallow_copy):
    extended = extend_single_year_dataset(_dataset(), parameters, end_year=2025)
    loaded = Simulation(dataset=extended).dataset
    cache = {"hf://policyengine/test/data.h5": loaded}
    monkeypatch.setattr(simulation_module, "_url_dataset_cache", cache)

    # A shallow copy holds the same mapping of years.
    (copy.copy(loaded) if shallow_copy else loaded).reset_uprating()

    # The next Simulation from the source builds the projection again.
    assert cache == {}


def test_reset_keeps_a_cached_url_dataset_it_does_not_change(monkeypatch):
    extended = extend_single_year_dataset(_dataset(), parameters, end_year=2025)
    loaded = Simulation(dataset=extended).dataset
    one_year = UKMultiYearDataset(datasets=[loaded[2024]])
    cached = {"hf://policyengine/test/a.h5": loaded, "hf://policyengine/b.h5": one_year}
    cache = dict(cached)
    monkeypatch.setattr(simulation_module, "_url_dataset_cache", cache)
    kept = dict(loaded.datasets)

    # Another dataset made of the cached years, then one with nothing to reset.
    UKMultiYearDataset(datasets=list(loaded.datasets.values())).reset_uprating()
    one_year.reset_uprating()

    assert cache == cached
    assert all(loaded[year] is years for year, years in kept.items())


def test_reset_keeps_unused_allowance_stored_only_in_a_later_year():
    extended = extend_single_year_dataset(_dataset(), parameters, end_year=2025)
    extended[2025].person["unused_pension_annual_allowance"] = STORED

    extended.reset_uprating()

    assert "unused_pension_annual_allowance" not in extended[2024].person
    assert extended[2025].person["unused_pension_annual_allowance"].tolist() == [STORED]


def test_reset_keeps_year_specific_allowances_on_a_loaded_dataset():
    base = _dataset(STORED)
    base.person["gender"] = "FEMALE"
    extended = extend_single_year_dataset(base, parameters, end_year=2026)
    extended[2025].person["unused_pension_annual_allowance"] = 20_000.0
    loaded = Simulation(dataset=extended).dataset
    assert loaded[2024].tables[0]["gender"].dtype == np.int16

    loaded.reset_uprating()

    assert loaded[2025].person["unused_pension_annual_allowance"].tolist() == [20_000.0]
    assert "unused_pension_annual_allowance" not in loaded[2026].person
    assert loaded[2026].person["gender"].tolist() == ["FEMALE"]


def test_reset_replaces_income_even_when_people_differ_without_annual_inputs():
    extended = extend_single_year_dataset(_dataset(), parameters, end_year=2025)
    extended[2025].person["person_id"] = 2
    extended[2025].person["employment_income"] = 80_000.0

    extended.reset_uprating()

    assert extended[2025].time_period == "2025"
    assert extended[2025].person["person_id"].tolist() == [1]
    assert extended[2025].person["employment_income"].tolist() == [100_000.0]
