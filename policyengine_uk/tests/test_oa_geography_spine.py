"""End-to-end tests for the unified UK Output Area geography spine via microcosm-geo."""

from __future__ import annotations

import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data.dataset_schema import (
    UKMultiYearDataset,
    UKSingleYearDataset,
)
from policyengine_uk.utils.oa_resolver import GeographyConflictError, resolve_oa_code


def _single_household(year: int = 2025, **household_inputs) -> dict:
    return {
        "people": {"adult": {"age": {year: 40}}},
        "benunits": {"benunit": {"members": ["adult"]}},
        "households": {
            "household": {
                "members": ["adult"],
                **{k: {year: v} for k, v in household_inputs.items()},
            }
        },
    }


def test_unconstrained_uk_household_resolves_consistently_in_london():
    sim = Simulation(situation=_single_household(2025))
    oa = sim.calculate("oa_code", 2025)[0]
    assert oa.startswith("E")
    assert sim.calculate("country", 2025)[0] == "ENGLAND"
    assert sim.calculate("region", 2025)[0] == "LONDON"
    # No longer defaults to Maidstone (South East) while in London!
    assert sim.calculate("local_authority", 2025)[0] != "MAIDSTONE"
    assert sim.calculate("brma", 2025)[0] != "MAIDSTONE"


def test_coarse_uk_inputs_derive_every_rung_deterministically():
    # Postcode -> Westminster / Central London
    sim = Simulation(situation=_single_household(2025, postcode="SW1A 1AA"))
    assert sim.calculate("country", 2025)[0] == "ENGLAND"
    assert sim.calculate("region", 2025)[0] == "LONDON"
    assert sim.calculate("local_authority", 2025)[0] == "WESTMINSTER"
    assert sim.calculate("brma", 2025)[0] == "CENTRAL_LONDON"
    assert sim.calculate("postcode_district", 2025)[0] == "SW1A"
    assert sim.calculate("constituency_code", 2025)[0].startswith("E14")

    # Scotland
    sim_s = Simulation(
        situation=_single_household(2025, local_authority="CITY_OF_EDINBURGH")
    )
    assert sim_s.calculate("oa_code", 2025)[0].startswith("S")
    assert sim_s.calculate("country", 2025)[0] == "SCOTLAND"
    assert sim_s.calculate("region", 2025)[0] == "SCOTLAND"
    assert sim_s.calculate("brma", 2025)[0] == "LOTHIAN"

    # Wales
    sim_w = Simulation(situation=_single_household(2025, country="WALES"))
    assert sim_w.calculate("oa_code", 2025)[0].startswith("W")
    assert sim_w.calculate("region", 2025)[0] == "WALES"
    assert sim_w.calculate("local_authority_code", 2025)[0].startswith("W06")

    # Northern Ireland
    sim_ni = Simulation(situation=_single_household(2025, local_authority="BELFAST"))
    assert sim_ni.calculate("oa_code", 2025)[0].startswith("N")
    assert sim_ni.calculate("country", 2025)[0] == "NORTHERN_IRELAND"
    assert sim_ni.calculate("region", 2025)[0] == "NORTHERN_IRELAND"
    assert sim_ni.calculate("brma", 2025)[0] == "BELFAST"


@pytest.mark.parametrize(
    "inputs",
    [
        {"region": "LONDON", "brma": "MAIDSTONE"},
        {"country": "SCOTLAND", "local_authority": "WESTMINSTER"},
        {"region": "WALES", "postcode": "SW1A 1AA"},
        {"oa_code": "E99999999"},
    ],
)
def test_conflicting_uk_geography_inputs_raise(inputs):
    with pytest.raises(GeographyConflictError):
        Simulation(situation=_single_household(2025, **inputs))


def test_microsimulation_dataset_with_oa_code_derives_all_rungs():
    oa_london = resolve_oa_code({"postcode": "SW1A 1AA"}).anchor
    oa_scot = resolve_oa_code({"local_authority": "CITY_OF_EDINBURGH"}).anchor
    oa_ni = resolve_oa_code({"local_authority": "BELFAST"}).anchor

    ids = [1, 2, 3]
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": [40.0, 40.0, 40.0],
                "employment_income": [30_000.0, 30_000.0, 30_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "oa_code": [oa_london, oa_scot, oa_ni],
                "council_tax": [1500.0, 1500.0, 1500.0],
                "household_weight": [1.0, 1.0, 1.0],
            }
        ),
        fiscal_year=2025,
    )
    sim = Microsimulation(dataset=UKMultiYearDataset(datasets=[dataset]))
    assert sim.calculate("country", 2025).tolist() == [
        "ENGLAND",
        "SCOTLAND",
        "NORTHERN_IRELAND",
    ]
    assert sim.calculate("local_authority", 2025).tolist() == [
        "WESTMINSTER",
        "CITY_OF_EDINBURGH",
        "BELFAST",
    ]
    assert sim.calculate("brma", 2025).tolist() == [
        "CENTRAL_LONDON",
        "LOTHIAN",
        "BELFAST",
    ]
