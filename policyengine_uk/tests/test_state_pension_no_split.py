"""Check no-split results, including the birthdays drawn again after sampling."""

import os

import numpy as np

from policyengine_uk import Microsimulation
from policyengine_uk.tests.test_state_pension_components import (
    COMPONENTS,
    DATA_YEAR,
    calculate,
    year_dataset,
)


def observations(*, type_only=False):
    """Collect the same named arrays on main and on the candidate revision."""
    people = [
        {
            "age": 60 + i % 32,
            "male": (i // 32) % 2 == 0,
            "weekly": (i * 37 % 601) / 2,
            "months": 0,
        }
        for i in range(512)
    ]
    data = year_dataset(people, DATA_YEAR)
    del data.person["months_since_last_birthday"]
    data.household["household_weight"] = 1 + np.arange(len(people)) % 7
    if type_only:
        data.person["state_pension_split_type"] = "NONE"
    sim = Microsimulation(dataset=data)
    results = {}
    for population in ("full", "sample"):
        if population == "sample":
            sim.subsample(n=384, seed=47, time_period=DATA_YEAR)
        ids = np.asarray(sim.populations["household"].ids).copy()
        if population == "full":
            assert len(ids) == 512
        else:
            assert 200 <= len(ids) <= 384
        results[f"{population}_ids"] = ids
        for year in (DATA_YEAR, 2026, 2033):
            for name in (
                "months_since_last_birthday",
                "state_pension_type",
                *COMPONENTS,
                "state_pension_age_addition",
                "state_pension",
            ):
                values = calculate(sim, name, year).copy()
                if name == "state_pension_type":
                    values = values.astype(str)
                    assert set(values) == {"BASIC", "NEW", "NONE"}
                results[f"{population}_{year}_{name}"] = values
    return results


def test_no_split_and_type_alone_give_the_same_pensions_and_birthdays():
    # For a differential run, save np.savez(path, **observations()) on main
    # and supply that path here. Routine CI needs no checkout of old policies.
    actual = observations()
    expected = observations(type_only=True)
    if path := os.environ.get("STATE_PENSION_REFERENCE"):
        with np.load(path) as reference:
            assert set(reference.files) == set(actual)
            for name, values in actual.items():
                np.testing.assert_array_equal(
                    values, reference[name], err_msg=name, strict=True
                )
    for name, values in actual.items():
        np.testing.assert_array_equal(values, expected[name], err_msg=name, strict=True)
