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
    # Local authority -> Westminster / Central London
    sim = Simulation(situation=_single_household(2025, local_authority="WESTMINSTER"))
    assert sim.calculate("country", 2025)[0] == "ENGLAND"
    assert sim.calculate("region", 2025)[0] == "LONDON"
    assert sim.calculate("local_authority", 2025)[0] == "WESTMINSTER"
    assert sim.calculate("brma", 2025)[0] == "CENTRAL_LONDON"
    assert sim.calculate("constituency_code", 2025)[0].startswith("E14")

    # Pre-2023 abolished local authorities map cleanly to 2023 unitary successors
    sim_carlisle = Simulation(
        situation=_single_household(2025, local_authority="CARLISLE")
    )
    assert sim_carlisle.calculate("local_authority", 2025)[0] == "CUMBERLAND"
    assert sim_carlisle.calculate("region", 2025)[0] == "NORTH_WEST"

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
        {"region": "WALES", "local_authority": "CITY_OF_EDINBURGH"},
        {"oa_code": "E99999999"},
    ],
)
def test_conflicting_uk_geography_inputs_raise(inputs):
    with pytest.raises(GeographyConflictError):
        Simulation(situation=_single_household(2025, **inputs))


def test_microsimulation_dataset_with_oa_code_derives_all_rungs():
    oa_london = resolve_oa_code({"local_authority": "WESTMINSTER"}).anchor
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


def test_legacy_unanchored_dataset_carries_forward_region_and_la_across_years():
    """2025-only legacy dataset without oa_code must stay in SCOTLAND in 2026."""
    ids = [1, 2]
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": [40.0, 40.0],
                "employment_income": [30_000.0, 30_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "region": ["SCOTLAND", "WALES"],
                "local_authority": ["CITY_OF_EDINBURGH", "CARDIFF"],
                "council_tax": [1500.0, 1500.0],
                "household_weight": [1.0, 1.0],
            }
        ),
        fiscal_year=2025,
    )
    sim = Microsimulation(dataset=UKMultiYearDataset(datasets=[dataset]))
    assert sim.calculate("region", 2025).tolist() == ["SCOTLAND", "WALES"]
    assert sim.calculate("region", 2026).tolist() == ["SCOTLAND", "WALES"]
    assert sim.calculate("country", 2026).tolist() == ["SCOTLAND", "WALES"]
    assert sim.calculate("local_authority", 2026).tolist() == [
        "CITY_OF_EDINBURGH",
        "CARDIFF",
    ]


def test_mixed_anchored_and_unanchored_brma_batch():
    """Mixed batch where one row has oa_code and another uses legacy region/BRMA."""
    oa_london = resolve_oa_code({"local_authority": "WESTMINSTER"}).anchor
    ids = [1, 2]
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": [40.0, 40.0],
                "employment_income": [30_000.0, 30_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "oa_code": [oa_london, ""],
                "region": ["LONDON", "SCOTLAND"],
                "household_weight": [1.0, 1.0],
            }
        ),
        fiscal_year=2025,
    )
    sim = Microsimulation(dataset=UKMultiYearDataset(datasets=[dataset]))
    brmas = sim.calculate("brma", 2025).tolist()
    assert brmas[0] == "CENTRAL_LONDON"
    assert brmas[1] == "LOTHIAN"


def test_conflicting_monthly_uk_geography_raises_and_post_init_set_input_syncs():
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {"adult": {"age": {2025: 40}}},
                "benunits": {"benunit": {"members": ["adult"]}},
                "households": {
                    "household": {
                        "members": ["adult"],
                        "region": {"2025-01": "LONDON", "2025-06": "SCOTLAND"},
                    }
                },
            }
        )

    sim = Simulation(situation=_single_household(2025, local_authority="WESTMINSTER"))
    assert sim.calculate("region", 2025)[0] == "LONDON"
    assert sim.calculate("local_authority", 2025)[0] == "WESTMINSTER"
    westminster_oa = sim.calculate("oa_code", 2025)[0]

    # Setting a compatible coarser constraint keeps Westminster intact
    sim.set_input("region", 2025, "LONDON")
    assert sim.calculate("oa_code", 2025)[0] == westminster_oa
    assert sim.calculate("local_authority", 2025)[0] == "WESTMINSTER"

    # Invalid oa_code raises WITHOUT corrupting existing anchor
    with pytest.raises(GeographyConflictError):
        sim.set_input("oa_code", 2025, "E99999999")
    assert sim.calculate("oa_code", 2025)[0] == westminster_oa

    # Mutating to SCOTLAND via "year:2025" syncs OA and invalidates 2026 cache
    assert sim.calculate("region", 2026)[0] == "LONDON"
    sim.set_input("region", "year:2025", "SCOTLAND")
    assert sim.calculate("oa_code", 2025)[0].startswith("S")
    assert sim.calculate("region", 2025)[0] == "SCOTLAND"
    assert sim.calculate("country", 2025)[0] == "SCOTLAND"
    assert sim.calculate("region", 2026)[0] == "SCOTLAND"


def test_sparse_periods_order_independent_and_clone_oa_governs_over_stale_brma():
    # Sparse multi-household: HH0 has SCOTLAND in 2025, HH1 has WALES in 2026.
    # Cold 2026 calculation must match warm 2025->2026 calculation!
    sit = {
        "people": {
            "p0": {"age": {2025: 40}, "employment_income": {2026: 50_000}},
            "p1": {"age": {2026: 40}},
        },
        "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
        "households": {
            "h0": {"members": ["p0"], "region": {2025: "SCOTLAND"}},
            "h1": {"members": ["p1"], "region": {2026: "WALES"}},
        },
    }
    cold = Simulation(situation=sit)
    cold_reg = cold.calculate("region", 2026).tolist()
    cold_tax = float(cold.calculate("income_tax", 2026)[0])

    warm = Simulation(situation=sit)
    warm.calculate("region", 2025)
    warm_reg = warm.calculate("region", 2026).tolist()
    warm_tax = float(warm.calculate("income_tax", 2026)[0])
    assert cold_reg == warm_reg == ["SCOTLAND", "WALES"]
    assert cold_tax == warm_tax

    # Stored clone dataset with OA + stale independently-imputed BRMA: OA wins!
    oa_westminster = resolve_oa_code({"local_authority": "WESTMINSTER"}).anchor
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [40.0],
                "employment_income": [12_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "oa_code": [oa_westminster],
                "brma": ["INNER_SOUTH_EAST_LONDON"],  # stale FRS draw
                "rent": [24_000.0],
                "tenure_type": ["RENT_PRIVATELY"],
                "household_weight": [1.0],
            }
        ),
        fiscal_year=2025,
    )
    sim_clone = Microsimulation(dataset=UKMultiYearDataset(datasets=[dataset]))
    assert sim_clone.calculate("brma", 2025).tolist() == ["CENTRAL_LONDON"]

    # Flat constructor rejects invalid oa_code
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_uk.system import system

    with pytest.raises(GeographyConflictError):
        SimulationBuilder().build_from_variables(
            system,
            {"age": {2025: 40}, "oa_code": {2025: "E99999999"}},
        )

    # Equivalent same-year spellings (SCOTLAND == Scotland) do not raise
    sim_eq = Simulation(
        situation={
            "people": {"adult": {"age": {2025: 40}}},
            "benunits": {"benunit": {"members": ["adult"]}},
            "households": {
                "household": {
                    "members": ["adult"],
                    "region": {"2025-01": "SCOTLAND", "2025-06": "Scotland"},
                }
            },
        }
    )
    assert sim_eq.calculate("region", 2025)[0] == "SCOTLAND"


def test_uprate_council_tax_mixed_oa_and_stale_region():
    from policyengine_uk.data.economic_assumptions import uprate_council_tax
    from policyengine_uk.system import system

    oa_scot = resolve_oa_code({"region": "SCOTLAND"}).anchor
    prev = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "oa_code": [oa_scot, ""],
                "council_tax": [1000.0, 1000.0],
                "household_weight": [1.0, 1.0],
            }
        ),
        fiscal_year=2025,
    )
    curr = UKSingleYearDataset(
        person=prev.person.copy(),
        benunit=prev.benunit.copy(),
        household=prev.household.copy(),
        fiscal_year=2026,
    )
    uprate_council_tax(curr, prev, system.parameters)
    assert curr.household["council_tax"].notna().all()

    # Even with stale region=["LONDON", "LONDON"], OA governs row 0 (Scotland)!
    curr2 = UKSingleYearDataset(
        person=prev.person.copy(),
        benunit=prev.benunit.copy(),
        household=prev.household.assign(region=["LONDON", "LONDON"]),
        fiscal_year=2026,
    )
    uprate_council_tax(curr2, prev, system.parameters)
    assert (
        curr2.household["council_tax"].tolist()
        == curr.household["council_tax"].tolist()
    )
