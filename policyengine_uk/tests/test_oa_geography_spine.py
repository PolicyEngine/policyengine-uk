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


def test_uk_round3_historical_carlisle_post_init_axes_flat_and_clone_codes():
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_uk.system import system

    # 1. Historical Carlisle reports CARLISLE / E07000028 before April 2023 and CUMBERLAND / E06000063 from 2023+
    for yr, exp_la, exp_code in [
        (2020, "CARLISLE", "E07000028"),
        (2022, "CARLISLE", "E07000028"),
        (2023, "CUMBERLAND", "E06000063"),
    ]:
        s = Simulation(
            situation={
                "people": {"p": {"age": {yr: 30}}},
                "benunits": {"b": {"members": ["p"]}},
                "households": {
                    "h": {"members": ["p"], "local_authority": {yr: "CARLISLE"}}
                },
            }
        )
        assert s.calculate("local_authority", yr)[0] == exp_la
        assert s.calculate("local_authority_code", yr)[0] == exp_code

    s_code = Simulation(
        situation={
            "people": {"p": {"age": {2022: 30}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "local_authority_code": {2022: "E07000028"}}
            },
        }
    )
    assert s_code.calculate("local_authority", 2022)[0] == "CARLISLE"
    assert s_code.calculate("local_authority_code", 2022)[0] == "E07000028"

    # 2a. Post-init edit 2025 London -> Wales preserves explicit 2026 Scotland anchor
    s_multi = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2025: 30, 2026: 30},
                    "employment_income": {2025: 50_000, 2026: 50_000},
                }
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "region": {2025: "LONDON", 2026: "SCOTLAND"}}
            },
        }
    )
    tax_2026_before = float(s_multi.calculate("income_tax", 2026)[0])
    s_multi.set_input("region", 2025, "WALES")
    assert s_multi.calculate("region", 2025)[0] == "WALES"
    assert s_multi.calculate("region", 2026)[0] == "SCOTLAND"
    assert float(s_multi.calculate("income_tax", 2026)[0]) == pytest.approx(
        tax_2026_before
    )

    # 2b. Post-init set employment_income then region preserves wages
    s_wages = Simulation(
        situation={
            "people": {"p": {"age": {2025: 30}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {2025: "LONDON"}}},
        }
    )
    s_wages.set_input("employment_income", 2025, 50_000)
    s_wages.set_input("region", 2025, "SCOTLAND")
    assert float(s_wages.calculate("employment_income", 2025)[0]) == 50_000.0
    assert float(s_wages.calculate("income_tax", 2025)[0]) > 9_000.0

    # 3. UK geography axes resolve per-point OAs and reject invalid/conflicting constraints
    Region = system.variables["region"].possible_values
    scot_idx = Region._member_names_.index("SCOTLAND")
    ni_idx = Region._member_names_.index("NORTHERN_IRELAND")
    s_ax = Simulation(
        situation={
            "people": {"p": {"age": {2025: 30}, "employment_income": {2025: 50_000}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
            "axes": [
                [
                    {
                        "name": "region",
                        "min": scot_idx,
                        "max": ni_idx,
                        "count": 2,
                        "period": 2025,
                    }
                ]
            ],
        }
    )
    oas_ax = s_ax.calculate("oa_code", 2025).tolist()
    assert oas_ax[0].startswith("S") and oas_ax[1].startswith("N")
    assert "MAIDSTONE" not in s_ax.calculate("local_authority", 2025).tolist()

    for bad_extra in [
        {"local_authority": {2025: "WESTMINSTER"}},
        {"oa_code": {2025: "E99999999"}},
    ]:
        with pytest.raises(GeographyConflictError):
            Simulation(
                situation={
                    "people": {"p": {"age": {2025: 30}}},
                    "benunits": {"b": {"members": ["p"]}},
                    "households": {"h": {"members": ["p"], **bad_extra}},
                    "axes": [
                        [
                            {
                                "name": "region",
                                "min": scot_idx,
                                "max": ni_idx,
                                "count": 2,
                                "period": 2025,
                            }
                        ]
                    ],
                }
            )

    # 4. Flat constructor normalizes lowercase oa_code="s00135307" to canonical "S00135307"
    flat_uk = SimulationBuilder().build_from_variables(
        system,
        {
            "age": {2025: 30},
            "employment_income": {2025: 50_000},
            "oa_code": {2025: "s00135307"},
        },
    )
    assert str(flat_uk.calculate("oa_code", 2025)[0]) == "S00135307"
    assert flat_uk.calculate("region", 2025).decode_to_str()[0] == "SCOTLAND"

    # 5. UK clone loader overrides stale region_code & local_authority_code in both full & mixed batches
    west_oa = resolve_oa_code({"local_authority": "WESTMINSTER"}).anchor
    for oas_in, exp_rc, exp_lac in [
        ([west_oa], ["E12000007"], ["E09000033"]),
        ([west_oa, ""], ["E12000007", "W99999999"], ["E09000033", "W06000015"]),
    ]:
        n = len(oas_in)
        ds = UKSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": list(range(1, n + 1)),
                    "person_benunit_id": list(range(1, n + 1)),
                    "person_household_id": list(range(1, n + 1)),
                    "age": [30.0] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": list(range(1, n + 1))}),
            household=pd.DataFrame(
                {
                    "household_id": list(range(1, n + 1)),
                    "household_weight": [1.0] * n,
                    "oa_code": oas_in,
                    "region": ["SCOTLAND", "WALES"][:n],
                    "region_code": ["S99999999", "W99999999"][:n],
                    "local_authority": ["CARLISLE", "CARDIFF"][:n],
                    "local_authority_code": ["E07000028", "W06000015"][:n],
                }
            ),
            fiscal_year=2025,
        )
        msim = Microsimulation(dataset=UKMultiYearDataset(datasets=[ds]))
        assert msim.calculate("region_code", 2025).tolist() == exp_rc
        assert msim.calculate("local_authority_code", 2025).tolist() == exp_lac


def test_uk_round4_corby_implicit_carry_axes_auto_household_and_dataset_edits():
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_uk.system import system

    # 1. Historical Corby (E07000150) pre-April-2021 vs 2021+ North Northamptonshire
    s_corby_2020 = Simulation(
        situation={
            "people": {"p": {"age": {2020: 30}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "local_authority": {2020: "CORBY"},
                    "council_tax_band": {2020: "D"},
                }
            },
        }
    )
    assert s_corby_2020.calculate("local_authority", 2020)[0] == "CORBY"
    assert s_corby_2020.calculate("local_authority_code", 2020)[0] == "E07000150"
    assert float(s_corby_2020.calculate("council_tax_band_d_amount", 2020)[0]) == 0.0

    s_corby_code = Simulation(
        situation={
            "people": {"p": {"age": {2020: 30}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "local_authority_code": {2020: "E07000150"}}
            },
        }
    )
    assert s_corby_code.calculate("local_authority", 2020)[0] == "CORBY"
    assert (
        s_corby_code.calculate("local_authority", 2021)[0] == "NORTH_NORTHAMPTONSHIRE"
    )

    # 2. Implicitly carried 2026 updates when 2025 region changes London -> Scotland
    s_carry = Simulation(
        situation={
            "people": {
                "p": {"age": {2025: 30, 2026: 30}, "employment_income": {2026: 50_000}}
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {2025: "LONDON"}}},
        }
    )
    _ = s_carry.calculate("income_tax", 2026)
    s_carry.set_input("region", 2025, "SCOTLAND")
    assert s_carry.calculate("region", 2026)[0] == "SCOTLAND"
    assert float(s_carry.calculate("income_tax", 2026)[0]) == pytest.approx(
        8_982.05, abs=0.5
    )

    # 3a. Multi-household axis targeting index 0 + untargeted household 1 with S00135307
    Region = system.variables["region"].possible_values
    scot_idx = Region._member_names_.index("SCOTLAND")
    ni_idx = Region._member_names_.index("NORTHERN_IRELAND")
    s_multi_ax = Simulation(
        situation={
            "people": {"p0": {"age": {2025: 30}}, "p1": {"age": {2025: 30}}},
            "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"]},
                "h1": {"members": ["p1"], "oa_code": {2025: "S00135307"}},
            },
            "axes": [
                [
                    {
                        "name": "region",
                        "index": 0,
                        "min": scot_idx,
                        "max": ni_idx,
                        "count": 2,
                        "period": 2025,
                    }
                ]
            ],
        }
    )
    regs_multi = s_multi_ax.calculate("region", 2025).tolist()
    assert regs_multi == ["SCOTLAND", "SCOTLAND", "NORTHERN_IRELAND", "SCOTLAND"]

    # 3b. Direct SimulationBuilder.build_from_dict with axes resolves OAs & rejects Westminster conflict
    builder = SimulationBuilder()
    builder.default_period = 2025
    direct_sim = builder.build_from_dict(
        system,
        {
            "people": {"p": {"age": {2025: 40}, "employment_income": {2025: 12_000}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "tenure_type": {2025: "RENT_PRIVATELY"},
                    "rent": {2025: 24_000},
                }
            },
            "axes": [
                [
                    {
                        "name": "region",
                        "min": scot_idx,
                        "max": ni_idx,
                        "count": 2,
                        "period": 2025,
                    }
                ]
            ],
        },
    )
    direct_oas = [str(v) for v in direct_sim.calculate("oa_code", 2025).tolist()]
    assert direct_oas[0].startswith("S") and direct_oas[1].startswith("N")
    with pytest.raises(GeographyConflictError):
        b2 = SimulationBuilder()
        b2.default_period = 2025
        b2.build_from_dict(
            system,
            {
                "people": {"p": {"age": {2025: 40}}},
                "benunits": {"b": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "oa_code": {2025: "E00023412"}}},
                "axes": [
                    [
                        {
                            "name": "region",
                            "min": scot_idx,
                            "max": ni_idx,
                            "count": 2,
                            "period": 2025,
                        }
                    ]
                ],
            },
        )

    # 4. Auto-created UK household (no "households" key) gets default London OA (E00000001)
    s_auto = Simulation(
        situation={
            "people": {"p": {"age": {2025: 40}, "employment_income": {2025: 12_000}}}
        }
    )
    assert s_auto.calculate("oa_code", 2025)[0] == "E00000001"
    assert s_auto.calculate("brma", 2025)[0] == "CENTRAL_LONDON"

    # 5a. Multi-year UK dataset with 2025 S00135307 + blank 2026 OA + stale 2026 Wales/Cardiff carries Scotland!
    ds25 = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [30.0],
                "employment_income": [50_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "oa_code": ["S00135307"],
                "region": ["WALES"],
                "brma": ["CARDIFF"],
            }
        ),
        fiscal_year=2025,
    )
    ds26 = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [31.0],
                "employment_income": [50_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "oa_code": [""],
                "region": ["WALES"],
                "brma": ["CARDIFF"],
            }
        ),
        fiscal_year=2026,
    )
    msim_multi = Microsimulation(dataset=UKMultiYearDataset(datasets=[ds25, ds26]))
    assert msim_multi.calculate("region", 2026).tolist() == ["SCOTLAND"]
    assert float(msim_multi.calculate("income_tax", 2026).values[0]) == pytest.approx(
        8_982.05, abs=0.5
    )

    # 5b. Post-init Microsimulation.set_input("region", 2025, "SCOTLAND") updates OA, LA, BRMA, region_code consistently
    west_oa = resolve_oa_code({"local_authority": "WESTMINSTER"}).anchor
    ds_west = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [30.0],
                "employment_income": [50_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {"household_id": [1], "household_weight": [1.0], "oa_code": [west_oa]}
        ),
        fiscal_year=2025,
    )
    msim_edit = Microsimulation(dataset=UKMultiYearDataset(datasets=[ds_west]))
    _ = msim_edit.calculate("income_tax", 2025)
    msim_edit.set_input("region", 2025, "SCOTLAND")
    assert msim_edit.calculate("oa_code", 2025).values[0].startswith("S")
    assert msim_edit.calculate("region_code", 2025).values[0] == "S99999999"
    assert msim_edit.calculate("brma", 2025).values[0] != "CENTRAL_LONDON"


def test_uk_round5_belfast_overlaps_multi_hh_carry_scalar_axes_and_datasets():
    # 1. Belfast NI BRMA overlaps (SOUTH_EAST_NI and LOUGH_NEAGH_UPPER)
    for brma_name in ("SOUTH_EAST_NI", "LOUGH_NEAGH_UPPER"):
        sim_bf = Simulation(
            situation={
                "people": {"p": {"age": {2025: 35}}},
                "benunits": {"b": {"members": ["p"]}},
                "households": {
                    "h": {
                        "members": ["p"],
                        "local_authority": {2025: "BELFAST"},
                        "brma": {2025: brma_name},
                    }
                },
            }
        )
        assert sim_bf.calculate("local_authority", 2025)[0] == "BELFAST"
        assert sim_bf.calculate("brma", 2025)[0] == brma_name

    # 2. Multi-HH inferred carry updates on post-init set_input while preserving explicit HH1 2026
    sim_carry = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 50_000, 2026: 50_000},
                },
                "p1": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 50_000, 2026: 50_000},
                },
            },
            "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "region": {2025: "LONDON"}},
                "h1": {"members": ["p1"], "region": {2025: "WALES", 2026: "SCOTLAND"}},
            },
        }
    )
    before_2026 = sim_carry.calculate("income_tax", 2026).copy()
    sim_carry.set_input("region", 2025, ["SCOTLAND", "WALES"])
    after_2026 = sim_carry.calculate("income_tax", 2026)
    assert float(after_2026[0]) == pytest.approx(8_982.05, abs=0.5)
    assert float(after_2026[1]) == pytest.approx(float(before_2026[1]), abs=0.01)

    # 3. Scalar geography applies to default_period (2025), NOT merged into explicit 2026
    sim_scalar = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 50_000, 2026: 50_000},
                }
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "region": "LONDON",
                    "local_authority": {2026: "ABERDEEN_CITY"},
                }
            },
        }
    )
    assert sim_scalar.calculate("region", 2025)[0] == "LONDON"
    assert sim_scalar.calculate("local_authority", 2026)[0] == "ABERDEEN_CITY"

    # 4a. Multi-HH axis where untargeted HH1 explicitly supplies region="SCOTLAND"
    sim_ax_hh1 = Simulation(
        situation={
            "people": {"p0": {"age": {2025: 35}}, "p1": {"age": {2025: 35}}},
            "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"]},
                "h1": {"members": ["p1"], "region": {2025: "SCOTLAND"}},
            },
            "axes": [
                [{"name": "region", "period": 2025, "count": 2, "min": 10, "max": 11}]
            ],
        }
    )
    regs = sim_ax_hh1.calculate("region", 2025).tolist()
    assert regs[1] == "SCOTLAND" and regs[3] == "SCOTLAND"

    # 4b. 2026 region axis does not conflict with fixed 2025 Scottish OA
    sim_ax_2026 = Simulation(
        situation={
            "people": {
                "p0": {"age": {2025: 35, 2026: 35}},
                "p1": {"age": {2025: 35, 2026: 35}},
            },
            "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "oa_code": {2025: "S00135307"}},
                "h1": {"members": ["p1"], "region": {2025: "LONDON"}},
            },
            "axes": [
                [{"name": "region", "period": 2026, "count": 2, "min": 10, "max": 11}]
            ],
        }
    )
    assert sim_ax_2026.calculate("oa_code", 2025)[0] == "S00135307"

    # 5. Future-only geography on HH1 preserves HH0's 2025 Central London UC
    sim_fut = Simulation(
        situation={
            "people": {
                "p0": {"age": {2025: 40}, "employment_income": {2025: 12_000}},
                "p1": {"age": {2025: 40, 2026: 40}},
            },
            "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
            "households": {
                "h0": {
                    "members": ["p0"],
                    "rent": {2025: 24_000},
                    "tenure_type": {2025: "RENT_PRIVATELY"},
                },
                "h1": {"members": ["p1"], "region": {2026: "SCOTLAND"}},
            },
        }
    )
    assert sim_fut.calculate("oa_code", 2025)[0] == "E00000001"
    assert float(sim_fut.calculate("universal_credit", 2025)[0]) == pytest.approx(
        15_481.32, abs=1.0
    )

    # 6a. Mixed dataset carry + 2025 edit refreshes carried 2026 region & income_tax
    def _uk_ds(year, hh_cols, n=2):
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": list(range(1, n + 1)),
                    "person_benunit_id": list(range(1, n + 1)),
                    "person_household_id": list(range(1, n + 1)),
                    "age": [35.0] * n,
                    "employment_income": [50_000.0] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": list(range(1, n + 1))}),
            household=pd.DataFrame(
                {
                    "household_id": list(range(1, n + 1)),
                    "household_weight": [1.0] * n,
                    **hh_cols,
                }
            ),
        )

    d25_mix = _uk_ds(
        2025, {"oa_code": ["E00023412", ""], "region": ["LONDON", "WALES"]}
    )
    d26_mix = _uk_ds(2026, {"oa_code": ["", ""], "region": ["UNKNOWN", "WALES"]})
    ms_mix = Microsimulation(dataset=UKMultiYearDataset(datasets=[d25_mix, d26_mix]))
    _ = ms_mix.calculate("income_tax", 2026)
    ms_mix.set_input("region", 2025, ["SCOTLAND", "WALES"])
    assert ms_mix.calculate("region", 2026).tolist() == ["SCOTLAND", "WALES"]
    assert float(ms_mix.calculate("income_tax", 2026).values[0]) == pytest.approx(
        8_982.05, abs=0.5
    )

    # 6b. UKSingleYearDataset.from_simulation exports effective carried 2026 OA
    d25_sc = _uk_ds(2025, {"oa_code": ["S00135307"], "region": ["WALES"]}, n=1)
    d26_sc = _uk_ds(2026, {"oa_code": [""], "region": ["WALES"]}, n=1)
    ms_exp = Microsimulation(dataset=UKMultiYearDataset(datasets=[d25_sc, d26_sc]))
    exported = UKSingleYearDataset.from_simulation(ms_exp, fiscal_year=2026)
    assert exported.household["oa_code"].tolist() == ["S00135307"]

    # 6c. Reapplying compatible region="LONDON" in 2026 preserves carried 2025 Westminster OA
    d25_wm = _uk_ds(2025, {"oa_code": ["E00023412"]}, n=1)
    d26_wm = _uk_ds(2026, {"oa_code": [""]}, n=1)
    ms_wm = Microsimulation(dataset=UKMultiYearDataset(datasets=[d25_wm, d26_wm]))
    ms_wm.set_input("region", 2026, "LONDON")
    assert ms_wm.calculate("local_authority", 2026).tolist() == ["WESTMINSTER"]

    # 7. Post-init alias ("Scotland") works and mismatched array size raises ValueError
    sim_alias = Simulation(
        situation={
            "people": {"p": {"age": {2025: 35}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {2025: "LONDON"}}},
        }
    )
    sim_alias.set_input("region", 2025, "Scotland")
    assert sim_alias.calculate("region", 2025)[0] == "SCOTLAND"
    with pytest.raises(ValueError, match="Expected 1 value"):
        sim_alias.set_input("region", 2025, ["SCOTLAND", "WALES"])


def test_uk_round6_axes_subsample_intervening_future_branch_export_and_flat_alias():
    def _uk_ds(year, hh_cols, n=2, weights=None):
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": list(range(1, n + 1)),
                    "person_benunit_id": list(range(1, n + 1)),
                    "person_household_id": list(range(1, n + 1)),
                    "age": [35.0] * n,
                    "employment_income": [50_000.0] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": list(range(1, n + 1))}),
            household=pd.DataFrame(
                {
                    "household_id": list(range(1, n + 1)),
                    "household_weight": weights or ([1.0] * n),
                    **hh_cols,
                }
            ),
        )

    # 1. Earnings axis expands inferred carry slots across all axis copies
    s_ax = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 50_000, 2026: 50_000},
                },
                "p1": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 50_000, 2026: 50_000},
                },
            },
            "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "region": {2025: "LONDON"}},
                "h1": {"members": ["p1"], "region": {2025: "WALES", 2026: "SCOTLAND"}},
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "period": 2026,
                        "count": 2,
                        "min": 50_000,
                        "max": 60_000,
                    }
                ]
            ],
        }
    )
    _ = s_ax.calculate("income_tax", 2026)
    s_ax.set_input("region", 2025, ["SCOTLAND", "WALES", "SCOTLAND", "WALES"])
    t_ax = s_ax.calculate("income_tax", 2026)
    assert float(t_ax[0]) == pytest.approx(8_982.05, abs=0.5)
    assert float(t_ax[2]) == pytest.approx(13_182.05, abs=0.5)

    # 2. Subsampling remaps inferred carry slots to retained row
    d25_sub = _uk_ds(2025, {"oa_code": ["E00023412", "S00135307"]}, weights=[0.0, 1.0])
    d26_sub = _uk_ds(2026, {"oa_code": ["E00000001", ""]}, weights=[0.0, 1.0])
    ms_sub = Microsimulation(dataset=UKMultiYearDataset(datasets=[d25_sub, d26_sub]))
    ms_sub.subsample(1)
    ms_sub.set_input("region", 2025, ["LONDON"])
    assert float(ms_sub.calculate("income_tax", 2026).values[0]) == pytest.approx(
        7_486.0, abs=0.5
    )

    # 3. Calculated intervening year (2027) does not stop 2025 -> 2028 carry
    s_3b = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {2025: 35, 2026: 35, 2027: 35, 2028: 35},
                    "employment_income": {
                        2025: 50_000,
                        2026: 50_000,
                        2027: 50_000,
                        2028: 50_000,
                    },
                },
                "p1": {
                    "age": {2025: 35, 2026: 35, 2027: 35, 2028: 35},
                    "employment_income": {
                        2025: 50_000,
                        2026: 50_000,
                        2027: 50_000,
                        2028: 50_000,
                    },
                },
            },
            "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "region": {2025: "LONDON"}},
                "h1": {
                    "members": ["p1"],
                    "region": {2025: "WALES", 2026: "SCOTLAND", 2028: "WALES"},
                },
            },
        }
    )
    _ = s_3b.calculate("income_tax", 2027)
    s_3b.set_input("region", 2025, ["SCOTLAND", "WALES"])
    assert float(s_3b.calculate("income_tax", 2028)[0]) == pytest.approx(
        8_970.35, abs=5.0
    )

    # 4. Household's own future-only geography preserves 2025 Central London UC
    s_fut = Simulation(
        situation={
            "people": {
                "p": {"age": {2025: 40, 2026: 40}, "employment_income": {2025: 12_000}}
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "rent": {2025: 24_000},
                    "tenure_type": {2025: "RENT_PRIVATELY"},
                    "region": {2026: "SCOTLAND"},
                }
            },
        }
    )
    assert s_fut.calculate("oa_code", 2025)[0] == "E00000001"
    assert float(s_fut.calculate("universal_credit", 2025)[0]) == pytest.approx(
        15_481.32, abs=1.0
    )
    assert s_fut.calculate("region", 2026)[0] == "SCOTLAND"

    # 5. Child branch edit shadows parent derived inputs + mixed dataset updates identifier codes
    d25_br = _uk_ds(
        2025,
        {
            "oa_code": ["E00023412", ""],
            "region": ["LONDON", "WALES"],
            "region_code": ["E12000007", "W99999999"],
            "ward_code": ["E05013792", ""],
            "itl1_code": ["TLI", "TLL"],
        },
    )
    d26_br = _uk_ds(
        2026,
        {
            "oa_code": ["", ""],
            "region": ["UNKNOWN", "WALES"],
            "region_code": ["", "W99999999"],
            "ward_code": ["", ""],
            "itl1_code": ["", "TLL"],
        },
    )
    ms_br = Microsimulation(dataset=UKMultiYearDataset(datasets=[d25_br, d26_br]))
    br = ms_br.get_branch("scot")
    br.set_input("region", 2025, ["SCOTLAND", "WALES"])
    assert br.calculate("region", 2025).tolist() == ["SCOTLAND", "WALES"]
    assert float(br.calculate("income_tax", 2025).values[0]) == pytest.approx(
        9_013.80, abs=1.0
    )
    assert ms_br.calculate("region", 2025).tolist() == ["LONDON", "WALES"]
    ms_br.set_input("region", 2025, ["SCOTLAND", "WALES"])
    assert ms_br.calculate("region_code", 2026).tolist()[0] == "S99999999"
    assert ms_br.calculate("itl1_code", 2026).tolist()[0] == "TLM"
    assert ms_br.calculate("ward_code", 2026).tolist()[0].startswith("S")

    # 6. Single-year export reloads directly via Microsimulation(dataset=exported)
    d25_ex = _uk_ds(
        2025,
        {
            "oa_code": ["S00135307"],
            "region": ["WALES"],
            "rent": [3_600.0],
            "tenure_type": ["RENT_PRIVATELY"],
            "council_tax": [700.0],
        },
        n=1,
    )
    d26_ex = _uk_ds(
        2026,
        {
            "oa_code": [""],
            "region": ["WALES"],
            "rent": [3_600.0],
            "tenure_type": ["RENT_PRIVATELY"],
            "council_tax": [700.0],
        },
        n=1,
    )
    ms_ex = Microsimulation(dataset=UKMultiYearDataset(datasets=[d25_ex, d26_ex]))
    exported = UKSingleYearDataset.from_simulation(ms_ex, fiscal_year=2026)
    reloaded = Microsimulation(dataset=exported)
    assert float(reloaded.calculate("income_tax", 2026).values[0]) == pytest.approx(
        8_982.05, abs=0.5
    )

    # 7. Flat UK situation accepts mixed-case alias ("Scotland")
    s_flat = Simulation(situation={"age": {2025: 35}, "region": {2025: "Scotland"}})
    assert s_flat.calculate("region", 2025)[0] == "SCOTLAND"


def test_uk_round7_flat_and_axis_future_only_uc_and_dataset_rebuild():
    # 1. Flat future-only region / oa_code and nested 2026 region axis preserve 2025 Central London UC
    for extra in ({"region": {2026: "SCOTLAND"}}, {"oa_code": {2026: "S00135307"}}):
        s_flat = Simulation(
            situation={
                "age": {2025: 40},
                "employment_income": {2025: 12_000},
                "rent": {2025: 24_000},
                "tenure_type": {2025: "RENT_PRIVATELY"},
                **extra,
            }
        )
        assert s_flat.calculate("oa_code", 2025)[0] == "E00000001"
        assert float(s_flat.calculate("universal_credit", 2025)[0]) == pytest.approx(
            15_481.32, abs=1.0
        )

    s_ax26 = Simulation(
        situation={
            "people": {
                "p": {"age": {2025: 40, 2026: 40}, "employment_income": {2025: 12_000}}
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "rent": {2025: 24_000},
                    "tenure_type": {2025: "RENT_PRIVATELY"},
                }
            },
            "axes": [
                [{"name": "region", "period": 2026, "count": 2, "min": 10, "max": 11}]
            ],
        }
    )
    assert s_ax26.calculate("oa_code", 2025).tolist() == ["E00000001", "E00000001"]
    for uc_val in s_ax26.calculate("universal_credit", 2025):
        assert float(uc_val) == pytest.approx(15_481.32, abs=1.0)

    # 2. Rebuilding via build_from_multi_year_dataset clears stale _inferred_geo_slots
    def _mk(year, oas):
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": [1, 2],
                    "person_benunit_id": [1, 2],
                    "person_household_id": [1, 2],
                    "age": [35.0, 35.0],
                    "employment_income": [50_000.0, 50_000.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1, 2]}),
            household=pd.DataFrame(
                {
                    "household_id": [1, 2],
                    "household_weight": [1.0, 1.0],
                    "oa_code": oas,
                }
            ),
        )

    ds_a = UKMultiYearDataset(
        datasets=[_mk(2025, ["E00023412", "S00135307"]), _mk(2026, ["", ""])]
    )
    ds_b = UKMultiYearDataset(
        datasets=[
            _mk(2025, ["E00023412", "S00135307"]),
            _mk(2026, ["S00135307", "E00023412"]),
        ]
    )
    ms = Microsimulation(dataset=ds_a)
    ms.build_from_multi_year_dataset(ds_b)
    ms.set_input("region", 2025, ["LONDON", "SCOTLAND"])
    t26 = ms.calculate("income_tax", 2026).values
    assert float(t26[0]) == pytest.approx(8_982.05, abs=0.5)
    assert float(t26[1]) == pytest.approx(7_486.0, abs=0.5)


def test_uk_round8_flat_blank_oa_default_year_and_blank_region_carry():
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_uk.system import system as uk_system

    # 1. Flat blank earlier oa_code preserves 2025 Central London UC & mixed 2-HH carry
    s_blank_oa = Simulation(
        situation={
            "age": {2025: 40},
            "employment_income": {2025: 12_000},
            "rent": {2025: 24_000},
            "tenure_type": {2025: "RENT_PRIVATELY"},
            "oa_code": {2025: "", 2026: "S00135307"},
        }
    )
    assert s_blank_oa.calculate("oa_code", 2025)[0] == "E00000001"
    assert float(s_blank_oa.calculate("universal_credit", 2025)[0]) == pytest.approx(
        15_481.32, abs=1.0
    )

    s_mix_oa = Simulation(
        situation={
            "age": {2025: [40, 40], 2026: [40, 40]},
            "oa_code": {2025: ["", "S00135307"], 2026: ["S00135307", ""]},
        }
    )
    assert s_mix_oa.calculate("oa_code", 2025).tolist() == ["E00000001", "S00135307"]
    assert s_mix_oa.calculate("oa_code", 2026).tolist() == ["S00135307", "S00135307"]

    # 2. Flat 2024 no-geo seeds 2024 London OA & allows 2024 set_input carry to 2025
    s_2024 = Simulation(
        situation={
            "age": {2024: 40},
            "employment_income": {2024: 12_000},
            "rent": {2024: 24_000},
            "tenure_type": {2024: "RENT_PRIVATELY"},
        }
    )
    assert s_2024.calculate("oa_code", 2024)[0] == "E00000001"
    assert float(s_2024.calculate("universal_credit", 2024)[0]) == pytest.approx(
        15_401.04, abs=1.0
    )

    s_carry_24 = Simulation(
        situation={"age": {2025: 35}, "employment_income": {2025: 50_000}}
    )
    s_carry_24.set_input("region", 2024, "SCOTLAND")
    assert float(s_carry_24.calculate("income_tax", 2025)[0]) == pytest.approx(
        9_013.80, abs=1.0
    )

    # 3. Flat blank later region cell carries prior Scotland into 2026 (Simulation & DirectBuilder)
    flat_reg = {
        "age": {2025: [35, 35], 2026: [35, 35]},
        "employment_income": {2025: [50_000, 50_000], 2026: [50_000, 50_000]},
        "region": {2025: ["SCOTLAND", "LONDON"], 2026: ["", "WALES"]},
    }
    s_reg = Simulation(situation=flat_reg)
    assert s_reg.calculate("region", 2026).tolist() == ["SCOTLAND", "WALES"]
    t_reg = s_reg.calculate("income_tax", 2026)
    assert float(t_reg[0]) == pytest.approx(8_982.05, abs=0.5)
    assert float(t_reg[1]) == pytest.approx(7_486.0, abs=0.5)

    sb_reg = SimulationBuilder().build_from_variables(uk_system, flat_reg)
    assert sb_reg.calculate("region", 2026).decode_to_str().tolist() == [
        "SCOTLAND",
        "WALES",
    ]
    t_sb = sb_reg.calculate("income_tax", 2026)
    assert float(t_sb[0]) == pytest.approx(8_982.05, abs=0.5)
    assert float(t_sb[1]) == pytest.approx(7_486.0, abs=0.5)


def test_uk_round9_entity_blank_flat_unknown_nonmutating_and_reentrant_builds():
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_uk.system import system as uk_system

    # 1. Entity blank/None/UNKNOWN later year carries prior Scotland (not London)
    for blank_val in ("", None, "UNKNOWN"):
        sit_blank = {
            "people": {
                "p": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 50_000, 2026: 50_000},
                }
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "region": {2025: "SCOTLAND", 2026: blank_val},
                }
            },
        }
        s_ent = Simulation(situation=sit_blank)
        assert s_ent.calculate("oa_code", 2026)[0] == "S00135307"
        assert float(s_ent.calculate("income_tax", 2026)[0]) == pytest.approx(
            8_982.05, abs=0.5
        )
        sb_ent = SimulationBuilder().build_from_entities(uk_system, sit_blank)
        assert sb_ent.calculate("oa_code", 2026)[0] == "S00135307"
        assert float(sb_ent.calculate("income_tax", 2026)[0]) == pytest.approx(
            8_982.05, abs=0.5
        )

    # 2. Flat later UNKNOWN carries prior Scotland
    s_flat_unk = Simulation(
        situation={
            "age": {2025: 35, 2026: 35},
            "employment_income": {2025: 50_000, 2026: 50_000},
            "region": {2025: "SCOTLAND", 2026: "UNKNOWN"},
        }
    )
    assert s_flat_unk.calculate("oa_code", 2026)[0] == "S00135307"
    assert float(s_flat_unk.calculate("income_tax", 2026)[0]) == pytest.approx(
        8_982.05, abs=0.5
    )

    # 3. Nested builds do NOT mutate caller's input dictionary
    caller_sit = {
        "people": {"p": {"age": {2025: 35}}},
        "benunits": {"b": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "region": {2025: "SCOTLAND"}}},
    }
    s_first = Simulation(situation=caller_sit)
    assert s_first.calculate("oa_code", 2025)[0] == "S00135307"
    assert "oa_code" not in caller_sit["households"]["h"]
    caller_sit["households"]["h"]["region"][2025] = "WALES"
    s_second = Simulation(situation=caller_sit)
    assert s_second.calculate("oa_code", 2025)[0] == "W00000001"

    # 4. Reentrant direct entity builds on same uk_system do NOT collide
    sit_outer = {
        "people": {
            "p": {"age": {2025: 35, 2026: 35}, "employment_income": {2026: 50_000}}
        },
        "benunits": {"b": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "region": {2025: "LONDON"}}},
    }
    sit_inner = {
        "people": {"p": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
        "benunits": {"b": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "region": {2025: "Scotland"}}},
    }
    inner_results = []
    orig_add = SimulationBuilder.add_group_entity

    def _reentrant_add(self, *args, **kwargs):
        if not inner_results:
            inner_results.append("running")
            sim_in = SimulationBuilder().build_from_entities(uk_system, sit_inner)
            inner_results.append(float(sim_in.calculate("income_tax", 2025)[0]))
        return orig_add(self, *args, **kwargs)

    SimulationBuilder.add_group_entity = _reentrant_add
    try:
        sim_out = SimulationBuilder().build_from_entities(uk_system, sit_outer)
    finally:
        SimulationBuilder.add_group_entity = orig_add

    assert inner_results[-1] == pytest.approx(9_013.80, abs=1.0)
    assert sim_out.calculate("oa_code", 2025)[0] == "E00000001"


def test_uk_round10_oa_unknown_flat_nulls_aliases_and_glengormley_brma():
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_uk.system import system as uk_system

    # 1. oa_code="UNKNOWN" in 2026 carries prior 2025 Scottish OA across all 4 entry points
    sit_ent = {
        "people": {
            "p": {
                "age": {2025: 35, 2026: 35},
                "employment_income": {2025: 50_000, 2026: 50_000},
            }
        },
        "benunits": {"b": {"members": ["p"]}},
        "households": {
            "h": {
                "members": ["p"],
                "oa_code": {2025: "S00135307", 2026: "UNKNOWN"},
            }
        },
    }
    sit_flat = {
        "age": {2025: 35, 2026: 35},
        "employment_income": {2025: 50_000, 2026: 50_000},
        "oa_code": {2025: "S00135307", 2026: "UNKNOWN"},
    }
    for s_unk in (
        Simulation(situation=sit_ent),
        SimulationBuilder().build_from_entities(uk_system, sit_ent),
        Simulation(situation=sit_flat),
        SimulationBuilder().build_from_variables(uk_system, sit_flat),
    ):
        assert s_unk.calculate("oa_code", 2026)[0] == "S00135307"
        assert float(s_unk.calculate("income_tax", 2026)[0]) == pytest.approx(
            8_982.05, abs=0.5
        )

    # 2. Flat None in 2026 oa_code and region carries prior Scotland
    for extra in (
        {"oa_code": {2025: "S00135307", 2026: None}},
        {"region": {2025: "SCOTLAND", 2026: None}},
    ):
        s_null = Simulation(
            situation={
                "age": {2025: 35, 2026: 35},
                "employment_income": {2025: 50_000, 2026: 50_000},
                **extra,
            }
        )
        assert s_null.calculate("oa_code", 2026)[0] == "S00135307"
        assert float(s_null.calculate("income_tax", 2026)[0]) == pytest.approx(
            8_982.05, abs=0.5
        )

    # 3. UK OA aliases (la_code_oa, region_code_oa, constituency_code_oa) work in flat situations
    for alias_in in (
        {"la_code_oa": {2025: "S12000033"}},
        {"region_code_oa": {2025: "S99999999"}},
        {"constituency_code_oa": {2025: "S14000060"}},
    ):
        s_al = Simulation(situation={"age": {2025: 35}, **alias_in})
        assert s_al.calculate("country", 2025)[0] == "SCOTLAND"

    # 4. Glengormley (N20000237, BT36) uses LOUGH_NEAGH_UPPER BRMA (not BELFAST)
    s_glen = Simulation(
        situation={
            "people": {
                "a1": {"age": {2025: 35}},
                "a2": {"age": {2025: 34}},
                "c1": {"age": {2025: 7}},
            },
            "benunits": {"b": {"members": ["a1", "a2", "c1"]}},
            "households": {
                "h": {
                    "members": ["a1", "a2", "c1"],
                    "oa_code": {2025: "N20000237"},
                    "brma": {2025: "LOUGH_NEAGH_UPPER"},
                    "rent": {2025: 12_000},
                    "tenure_type": {2025: "RENT_PRIVATELY"},
                }
            },
        }
    )
    assert s_glen.calculate("brma", 2025)[0] == "LOUGH_NEAGH_UPPER"


from contextlib import contextmanager


@contextmanager
def _synthetic_split_brma(oa_code: str = "N20000237", extra_brma: str = "BELFAST"):
    """Temporarily attach a synthetic secondary BRMA for testing split-BRMA runtime logic
    on the 100% OGL-only spine (where production split_oa_brmas is empty)."""
    from microcosm.geo.countries.uk import (
        _resolve_uk_canonical_cached,
        _uk_split_brma_maps,
        load_uk_spine,
    )

    spines = (load_uk_spine(), load_uk_spine(None))
    origs = [s.metadata.get("split_oa_brmas") for s in spines]
    for s in spines:
        s.metadata["split_oa_brmas"] = {oa_code: [extra_brma]}
    _uk_split_brma_maps.cache_clear()
    _resolve_uk_canonical_cached.cache_clear()
    try:
        yield oa_code
    finally:
        for s, orig in zip(spines, origs):
            if orig is None:
                s.metadata.pop("split_oa_brmas", None)
            else:
                s.metadata["split_oa_brmas"] = orig
        _uk_split_brma_maps.cache_clear()
        _resolve_uk_canonical_cached.cache_clear()


def test_uk_round11_bt36_n20000791_flat_alias_merge_and_unknown_oa_dataset_and_setter():
    # 1. Under the OGL-only NI spine (no restricted LPS BT postcode overrides),
    #    N20000791 (Belfast LGD) maps to BELFAST and rejects LOUGH_NEAGH_UPPER,
    #    while N20000237 (Antrim & Newtownabbey) maps to LOUGH_NEAGH_UPPER (£515.17/mo UC cap).
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {"a1": {"age": {2025: 35}}},
                "benunits": {"b": {"members": ["a1"]}},
                "households": {
                    "h": {
                        "members": ["a1"],
                        "oa_code": {2025: "N20000791"},
                        "brma": {2025: "LOUGH_NEAGH_UPPER"},
                    }
                },
            }
        )
    s_237 = Simulation(
        situation={
            "people": {
                "a1": {"age": {2025: 35}},
                "a2": {"age": {2025: 34}},
                "c1": {"age": {2025: 7}},
            },
            "benunits": {"b": {"members": ["a1", "a2", "c1"]}},
            "households": {
                "h": {
                    "members": ["a1", "a2", "c1"],
                    "oa_code": {2025: "N20000237"},
                    "brma": {2025: "LOUGH_NEAGH_UPPER"},
                    "rent": {2025: 12_000},
                    "tenure_type": {2025: "RENT_PRIVATELY"},
                }
            },
        }
    )
    assert s_237.calculate("brma", 2025)[0] == "LOUGH_NEAGH_UPPER"
    assert float(
        s_237.calculate("uc_housing_costs_element", "2025-05")[0]
    ) == pytest.approx(515.17, abs=0.5)

    # 2. Flat region_code=None + region_code_oa={2025:"S99999999"} resolves to Scotland (£9,013.80)
    #    and conflicting int 2025 vs str "2025" raises GeographyConflictError
    s_al = Simulation(
        situation={
            "age": {2025: 35},
            "employment_income": {2025: 50_000},
            "region_code": None,
            "region_code_oa": {2025: "S99999999"},
        }
    )
    assert s_al.calculate("country", 2025)[0] == "SCOTLAND"
    assert float(s_al.calculate("income_tax", 2025)[0]) == pytest.approx(
        9_013.80, abs=1.0
    )
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "age": {2025: 35},
                "region_code": {2025: "E12000007"},
                "region_code_oa": {"2025": "S99999999"},
            }
        )

    # 3. Dataset 2026 oa_code="UNKNOWN" carries 2025 Scottish OA (£8,982.05) AND
    #    post-init set_input("oa_code", 2026, "UNKNOWN") carries prior Scottish OA (£8,982.05)
    d25 = UKSingleYearDataset(
        fiscal_year=2025,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35.0],
                "employment_income": [50_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "oa_code": ["S00135307"],
                "region": ["WALES"],
            }
        ),
    )
    d26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35.0],
                "employment_income": [50_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "oa_code": ["UNKNOWN"],
                "region": ["WALES"],
            }
        ),
    )
    ms_unk = Microsimulation(dataset=UKMultiYearDataset(datasets=[d25, d26]))
    assert ms_unk.calculate("oa_code", 2026).tolist() == ["S00135307"]
    assert float(ms_unk.calculate("income_tax", 2026).values[0]) == pytest.approx(
        8_982.05, abs=0.5
    )

    s_post = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 50_000, 2026: 50_000},
                }
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "oa_code": {2025: "S00135307"}}},
        }
    )
    s_post.set_input("oa_code", 2026, "UNKNOWN")
    assert s_post.calculate("oa_code", 2026)[0] == "S00135307"
    assert float(s_post.calculate("income_tax", 2026)[0]) == pytest.approx(
        8_982.05, abs=0.5
    )

    # 4. Split-BRMA NI Data Zone N20000795 + explicit BELFAST preserves £676.86/mo UC cap
    s_split = Simulation(
        situation={
            "people": {
                "a1": {"age": {2025: 35}},
                "a2": {"age": {2025: 34}},
                "c1": {"age": {2025: 7}},
            },
            "benunits": {"b": {"members": ["a1", "a2", "c1"]}},
            "households": {
                "h": {
                    "members": ["a1", "a2", "c1"],
                    "oa_code": {2025: "N20000795"},
                    "brma": {2025: "BELFAST"},
                    "rent": {2025: 12_000},
                    "tenure_type": {2025: "RENT_PRIVATELY"},
                }
            },
        }
    )
    assert s_split.calculate("brma", 2025)[0] == "BELFAST"
    assert float(
        s_split.calculate("uc_housing_costs_element", "2025-05")[0]
    ) == pytest.approx(676.86, abs=0.5)

    # 5. set_input("region", 2025, "UNKNOWN") preserves explicit 2025 Scottish OA (£9,013.80)
    s_reg_unk = Simulation(
        situation={
            "people": {"p": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "oa_code": {2025: "S00135307"}}},
        }
    )
    s_reg_unk.set_input("region", 2025, "UNKNOWN")
    assert s_reg_unk.calculate("oa_code", 2025)[0] == "S00135307"
    assert float(s_reg_unk.calculate("income_tax", 2025)[0]) == pytest.approx(
        9_013.80, abs=1.0
    )

    # 6. Dataset with 2025 oa_code="" and 2026 oa_code="UNKNOWN" carries post-init 2025 edit
    d25_blank = UKSingleYearDataset(
        fiscal_year=2025,
        person=d25.person.copy(),
        benunit=d25.benunit.copy(),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "oa_code": [""],
                "region": ["LONDON"],
            }
        ),
    )
    d26_unk_lon = UKSingleYearDataset(
        fiscal_year=2026,
        person=d26.person.copy(),
        benunit=d26.benunit.copy(),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "oa_code": ["UNKNOWN"],
                "region": ["LONDON"],
            }
        ),
    )
    ms_blank_unk = Microsimulation(
        dataset=UKMultiYearDataset(datasets=[d25_blank, d26_unk_lon])
    )
    ms_blank_unk.set_input("oa_code", 2025, "S00135307")
    assert ms_blank_unk.calculate("oa_code", 2026).tolist() == ["S00135307"]
    assert float(ms_blank_unk.calculate("income_tax", 2026).values[0]) == pytest.approx(
        8_982.05, abs=0.5
    )

    # 7. Multi-household split-BRMA situation does not contaminate other households
    #    with BRMAName default MAIDSTONE and carries secondary BRMA to 2026
    s_multi_split = Simulation(
        situation={
            "people": {
                "p0": {"age": {2025: 35}},
                "p1": {"age": {2025: 35}},
            },
            "benunits": {
                "b0": {"members": ["p0"]},
                "b1": {"members": ["p1"]},
            },
            "households": {
                "h0": {
                    "members": ["p0"],
                    "region": {2025: "NORTH_EAST"},
                },
                "h1": {
                    "members": ["p1"],
                    "oa_code": {2025: "N20000795"},
                    "brma": {2025: "BELFAST"},
                },
            },
        }
    )
    assert [str(v) for v in s_multi_split.calculate("brma", 2025)] == [
        "TYNESIDE",
        "BELFAST",
    ]
    assert [str(v) for v in s_multi_split.calculate("brma", 2026)] == [
        "TYNESIDE",
        "BELFAST",
    ]

    # 8. Round-13: UK split-BRMA preserved on compatible/UNKNOWN region edits,
    #    multi-household 2026 split-BRMA does not clobber h0's 2025->2026 carry,
    #    and UK dataset loader preserves valid split-BRMA immediately and on carry.
    def _mk_split_sim(second_hh: bool = False):
        people = {
            p: {"age": {2025: n, 2026: n + 1}} for p, n in zip("abc", [35, 34, 7])
        }
        benunits = {"b0": {"members": list("abc")}}
        households = {
            "h0": {
                "members": list("abc"),
                "oa_code": {2025: "N20000795"},
                "brma": {2025: "BELFAST"},
                "rent": {2025: 12_000, 2026: 12_000},
                "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
            }
        }
        if second_hh:
            people["d"] = {"age": {2025: 35, 2026: 36}}
            benunits["b1"] = {"members": ["d"]}
            households["h1"] = {
                "members": ["d"],
                "oa_code": {2026: "N20000795"},
                "brma": {2026: "BELFAST"},
            }
        return Simulation(
            situation={"people": people, "benunits": benunits, "households": households}
        )

    for edit_year, edit_region in ((2025, "UNKNOWN"), (2026, "NORTHERN_IRELAND")):
        s_ed = _mk_split_sim()
        s_ed.set_input("region", edit_year, edit_region)
        assert s_ed.calculate("oa_code", edit_year)[0] == "N20000795"
        assert str(s_ed.calculate("brma", edit_year)[0]) == "BELFAST"
        assert float(
            s_ed.calculate("uc_housing_costs_element", f"{edit_year}-05")[0]
        ) == pytest.approx(676.86, abs=0.5)

    s_two_split = _mk_split_sim(second_hh=True)
    assert [str(v) for v in s_two_split.calculate("brma", 2026)] == [
        "BELFAST",
        "BELFAST",
    ]
    assert float(
        s_two_split.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(676.86, abs=0.5)

    def _mk_split_ds(year: int, code: str, brma: str | None = None):
        hh_dict = {
            "household_id": [1],
            "household_weight": [1.0],
            "oa_code": [code],
            "rent": [12_000.0],
            "tenure_type": ["RENT_PRIVATELY"],
        }
        if brma is not None:
            hh_dict["brma"] = [brma]
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": [1, 2, 3],
                    "person_benunit_id": [1, 1, 1],
                    "person_household_id": [1, 1, 1],
                    "age": [35, 34, 7],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(hh_dict),
        )

    ms_split = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_split_ds(2025, "N20000795", "BELFAST"),
                _mk_split_ds(2026, "UNKNOWN"),
            ]
        )
    )
    assert str(ms_split.calculate("brma", 2025).values[0]) == "BELFAST"
    assert str(ms_split.calculate("brma", 2026).values[0]) == "BELFAST"
    assert float(
        ms_split.calculate("uc_housing_costs_element", "2025-05").values[0]
    ) == pytest.approx(676.86, abs=0.5)
    assert float(
        ms_split.calculate("uc_housing_costs_element", "2026-05").values[0]
    ) == pytest.approx(676.86, abs=0.5)

    # 9. Round-14: mixed dataset split-BRMA carry + lowercase OA + read-order isolation,
    #    post-init UNKNOWN region with 2nd-hh 2026 split-BRMA, region axis on 2nd hh,
    #    flat multi-hh split-BRMA carry, and conflicting sub-year flat alias error.
    def _mk_two_hh_ds(yr: int, oa: str, brma: str | None = None, other: str = ""):
        h = {
            "household_id": [1, 2],
            "household_weight": [1.0, 1.0],
            "oa_code": [oa, other],
            "rent": [12_000.0, 12_000.0],
            "tenure_type": ["RENT_PRIVATELY", "RENT_PRIVATELY"],
        }
        if brma is not None:
            h["brma"] = [brma, "CENTRAL_LONDON" if other else "LOTHIAN"]
        return UKSingleYearDataset(
            fiscal_year=yr,
            person=pd.DataFrame(
                {
                    "person_id": [1, 2, 3, 4],
                    "person_benunit_id": [1, 1, 1, 2],
                    "person_household_id": [1, 1, 1, 2],
                    "age": [35, 34, 7, 35],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1, 2]}),
            household=pd.DataFrame(h),
        )

    for oa_in, other_in in (("N20000795", ""), ("n20000795", "E00000001")):
        ms_mix_split = Microsimulation(
            dataset=UKMultiYearDataset(
                datasets=[
                    _mk_two_hh_ds(2025, oa_in, "BELFAST", other_in),
                    _mk_two_hh_ds(2026, "UNKNOWN", other=other_in),
                ]
            )
        )
        assert str(ms_mix_split.calculate("brma", 2026).values[0]) == "BELFAST"
        assert float(
            ms_mix_split.calculate("uc_housing_costs_element", "2026-05").values[0]
        ) == pytest.approx(676.86, abs=0.5)

    s_post_two = _mk_split_sim(second_hh=True)
    s_post_two.set_input("region", 2025, "UNKNOWN")
    assert [str(v) for v in s_post_two.calculate("brma", 2026)] == [
        "BELFAST",
        "BELFAST",
    ]

    s_ax_split = Simulation(
        situation={
            "people": {
                k: {"age": {2025: a, 2026: a + 1}}
                for k, a in zip("abcd", [35, 34, 7, 35])
            },
            "benunits": {
                "b0": {"members": list("abc")},
                "b1": {"members": ["d"]},
            },
            "households": {
                "h0": {
                    "members": list("abc"),
                    "oa_code": {2025: "N20000795"},
                    "brma": {2025: "BELFAST"},
                    "rent": {2025: 12_000, 2026: 12_000},
                    "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
                },
                "h1": {"members": ["d"]},
            },
            "axes": [
                [
                    {
                        "name": "region",
                        "period": 2025,
                        "index": 1,
                        "count": 2,
                        "min": 10,
                        "max": 11,
                    }
                ]
            ],
        }
    )
    b_ax = [str(v) for v in s_ax_split.calculate("brma", 2025)]
    assert b_ax[0] == "BELFAST" and b_ax[2] == "BELFAST"

    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_uk import CountryTaxBenefitSystem

    with pytest.raises(GeographyConflictError):
        sb_conf = SimulationBuilder()
        sb_conf.set_default_period(2025)
        sb_conf.build_from_dict(
            CountryTaxBenefitSystem(),
            {
                "age": {2025: 40, 2026: 41},
                "region_code": {2026: "S99999999"},
                "region_code_oa": {"2025-01": "S99999999", "2025-05": "E12000007"},
            },
        )

    # 10. Round-15: explicit switch back to primary BRMA, OA=UNKNOWN preserving 2026 BELFAST,
    #     and direct SimulationBuilder post-init region edit consistency
    with _synthetic_split_brma() as split_oa:
        base_brma = {
            "age": {2025: 35, 2026: 36},
            "oa_code": {2025: split_oa, 2026: split_oa},
            "rent": {2025: 12_000, 2026: 12_000},
            "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
        }
        s_switch_primary = Simulation(
            situation={
                **base_brma,
                "brma": {2025: "BELFAST", 2026: "LOUGH_NEAGH_UPPER"},
            }
        )
        assert s_switch_primary.calculate("brma", 2026)[0] == "LOUGH_NEAGH_UPPER"
        assert float(
            s_switch_primary.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(421.10, abs=0.5)

        s_unk_keep_belfast = Simulation(
            situation={**base_brma, "brma": {2026: "BELFAST"}}
        )
        s_unk_keep_belfast.set_input("oa_code", 2026, "UNKNOWN")
        assert s_unk_keep_belfast.calculate("brma", 2026)[0] == "BELFAST"
        assert float(
            s_unk_keep_belfast.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(605.47, abs=0.5)

    tbs_uk = CountryTaxBenefitSystem()
    for warm in (False, True):
        sb_uk = SimulationBuilder()
        sb_uk.set_default_period(2025)
        s_direct = sb_uk.build_from_dict(
            tbs_uk,
            {
                "age": {2025: 35},
                "oa_code": {2025: "E00000001"},
                "employment_income": {2025: 50_000},
            },
        )
        if warm:
            s_direct.calculate("income_tax", 2025)
        s_direct.set_input("region", 2025, "SCOTLAND")
        assert str(s_direct.calculate("oa_code", 2025)[0]).startswith("S")
        assert float(s_direct.calculate("income_tax", 2025)[0]) == pytest.approx(
            9_013.80, abs=1.0
        )

    # 11. Round-16: compatible edit keeps explicit 2026 primary BRMA, reused SimulationBuilder
    #     preserves joint resolution, and student-loan uprating derives region from oa_code
    with _synthetic_split_brma():
        s_keep_prim = Simulation(
            situation={
                **base_brma,
                "brma": {2025: "BELFAST", 2026: "LOUGH_NEAGH_UPPER"},
            }
        )
        s_keep_prim.set_input("region", 2026, "NORTHERN_IRELAND")
        assert float(
            s_keep_prim.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(421.10, abs=0.5)

    old_sim = SimulationBuilder().build_from_dict(
        tbs_uk, {"age": {2026: 35}, "oa_code": {2026: "E00000001"}}
    )
    reused_sim = SimulationBuilder().build_from_dict(
        tbs_uk,
        {
            "age": {2026: 35},
            "brma": {2026: "BELFAST"},
            "oa_code": {2026: "N20000795"},
            "rent": {2026: 12_000},
            "tenure_type": {2026: "RENT_PRIVATELY"},
        },
        simulation=old_sim,
    )
    assert float(
        reused_sim.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(605.47, abs=0.5)

    sl_person = pd.DataFrame(
        {
            "person_id": [1],
            "person_benunit_id": [1],
            "person_household_id": [1],
            "age": [21],
            "highest_education": ["TERTIARY"],
            "student_loan_plan": ["NONE"],
            "student_loan_repayments": [0.0],
            "would_claim_student_loan": [True],
            "employment_income": [50_000.0],
        }
    )
    for sl_geo in ({}, {"region": ["LONDON"]}):
        ms_sl = Microsimulation(
            dataset=UKSingleYearDataset(
                fiscal_year=2025,
                person=sl_person.copy(),
                benunit=pd.DataFrame({"benunit_id": [1]}),
                household=pd.DataFrame(
                    {
                        "household_id": [1],
                        "household_weight": [1.0],
                        "oa_code": ["S00135307"],
                        "council_tax": [1000.0],
                        "rent": [12_000.0],
                        "tenure_type": ["RENT_PRIVATELY"],
                        **sl_geo,
                    }
                ),
            )
        )
        assert str(ms_sl.calculate("region", 2026).iloc[0]) == "SCOTLAND"
        assert str(ms_sl.calculate("student_loan_plan", 2026).iloc[0]) == "NONE"
        assert float(ms_sl.calculate("student_loan_repayment", 2026).iloc[0]) == 0.0


def test_uk_round17_builder_reuse_failed_reuse_and_split_brma_inferred_carry():
    from copy import deepcopy
    from policyengine_core.errors import VariableNotFoundError
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_uk import CountryTaxBenefitSystem

    tbs = CountryTaxBenefitSystem()

    def _build(data, reuse=None):
        return SimulationBuilder().build_from_dict(tbs, data, simulation=reuse)

    # 1. Builder reuse clears stale _inferred_geo_slots so explicit 2026 Scotland survives 2025 Wales edit
    data = {
        "age": {2025: 35, 2026: 36},
        "employment_income": {2026: 50_000},
        "oa_code": {2025: "E00000001", 2026: "S00135307"},
    }
    initial = deepcopy(data)
    initial["oa_code"][2026] = ""
    sim_reused = _build(data, _build(initial))
    sim_reused.set_input("region", 2025, "WALES")
    assert str(sim_reused.calculate("oa_code", 2026)[0]) == "S00135307"
    assert float(sim_reused.calculate("income_tax", 2026)[0]) == pytest.approx(
        8_982.05, abs=1.0
    )

    # 2. Failed builder reuse restores _uk_geo_post_init_ready so later edits still sync
    sim_fail = _build(
        {
            "age": {2025: 35},
            "oa_code": {2025: "E00000001"},
            "rent": {2025: 12_000},
            "tenure_type": {2025: "RENT_PRIVATELY"},
        }
    )
    with pytest.raises(VariableNotFoundError):
        _build({"not_a_real_variable": {2025: 1}}, sim_fail)
    sim_fail.set_input("region", 2025, "SCOTLAND")
    assert str(sim_fail.calculate("oa_code", 2025)[0]) == "S00135307"
    assert float(
        sim_fail.calculate("uc_housing_costs_element", "2025-05")[0]
    ) == pytest.approx(475.0, abs=0.5)

    # 3. Synthesized 2026 BRMA for h0 (triggered by h1's explicit 2026 split BRMA)
    #    must not override h0's post-init 2025 BELFAST BRMA carry into 2026
    with _synthetic_split_brma() as split_oa:
        sit = {
            "people": {f"p{i}": {"age": {2025: 35, 2026: 36}} for i in range(2)},
            "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(2)},
            "households": {
                "h0": {
                    "members": ["p0"],
                    "oa_code": {2025: split_oa},
                    "brma": {2025: "LOUGH_NEAGH_UPPER"},
                    "rent": {2025: 12_000, 2026: 12_000},
                    "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
                },
                "h1": {
                    "members": ["p1"],
                    "oa_code": {2026: split_oa},
                    "brma": {2026: "BELFAST"},
                    "rent": {2025: 12_000, 2026: 12_000},
                    "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
                },
            },
        }
        sim_brma = Simulation(situation=sit)
        sim_brma.set_input("brma", 2025, ["BELFAST", "CENTRAL_LONDON"])
        assert str(sim_brma.calculate("brma", 2026)[0]) == "BELFAST"
        assert float(
            sim_brma.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(605.47, abs=0.5)


def test_uk_round18_rejected_reuse_valid_reuse_repeat_oa_brma_and_uprating():
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_uk import CountryTaxBenefitSystem
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system

    # 1. Rejected flat builder reuse does not mutate the existing simulation
    sim = SimulationBuilder().build_from_dict(
        system,
        {
            "age": {2025: 35},
            "employment_income": {2025: 60_000},
            "oa_code": {2025: "E00000001"},
        },
    )
    with pytest.raises(GeographyConflictError):
        SimulationBuilder().build_from_dict(
            system,
            {
                "age": {2025: 35},
                "oa_code": {2025: "S00135307"},
                "region": {2025: "WALES"},
            },
            simulation=sim,
        )
    assert str(sim.calculate("oa_code", 2025)[0]) == "E00000001"
    assert str(sim.calculate("region", 2025).decode_to_str()[0]) == "LONDON"

    # 2. Valid builder reuse replaces prior inferred OA & cached region cleanly
    tbs = CountryTaxBenefitSystem()
    s_reuse = SimulationBuilder().build_from_dict(
        tbs, {"age": {2025: 35}, "region": {2025: "LONDON"}}
    )
    s_reuse = SimulationBuilder().build_from_dict(
        tbs, {"age": {2025: 35}, "region": {2025: "SCOTLAND"}}, simulation=s_reuse
    )
    assert str(s_reuse.calculate("oa_code", 2025)[0]) == "S00135307"
    assert str(s_reuse.calculate("region", 2025).decode_to_str()[0]) == "SCOTLAND"

    # 3. Repeating same OA in 2026 carries 2025 BELFAST BRMA edit; vector [None, "BELFAST"] preserves h0
    with _synthetic_split_brma() as split_oa:
        sit = {
            "people": {f"p{i}": {"age": {2025: 35, 2026: 36}} for i in range(2)},
            "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(2)},
            "households": {
                "h0": {
                    "members": ["p0"],
                    "oa_code": {2025: split_oa, 2026: split_oa},
                    "brma": {2025: "LOUGH_NEAGH_UPPER"},
                    "rent": {2025: 12_000, 2026: 12_000},
                    "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
                },
                "h1": {
                    "members": ["p1"],
                    "oa_code": {2026: split_oa},
                    "brma": {2026: "BELFAST"},
                    "rent": {2025: 12_000, 2026: 12_000},
                    "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
                },
            },
        }
        sim_rep = Simulation(situation=sit)
        sim_rep.set_input("brma", 2025, ["BELFAST", "CENTRAL_LONDON"])
        assert str(sim_rep.calculate("brma", 2026)[0]) == "BELFAST"
        assert float(
            sim_rep.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(605.47, abs=0.5)

        sit_vec = {
            "people": {f"p{i}": {"age": {2025: 35, 2026: 36}} for i in range(2)},
            "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(2)},
            "households": {
                "h0": {
                    "members": ["p0"],
                    "oa_code": {2025: split_oa},
                    "brma": {2025: "BELFAST"},
                    "rent": {2025: 12_000, 2026: 12_000},
                    "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
                },
                "h1": {
                    "members": ["p1"],
                    "oa_code": {2025: split_oa},
                    "brma": {2025: "LOUGH_NEAGH_UPPER"},
                    "rent": {2025: 12_000, 2026: 12_000},
                    "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
                },
            },
        }
        sim_vec = Simulation(situation=sit_vec)
        sim_vec.set_input("brma", 2026, [None, "BELFAST"])
        assert sim_vec.calculate("brma", 2026).tolist() == ["BELFAST", "BELFAST"]
        assert float(
            sim_vec.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(605.47, abs=0.5)

    # 4. UK uprating carries prior-year NI OA for blank 2026 OA
    def _mk_ds(year, oa):
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                dict(
                    person_id=[1],
                    person_benunit_id=[1],
                    person_household_id=[1],
                    age=[40],
                    council_tax_benefit_reported=[600.0],
                )
            ),
            benunit=pd.DataFrame(dict(benunit_id=[1])),
            household=pd.DataFrame(
                dict(
                    household_id=[1],
                    household_weight=[1.0],
                    oa_code=[oa],
                    council_tax=[2000.0],
                    water_and_sewerage_charges=[700.0],
                    rent=[20_000.0],
                    tenure_type=["RENT_PRIVATELY"],
                )
            ),
        )

    data_blank = UKMultiYearDataset(
        datasets=[_mk_ds(2025, "N20000795"), _mk_ds(2026, "")]
    )
    ms_up = Microsimulation(dataset=apply_uprating(data_blank, system.parameters))
    assert str(ms_up.calculate("oa_code", 2026).iloc[0]) == "N20000795"
    assert str(ms_up.calculate("region", 2026).iloc[0]) == "NORTHERN_IRELAND"
    assert float(ms_up.calculate("council_tax", 2026).iloc[0]) == pytest.approx(
        2000.0, abs=0.5
    )
    assert float(
        ms_up.calculate("council_tax_benefit_reported", 2026).iloc[0]
    ) == pytest.approx(600.0, abs=0.5)


def test_uk_round19_student_loan_uprating_reordered_rows_nested_reuse_and_same_year_brma_none():
    """Round-19 regressions:
    1. Student-loan uprating uses carried OA when 2026 oa_code is blank.
    2. Uprating OA carry keys on household_id rather than positional row order.
    3. Valid nested rebuild succeeds after a prior calculation on the same simulation.
    4. Core-rejected flat rebuild preserves existing OA/region.
    5. Same-year set_input('brma', 2025, [None, 'BELFAST']) preserves h0's split-BRMA.
    """
    import pandas as pd
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_uk import Microsimulation, Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system

    def _project(ids, old_oa, new_oa):
        def _year(y, rows, oa):
            return UKSingleYearDataset(
                fiscal_year=y,
                person=pd.DataFrame(
                    dict(
                        person_id=rows,
                        person_benunit_id=rows,
                        person_household_id=rows,
                        age=32,
                        highest_education="TERTIARY",
                        student_loan_plan="NONE",
                        student_loan_repayments=0.0,
                        would_claim_student_loan=True,
                        employment_income=50_000.0,
                    )
                ),
                benunit=pd.DataFrame(dict(benunit_id=rows)),
                household=pd.DataFrame(
                    dict(
                        household_id=rows,
                        household_weight=1.0,
                        oa_code=oa,
                        council_tax=2000.0,
                        rent=0.0,
                        tenure_type="OWNED_OUTRIGHT",
                    )
                ),
            )

        return apply_uprating(
            UKMultiYearDataset(
                datasets=[_year(2025, sorted(ids), old_oa), _year(2026, ids, new_oa)]
            ),
            system.parameters,
        )

    # 1. Student-loan uprating with blank 2026 OA matches explicit 2026 OA
    ms_sl = Microsimulation(dataset=_project([1], ["S00135307"], [""]))
    assert str(ms_sl.calculate("region", 2026).iloc[0]) == "SCOTLAND"
    assert str(ms_sl.calculate("student_loan_plan", 2026).iloc[0]) == "PLAN_4"
    assert float(
        ms_sl.calculate("student_loan_repayment", 2026).iloc[0]
    ) == pytest.approx(1626.30, abs=1.0)

    # 2. Reordered household_id rows preserve per-household council tax uprating
    ct_fwd = _project([1, 2], ["S00135307", "N20000795"], ["", ""])[
        2026
    ].household.set_index("household_id")["council_tax"]
    ct_rev = _project([2, 1], ["S00135307", "N20000795"], ["", ""])[
        2026
    ].household.set_index("household_id")["council_tax"]
    assert float(ct_rev.loc[1]) == pytest.approx(float(ct_fwd.loc[1]), abs=1e-4)
    assert float(ct_rev.loc[2]) == pytest.approx(2000.0, abs=1e-4)

    # 3. Valid nested rebuild succeeds after prior income_tax calculation
    def _nested(region):
        return {
            "people": {"p": {"age": {2025: 35}, "employment_income": {2025: 60_000}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {2025: region}}},
        }

    s_nest = SimulationBuilder().build_from_dict(system, _nested("SCOTLAND"))
    s_nest.calculate("income_tax", 2025)
    s_rebuilt = SimulationBuilder().build_from_dict(
        system, _nested("LONDON"), simulation=s_nest
    )
    assert str(s_rebuilt.calculate("region", 2025).decode_to_str()[0]) == "LONDON"
    assert str(s_rebuilt.calculate("oa_code", 2025)[0]) == "E00000001"

    # 4. Rejected flat rebuild preserves existing Scottish OA and region
    s_flat = SimulationBuilder().build_from_dict(
        system, {"age": {2025: 35}, "region": {2025: "SCOTLAND"}}
    )
    oa_before = str(s_flat.calculate("oa_code", 2025)[0])
    with pytest.raises(ValueError):
        SimulationBuilder().build_from_dict(
            system, {"age": {2025: "not-a-number"}}, simulation=s_flat
        )
    assert str(s_flat.calculate("oa_code", 2025)[0]) == oa_before
    assert str(s_flat.calculate("region", 2025).decode_to_str()[0]) == "SCOTLAND"

    # 5. Same-year set_input('brma', 2025, [None, 'BELFAST']) preserves h0's BELFAST
    with _synthetic_split_brma() as split_oa:
        s_brma = Simulation(
            situation={
                "people": {f"p{i}": {"age": {2025: 35}} for i in (0, 1)},
                "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in (0, 1)},
                "households": {
                    f"h{i}": {
                        "members": [f"p{i}"],
                        "oa_code": {2025: split_oa},
                        "brma": {2025: b},
                        "rent": {2025: 12_000},
                        "tenure_type": {2025: "RENT_PRIVATELY"},
                    }
                    for i, b in enumerate(("BELFAST", "LOUGH_NEAGH_UPPER"))
                },
            }
        )
        s_brma.set_input("brma", 2025, [None, "BELFAST"])
        assert s_brma.calculate("brma", 2025).tolist() == ["BELFAST", "BELFAST"]
        assert float(
            s_brma.calculate("uc_housing_costs_element", "2025-05")[0]
        ) == pytest.approx(605.47, abs=0.5)


def test_uk_round20_transactional_rebuild_reordered_bills_repeated_brma_and_subsample_brma():
    """Round-20 regressions:
    1. Rejected 2-row rebuild preserves 1-row Scotland OA & wages.
    2. Successful Scotland -> London nested rebuild clears stale cached income_tax.
    3. Reordered household_ids preserve distinct per-household council tax bills.
    4. Repeating set_input('brma', 2025, [None, 'BELFAST']) twice preserves h0 BELFAST.
    5. Subsampling remaps _inferred_brma_slots so retained explicit BELFAST survives region edit.
    """
    import pandas as pd
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_uk import Microsimulation, Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system

    # 1. Rejected 2-row rebuild preserves 1-row Scotland
    s1 = SimulationBuilder().build_from_dict(
        system,
        {
            "age": {2025: 35},
            "employment_income": {2025: 50_000},
            "region": {2025: "SCOTLAND"},
        },
    )
    oa_before = s1.calculate("oa_code", 2025).tolist()
    with pytest.raises(ValueError):
        SimulationBuilder().build_from_dict(
            system,
            {
                "employment_income": {2025: [100_000, 25_000]},
                "age": {2025: "not-a-number"},
            },
            simulation=s1,
        )
    assert s1.calculate("oa_code", 2025).tolist() == oa_before
    assert s1.calculate("employment_income", 2025).tolist() == [50_000.0]

    # 2. Successful Scotland -> London nested rebuild matches fresh London income_tax
    def _nested(region):
        return {
            "people": {"p": {"age": {2025: 35}, "employment_income": {2025: 60_000}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {2025: region}}},
        }

    s2 = SimulationBuilder().build_from_dict(system, _nested("SCOTLAND"))
    scot_tax = float(s2.calculate("income_tax", 2025)[0])
    SimulationBuilder().build_from_dict(system, _nested("LONDON"), simulation=s2)
    fresh_tax = float(
        SimulationBuilder()
        .build_from_dict(system, _nested("LONDON"))
        .calculate("income_tax", 2025)[0]
    )
    assert float(s2.calculate("income_tax", 2025)[0]) == pytest.approx(
        fresh_tax, abs=1e-4
    )
    assert abs(fresh_tax - scot_tax) > 100.0

    # 3. Reordered household_ids with unequal bills preserve per-household council tax
    def _project_diff(ids):
        def _yr(y, rows, oa, ct):
            return UKSingleYearDataset(
                fiscal_year=y,
                person=pd.DataFrame(
                    dict(
                        person_id=rows,
                        person_benunit_id=rows,
                        person_household_id=rows,
                        age=32,
                    )
                ),
                benunit=pd.DataFrame(dict(benunit_id=rows)),
                household=pd.DataFrame(
                    dict(
                        household_id=rows,
                        household_weight=1.0,
                        oa_code=oa,
                        council_tax=ct,
                        rent=0.0,
                        tenure_type="OWNED_OUTRIGHT",
                    )
                ),
            )

        return apply_uprating(
            UKMultiYearDataset(
                datasets=[
                    _yr(2025, [1, 2], ["S00135307", "N20000795"], [2400.0, 0.0]),
                    _yr(
                        2026,
                        ids,
                        ["", ""],
                        [2400.0, 0.0] if ids == [1, 2] else [0.0, 2400.0],
                    ),
                ]
            ),
            system.parameters,
        )

    fwd = _project_diff([1, 2])[2026].household.set_index("household_id")["council_tax"]
    rev = _project_diff([2, 1])[2026].household.set_index("household_id")["council_tax"]
    assert float(rev.loc[1]) == pytest.approx(float(fwd.loc[1]), abs=1e-4)
    assert float(rev.loc[2]) == pytest.approx(0.0, abs=1e-4)

    # 4. Repeating set_input('brma', 2025, [None, 'BELFAST']) twice preserves h0
    with _synthetic_split_brma() as split_oa:
        s_rep = Simulation(
            situation={
                "people": {f"p{i}": {"age": {2025: 35}} for i in (0, 1)},
                "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in (0, 1)},
                "households": {
                    f"h{i}": {
                        "members": [f"p{i}"],
                        "oa_code": {2025: split_oa},
                        "brma": {2025: b},
                        "rent": {2025: 12_000},
                        "tenure_type": {2025: "RENT_PRIVATELY"},
                    }
                    for i, b in enumerate(("BELFAST", "LOUGH_NEAGH_UPPER"))
                },
            }
        )
        s_rep.set_input("brma", 2025, [None, "BELFAST"])
        s_rep.set_input("brma", 2025, [None, "BELFAST"])
        assert s_rep.calculate("brma", 2025).tolist() == ["BELFAST", "BELFAST"]
        assert float(
            s_rep.calculate("uc_housing_costs_element", "2025-05")[0]
        ) == pytest.approx(605.47, abs=0.5)

        # 5. Subsampling remaps _inferred_brma_slots
        ds_sub = UKSingleYearDataset(
            fiscal_year=2025,
            person=pd.DataFrame(
                dict(
                    person_id=[1, 2],
                    person_benunit_id=[1, 2],
                    person_household_id=[1, 2],
                    age=[35, 35],
                )
            ),
            benunit=pd.DataFrame(dict(benunit_id=[1, 2])),
            household=pd.DataFrame(
                dict(
                    household_id=[1, 2],
                    household_weight=[0.0, 1.0],
                    oa_code=[split_oa, split_oa],
                    council_tax=[0.0, 0.0],
                    rent=[12_000.0, 12_000.0],
                    tenure_type=["RENT_PRIVATELY", "RENT_PRIVATELY"],
                )
            ),
        )
        ms_sub = Microsimulation(dataset=ds_sub)
        ms_sub.set_input("brma", 2025, [None, "BELFAST"])
        ms_sub.subsample(1, time_period=2025)
        ms_sub.set_input("region", 2025, ["NORTHERN_IRELAND"])
        assert ms_sub.calculate("brma", 2025).tolist() == ["BELFAST"]
        assert float(
            ms_sub.calculate("uc_housing_costs_element", "2025-05").iloc[0]
        ) == pytest.approx(605.47, abs=0.5)


def test_uk_round21_public_rebuild_partial_provenance_person_alignment_draw_validation_and_excise():
    """Round-21 regressions:
    1. Rejected build_from_situation leaves original Scottish population & taxes intact.
    2. Partial 2026 region edit preserves untouched h0's inferred carry-forward provenance.
    3. Microsimulation loader aligns reversed 2026 person rows by person_id.
    4. Staged flat rebuild preserves UK Simulation.set_input StoredDrawError validation.
    5. excise.fiscal_year_segments unwraps traced parameter node proxies cleanly.
    """
    import pandas as pd
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_uk import Microsimulation, Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system
    from policyengine_uk.utils.excise import fiscal_year_segments
    from policyengine_uk.utils.oa_resolver import GeographyConflictError
    from policyengine_uk.utils.stored_draws import StoredDrawError

    # 1. Rejected build_from_situation preserves prior population
    s5 = Simulation(
        situation={
            "people": {"p": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {2025: "SCOTLAND"}}},
        }
    )
    tax_before = float(s5.calculate("income_tax", 2025)[0])
    with pytest.raises(GeographyConflictError):
        s5.build_from_situation(
            {
                "people": {"p0": {"age": {2025: 35}}, "p1": {"age": {2025: 35}}},
                "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
                "households": {
                    "h0": {
                        "members": ["p0"],
                        "region": {2025: "LONDON"},
                        "oa_code": {2025: "S00135307"},
                    },
                    "h1": {"members": ["p1"], "region": {2025: "LONDON"}},
                },
            }
        )
    assert s5.household.count == 1
    assert float(s5.calculate("income_tax", 2025)[0]) == pytest.approx(tax_before)

    # 2. Partial 2026 edit preserves untouched h0 inferred provenance
    s6 = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {2025: 35, 2026: 36},
                    "employment_income": {2026: 50_000},
                },
                "p1": {
                    "age": {2025: 35, 2026: 36},
                    "employment_income": {2026: 50_000},
                },
            },
            "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "region": {2025: "LONDON"}},
                "h1": {"members": ["p1"], "region": {2025: "WALES", 2026: "LONDON"}},
            },
        }
    )
    s6.set_input("region", 2026, [None, "WALES"])
    s6.set_input("region", 2025, ["SCOTLAND", "WALES"])
    assert float(s6.calculate("income_tax", 2026)[0]) == pytest.approx(8982.05, abs=1.0)

    # 3. Microsimulation loader aligns reversed 2026 person rows by person_id
    def _mk_ds(y, order, oa, ct, ctb):
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(
                dict(
                    person_id=order,
                    person_benunit_id=order,
                    person_household_id=order,
                    age=[35, 35],
                    council_tax_benefit_reported=ctb,
                )
            ),
            benunit=pd.DataFrame(dict(benunit_id=order)),
            household=pd.DataFrame(
                dict(
                    household_id=order,
                    household_weight=[1.0, 1.0],
                    oa_code=oa,
                    council_tax=ct,
                    rent=[0.0, 0.0],
                    tenure_type=["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                )
            ),
        )

    d_fwd = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_ds(
                    2025,
                    [1, 2],
                    ["S00135307", "N20000795"],
                    [2000.0, 1000.0],
                    [900.0, 100.0],
                ),
                _mk_ds(2026, [1, 2], ["", ""], [2000.0, 1000.0], [900.0, 100.0]),
            ]
        ),
        system.parameters,
    )
    d_rev = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_ds(
                    2025,
                    [1, 2],
                    ["S00135307", "N20000795"],
                    [2000.0, 1000.0],
                    [900.0, 100.0],
                ),
                _mk_ds(2026, [2, 1], ["", ""], [1000.0, 2000.0], [100.0, 900.0]),
            ]
        ),
        system.parameters,
    )
    ms_fwd = Microsimulation(dataset=d_fwd)
    ms_rev = Microsimulation(dataset=d_rev)
    assert ms_rev.calculate("council_tax_less_benefit", 2026).tolist() == pytest.approx(
        ms_fwd.calculate("council_tax_less_benefit", 2026).tolist(), abs=1e-4
    )

    # 4. Staged flat rebuild enforces StoredDrawError validation
    s8 = Simulation(
        situation={
            "people": {
                "p0": {"age": {2025: 35}, "would_claim_student_loan": {2025: False}},
                "p1": {"age": {2025: 35}, "would_claim_student_loan": {2025: False}},
            },
            "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
            "households": {"h0": {"members": ["p0"]}, "h1": {"members": ["p1"]}},
        }
    )
    with pytest.raises(StoredDrawError):
        SimulationBuilder().build_from_dict(
            system,
            {"would_claim_student_loan": {2025: [None, "False"]}},
            simulation=s8,
        )

    # 5. excise.fiscal_year_segments handles traced parameter node proxies
    class _TracedProxy:
        def __init__(self, parameter_node):
            self.parameter_node = parameter_node

        @property
        def children(self):
            return {k: _TracedProxy(v) for k, v in self.parameter_node.children.items()}

    node = system.parameters.gov.hmrc.fuel_duty
    assert len(list(fiscal_year_segments(_TracedProxy(node), 2025))) == len(
        list(fiscal_year_segments(node, 2025))
    )


def test_uk_round22_partial_oa_none_reordered_freeze_reformed_baseline_and_tbs_binding():
    """Round-22 regressions:
    1. set_input('oa_code', 2025, [None, 'E00000001']) preserves h0's Scottish OA and tax.
    2. no_economic_assumptions aligns reversed 2026 person rows before freezing wages.
    3. Rebuilding a reformed Scottish simulation to Wales refreshes baseline to Wales.
    4. tax_benefit_system.simulation stays bound to the live simulation after rebuild.
    """
    import pandas as pd
    from policyengine_core.reforms import Reform
    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.scenarios import no_economic_assumptions

    # 1. Partial OA edit preserves untouched Scottish row
    s4 = Simulation(
        situation={
            "people": {
                "p0": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                "p1": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
            },
            "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "oa_code": {2025: "S00135307"}},
                "h1": {"members": ["p1"], "oa_code": {2025: "W00000001"}},
            },
        }
    )
    tax_scot = float(s4.calculate("income_tax", 2025)[0])
    s4.set_input("oa_code", 2025, [None, "E00000001"])
    assert s4.calculate("oa_code", 2025).tolist() == ["S00135307", "E00000001"]
    assert float(s4.calculate("income_tax", 2025)[0]) == pytest.approx(tax_scot)

    # 2. no_economic_assumptions aligns reversed 2026 person rows before freeze
    def _mk_ds(y, order, wages):
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(
                dict(
                    person_id=order,
                    person_benunit_id=order,
                    person_household_id=order,
                    age=[35, 35],
                    employment_income=wages,
                )
            ),
            benunit=pd.DataFrame(dict(benunit_id=order)),
            household=pd.DataFrame(
                dict(
                    household_id=order,
                    household_weight=[1.0, 1.0],
                    oa_code=["S00135307", "W00000001"],
                    council_tax=[0.0, 0.0],
                    rent=[0.0, 0.0],
                    tenure_type=["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                )
            ),
        )

    d_rev = UKMultiYearDataset(
        datasets=[
            _mk_ds(2025, [1, 2], [20_000.0, 50_000.0]),
            _mk_ds(2026, [2, 1], [55_000.0, 22_000.0]),
        ]
    )
    s5 = Simulation(dataset=d_rev, scenario=no_economic_assumptions)
    assert s5.calculate("employment_income", 2026).tolist() == [20_000.0, 50_000.0]

    # 3. Rebuilding a reformed simulation refreshes baseline to Wales
    def _sit(region):
        return {
            "people": {"p": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {2025: region}}},
        }

    s6 = Simulation(
        reform={
            "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
                "2025-01-01": 14000
            }
        },
        situation=_sit("SCOTLAND"),
    )
    s6.build_from_situation(_sit("WALES"))
    fresh_wales = float(
        Simulation(situation=_sit("WALES")).calculate("income_tax", 2025)[0]
    )
    assert float(s6.baseline.calculate("income_tax", 2025)[0]) == pytest.approx(
        fresh_wales, abs=1e-4
    )

    # 4. tax_benefit_system.simulation stays bound to live sim after rebuild
    s7 = Simulation(
        situation={
            "people": {"p": {"age": {2025: 35}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
        }
    )
    s7.build_from_situation(
        {
            "people": {"p": {"age": {2025: 40}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
        }
    )

    class _UpdateAge(Reform):
        def apply(self):
            self.simulation.set_input("age", 2025, [55])

    s7.tax_benefit_system.apply_reform_set(_UpdateAge)
    assert float(s7.calculate("age", 2025)[0]) == 55.0
    assert s7.tax_benefit_system.simulation is s7


def test_uk_round23_partial_legacy_edit_dataset_to_sit_baseline_and_filter_dataset():
    """Round-23 UK regressions:
    1. Partial set_input('oa_code', 2025, ['W00000001', None]) preserves legacy Scottish row 1.
    2. Dataset-to-situation rebuild clears built_from_dataset on baseline so CTR=1500.
    3. filter_dataset carries carried OA S00135307 into extracted 2026 dataset.
    """
    import pandas as pd
    from policyengine_uk import Microsimulation, Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.filter_dataset import filter_dataset

    # 1. Partial OA edit preserves untouched legacy Scottish row
    ds_partial = UKSingleYearDataset(
        fiscal_year=2025,
        person=pd.DataFrame(
            dict(
                person_id=[1, 2],
                person_benunit_id=[1, 2],
                person_household_id=[1, 2],
                age=[35, 35],
                employment_income=[50_000.0, 50_000.0],
            )
        ),
        benunit=pd.DataFrame(dict(benunit_id=[1, 2])),
        household=pd.DataFrame(
            dict(
                household_id=[1, 2],
                household_weight=[1.0, 1.0],
                oa_code=["E00000001", ""],
                region=["LONDON", "SCOTLAND"],
                council_tax=[0.0, 0.0],
                rent=[0.0, 0.0],
                tenure_type=["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
            )
        ),
    )
    s_part = Simulation(dataset=ds_partial)
    scot_before = float(s_part.calculate("income_tax", 2025)[1])
    s_part.set_input("oa_code", 2025, ["W00000001", None])
    assert float(s_part.calculate("income_tax", 2025)[1]) == pytest.approx(
        scot_before, abs=1e-4
    )
    assert scot_before == pytest.approx(9013.80, abs=1.0)

    # 2. Dataset-to-situation rebuild clears built_from_dataset on baseline (CTR=1500)
    ds_base = UKSingleYearDataset(
        fiscal_year=2025,
        person=pd.DataFrame(
            dict(
                person_id=[1],
                person_benunit_id=[1],
                person_household_id=[1],
                age=[35],
                employment_income=[50_000.0],
            )
        ),
        benunit=pd.DataFrame(dict(benunit_id=[1])),
        household=pd.DataFrame(
            dict(
                household_id=[1],
                household_weight=[1.0],
                oa_code=["E00000001"],
                council_tax=[1500.0],
                rent=[0.0],
                tenure_type=["OWNED_OUTRIGHT"],
            )
        ),
    )
    s_reb = Simulation(
        dataset=ds_base,
        reform={
            "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
                "2025-01-01": 14000
            }
        },
    )
    sit_ctr = {
        "people": {"p": {"age": {2025: 35}}},
        "benunits": {"b": {"members": ["p"]}},
        "households": {
            "h": {
                "members": ["p"],
                "oa_code": {2025: "S00135307"},
                "council_tax": {2025: 1500},
            }
        },
    }
    s_reb.build_from_situation(sit_ctr)
    assert s_reb.built_from_dataset is False
    assert s_reb.baseline.built_from_dataset is False
    assert float(
        s_reb.baseline.calculate("council_tax_benefit", 2025)[0]
    ) == pytest.approx(1500.0, abs=1.0)
    assert float(s_reb.calculate("council_tax_benefit", 2025)[0]) == pytest.approx(
        1500.0, abs=1.0
    )

    # 3. filter_dataset carries carried OA into extracted 2026 single-year dataset
    def _yr_ds(y, oa):
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(
                dict(
                    person_id=[1],
                    person_benunit_id=[1],
                    person_household_id=[1],
                    age=[35],
                    employment_income=[50_000.0],
                )
            ),
            benunit=pd.DataFrame(dict(benunit_id=[1])),
            household=pd.DataFrame(
                dict(
                    household_id=[1],
                    household_weight=[1.0],
                    oa_code=[oa],
                    council_tax=[0.0],
                    rent=[0.0],
                    tenure_type=["OWNED_OUTRIGHT"],
                )
            ),
        )

    ms_multi = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[_yr_ds(2025, "S00135307"), _yr_ds(2026, "")]
        )
    )
    full_tax = float(ms_multi.calculate("income_tax", 2026).iloc[0])
    extracted = filter_dataset(ms_multi, household_id=1, year=2026)
    ms_extracted = Microsimulation(dataset=UKMultiYearDataset(datasets=[extracted]))
    extracted_tax = float(ms_extracted.calculate("income_tax", 2026).iloc[0])
    assert extracted_tax == pytest.approx(full_tax, abs=1e-4)
    assert extracted_tax == pytest.approx(8982.05, abs=1.0)


def test_uk_round24_untouched_renter_brma_filter_unknown_and_from_simulation_oa():
    """Round-24 UK regressions:
    1. Partial OA edit preserves untouched legacy Scottish private renter's Lothian BRMA (£750 May UC).
    2. filter_dataset prefers simulation's effective OA over raw 'UNKNOWN' and pre-edit OA.
    3. UKSingleYearDataset.from_simulation exports an OA added post-init to a legacy dataset.
    """
    import pandas as pd
    from policyengine_uk import Microsimulation, Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.filter_dataset import filter_dataset

    # 1. Partial OA edit preserves untouched legacy Scottish private renter (£750 May UC)
    ds_rent = UKSingleYearDataset(
        fiscal_year=2025,
        person=pd.DataFrame(
            dict(
                person_id=[1, 2],
                person_benunit_id=[1, 2],
                person_household_id=[1, 2],
                age=[35, 35],
                employment_income=[0.0, 0.0],
            )
        ),
        benunit=pd.DataFrame(dict(benunit_id=[1, 2])),
        household=pd.DataFrame(
            dict(
                household_id=[1, 2],
                household_weight=[1.0, 1.0],
                oa_code=["E00000001", ""],
                region=["LONDON", "SCOTLAND"],
                council_tax=[0.0, 0.0],
                rent=[24_000.0, 24_000.0],
                tenure_type=["RENT_PRIVATELY", "RENT_PRIVATELY"],
            )
        ),
    )
    s_rent = Simulation(dataset=ds_rent)
    uc_before = float(s_rent.calculate("uc_housing_costs_element", "2025-05")[1])
    s_rent.set_input("oa_code", 2025, ["W00000001", None])
    uc_after = float(s_rent.calculate("uc_housing_costs_element", "2025-05")[1])
    assert uc_after == pytest.approx(uc_before, abs=1e-4)
    assert uc_before == pytest.approx(750.0, abs=1.0)

    # 2. filter_dataset overrides raw 'UNKNOWN' and pre-edit OA with sim's effective OA
    def _yr_ds(y, oa):
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(
                dict(
                    person_id=[1],
                    person_benunit_id=[1],
                    person_household_id=[1],
                    age=[35],
                    employment_income=[50_000.0],
                )
            ),
            benunit=pd.DataFrame(dict(benunit_id=[1])),
            household=pd.DataFrame(
                dict(
                    household_id=[1],
                    household_weight=[1.0],
                    oa_code=[oa],
                    council_tax=[0.0],
                    rent=[0.0],
                    tenure_type=["OWNED_OUTRIGHT"],
                )
            ),
        )

    ms_unk = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[_yr_ds(2025, "S00135307"), _yr_ds(2026, "UNKNOWN")]
        )
    )
    ex_unk = filter_dataset(ms_unk, household_id=1, year=2026)
    ms_ex_unk = Microsimulation(dataset=UKMultiYearDataset(datasets=[ex_unk]))
    assert float(ms_ex_unk.calculate("income_tax", 2026).iloc[0]) == pytest.approx(
        8982.05, abs=1.0
    )

    ms_edit = Microsimulation(
        dataset=UKMultiYearDataset(datasets=[_yr_ds(2026, "E00000001")])
    )
    ms_edit.set_input("oa_code", 2026, ["S00135307"])
    ex_edit = filter_dataset(ms_edit, household_id=1, year=2026)
    ms_ex_edit = Microsimulation(dataset=UKMultiYearDataset(datasets=[ex_edit]))
    assert float(ms_ex_edit.calculate("income_tax", 2026).iloc[0]) == pytest.approx(
        8982.05, abs=1.0
    )

    # 3. UKSingleYearDataset.from_simulation exports post-init OA added to legacy dataset
    ds_leg = UKSingleYearDataset(
        fiscal_year=2025,
        person=pd.DataFrame(
            dict(
                person_id=[1],
                person_benunit_id=[1],
                person_household_id=[1],
                age=[35],
                employment_income=[0.0],
            )
        ),
        benunit=pd.DataFrame(dict(benunit_id=[1])),
        household=pd.DataFrame(
            dict(
                household_id=[1],
                household_weight=[1.0],
                region=["LONDON"],
                council_tax=[0.0],
                rent=[24_000.0],
                tenure_type=["RENT_PRIVATELY"],
            )
        ),
    )
    ms_leg = Microsimulation(dataset=UKMultiYearDataset(datasets=[ds_leg]))
    ms_leg.set_input("oa_code", 2025, ["S00135307"])
    live_uc = float(ms_leg.calculate("uc_housing_costs_element", "2025-05").iloc[0])
    exported = UKSingleYearDataset.from_simulation(ms_leg, fiscal_year=2025)
    assert "oa_code" in exported.household.columns
    assert exported.household["oa_code"].tolist() == ["S00135307"]
    reloaded = Microsimulation(dataset=UKMultiYearDataset(datasets=[exported]))
    assert float(
        reloaded.calculate("uc_housing_costs_element", "2025-05").iloc[0]
    ) == pytest.approx(live_uc, abs=1e-4)
    assert live_uc == pytest.approx(475.0, abs=1.0)


def test_uk_round25_partial_split_brma_edit_without_brma_column():
    """Round-25 UK regression: partial set_input('brma', 2025, ['BELFAST', None])
    on mixed anchored/unanchored rows without a brma column applies BELFAST to
    row 0 (£605.47 May UC) while preserving untouched Scottish row 1's Lothian (£750).
    """
    import pandas as pd
    from policyengine_uk import Simulation
    from policyengine_uk.data import UKSingleYearDataset

    ds = UKSingleYearDataset(
        fiscal_year=2025,
        person=pd.DataFrame(
            dict(
                person_id=[1, 2],
                person_benunit_id=[1, 2],
                person_household_id=[1, 2],
                age=[35, 35],
                employment_income=[0.0, 0.0],
            )
        ),
        benunit=pd.DataFrame(dict(benunit_id=[1, 2])),
        household=pd.DataFrame(
            dict(
                household_id=[1, 2],
                household_weight=[1.0, 1.0],
                oa_code=["N20000795", ""],
                region=["NORTHERN_IRELAND", "SCOTLAND"],
                council_tax=[0.0, 0.0],
                rent=[24_000.0, 24_000.0],
                tenure_type=["RENT_PRIVATELY", "RENT_PRIVATELY"],
            )
        ),
    )
    sim = Simulation(dataset=ds)
    sim.set_input("brma", 2025, ["BELFAST", None])
    assert sim.calculate("brma", 2025, decode_enums=True).tolist() == [
        "BELFAST",
        "LOTHIAN",
    ]
    uc = sim.calculate("uc_housing_costs_element", "2025-05")
    assert float(uc[0]) == pytest.approx(605.47, abs=0.5)
    assert float(uc[1]) == pytest.approx(750.0, abs=1.0)


def test_uk_round26_restore_primary_brma_dataset_rebuild_brma_slots_and_numeric_enums():
    """Round-26 UK regressions:
    1. Mixed anchored/unanchored dataset can restore primary BRMA (LOUGH_NEAGH_UPPER, £421.10)
       in 2026 after setting 2025 BRMA to BELFAST (£605.47).
    2. Rebuilding a simulation with a replacement dataset clears _inferred_brma_slots so
       explicit 2026 BELFAST survives a 2025 edit to LOUGH_NEAGH_UPPER (£605.47).
    3. Numeric UK enum indices (Region.SCOTLAND.index=11, BRMAName.BELFAST.index=152) work
       in both situations and post-init set_input.
    """
    import numpy as np
    import pandas as pd
    from policyengine_uk import Microsimulation, Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.variables.household.demographic.geography import Region
    from policyengine_uk.variables.household.demographic.locations import BRMAName

    # 1. Restore primary BRMA in 2026 on mixed anchored/unanchored dataset
    ds_mix = UKSingleYearDataset(
        fiscal_year=2025,
        person=pd.DataFrame(
            dict(
                person_id=[1, 2],
                person_benunit_id=[1, 2],
                person_household_id=[1, 2],
                age=[35, 35],
                employment_income=[0.0, 0.0],
            )
        ),
        benunit=pd.DataFrame(dict(benunit_id=[1, 2])),
        household=pd.DataFrame(
            dict(
                household_id=[1, 2],
                household_weight=[1.0, 1.0],
                oa_code=["N20000795", ""],
                region=["NORTHERN_IRELAND", "SCOTLAND"],
                council_tax=[0.0, 0.0],
                rent=[24_000.0, 24_000.0],
                tenure_type=["RENT_PRIVATELY", "RENT_PRIVATELY"],
            )
        ),
    )
    s_mix = Simulation(dataset=ds_mix)
    s_mix.set_input("brma", 2025, ["BELFAST", None])
    s_mix.set_input("brma", 2026, ["LOUGH_NEAGH_UPPER", None])
    assert float(
        s_mix.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(421.10, abs=0.5)

    # 2. Replacement dataset resets _inferred_brma_slots so explicit 2026 BELFAST survives
    s_rep = Simulation(
        situation={
            "people": {
                "p0": {"age": {2025: 35, 2026: 36}},
                "p1": {"age": {2025: 35, 2026: 36}},
            },
            "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "oa_code": {2025: "N20000795"}},
                "h1": {
                    "members": ["p1"],
                    "oa_code": {2026: "N20000795"},
                    "brma": {2026: "BELFAST"},
                },
            },
        }
    )

    def _mk_brma_ds(y, brmas):
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(
                dict(
                    person_id=[1, 2],
                    person_benunit_id=[1, 2],
                    person_household_id=[1, 2],
                    age=[35, 35],
                    employment_income=[0.0, 0.0],
                )
            ),
            benunit=pd.DataFrame(dict(benunit_id=[1, 2])),
            household=pd.DataFrame(
                dict(
                    household_id=[1, 2],
                    household_weight=[1.0, 1.0],
                    oa_code=["N20000795", "N20000795"],
                    brma=brmas,
                    council_tax=[0.0, 0.0],
                    rent=[24_000.0, 24_000.0],
                    tenure_type=["RENT_PRIVATELY", "RENT_PRIVATELY"],
                )
            ),
        )

    repl_ds = UKMultiYearDataset(
        datasets=[
            _mk_brma_ds(2025, ["BELFAST", "BELFAST"]),
            _mk_brma_ds(2026, ["BELFAST", "BELFAST"]),
        ]
    )
    s_rep.build_from_multi_year_dataset(repl_ds)
    s_rep.set_input("brma", 2025, ["LOUGH_NEAGH_UPPER", None])
    assert float(
        s_rep.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(605.47, abs=0.5)

    # 3. Numeric UK enum indices work in situations and post-init set_input
    s_num = Simulation(
        situation={
            "people": {"p": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "region": {2025: Region.SCOTLAND.index}}
            },
        }
    )
    assert float(s_num.calculate("income_tax", 2025)[0]) == pytest.approx(
        9013.80, abs=1.0
    )
    s_num.set_input("region", 2025, np.array([Region.LONDON.index]))
    assert float(s_num.calculate("income_tax", 2025)[0]) == pytest.approx(
        7486.0, abs=1.0
    )
    s_num.set_input("region", 2025, np.array([Region.SCOTLAND.index]))
    assert float(s_num.calculate("income_tax", 2025)[0]) == pytest.approx(
        9013.80, abs=1.0
    )
    s_num.set_input("brma", 2025, np.array([BRMAName.BELFAST.index]))
    assert str(s_num.calculate("brma", 2025, decode_enums=True)[0]) == "BELFAST"


def test_uk_round27_regressions():
    """Round 27 regression suite covering UK findings #8, #9, and #10."""
    import pandas as pd
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_uk import Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.system import system
    from policyengine_uk.variables.household.demographic.locations import LocalAuthority

    # 8. Earlier 2025 region='WALES' edit stops at 2026 legacy region='SCOTLAND'
    def _mk_region_ds(year: int, region: str) -> UKSingleYearDataset:
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                dict(
                    person_id=[1],
                    person_benunit_id=[1],
                    person_household_id=[1],
                    age=[35],
                )
            ),
            benunit=pd.DataFrame(dict(benunit_id=[1])),
            household=pd.DataFrame(
                dict(
                    household_id=[1],
                    household_weight=[1.0],
                    region=[region],
                    rent=[24_000.0],
                    tenure_type=["RENT_PRIVATELY"],
                )
            ),
        )

    ds8 = UKMultiYearDataset(
        datasets=[_mk_region_ds(2025, "LONDON"), _mk_region_ds(2026, "SCOTLAND")]
    )
    s8 = Simulation(dataset=ds8)
    uc_before = float(s8.calculate("uc_housing_costs_element", "2026-05")[0])
    assert uc_before == pytest.approx(750.0, abs=0.5)
    s8.set_input("region", 2025, "WALES")
    assert str(s8.calculate("region", 2026, decode_enums=True)[0]) == "SCOTLAND"
    assert str(s8.calculate("oa_code", 2026)[0]).startswith("S")
    assert float(
        s8.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(750.0, abs=0.5)
    # Second edit on 2025 also respects 2026 barrier
    s8.set_input("region", 2025, "NORTH_EAST")
    assert float(
        s8.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(750.0, abs=0.5)

    # 9. Earlier 2025 BRMA='BELFAST' edit does not overwrite explicit 2026 primary LOUGH_NEAGH_UPPER
    with _synthetic_split_brma() as split_oa:
        s9 = Simulation(
            situation={
                "people": {"p": {"age": {2025: 35, 2026: 36}}},
                "benunits": {"b": {"members": ["p"]}},
                "households": {
                    "h": {
                        "members": ["p"],
                        "oa_code": {2025: split_oa, 2026: split_oa},
                        "brma": {2026: "LOUGH_NEAGH_UPPER"},
                        "rent": {2025: 24_000, 2026: 24_000},
                        "tenure_type": {
                            2025: "RENT_PRIVATELY",
                            2026: "RENT_PRIVATELY",
                        },
                    }
                },
            }
        )
        s9.set_input("brma", 2025, "BELFAST")
        assert str(s9.calculate("brma", 2025, decode_enums=True)[0]) == "BELFAST"
        assert (
            str(s9.calculate("brma", 2026, decode_enums=True)[0]) == "LOUGH_NEAGH_UPPER"
        )
        assert float(
            s9.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(421.10, abs=0.5)

    # 10. Flat numeric LocalAuthority.SELBY.index selects SELBY (same as "SELBY"), not CRAVEN
    s10_num = SimulationBuilder().build_from_dict(
        system,
        {
            "age": {2022: 35},
            "rent": {2022: 24_000},
            "tenure_type": {2022: "RENT_PRIVATELY"},
            "local_authority": {2022: LocalAuthority.SELBY.index},
        },
    )
    s10_str = SimulationBuilder().build_from_dict(
        system,
        {
            "age": {2022: 35},
            "rent": {2022: 24_000},
            "tenure_type": {2022: "RENT_PRIVATELY"},
            "local_authority": {2022: "SELBY"},
        },
    )
    assert float(
        s10_num.calculate("uc_housing_costs_element", "2022-05")[0]
    ) == pytest.approx(
        float(s10_str.calculate("uc_housing_costs_element", "2022-05")[0]), abs=0.01
    )
    assert float(
        s10_num.calculate("uc_housing_costs_element", "2022-05")[0]
    ) == pytest.approx(544.98, abs=0.5)


def test_uk_round28_regressions():
    """Round 28 regression suite covering UK1-UK5."""
    import pandas as pd
    from policyengine_uk import Microsimulation, Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )

    def _mk_uk_ds(year: int, **hh_cols) -> UKSingleYearDataset:
        n = len(next(iter(hh_cols.values())))
        ids = list(range(1, n + 1))
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                dict(
                    person_id=ids,
                    person_benunit_id=ids,
                    person_household_id=ids,
                    age=[35] * n,
                )
            ),
            benunit=pd.DataFrame(dict(benunit_id=ids)),
            household=pd.DataFrame(
                dict(
                    household_id=ids,
                    household_weight=hh_cols.pop("household_weight", [1.0] * n),
                    council_tax=[0.0] * n,
                    rent=[24_000.0] * n,
                    tenure_type=["RENT_PRIVATELY"] * n,
                    **hh_cols,
                )
            ),
        )

    # UK1: Mixed OA column in 2026 still detects future Scotland move on row 0
    ds1 = UKMultiYearDataset(
        datasets=[
            _mk_uk_ds(2025, region=["LONDON", "LONDON"]),
            _mk_uk_ds(2026, region=["SCOTLAND", "LONDON"], oa_code=["", "E00000001"]),
        ]
    )
    s1 = Simulation(dataset=ds1)
    s1.set_input("region", 2025, ["WALES", None])
    assert str(s1.calculate("region", 2026, decode_enums=True)[0]) == "SCOTLAND"
    assert float(
        s1.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(750.0, abs=0.5)

    # UK2: Compatible 2026 region edit preserves explicit primary LOUGH_NEAGH_UPPER provenance
    with _synthetic_split_brma() as split_oa:
        s2 = Simulation(
            situation={
                "people": {"p": {"age": {2025: 35, 2026: 36}}},
                "benunits": {"b": {"members": ["p"]}},
                "households": {
                    "h": {
                        "members": ["p"],
                        "oa_code": {2025: split_oa, 2026: split_oa},
                        "brma": {2026: "LOUGH_NEAGH_UPPER"},
                        "rent": {2025: 24_000, 2026: 24_000},
                        "tenure_type": {
                            2025: "RENT_PRIVATELY",
                            2026: "RENT_PRIVATELY",
                        },
                    }
                },
            }
        )
        s2.set_input("region", 2026, "NORTHERN_IRELAND")
        s2.set_input("brma", 2025, "BELFAST")
        assert (
            str(s2.calculate("brma", 2026, decode_enums=True)[0]) == "LOUGH_NEAGH_UPPER"
        )
        assert float(
            s2.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(421.10, abs=0.5)

    # UK3: Subsampling preserves move barriers so 2026 stays Scotland / Lothian £750
    ds3 = UKMultiYearDataset(
        datasets=[
            _mk_uk_ds(2025, region=["LONDON"]),
            _mk_uk_ds(2026, region=["SCOTLAND"]),
        ]
    )
    ms3 = Microsimulation(dataset=ds3)
    ms3.set_input("region", 2025, "WALES")
    ms3.subsample(1, time_period=2025)
    assert str(ms3.calculate("region", 2026, decode_enums=True).iloc[0]) == "SCOTLAND"
    assert float(
        ms3.calculate("uc_housing_costs_element", "2026-05").iloc[0]
    ) == pytest.approx(750.0, abs=0.5)

    # UK4: Partial 2026 oa_code edit [None, "S00135307"] does not cross move barrier on row 0
    ds4 = UKMultiYearDataset(
        datasets=[
            _mk_uk_ds(2025, region=["LONDON", "LONDON"]),
            _mk_uk_ds(2026, region=["SCOTLAND", "LONDON"]),
        ]
    )
    s4 = Simulation(dataset=ds4)
    s4.set_input("region", 2025, ["WALES", "LONDON"])
    s4.set_input("oa_code", 2026, [None, "S00135307"])
    assert str(s4.calculate("oa_code", 2026)[0]).startswith("S")
    assert float(
        s4.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(750.0, abs=0.5)

    # UK5: Reapplying region="SCOTLAND" on unanchored Lothian household keeps Lothian £750
    s5 = Simulation(dataset=_mk_uk_ds(2026, region=["SCOTLAND"], brma=["LOTHIAN"]))
    s5.set_input("region", 2026, "SCOTLAND")
    assert str(s5.calculate("brma", 2026, decode_enums=True)[0]) == "LOTHIAN"
    assert float(
        s5.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(750.0, abs=0.5)


def test_uk_round29_regressions():
    import pandas as pd

    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

    def _mk_uk_ds(year, **hh_cols):
        n = len(next(iter(hh_cols.values())))
        ids = list(range(1, n + 1))
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "age": [35] * n,
                    "employment_income": [0.0] * n,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "person_weight": [1.0] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids, "benunit_weight": [1.0] * n}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": [1.0] * n,
                    "rent": [24_000.0] * n,
                    "tenure_type": ["RENT_PRIVATELY"] * n,
                    "council_tax": [0.0] * n,
                    **hh_cols,
                }
            ),
        )

    # UK-A: Repeated 2025 edits (SCOTLAND then WALES) preserve explicit 2026 Scotland move
    ds_a = UKMultiYearDataset(
        datasets=[
            _mk_uk_ds(2025, region=["LONDON", "LONDON"]),
            _mk_uk_ds(2026, region=["SCOTLAND", "LONDON"], oa_code=["", "E00000001"]),
        ]
    )
    s_a = Simulation(dataset=ds_a)
    s_a.set_input("region", 2025, ["SCOTLAND", None])
    s_a.set_input("region", 2025, ["WALES", None])
    assert str(s_a.calculate("region", 2026, decode_enums=True)[0]) == "SCOTLAND"
    assert float(
        s_a.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(750.0, abs=0.5)

    # UK-B1: Explicit primary BRMA (LOUGH_NEAGH_UPPER) on split OA N20000795 in 2026
    # survives a later 2025 BELFAST edit
    s_b1 = Simulation(
        situation={
            "people": {"p": {"age": {2025: 35, 2026: 36}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "oa_code": {2025: "N20000795", 2026: "N20000795"},
                    "rent": {2025: 24_000, 2026: 24_000},
                    "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
                }
            },
        }
    )
    s_b1.set_input("brma", 2026, "LOUGH_NEAGH_UPPER")
    s_b1.set_input("brma", 2025, "BELFAST")
    assert (
        str(s_b1.calculate("brma", 2026, decode_enums=True)[0]) == "LOUGH_NEAGH_UPPER"
    )
    assert float(
        s_b1.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(421.10, abs=0.5)

    # UK-B2: Partial BRMA edit on a second household preserves row 0's explicit primary BRMA provenance
    s_b2 = Simulation(
        situation={
            "people": {
                "p0": {"age": {2025: 35, 2026: 36}},
                "p1": {"age": {2025: 35, 2026: 36}},
            },
            "benunits": {"b0": {"members": ["p0"]}, "b1": {"members": ["p1"]}},
            "households": {
                "h0": {
                    "members": ["p0"],
                    "oa_code": {2025: "N20000795", 2026: "N20000795"},
                    "rent": {2025: 24_000, 2026: 24_000},
                    "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
                },
                "h1": {
                    "members": ["p1"],
                    "oa_code": {2025: "N20000795", 2026: "N20000795"},
                    "rent": {2025: 24_000, 2026: 24_000},
                    "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
                },
            },
        }
    )
    s_b2.set_input("brma", 2026, ["LOUGH_NEAGH_UPPER", "LOUGH_NEAGH_UPPER"])
    s_b2.set_input("brma", 2026, [None, "BELFAST"])
    s_b2.set_input("brma", 2025, ["BELFAST", None])
    assert s_b2.calculate("brma", 2026, decode_enums=True).tolist() == [
        "LOUGH_NEAGH_UPPER",
        "BELFAST",
    ]
    assert float(
        s_b2.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(421.10, abs=0.5)

    # UK-C1: Current-year 2026 SCOTLAND + GREATER_GLASGOW is not poisoned by 2025 CITY_OF_LONDON
    ds_c1 = UKMultiYearDataset(
        datasets=[
            _mk_uk_ds(2025, region=["LONDON"], local_authority=["CITY_OF_LONDON"]),
            _mk_uk_ds(2026, region=["SCOTLAND"], brma=["GREATER_GLASGOW"]),
        ]
    )
    s_c1 = Simulation(dataset=ds_c1)
    s_c1.set_input("region", 2026, "SCOTLAND")
    assert str(s_c1.calculate("brma", 2026, decode_enums=True)[0]) == "GREATER_GLASGOW"
    assert float(
        s_c1.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(695.0, abs=1.0)

    # UK-C2: Reapplying cross-border BRMA WEST_CHESHIRE on an unanchored Welsh household keeps WALES
    s_c2 = Simulation(dataset=_mk_uk_ds(2026, region=["WALES"], brma=["WEST_CHESHIRE"]))
    s_c2.set_input("brma", 2026, "WEST_CHESHIRE")
    assert str(s_c2.calculate("region", 2026, decode_enums=True)[0]) == "WALES"
    assert str(s_c2.calculate("country", 2026, decode_enums=True)[0]) == "WALES"
    assert str(s_c2.calculate("brma", 2026, decode_enums=True)[0]) == "WEST_CHESHIRE"


def test_uk_round30_regressions():
    import pandas as pd

    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

    def _mk_uk_ds(year, **hh_cols):
        n = len(next(iter(hh_cols.values()))) if hh_cols else 1
        ids = list(range(1, n + 1))
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "age": [35] * n,
                    "employment_income": [0.0] * n,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "person_weight": [1.0] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids, "benunit_weight": [1.0] * n}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": [1.0] * n,
                    "rent": [24_000.0] * n,
                    "tenure_type": ["RENT_PRIVATELY"] * n,
                    "council_tax": [0.0] * n,
                    **hh_cols,
                }
            ),
        )

    # R30 #6: Reapplying oa_code="UNKNOWN" on an unanchored legacy Glasgow household
    # keeps it in Glasgow (£695) instead of moving to Central London (£1,439.97)
    s6 = Simulation(
        dataset=_mk_uk_ds(
            2026,
            region=["SCOTLAND"],
            brma=["GREATER_GLASGOW"],
            oa_code=["UNKNOWN"],
        )
    )
    s6.set_input("oa_code", 2026, "UNKNOWN")
    assert str(s6.calculate("brma", 2026, decode_enums=True)[0]) == "GREATER_GLASGOW"
    assert float(
        s6.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(695.0, abs=1.0)

    # R30 #7: Exporting and reloading Simulation(dataset=sim.to_input_dataframe())
    # preserves an explicit 2026 Edinburgh move after a 2025 edit to Wales
    ds7 = UKMultiYearDataset(
        datasets=[
            _mk_uk_ds(2025, region=["LONDON"]),
            _mk_uk_ds(2026, region=["SCOTLAND"]),
        ]
    )
    s7 = Simulation(dataset=ds7)
    s7.set_input("region", 2025, "WALES")
    assert float(
        s7.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(750.0, abs=1.0)
    reloaded7 = Simulation(dataset=s7.to_input_dataframe())
    assert str(reloaded7.calculate("region", 2026, decode_enums=True)[0]) == "SCOTLAND"
    assert float(
        reloaded7.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(750.0, abs=1.0)

    # R30 #8: With no 2025 geography and Edinburgh first supplied in 2026 alongside
    # blank or "UNKNOWN" 2026 OA, a 2025 Wales edit preserves 2026 Edinburgh (£750)
    for blank_oa in ("", "UNKNOWN"):
        ds8 = UKMultiYearDataset(
            datasets=[
                _mk_uk_ds(2025),
                _mk_uk_ds(2026, region=["SCOTLAND"], oa_code=[blank_oa]),
            ]
        )
        s8 = Simulation(dataset=ds8)
        s8.set_input("region", 2025, "WALES")
        assert str(s8.calculate("region", 2026, decode_enums=True)[0]) == "SCOTLAND"
        assert float(
            s8.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(750.0, abs=1.0)


def test_uk_round31_regressions():
    import pandas as pd

    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system

    def _mk_uk_ds(year, person_extra=None, **hh_cols):
        n = len(next(iter(hh_cols.values()))) if hh_cols else 1
        ids = list(range(1, n + 1))
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "age": [35] * n,
                    "employment_income": [55_000.0] * n,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "person_weight": [1.0] * n,
                    **(person_extra or {}),
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids, "benunit_weight": [1.0] * n}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": [1.0] * n,
                    "rent": [24_000.0] * n,
                    "tenure_type": ["RENT_PRIVATELY"] * n,
                    "council_tax": [1_000.0] * n,
                    **hh_cols,
                }
            ),
        )

    # R31 #6a: 2025 London OA -> 2026 Scotland with blank OA; reapplying UNKNOWN/"" keeps Scotland £750
    for blank_val in ("", "UNKNOWN"):
        ds6a = UKMultiYearDataset(
            datasets=[
                _mk_uk_ds(
                    2025,
                    person_extra={"employment_income": [0.0]},
                    oa_code=["E00000001"],
                ),
                _mk_uk_ds(
                    2026,
                    person_extra={"employment_income": [0.0]},
                    region=["SCOTLAND"],
                    oa_code=[""],
                ),
            ]
        )
        s6a = Simulation(dataset=ds6a)
        s6a.set_input("oa_code", 2026, blank_val)
        assert str(s6a.calculate("region", 2026, decode_enums=True)[0]) == "SCOTLAND"
        assert float(
            s6a.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(750.0, abs=1.0)

    # R31 #6b: 2025 London OA -> 2026 Scotland with NO oa_code column keeps Scotland £750 on load
    ds6b = UKMultiYearDataset(
        datasets=[
            _mk_uk_ds(
                2025, person_extra={"employment_income": [0.0]}, oa_code=["E00000001"]
            ),
            _mk_uk_ds(
                2026, person_extra={"employment_income": [0.0]}, region=["SCOTLAND"]
            ),
        ]
    )
    s6b = Simulation(dataset=ds6b)
    assert str(s6b.calculate("region", 2026, decode_enums=True)[0]) == "SCOTLAND"
    assert float(
        s6b.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(750.0, abs=1.0)

    # R31 #7: Exported to_input_dataframe() keeps carried 2026 OA inferred on reload
    ds7 = UKMultiYearDataset(
        datasets=[
            _mk_uk_ds(2025, oa_code=["S00135307"]),
            _mk_uk_ds(2026, oa_code=[""]),
        ]
    )
    s7 = Simulation(dataset=ds7)
    reloaded7 = Simulation(dataset=s7.to_input_dataframe())
    reloaded7.set_input("region", 2025, "WALES")
    assert str(reloaded7.calculate("region", 2026, decode_enums=True)[0]) == "WALES"
    assert float(reloaded7.calculate("income_tax", 2026)[0]) == pytest.approx(
        9_432.0, abs=1.0
    )

    # R31 #8: Multi-year uprating does not carry London OA across an explicit 2026 Scotland move
    def _mk_sl_ds(y, oa_list, reg_list):
        return _mk_uk_ds(
            y,
            person_extra={
                "employment_income": [50_000.0],
                "is_higher_education_graduate": [True],
                "graduation_year": [2020],
            },
            oa_code=oa_list,
            region=reg_list,
        )

    ds_move = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_sl_ds(2025, ["E00000001"], ["LONDON"]),
                _mk_sl_ds(2026, [""], ["SCOTLAND"]),
            ]
        ),
        system.parameters,
    )
    ds_explicit = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_sl_ds(2025, ["E00000001"], ["LONDON"]),
                _mk_sl_ds(2026, ["S00135307"], ["SCOTLAND"]),
            ]
        ),
        system.parameters,
    )
    s_move = Simulation(dataset=ds_move)
    s_exp = Simulation(dataset=ds_explicit)
    assert float(s_move.calculate("student_loan_repayment", 2026)[0]) == pytest.approx(
        float(s_exp.calculate("student_loan_repayment", 2026)[0]), abs=0.05
    )
    assert float(s_move.calculate("council_tax", 2026)[0]) == pytest.approx(
        float(s_exp.calculate("council_tax", 2026)[0]), abs=0.05
    )


def test_uk_round32_regressions():
    """Round-32 regressions:
    1. Three-year move (2025 London OA -> 2026 region='SCOTLAND' -> 2027 omitted geo)
       retains Scotland during 2027 uprating (matching equivalent 2026 Scottish OA for
       both council tax and student-loan repayments).
    2. filter_dataset(..., year=2027) on that three-year move preserves the carried
       Scottish region so reloading the extract keeps Scottish income tax.
    """
    import pandas as pd
    from policyengine_uk import Microsimulation
    from policyengine_uk.data import filter_dataset
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system

    london_oa = resolve_oa_code({"region": "LONDON"}).anchor
    scotland_oa = resolve_oa_code({"region": "SCOTLAND"}).anchor

    def _mk_three_year(use_oa_2026: bool) -> UKMultiYearDataset:
        def _yr(y: int, hh_extra: dict) -> UKSingleYearDataset:
            person = pd.DataFrame(
                {
                    "person_id": [1],
                    "person_household_id": [1],
                    "person_benunit_id": [1],
                    "age": [32],
                    "employment_income": [55_000.0],
                    "highest_education": ["TERTIARY"],
                    "student_loan_plan": ["NONE"],
                    "student_loan_repayments": [0.0],
                    "would_claim_student_loan": [True],
                }
            )
            benunit = pd.DataFrame({"benunit_id": [1]})
            hh = pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "council_tax": [1_000.0],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                    "rent": [0.0],
                    **hh_extra,
                }
            )
            return UKSingleYearDataset(
                person=person, benunit=benunit, household=hh, fiscal_year=y
            )

        return UKMultiYearDataset(
            datasets=[
                _yr(2025, {"oa_code": [london_oa]}),
                _yr(
                    2026,
                    {"oa_code": [scotland_oa]}
                    if use_oa_2026
                    else {"region": ["SCOTLAND"]},
                ),
                _yr(2027, {}),
            ]
        )

    ds_oa = apply_uprating(_mk_three_year(True), system.parameters)
    ds_reg = apply_uprating(_mk_three_year(False), system.parameters)
    sim_oa = Microsimulation(dataset=ds_oa)
    sim_reg = Microsimulation(dataset=ds_reg)

    assert float(sim_reg.calculate("council_tax", 2027)[0]) == pytest.approx(
        float(sim_oa.calculate("council_tax", 2027)[0]), abs=0.05
    )
    assert (
        str(sim_reg.calculate("student_loan_plan", 2027, decode_enums=True)[0])
        == "PLAN_4"
    )
    assert float(sim_reg.calculate("student_loan_repayment", 2027)[0]) == pytest.approx(
        float(sim_oa.calculate("student_loan_repayment", 2027)[0]), abs=0.05
    )
    assert float(sim_reg.calculate("student_loan_repayment", 2027)[0]) > 1_000.0

    extracted = filter_dataset(sim_reg, 1, year=2027)
    sim_ext = Microsimulation(dataset=extracted)
    assert str(sim_ext.calculate("region", 2027, decode_enums=True)[0]) == "SCOTLAND"
    assert float(sim_ext.calculate("income_tax", 2027)[0]) == pytest.approx(
        float(sim_reg.calculate("income_tax", 2027)[0]), abs=0.05
    )


def test_uk_round33_regressions():
    """Round-33 regressions:
    7. Uprating handles local_authority / country / brma moves without AttributeError.
    8. Uprating handles numeric Region enum ordinals (Region.SCOTLAND.index).
    9. Dataset carry preserves Scottish income tax on 2026 country='SCOTLAND' -> 2027
       omitted geo, and on 2026 region='SCOTLAND' -> 2027 region='UNKNOWN'.
    10. Querying 2025 Westminster LA before 2027 Scottish council tax does not leak
        Westminster into 2027 calculation or filter_dataset extract.
    11. Dataset loaders reject invalid explicit oa_code ('S99999999', 'S00156722x').
    """
    import pandas as pd
    from policyengine_uk import Microsimulation
    from policyengine_uk.data import filter_dataset
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system
    from policyengine_uk.variables.household.demographic.geography import Region

    london_oa = resolve_oa_code({"region": "LONDON"}).anchor
    westminster_oa = resolve_oa_code({"local_authority": "WESTMINSTER"}).anchor
    glasgow_oa = resolve_oa_code({"local_authority": "GLASGOW_CITY"}).anchor

    def _mk_yr(y: int, hh_extra: dict) -> UKSingleYearDataset:
        person = pd.DataFrame(
            {
                "person_id": [1],
                "person_household_id": [1],
                "person_benunit_id": [1],
                "age": [32],
                "employment_income": [55_000.0],
                "highest_education": ["TERTIARY"],
                "student_loan_plan": ["NONE"],
                "student_loan_repayments": [0.0],
                "would_claim_student_loan": [True],
            }
        )
        benunit = pd.DataFrame({"benunit_id": [1]})
        hh = pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "council_tax": [1_000.0],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "rent": [0.0],
                **hh_extra,
            }
        )
        return UKSingleYearDataset(
            person=person, benunit=benunit, household=hh, fiscal_year=y
        )

    # 7 & 8: LA/country/BRMA moves and numeric Region ordinal all uprate cleanly as Scotland
    ds_oa_ctrl = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": [london_oa]}),
                _mk_yr(2026, {"oa_code": [glasgow_oa]}),
                _mk_yr(2027, {}),
            ]
        ),
        system.parameters,
    )
    ct_ctrl = float(
        Microsimulation(dataset=ds_oa_ctrl).calculate("council_tax", 2027)[0]
    )
    for move_2026 in (
        {"local_authority": ["GLASGOW_CITY"]},
        {"country": ["SCOTLAND"]},
        {"brma": ["LOTHIAN"]},
        {"region": [Region.SCOTLAND.index]},
    ):
        ds_m = apply_uprating(
            UKMultiYearDataset(
                datasets=[
                    _mk_yr(2025, {"oa_code": [london_oa]}),
                    _mk_yr(2026, move_2026),
                    _mk_yr(2027, {}),
                ]
            ),
            system.parameters,
        )
        sim_m = Microsimulation(dataset=ds_m)
        assert float(sim_m.calculate("council_tax", 2027)[0]) == pytest.approx(
            ct_ctrl, abs=0.05
        )

    # 9a. Materialized dataset: 2025 London OA -> 2026 country='SCOTLAND' -> 2027 omitted
    sim_country = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": [london_oa]}),
                _mk_yr(2026, {"country": ["SCOTLAND"]}),
                _mk_yr(2027, {}),
            ]
        )
    )
    sim_scot_oa = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": [london_oa]}),
                _mk_yr(2026, {"oa_code": [glasgow_oa]}),
                _mk_yr(2027, {}),
            ]
        )
    )
    assert float(sim_country.calculate("income_tax", 2027)[0]) == pytest.approx(
        float(sim_scot_oa.calculate("income_tax", 2027)[0]), abs=0.05
    )

    # 9b. 2026 region='SCOTLAND' -> 2027 region='UNKNOWN' keeps Scottish income tax
    ds_unk = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": [london_oa]}),
                _mk_yr(2026, {"region": ["SCOTLAND"]}),
                _mk_yr(2027, {"region": ["UNKNOWN"]}),
            ]
        ),
        system.parameters,
    )
    sim_unk = Microsimulation(dataset=ds_unk)
    assert str(sim_unk.calculate("region", 2027, decode_enums=True)[0]) == "SCOTLAND"
    assert float(sim_unk.calculate("income_tax", 2027)[0]) == pytest.approx(
        float(Microsimulation(dataset=ds_oa_ctrl).calculate("income_tax", 2027)[0]),
        abs=0.05,
    )

    # 10. Querying 2025 Westminster LA before 2027 Scottish Band D does not change tax or extract
    def _mk_westminster_move():
        return Microsimulation(
            dataset=UKMultiYearDataset(
                datasets=[
                    _mk_yr(2025, {"oa_code": [westminster_oa]}),
                    _mk_yr(2026, {"region": ["SCOTLAND"]}),
                    _mk_yr(2027, {}),
                ]
            )
        )

    sim_cold = _mk_westminster_move()
    bd_cold = float(sim_cold.calculate("council_tax_band_d_amount", 2027)[0])
    sim_warm = _mk_westminster_move()
    assert (
        str(sim_warm.calculate("local_authority", 2025, decode_enums=True)[0])
        == "WESTMINSTER"
    )
    bd_warm = float(sim_warm.calculate("council_tax_band_d_amount", 2027)[0])
    assert bd_warm == pytest.approx(bd_cold, abs=0.05)

    extracted_warm = filter_dataset(sim_warm, 1, year=2027)
    assert "local_authority" not in extracted_warm.household.columns or (
        str(extracted_warm.household["local_authority"].iloc[0]) != "WESTMINSTER"
    )
    sim_ext_warm = Microsimulation(dataset=extracted_warm)
    assert float(
        sim_ext_warm.calculate("council_tax_band_d_amount", 2027)[0]
    ) == pytest.approx(bd_cold, abs=0.05)

    # 11. Invalid explicit oa_code rejected in single-year and multi-year datasets
    for bad_oa in ("S99999999", "S00156722x"):
        with pytest.raises(GeographyConflictError):
            Microsimulation(dataset=_mk_yr(2027, {"oa_code": [bad_oa]}))
        with pytest.raises(GeographyConflictError):
            Microsimulation(
                dataset=UKMultiYearDataset(
                    datasets=[_mk_yr(2027, {"oa_code": [bad_oa]})]
                )
            )


def test_uk_round34_regressions():
    """Round 34 UK regressions (#6-#10) + OGL-only NI spine assertion."""
    import numpy as np
    import pandas as pd
    from microcosm.geo.countries.uk import load_uk_spine
    from policyengine_uk import Microsimulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system
    from policyengine_uk.utils.oa_resolver import enum_array_to_names
    from policyengine_uk.variables.household.demographic.geography import Region

    # P0 OGL-only spine check: no restricted LPS BT postcode split overrides
    assert load_uk_spine().metadata.get("split_oa_brmas", {}) == {}

    def _mk_yr(year, hh_cols, n=1, income=55_000.0, rent=0.0, council_tax=0.0, age=35):
        ids = list(range(1, n + 1))
        hh = {
            "household_id": ids,
            "household_weight": [1.0] * n,
            "council_tax": [council_tax] * n,
            "rent": [rent] * n,
            "tenure_type": ["RENT_PRIVATELY" if rent > 0 else "OWNED_OUTRIGHT"] * n,
            **hh_cols,
        }
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": [age] * n,
                    "employment_income": [income] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(hh),
        )

    # 6. Newer country="SCOTLAND" or local_authority="GLASGOW_CITY" in 2026 beats 2025 region="LONDON"
    scot_ctrl = Microsimulation(
        dataset=_mk_yr(2027, {"region": ["SCOTLAND"]})
    ).calculate("income_tax", 2027)[0]
    for move_cols in (
        {"country": ["SCOTLAND"]},
        {"local_authority": ["GLASGOW_CITY"]},
    ):
        sim6 = Microsimulation(
            dataset=UKMultiYearDataset(
                datasets=[
                    _mk_yr(2025, {"region": ["LONDON"]}),
                    _mk_yr(2026, move_cols),
                    _mk_yr(2027, {}),
                ]
            )
        )
        assert str(sim6.calculate("region", 2027, decode_enums=True)[0]) == "SCOTLAND"
        assert float(sim6.calculate("income_tax", 2027)[0]) == pytest.approx(
            float(scot_ctrl), abs=0.05
        )

    # 7. Reading 2027 region before UC housing costs does not change May 2027 UC (£750.00)
    def _mk_sim7():
        return Microsimulation(
            dataset=UKMultiYearDataset(
                datasets=[
                    _mk_yr(
                        2025,
                        {"oa_code": ["E00023412"]},
                        income=0.0,
                        rent=24_000.0,
                        age=40,
                    ),
                    _mk_yr(
                        2026,
                        {"country": ["SCOTLAND"]},
                        income=0.0,
                        rent=24_000.0,
                        age=40,
                    ),
                    _mk_yr(2027, {}, income=0.0, rent=24_000.0, age=40),
                ]
            )
        )

    sim7_cold = _mk_sim7()
    uc_cold = float(sim7_cold.calculate("uc_housing_costs_element", "2027-05")[0])
    sim7_warm = _mk_sim7()
    assert str(sim7_warm.calculate("region", 2027, decode_enums=True)[0]) == "SCOTLAND"
    uc_warm = float(sim7_warm.calculate("uc_housing_costs_element", "2027-05")[0])
    assert uc_cold == pytest.approx(750.0, abs=0.5)
    assert uc_warm == pytest.approx(uc_cold, abs=0.05)

    # 8. Neighboring anchored household does not defeat UNKNOWN carry on unanchored Scottish row
    sim8 = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["E00023412", "E00023412"]}, n=2),
                _mk_yr(2026, {"region": ["SCOTLAND", "LONDON"]}, n=2),
                _mk_yr(2027, {"region": ["UNKNOWN", "UNKNOWN"]}, n=2),
            ]
        )
    )
    assert str(sim8.calculate("region", 2027, decode_enums=True)[0]) == "SCOTLAND"
    assert float(sim8.calculate("income_tax", 2027)[0]) == pytest.approx(
        float(scot_ctrl), abs=0.05
    )

    # 9. Mixed ordinal/string region arrays uprate cleanly and negative ordinals are rejected
    assert enum_array_to_names(
        np.array([Region.SCOTLAND.index, "LONDON"], dtype=object), Region
    ).tolist() == ["SCOTLAND", "LONDON"]
    with pytest.raises(ValueError, match="Invalid Region enum ordinal"):
        enum_array_to_names(np.array([-2]), Region)
    ds9 = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    {
                        "region": np.array(
                            [Region.SCOTLAND.index, "LONDON"], dtype=object
                        )
                    },
                    n=2,
                    council_tax=1_000.0,
                ),
                _mk_yr(2026, {}, n=2, council_tax=1_000.0),
            ]
        ),
        system.parameters,
    )
    ds9_ctrl = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025, {"region": ["SCOTLAND", "LONDON"]}, n=2, council_tax=1_000.0
                ),
                _mk_yr(2026, {}, n=2, council_tax=1_000.0),
            ]
        ),
        system.parameters,
    )
    assert float(ds9[2026].household["council_tax"].iloc[0]) == pytest.approx(
        float(ds9_ctrl[2026].household["council_tax"].iloc[0]), abs=1e-4
    )

    # 10. Move within Scotland (2025 GLASGOW_CITY -> 2026 brma="LOTHIAN" -> 2027 blank)
    #     updates local_authority to Edinburgh (£1,626.05 Band D) instead of stale Glasgow (£1,706)
    sim10 = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"local_authority": ["GLASGOW_CITY"]}),
                _mk_yr(2026, {"brma": ["LOTHIAN"]}),
                _mk_yr(2027, {}),
            ]
        )
    )
    assert (
        str(sim10.calculate("local_authority", 2027, decode_enums=True)[0])
        == "CITY_OF_EDINBURGH"
    )
    edinburgh_bd = float(
        Microsimulation(
            dataset=_mk_yr(2027, {"local_authority": ["CITY_OF_EDINBURGH"]})
        ).calculate("council_tax_band_d_amount", 2027)[0]
    )
    assert float(
        sim10.calculate("council_tax_band_d_amount", 2027)[0]
    ) == pytest.approx(edinburgh_bd, abs=0.05)


def test_uk_round35_regressions():
    """Round 35 UK regressions (#5-#9) verified via canonical load-time OA resolution."""
    import numpy as np
    import pandas as pd
    from policyengine_uk import Microsimulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.variables.household.demographic.geography import Region

    def _mk_yr(year, hh_cols, n=1, income=55_000.0, rent=0.0, council_tax=0.0, age=35):
        ids = list(range(1, n + 1))
        hh = {
            "household_id": ids,
            "household_weight": [1.0] * n,
            "council_tax": [council_tax] * n,
            "rent": [rent] * n,
            "tenure_type": ["RENT_PRIVATELY" if rent > 0 else "OWNED_OUTRIGHT"] * n,
            **hh_cols,
        }
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": [age] * n,
                    "employment_income": [income] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(hh),
        )

    # 5. Glasgow 2025 -> Wales 2026 -> Lothian 2027 -> blank 2028 gives Edinburgh Band D (£1,626.05)
    sim5 = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"local_authority": ["GLASGOW_CITY"]}),
                _mk_yr(2026, {"region": ["WALES"]}),
                _mk_yr(2027, {"brma": ["LOTHIAN"]}),
                _mk_yr(2028, {}),
            ]
        )
    )
    assert (
        str(sim5.calculate("local_authority", 2028, decode_enums=True)[0])
        == "CITY_OF_EDINBURGH"
    )
    edinburgh_bd_28 = float(
        Microsimulation(
            dataset=_mk_yr(2028, {"local_authority": ["CITY_OF_EDINBURGH"]})
        ).calculate("council_tax_band_d_amount", 2028)[0]
    )
    assert float(sim5.calculate("council_tax_band_d_amount", 2028)[0]) == pytest.approx(
        edinburgh_bd_28, abs=0.05
    )

    # 6. Greater Glasgow BRMA 2025 -> Edinburgh LA 2026 -> blank 2027 updates BRMA to Lothian (£750)
    sim6 = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    {"brma": ["GREATER_GLASGOW"]},
                    income=0.0,
                    rent=24_000.0,
                    age=40,
                ),
                _mk_yr(
                    2026,
                    {"local_authority": ["CITY_OF_EDINBURGH"]},
                    income=0.0,
                    rent=24_000.0,
                    age=40,
                ),
                _mk_yr(2027, {}, income=0.0, rent=24_000.0, age=40),
            ]
        )
    )
    assert str(sim6.calculate("brma", 2027, decode_enums=True)[0]) == "LOTHIAN"
    assert float(
        sim6.calculate("uc_housing_costs_element", "2027-05")[0]
    ) == pytest.approx(750.0, abs=0.5)

    # 7a. Broader compatible country="ENGLAND" after region="NORTH_EAST" preserves North East (£490)
    sim7a = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    {"region": ["NORTH_EAST"]},
                    income=0.0,
                    rent=24_000.0,
                    age=40,
                ),
                _mk_yr(
                    2026,
                    {"country": ["ENGLAND"]},
                    income=0.0,
                    rent=24_000.0,
                    age=40,
                ),
                _mk_yr(2027, {}, income=0.0, rent=24_000.0, age=40),
            ]
        )
    )
    assert str(sim7a.calculate("region", 2027, decode_enums=True)[0]) == "NORTH_EAST"
    assert float(
        sim7a.calculate("uc_housing_costs_element", "2027-05")[0]
    ) == pytest.approx(490.0, abs=0.5)

    # 7b. Code-based move local_authority_code="S12000049" (Glasgow) gives Scottish tax (£11,074.89)
    scot_tax_27 = float(
        Microsimulation(dataset=_mk_yr(2027, {"region": ["SCOTLAND"]})).calculate(
            "income_tax", 2027
        )[0]
    )
    sim7b = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"region": ["LONDON"]}),
                _mk_yr(2026, {"local_authority_code": ["S12000049"]}),
                _mk_yr(2027, {}),
            ]
        )
    )
    assert str(sim7b.calculate("region", 2027, decode_enums=True)[0]) == "SCOTLAND"
    assert float(sim7b.calculate("income_tax", 2027)[0]) == pytest.approx(
        scot_tax_27, abs=0.05
    )

    # 8. Mixed [11, "LONDON"] works in single-year and multi-year Microsimulation; [-2] raises ValueError
    mixed_ds_single = _mk_yr(
        2026,
        {"region": np.array([Region.SCOTLAND.index, "LONDON"], dtype=object)},
        n=2,
    )
    ms8_single = Microsimulation(dataset=mixed_ds_single)
    assert ms8_single.calculate("region", 2026, decode_enums=True).tolist() == [
        "SCOTLAND",
        "LONDON",
    ]
    ms8_multi = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    {
                        "region": np.array(
                            [Region.SCOTLAND.index, "LONDON"], dtype=object
                        )
                    },
                    n=2,
                ),
                _mk_yr(2026, {}, n=2),
            ]
        )
    )
    assert ms8_multi.calculate("region", 2026, decode_enums=True).tolist() == [
        "SCOTLAND",
        "LONDON",
    ]
    with pytest.raises(ValueError, match="Invalid Region enum ordinal"):
        Microsimulation(dataset=_mk_yr(2026, {"region": np.array([-2])}))

    # 9. Same-year country=["SCOTLAND", "ENGLAND"] + region=["UNKNOWN", "LONDON"] moves HH0 to Scotland (£475)
    sim9 = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    {"oa_code": ["E00023412", "E00023412"]},
                    n=2,
                    income=0.0,
                    rent=24_000.0,
                    age=25,
                ),
                _mk_yr(
                    2026,
                    {
                        "country": ["SCOTLAND", "ENGLAND"],
                        "region": ["UNKNOWN", "LONDON"],
                    },
                    n=2,
                    income=0.0,
                    rent=24_000.0,
                    age=25,
                ),
            ]
        )
    )
    assert str(sim9.calculate("brma", 2026, decode_enums=True)[0]) == "LOTHIAN"
    assert float(
        sim9.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(475.0, abs=0.5)


def test_uk_round36_regressions():
    """Round 36 UK regressions (#6-#9)."""
    import pandas as pd
    from policyengine_uk import Microsimulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system

    def _mk_yr(year, hh_cols, n=1, income=0.0, rent=24_000.0, age=40):
        ids = list(range(1, n + 1))
        hh = {
            "household_id": ids,
            "household_weight": [1.0] * n,
            "council_tax": [0.0] * n,
            "rent": [rent] * n,
            "tenure_type": ["RENT_PRIVATELY" if rent > 0 else "OWNED_OUTRIGHT"] * n,
            **hh_cols,
        }
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": [age] * n,
                    "employment_income": [income] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(hh),
        )

    # 6. Unconstrained dataset rows (no geo or region=UNKNOWN) anchor to Bromley default E00003599
    ms6_empty = Microsimulation(dataset=_mk_yr(2026, {}))
    assert str(ms6_empty.calculate("oa_code", 2026).iloc[0]) == "E00003599"
    assert (
        str(ms6_empty.calculate("local_authority", 2026, decode_enums=True).iloc[0])
        == "BROMLEY"
    )
    ms6_mix = Microsimulation(
        dataset=_mk_yr(2026, {"region": ["SCOTLAND", "UNKNOWN"]}, n=2)
    )
    assert str(ms6_mix.calculate("oa_code", 2026).iloc[1]) == "E00003599"

    # 7. Editing 2025 North East OA -> London OA carries through compatible 2026 country=ENGLAND -> 2027
    ms7 = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["E00041363"]}),
                _mk_yr(2026, {"country": ["ENGLAND"]}),
                _mk_yr(2027, {}),
            ]
        )
    )
    ms7.set_input("oa_code", 2025, "E00003599")
    assert str(ms7.calculate("oa_code", 2027).iloc[0]) == "E00003599"
    assert float(
        ms7.calculate("uc_housing_costs_element", "2027-05").iloc[0]
    ) == pytest.approx(1_295.50, abs=0.5)

    # 8. Clearing 2027 OA to UNKNOWN after North East 2025 -> Scotland 2026 -> London 2027 carries Scotland (£750)
    ms8 = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"region": ["NORTH_EAST"]}),
                _mk_yr(2026, {"region": ["SCOTLAND"]}),
                _mk_yr(2027, {"region": ["LONDON"]}),
            ]
        )
    )
    ms8.set_input("oa_code", 2027, "UNKNOWN")
    assert str(ms8.calculate("region", 2027, decode_enums=True).iloc[0]) == "SCOTLAND"
    assert float(
        ms8.calculate("uc_housing_costs_element", "2027-05").iloc[0]
    ) == pytest.approx(750.0, abs=0.5)

    # 9. Uprating preserves North East rent growth when 2024 supplies broader country=ENGLAND
    ds9_country = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(2023, {"region": ["NORTH_EAST"]}, rent=4_800.0),
                _mk_yr(2024, {"country": ["ENGLAND"]}, rent=4_800.0),
            ]
        ),
        system.parameters,
    )
    ds9_region = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(2023, {"region": ["NORTH_EAST"]}, rent=4_800.0),
                _mk_yr(2024, {"region": ["NORTH_EAST"]}, rent=4_800.0),
            ]
        ),
        system.parameters,
    )
    uc9_country = float(
        Microsimulation(dataset=ds9_country)
        .calculate("uc_housing_costs_element", "2024-05")
        .iloc[0]
    )
    uc9_region = float(
        Microsimulation(dataset=ds9_region)
        .calculate("uc_housing_costs_element", "2024-05")
        .iloc[0]
    )
    assert uc9_country == pytest.approx(uc9_region, abs=0.05)


def test_uk_round37_regressions():
    """Round 37 UK regressions (#3-#6)."""
    import pandas as pd
    from policyengine_uk import Microsimulation, Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system

    def _mk_yr(year, hh_cols, n=1, income=0.0, rent=24_000.0, age=40, weights=None):
        ids = list(range(1, n + 1))
        hh = {
            "household_id": ids,
            "household_weight": weights if weights is not None else [1.0] * n,
            "council_tax": [0.0] * n,
            "rent": [rent] * n,
            "tenure_type": ["RENT_PRIVATELY" if rent > 0 else "OWNED_OUTRIGHT"] * n,
            **hh_cols,
        }
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": [age] * n,
                    "employment_income": [income] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(hh),
        )

    # 3. Repeated country=ENGLAND in 2026 & 2027 preserves 2027 England after 2026 Edinburgh edit
    ms3 = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["E00041363"]}),
                _mk_yr(2026, {"country": ["ENGLAND"]}),
                _mk_yr(2027, {"country": ["ENGLAND"]}),
            ]
        )
    )
    ms3.set_input("oa_code", 2026, "S00141165")
    assert str(ms3.calculate("region", 2027, decode_enums=True).iloc[0]) == "NORTH_EAST"
    assert float(
        ms3.calculate("uc_housing_costs_element", "2027-05").iloc[0]
    ) == pytest.approx(490.0, abs=0.5)

    # 4a. Subsampling remaps _dataset_year_geo_constraints so retained row 1 does not inherit row 0's England constraint
    ms4_sub = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    {"oa_code": ["E00041363", "E00041363"]},
                    n=2,
                    age=25,
                    weights=[0.0, 1.0],
                ),
                _mk_yr(
                    2026,
                    {"country": ["ENGLAND", "UNKNOWN"]},
                    n=2,
                    age=25,
                    weights=[0.0, 1.0],
                ),
                _mk_yr(
                    2027,
                    {"country": ["ENGLAND", "UNKNOWN"]},
                    n=2,
                    age=25,
                    weights=[0.0, 1.0],
                ),
            ]
        )
    )
    ms4_sub.subsample(1, time_period=2025)
    ms4_sub.set_input("oa_code", 2026, "S00141165")
    assert (
        str(ms4_sub.calculate("region", 2027, decode_enums=True).iloc[0]) == "SCOTLAND"
    )
    assert float(
        ms4_sub.calculate("uc_housing_costs_element", "2027-05").iloc[0]
    ) == pytest.approx(475.0, abs=0.5)

    # 4b. DataFrame export & reload preserves 2026 & 2027 country=ENGLAND constraints
    s4_df = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["E00041363"]}),
                _mk_yr(2026, {"country": ["ENGLAND"]}),
                _mk_yr(2027, {"country": ["ENGLAND"]}),
            ]
        )
    )
    reloaded4 = Simulation(dataset=s4_df.to_input_dataframe())
    reloaded4.set_input("oa_code", 2026, "S00141165")
    assert (
        str(reloaded4.calculate("region", 2027, decode_enums=True)[0]) == "NORTH_EAST"
    )
    assert float(
        reloaded4.calculate("uc_housing_costs_element", "2027-05")[0]
    ) == pytest.approx(490.0, abs=0.5)

    # 5. Dataset loader honors Microcosm's la_code_oa alias (Edinburgh S12000036 -> £750 UC)
    ms5 = Microsimulation(dataset=_mk_yr(2026, {"la_code_oa": ["S12000036"]}))
    assert (
        str(ms5.calculate("local_authority", 2026, decode_enums=True).iloc[0])
        == "CITY_OF_EDINBURGH"
    )
    assert float(
        ms5.calculate("uc_housing_costs_element", "2026-05").iloc[0]
    ) == pytest.approx(750.0, abs=0.5)

    # 6. Rent uprating uses London growth after moving from East of England OA to OUTER_NORTH_LONDON BRMA
    ds6_brma = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(2022, {"oa_code": ["E00078837"]}, income=26_500.0, rent=7_000.0),
                _mk_yr(
                    2023,
                    {"brma": ["OUTER_NORTH_LONDON"]},
                    income=26_500.0,
                    rent=7_000.0,
                ),
            ]
        ),
        system.parameters,
    )
    ds6_oa = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(2022, {"oa_code": ["E00078837"]}, income=26_500.0, rent=7_000.0),
                _mk_yr(2023, {"oa_code": ["E00000576"]}, income=26_500.0, rent=7_000.0),
            ]
        ),
        system.parameters,
    )
    assert float(ds6_brma[2023].household["rent"].iloc[0]) == pytest.approx(
        float(ds6_oa[2023].household["rent"].iloc[0]), abs=0.05
    )


def test_uk_round38_regressions():
    """Round 38 UK regressions (#5-#8)."""
    import numpy as np
    import pandas as pd
    from policyengine_core.data import Dataset
    from policyengine_uk import Microsimulation, Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system

    def _mk_yr(year, hh_cols, n=1, income=0.0, rent=24_000.0, age=40):
        ids = list(range(1, n + 1))
        hh = {
            "household_id": ids,
            "household_weight": [1.0] * n,
            "council_tax": [0.0] * n,
            "rent": [rent] * n,
            "tenure_type": ["RENT_PRIVATELY" if rent > 0 else "OWNED_OUTRIGHT"] * n,
            **hh_cols,
        }
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": [age] * n,
                    "employment_income": [income] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(hh),
        )

    # 5a. Legacy Core Dataset honors la_code_oa alias (Edinburgh S12000036 -> £750 UC)
    class _CoreAliasDataset(Dataset):
        name = "core_alias_la_code_oa"
        label = "Core alias"
        file_path = "synthetic_core_alias.h5"
        data_format = Dataset.TIME_PERIOD_ARRAYS

        def __init__(self):
            pass

        def load_dataset(self):
            return {
                "person_id": {2026: np.array([1])},
                "person_benunit_id": {2026: np.array([1])},
                "person_household_id": {2026: np.array([1])},
                "benunit_id": {2026: np.array([1])},
                "household_id": {2026: np.array([1])},
                "household_weight": {2026: np.array([1.0])},
                "age": {2026: np.array([40])},
                "employment_income": {2026: np.array([0.0])},
                "rent": {2026: np.array([24_000.0])},
                "tenure_type": {2026: np.array(["RENT_PRIVATELY"])},
                "council_tax": {2026: np.array([0.0])},
                "la_code_oa": {2026: np.array(["S12000036"])},
            }

    s5a = Simulation(dataset=_CoreAliasDataset())
    assert (
        str(s5a.calculate("local_authority", 2026, decode_enums=True)[0])
        == "CITY_OF_EDINBURGH"
    )
    assert float(
        s5a.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(750.0, abs=0.5)

    # 5b. DataFrame export preserves la_code_oa constraint and blank-OA move provenance
    s5b = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["S00141165"]}),
                _mk_yr(2026, {"oa_code": [""], "region": ["LONDON"]}),
            ]
        )
    )
    s5b_df = s5b.to_input_dataframe()
    s5b.set_input("oa_code", 2026, "")
    reloaded5b = Simulation(dataset=s5b_df)
    reloaded5b.set_input("oa_code", 2026, "")
    assert float(
        reloaded5b.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(
        float(s5b.calculate("uc_housing_costs_element", "2026-05")[0]), abs=0.5
    )
    assert float(
        reloaded5b.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(1_295.50, abs=1.0)

    s5c = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["S00141165"]}),
                _mk_yr(2026, {"la_code_oa": ["S12000036"]}),
            ]
        )
    )
    reloaded5c = Simulation(dataset=s5c.to_input_dataframe())
    reloaded5c.set_input("oa_code", 2025, "E00000001")
    assert (
        str(reloaded5c.calculate("local_authority", 2026, decode_enums=True)[0])
        == "CITY_OF_EDINBURGH"
    )
    assert float(
        reloaded5c.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(750.0, abs=0.5)

    # 6. In-place build_from_situation resets dataset provenance maps
    s6 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["E00041363"]}),
                _mk_yr(2026, {"oa_code": [""], "country": ["ENGLAND"]}),
            ]
        )
    )
    sit6 = {
        "people": {
            "p": {"age": {2025: 40, 2026: 40}, "employment_income": {2025: 0, 2026: 0}}
        },
        "benunits": {"b": {"members": ["p"]}},
        "households": {
            "h": {
                "members": ["p"],
                "rent": {2025: 24_000, 2026: 24_000},
                "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
                "oa_code": {2025: "S00141165", 2026: "E00000001"},
            }
        },
    }
    s6.build_from_situation(sit6)
    s6.set_input("oa_code", 2026, "")
    assert (
        str(s6.calculate("local_authority", 2026, decode_enums=True)[0])
        == "CITY_OF_EDINBURGH"
    )
    assert float(
        s6.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(750.0, abs=0.5)

    # 7. Repeating 2022's stale OUTER_NORTH_LONDON carries East of England OA E00078837,
    # whereas introducing OUTER_NORTH_LONDON fresh in 2023 moves rent uprating to London.
    ds7_stale_repeat = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2022,
                    {"oa_code": ["E00078837"], "brma": ["OUTER_NORTH_LONDON"]},
                    income=26_500.0,
                    rent=7_000.0,
                ),
                _mk_yr(
                    2023,
                    {"brma": ["OUTER_NORTH_LONDON"]},
                    income=26_500.0,
                    rent=7_000.0,
                ),
            ]
        ),
        system.parameters,
    )
    ds7_eoe_ctrl = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2022,
                    {"oa_code": ["E00078837"]},
                    income=26_500.0,
                    rent=7_000.0,
                ),
                _mk_yr(
                    2023,
                    {"oa_code": ["E00078837"]},
                    income=26_500.0,
                    rent=7_000.0,
                ),
            ]
        ),
        system.parameters,
    )
    assert float(ds7_stale_repeat[2023].household["rent"].iloc[0]) == pytest.approx(
        float(ds7_eoe_ctrl[2023].household["rent"].iloc[0]), abs=0.05
    )
    ds7_brma_move = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2022,
                    {"oa_code": ["E00078837"]},
                    income=26_500.0,
                    rent=7_000.0,
                ),
                _mk_yr(
                    2023,
                    {"brma": ["OUTER_NORTH_LONDON"]},
                    income=26_500.0,
                    rent=7_000.0,
                ),
            ]
        ),
        system.parameters,
    )
    ds7_oa = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2022,
                    {"oa_code": ["E00078837"], "brma": ["OUTER_NORTH_LONDON"]},
                    income=26_500.0,
                    rent=7_000.0,
                ),
                _mk_yr(
                    2023,
                    {"oa_code": ["E00000576"]},
                    income=26_500.0,
                    rent=7_000.0,
                ),
            ]
        ),
        system.parameters,
    )
    assert float(ds7_brma_move[2023].household["rent"].iloc[0]) == pytest.approx(
        float(ds7_oa[2023].household["rent"].iloc[0]), abs=0.05
    )


def test_uk_round39_regressions():
    """Round 39 UK regressions (#4-#6)."""
    import numpy as np
    import pandas as pd
    from policyengine_core.data import Dataset
    from policyengine_uk import Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )

    def _mk_yr(year, hh_cols, n=1, income=0.0, rent=24_000.0, age=40):
        ids = list(range(1, n + 1))
        hh = {
            "household_id": ids,
            "household_weight": [1.0] * n,
            "council_tax": [0.0] * n,
            "rent": [rent] * n,
            "tenure_type": ["RENT_PRIVATELY" if rent > 0 else "OWNED_OUTRIGHT"] * n,
            **hh_cols,
        }
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": [age] * n,
                    "employment_income": [income] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(hh),
        )

    # 4. Legacy Core Dataset merges la_code_oa and local_authority_code elementwise regardless of key order
    for first_key, second_key in (
        ("la_code_oa", "local_authority_code"),
        ("local_authority_code", "la_code_oa"),
    ):

        class _CoexistAliasDataset(Dataset):
            name = f"core_coexist_{first_key}"
            label = "Core coexist"
            file_path = "synthetic_coexist.h5"
            data_format = Dataset.TIME_PERIOD_ARRAYS

            def __init__(self):
                pass

            def load_dataset(self):
                base = {
                    "person_id": {2026: np.array([1, 2])},
                    "person_benunit_id": {2026: np.array([1, 2])},
                    "person_household_id": {2026: np.array([1, 2])},
                    "benunit_id": {2026: np.array([1, 2])},
                    "household_id": {2026: np.array([1, 2])},
                    "household_weight": {2026: np.array([1.0, 1.0])},
                    "age": {2026: np.array([40, 40])},
                    "employment_income": {2026: np.array([0.0, 0.0])},
                    "rent": {2026: np.array([24_000.0, 24_000.0])},
                    "tenure_type": {
                        2026: np.array(["RENT_PRIVATELY", "RENT_PRIVATELY"])
                    },
                    "council_tax": {2026: np.array([0.0, 0.0])},
                }
                vals = {
                    "la_code_oa": np.array(["S12000036", ""]),
                    "local_authority_code": np.array(["", "E09000001"]),
                }
                base[first_key] = {2026: vals[first_key]}
                base[second_key] = {2026: vals[second_key]}
                return base

        s4 = Simulation(dataset=_CoexistAliasDataset())
        las4 = s4.calculate("local_authority", 2026, decode_enums=True).tolist()
        assert las4 == ["CITY_OF_EDINBURGH", "CITY_OF_LONDON"]
        uc4 = s4.calculate("uc_housing_costs_element", "2026-05").tolist()
        assert float(uc4[0]) == pytest.approx(750.0, abs=0.5)
        assert float(uc4[1]) == pytest.approx(1_439.97, abs=1.0)

    # 5. Clearing an already-blank 2026 OA with explicit region=LONDON is idempotent (source and reload)
    s5 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["S00141165"]}),
                _mk_yr(2026, {"oa_code": [""], "region": ["LONDON"]}),
            ]
        )
    )
    df5 = s5.to_input_dataframe()
    for _ in range(2):
        s5.set_input("oa_code", 2026, "")
        assert float(
            s5.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(1_295.50, abs=1.0)
    re5 = Simulation(dataset=df5)
    for _ in range(2):
        re5.set_input("oa_code", 2026, "")
        assert float(
            re5.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(1_295.50, abs=1.0)

    # 6. Pinned Central London OA (E00000001) after 2025 Scotland edit survives DataFrame reload (£1,439.97)
    s6 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["E00000001"]}),
                _mk_yr(2026, {"oa_code": [""], "region": ["LONDON"]}),
            ]
        )
    )
    s6.set_input("oa_code", 2025, "S00141165")
    assert float(
        s6.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(1_439.97, abs=1.0)
    re6 = Simulation(dataset=s6.to_input_dataframe())
    assert str(re6.calculate("oa_code", 2026)[0]) == "E00000001"
    assert float(
        re6.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(1_439.97, abs=1.0)


def test_uk_round40_regressions():
    """Round 40 UK regressions (#3-#7)."""
    import numpy as np
    import pandas as pd
    from policyengine_core.data import Dataset
    from policyengine_uk import Microsimulation, Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system

    def _mk_yr(year, hh_cols, n=1, income=0.0, rent=24_000.0, age=40):
        ids = list(range(1, n + 1))
        hh = {
            "household_id": ids,
            "household_weight": [1.0] * n,
            "council_tax": [0.0] * n,
            "rent": [rent] * n,
            "tenure_type": ["RENT_PRIVATELY" if rent > 0 else "OWNED_OUTRIGHT"] * n,
            **hh_cols,
        }
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": [age] * n,
                    "employment_income": [income] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(hh),
        )

    # 3. Equivalent period keys (2026 vs "2026" vs "year:2026:1") merge elementwise
    for alias_tp in ("2026", "year:2026:1"):

        class _MixedPeriodKeyDataset(Dataset):
            name = f"core_mixed_tp_{alias_tp}"
            label = "Core mixed period key"
            file_path = "synthetic_mixed_tp.h5"
            data_format = Dataset.TIME_PERIOD_ARRAYS

            def __init__(self):
                pass

            def load_dataset(self):
                return {
                    "person_id": {2026: np.array([1, 2])},
                    "person_benunit_id": {2026: np.array([1, 2])},
                    "person_household_id": {2026: np.array([1, 2])},
                    "benunit_id": {2026: np.array([1, 2])},
                    "household_id": {2026: np.array([1, 2])},
                    "household_weight": {2026: np.array([1.0, 1.0])},
                    "age": {2026: np.array([40, 40])},
                    "employment_income": {2026: np.array([0.0, 0.0])},
                    "rent": {2026: np.array([24_000.0, 24_000.0])},
                    "tenure_type": {
                        2026: np.array(["RENT_PRIVATELY", "RENT_PRIVATELY"])
                    },
                    "council_tax": {2026: np.array([0.0, 0.0])},
                    "local_authority_code": {2026: np.array(["", "E09000001"])},
                    "la_code_oa": {alias_tp: np.array(["S12000036", ""])},
                }

        s3 = Simulation(dataset=_MixedPeriodKeyDataset())
        assert s3.calculate("local_authority", 2026, decode_enums=True).tolist() == [
            "CITY_OF_EDINBURGH",
            "CITY_OF_LONDON",
        ]
        uc3 = s3.calculate("uc_housing_costs_element", "2026-05").tolist()
        assert float(uc3[0]) == pytest.approx(750.0, abs=0.5)
        assert float(uc3[1]) == pytest.approx(1_439.97, abs=1.0)

    # 4. Flat multi-household situation merges complementary alias arrays elementwise
    s4 = Simulation(
        situation={
            "age": {2026: [40, 40]},
            "employment_income": {2026: [0, 0]},
            "rent": {2026: [24_000, 24_000]},
            "tenure_type": {2026: ["RENT_PRIVATELY", "RENT_PRIVATELY"]},
            "la_code_oa": {2026: ["S12000036", ""]},
            "local_authority_code": {2026: ["", "E09000001"]},
        }
    )
    uc4 = s4.calculate("uc_housing_costs_element", "2026-05").tolist()
    assert float(uc4[0]) == pytest.approx(750.0, abs=0.5)
    assert float(uc4[1]) == pytest.approx(1_439.97, abs=1.0)

    # 5. Legacy Core Dataset accepts compatible historical Carlisle E07000028 + successor Cumberland E06000063
    class _HistCumberlandDataset(Dataset):
        name = "core_hist_cumberland"
        label = "Core hist cumberland"
        file_path = "synthetic_hist_cumberland.h5"
        data_format = Dataset.TIME_PERIOD_ARRAYS

        def __init__(self):
            pass

        def load_dataset(self):
            return {
                "person_id": {2022: np.array([1])},
                "person_benunit_id": {2022: np.array([1])},
                "person_household_id": {2022: np.array([1])},
                "benunit_id": {2022: np.array([1])},
                "household_id": {2022: np.array([1])},
                "household_weight": {2022: np.array([1.0])},
                "age": {2022: np.array([40])},
                "employment_income": {2022: np.array([0.0])},
                "rent": {2022: np.array([12_000.0])},
                "tenure_type": {2022: np.array(["RENT_PRIVATELY"])},
                "council_tax": {2022: np.array([0.0])},
                "oa_code": {2022: np.array(["E00096975"])},
                "local_authority_code": {2022: np.array(["E07000028"])},
                "la_code_oa": {2022: np.array(["E06000063"])},
            }

    s5 = Simulation(dataset=_HistCumberlandDataset())
    assert str(s5.calculate("oa_code", 2022)[0]) == "E00096975"
    assert float(
        s5.calculate("uc_housing_costs_element", "2022-05")[0]
    ) == pytest.approx(350.01, abs=1.0)

    # 6. Clearing a retained 2026 OA after 2025 Scotland edit respects explicit region=LONDON (source & reload)
    s6 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["E00000001"]}),
                _mk_yr(2026, {"oa_code": [""], "region": ["LONDON"]}),
            ]
        )
    )
    s6.set_input("oa_code", 2025, "S00141165")
    df6 = s6.to_input_dataframe()
    s6.set_input("oa_code", 2026, "")
    assert str(s6.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"
    assert float(
        s6.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(1_439.97, abs=1.0)
    re6 = Simulation(dataset=df6)
    re6.set_input("oa_code", 2026, "")
    assert str(re6.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"
    assert float(
        re6.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(1_439.97, abs=1.0)

    # 7. Uprating preserves Wales for 2022 WALES+BRECON_AND_RADNOR -> 2023 BRECON_AND_RADNOR (matches W00002276)
    ds7_brma = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2022,
                    {"region": ["WALES"], "brma": ["BRECON_AND_RADNOR"]},
                    rent=3_000.0,
                ),
                _mk_yr(2023, {"brma": ["BRECON_AND_RADNOR"]}, rent=3_000.0),
            ]
        ),
        system.parameters,
    )
    ds7_oa = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(2022, {"oa_code": ["W00002276"]}, rent=3_000.0),
                _mk_yr(2023, {"oa_code": ["W00002276"]}, rent=3_000.0),
            ]
        ),
        system.parameters,
    )
    assert float(ds7_brma[2023].household["rent"].iloc[0]) == pytest.approx(
        float(ds7_oa[2023].household["rent"].iloc[0]), abs=0.05
    )


def test_uk_round41_regressions():
    """Round 41 UK regressions (#3-#5)."""
    import numpy as np
    import pandas as pd
    from policyengine_core.data import Dataset
    from policyengine_uk import Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system

    def _mk_yr(year, hh_cols, n=1, income=0.0, rent=24_000.0, age=40):
        ids = list(range(1, n + 1))
        hh = {
            "household_id": ids,
            "household_weight": [1.0] * n,
            "council_tax": [0.0] * n,
            "rent": [rent] * n,
            "tenure_type": ["RENT_PRIVATELY" if rent > 0 else "OWNED_OUTRIGHT"] * n,
            **hh_cols,
        }
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": [age] * n,
                    "employment_income": [income] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(hh),
        )

    # 3. Harrogate E07000165 + North Yorkshire E06000065 preserves Harrogate (£524.99) in Core Dataset & flat situation
    class _HarrogateCoreDataset(Dataset):
        name = "core_harrogate_ny"
        label = "Core Harrogate + North Yorkshire"
        file_path = "synthetic_harrogate.h5"
        data_format = Dataset.TIME_PERIOD_ARRAYS

        def __init__(self):
            pass

        def load_dataset(self):
            return {
                "person_id": {2022: np.array([1])},
                "person_benunit_id": {2022: np.array([1])},
                "person_household_id": {2022: np.array([1])},
                "benunit_id": {2022: np.array([1])},
                "household_id": {2022: np.array([1])},
                "household_weight": {2022: np.array([1.0])},
                "age": {2022: np.array([40])},
                "employment_income": {2022: np.array([0.0])},
                "rent": {2022: np.array([12_000.0])},
                "tenure_type": {2022: np.array(["RENT_PRIVATELY"])},
                "council_tax": {2022: np.array([0.0])},
                "local_authority_code": {2022: np.array(["E07000165"])},
                "la_code_oa": {2022: np.array(["E06000065"])},
            }

    s3_core = Simulation(dataset=_HarrogateCoreDataset())
    assert float(
        s3_core.calculate("uc_housing_costs_element", "2022-05")[0]
    ) == pytest.approx(524.99, abs=1.0)

    s3_flat = Simulation(
        situation={
            "age": {2022: 40},
            "employment_income": {2022: 0},
            "rent": {2022: 12_000},
            "tenure_type": {2022: "RENT_PRIVATELY"},
            "local_authority_code": {2022: "E07000165"},
            "la_code_oa": {2022: "E06000065"},
        }
    )
    assert float(
        s3_flat.calculate("uc_housing_costs_element", "2022-05")[0]
    ) == pytest.approx(524.99, abs=1.0)

    # 4. Explicit E00000001 in both 2025 & 2026 plus explicit region=LONDON in 2026 preserves London on clear after 2025 Scotland edit
    s4 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["E00000001"]}),
                _mk_yr(2026, {"oa_code": ["E00000001"], "region": ["LONDON"]}),
            ]
        )
    )
    df4 = s4.to_input_dataframe()
    s4.set_input("oa_code", 2025, "S00141165")
    s4.set_input("oa_code", 2026, "")
    assert str(s4.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"
    assert float(
        s4.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(1_439.97, abs=1.0)
    re4 = Simulation(dataset=df4)
    re4.set_input("oa_code", 2025, "S00141165")
    re4.set_input("oa_code", 2026, "")
    assert str(re4.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"
    assert float(
        re4.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(1_439.97, abs=1.0)

    # 5. Omitted-geography dataset defaults to London rent uprating matching explicit E00003599
    ds5_omit = apply_uprating(
        UKMultiYearDataset(
            datasets=[_mk_yr(y, {}, rent=8_400.0) for y in range(2022, 2027)]
        ),
        system.parameters,
    )
    ds5_lon = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(y, {"oa_code": ["E00003599"]}, rent=8_400.0)
                for y in range(2022, 2027)
            ]
        ),
        system.parameters,
    )
    assert float(ds5_omit[2026].household["rent"].iloc[0]) == pytest.approx(
        float(ds5_lon[2026].household["rent"].iloc[0]), abs=0.05
    )


def test_uk_round42_regressions():
    """Round 42 UK regressions (#4-#6): missing-geo sentinel rent uprating, DataFrame export narrower LA, situation explicit region."""
    import pandas as pd
    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system

    def _mk_yr(year: int, hh_extra: dict, *, rent: float = 24_000.0):
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_benunit_id": [1],
                    "person_household_id": [1],
                    "age": [40],
                    "employment_income": [0.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "rent": [rent],
                    "tenure_type": ["RENT_PRIVATELY"],
                    "council_tax": [0.0],
                    **hh_extra,
                }
            ),
        )

    # 4. Missing-geography sentinels (oa_code="", oa_code="UNKNOWN", region="UNKNOWN") match explicit E00003599 London rent uprating
    ds_lon = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_yr(y, {"oa_code": ["E00003599"]}, rent=8_400.0)
                for y in range(2022, 2027)
            ]
        ),
        system.parameters,
    )
    expected_rent_2026 = float(ds_lon[2026].household["rent"].iloc[0])
    for sentinel_geo in (
        {"oa_code": [""]},
        {"oa_code": ["UNKNOWN"]},
        {"region": ["UNKNOWN"]},
    ):
        ds_sent = apply_uprating(
            UKMultiYearDataset(
                datasets=[
                    _mk_yr(y, sentinel_geo, rent=8_400.0) for y in range(2022, 2027)
                ]
            ),
            system.parameters,
        )
        assert float(ds_sent[2026].household["rent"].iloc[0]) == pytest.approx(
            expected_rent_2026, abs=0.05
        )
        sim_sent = Simulation(dataset=ds_sent)
        assert float(
            sim_sent.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(923.62, abs=0.5)

    # 5. DataFrame export preserves narrower Harrogate E07000165 over successor E06000065
    harrogate_oa = resolve_oa_code({"local_authority_code": "E07000165"}).anchor
    craven_oa = resolve_oa_code({"local_authority_code": "E07000163"}).anchor
    s5 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2021, {"oa_code": [harrogate_oa]}, rent=12_000.0),
                _mk_yr(
                    2022,
                    {
                        "oa_code": [harrogate_oa],
                        "local_authority_code": ["E07000165"],
                        "la_code_oa": ["E06000065"],
                    },
                    rent=12_000.0,
                ),
            ]
        )
    )
    df5 = s5.to_input_dataframe()
    assert str(df5["local_authority_code__2022"].iloc[0]) == "E07000165"
    for sim_i in (s5, Simulation(dataset=df5)):
        sim_i.set_input("oa_code", 2021, craven_oa)
        sim_i.set_input("oa_code", 2022, "")
        assert float(
            sim_i.calculate("uc_housing_costs_element", "2022-05")[0]
        ) == pytest.approx(524.99, abs=1.0)

    # 6. Flat and nested situations preserve explicit 2026 region="LONDON" on OA clear after 2025 Edinburgh edit
    s6_flat = Simulation(
        situation={
            "age": {2025: 40, 2026: 40},
            "employment_income": {2025: 0, 2026: 0},
            "rent": {2025: 24_000, 2026: 24_000},
            "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
            "oa_code": {2025: "E00000001", 2026: "E00000001"},
            "region": {2026: "LONDON"},
        }
    )
    s6_nested = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2025: 40, 2026: 40},
                    "employment_income": {2025: 0, 2026: 0},
                }
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "rent": {2025: 24_000, 2026: 24_000},
                    "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
                    "oa_code": {2025: "E00000001", 2026: "E00000001"},
                    "region": {2026: "LONDON"},
                }
            },
        }
    )
    for sim_s in (s6_flat, s6_nested):
        sim_s.set_input("oa_code", 2025, "S00141165")
        sim_s.set_input("oa_code", 2026, "")
        assert str(sim_s.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"
        assert float(
            sim_s.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(1_439.97, abs=1.0)


def test_uk_round43_regressions():
    """Round 43 UK regressions (4 P1s): post-init set_input region preserved on OA clear, DataFrame reload of repeated explicit region, itl1_code TLI matches region LONDON dataset default, invalid region axis ordinal raises."""
    import pandas as pd
    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

    def _mk_yr(year: int, hh_extra: dict, *, rent: float = 24_000.0):
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_benunit_id": [1],
                    "person_household_id": [1],
                    "age": [40],
                    "employment_income": [0.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "rent": [rent],
                    "tenure_type": ["RENT_PRIVATELY"],
                    "council_tax": [0.0],
                    **hh_extra,
                }
            ),
        )

    # 1. Region set after construction via set_input survives OA clear after 2025 Scotland edit
    s1 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2025: 40, 2026: 40},
                    "employment_income": {2025: 0, 2026: 0},
                }
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "rent": {2025: 24_000, 2026: 24_000},
                    "tenure_type": {2025: "RENT_PRIVATELY", 2026: "RENT_PRIVATELY"},
                    "oa_code": {2025: "E00000001", 2026: "E00000001"},
                }
            },
        }
    )
    s1.set_input("region", 2026, "LONDON")
    s1.set_input("oa_code", 2025, "S00141165")
    s1.set_input("oa_code", 2026, "")
    assert str(s1.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"
    assert float(
        s1.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(1_439.97, abs=1.0)

    # 2. DataFrame reload preserves repeated explicit region="LONDON" across both years
    s2 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["E00000001"], "region": ["LONDON"]}),
                _mk_yr(2026, {"oa_code": ["E00000001"], "region": ["LONDON"]}),
            ]
        )
    )
    df2 = s2.to_input_dataframe()
    for sim_i in (s2, Simulation(dataset=df2)):
        sim_i.set_input("oa_code", 2025, "S00141165")
        sim_i.set_input("oa_code", 2026, "")
        assert str(sim_i.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"
        assert float(
            sim_i.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(1_439.97, abs=1.0)

    # 3. itl1_code="TLI" matches region="LONDON" dataset default OA (E00003599, £1,295.50)
    s3_tli = Simulation(dataset=_mk_yr(2026, {"itl1_code": ["TLI"]}))
    s3_lon = Simulation(dataset=_mk_yr(2026, {"region": ["LONDON"]}))
    assert str(s3_tli.calculate("oa_code", 2026)[0]) == str(
        s3_lon.calculate("oa_code", 2026)[0]
    )
    assert float(
        s3_tli.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(
        float(s3_lon.calculate("uc_housing_costs_element", "2026-05")[0]), abs=0.05
    )

    # 4. Invalid region axis ordinal raises GeographyConflictError instead of defaulting to London
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {"p": {"age": {2026: 40}}},
                "benunits": {"b": {"members": ["p"]}},
                "households": {"h": {"members": ["p"]}},
                "axes": [
                    [
                        {
                            "name": "region",
                            "min": 11,
                            "max": 99,
                            "count": 2,
                            "period": 2026,
                        }
                    ]
                ],
            }
        )


def test_uk_round44_regressions():
    """Round 44 UK regressions (#1, #9-#12): int16-overflow region axis, reasserting OA preserves region, repeated region beside blank OA, unloadable DataFrame round-trips, coarse dataset move default consistency."""
    import pandas as pd
    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

    def _mk_yr(year: int, hh_extra: dict, *, rent: float = 24_000.0, n: int = 1):
        ids = list(range(1, n + 1))
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": [40] * n,
                    "employment_income": [0.0] * n,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": [1.0] * n,
                    "rent": [rent] * n,
                    "tenure_type": ["RENT_PRIVATELY"] * n,
                    "council_tax": [0.0] * n,
                    **hh_extra,
                }
            ),
        )

    # 1. Region axis > 65535 (int16 wrap) raises GeographyConflictError
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {"p": {"age": {2026: 40}}},
                "benunits": {"b": {"members": ["p"]}},
                "households": {"h": {"members": ["p"]}},
                "axes": [
                    [
                        {
                            "name": "region",
                            "min": 65547,
                            "max": 65543,
                            "count": 2,
                            "period": 2026,
                        }
                    ]
                ],
            }
        )

    # 9. Reasserting the same OA in 2026 preserves independently supplied 2026 region="LONDON"
    s9 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["E00000001"]}),
                _mk_yr(2026, {"oa_code": ["E00000001"], "region": ["LONDON"]}),
            ]
        )
    )
    s9.set_input("oa_code", 2026, "E00000001")
    s9.set_input("oa_code", 2025, "S00141165")
    s9.set_input("oa_code", 2026, "")
    assert str(s9.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"
    assert float(
        s9.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(1_439.97, abs=1.0)

    # 10. Repeated compatible region="LONDON" beside blank 2026 OA preserves London when 2025 OA changes
    s10 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2025, {"oa_code": ["E00000001"], "region": ["LONDON"]}),
                _mk_yr(2026, {"oa_code": [""], "region": ["LONDON"]}),
            ]
        )
    )
    s10.set_input("oa_code", 2025, "S00141165")
    assert str(s10.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"
    assert float(
        s10.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(1_439.97, abs=1.0)

    # 11a & 11b. Partial brma edit [CENTRAL_LONDON, None] and display-name region="London" round-trip via DataFrame
    s11a = Simulation(
        dataset=_mk_yr(2026, {"oa_code": ["E00000001", "S00141165"]}, n=2)
    )
    s11a.set_input("brma", 2026, ["CENTRAL_LONDON", None])
    df11a = s11a.to_input_dataframe()
    re11a = Simulation(dataset=df11a)
    assert re11a.calculate("brma", 2026, decode_enums=True).tolist() == (
        s11a.calculate("brma", 2026, decode_enums=True).tolist()
    )

    s11b = Simulation(dataset=_mk_yr(2026, {"oa_code": ["E00000001"]}))
    s11b.set_input("region", 2026, "London")
    df11b = s11b.to_input_dataframe()
    re11b = Simulation(dataset=df11b)
    assert str(re11b.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"

    # 12. Coarse dataset move via set_input matches dataset-loaded default OA (E00003599, £1,295.50)
    for var_n, val_n in (("region", "LONDON"), ("itl1_code", "TLI")):
        s12_loaded = Simulation(
            dataset=UKMultiYearDataset(
                datasets=[
                    _mk_yr(2025, {"oa_code": ["S00141165"]}),
                    _mk_yr(2026, {var_n: [val_n]}),
                ]
            )
        )
        s12_edited = Simulation(
            dataset=UKMultiYearDataset(
                datasets=[
                    _mk_yr(2025, {"oa_code": ["S00141165"]}),
                    _mk_yr(2026, {}),
                ]
            )
        )
        s12_edited.set_input(var_n, 2026, val_n)
        assert str(s12_edited.calculate("oa_code", 2026)[0]) == str(
            s12_loaded.calculate("oa_code", 2026)[0]
        )
        assert float(
            s12_edited.calculate("uc_housing_costs_element", "2026-05")[0]
        ) == pytest.approx(
            float(s12_loaded.calculate("uc_housing_costs_element", "2026-05")[0]),
            abs=0.05,
        )


def test_uk_round45_regressions():
    """Round 45 regressions: grouped enum axis bounds, per-key stale UK legacy tracking, situation vs dataset BRMA default on set_input, blank bytes OA, and UNKNOWN BRMA sentinel."""
    import pandas as pd
    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

    def _mk_yr(year: int, hh_extra: dict, n: int = 1) -> UKSingleYearDataset:
        ids = list(range(1, n + 1))
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "age": [35.0] * n,
                    "employment_income": [0.0] * n,
                    "person_household_id": ids,
                    "person_benunit_id": ids,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": [1.0] * n,
                    "rent": [24_000.0] * n,
                    "tenure_type": ["RENT_PRIVATELY"] * n,
                    "council_tax": [0.0] * n,
                    **hh_extra,
                }
            ),
        )

    # 1. Grouped enum axis with count=1 following a 2-point axis rejects invalid max=65547
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {"p1": {"age": {"2026": 35}}},
                "benunits": {"b1": {"members": ["p1"]}},
                "households": {"h1": {"members": ["p1"]}},
                "axes": [
                    [
                        {
                            "name": "council_tax",
                            "min": 0,
                            "max": 1000,
                            "count": 2,
                            "period": "2026",
                        },
                        {
                            "name": "region",
                            "min": 7,
                            "max": 65547,
                            "count": 1,
                            "period": "2026",
                        },
                    ]
                ],
            }
        )

    # 8. One stale 2025 field (country="SCOTLAND") beside compatible region="LONDON" does NOT erase explicit 2026 region="LONDON"
    s8 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    {
                        "oa_code": ["E00000001"],
                        "region": ["LONDON"],
                        "country": ["SCOTLAND"],
                    },
                ),
                _mk_yr(2026, {"oa_code": [""], "region": ["LONDON"]}),
            ]
        )
    )
    s8.set_input("oa_code", 2025, "S00141165")
    assert str(s8.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"
    assert float(s8.calculate("uc_housing_costs_element", 2026)[0]) > 15_000.0

    # 9. Situation set_input("region", 2026, "LONDON") keeps situation default E00000001 (£1,439.97), not dataset default E00003599 (£1,295.50)
    s9_direct = Simulation(
        situation={
            "people": {"p1": {"age": {"2026": 35}}},
            "benunits": {"b1": {"members": ["p1"]}},
            "households": {
                "h1": {
                    "members": ["p1"],
                    "region": {"2026": "LONDON"},
                    "rent": {"2026": 24_000.0},
                    "tenure_type": {"2026": "RENT_PRIVATELY"},
                }
            },
        }
    )
    s9_edited = Simulation(
        situation={
            "people": {"p1": {"age": {"2026": 35}}},
            "benunits": {"b1": {"members": ["p1"]}},
            "households": {
                "h1": {
                    "members": ["p1"],
                    "oa_code": {"2026": "S00141165"},
                    "rent": {"2026": 24_000.0},
                    "tenure_type": {"2026": "RENT_PRIVATELY"},
                }
            },
        }
    )
    s9_edited.set_input("region", 2026, "LONDON")
    assert str(s9_edited.calculate("oa_code", 2026)[0]) == str(
        s9_direct.calculate("oa_code", 2026)[0]
    )
    assert float(
        s9_edited.calculate("uc_housing_costs_element", "2026-05")[0]
    ) == pytest.approx(
        float(s9_direct.calculate("uc_housing_costs_element", "2026-05")[0]),
        abs=0.05,
    )

    # 10. Blank byte-string OA b"" carries Edinburgh forward just like ""
    s10 = Simulation(
        situation={
            "people": {"p1": {"age": {"2025": 35}}},
            "benunits": {"b1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "oa_code": {"2025": "S00141165"}}},
        }
    )
    s10.set_input("oa_code", 2026, b"")
    assert str(s10.calculate("oa_code", 2026)[0]) == "S00141165"
    assert str(s10.calculate("region", 2026, decode_enums=True)[0]) == "SCOTLAND"

    # 11. UNKNOWN sentinel in UK BRMA column loads cleanly alongside real BRMA
    s11 = Simulation(
        dataset=_mk_yr(
            2026,
            {
                "region": ["LONDON", "SCOTLAND"],
                "brma": ["CENTRAL_LONDON", "UNKNOWN"],
            },
            n=2,
        )
    )
    assert s11.calculate("brma", 2026, decode_enums=True).tolist() == [
        "CENTRAL_LONDON",
        "LOTHIAN",
    ]


def test_uk_round46_regressions():
    """Round 46 regressions: tuple axes, per-key stale field stripping beside explicit region, legacy Core dataset UNKNOWN BRMA / authoritative OA alias / reload column-order independence, and direct apply_single_year_uprating move."""
    import numpy as np
    import pandas as pd
    from policyengine_core.data import Dataset
    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import apply_single_year_uprating

    def _mk_yr(year: int, hh_extra: dict, n: int = 1) -> UKSingleYearDataset:
        ids = list(range(1, n + 1))
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "age": [35.0] * n,
                    "employment_income": [0.0] * n,
                    "person_household_id": ids,
                    "person_benunit_id": ids,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": [1.0] * n,
                    "rent": [24_000.0] * n,
                    "tenure_type": ["RENT_PRIVATELY"] * n,
                    "council_tax": [2_000.0] * n,
                    **hh_extra,
                }
            ),
        )

    def _mk_legacy_ds(year: int, hh_cols: dict, n: int = 1) -> Dataset:
        ids = np.arange(1, n + 1, dtype=np.int32)
        raw = {
            "person_id": {year: ids},
            "person_benunit_id": {year: ids},
            "person_household_id": {year: ids},
            "benunit_id": {year: ids},
            "household_id": {year: ids},
            "household_weight": {year: np.ones(n, dtype=float)},
            "age": {year: np.full(n, 35.0)},
            "employment_income": {year: np.zeros(n)},
            "rent": {year: np.full(n, 24_000.0)},
            "tenure_type": {year: np.array(["RENT_PRIVATELY"] * n)},
            "council_tax": {year: np.zeros(n)},
        }
        for col, vals in hh_cols.items():
            raw[col] = {year: np.array(vals)}

        class _LegacyDS(Dataset):
            name = "legacy_test"
            label = "legacy_test"
            data_format = Dataset.TIME_PERIOD_ARRAYS
            time_period = year
            file_path = "unused.h5"

            def generate(self):
                pass

            def load_dataset(self):
                return raw

        return _LegacyDS()

    # 7b. Tuple axes validate invalid UK region bounds
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {"p1": {"age": {"2026": 35}}},
                "benunits": {"b1": {"members": ["p1"]}},
                "households": {"h1": {"members": ["p1"]}},
                "axes": (
                    (
                        {
                            "name": "region",
                            "min": 65543,
                            "max": 65547,
                            "count": 2,
                            "period": "2026",
                        },
                    ),
                ),
            }
        )

    # 8. Repeated stale country="SCOTLAND" beside valid region="LONDON" in 2026 strips only stale country and keeps London
    s8 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    {
                        "oa_code": ["E00000001"],
                        "region": ["LONDON"],
                        "country": ["SCOTLAND"],
                    },
                ),
                _mk_yr(
                    2026,
                    {
                        "oa_code": [""],
                        "region": ["LONDON"],
                        "country": ["SCOTLAND"],
                    },
                ),
            ]
        )
    )
    assert str(s8.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"
    s8.set_input("oa_code", 2025, "S00141165")
    assert str(s8.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"

    # 9. Legacy Core Dataset.TIME_PERIOD_ARRAYS with UNKNOWN BRMA loads cleanly
    s9 = Simulation(
        dataset=_mk_legacy_ds(
            2026,
            {"region": ["LONDON", "SCOTLAND"], "brma": ["CENTRAL_LONDON", "UNKNOWN"]},
            n=2,
        )
    )
    assert s9.calculate("brma", 2026, decode_enums=True).tolist() == [
        "CENTRAL_LONDON",
        "LOTHIAN",
    ]

    # 10. Legacy Core Dataset with authoritative oa_code ignores conflicting la_code_oa/local_authority_code
    s10 = Simulation(
        dataset=_mk_legacy_ds(
            2026,
            {
                "oa_code": ["S00141165"],
                "local_authority_code": ["S12000036"],
                "la_code_oa": ["E09000001"],
            },
        )
    )
    assert str(s10.calculate("oa_code", 2026)[0]) == "S00141165"
    assert str(s10.calculate("region", 2026, decode_enums=True)[0]) == "SCOTLAND"

    # 11. Reloading legacy Core dataset onto existing Simulation is column-order independent
    s11 = Simulation(dataset=_mk_yr(2026, {"oa_code": ["E00000001"]}))
    s11.build_from_dataset(
        _mk_legacy_ds(2026, {"oa_code": ["S00141165"], "region": ["WALES"]})
    )
    assert str(s11.calculate("oa_code", 2026)[0]) == "S00141165"
    assert str(s11.calculate("region", 2026, decode_enums=True)[0]) == "SCOTLAND"

    # 12. Direct apply_single_year_uprating honors current-year move (2024 London OA -> 2025 blank OA + Scotland)
    d24 = _mk_yr(2024, {"oa_code": ["E00000001"], "region": ["LONDON"]})
    d25_move = _mk_yr(2025, {"oa_code": [""], "region": ["SCOTLAND"]})
    d25_explicit = _mk_yr(2025, {"oa_code": ["S00141165"], "region": ["SCOTLAND"]})
    params = s11.tax_benefit_system.parameters
    up_move = apply_single_year_uprating(d25_move, d24, params)
    up_explicit = apply_single_year_uprating(d25_explicit, d24, params)
    assert float(up_move.household["rent"].iloc[0]) == pytest.approx(
        float(up_explicit.household["rent"].iloc[0]), abs=0.05
    )
    assert float(up_move.household["council_tax"].iloc[0]) == pytest.approx(
        float(up_explicit.household["council_tax"].iloc[0]), abs=0.05
    )


def test_uk_round47_regressions():
    """Round 47 regressions: 3-year repeated stale country beside London, direct uprating move via itl1_code, multi-year apply_uprating with repeated stale country + itl1_code move, and legacy BRMA int ordinal beside UNKNOWN."""
    import numpy as np
    import pandas as pd
    from policyengine_core.data import Dataset
    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import (
        apply_single_year_uprating,
        apply_uprating,
    )
    from policyengine_uk.variables.household.BRMA import BRMAName

    def _mk_yr(year: int, hh_extra: dict, n: int = 1) -> UKSingleYearDataset:
        ids = list(range(1, n + 1))
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "age": [35.0] * n,
                    "employment_income": [0.0] * n,
                    "person_household_id": ids,
                    "person_benunit_id": ids,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": [1.0] * n,
                    "rent": [24_000.0] * n,
                    "tenure_type": ["RENT_PRIVATELY"] * n,
                    "council_tax": [2_000.0] * n,
                    **hh_extra,
                }
            ),
        )

    # 6. 3-year dataset repeating region="LONDON" + stale country="SCOTLAND" in 2025 & 2026 stays London
    s6 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2024,
                    {
                        "oa_code": ["E00000001"],
                        "region": ["LONDON"],
                        "country": ["SCOTLAND"],
                    },
                ),
                _mk_yr(
                    2025,
                    {"oa_code": [""], "region": ["LONDON"], "country": ["SCOTLAND"]},
                ),
                _mk_yr(
                    2026,
                    {"oa_code": [""], "region": ["LONDON"], "country": ["SCOTLAND"]},
                ),
            ]
        )
    )
    assert str(s6.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"

    # 7. Direct apply_single_year_uprating honors Scotland move expressed via itl1_code="TLM"
    params = s6.tax_benefit_system.parameters
    d24_lon = _mk_yr(2024, {"oa_code": ["E00000001"]})
    d25_itl = _mk_yr(2025, {"oa_code": [""], "itl1_code": ["TLM"]})
    d25_exp = _mk_yr(2025, {"oa_code": ["S00141165"]})
    up_itl = apply_single_year_uprating(d25_itl, d24_lon, params)
    up_exp = apply_single_year_uprating(d25_exp, d24_lon, params)
    assert float(up_itl.household["rent"].iloc[0]) == pytest.approx(
        float(up_exp.household["rent"].iloc[0]), abs=0.05
    )
    assert float(up_itl.household["council_tax"].iloc[0]) == pytest.approx(
        float(up_exp.household["council_tax"].iloc[0]), abs=0.05
    )

    # 8. Multi-year apply_uprating strips repeated stale country="SCOTLAND" and honors Wales itl1_code="TLL"
    my_stale = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"], "country": ["SCOTLAND"]}),
            _mk_yr(
                2025,
                {"oa_code": [""], "country": ["SCOTLAND"], "itl1_code": ["TLL"]},
            ),
        ]
    )
    my_clean = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"]}),
            _mk_yr(2025, {"oa_code": [""], "itl1_code": ["TLL"]}),
        ]
    )
    up_stale = apply_uprating(my_stale, params)
    up_clean = apply_uprating(my_clean, params)
    assert float(up_stale.datasets[2025].household["rent"].iloc[0]) == pytest.approx(
        float(up_clean.datasets[2025].household["rent"].iloc[0]), abs=0.05
    )
    assert float(
        up_stale.datasets[2025].household["council_tax"].iloc[0]
    ) == pytest.approx(
        float(up_clean.datasets[2025].household["council_tax"].iloc[0]), abs=0.05
    )

    # 9. Legacy Core Dataset with integer BRMA ordinal beside UNKNOWN resolves Central London & Lothian
    ids = np.array([1, 2], dtype=np.int32)
    raw = {
        "person_id": {2026: ids},
        "person_benunit_id": {2026: ids},
        "person_household_id": {2026: ids},
        "benunit_id": {2026: ids},
        "household_id": {2026: ids},
        "household_weight": {2026: np.ones(2, dtype=float)},
        "age": {2026: np.full(2, 35.0)},
        "employment_income": {2026: np.zeros(2)},
        "rent": {2026: np.full(2, 24_000.0)},
        "tenure_type": {2026: np.array(["RENT_PRIVATELY", "RENT_PRIVATELY"])},
        "council_tax": {2026: np.zeros(2)},
        "region": {2026: np.array(["LONDON", "SCOTLAND"])},
        "brma": {
            2026: np.array([BRMAName.CENTRAL_LONDON.index, "UNKNOWN"], dtype=object)
        },
    }

    class _LegacyOrdDS(Dataset):
        name = "legacy_ord_test"
        label = "legacy_ord_test"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2026
        file_path = "unused.h5"

        def generate(self):
            pass

        def load_dataset(self):
            return raw

    s9 = Simulation(dataset=_LegacyOrdDS())
    assert s9.calculate("brma", 2026, decode_enums=True).tolist() == [
        "CENTRAL_LONDON",
        "LOTHIAN",
    ]


def test_uk_round48_regressions():
    """Round 48 regressions: direct uprating ITL1 move without prior OA column & with prior pd.NA OA, and 3-year Simulation/apply_uprating preserving stale keys across moves."""
    import pandas as pd
    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import (
        apply_single_year_uprating,
        apply_uprating,
    )

    def _mk_yr(year: int, hh_extra: dict) -> UKSingleYearDataset:
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "age": [35.0],
                    "employment_income": [0.0],
                    "person_household_id": [1],
                    "person_benunit_id": [1],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "rent": [24_000.0],
                    "tenure_type": ["RENT_PRIVATELY"],
                    "council_tax": [2_000.0],
                    **hh_extra,
                }
            ),
        )

    base_sim = Simulation(dataset=_mk_yr(2024, {"oa_code": ["E00000001"]}))
    params = base_sim.tax_benefit_system.parameters

    # 4a. Direct uprating ITL1 move when 2024 has region="LONDON" and NO oa_code column
    d24_no_oa = _mk_yr(2024, {"region": ["LONDON"]})
    d25_itl = _mk_yr(2025, {"oa_code": [""], "itl1_code": ["TLM"]})
    d25_exp = _mk_yr(2025, {"oa_code": ["S00141165"]})
    up_itl = apply_single_year_uprating(d25_itl, d24_no_oa, params)
    up_exp = apply_single_year_uprating(d25_exp, d24_no_oa, params)
    assert float(up_itl.household["rent"].iloc[0]) == pytest.approx(
        float(up_exp.household["rent"].iloc[0]), abs=0.05
    )
    assert float(up_itl.household["council_tax"].iloc[0]) == pytest.approx(
        float(up_exp.household["council_tax"].iloc[0]), abs=0.05
    )

    # 4b. Direct uprating with prior oa_code=pd.NA and omitted current oa_code column
    d24_na = _mk_yr(2024, {"oa_code": [pd.NA], "region": ["LONDON"]})
    d25_itl_no_oa = _mk_yr(2025, {"itl1_code": ["TLM"]})
    up_na = apply_single_year_uprating(d25_itl_no_oa, d24_na, params)
    assert float(up_na.household["rent"].iloc[0]) == pytest.approx(
        float(up_exp.household["rent"].iloc[0]), abs=0.05
    )

    # 5a. Simulation preserves stale country="SCOTLAND" across 2025 Wales move into 2026
    s5 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2024, {"oa_code": ["E00000001"], "country": ["SCOTLAND"]}),
                _mk_yr(
                    2025,
                    {"oa_code": [""], "country": ["SCOTLAND"], "itl1_code": ["TLL"]},
                ),
                _mk_yr(
                    2026,
                    {"oa_code": [""], "country": ["SCOTLAND"], "itl1_code": ["TLL"]},
                ),
            ]
        )
    )
    assert str(s5.calculate("region", 2025, decode_enums=True)[0]) == "WALES"
    assert str(s5.calculate("region", 2026, decode_enums=True)[0]) == "WALES"

    # 5b. apply_uprating preserves stale country="SCOTLAND" across 2025 Wales move into 2026 NI move (TLN)
    my_stale = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"], "country": ["SCOTLAND"]}),
            _mk_yr(
                2025,
                {"oa_code": [""], "country": ["SCOTLAND"], "itl1_code": ["TLL"]},
            ),
            _mk_yr(
                2026,
                {"oa_code": [""], "country": ["SCOTLAND"], "itl1_code": ["TLN"]},
            ),
        ]
    )
    my_clean = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"]}),
            _mk_yr(2025, {"oa_code": [""], "itl1_code": ["TLL"]}),
            _mk_yr(2026, {"oa_code": [""], "itl1_code": ["TLN"]}),
        ]
    )
    up_stale = apply_uprating(my_stale, params)
    up_clean = apply_uprating(my_clean, params)
    assert float(
        up_stale.datasets[2026].household["council_tax"].iloc[0]
    ) == pytest.approx(
        float(up_clean.datasets[2026].household["council_tax"].iloc[0]), abs=0.05
    )


def test_uk_round49_regressions():
    """Round 49 regressions #8 and #9."""
    import pandas as pd
    from policyengine_uk import Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import (
        apply_single_year_uprating,
        apply_uprating,
    )
    from policyengine_uk.system import system

    params = system.parameters

    def _mk_yr(yr: int, hh_extra: dict) -> UKSingleYearDataset:
        return UKSingleYearDataset(
            fiscal_year=yr,
            person=pd.DataFrame(
                dict(
                    person_id=[1],
                    person_benunit_id=[1],
                    person_household_id=[1],
                    age=[35],
                    employment_income=[0.0],
                )
            ),
            benunit=pd.DataFrame(dict(benunit_id=[1])),
            household=pd.DataFrame(
                dict(
                    household_id=[1],
                    household_weight=[1.0],
                    rent=[24_000.0],
                    council_tax=[2_000.0],
                    tenure_type=["RENT_PRIVATELY"],
                    **hh_extra,
                )
            ),
        )

    # 8. Direct apply_single_year_uprating retains prior region-only NORTH_EAST when 2025 supplies country="ENGLAND".
    d24_ne = _mk_yr(2024, {"region": ["NORTH_EAST"]})
    d25_eng = _mk_yr(2025, {"country": ["ENGLAND"]})
    up_direct = apply_single_year_uprating(d25_eng, d24_ne, params)
    up_multi = apply_uprating(UKMultiYearDataset(datasets=[d24_ne, d25_eng]), params)
    assert float(up_direct.household["rent"].iloc[0]) == pytest.approx(
        float(up_multi.datasets[2025].household["rent"].iloc[0]), abs=0.05
    )

    # 9a. Omitting oa_code in 2026 while repeating stale country="SCOTLAND" + itl1_code="TLL" stays Wales (no crash).
    s9a = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2024, {"oa_code": ["E00000001"], "country": ["SCOTLAND"]}),
                _mk_yr(
                    2025,
                    {"oa_code": [""], "country": ["SCOTLAND"], "itl1_code": ["TLL"]},
                ),
                _mk_yr(2026, {"country": ["SCOTLAND"], "itl1_code": ["TLL"]}),
            ]
        )
    )
    assert str(s9a.calculate("region", 2026, decode_enums=True)[0]) == "WALES"

    # 9b. Omitting oa_code in 2026 with ONLY repeated stale country="SCOTLAND" stays Wales in Simulation and uprating.
    my_9b = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"], "country": ["SCOTLAND"]}),
            _mk_yr(
                2025,
                {"oa_code": [""], "country": ["SCOTLAND"], "itl1_code": ["TLL"]},
            ),
            _mk_yr(2026, {"country": ["SCOTLAND"]}),
        ]
    )
    my_9b_clean = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"]}),
            _mk_yr(2025, {"oa_code": [""], "itl1_code": ["TLL"]}),
            _mk_yr(2026, {}),
        ]
    )
    s9b = Simulation(dataset=my_9b)
    assert str(s9b.calculate("region", 2026, decode_enums=True)[0]) == "WALES"
    up_9b = apply_uprating(my_9b, params)
    up_9b_clean = apply_uprating(my_9b_clean, params)
    assert float(
        up_9b.datasets[2026].household["council_tax"].iloc[0]
    ) == pytest.approx(
        float(up_9b_clean.datasets[2026].household["council_tax"].iloc[0]), abs=0.05
    )


def test_uk_round50_regressions():
    """Round 50 regression #6: stale UK provenance survives an omitted intermediate year."""
    import pandas as pd
    from policyengine_uk import Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system

    params = system.parameters

    def _mk_yr(yr: int, hh_extra: dict) -> UKSingleYearDataset:
        return UKSingleYearDataset(
            fiscal_year=yr,
            person=pd.DataFrame(
                dict(
                    person_id=[1],
                    person_benunit_id=[1],
                    person_household_id=[1],
                    age=[35],
                    employment_income=[0.0],
                )
            ),
            benunit=pd.DataFrame(dict(benunit_id=[1])),
            household=pd.DataFrame(
                dict(
                    household_id=[1],
                    household_weight=[1.0],
                    rent=[24_000.0],
                    council_tax=[2_000.0],
                    tenure_type=["RENT_PRIVATELY"],
                    **hh_extra,
                )
            ),
        )

    # 6a. 2024 E00000001 + stale country="SCOTLAND" -> 2025 itl1_code="TLL" (country omitted)
    # -> 2026 country="SCOTLAND" alone stays WALES in both Simulation and apply_uprating.
    my_omit_alone = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"], "country": ["SCOTLAND"]}),
            _mk_yr(2025, {"itl1_code": ["TLL"]}),
            _mk_yr(2026, {"country": ["SCOTLAND"]}),
        ]
    )
    my_clean = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"]}),
            _mk_yr(2025, {"itl1_code": ["TLL"]}),
            _mk_yr(2026, {}),
        ]
    )
    s6a = Simulation(dataset=my_omit_alone)
    assert str(s6a.calculate("region", 2026, decode_enums=True)[0]) == "WALES"
    up_omit = apply_uprating(my_omit_alone, params)
    up_clean = apply_uprating(my_clean, params)
    assert float(
        up_omit.datasets[2026].household["council_tax"].iloc[0]
    ) == pytest.approx(
        float(up_clean.datasets[2026].household["council_tax"].iloc[0]), abs=0.05
    )

    # 6b. Supplying itl1_code="TLL" alongside repeated stale country="SCOTLAND" in 2026 also stays WALES (no conflict).
    s6b = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2024, {"oa_code": ["E00000001"], "country": ["SCOTLAND"]}),
                _mk_yr(2025, {"itl1_code": ["TLL"]}),
                _mk_yr(2026, {"country": ["SCOTLAND"], "itl1_code": ["TLL"]}),
            ]
        )
    )
    assert str(s6b.calculate("region", 2026, decode_enums=True)[0]) == "WALES"


def test_uk_round51_regressions():
    """Round 51 regressions #4 and #5: explicit OA retains omitted stale provenance; canonical case/alias matching."""
    import pandas as pd
    from policyengine_uk import Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system

    params = system.parameters

    def _mk_yr(yr: int, hh_extra: dict) -> UKSingleYearDataset:
        return UKSingleYearDataset(
            fiscal_year=yr,
            person=pd.DataFrame(
                dict(
                    person_id=[1],
                    person_benunit_id=[1],
                    person_household_id=[1],
                    age=[35],
                    employment_income=[0.0],
                )
            ),
            benunit=pd.DataFrame(dict(benunit_id=[1])),
            household=pd.DataFrame(
                dict(
                    household_id=[1],
                    household_weight=[1.0],
                    rent=[24_000.0],
                    council_tax=[2_000.0],
                    tenure_type=["RENT_PRIVATELY"],
                    **hh_extra,
                )
            ),
        )

    # 4. Reasserting E00000001 in 2025 retains omitted stale country="SCOTLAND" into 2026.
    my4 = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"], "country": ["SCOTLAND"]}),
            _mk_yr(2025, {"oa_code": ["E00000001"]}),
            _mk_yr(2026, {"country": ["SCOTLAND"]}),
        ]
    )
    my4_clean = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"]}),
            _mk_yr(2025, {"oa_code": ["E00000001"]}),
            _mk_yr(2026, {}),
        ]
    )
    s4 = Simulation(dataset=my4)
    assert str(s4.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"
    up4 = apply_uprating(my4, params)
    up4_clean = apply_uprating(my4_clean, params)
    assert float(up4.datasets[2026].household["rent"].iloc[0]) == pytest.approx(
        float(up4_clean.datasets[2026].household["rent"].iloc[0]), abs=0.05
    )

    # 5a. Lowercase stale itl1_code="tlm" in 2026 matches stale "TLM" from 2024 -> stays WALES.
    my5a = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"], "itl1_code": ["TLM"]}),
            _mk_yr(2025, {"region": ["WALES"]}),
            _mk_yr(2026, {"itl1_code": ["tlm"]}),
        ]
    )
    my5_clean = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"]}),
            _mk_yr(2025, {"region": ["WALES"]}),
            _mk_yr(2026, {}),
        ]
    )
    s5a = Simulation(dataset=my5a)
    assert str(s5a.calculate("region", 2026, decode_enums=True)[0]) == "WALES"
    up5a = apply_uprating(my5a, params)
    up5_clean = apply_uprating(my5_clean, params)
    assert float(up5a.datasets[2026].household["council_tax"].iloc[0]) == pytest.approx(
        float(up5_clean.datasets[2026].household["council_tax"].iloc[0]), abs=0.05
    )

    # 5b. Alias region_code_oa -> region_code in 2026 also stays WALES.
    s5b = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(
                    2024,
                    {"oa_code": ["E00000001"], "region_code_oa": ["S92000003"]},
                ),
                _mk_yr(2025, {"region": ["WALES"]}),
                _mk_yr(2026, {"region_code": ["s92000003"]}),
            ]
        )
    )
    assert str(s5b.calculate("region", 2026, decode_enums=True)[0]) == "WALES"


def test_uk_round52_regressions():
    """Round 52 regressions #8-#11."""
    import pandas as pd
    from microcosm.geo import GeographyConflictError
    from policyengine_uk import Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import (
        apply_single_year_uprating,
        apply_uprating,
    )
    from policyengine_uk.system import system

    params = system.parameters

    def _mk_yr(yr: int, hh_extra: dict) -> UKSingleYearDataset:
        return UKSingleYearDataset(
            fiscal_year=yr,
            person=pd.DataFrame(
                dict(
                    person_id=[1],
                    person_benunit_id=[1],
                    person_household_id=[1],
                    age=[35],
                    employment_income=[0.0],
                )
            ),
            benunit=pd.DataFrame(dict(benunit_id=[1])),
            household=pd.DataFrame(
                dict(
                    household_id=[1],
                    household_weight=[1.0],
                    rent=[24_000.0],
                    council_tax=[2_000.0],
                    tenure_type=["RENT_PRIVATELY"],
                    **hh_extra,
                )
            ),
        )

    # 8. Column order of two stale LA-code aliases beside E00000001 must not matter.
    for cols in (
        {"local_authority_code": ["E06000065"], "la_code_oa": ["E07000165"]},
        {"la_code_oa": ["E07000165"], "local_authority_code": ["E06000065"]},
    ):
        s8 = Simulation(
            dataset=UKMultiYearDataset(
                datasets=[
                    _mk_yr(2024, {"oa_code": ["E00000001"], **cols}),
                    _mk_yr(2025, {"local_authority_code": ["E06000065"]}),
                ]
            )
        )
        assert str(s8.calculate("region", 2025, decode_enums=True)[0]) == "LONDON"

    # 9. Direct apply_single_year_uprating treats lowercase stale itl1_code="tlm" as stale (keeps London).
    d24_9 = _mk_yr(2024, {"oa_code": ["E00000001"], "itl1_code": ["TLM"]})
    d25_9 = _mk_yr(2025, {"itl1_code": ["tlm"]})
    up_dir = apply_single_year_uprating(d25_9, d24_9, params)
    up_mul = apply_uprating(UKMultiYearDataset(datasets=[d24_9, d25_9]), params)
    assert float(up_dir.household["rent"].iloc[0]) == pytest.approx(
        float(up_mul.datasets[2025].household["rent"].iloc[0]), abs=0.05
    )

    # 10. Blank region="" beside reasserted E00000001 loads cleanly and stays London.
    s10 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2024, {"oa_code": ["E00000001"], "region": ["SCOTLAND"]}),
                _mk_yr(2025, {"oa_code": ["E00000001"], "region": [""]}),
            ]
        )
    )
    assert str(s10.calculate("region", 2025, decode_enums=True)[0]) == "LONDON"

    # 11a/b. apply_uprating rejects fresh conflicting constraints and unknown explicit OA.
    with pytest.raises(GeographyConflictError):
        apply_uprating(
            UKMultiYearDataset(
                datasets=[
                    _mk_yr(2024, {"oa_code": ["E00000001"]}),
                    _mk_yr(2025, {"region": ["SCOTLAND"], "itl1_code": ["TLL"]}),
                ]
            ),
            params,
        )
    with pytest.raises(GeographyConflictError):
        apply_uprating(
            UKMultiYearDataset(
                datasets=[
                    _mk_yr(2024, {"oa_code": ["E00000001"]}),
                    _mk_yr(2025, {"oa_code": ["E99999999"]}),
                ]
            ),
            params,
        )


def test_uk_round53_regressions():
    """Round 53 #4-#5: per-source-column stale authority retention; pd.NA region cell loads cleanly."""
    import pandas as pd
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system as uk_system

    def _mk_yr(year: int, hh_cols: dict) -> UKSingleYearDataset:
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "age": [35.0],
                    "person_benunit_id": [1],
                    "person_household_id": [1],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "rent": [24_000.0],
                    "council_tax": [2_000.0],
                    "tenure_type": ["RENT_PRIVATELY"],
                    **hh_cols,
                }
            ),
        )

    # 4. Repeating local_authority_code="E06000065" in 2025 beside OA="E00000001"
    # must NOT discard omitted stale la_code_oa="S12000033" from 2024.
    ds_r53 = UKMultiYearDataset(
        datasets=[
            _mk_yr(
                2024,
                {
                    "oa_code": ["E00000001"],
                    "local_authority_code": ["E06000065"],
                    "la_code_oa": ["S12000033"],
                },
            ),
            _mk_yr(
                2025,
                {
                    "oa_code": ["E00000001"],
                    "local_authority_code": ["E06000065"],
                },
            ),
            _mk_yr(
                2026,
                {
                    "la_code_oa": ["S12000033"],
                },
            ),
        ]
    )
    sim4 = Simulation(dataset=ds_r53)
    assert str(sim4.calculate("oa_code", 2026)[0]) == "E00000001"

    params = uk_system.parameters
    up4 = apply_uprating(ds_r53, params)
    ds_ctrl = UKMultiYearDataset(
        datasets=[
            _mk_yr(
                2024,
                {
                    "oa_code": ["E00000001"],
                    "local_authority_code": ["E06000065"],
                    "la_code_oa": ["S12000033"],
                },
            ),
            _mk_yr(2025, {"oa_code": ["E00000001"]}),
            _mk_yr(2026, {"la_code_oa": ["S12000033"]}),
        ]
    )
    up_ctrl = apply_uprating(ds_ctrl, params)
    assert float(up4.datasets[2026].household["council_tax"].iloc[0]) == pytest.approx(
        float(up_ctrl.datasets[2026].household["council_tax"].iloc[0]), abs=1e-6
    )

    # 5. Nullable string Series with pd.NA in region loads cleanly and preserves London OA.
    sim5 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_yr(2024, {"oa_code": ["E00000001"], "region": ["SCOTLAND"]}),
                _mk_yr(
                    2025,
                    {
                        "oa_code": ["E00000001"],
                        "region": pd.Series([pd.NA], dtype="string"),
                    },
                ),
            ]
        )
    )
    assert str(sim5.calculate("region", 2025, decode_enums=True)[0]) == "LONDON"


def test_uk_round54_regressions():
    """Round 54 #5-#6: single-year nullable region pd.NA; stale authority code changing columns across years."""
    import pandas as pd
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system as uk_system

    def _mk_yr(year: int, hh_cols: dict, wage: float = 50_000.0) -> UKSingleYearDataset:
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "age": [35.0],
                    "employment_income": [wage],
                    "person_benunit_id": [1],
                    "person_household_id": [1],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "rent": [24_000.0],
                    "council_tax": [2_000.0],
                    "tenure_type": ["RENT_PRIVATELY"],
                    **hh_cols,
                }
            ),
        )

    # 5. Passing UKSingleYearDataset directly with pd.NA region loads cleanly as London.
    single_na = _mk_yr(
        2025,
        {
            "oa_code": ["E00000001"],
            "region": pd.Series([pd.NA], dtype="string"),
        },
    )
    sim_single = Simulation(dataset=single_na)
    assert str(sim_single.calculate("region", 2025, decode_enums=True)[0]) == "LONDON"

    # 6. Stale la_code_oa=S12000033 moving to local_authority_code=S12000033 in 2025
    # (alongside compatible la_code_oa=E09000001) keeps household in London through 2026.
    ds_col_shift = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"], "la_code_oa": ["S12000033"]}),
            _mk_yr(
                2025,
                {
                    "la_code_oa": ["E09000001"],
                    "local_authority_code": ["S12000033"],
                },
            ),
            _mk_yr(2026, {"local_authority_code": ["S12000033"]}),
        ]
    )
    sim6 = Simulation(dataset=ds_col_shift)
    assert str(sim6.calculate("oa_code", 2026)[0]) == "E00000001"
    assert str(sim6.calculate("region", 2026, decode_enums=True)[0]) == "LONDON"
    up6 = apply_uprating(ds_col_shift, uk_system.parameters)
    ds_ctrl = UKMultiYearDataset(
        datasets=[
            _mk_yr(2024, {"oa_code": ["E00000001"], "la_code_oa": ["S12000033"]}),
            _mk_yr(
                2025,
                {
                    "oa_code": ["E00000001"],
                    "la_code_oa": ["E09000001"],
                    "local_authority_code": ["S12000033"],
                },
            ),
            _mk_yr(2026, {"local_authority_code": ["S12000033"]}),
        ]
    )
    up_ctrl = apply_uprating(ds_ctrl, uk_system.parameters)
    assert float(up6.datasets[2026].household["council_tax"].iloc[0]) == pytest.approx(
        float(up_ctrl.datasets[2026].household["council_tax"].iloc[0]), abs=1e-6
    )


def test_uk_round55_regressions():
    """Round 55 #3: Nullable Int64 region column with valid Scottish ordinal + pd.NA loads cleanly."""
    import pandas as pd
    from policyengine_uk.data.dataset_schema import UKSingleYearDataset

    ds = UKSingleYearDataset(
        fiscal_year=2025,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "age": [35.0, 35.0],
                "employment_income": [50_000.0, 50_000.0],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0, 1.0],
                "council_tax": [2_000.0, 2_000.0],
                "rent": [0.0, 0.0],
                "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                "region": pd.Series([11, pd.NA], dtype="Int64"),
            }
        ),
    )
    sim = Simulation(dataset=ds)
    assert sim.calculate("region", 2025, decode_enums=True).tolist() == [
        "SCOTLAND",
        "LONDON",
    ]

    # Round 56 #5: Direct UKMultiYearDataset loading also handles nullable Int64 region ordinals.
    from policyengine_uk.data.dataset_schema import UKMultiYearDataset

    ds26 = ds.copy()
    ds26.time_period = "2026"
    sim_my = Simulation(dataset=UKMultiYearDataset(datasets=[ds, ds26]))
    assert sim_my.calculate("region", 2026, decode_enums=True).tolist() == [
        "SCOTLAND",
        "LONDON",
    ]

    # Round 57 #3: Standalone apply_single_year_uprating and post-init set_input handle nullable Int64 region.
    from policyengine_uk.data.economic_assumptions import apply_single_year_uprating
    from policyengine_uk.system import system as uk_system

    ds24 = ds.copy()
    ds24.time_period = "2024"
    ds25_u = ds.copy()
    ds25_u.time_period = "2025"
    uprated_25 = apply_single_year_uprating(ds25_u, ds24, uk_system.parameters)
    assert uprated_25.household["region"].tolist() == ["SCOTLAND", "UNKNOWN"]

    sim_my.set_input("region", 2026, pd.Series([11, pd.NA], dtype="Int64"))
    assert sim_my.calculate("region", 2026, decode_enums=True).tolist() == [
        "SCOTLAND",
        "LONDON",
    ]

    # Round 57 #4: Fractional UK geography axis points (e.g. min=10, max=11, count=3 -> 10.5) raise GeographyConflictError.
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {
                    "p": {"age": {2025: 35}, "employment_income": {2025: 50_000}}
                },
                "benunits": {"b": {"members": ["p"]}},
                "households": {"h": {"members": ["p"]}},
                "axes": [
                    [
                        {
                            "name": "region",
                            "min": 10,
                            "max": 11,
                            "count": 3,
                            "period": 2025,
                        }
                    ]
                ],
            }
        )
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {
                    "p": {"age": {2025: 35}, "employment_income": {2025: 50_000}}
                },
                "benunits": {"b": {"members": ["p"]}},
                "households": {"h": {"members": ["p"]}},
                "axes": [
                    [
                        {
                            "name": "region",
                            "min": 10.5,
                            "max": 11,
                            "count": 2,
                            "period": 2025,
                        }
                    ]
                ],
            }
        )

    # Round 58 P0 #4: Near-integer fractional axis bound (10.9999999995) is rejected strictly.
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {
                    "p": {"age": {2025: 40}, "employment_income": {2025: 50_000}}
                },
                "benunits": {"b": {"members": ["p"]}},
                "households": {"h": {"members": ["p"]}},
                "axes": [
                    [
                        {
                            "name": "region",
                            "min": 10.9999999995,
                            "max": 10.9999999995,
                            "count": 2,
                            "period": 2025,
                        }
                    ]
                ],
            }
        )

    # Round 58 P0 #5: Nullable Float64 region=[11.0, pd.NA] loads cleanly in Simulation and uprating.
    ds_flt = ds.copy()
    ds_flt.household["region"] = pd.Series([11.0, pd.NA], dtype="Float64")
    sim_flt = Simulation(dataset=ds_flt)
    assert sim_flt.calculate("region", 2025, decode_enums=True).tolist() == [
        "SCOTLAND",
        "LONDON",
    ]
    ds24_f = ds_flt.copy()
    ds24_f.time_period = "2024"
    ds25_f = ds_flt.copy()
    ds25_f.time_period = "2025"
    up_flt = apply_single_year_uprating(ds25_f, ds24_f, uk_system.parameters)
    assert up_flt.household["region"].tolist() == ["SCOTLAND", "UNKNOWN"]

    # Round 58 P1 #2: Supported region alias GREATER_LONDON loads cleanly in Simulation(dataset=...).
    ds_gl = ds.copy()
    ds_gl.household["region"] = ["GREATER_LONDON", "SCOTLAND"]
    sim_gl = Simulation(dataset=ds_gl)
    assert sim_gl.calculate("region", 2025, decode_enums=True).tolist() == [
        "LONDON",
        "SCOTLAND",
    ]

    # Round 59 P1 #3: UK region aliases match across situations and datasets ("Greater London", "YORKSHIRE_HUMBER").
    ds_alias = ds.copy()
    ds_alias.household["region"] = ["Greater London", "YORKSHIRE_HUMBER"]
    sim_alias = Simulation(dataset=ds_alias)
    assert sim_alias.calculate("region", 2025, decode_enums=True).tolist() == [
        "LONDON",
        "YORKSHIRE",
    ]
    sim_sit_yh = Simulation(
        situation={
            "people": {"p": {"age": {2025: 35}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "region": {2025: "YORKSHIRE_HUMBER"}}
            },
        }
    )
    assert sim_sit_yh.calculate("region", 2025, decode_enums=True).tolist() == [
        "YORKSHIRE"
    ]

    # Round 59 P1 #1: Scoping passes both local_authority_code and la_code_oa to native reconciliation.
    from policyengine_uk.utils.oa_resolver import (
        reconcile_uk_household_frame_for_scoping,
    )

    out_alias = reconcile_uk_household_frame_for_scoping(
        pd.DataFrame(
            {
                "household_id": [1, 2],
                "local_authority_code": ["", "E09000001"],
                "la_code_oa": ["S12000036", ""],
            }
        ),
        2026,
        requested_cols={"region", "country"},
    )
    assert out_alias["region"].tolist() == ["SCOTLAND", "LONDON"]
    assert out_alias["country"].tolist() == ["SCOTLAND", "ENGLAND"]

    # Conflicting non-blank canonical vs alias values on the same row still raise.
    with pytest.raises(GeographyConflictError):
        reconcile_uk_household_frame_for_scoping(
            pd.DataFrame(
                {
                    "household_id": [1],
                    "local_authority_code": ["E09000001"],
                    "la_code_oa": ["S12000036"],
                }
            ),
            2026,
            requested_cols={"region"},
        )

    # Round 59 P1 #2: Partial observed IDs carry observed OA for matched ID 1 independently of unmatched ID 2.
    out_partial = reconcile_uk_household_frame_for_scoping(
        pd.DataFrame({"household_id": [1, 2], "oa_code": ["", "E00000001"]}),
        2026,
        requested_cols={"region", "country"},
        obs_hh_df=pd.DataFrame({"household_id": [1], "oa_code": ["S00135307"]}),
        obs_year=2024,
    )
    assert out_partial["region"].tolist() == ["SCOTLAND", "LONDON"]
    assert out_partial["country"].tolist() == ["SCOTLAND", "ENGLAND"]

    # Round 60 P1 #5: Legacy scoping aliases la_code and region_name resolve to Scotland (not London).
    out_la_code = reconcile_uk_household_frame_for_scoping(
        pd.DataFrame({"household_id": [1], "la_code": ["S12000036"]}),
        2026,
        requested_cols={"region", "country", "local_authority_code"},
    )
    assert out_la_code["region"].tolist() == ["SCOTLAND"]
    assert out_la_code["country"].tolist() == ["SCOTLAND"]
    assert out_la_code["local_authority_code"].tolist() == ["S12000036"]

    out_reg_name = reconcile_uk_household_frame_for_scoping(
        pd.DataFrame({"household_id": [1], "region_name": ["SCOTLAND"]}),
        2026,
        requested_cols={"region", "country"},
    )
    assert out_reg_name["region"].tolist() == ["SCOTLAND"]
    assert out_reg_name["country"].tolist() == ["SCOTLAND"]

    # Round 61 P1 #8: Native Simulation(dataset=...) also resolves la_code and region_name to Edinburgh/Scotland.
    ds_la_alias = ds.copy()
    ds_la_alias.household = pd.DataFrame(
        {
            "household_id": [1],
            "household_weight": [1.0],
            "council_tax": [0.0],
            "rent": [0.0],
            "tenure_type": ["OWNED_OUTRIGHT"],
            "la_code": ["S12000036"],
        }
    )
    ds_la_alias.person = ds.person.iloc[:1].copy()
    ds_la_alias.benunit = ds.benunit.iloc[:1].copy()
    sim_la_alias = Simulation(dataset=ds_la_alias)
    assert sim_la_alias.calculate("oa_code", 2025).tolist() == ["S00141165"]
    assert sim_la_alias.calculate("region", 2025, decode_enums=True).tolist() == [
        "SCOTLAND"
    ]

    # Round 61 P1 #9: Nullable Float64 region=[11.0] matches region_name=["SCOTLAND"] without raising.
    out_flt_alias = reconcile_uk_household_frame_for_scoping(
        pd.DataFrame(
            {
                "household_id": [1],
                "region": pd.Series([11.0], dtype="Float64"),
                "region_name": ["SCOTLAND"],
            }
        ),
        2026,
        requested_cols={"region"},
    )
    assert out_flt_alias["region"].tolist() == [11]

    # Round 61 P1 #10: Stale 2025 BRMA INNER_NORTH_LONDON becomes active when moving to LONDON in 2026.
    def _mk_uk_renter_yr(yr, **hh_extra):
        return UKSingleYearDataset(
            fiscal_year=yr,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_benunit_id": [1],
                    "person_household_id": [1],
                    "age": [35.0],
                    "employment_income": [12_000.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "council_tax": [1_500.0],
                    "rent": [30_000.0],
                    "tenure_type": ["RENT_PRIVATELY"],
                    **hh_extra,
                }
            ),
        )

    sim_brma_move = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_uk_renter_yr(
                    2025, oa_code=["S00141165"], brma=["INNER_NORTH_LONDON"]
                ),
                _mk_uk_renter_yr(2026, region=["LONDON"], brma=["INNER_NORTH_LONDON"]),
            ]
        )
    )
    assert sim_brma_move.calculate("brma", 2026, decode_enums=True).tolist() == [
        "INNER_NORTH_LONDON"
    ]
    assert float(sim_brma_move.calculate("universal_credit", 2026)[0]) == pytest.approx(
        15_778.44, abs=10.0
    )

    # Round 62 P1 #4: Authoritative oa_code supersedes stale region_name="LONDON" alongside region="SCOTLAND".
    ds_auth_oa = _mk_uk_renter_yr(
        2026, oa_code=["S00141165"], region=["SCOTLAND"], region_name=["LONDON"]
    )
    sim_auth_oa = Simulation(dataset=ds_auth_oa)
    assert sim_auth_oa.calculate("region", 2026, decode_enums=True).tolist() == [
        "SCOTLAND"
    ]
    out_auth_oa = reconcile_uk_household_frame_for_scoping(
        pd.DataFrame(
            {
                "household_id": [1],
                "oa_code": ["S00141165"],
                "region": ["SCOTLAND"],
                "region_name": ["LONDON"],
            }
        ),
        2026,
        requested_cols={"region"},
    )
    assert out_auth_oa["region"].tolist() == ["SCOTLAND"]

    # Round 62 P1 #5: Core Dataset.TIME_PERIOD_ARRAYS honors la_code and region_name aliases.
    import numpy as np
    from policyengine_core.data import Dataset

    for extra_col in (
        {"la_code": {2026: np.array(["S12000036"])}},
        {"region_name": {2026: np.array(["SCOTLAND"])}},
        {
            "oa_code": {2026: np.array(["S00141165"])},
            "region": {2026: np.array(["SCOTLAND"])},
            "region_name": {2026: np.array(["LONDON"])},
        },
    ):

        class _LegacyAliasDataset(Dataset):
            name = "legacy_alias_test"
            label = "Legacy alias test"
            file_path = "dummy.h5"
            time_period = 2026
            data_format = Dataset.TIME_PERIOD_ARRAYS

            def load_dataset(self):
                return {
                    "person_id": {2026: np.array([1])},
                    "person_benunit_id": {2026: np.array([1])},
                    "person_household_id": {2026: np.array([1])},
                    "benunit_id": {2026: np.array([1])},
                    "household_id": {2026: np.array([1])},
                    "household_weight": {2026: np.array([1.0])},
                    "council_tax": {2026: np.array([1_500.0])},
                    "rent": {2026: np.array([0.0])},
                    "tenure_type": {2026: np.array(["OWNED_OUTRIGHT"])},
                    "age": {2026: np.array([35.0])},
                    "employment_income": {2026: np.array([30_000.0])},
                    **extra_col,
                }

        sim_tpa = Simulation(dataset=_LegacyAliasDataset())
        assert sim_tpa.calculate("region", 2026, decode_enums=True).tolist() == [
            "SCOTLAND"
        ]
        assert float(sim_tpa.calculate("income_tax", 2026)[0]) == pytest.approx(
            3_451.07, abs=5.0
        )

    # Round 62 P1 #6: Single-year UK dataset uprating honors la_code / region_name for Scottish council tax growth.
    ds_ct_scot_canon = UKSingleYearDataset(
        fiscal_year=2025,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "council_tax": [1_500.0],
                "rent": [0.0],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "local_authority_code": ["S12000036"],
            }
        ),
    )
    ds_ct_scot_alias = ds_ct_scot_canon.copy()
    ds_ct_scot_alias.household = ds_ct_scot_alias.household.rename(
        columns={"local_authority_code": "la_code"}
    )
    ct_canon = float(
        Simulation(dataset=ds_ct_scot_canon).calculate("council_tax", 2026)[0]
    )
    ct_alias = float(
        Simulation(dataset=ds_ct_scot_alias).calculate("council_tax", 2026)[0]
    )
    assert ct_alias == pytest.approx(ct_canon, abs=0.05)

    # Round 62 P1 #7: Column order of two mutually conflicting stale London constraints gives identical UC.
    sim_ord1 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_uk_renter_yr(
                    2025,
                    oa_code=["S00141165"],
                    local_authority=["CROYDON"],
                    brma=["INNER_NORTH_LONDON"],
                ),
                _mk_uk_renter_yr(
                    2026,
                    region=["LONDON"],
                    local_authority=["CROYDON"],
                    brma=["INNER_NORTH_LONDON"],
                ),
            ]
        )
    )
    sim_ord2 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_uk_renter_yr(
                    2025,
                    oa_code=["S00141165"],
                    brma=["INNER_NORTH_LONDON"],
                    local_authority=["CROYDON"],
                ),
                _mk_uk_renter_yr(
                    2026,
                    region=["LONDON"],
                    brma=["INNER_NORTH_LONDON"],
                    local_authority=["CROYDON"],
                ),
            ]
        )
    )
    assert float(sim_ord1.calculate("universal_credit", 2026)[0]) == pytest.approx(
        float(sim_ord2.calculate("universal_credit", 2026)[0]), abs=0.05
    )

    # Round 62 P1 #8: Float region=[11.0] preserves numeric enum ordinal 11 in scoping output.
    out_num_reg = reconcile_uk_household_frame_for_scoping(
        pd.DataFrame({"household_id": [1], "region": [11.0]}),
        2026,
        requested_cols={"region"},
    )
    assert int(out_num_reg["region"].iloc[0]) == 11


def test_uk_round63_regressions():
    """Round 63 P0 #2, P0 #3, P1 #5, and P1 #6 UK regressions."""
    import numpy as np
    import pandas as pd
    from policyengine_core.data import Dataset
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_single_year_uprating
    from policyengine_uk.system import system as uk_system
    from policyengine_uk.utils.oa_resolver import (
        reconcile_uk_household_frame_for_scoping,
    )

    def _mk_uk_yr(yr, **hh_extra):
        return UKSingleYearDataset(
            fiscal_year=yr,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_benunit_id": [1],
                    "person_household_id": [1],
                    "age": [35.0],
                    "employment_income": [30_000.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "council_tax": [1_500.0],
                    "rent": [0.0],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                    **hh_extra,
                }
            ),
        )

    # Round 63 P0 #2: Column order of region + stale region_name in 2025 with oa_code does not move 2026 to London.
    for cols_2025 in (
        {"oa_code": ["S00141165"], "region": ["SCOTLAND"], "region_name": ["LONDON"]},
        {"oa_code": ["S00141165"], "region_name": ["LONDON"], "region": ["SCOTLAND"]},
    ):
        sim_ord = Simulation(
            dataset=UKMultiYearDataset(
                datasets=[
                    _mk_uk_yr(2025, **cols_2025),
                    _mk_uk_yr(2026, region_name=["LONDON"]),
                ]
            )
        )
        assert sim_ord.calculate("region", 2026, decode_enums=True).tolist() == [
            "SCOTLAND"
        ]
        assert float(sim_ord.calculate("income_tax", 2026)[0]) == pytest.approx(
            3_451.07, abs=5.0
        )
        out_sc = reconcile_uk_household_frame_for_scoping(
            pd.DataFrame({"household_id": [1], "region_name": ["LONDON"]}),
            2026,
            requested_cols={"region"},
            obs_hh_df=pd.DataFrame({"household_id": [1], **cols_2025}),
            obs_year=2025,
        )
        assert out_sc["region"].tolist() == ["SCOTLAND"]

    # Round 63 P0 #3: Direct apply_single_year_uprating honors region_name and la_code for Scottish council tax growth.
    ds_canon_25 = _mk_uk_yr(2025, region=["SCOTLAND"])
    ds_canon_26 = _mk_uk_yr(2026, region=["SCOTLAND"])
    upr_canon = apply_single_year_uprating(
        ds_canon_26.copy(), ds_canon_25.copy(), uk_system.parameters
    )
    expected_ct = float(upr_canon.household["council_tax"].iloc[0])
    assert expected_ct == pytest.approx(1_612.13, abs=0.5)
    for alias_kw in ({"region_name": ["SCOTLAND"]}, {"la_code": ["S12000036"]}):
        ds_a_25 = _mk_uk_yr(2025, **alias_kw)
        ds_a_26 = _mk_uk_yr(2026, **alias_kw)
        upr_a = apply_single_year_uprating(ds_a_26, ds_a_25, uk_system.parameters)
        assert float(upr_a.household["council_tax"].iloc[0]) == pytest.approx(
            expected_ct, abs=0.05
        )

    # Round 63 P1 #5: la_code allows compatible historical + successor LA pair (Carlisle E07000028 + Cumberland E06000063).
    sim_la_native = Simulation(
        dataset=_mk_uk_yr(
            2022, local_authority_code=["E07000028"], la_code=["E06000063"]
        )
    )
    assert sim_la_native.calculate("oa_code", 2022).tolist() == ["E00096975"]

    class _CoreLaPairDataset(Dataset):
        name = "core_la_pair_test"
        label = "Core LA pair test"
        file_path = "dummy.h5"
        time_period = 2022
        data_format = Dataset.TIME_PERIOD_ARRAYS

        def load_dataset(self):
            return {
                "person_id": {2022: np.array([1])},
                "person_benunit_id": {2022: np.array([1])},
                "person_household_id": {2022: np.array([1])},
                "benunit_id": {2022: np.array([1])},
                "household_id": {2022: np.array([1])},
                "household_weight": {2022: np.array([1.0])},
                "council_tax": {2022: np.array([1_500.0])},
                "rent": {2022: np.array([0.0])},
                "tenure_type": {2022: np.array(["OWNED_OUTRIGHT"])},
                "age": {2022: np.array([35.0])},
                "local_authority_code": {2022: np.array(["E07000028"])},
                "la_code": {2022: np.array(["E06000063"])},
            }

    sim_la_core = Simulation(dataset=_CoreLaPairDataset())
    assert sim_la_core.calculate("oa_code", 2022).tolist() == ["E00096975"]

    # Round 63 P1 #6: Core Dataset.TIME_PERIOD_ARRAYS with oa_code="S00141165" and non-member region_name="ENGLAND" honors OA.
    class _CoreOaEnglandDataset(Dataset):
        name = "core_oa_england_test"
        label = "Core OA England test"
        file_path = "dummy.h5"
        time_period = 2026
        data_format = Dataset.TIME_PERIOD_ARRAYS

        def load_dataset(self):
            return {
                "person_id": {2026: np.array([1])},
                "person_benunit_id": {2026: np.array([1])},
                "person_household_id": {2026: np.array([1])},
                "benunit_id": {2026: np.array([1])},
                "household_id": {2026: np.array([1])},
                "household_weight": {2026: np.array([1.0])},
                "council_tax": {2026: np.array([1_500.0])},
                "rent": {2026: np.array([0.0])},
                "tenure_type": {2026: np.array(["OWNED_OUTRIGHT"])},
                "age": {2026: np.array([35.0])},
                "oa_code": {2026: np.array(["S00141165"])},
                "region_name": {2026: np.array(["ENGLAND"])},
            }

    sim_oa_eng = Simulation(dataset=_CoreOaEnglandDataset())
    assert sim_oa_eng.calculate("region", 2026, decode_enums=True).tolist() == [
        "SCOTLAND"
    ]


def test_uk_round64_regressions():
    """Round 64 P0 #1-#3 and P1 #4-#6 UK regressions."""
    import pandas as pd
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import (
        apply_single_year_uprating,
        apply_uprating,
    )
    from policyengine_uk.system import system as uk_system
    from policyengine_uk.utils.oa_resolver import (
        reconcile_uk_household_frame_for_scoping,
    )

    def _mk_uk_yr(yr, **hh_extra):
        return UKSingleYearDataset(
            fiscal_year=yr,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_benunit_id": [1],
                    "person_household_id": [1],
                    "age": [35.0],
                    "employment_income": [30_000.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "council_tax": [1_500.0],
                    "rent": [0.0],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                    **hh_extra,
                }
            ),
        )

    # Round 64 P0 #1: Column order of region + stale region_name does not change council-tax uprating.
    for cols_25 in (
        {"oa_code": ["S00141165"], "region": ["SCOTLAND"], "region_name": ["LONDON"]},
        {"oa_code": ["S00141165"], "region_name": ["LONDON"], "region": ["SCOTLAND"]},
    ):
        ds25 = _mk_uk_yr(2025, **cols_25)
        ds26 = _mk_uk_yr(2026, region_name=["LONDON"])
        upr_single = apply_single_year_uprating(
            ds26.copy(), ds25.copy(), uk_system.parameters
        )
        assert float(upr_single.household["council_tax"].iloc[0]) == pytest.approx(
            1_612.13, abs=0.5
        )
        upr_multi = apply_uprating(
            UKMultiYearDataset(datasets=[ds25.copy(), ds26.copy()]),
            uk_system.parameters,
        )
        assert float(
            upr_multi.datasets[2026].household["council_tax"].iloc[0]
        ) == pytest.approx(1_612.13, abs=0.5)

    # Round 64 P0 #2: Repeated successor LA la_code="E06000063" after Scottish OA + stale LA pair stays Scottish.
    sim_la_rep = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_uk_yr(
                    2025,
                    oa_code=["S00141165"],
                    local_authority_code=["E07000028"],
                    la_code=["E06000063"],
                ),
                _mk_uk_yr(2026, la_code=["E06000063"]),
            ]
        )
    )
    assert sim_la_rep.calculate("region", 2026, decode_enums=True).tolist() == [
        "SCOTLAND"
    ]
    assert float(sim_la_rep.calculate("income_tax", 2026)[0]) == pytest.approx(
        3_451.07, abs=5.0
    )

    # Round 64 P0 #3: Reasserting canonical region="SCOTLAND" in 2025 does not retire stale region_name="LONDON" from 2024.
    sim_3yr = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_uk_yr(
                    2024,
                    oa_code=["S00141165"],
                    region=["SCOTLAND"],
                    region_name=["LONDON"],
                ),
                _mk_uk_yr(2025, oa_code=["S00141165"], region=["SCOTLAND"]),
                _mk_uk_yr(2026, region_name=["LONDON"]),
            ]
        )
    )
    assert sim_3yr.calculate("region", 2026, decode_enums=True).tolist() == ["SCOTLAND"]
    assert float(sim_3yr.calculate("income_tax", 2026)[0]) == pytest.approx(
        3_451.07, abs=5.0
    )

    # Round 64 P1 #4: 2026 move to region="WALES" alongside repeated stale region_name="LONDON" discards stale alias.
    sim_wales = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_uk_yr(
                    2025,
                    oa_code=["S00141165"],
                    region=["SCOTLAND"],
                    region_name=["LONDON"],
                ),
                _mk_uk_yr(2026, region=["WALES"], region_name=["LONDON"]),
            ]
        )
    )
    assert sim_wales.calculate("region", 2026, decode_enums=True).tolist() == ["WALES"]
    out_wales = reconcile_uk_household_frame_for_scoping(
        pd.DataFrame(
            {"household_id": [1], "region": ["WALES"], "region_name": ["LONDON"]}
        ),
        2026,
        requested_cols={"region"},
        obs_hh_df=pd.DataFrame(
            {
                "household_id": [1],
                "oa_code": ["S00141165"],
                "region": ["SCOTLAND"],
                "region_name": ["LONDON"],
            }
        ),
        obs_year=2025,
    )
    assert out_wales["region"].tolist() == ["WALES"]

    # Round 64 P1 #5: Direct apply_single_year_uprating raises GeographyConflictError on incompatible la_code + region.
    with pytest.raises(GeographyConflictError):
        apply_single_year_uprating(
            _mk_uk_yr(2026, la_code=["S12000036"], region=["LONDON"]),
            _mk_uk_yr(2025, oa_code=["S00141165"]),
            uk_system.parameters,
        )

    # Round 64 P1 #6: Native single-year and multi-year datasets honor oa_code="S00141165" over non-member region="ENGLAND".
    ds_eng_oa = _mk_uk_yr(2026, oa_code=["S00141165"], region=["ENGLAND"])
    assert Simulation(dataset=ds_eng_oa).calculate(
        "region", 2026, decode_enums=True
    ).tolist() == ["SCOTLAND"]
    assert Simulation(
        dataset=UKMultiYearDataset(datasets=[ds_eng_oa.copy()])
    ).calculate("region", 2026, decode_enums=True).tolist() == ["SCOTLAND"]


def test_uk_round65_regressions():
    """Round 65 P0 #3-#7 and P1 #4 UK regressions."""
    import pandas as pd
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import (
        apply_single_year_uprating,
        apply_uprating,
    )
    from policyengine_uk.system import system as uk_system
    from policyengine_uk.utils.oa_resolver import (
        reconcile_uk_household_frame_for_scoping,
    )

    def _mk_uk_yr(yr, **hh_extra):
        return UKSingleYearDataset(
            fiscal_year=yr,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_benunit_id": [1],
                    "person_household_id": [1],
                    "age": [35.0],
                    "employment_income": [30_000.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "council_tax": [1_500.0],
                    "rent": [0.0],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                    **hh_extra,
                }
            ),
        )

    # Round 65 P0 #3: Explicit current OA S00141165 governs in direct apply_single_year_uprating despite conflicting la_code + region.
    upr_cur_oa = apply_single_year_uprating(
        _mk_uk_yr(
            2026, oa_code=["S00141165"], la_code=["S12000036"], region=["LONDON"]
        ),
        _mk_uk_yr(2025, oa_code=["S00141165"]),
        uk_system.parameters,
    )
    assert float(upr_cur_oa.household["council_tax"].iloc[0]) == pytest.approx(
        1_612.13, abs=0.5
    )

    # Round 65 P0 #4: Current column order of stale region_name="LONDON" + fresh region="WALES" yields Welsh council tax in both upraters.
    ds25_sc = _mk_uk_yr(
        2025, oa_code=["S00141165"], region=["SCOTLAND"], region_name=["LONDON"]
    )
    for cols_26 in (
        {"region_name": ["LONDON"], "region": ["WALES"]},
        {"region": ["WALES"], "region_name": ["LONDON"]},
    ):
        ds26_w = _mk_uk_yr(2026, **cols_26)
        upr_s = apply_single_year_uprating(
            ds26_w.copy(), ds25_sc.copy(), uk_system.parameters
        )
        assert float(upr_s.household["council_tax"].iloc[0]) == pytest.approx(
            1_607.78, abs=0.5
        )
        upr_m = apply_uprating(
            UKMultiYearDataset(datasets=[ds25_sc.copy(), ds26_w.copy()]),
            uk_system.parameters,
        )
        assert float(
            upr_m.datasets[2026].household["council_tax"].iloc[0]
        ) == pytest.approx(1_607.78, abs=0.5)

    # Without a known stale value, conflicting region_name + region raises GeographyConflictError in uprating.
    with pytest.raises(GeographyConflictError):
        apply_single_year_uprating(
            _mk_uk_yr(2026, region_name=["LONDON"], region=["WALES"]),
            _mk_uk_yr(2025, oa_code=["S00141165"]),
            uk_system.parameters,
        )

    # Round 65 P0 #5: Equal 2025 aliases (region="SCOTLAND" + region_name="SCOTLAND") retire 2024 stale region_name="LONDON".
    sim_eq = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_uk_yr(
                    2024,
                    oa_code=["S00141165"],
                    region=["SCOTLAND"],
                    region_name=["LONDON"],
                ),
                _mk_uk_yr(
                    2025,
                    oa_code=["S00141165"],
                    region=["SCOTLAND"],
                    region_name=["SCOTLAND"],
                ),
                _mk_uk_yr(2026, region_name=["LONDON"]),
            ]
        )
    )
    assert sim_eq.calculate("region", 2026, decode_enums=True).tolist() == ["LONDON"]
    assert float(sim_eq.calculate("income_tax", 2026)[0]) == pytest.approx(
        3_486.0, abs=5.0
    )

    # Round 65 P0 #6: Multi-year uprating retires stale region_name when 2025 corrects only region_name="SCOTLAND".
    upr_ret = apply_uprating(
        UKMultiYearDataset(
            datasets=[
                _mk_uk_yr(
                    2024,
                    oa_code=["S00141165"],
                    region=["SCOTLAND"],
                    region_name=["LONDON"],
                ),
                _mk_uk_yr(2025, region_name=["SCOTLAND"]),
                _mk_uk_yr(2026, region_name=["LONDON"]),
            ]
        ),
        uk_system.parameters,
    )
    assert float(
        upr_ret.datasets[2026].household["council_tax"].iloc[0]
    ) == pytest.approx(1_739.67, abs=1.0)

    # Round 65 P0 #7: Stale LA pair is removed before LA merge (both Wales move & fresh successor E06000063 move).
    sim_la_wales = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_uk_yr(
                    2025,
                    oa_code=["S00141165"],
                    local_authority_code=["E07000028"],
                    la_code=["E09000001"],
                ),
                _mk_uk_yr(
                    2026,
                    local_authority_code=["E07000028"],
                    la_code=["E09000001"],
                    region=["WALES"],
                ),
            ]
        )
    )
    assert sim_la_wales.calculate("region", 2026, decode_enums=True).tolist() == [
        "WALES"
    ]

    sim_la_succ = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_uk_yr(2025, oa_code=["S00141165"], la_code=["E07000028"]),
                _mk_uk_yr(
                    2026, la_code=["E07000028"], local_authority_code=["E06000063"]
                ),
            ]
        )
    )
    assert sim_la_succ.calculate("region", 2026, decode_enums=True).tolist() == [
        "NORTH_WEST"
    ]

    # Round 65 P1 #4: Native datasets and scoping accept geography display names ("Central London", "City of Edinburgh").
    ds_disp = _mk_uk_yr(
        2026,
        oa_code=["E00000001"],
        brma=["Central London"],
    )
    assert Simulation(dataset=ds_disp).calculate(
        "brma", 2026, decode_enums=True
    ).tolist() == ["CENTRAL_LONDON"]
    ds_ed = _mk_uk_yr(
        2026,
        oa_code=["S00141165"],
        local_authority=["City of Edinburgh"],
    )
    assert Simulation(dataset=ds_ed).calculate(
        "local_authority", 2026, decode_enums=True
    ).tolist() == ["CITY_OF_EDINBURGH"]
    out_disp = reconcile_uk_household_frame_for_scoping(
        pd.DataFrame(
            {
                "household_id": [1],
                "oa_code": ["S00141165"],
                "local_authority": ["City of Edinburgh"],
            }
        ),
        2026,
        requested_cols={"local_authority"},
    )
    assert out_disp["local_authority"].tolist() == ["CITY_OF_EDINBURGH"]


def test_uk_round66_regressions() -> None:
    """Round 66 UK P0 #5-#7 and P1 #1-#2 regressions."""
    import numpy as np
    import pandas as pd
    from microcosm.geo import GeographyConflictError
    from policyengine_core.data import Dataset

    from policyengine_uk import Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_single_year_uprating

    def _mk_uk_yr(
        year: int,
        *,
        employment_income: float = 30_000.0,
        rent: float = 0.0,
        tenure: str = "OWNED_OUTRIGHT",
        **hh_cols,
    ) -> UKSingleYearDataset:
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_benunit_id": [1],
                    "person_household_id": [1],
                    "age": [35],
                    "employment_income": [employment_income],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "council_tax": [1_500.0],
                    "rent": [rent],
                    "tenure_type": [tenure],
                    **hh_cols,
                }
            ),
        )

    # Round 66 P0 #5: Carried-OA branch retires ALL equal alias columns regardless of column order.
    for order in (
        {"region": ["SCOTLAND"], "region_name": ["SCOTLAND"]},
        {"region_name": ["SCOTLAND"], "region": ["SCOTLAND"]},
    ):
        sim_ord = Simulation(
            dataset=UKMultiYearDataset(
                datasets=[
                    _mk_uk_yr(
                        2024,
                        oa_code=["S00141165"],
                        region=["SCOTLAND"],
                        region_name=["LONDON"],
                    ),
                    _mk_uk_yr(2025, **order),
                    _mk_uk_yr(2026, region_name=["LONDON"]),
                ]
            )
        )
        assert sim_ord.calculate("region", 2026, decode_enums=True).tolist() == [
            "LONDON"
        ]
        assert float(sim_ord.calculate("income_tax", 2026)[0]) == pytest.approx(
            3_486.0, abs=0.5
        )

    # Round 66 P0 #6: Two conflicting repeated stale LA aliases stay dropped regardless of column order.
    sim_pure_lon = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_uk_yr(
                    2025,
                    employment_income=0.0,
                    rent=20_000.0,
                    tenure="RENT_PRIVATELY",
                    oa_code=["S00141165"],
                ),
                _mk_uk_yr(
                    2026,
                    employment_income=0.0,
                    rent=20_000.0,
                    tenure="RENT_PRIVATELY",
                    region=["LONDON"],
                ),
            ]
        )
    )
    uc_pure_lon = float(sim_pure_lon.calculate("universal_credit", 2026)[0])
    for la_order in (
        {"la_code": ["E09000008"], "local_authority_code": ["E09000001"]},
        {"local_authority_code": ["E09000001"], "la_code": ["E09000008"]},
    ):
        sim_two_stale = Simulation(
            dataset=UKMultiYearDataset(
                datasets=[
                    _mk_uk_yr(
                        2025,
                        employment_income=0.0,
                        rent=20_000.0,
                        tenure="RENT_PRIVATELY",
                        oa_code=["S00141165"],
                        **la_order,
                    ),
                    _mk_uk_yr(
                        2026,
                        employment_income=0.0,
                        rent=20_000.0,
                        tenure="RENT_PRIVATELY",
                        region=["LONDON"],
                        **la_order,
                    ),
                ]
            )
        )
        assert float(
            sim_two_stale.calculate("universal_credit", 2026)[0]
        ) == pytest.approx(uc_pure_lon, abs=0.01)

    # Round 66 P0 #7: apply_single_year_uprating rejects invalid explicit oa_code="S99999999".
    from policyengine_uk.system import system as uk_system

    with pytest.raises(GeographyConflictError, match="S99999999"):
        apply_single_year_uprating(
            _mk_uk_yr(2026, oa_code=["S99999999"], region=["LONDON"]),
            _mk_uk_yr(2025, oa_code=["S00141165"]),
            uk_system.parameters,
        )

    # Round 66 P1 #1: Dataset.TIME_PERIOD_ARRAYS normalizes display labels ("Central London", "City of Edinburgh").
    class _DisplayLabelArrayDataset(Dataset):
        name = "test_display_label_array_dataset"
        label = "Test Display Label Array Dataset"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2026
        file_path = "dummy.h5"

        def __init__(self, extra_hh: dict[str, list[str]]):
            self._extra_hh = extra_hh

        def load_dataset(self):
            data = {
                "person_id": {2026: np.array([1])},
                "person_benunit_id": {2026: np.array([1])},
                "person_household_id": {2026: np.array([1])},
                "benunit_id": {2026: np.array([1])},
                "household_id": {2026: np.array([1])},
                "household_weight": {2026: np.array([1.0])},
                "council_tax": {2026: np.array([1_500.0])},
                "rent": {2026: np.array([0.0])},
                "tenure_type": {2026: np.array(["OWNED_OUTRIGHT"])},
                "age": {2026: np.array([35])},
                "employment_income": {2026: np.array([30_000.0])},
            }
            for k, vals in self._extra_hh.items():
                data[k] = {2026: np.array(vals)}
            return data

    sim_arr_brma = Simulation(
        dataset=_DisplayLabelArrayDataset(
            {"oa_code": ["E00000001"], "brma": ["Central London"]}
        )
    )
    assert sim_arr_brma.calculate("brma", 2026, decode_enums=True).tolist() == [
        "CENTRAL_LONDON"
    ]
    sim_arr_la = Simulation(
        dataset=_DisplayLabelArrayDataset(
            {"oa_code": ["S00141165"], "local_authority": ["City of Edinburgh"]}
        )
    )
    assert sim_arr_la.calculate(
        "local_authority", 2026, decode_enums=True
    ).tolist() == ["CITY_OF_EDINBURGH"]

    # Round 66 P1 #2: Native UK dataset canonicalizes lowercase oa_code="s00141165" to "S00141165".
    sim_lc = Simulation(dataset=_mk_uk_yr(2026, oa_code=["s00141165"]))
    assert sim_lc.calculate("oa_code", 2026).tolist() == ["S00141165"]


def test_uk_round67_regressions() -> None:
    """Round 67 UK P0 #7-#9 regressions."""
    import numpy as np
    import pandas as pd
    from policyengine_core.data import Dataset

    from policyengine_uk import Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system as uk_system

    def _mk_uk_yr(
        year: int,
        *,
        employment_income: float = 0.0,
        rent: float = 6_000.0,
        tenure: str = "RENT_PRIVATELY",
        **hh_cols,
    ) -> UKSingleYearDataset:
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_benunit_id": [1],
                    "person_household_id": [1],
                    "age": [35],
                    "employment_income": [employment_income],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "council_tax": [1_500.0],
                    "rent": [rent],
                    "tenure_type": [tenure],
                    **hh_cols,
                }
            ),
        )

    # Round 67 P0 #7: Moving from Scotland OA + stale NORTH_WEST to country=ENGLAND + region=NORTH_WEST uses NORTH_WEST uprating rates.
    ds_nw_move = UKMultiYearDataset(
        datasets=[
            _mk_uk_yr(2024, oa_code=["S00141165"], region=["NORTH_WEST"]),
            _mk_uk_yr(2025, oa_code=[""], country=["ENGLAND"], region=["NORTH_WEST"]),
        ]
    )
    upr_nw = apply_uprating(ds_nw_move, uk_system.parameters)
    sim_nw = Simulation(dataset=upr_nw)
    nw_oa = sim_nw.calculate("oa_code", 2025).tolist()[0]
    ds_nw_explicit = UKMultiYearDataset(
        datasets=[
            _mk_uk_yr(2024, oa_code=["S00141165"]),
            _mk_uk_yr(2025, oa_code=[nw_oa]),
        ]
    )
    sim_nw_exp = Simulation(
        dataset=apply_uprating(ds_nw_explicit, uk_system.parameters)
    )
    assert float(sim_nw.calculate("rent", 2025)[0]) == pytest.approx(
        float(sim_nw_exp.calculate("rent", 2025)[0]), abs=0.01
    )
    assert float(sim_nw.calculate("universal_credit", 2025)[0]) == pytest.approx(
        float(sim_nw_exp.calculate("universal_credit", 2025)[0]), abs=0.01
    )

    # Round 67 P0 #8: Nullable alias columns region_name=[pd.NA] and la_code=[pd.NA] load cleanly alongside valid Scottish OA.
    for alias_col in ("region_name", "la_code"):
        ds_na_alias = _mk_uk_yr(
            2025,
            oa_code=["S00141165"],
            **{alias_col: pd.Series([pd.NA], dtype="object")},
        )
        sim_na_alias = Simulation(dataset=ds_na_alias)
        assert sim_na_alias.calculate("oa_code", 2025).tolist() == ["S00141165"]
        assert sim_na_alias.calculate("region", 2025, decode_enums=True).tolist() == [
            "SCOTLAND"
        ]

    # Round 67 P0 #9: Dataset.TIME_PERIOD_ARRAYS handles np.nan in oa_code and pd.NA in brma without error.
    class _NullableArrayDataset(Dataset):
        name = "test_nullable_array_dataset"
        label = "Test Nullable Array Dataset"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2026
        file_path = "dummy.h5"

        def __init__(self, extra_hh: dict[str, np.ndarray]):
            self._extra_hh = extra_hh

        def load_dataset(self):
            data = {
                "person_id": {2026: np.array([1])},
                "person_benunit_id": {2026: np.array([1])},
                "person_household_id": {2026: np.array([1])},
                "benunit_id": {2026: np.array([1])},
                "household_id": {2026: np.array([1])},
                "household_weight": {2026: np.array([1.0])},
                "council_tax": {2026: np.array([1_500.0])},
                "rent": {2026: np.array([0.0])},
                "tenure_type": {2026: np.array(["OWNED_OUTRIGHT"])},
                "age": {2026: np.array([35])},
                "employment_income": {2026: np.array([30_000.0])},
            }
            for k, arr in self._extra_hh.items():
                data[k] = {2026: arr}
            return data

    sim_nan_oa = Simulation(
        dataset=_NullableArrayDataset(
            {"oa_code": np.array([np.nan]), "region": np.array(["SCOTLAND"])}
        )
    )
    assert sim_nan_oa.calculate("oa_code", 2026).tolist() == ["S00141165"]

    sim_na_brma = Simulation(
        dataset=_NullableArrayDataset(
            {
                "oa_code": np.array(["S00141165"]),
                "brma": np.array([pd.NA], dtype=object),
            }
        )
    )
    assert sim_na_brma.calculate("oa_code", 2026).tolist() == ["S00141165"]


def test_uk_round68_regressions() -> None:
    """Round 68 UK P0 #5-#6 regressions."""
    import numpy as np
    import pandas as pd
    from microcosm.geo import GeographyConflictError
    from policyengine_core.data import Dataset

    from policyengine_uk import Simulation
    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import (
        apply_single_year_uprating,
        apply_uprating,
    )
    from policyengine_uk.system import system as uk_system

    BRMAName = uk_system.variables["brma"].possible_values
    Country = uk_system.variables["country"].possible_values

    def _mk_uk_yr(year: int, **hh_cols) -> UKSingleYearDataset:
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_benunit_id": [1],
                    "person_household_id": [1],
                    "age": [35],
                    "employment_income": [0.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "council_tax": [1_500.0],
                    "rent": [6_000.0],
                    "tenure_type": ["RENT_PRIVATELY"],
                    **hh_cols,
                }
            ),
        )

    # Round 68 P0 #5: Nullable alias la_code=[pd.NA] preserves in-place mutation in apply_single_year_uprating and apply_uprating(copy=False).
    prev_ds = _mk_uk_yr(2024, oa_code=["S00141165"])
    cur_ds = _mk_uk_yr(
        2025, oa_code=["S00141165"], la_code=pd.Series([pd.NA], dtype="object")
    )
    ret_ds = apply_single_year_uprating(cur_ds, prev_ds, uk_system.parameters)
    assert float(cur_ds.household["rent"].iloc[0]) == pytest.approx(
        float(ret_ds.household["rent"].iloc[0]), abs=0.01
    )
    assert float(cur_ds.household["rent"].iloc[0]) > 6_100.0

    multi_inplace = UKMultiYearDataset(
        datasets=[
            _mk_uk_yr(2024, oa_code=["S00141165"]),
            _mk_uk_yr(
                2025, oa_code=["S00141165"], la_code=pd.Series([pd.NA], dtype="object")
            ),
        ]
    )
    apply_uprating(multi_inplace, uk_system.parameters, copy=False)
    assert float(multi_inplace.datasets[2025].household["rent"].iloc[0]) > 6_100.0

    # Round 68 P0 #6: Dataset.TIME_PERIOD_ARRAYS handles mixed ordinal+NA object/float arrays and rejects out-of-range ordinals.
    class _LegacyEnumArrayDataset(Dataset):
        name = "test_legacy_enum_array_dataset"
        label = "Test Legacy Enum Array Dataset"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2026
        file_path = "dummy.h5"

        def __init__(self, n_rows: int, extra_hh: dict[str, np.ndarray]):
            self._n = n_rows
            self._extra_hh = extra_hh

        def load_dataset(self):
            ids = np.arange(1, self._n + 1)
            data = {
                "person_id": {2026: ids},
                "person_benunit_id": {2026: ids},
                "person_household_id": {2026: ids},
                "benunit_id": {2026: ids},
                "household_id": {2026: ids},
                "household_weight": {2026: np.ones(self._n)},
                "council_tax": {2026: np.full(self._n, 1_500.0)},
                "rent": {2026: np.zeros(self._n)},
                "tenure_type": {2026: np.array(["OWNED_OUTRIGHT"] * self._n)},
                "age": {2026: np.full(self._n, 35)},
                "employment_income": {2026: np.full(self._n, 50_000.0)},
            }
            for k, arr in self._extra_hh.items():
                data[k] = {2026: arr}
            return data

    sim_c_obj = Simulation(
        dataset=_LegacyEnumArrayDataset(
            2,
            {
                "region": np.array(["LONDON", "SCOTLAND"]),
                "country": np.array([Country.ENGLAND.index, pd.NA], dtype=object),
            },
        )
    )
    assert sim_c_obj.calculate("country", 2026, decode_enums=True).tolist() == [
        "ENGLAND",
        "SCOTLAND",
    ]

    sim_brma_flt = Simulation(
        dataset=_LegacyEnumArrayDataset(
            2,
            {
                "region": np.array(["LONDON", "SCOTLAND"]),
                "brma": np.array([BRMAName.CENTRAL_LONDON.index, np.nan]),
            },
        )
    )
    assert sim_brma_flt.calculate("brma", 2026, decode_enums=True).tolist()[0] == (
        "CENTRAL_LONDON"
    )

    with pytest.raises(GeographyConflictError):
        Simulation(
            dataset=_LegacyEnumArrayDataset(
                1,
                {"country": np.array([65538], dtype=np.int64)},
            )
        )


def test_round69_uk_fixes():
    """Regressions for Round 69 UK findings (P0 #3, P1 #6)."""
    import numpy as np
    import pandas as pd
    from policyengine_core.data import Dataset

    from policyengine_uk.data.dataset_schema import UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import (
        apply_single_year_uprating,
        extend_single_year_dataset,
    )
    from policyengine_uk.system import system as uk_system

    # Round 69 P0 #3: In-place uprating handles model-produced data with registered enum columns AND la_code=pd.NA.
    TenureType = uk_system.variables["tenure_type"].possible_values
    ds_base = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "employment_income": [25_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["SCOTLAND"],
                "council_tax": [1_500.0],
                "rent": [8_000.0],
                "tenure_type": ["RENT_PRIVATELY"],
            }
        ),
        fiscal_year="2024",
    )
    proj = extend_single_year_dataset(
        ds_base,
        tax_benefit_system_parameters=uk_system.parameters,
        end_year=2025,
    )
    ds_2024 = proj.datasets[2024]
    ds_2025 = proj.datasets[2025]
    # Simulate model-produced enum encoding on tenure_type + nullable la_code alias
    ds_2025._household["tenure_type"] = np.array(
        [TenureType.RENT_PRIVATELY.index], dtype=np.int16
    )
    ds_2025._enum_columns["tenure_type"] = TenureType
    ds_2025._household["la_code"] = pd.array([pd.NA], dtype=object)

    out_single = apply_single_year_uprating(ds_2025, ds_2024, uk_system.parameters)
    assert out_single is ds_2025
    assert ds_2025.household["la_code"].tolist() == [""]
    assert not pd.isna(ds_2025._household["la_code"]).any()

    # Round 69 P1 #6: Legacy UK region/region_name aliases raise GeographyConflictError on bad ordinals/floats/bools.
    class _LegacyRegionArrayDataset(Dataset):
        name = "test_legacy_region_array_dataset"
        label = "Test Legacy Region Array Dataset"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2026
        file_path = "dummy.h5"

        def __init__(self, extra_hh: dict[str, np.ndarray]):
            self._extra_hh = extra_hh

        def load_dataset(self):
            data = {
                "person_id": {2026: np.array([1])},
                "person_benunit_id": {2026: np.array([1])},
                "person_household_id": {2026: np.array([1])},
                "benunit_id": {2026: np.array([1])},
                "household_id": {2026: np.array([1])},
                "household_weight": {2026: np.array([1.0])},
                "council_tax": {2026: np.array([1_500.0])},
                "rent": {2026: np.array([0.0])},
                "tenure_type": {2026: np.array(["OWNED_OUTRIGHT"])},
                "age": {2026: np.array([35])},
                "employment_income": {2026: np.array([50_000.0])},
            }
            for k, arr in self._extra_hh.items():
                data[k] = {2026: arr}
            return data

    for alias_col in ("region", "region_name"):
        for bad_arr in (
            np.array([65538], dtype=np.int64),
            np.array([1.5], dtype=float),
            np.array([True], dtype=bool),
        ):
            with pytest.raises(GeographyConflictError):
                Simulation(dataset=_LegacyRegionArrayDataset({alias_col: bad_arr}))


def test_round70_uk_fixes():
    """Regressions for Round 70 UK findings (P0 #4, P1 #8)."""
    import numpy as np
    import pandas as pd

    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system as uk_system

    # Round 70 P0 #4: In-place apply_uprating(sim.dataset, copy=False) updates enum-backed person AND household tables.
    ds_2024 = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "marital_status": ["SINGLE"],
                "employment_income": [25_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["SCOTLAND"],
                "council_tax": [1_500.0],
                "rent": [8_000.0],
                "tenure_type": ["RENT_PRIVATELY"],
            }
        ),
        fiscal_year="2024",
    )
    ds_2025 = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "marital_status": ["SINGLE"],
                "employment_income": [1_234.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["SCOTLAND"],
                "council_tax": [1_500.0],
                "rent": [8_000.0],
                "tenure_type": ["RENT_PRIVATELY"],
            }
        ),
        fiscal_year="2025",
    )
    multi = UKMultiYearDataset(datasets=[ds_2024, ds_2025])
    sim = Simulation(dataset=multi)
    assert sim.dataset.datasets[2025]._enum_columns
    out = apply_uprating(sim.dataset, uk_system.parameters, copy=False)
    assert out is sim.dataset
    assert float(out.datasets[2025].person["employment_income"].iloc[0]) > 25_000.0
    assert float(out.datasets[2025].household["council_tax"].iloc[0]) > 1_500.0
    assert float(out.datasets[2025].household["rent"].iloc[0]) > 8_000.0

    # Round 70 P1 #8: UKMultiYearDataset raises GeographyConflictError on invalid region ordinal / boolean.
    for bad_reg in (np.array([65538], dtype=np.int64), np.array([True], dtype=bool)):
        bad_single = UKSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_benunit_id": [1],
                    "person_household_id": [1],
                    "age": [35],
                    "employment_income": [25_000.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "region": bad_reg,
                    "council_tax": [1_500.0],
                    "rent": [0.0],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                }
            ),
            fiscal_year="2025",
        )
        with pytest.raises(GeographyConflictError):
            Simulation(dataset=UKMultiYearDataset(datasets=[bad_single]))


def test_round71_uk_fixes():
    """Regressions for Round 71 UK findings (P0 #4; P1 #6, #7)."""
    import numpy as np
    import pandas as pd
    from policyengine_core.data import Dataset

    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system as uk_system

    # Round 71 P0 #4: In-place uprating aligns reordered 2025 person rows by person_id (no earnings swap).
    ds_2024 = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [35, 35],
                "marital_status": ["SINGLE", "SINGLE"],
                "employment_income": [50_000.0, 20_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0, 1.0],
                "region": ["LONDON", "LONDON"],
                "council_tax": [1_500.0, 1_500.0],
                "rent": [0.0, 0.0],
                "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
            }
        ),
        fiscal_year="2024",
    )
    ds_2025 = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [2, 1],
                "person_benunit_id": [2, 1],
                "person_household_id": [2, 1],
                "age": [35, 35],
                "marital_status": ["SINGLE", "SINGLE"],
                "employment_income": [1.0, 1.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0, 1.0],
                "region": ["LONDON", "LONDON"],
                "council_tax": [1_500.0, 1_500.0],
                "rent": [0.0, 0.0],
                "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
            }
        ),
        fiscal_year="2025",
    )
    sim_ord = Simulation(dataset=UKMultiYearDataset(datasets=[ds_2024, ds_2025]))
    out_ord = apply_uprating(sim_ord.dataset, uk_system.parameters, copy=False)
    p25 = out_ord.datasets[2025].person.set_index("person_id")
    assert float(p25.loc[1, "employment_income"]) > 50_000.0
    assert float(p25.loc[2, "employment_income"]) < 25_000.0

    # Round 71 P1 #6: Invalid non-geo marital_status raises ValueError, NOT GeographyConflictError.
    bad_ms = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "marital_status": np.array([True], dtype=object),
                "employment_income": [25_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["LONDON"],
                "council_tax": [1_500.0],
                "rent": [0.0],
                "tenure_type": ["OWNED_OUTRIGHT"],
            }
        ),
        fiscal_year="2025",
    )
    with pytest.raises(ValueError) as exc_info:
        Simulation(dataset=UKMultiYearDataset(datasets=[bad_ms]))
    assert not isinstance(exc_info.value, GeographyConflictError)

    # Round 71 P1 #7: Legacy TIME_PERIOD_ARRAYS region_name=["NO_SUCH"] raises GeographyConflictError.
    class _LegacyBadRegionName(Dataset):
        name = "test_legacy_bad_region_name"
        label = "Test Legacy Bad Region Name"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2026
        file_path = "dummy.h5"

        def load_dataset(self):
            return {
                "person_id": {2026: np.array([1])},
                "person_benunit_id": {2026: np.array([1])},
                "person_household_id": {2026: np.array([1])},
                "benunit_id": {2026: np.array([1])},
                "household_id": {2026: np.array([1])},
                "household_weight": {2026: np.array([1.0])},
                "council_tax": {2026: np.array([1_500.0])},
                "rent": {2026: np.array([0.0])},
                "tenure_type": {2026: np.array(["OWNED_OUTRIGHT"])},
                "age": {2026: np.array([35])},
                "employment_income": {2026: np.array([50_000.0])},
                "region_name": {2026: np.array(["NO_SUCH"])},
            }

    with pytest.raises(GeographyConflictError):
        Simulation(dataset=_LegacyBadRegionName())


def test_round72_uk_fixes():
    """Regressions for Round 72 UK findings (P0 #4, P1 #6)."""
    import numpy as np
    import pandas as pd
    from policyengine_core.data import Dataset

    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.system import system as uk_system

    # Round 72 P0 #4: Reordered 2025 rows keep savings_interest aligned by person_id (no swap).
    ds_2024 = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [35, 35],
                "marital_status": ["SINGLE", "SINGLE"],
                "employment_income": [50_000.0, 20_000.0],
                "savings_interest_income": [5_000.0, 200.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0, 1.0],
                "region": ["LONDON", "LONDON"],
                "council_tax": [1_500.0, 1_500.0],
                "rent": [0.0, 0.0],
                "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                "main_residence_value": [500_000.0, 100_000.0],
            }
        ),
        fiscal_year="2024",
    )
    ds_2025 = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [2, 1],
                "person_benunit_id": [2, 1],
                "person_household_id": [2, 1],
                "age": [35, 35],
                "marital_status": ["SINGLE", "SINGLE"],
                "employment_income": [1.0, 1.0],
                "savings_interest_income": [1.0, 1.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [2, 1]}),
        household=pd.DataFrame(
            {
                "household_id": [2, 1],
                "household_weight": [1.0, 1.0],
                "region": ["LONDON", "LONDON"],
                "council_tax": [1_500.0, 1_500.0],
                "rent": [0.0, 0.0],
                "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                "main_residence_value": [1.0, 1.0],
            }
        ),
        fiscal_year="2025",
    )
    sim_ord = Simulation(dataset=UKMultiYearDataset(datasets=[ds_2024, ds_2025]))
    out_ord = apply_uprating(sim_ord.dataset, uk_system.parameters, copy=False)
    p25 = out_ord.datasets[2025].person.set_index("person_id")
    h25 = out_ord.datasets[2025].household.set_index("household_id")
    assert float(p25.loc[1, "savings_interest_income"]) > 4_000.0
    assert float(p25.loc[2, "savings_interest_income"]) < 500.0
    assert float(h25.loc[1, "main_residence_value"]) > 400_000.0
    assert float(h25.loc[2, "main_residence_value"]) < 200_000.0

    # Round 72 P1 #6: TIME_PERIOD_ARRAYS country/brma/local_authority=["NO_SUCH"] raise GeographyConflictError,
    # while country=["NO_SUCH"] with explicit oa_code=["S00141165"] resolves SCOTLAND cleanly.
    class _LegacyGeoEnumDataset(Dataset):
        name = "test_legacy_geo_enum_dataset"
        label = "Test Legacy Geo Enum Dataset"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2026
        file_path = "dummy.h5"

        def __init__(self, extra_hh: dict[str, np.ndarray]):
            self._extra_hh = extra_hh

        def load_dataset(self):
            data = {
                "person_id": {2026: np.array([1])},
                "person_benunit_id": {2026: np.array([1])},
                "person_household_id": {2026: np.array([1])},
                "benunit_id": {2026: np.array([1])},
                "household_id": {2026: np.array([1])},
                "household_weight": {2026: np.array([1.0])},
                "council_tax": {2026: np.array([1_500.0])},
                "rent": {2026: np.array([0.0])},
                "tenure_type": {2026: np.array(["OWNED_OUTRIGHT"])},
                "age": {2026: np.array([35])},
                "employment_income": {2026: np.array([50_000.0])},
            }
            for k, arr in self._extra_hh.items():
                data[k] = {2026: arr}
            return data

    for bad_col in ("country", "brma", "local_authority"):
        with pytest.raises(GeographyConflictError):
            Simulation(dataset=_LegacyGeoEnumDataset({bad_col: np.array(["NO_SUCH"])}))

    sim_oa_override = Simulation(
        dataset=_LegacyGeoEnumDataset(
            {
                "country": np.array(["NO_SUCH"]),
                "oa_code": np.array(["S00141165"]),
            }
        )
    )
    assert sim_oa_override.calculate("country", 2026, decode_enums=True).tolist() == [
        "SCOTLAND"
    ]


def test_round73_uk_fixes():
    """Regressions for Round 73 UK findings (P0 #2, P1 #7)."""
    import numpy as np
    import pandas as pd
    from policyengine_core.data import Dataset

    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.data.isa_income import LEGACY_CONTRACT

    # Round 73 P0 #2: Reordered 2025 person rows without ISA column carry 2024 ISA by person_id (no income tax swap).
    ds_2024 = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [35, 35],
                "employment_income": [50_000.0, 50_000.0],
                "savings_interest_income": [3_000.0, 5_000.0],
                "individual_savings_account_interest_income": [500.0, 1_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0, 1.0],
                "region": ["LONDON", "LONDON"],
                "council_tax": [1_500.0, 1_500.0],
                "rent": [0.0, 0.0],
                "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
            }
        ),
        fiscal_year="2024",
        isa_income_contract=LEGACY_CONTRACT,
    )
    ds_2025_fwd = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [35, 35],
                "employment_income": [50_000.0, 50_000.0],
                "savings_interest_income": [3_000.0, 5_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0, 1.0],
                "region": ["LONDON", "LONDON"],
                "council_tax": [1_500.0, 1_500.0],
                "rent": [0.0, 0.0],
                "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
            }
        ),
        fiscal_year="2025",
        isa_income_contract=LEGACY_CONTRACT,
    )
    ds_2025_rev = UKSingleYearDataset(
        person=ds_2025_fwd.person.iloc[::-1].reset_index(drop=True),
        benunit=ds_2025_fwd.benunit.iloc[::-1].reset_index(drop=True),
        household=ds_2025_fwd.household.iloc[::-1].reset_index(drop=True),
        fiscal_year="2025",
        isa_income_contract=LEGACY_CONTRACT,
    )
    sim_fwd = Simulation(dataset=UKMultiYearDataset(datasets=[ds_2024, ds_2025_fwd]))
    sim_rev = Simulation(dataset=UKMultiYearDataset(datasets=[ds_2024, ds_2025_rev]))
    tax_fwd = dict(
        zip(
            sim_fwd.calculate("person_id", 2025).tolist(),
            sim_fwd.calculate("income_tax", 2025).tolist(),
        )
    )
    tax_rev = dict(
        zip(
            sim_rev.calculate("person_id", 2025).tolist(),
            sim_rev.calculate("income_tax", 2025).tolist(),
        )
    )
    assert tax_rev[1] == pytest.approx(tax_fwd[1], abs=1.0)
    assert tax_rev[2] == pytest.approx(tax_fwd[2], abs=1.0)

    # Round 73 P1 #7: Legacy TIME_PERIOD_ARRAYS accepts curly-apostrophe local authority alias.
    class _LegacyCurlyLA(Dataset):
        name = "test_legacy_curly_la"
        label = "Test Legacy Curly LA"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2026
        file_path = "dummy.h5"

        def load_dataset(self):
            return {
                "person_id": {2026: np.array([1, 2])},
                "person_benunit_id": {2026: np.array([1, 2])},
                "person_household_id": {2026: np.array([1, 2])},
                "benunit_id": {2026: np.array([1, 2])},
                "household_id": {2026: np.array([1, 2])},
                "household_weight": {2026: np.array([1.0, 1.0])},
                "council_tax": {2026: np.array([1_500.0, 1_500.0])},
                "rent": {2026: np.array([0.0, 0.0])},
                "tenure_type": {2026: np.array(["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"])},
                "age": {2026: np.array([35, 35])},
                "employment_income": {2026: np.array([50_000.0, 50_000.0])},
                "local_authority": {
                    2026: np.array(["King\u2019s Lynn and West Norfolk", "UNKNOWN"])
                },
            }

    sim_curly = Simulation(dataset=_LegacyCurlyLA())
    assert sim_curly.calculate("local_authority", 2026, decode_enums=True).tolist()[
        0
    ] == ("KINGS_LYNN_AND_WEST_NORFOLK")


def test_round74_uk_fixes():
    """Round 74 UK regressions:
    - P0 #3: Mixed int/str person_ids across years align ISA carry by person_id without swapping.
    - P0 #4: Legacy normalization subtracts current-year non_cash_isa_cash_interest detail
      instead of stale prior-year ISA total.
    - P0 #5: apply_uprating on an already-normalized dataset matches apply_uprating on raw
      legacy data (no double-counting of carried ISA).
    - P1 #7: Legacy TIME_PERIOD_ARRAYS rejects left-curly apostrophe and backtick local
      authority spellings consistently with situation resolver and microcosm-geo.
    """
    import numpy as np
    import pandas as pd

    from microcosm.geo import GeographyConflictError
    from policyengine_core.data import Dataset
    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.data.isa_income import (
        ISA_INTEREST,
        LEGACY_CONTRACT,
        SAVINGS_INTEREST,
    )
    from policyengine_uk.system import system

    def _mk_year(year, pids, savings, isa=None, non_cash_isa=None):
        p = pd.DataFrame(
            {
                "person_id": pids,
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [35, 35],
                "employment_income": [50_000.0, 50_000.0],
                SAVINGS_INTEREST: savings,
            }
        )
        if isa is not None:
            p[ISA_INTEREST] = isa
        if non_cash_isa is not None:
            p["non_cash_isa_cash_interest"] = non_cash_isa
        return UKSingleYearDataset(
            fiscal_year=year,
            person=p,
            benunit=pd.DataFrame({"benunit_id": [1, 2]}),
            household=pd.DataFrame(
                {
                    "household_id": [1, 2],
                    "household_weight": [1.0, 1.0],
                    "oa_code": ["E00000001", "E00000001"],
                    "council_tax": [0.0, 0.0],
                    "rent": [0.0, 0.0],
                    "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                }
            ),
            isa_income_contract=LEGACY_CONTRACT,
        )

    # P0 #3: Mixed int [1, 2] in 2024 and str ["2", "1"] in 2025 match integer [2, 1] taxes.
    ds_int = UKMultiYearDataset(
        datasets=[
            _mk_year(2024, [1, 2], [3000.0, 5000.0], isa=[500.0, 1000.0]),
            _mk_year(2025, [2, 1], [5000.0, 3000.0]),
        ]
    )
    ds_str = UKMultiYearDataset(
        datasets=[
            _mk_year(2024, [1, 2], [3000.0, 5000.0], isa=[500.0, 1000.0]),
            _mk_year(2025, ["2", "1"], [5000.0, 3000.0]),
        ]
    )
    sim_int = Simulation(dataset=ds_int)
    sim_str = Simulation(dataset=ds_str)
    tax_int = sim_int.calculate("income_tax", 2025).tolist()
    tax_str = sim_str.calculate("income_tax", 2025).tolist()
    assert tax_str == pytest.approx(tax_int, abs=1e-4)

    # P0 #4: Current-year non_cash_isa_cash_interest=[1200, 500] matches supplying ISA total=[1200, 500].
    ds_detail = UKMultiYearDataset(
        datasets=[
            _mk_year(2024, [1, 2], [3000.0, 5000.0], isa=[500.0, 1000.0]),
            _mk_year(2025, [2, 1], [5000.0, 3000.0], non_cash_isa=[1200.0, 500.0]),
        ]
    )
    ds_total = UKMultiYearDataset(
        datasets=[
            _mk_year(2024, [1, 2], [3000.0, 5000.0], isa=[500.0, 1000.0]),
            _mk_year(2025, [2, 1], [5000.0, 3000.0], isa=[1200.0, 500.0]),
        ]
    )
    sim_detail = Simulation(dataset=ds_detail)
    sim_total = Simulation(dataset=ds_total)
    assert sim_detail.calculate("capital_income", 2025).tolist() == pytest.approx(
        sim_total.calculate("capital_income", 2025).tolist(), abs=1e-4
    )
    assert sim_detail.calculate("income_tax", 2025).tolist() == pytest.approx(
        sim_total.calculate("income_tax", 2025).tolist(), abs=1e-4
    )

    # P0 #5: apply_uprating(Simulation(dataset=raw).dataset, params) matches apply_uprating(raw, params).
    up_raw = apply_uprating(ds_int, system.parameters)
    up_norm = apply_uprating(Simulation(dataset=ds_int).dataset, system.parameters)
    sim_up_raw = Simulation(dataset=up_raw)
    sim_up_norm = Simulation(dataset=up_norm)
    assert sim_up_norm.calculate("capital_income", 2025).tolist() == pytest.approx(
        sim_up_raw.calculate("capital_income", 2025).tolist(), abs=1e-4
    )
    assert sim_up_norm.calculate("income_tax", 2025).tolist() == pytest.approx(
        sim_up_raw.calculate("income_tax", 2025).tolist(), abs=1e-4
    )

    # P1 #7: Left-curly apostrophe and backtick local authorities raise GeographyConflictError
    # consistently with situation resolver and microcosm-geo.
    for bad_la in ("King\u2018s Lynn and West Norfolk", "King`s Lynn and West Norfolk"):

        class _LegacyBadLA(Dataset):
            name = "test_legacy_bad_la"
            label = "Test Legacy Bad LA"
            data_format = Dataset.TIME_PERIOD_ARRAYS
            time_period = 2026
            file_path = "dummy.h5"

            def load_dataset(self, _val=bad_la):
                return {
                    "person_id": {2026: np.array([1])},
                    "person_benunit_id": {2026: np.array([1])},
                    "person_household_id": {2026: np.array([1])},
                    "benunit_id": {2026: np.array([1])},
                    "household_id": {2026: np.array([1])},
                    "household_weight": {2026: np.array([1.0])},
                    "council_tax": {2026: np.array([1_500.0])},
                    "rent": {2026: np.array([0.0])},
                    "tenure_type": {2026: np.array(["OWNED_OUTRIGHT"])},
                    "age": {2026: np.array([35])},
                    "local_authority": {2026: np.array([_val])},
                }

        with pytest.raises(GeographyConflictError):
            Simulation(dataset=_LegacyBadLA())


def test_round75_uk_fixes():
    """Round 75 UK regressions:
    - P0 #5: Group-ID dtype changes ([1, 2, 10] int vs ["1", "2", "10"] str) align household OA
      moves by ID value, not lexical sort order.
    - P1 #2: Legacy normalization scales prior-year non_cash_isa_cash_interest detail by the
      ONS household_interest_income index so 2025 capital income stays £5,000.
    - P1 #3: apply_uprating handles schema transitions from 2024 ISA total to 2025
      non_cash_isa_cash_interest detail without KeyError.
    - P1 #4: reset_growthfactor_uprating (no_economic_assumptions) resets ISA detail before
      savings_interest_income deterministically (independent of set iteration order).
    - P1 #5: Standalone apply_single_year_uprating(ds[2026], ds[2025], params) preserves
      inherited 2024 ISA history on normalized datasets.
    """
    import pandas as pd

    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import (
        apply_single_year_uprating,
        apply_uprating,
    )
    from policyengine_uk.data.isa_income import (
        ISA_INTEREST,
        LEGACY_CONTRACT,
        SAVINGS_INTEREST,
    )
    from policyengine_uk.scenarios import no_economic_assumptions
    from policyengine_uk.system import system

    # P0 #5: Group-ID dtype change [1, 2, 10] -> ["1", "2", "10"] keeps OA move on household 2.
    def _mk_3hh(year, ids, oas):
        return UKSingleYearDataset(
            fiscal_year=year,
            person=pd.DataFrame(
                {
                    "person_id": [1, 2, 10],
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": [35, 35, 35],
                    "employment_income": [50_000.0, 50_000.0, 50_000.0],
                    SAVINGS_INTEREST: [5_000.0, 5_000.0, 5_000.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": [1.0, 1.0, 1.0],
                    "oa_code": oas,
                    "council_tax": [0.0, 0.0, 0.0],
                    "rent": [0.0, 0.0, 0.0],
                    "tenure_type": [
                        "OWNED_OUTRIGHT",
                        "OWNED_OUTRIGHT",
                        "OWNED_OUTRIGHT",
                    ],
                }
            ),
            isa_income_contract=LEGACY_CONTRACT,
        )

    oas_24 = ["E00000001", "E00000001", "E00000001"]
    oas_25 = ["E00000001", "S00135307", "E00000001"]
    sim_grp_int = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_3hh(2024, [1, 2, 10], oas_24),
                _mk_3hh(2025, [1, 2, 10], oas_25),
            ]
        )
    )
    sim_grp_str = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_3hh(2024, [1, 2, 10], oas_24),
                _mk_3hh(2025, ["1", "2", "10"], oas_25),
            ]
        )
    )
    assert sim_grp_str.calculate("income_tax", 2025).tolist() == pytest.approx(
        sim_grp_int.calculate("income_tax", 2025).tolist(), abs=1e-4
    )

    def _mk_1p(year, savings=5_000.0, isa=None, detail=None):
        p = pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "employment_income": [50_000.0],
                SAVINGS_INTEREST: [savings],
            }
        )
        if isa is not None:
            p[ISA_INTEREST] = [isa]
        if detail is not None:
            p["non_cash_isa_cash_interest"] = [detail]
        return UKSingleYearDataset(
            fiscal_year=year,
            person=p,
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "oa_code": ["E00000001"],
                    "council_tax": [0.0],
                    "rent": [0.0],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                }
            ),
            isa_income_contract=LEGACY_CONTRACT,
        )

    # P1 #2: 2024 non_cash_isa_cash_interest=2000 (omitted in 2025) preserves £5,000 capital income.
    ds_det_carry = UKMultiYearDataset(
        datasets=[_mk_1p(2024, detail=2_000.0), _mk_1p(2025)]
    )
    sim_det_carry = Simulation(dataset=ds_det_carry)
    assert float(sim_det_carry.calculate("capital_income", 2025)[0]) == pytest.approx(
        5_000.0, abs=1e-2
    )
    assert float(sim_det_carry.calculate("income_tax", 2025)[0]) == pytest.approx(
        8_454.08, abs=0.5
    )

    # P1 #3: apply_uprating handles 2024 ISA total -> 2025 non_cash_isa_cash_interest without KeyError.
    ds_trans = UKMultiYearDataset(
        datasets=[_mk_1p(2024, isa=1_000.0), _mk_1p(2025, detail=2_000.0)]
    )
    up_trans = apply_uprating(ds_trans, system.parameters)
    assert up_trans[2025].person["non_cash_isa_cash_interest"].tolist() == [2_000.0]

    # P1 #4: no_economic_assumptions matches between raw and normalized with 2024/2025 ISA detail.
    ds_det_2yr = UKMultiYearDataset(
        datasets=[_mk_1p(2024, detail=1_000.0), _mk_1p(2025, detail=2_000.0)]
    )
    sim_nea_raw = Simulation(dataset=ds_det_2yr, scenario=no_economic_assumptions)
    sim_nea_norm = Simulation(
        dataset=Simulation(dataset=ds_det_2yr).dataset,
        scenario=no_economic_assumptions,
    )
    assert float(sim_nea_norm.calculate("capital_income", 2025)[0]) == pytest.approx(
        float(sim_nea_raw.calculate("capital_income", 2025)[0]), abs=1e-4
    )
    assert float(sim_nea_norm.calculate("income_tax", 2025)[0]) == pytest.approx(
        float(sim_nea_raw.calculate("income_tax", 2025)[0]), abs=1e-4
    )

    # P1 #5: Standalone apply_single_year_uprating(ds[2026], ds[2025], params) matches raw vs normalized.
    ds_3yr_raw = UKMultiYearDataset(
        datasets=[_mk_1p(2024, isa=2_000.0), _mk_1p(2025), _mk_1p(2026)]
    )
    ds_3yr_norm = Simulation(dataset=ds_3yr_raw).dataset.copy()
    ds_3yr_raw_copy = ds_3yr_raw.copy()
    apply_single_year_uprating(
        ds_3yr_raw_copy[2026], ds_3yr_raw_copy[2025], system.parameters
    )
    apply_single_year_uprating(ds_3yr_norm[2026], ds_3yr_norm[2025], system.parameters)
    sim_sa_raw = Simulation(dataset=ds_3yr_raw_copy)
    sim_sa_norm = Simulation(dataset=ds_3yr_norm)
    assert float(sim_sa_norm.calculate("capital_income", 2026)[0]) == pytest.approx(
        float(sim_sa_raw.calculate("capital_income", 2026)[0]), abs=1e-4
    )
    assert float(sim_sa_norm.calculate("income_tax", 2026)[0]) == pytest.approx(
        float(sim_sa_raw.calculate("income_tax", 2026)[0]), abs=1e-4
    )


def test_round76_uk_fixes(tmp_path):
    """Round 76 P1 #3: Under no_economic_assumptions, raw legacy dataset with 2024
    non_cash_isa_cash_interest=2000 (omitted in 2025) matches normalized dataset
    (£5,000 capital income, £8,432 tax) because normalization uses the active
    simulation parameters rather than the unfrozen baseline index.
    """
    import pandas as pd

    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.isa_income import LEGACY_CONTRACT, SAVINGS_INTEREST
    from policyengine_uk.scenarios import no_economic_assumptions

    def _mk(year, detail=None):
        p = pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "employment_income": [50_000.0],
                SAVINGS_INTEREST: [5_000.0],
            }
        )
        if detail is not None:
            p["non_cash_isa_cash_interest"] = [detail]
        return UKSingleYearDataset(
            fiscal_year=year,
            person=p,
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "oa_code": ["E00000001"],
                    "council_tax": [0.0],
                    "rent": [0.0],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                }
            ),
            isa_income_contract=LEGACY_CONTRACT,
        )

    raw = UKMultiYearDataset(datasets=[_mk(2024, detail=2_000.0), _mk(2025)])
    sim_raw = Simulation(dataset=raw, scenario=no_economic_assumptions)
    sim_norm = Simulation(
        dataset=Simulation(dataset=raw).dataset, scenario=no_economic_assumptions
    )
    assert float(sim_raw.calculate("capital_income", 2025)[0]) == pytest.approx(
        5_000.0, abs=1e-2
    )
    assert float(sim_raw.calculate("income_tax", 2025)[0]) == pytest.approx(
        float(sim_norm.calculate("income_tax", 2025)[0]), abs=1e-4
    )

    # Round 77 P1 #1: Reusing normalized dataset under no_economic_assumptions when
    # base year 2024 omits savings_interest_income matches raw (£5,000 capital income, £8,432 tax).
    p_2024_no_sav = pd.DataFrame(
        {
            "person_id": [1],
            "person_benunit_id": [1],
            "person_household_id": [1],
            "age": [35],
            "employment_income": [50_000.0],
            "non_cash_isa_cash_interest": [2_000.0],
        }
    )
    ds_2024_no_sav = UKSingleYearDataset(
        fiscal_year=2024,
        person=p_2024_no_sav,
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "oa_code": ["E00000001"],
                "council_tax": [0.0],
                "rent": [0.0],
                "tenure_type": ["OWNED_OUTRIGHT"],
            }
        ),
        isa_income_contract=LEGACY_CONTRACT,
    )
    raw_no_base_sav = UKMultiYearDataset(datasets=[ds_2024_no_sav, _mk(2025)])
    sim_raw_nbs = Simulation(dataset=raw_no_base_sav, scenario=no_economic_assumptions)
    sim_norm_nbs = Simulation(
        dataset=Simulation(dataset=raw_no_base_sav).dataset,
        scenario=no_economic_assumptions,
    )
    assert float(sim_norm_nbs.calculate("capital_income", 2025)[0]) == pytest.approx(
        5_000.0, abs=1e-2
    )
    assert float(sim_norm_nbs.calculate("income_tax", 2025)[0]) == pytest.approx(
        float(sim_raw_nbs.calculate("income_tax", 2025)[0]), abs=1e-4
    )

    # Round 78 P1 #1: Normalized UK data under no_economic_assumptions matches raw when
    # current year (2025) supplies explicit non_cash_isa_cash_interest=3000 while 2024
    # has non_cash_isa_cash_interest=2000 and no savings_interest_income.
    ds_2025_with_detail = _mk(2025)
    ds_2025_with_detail.person["non_cash_isa_cash_interest"] = [3_000.0]
    raw_cur_detail = UKMultiYearDataset(datasets=[ds_2024_no_sav, ds_2025_with_detail])
    sim_raw_cd = Simulation(dataset=raw_cur_detail, scenario=no_economic_assumptions)
    sim_norm_cd = Simulation(
        dataset=Simulation(dataset=raw_cur_detail).dataset,
        scenario=no_economic_assumptions,
    )
    assert float(sim_raw_cd.calculate("capital_income", 2025)[0]) == pytest.approx(
        5_000.0, abs=1e-2
    )
    assert float(sim_norm_cd.calculate("capital_income", 2025)[0]) == pytest.approx(
        5_000.0, abs=1e-2
    )
    assert float(sim_norm_cd.calculate("income_tax", 2025)[0]) == pytest.approx(
        float(sim_raw_cd.calculate("income_tax", 2025)[0]), abs=1e-4
    )

    # Round 78 P1 #2: Saving a normalized UKMultiYearDataset to HDF5 preserves
    # _inherited_isa so no_economic_assumptions on the reloaded file matches in-memory.
    norm_path = tmp_path / "normalized_round78.h5"
    Simulation(dataset=raw_no_base_sav).dataset.save(str(norm_path))
    reloaded_norm = UKMultiYearDataset(file_path=str(norm_path))
    sim_reloaded_nbs = Simulation(
        dataset=reloaded_norm, scenario=no_economic_assumptions
    )
    assert float(
        sim_reloaded_nbs.calculate("capital_income", 2025)[0]
    ) == pytest.approx(5_000.0, abs=1e-2)
    assert float(sim_reloaded_nbs.calculate("income_tax", 2025)[0]) == pytest.approx(
        float(sim_norm_nbs.calculate("income_tax", 2025)[0]), abs=1e-4
    )

    # Round 79 P1 #3: Saving and replaying a normalized single-year dataset (sim.dataset[2025])
    # preserves its persisted _inherited_isa exemption on both in-memory and HDF5 replay.
    sim_orig_r79 = Simulation(dataset=raw)
    orig_tax_2025 = float(sim_orig_r79.calculate("income_tax", 2025)[0])
    single_2025 = sim_orig_r79.dataset[2025]
    sim_replay_mem = Simulation(dataset=single_2025)
    assert float(sim_replay_mem.calculate("income_tax", 2025)[0]) == pytest.approx(
        orig_tax_2025, abs=1e-2
    )
    single_2025_path = tmp_path / "single_2025_round79.h5"
    single_2025.save(str(single_2025_path))
    sim_replay_disk = Simulation(dataset=str(single_2025_path))
    assert float(sim_replay_disk.calculate("income_tax", 2025)[0]) == pytest.approx(
        orig_tax_2025, abs=1e-2
    )

    # Round 80 P1 #2: Annual replay (in-memory and HDF5) preserves tax_free_savings_income
    # and household_net_income via _inherited_isa fallback, not just income_tax.
    orig_tfsi_2025 = float(sim_orig_r79.calculate("tax_free_savings_income", 2025)[0])
    orig_net_2025 = float(sim_orig_r79.calculate("household_net_income", 2025)[0])
    for sim_rep in (sim_replay_mem, sim_replay_disk):
        assert float(
            sim_rep.calculate("tax_free_savings_income", 2025)[0]
        ) == pytest.approx(orig_tfsi_2025, abs=1e-2)
        assert float(
            sim_rep.calculate("household_net_income", 2025)[0]
        ) == pytest.approx(orig_net_2025, abs=1e-2)

    # Round 81 P1 #3: Annual replay of dataset[2027] preserves non_cash_isa_cash_interest
    # and isa_cash_interest_flat_rate_charge (£502.46) both in memory and via HDF5.
    def _mk_r81_yr(y, with_detail=False):
        p = pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "employment_income": [50_000.0],
                "savings_interest_income": [10_000.0],
            }
        )
        if with_detail:
            p["non_cash_isa_cash_interest"] = [2_000.0]
        return UKSingleYearDataset(
            fiscal_year=y,
            person=p,
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "oa_code": ["E00000001"],
                    "council_tax": [0.0],
                    "rent": [0.0],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                }
            ),
            isa_income_contract=LEGACY_CONTRACT,
        )

    sim_r81_orig = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[_mk_r81_yr(2026, with_detail=True), _mk_r81_yr(2027)]
        )
    )
    orig_chg_27 = float(
        sim_r81_orig.calculate("isa_cash_interest_flat_rate_charge", 2027)[0]
    )
    orig_net_27 = float(sim_r81_orig.calculate("household_net_income", 2027)[0])
    assert orig_chg_27 > 400.0
    single_27 = sim_r81_orig.dataset[2027]
    single_27_path = tmp_path / "single_2027_round81.h5"
    single_27.save(str(single_27_path))
    for sim_rep_27 in (
        Simulation(dataset=single_27),
        Simulation(dataset=str(single_27_path)),
    ):
        assert float(
            sim_rep_27.calculate("isa_cash_interest_flat_rate_charge", 2027)[0]
        ) == pytest.approx(orig_chg_27, abs=1e-2)
        assert float(
            sim_rep_27.calculate("household_net_income", 2027)[0]
        ) == pytest.approx(orig_net_27, abs=1e-2)

    # Round 81 P1 #4: reconcile_uk_household_frame_for_scoping matches int 1 (2024) to str "1" (2026).
    from policyengine_uk.utils.oa_resolver import (
        reconcile_uk_household_frame_for_scoping,
    )

    obs_hh_r81 = pd.DataFrame(
        {"household_id": [1], "oa_code": ["S00135307"], "household_weight": [1.0]}
    )
    cur_hh_r81 = pd.DataFrame(
        {"household_id": ["1"], "oa_code": [""], "household_weight": [1.0]}
    )
    rec_r81 = reconcile_uk_household_frame_for_scoping(
        cur_hh_r81, 2026, {"region"}, obs_hh_df=obs_hh_r81, obs_year=2024
    )
    assert str(rec_r81["region"].iloc[0]) == "SCOTLAND"

    # Round 81 P1 #6: UK OA aliases (la_code_oa, constituency_code_oa, region_code_oa) are
    # registered Household variables on TaxBenefitSystem so downstream API validators accept them.
    from policyengine_uk.system import system as uk_sys

    for alias_v in ("la_code_oa", "constituency_code_oa", "region_code_oa"):
        assert alias_v in uk_sys.variables
        assert uk_sys.variables[alias_v].entity.key == "household"
    sim_la_oa = Simulation(
        situation={
            "people": {
                "p": {"age": {"2026": 35}, "employment_income": {"2026": 50_000}}
            },
            "households": {
                "h": {"members": ["p"], "la_code_oa": {"2026": "S12000033"}}
            },
        }
    )
    assert str(sim_la_oa.calculate("region", 2026, decode_enums=True)[0]) == "SCOTLAND"
    assert str(sim_la_oa.calculate("la_code_oa", 2026)[0]) == "S12000033"

    # Round 82 P1 #2: Annual replay of sim.dataset[2027] preserves non_cash_isa_cash_interest
    # charge (£502.46) even when 2027 supplies explicit tax_free_savings_income=1000.
    ds_27_tfsi = _mk_r81_yr(2027)
    ds_27_tfsi.person["tax_free_savings_income"] = [1_000.0]
    sim_r82_tfsi = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[_mk_r81_yr(2026, with_detail=True), ds_27_tfsi]
        )
    )
    orig_chg_tfsi = float(
        sim_r82_tfsi.calculate("isa_cash_interest_flat_rate_charge", 2027)[0]
    )
    orig_net_tfsi = float(sim_r82_tfsi.calculate("household_net_income", 2027)[0])
    assert orig_chg_tfsi > 400.0
    s27_tfsi = sim_r82_tfsi.dataset[2027]
    s27_tfsi_path = tmp_path / "single_2027_tfsi_r82.h5"
    s27_tfsi.save(str(s27_tfsi_path))
    for sim_rep_tfsi in (
        Simulation(dataset=s27_tfsi),
        Simulation(dataset=str(s27_tfsi_path)),
    ):
        assert float(
            sim_rep_tfsi.calculate("isa_cash_interest_flat_rate_charge", 2027)[0]
        ) == pytest.approx(orig_chg_tfsi, abs=1e-2)
        assert float(
            sim_rep_tfsi.calculate("household_net_income", 2027)[0]
        ) == pytest.approx(orig_net_tfsi, abs=1e-2)

    # Round 82 P1 #3: reconcile_uk_household_frame_for_scoping matches ["001","2"] -> ["1","2"].
    obs_r82_3 = pd.DataFrame(
        {
            "household_id": ["001", "2"],
            "oa_code": ["S00135307", "S00135307"],
            "household_weight": [1.0, 1.0],
        }
    )
    cur_r82_3 = pd.DataFrame(
        {
            "household_id": ["1", "2"],
            "oa_code": ["", ""],
            "household_weight": [1.0, 1.0],
        }
    )
    rec_r82_3 = reconcile_uk_household_frame_for_scoping(
        cur_r82_3, 2026, {"region"}, obs_hh_df=obs_r82_3, obs_year=2024
    )
    assert rec_r82_3["region"].tolist() == ["SCOTLAND", "SCOTLAND"]

    # Round 82 P1 #4: UK annual loading aligns [2, 10] (2024) with ["02", "0010"] (2026)
    # without lexical sort swapping Scottish and English taxes.
    def _mk_r82_swap_yr(yr, ids):
        return UKSingleYearDataset(
            fiscal_year=yr,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": [35, 35],
                    "employment_income": [50_000.0, 50_000.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": [1.0, 1.0],
                    "oa_code": ["S00135307", "E00000001"],
                    "council_tax": [0.0, 0.0],
                    "rent": [0.0, 0.0],
                    "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                }
            ),
        )

    sim_r82_num = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[_mk_r82_swap_yr(2024, [2, 10]), _mk_r82_swap_yr(2026, [2, 10])]
        )
    )
    sim_r82_pad = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_r82_swap_yr(2024, [2, 10]),
                _mk_r82_swap_yr(2026, ["02", "0010"]),
            ]
        )
    )
    assert sim_r82_pad.calculate("income_tax", 2026).tolist() == pytest.approx(
        sim_r82_num.calculate("income_tax", 2026).tolist(), abs=1e-2
    )

    # Round 83 P1 #3: UK scoping handles mixed int/str IDs [1, "002"] without TypeError.
    obs_r83_3 = pd.DataFrame(
        {
            "household_id": [1, 2],
            "oa_code": ["S00135307", "E00000001"],
            "household_weight": [1.0, 1.0],
        }
    )
    cur_r83_3 = pd.DataFrame(
        {
            "household_id": pd.Series([1, "002"], dtype=object),
            "oa_code": ["", ""],
            "household_weight": [1.0, 1.0],
        }
    )
    rec_r83_3 = reconcile_uk_household_frame_for_scoping(
        cur_r83_3, 2026, {"region"}, obs_hh_df=obs_r83_3, obs_year=2024
    )
    assert rec_r83_3["region"].tolist() == ["SCOTLAND", "LONDON"]

    # Round 83 P1 #4: UK no_economic_assumptions aligns reversed zero-padded IDs ["0010", "02"]
    # with [2, 10] without swapping household/person inputs.
    def _mk_r83_4_yr(yr, ids, oas, wages, ctax):
        return UKSingleYearDataset(
            fiscal_year=yr,
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": [35, 35],
                    "employment_income": wages,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": [1.0, 1.0],
                    "oa_code": oas,
                    "council_tax": ctax,
                    "rent": [0.0, 0.0],
                    "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                }
            ),
        )

    sim_r83_4_ref = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_r83_4_yr(
                    2024,
                    [2, 10],
                    ["S00135307", "E00000001"],
                    [50_000.0, 20_000.0],
                    [1_000.0, 2_000.0],
                ),
                _mk_r83_4_yr(
                    2026,
                    [10, 2],
                    ["E00000001", "S00135307"],
                    [30_000.0, 60_000.0],
                    [3_000.0, 4_000.0],
                ),
            ]
        ),
        scenario=no_economic_assumptions,
    )
    sim_r83_4_pad = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_r83_4_yr(
                    2024,
                    [2, 10],
                    ["S00135307", "E00000001"],
                    [50_000.0, 20_000.0],
                    [1_000.0, 2_000.0],
                ),
                _mk_r83_4_yr(
                    2026,
                    ["0010", "02"],
                    ["E00000001", "S00135307"],
                    [30_000.0, 60_000.0],
                    [3_000.0, 4_000.0],
                ),
            ]
        ),
        scenario=no_economic_assumptions,
    )
    assert sim_r83_4_pad.calculate("income_tax", 2026).tolist() == pytest.approx(
        sim_r83_4_ref.calculate("income_tax", 2026).tolist(), abs=1e-2
    )

    # Round 83 P1 #5: Annual replay preserves per-person inherited ISA charges across
    # reversed zero-padded IDs [2, 10] -> ["0010", "02"].
    def _mk_r83_5_yr(yr, ids, detail=None, tfsi=None):
        p = {
            "person_id": ids,
            "person_benunit_id": ids,
            "person_household_id": ids,
            "age": [35, 35],
            "employment_income": [50_000.0, 50_000.0],
            "savings_interest_income": [10_000.0, 10_000.0],
        }
        if detail is not None:
            p["non_cash_isa_cash_interest"] = detail
        if tfsi is not None:
            p["tax_free_savings_income"] = tfsi
        return UKSingleYearDataset(
            fiscal_year=yr,
            person=pd.DataFrame(p),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": [1.0, 1.0],
                    "oa_code": ["E00000001", "E00000001"],
                    "council_tax": [0.0, 0.0],
                    "rent": [0.0, 0.0],
                    "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                }
            ),
            isa_income_contract=LEGACY_CONTRACT,
        )

    sim_r83_5_orig = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_r83_5_yr(2026, [2, 10], detail=[2_000.0, 4_000.0]),
                _mk_r83_5_yr(2027, ["0010", "02"], tfsi=[1_000.0, 1_000.0]),
            ]
        )
    )
    sim_r83_5_rep = Simulation(dataset=sim_r83_5_orig.dataset[2027])
    orig_chg_by_id = dict(
        zip(
            [str(int(str(x))) for x in sim_r83_5_orig.populations["person"].ids],
            sim_r83_5_orig.calculate(
                "isa_cash_interest_flat_rate_charge", 2027
            ).tolist(),
        )
    )
    rep_chg_by_id = dict(
        zip(
            [str(int(str(x))) for x in sim_r83_5_rep.populations["person"].ids],
            sim_r83_5_rep.calculate(
                "isa_cash_interest_flat_rate_charge", 2027
            ).tolist(),
        )
    )
    assert rep_chg_by_id["2"] == pytest.approx(orig_chg_by_id["2"], abs=1e-2)
    assert rep_chg_by_id["10"] == pytest.approx(orig_chg_by_id["10"], abs=1e-2)

    # Round 83 P1 #6 & #7: filter_dataset, subsample, and UKMultiYearDataset([snapshot])
    # all preserve the inherited non_cash_isa_cash_interest charge (£502.46).
    from policyengine_uk.data.filter_dataset import filter_dataset

    sim_filt_r83 = Simulation(dataset=filter_dataset(sim_r82_tfsi, 1, year=2027))
    assert float(
        sim_filt_r83.calculate("isa_cash_interest_flat_rate_charge", 2027)[0]
    ) == pytest.approx(orig_chg_tfsi, abs=1e-2)
    sim_sub_src = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[_mk_r81_yr(2026, with_detail=True), ds_27_tfsi]
        )
    )
    sim_sub_src.subsample(n=1, time_period=2027)
    sim_sub_rep = Simulation(dataset=sim_sub_src.dataset[2027])
    assert float(
        sim_sub_rep.calculate("isa_cash_interest_flat_rate_charge", 2027)[0]
    ) == pytest.approx(orig_chg_tfsi, abs=1e-2)
    sim_multi_snap = Simulation(dataset=UKMultiYearDataset(datasets=[s27_tfsi]))
    assert float(
        sim_multi_snap.calculate("isa_cash_interest_flat_rate_charge", 2027)[0]
    ) == pytest.approx(orig_chg_tfsi, abs=1e-2)


def test_round84_uk_fixes():
    """Round 84 P1 #3 & #4 regressions."""
    import pandas as pd

    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.filter_dataset import filter_dataset

    # Round 84 P1 #3: filter_dataset and subsample handle annual IDs gaining leading zeros (1 -> "01").
    ds_r84_26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "employment_income": [50_000.0],
                "months_since_last_birthday": [2],
                "attends_private_school": [False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "oa_code": ["S00135307"],
                "council_tax": [0.0],
                "household_weight": [1.0],
            }
        ),
    )
    ds_r84_27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": ["01"],
                "person_benunit_id": ["01"],
                "person_household_id": ["01"],
                "age": [35],
                "employment_income": [50_000.0],
                "months_since_last_birthday": [2],
                "attends_private_school": [False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ["01"]}),
        household=pd.DataFrame(
            {
                "household_id": ["01"],
                "oa_code": ["S00135307"],
                "council_tax": [0.0],
                "household_weight": [1.0],
            }
        ),
    )
    sim_r84_id = Simulation(dataset=UKMultiYearDataset(datasets=[ds_r84_26, ds_r84_27]))
    filt_int = filter_dataset(sim_r84_id, 1, year=2027)
    assert len(filt_int.household) == 1
    assert len(filt_int.person) == 1
    assert len(filt_int.benunit) == 1
    filt_str = filter_dataset(sim_r84_id, "01", year=2027)
    assert len(filt_str.household) == 1
    assert str(filt_str.household["oa_code"].iloc[0]) == "S00135307"
    sim_r84_sub = Simulation(
        dataset=UKMultiYearDataset(datasets=[ds_r84_26, ds_r84_27])
    )
    sim_r84_sub.subsample(n=1, time_period=2027)
    assert len(sim_r84_sub.dataset[2027].household) == 1

    # Round 84 P1 #4: UK snapshot replay preserves BOTH inherited ISA total (£4,000)
    # and inherited non-cash ISA detail (£2,093.60) without substituting detail for total.
    ds_r84_isa_26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "employment_income": [50_000.0],
                "savings_interest_income": [10_000.0],
                "individual_savings_account_interest_income": [4_000.0],
                "non_cash_isa_cash_interest": [2_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "oa_code": ["E00000001"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "council_tax": [0.0],
                "rent": [0.0],
                "household_weight": [1.0],
            }
        ),
    )
    ds_r84_isa_27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "employment_income": [50_000.0],
                "savings_interest_income": [10_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "oa_code": ["E00000001"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "council_tax": [0.0],
                "rent": [0.0],
                "household_weight": [1.0],
            }
        ),
    )
    sim_r84_isa_orig = Simulation(
        dataset=UKMultiYearDataset(datasets=[ds_r84_isa_26, ds_r84_isa_27])
    )
    orig_tfsi_27 = float(sim_r84_isa_orig.calculate("tax_free_savings_income", 2027)[0])
    orig_net_27 = float(sim_r84_isa_orig.calculate("household_net_income", 2027)[0])
    sim_r84_isa_rep = Simulation(
        dataset=UKMultiYearDataset(datasets=[sim_r84_isa_orig.dataset[2027]])
    )
    assert float(
        sim_r84_isa_rep.calculate("tax_free_savings_income", 2027)[0]
    ) == pytest.approx(orig_tfsi_27, abs=1e-2)
    assert float(
        sim_r84_isa_rep.calculate("household_net_income", 2027)[0]
    ) == pytest.approx(orig_net_27, abs=1e-2)
    sim_r84_isa_single = Simulation(dataset=sim_r84_isa_orig.dataset[2027])
    assert float(
        sim_r84_isa_single.calculate("tax_free_savings_income", 2027)[0]
    ) == pytest.approx(orig_tfsi_27, abs=1e-2)
    assert float(
        sim_r84_isa_single.calculate("household_net_income", 2027)[0]
    ) == pytest.approx(orig_net_27, abs=1e-2)


def test_round85_uk_fixes():
    """Round 85 P1 #4, #5, #6 regressions."""
    import pandas as pd

    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.filter_dataset import filter_dataset
    from policyengine_uk.data.isa_income import ADDITIVE_CONTRACT

    # Round 85 P1 #4 & #5: ["1", "001", "2"] -> ["1", "001", "0002"] aligns
    # unambiguously without lexical fallback; filter_dataset("001") and subsample succeed.
    def _mk_r85_mix(y: int, hh_ids: list[str], weights: list[float]):
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(
                {
                    "person_id": [11, 22, 33],
                    "person_benunit_id": [11, 22, 33],
                    "person_household_id": pd.Series(hh_ids, dtype=object),
                    "age": [35, 35, 35],
                    "employment_income": [50_000.0, 50_000.0, 50_000.0],
                    "months_since_last_birthday": [2, 2, 2],
                    "attends_private_school": [False, False, False],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [11, 22, 33]}),
            household=pd.DataFrame(
                {
                    "household_id": pd.Series(hh_ids, dtype=object),
                    "oa_code": ["E00000001", "E00000001", "S00135307"],
                    "council_tax": [0.0, 0.0, 0.0],
                    "rent": [0.0, 0.0, 0.0],
                    "household_weight": weights,
                }
            ),
        )

    sim_mix = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_r85_mix(2026, ["1", "001", "2"], [1.0, 1.0, 1.0]),
                _mk_r85_mix(2027, ["1", "001", "0002"], [1.0, 1.0, 1.0]),
            ]
        )
    )
    tax_27 = dict(
        zip(
            sim_mix.populations["person"].ids.tolist(),
            sim_mix.calculate("income_tax", 2027).tolist(),
        )
    )
    assert float(tax_27[22]) == pytest.approx(7_486.0, abs=1.0)
    assert float(tax_27[33]) == pytest.approx(8_974.89, abs=5.0)

    # P1 #5: filter_dataset(sim, "001", year=2026) does not raise InvalidIndexError.
    sim_26_only = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[_mk_r85_mix(2026, ["1", "001", "2"], [1.0, 1.0, 1.0])]
        )
    )
    filt_001 = filter_dataset(sim_26_only, "001", year=2026)
    assert len(filt_001.household) == 1
    assert str(filt_001.household["household_id"].iloc[0]) == "001"

    # P1 #4 subsample part: weights [0, 0, 1] in 2026 selects household "2" -> "0002" in 2027.
    sim_sub_mix = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_r85_mix(2026, ["1", "001", "2"], [0.0, 0.0, 1.0]),
                _mk_r85_mix(2027, ["1", "001", "0002"], [1.0, 1.0, 1.0]),
            ]
        )
    )
    sim_sub_mix.subsample(n=1, time_period=2026)
    assert len(sim_sub_mix.dataset[2027].household) == 1
    assert str(sim_sub_mix.dataset[2027].household["oa_code"].iloc[0]) == "S00135307"

    # Round 85 P1 #6: ADDITIVE_CONTRACT snapshots preserve inherited ISA income (£4,187.20)
    # and ISA cash-interest charge (£502.46) on replay.
    ds_add_26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "employment_income": [50_000.0],
                "savings_interest_income": [10_000.0],
                "individual_savings_account_interest_income": [4_000.0],
                "non_cash_isa_cash_interest": [2_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "oa_code": ["E00000001"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "council_tax": [0.0],
                "rent": [0.0],
                "household_weight": [1.0],
            }
        ),
        isa_income_contract=ADDITIVE_CONTRACT,
    )
    ds_add_27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "employment_income": [50_000.0],
                "savings_interest_income": [10_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "oa_code": ["E00000001"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "council_tax": [0.0],
                "rent": [0.0],
                "household_weight": [1.0],
            }
        ),
        isa_income_contract=ADDITIVE_CONTRACT,
    )
    sim_add_orig = Simulation(
        dataset=UKMultiYearDataset(datasets=[ds_add_26, ds_add_27])
    )
    orig_add_tfsi = float(sim_add_orig.calculate("tax_free_savings_income", 2027)[0])
    orig_add_chg = float(
        sim_add_orig.calculate("isa_cash_interest_flat_rate_charge", 2027)[0]
    )
    sim_add_rep = Simulation(
        dataset=UKMultiYearDataset(datasets=[sim_add_orig.dataset[2027]])
    )
    assert float(
        sim_add_rep.calculate("tax_free_savings_income", 2027)[0]
    ) == pytest.approx(orig_add_tfsi, abs=1e-2)
    assert float(
        sim_add_rep.calculate("isa_cash_interest_flat_rate_charge", 2027)[0]
    ) == pytest.approx(orig_add_chg, abs=1e-2)

    # Round 86 #3: filter_dataset(sim, "0002", year=2027) matches unambiguously even when
    # unrelated households "1" and "001" collide under int normalization.
    filt_0002 = filter_dataset(sim_mix, "0002", year=2027)
    assert len(filt_0002.household) == 1
    assert str(filt_0002.household["oa_code"].iloc[0]) == "S00135307"

    # Round 86 #4: uprate_council_tax aligns reversed ["0002", "001", "1"] against ["1", "001", "2"].
    from policyengine_uk.data.economic_assumptions import uprate_council_tax
    from policyengine_uk.system import system as uk_system

    prev_ct = _mk_r85_mix(2026, ["1", "001", "2"], [1.0, 1.0, 1.0])
    prev_ct.household = prev_ct.household.assign(council_tax=[100.0, 200.0, 300.0])
    cur_ct = _mk_r85_mix(2027, ["1", "001", "0002"], [1.0, 1.0, 1.0])
    cur_ct.household = (
        cur_ct.household.assign(council_tax=[100.0, 200.0, 300.0])
        .iloc[::-1]
        .reset_index(drop=True)
    )
    uprated_ct = uprate_council_tax(cur_ct, prev_ct, uk_system.parameters)
    ct_by_id = dict(
        zip(
            uprated_ct.household["household_id"].tolist(),
            uprated_ct.household["council_tax"].tolist(),
        )
    )
    assert ct_by_id["0002"] > ct_by_id["001"] > ct_by_id["1"]

    # Round 86 #5: to_input_dataframe() exports collision-free IDs when "1" and "001" collide as ints.
    distinct_geo = _mk_r85_mix(2026, ["1", "001", "2"], [1.0, 1.0, 1.0])
    distinct_geo.household = distinct_geo.household.assign(
        council_tax=[100.0, 200.0, 300.0],
        oa_code=["E00000001", "S00135307", "S00135307"],
    )
    sim_dist = Simulation(dataset=UKMultiYearDataset(datasets=[distinct_geo]))
    df_dist = sim_dist.to_input_dataframe()
    sim_dist_rep = Simulation(dataset=df_dist)
    assert (
        sim_dist_rep.calculate("oa_code", 2026, map_to="person").tolist()
        == sim_dist.calculate("oa_code", 2026, map_to="person").tolist()
    )

    # Round 86 #6: single-year snapshot replay uprates inherited ISA & detail into 2028 identically
    # to original & multi-year replay for both detail=False and detail=True.
    for with_det in (False, True):
        p26_cols = {
            "person_id": [1],
            "person_benunit_id": [1],
            "person_household_id": [1],
            "age": [35],
            "employment_income": [50_000.0],
            "savings_interest_income": [10_000.0],
            "individual_savings_account_interest_income": [4_000.0],
        }
        if with_det:
            p26_cols["non_cash_isa_cash_interest"] = [2_000.0]
        d26 = UKSingleYearDataset(
            fiscal_year=2026,
            person=pd.DataFrame(p26_cols),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=ds_add_26.household.copy(),
            isa_income_contract=ADDITIVE_CONTRACT,
        )
        orig_s = Simulation(
            dataset=UKMultiYearDataset(datasets=[d26, ds_add_27.copy()])
        )
        snap_s = orig_s.dataset[2027]
        single_s = Simulation(dataset=snap_s)
        for yr in (2027, 2028):
            assert float(
                single_s.calculate("tax_free_savings_income", yr)[0]
            ) == pytest.approx(
                float(orig_s.calculate("tax_free_savings_income", yr)[0]), abs=1e-2
            )
            assert float(
                single_s.calculate("isa_cash_interest_flat_rate_charge", yr)[0]
            ) == pytest.approx(
                float(orig_s.calculate("isa_cash_interest_flat_rate_charge", yr)[0]),
                abs=1e-2,
            )


def test_round87_uk_fixes():
    """Round 87 UK P1 regressions (#3, #4, #5, #6)."""
    import pandas as pd

    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.filter_dataset import filter_dataset
    from policyengine_uk.data.isa_income import ADDITIVE_CONTRACT

    # R87 #3: UK DataFrame export preserves non-colliding benefit unit ID 900000003
    # (so its UC deduction draw stays identical) while only renumbering colliding slots.
    ds_uc = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3],
                "person_benunit_id": pd.Series(
                    ["900000004", "0900000004", "900000003"], dtype=object
                ),
                "person_household_id": [1, 2, 3],
                "age": [35, 35, 35],
            }
        ),
        benunit=pd.DataFrame(
            {
                "benunit_id": pd.Series(
                    ["900000004", "0900000004", "900000003"], dtype=object
                ),
                "would_claim_uc": [True, True, True],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2, 3],
                "oa_code": ["E00000001", "E00000001", "E00000001"],
                "council_tax": [0.0, 0.0, 0.0],
                "rent": [0.0, 0.0, 0.0],
                "household_weight": [1.0, 1.0, 1.0],
            }
        ),
    )
    sim_uc = Simulation(dataset=UKMultiYearDataset(datasets=[ds_uc]))
    uc_orig = dict(
        zip(
            sim_uc.populations["person"].ids.tolist(),
            sim_uc.calculate("universal_credit", 2026, map_to="person").tolist(),
        )
    )
    sim_uc_rep = Simulation(dataset=sim_uc.to_input_dataframe())
    uc_rep = dict(
        zip(
            sim_uc_rep.populations["person"].ids.tolist(),
            sim_uc_rep.calculate("universal_credit", 2026, map_to="person").tolist(),
        )
    )
    assert float(uc_rep[3]) == pytest.approx(float(uc_orig[3]), abs=1e-2)

    # R87 #4: Exporting a UK single-year snapshot to DataFrame preserves inherited ISA income.
    ds_isa_26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "employment_income": [50_000.0],
                "savings_interest_income": [10_000.0],
                "individual_savings_account_interest_income": [4_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "oa_code": ["E00000001"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "council_tax": [0.0],
                "rent": [0.0],
                "household_weight": [1.0],
            }
        ),
        isa_income_contract=ADDITIVE_CONTRACT,
    )
    ds_isa_27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "employment_income": [50_000.0],
                "savings_interest_income": [10_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=ds_isa_26.household.copy(),
        isa_income_contract=ADDITIVE_CONTRACT,
    )
    sim_isa_orig = Simulation(
        dataset=UKMultiYearDataset(datasets=[ds_isa_26, ds_isa_27])
    )
    sim_isa_single = Simulation(dataset=sim_isa_orig.dataset[2027])
    sim_isa_df = Simulation(dataset=sim_isa_single.to_input_dataframe())
    assert float(
        sim_isa_df.calculate("tax_free_savings_income", 2027)[0]
    ) == pytest.approx(
        float(sim_isa_single.calculate("tax_free_savings_income", 2027)[0]), abs=1e-2
    )
    assert float(
        sim_isa_df.calculate("household_net_income", 2027)[0]
    ) == pytest.approx(
        float(sim_isa_single.calculate("household_net_income", 2027)[0]), abs=1e-2
    )

    # R87 #5: Snapshot replay keeps distinct person IDs ["1", "001"] ISA incomes separate.
    ds_p_26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": pd.Series(["1", "001"], dtype=object),
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [35, 35],
                "employment_income": [50_000.0, 50_000.0],
                "savings_interest_income": [10_000.0, 10_000.0],
                "individual_savings_account_interest_income": [1_000.0, 4_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "oa_code": ["E00000001", "E00000001"],
                "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 1.0],
            }
        ),
        isa_income_contract=ADDITIVE_CONTRACT,
    )
    ds_p_27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": pd.Series(["1", "001"], dtype=object),
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [35, 35],
                "employment_income": [50_000.0, 50_000.0],
                "savings_interest_income": [10_000.0, 10_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=ds_p_26.household.copy(),
        isa_income_contract=ADDITIVE_CONTRACT,
    )
    sim_p_orig = Simulation(dataset=UKMultiYearDataset(datasets=[ds_p_26, ds_p_27]))
    orig_p_tfsi = sim_p_orig.calculate("tax_free_savings_income", 2027).tolist()
    for rep_ds in (
        sim_p_orig.dataset[2027],
        UKMultiYearDataset(datasets=[sim_p_orig.dataset[2027]]),
    ):
        sim_p_rep = Simulation(dataset=rep_ds)
        assert sim_p_rep.calculate(
            "tax_free_savings_income", 2027
        ).tolist() == pytest.approx(orig_p_tfsi, abs=1e-2)

    # R87 #6: filter_dataset(sim_mix, 2, year=2027) matches unique household "0002"
    # even when unrelated "1" and "001" exist.
    def _mk_mix(y: int, hh_ids: list[str]):
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(
                {
                    "person_id": [11, 22, 33],
                    "person_benunit_id": [11, 22, 33],
                    "person_household_id": pd.Series(hh_ids, dtype=object),
                    "age": [35, 35, 35],
                    "months_since_last_birthday": [2, 2, 2],
                    "attends_private_school": [False, False, False],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [11, 22, 33]}),
            household=pd.DataFrame(
                {
                    "household_id": pd.Series(hh_ids, dtype=object),
                    "oa_code": ["E00000001", "E00000001", "S00135307"],
                    "council_tax": [0.0, 0.0, 0.0],
                    "rent": [0.0, 0.0, 0.0],
                    "household_weight": [1.0, 1.0, 1.0],
                }
            ),
        )

    sim_m = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_mix(2026, ["1", "001", "2"]),
                _mk_mix(2027, ["1", "001", "0002"]),
            ]
        )
    )
    filt_int_2 = filter_dataset(sim_m, 2, year=2027)
    assert len(filt_int_2.household) == 1
    assert len(filt_int_2.person) == 1
    assert str(filt_int_2.household["oa_code"].iloc[0]) == "S00135307"


def test_round88_uk_fixes(tmp_path):
    """Round 88 UK P1 regressions (#2, #4, #5)."""
    import pandas as pd

    from policyengine_uk import Simulation
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.filter_dataset import filter_dataset
    from policyengine_uk.data.isa_income import ADDITIVE_CONTRACT

    # R88 #2: DataFrame export preserves unique 2027 benunit_id override instead of
    # overwriting 2027 with 2026's collision-replacement IDs.
    ds_uc88 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3],
                "person_benunit_id": pd.Series(
                    ["900000004", "0900000004", "900000003"], dtype=object
                ),
                "person_household_id": [1, 2, 3],
                "age": [35, 35, 35],
            }
        ),
        benunit=pd.DataFrame(
            {
                "benunit_id": pd.Series(
                    ["900000004", "0900000004", "900000003"], dtype=object
                ),
                "would_claim_uc": [True, True, True],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2, 3],
                "oa_code": ["E00000001", "E00000001", "E00000001"],
                "council_tax": [0.0, 0.0, 0.0],
                "rent": [0.0, 0.0, 0.0],
                "household_weight": [1.0, 1.0, 1.0],
            }
        ),
    )
    sim_uc88 = Simulation(dataset=UKMultiYearDataset(datasets=[ds_uc88]))
    sim_uc88.set_input("benunit_id", 2027, [900000007, 900000008, 900000010])
    df_uc88 = sim_uc88.to_input_dataframe()
    assert set(df_uc88["benunit_id__2027"].tolist()) == {
        900000007,
        900000008,
        900000010,
    }
    with pytest.raises(ValueError, match="differ"):
        Simulation(dataset=df_uc88)

    # R88 #4: HDF5 save/reload of reversed 2026 slice decodes byte _inherited_isa_person_ids
    # so ["1", "001"] keep their distinct ISA amounts [1030.20, 4120.80].
    def _mk_h5_yr(y: int, pids: list[str], isa_vals=None):
        p_cols = {
            "person_id": pd.Series(pids, dtype=object),
            "person_benunit_id": [1, 2] if pids == ["1", "001"] else [2, 1],
            "person_household_id": [1, 2] if pids == ["1", "001"] else [2, 1],
            "age": [35, 35],
            "employment_income": [50_000.0, 50_000.0],
            "savings_interest_income": [10_000.0, 10_000.0],
        }
        if isa_vals is not None:
            p_cols["individual_savings_account_interest_income"] = isa_vals
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(p_cols),
            benunit=pd.DataFrame({"benunit_id": [1, 2]}),
            household=pd.DataFrame(
                {
                    "household_id": [1, 2],
                    "oa_code": ["E00000001", "E00000001"],
                    "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                    "council_tax": [0.0, 0.0],
                    "rent": [0.0, 0.0],
                    "household_weight": [1.0, 1.0],
                }
            ),
            isa_income_contract=ADDITIVE_CONTRACT,
        )

    sim_h5_src = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_h5_yr(2024, ["1", "001"]),
                _mk_h5_yr(2025, ["1", "001"], [1_000.0, 4_000.0]),
                _mk_h5_yr(2026, ["001", "1"]),
            ]
        )
    )
    orig_h5_isa = dict(
        zip(
            sim_h5_src.populations["person"].ids.tolist(),
            sim_h5_src.calculate("tax_free_savings_income", 2026).tolist(),
        )
    )
    slice_path = tmp_path / "slice_2026.h5"
    sim_h5_src.dataset[2026].save(str(slice_path))
    reloaded_26 = UKSingleYearDataset(file_path=str(slice_path))
    sim_h5_rep = Simulation(
        dataset=UKMultiYearDataset(datasets=[sim_h5_src.dataset[2024], reloaded_26])
    )
    rep_h5_isa = dict(
        zip(
            sim_h5_rep.populations["person"].ids.tolist(),
            sim_h5_rep.calculate("tax_free_savings_income", 2026).tolist(),
        )
    )
    assert float(rep_h5_isa["1"]) == pytest.approx(float(orig_h5_isa["1"]), abs=1e-2)
    assert float(rep_h5_isa["001"]) == pytest.approx(
        float(orig_h5_isa["001"]), abs=1e-2
    )

    # R88 #5: filter_dataset matches benefit unit "2" -> "0002" unambiguously even when
    # unrelated benefit units "1" and "001" collide.
    def _mk_bu_yr(y: int, bu_ids: list[str]):
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(
                {
                    "person_id": [1, 2, 3],
                    "person_benunit_id": pd.Series(["1", "001", "2"], dtype=object),
                    "person_household_id": [1, 2, 3],
                    "age": [35, 35, 35],
                    "months_since_last_birthday": [2, 2, 2],
                    "attends_private_school": [False, False, False],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": pd.Series(bu_ids, dtype=object)}),
            household=pd.DataFrame(
                {
                    "household_id": [1, 2, 3],
                    "oa_code": ["E00000001", "E00000001", "S00135307"],
                    "council_tax": [0.0, 0.0, 0.0],
                    "rent": [0.0, 0.0, 0.0],
                    "household_weight": [1.0, 1.0, 1.0],
                }
            ),
        )

    sim_bu88 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_bu_yr(2026, ["1", "001", "2"]),
                _mk_bu_yr(2027, ["1", "001", "0002"]),
            ]
        )
    )
    filt_bu = filter_dataset(sim_bu88, 3, year=2027)
    assert len(filt_bu.benunit) == 1
    assert str(filt_bu.benunit["benunit_id"].iloc[0]) == "0002"
    # R89 #2: filtered dataset must replay cleanly in Simulation.
    sim_bu88_rep = Simulation(dataset=UKMultiYearDataset(datasets=[filt_bu]))
    assert sim_bu88_rep.household.count == 1
    assert str(sim_bu88_rep.populations["benunit"].ids[0]) == "0002"


def test_round89_uk_fixes():
    """Verify Round 89 UK fixes: bytes/str exact match, multi-year export override, scoping ID format change."""
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.utils.oa_resolver import (
        reconcile_uk_household_frame_for_scoping,
    )

    # R89 #1: [b"1", "1"] distinct object-dtype person IDs reversed in 2027 must not swap income.
    ds_b26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": pd.Series([b"1", "1"], dtype=object),
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [35, 35],
                "employment_income": [25_000.0, 60_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 1.0],
            }
        ),
    )
    ds_b27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": pd.Series(["1", b"1"], dtype=object),
                "person_benunit_id": [2, 1],
                "person_household_id": [2, 1],
                "age": [36, 36],
                "employment_income": [60_000.0, 25_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 1.0],
            }
        ),
    )
    sim_b = Simulation(dataset=UKMultiYearDataset(datasets=[ds_b26, ds_b27]))
    tax_by_pid = dict(
        zip(
            sim_b.populations["person"].ids.tolist(),
            sim_b.calculate("income_tax", 2027).tolist(),
        )
    )
    assert float(tax_by_pid[b"1"]) == pytest.approx(2486.0, abs=5.0)
    assert float(tax_by_pid["1"]) == pytest.approx(11432.0, abs=5.0)

    # R89 #3: 2026 + 2027 collided benunit_id copies + unique 2027 benunit_id override
    # must export the override verbatim instead of replacing it from collided person_benunit_id.
    def _mk_uc89(y: int):
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(
                {
                    "person_id": [1, 2, 3],
                    "person_benunit_id": pd.Series(
                        ["900000004", "0900000004", "900000003"], dtype=object
                    ),
                    "person_household_id": [1, 2, 3],
                    "age": [35, 35, 35],
                }
            ),
            benunit=pd.DataFrame(
                {
                    "benunit_id": pd.Series(
                        ["900000004", "0900000004", "900000003"], dtype=object
                    ),
                    "would_claim_uc": [True, True, True],
                }
            ),
            household=pd.DataFrame(
                {
                    "household_id": [1, 2, 3],
                    "oa_code": ["E00000001", "E00000001", "E00000001"],
                    "council_tax": [0.0, 0.0, 0.0],
                    "rent": [0.0, 0.0, 0.0],
                    "household_weight": [1.0, 1.0, 1.0],
                }
            ),
        )

    sim_uc89 = Simulation(
        dataset=UKMultiYearDataset(datasets=[_mk_uc89(2026), _mk_uc89(2027)])
    )
    sim_uc89.set_input("benunit_id", 2027, [900000007, 900000008, 900000010])
    df_uc89 = sim_uc89.to_input_dataframe()
    assert set(df_uc89["benunit_id__2027"].tolist()) == {
        900000007,
        900000008,
        900000010,
    }
    with pytest.raises(ValueError):
        Simulation(dataset=df_uc89)

    # R89 #4: reconcile_uk_household_frame_for_scoping carries Scotland OA forward
    # from "2" to "0002" even when unrelated "1" and "001" collide.
    obs_hh = pd.DataFrame(
        {
            "household_id": pd.Series(["1", "001", "2"], dtype=object),
            "oa_code": ["E00000001", "E00000001", "S00135307"],
            "household_weight": [1.0, 1.0, 1.0],
        }
    )
    tgt_hh = pd.DataFrame(
        {
            "household_id": pd.Series(["1", "001", "0002"], dtype=object),
            "household_weight": [1.0, 1.0, 1.0],
        }
    )
    rec_hh = reconcile_uk_household_frame_for_scoping(
        tgt_hh, 2027, {"region", "country", "oa_code"}, obs_hh_df=obs_hh, obs_year=2026
    )
    assert str(rec_hh.loc[2, "oa_code"]) == "S00135307"
    assert str(rec_hh.loc[2, "country"]).upper() == "SCOTLAND"


def test_round90_uk_fixes():
    """Verify Round 90 UK fixes: bytes/str scoping, int64 collision export, many-to-one filter, uprating ID drift, multi-year ISA detail replay."""
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.data.filter_dataset import filter_dataset
    from policyengine_uk.data.isa_income import ADDITIVE_CONTRACT
    from policyengine_uk.system import system as uk_system
    from policyengine_uk.utils.oa_resolver import (
        reconcile_uk_household_frame_for_scoping,
    )

    # R90 #1: object-dtype [b"1", "1"] scoping preserves Scotland on b"1"
    obs_b = pd.DataFrame(
        {
            "household_id": pd.Series([b"1", "1"], dtype=object),
            "oa_code": ["S00135307", "E00000001"],
            "household_weight": [1.0, 1.0],
        }
    )
    tgt_b = pd.DataFrame(
        {
            "household_id": pd.Series([b"1", "1"], dtype=object),
            "household_weight": [1.0, 1.0],
        }
    )
    rec_b = reconcile_uk_household_frame_for_scoping(
        tgt_b, 2027, {"region", "country", "oa_code"}, obs_hh_df=obs_b, obs_year=2026
    )
    assert str(rec_b.loc[0, "oa_code"]) == "S00135307"
    assert str(rec_b.loc[0, "country"]).upper() == "SCOTLAND"
    assert str(rec_b.loc[1, "oa_code"]) == "E00000001"

    # R90 #2: int64 person IDs [1, 4294967297] collide in int32 holder; export dedupes and replays cleanly
    ds_i64 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 4294967297],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [35, 40],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 1.0],
            }
        ),
    )
    sim_i64 = Simulation(dataset=UKMultiYearDataset(datasets=[ds_i64]))
    df_i64 = sim_i64.to_input_dataframe()
    assert len(set(df_i64["person_id__2026"].tolist())) == 2
    sim_i64_rep = Simulation(dataset=df_i64)
    assert sim_i64_rep.person.count == 2

    # R90 #3: two-person household with mixed 2027 links ["0002", "2"] keeps BOTH residents in filter_dataset
    ds_m26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": pd.Series(["2", "2"], dtype=object),
                "person_household_id": pd.Series(["2", "2"], dtype=object),
                "age": [35, 34],
                "months_since_last_birthday": [2, 2],
                "attends_private_school": [False, False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": pd.Series(["2"], dtype=object)}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["2"], dtype=object),
                "oa_code": ["S00135307"],
                "council_tax": [1000.0],
                "rent": [0.0],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "household_weight": [37.0],
            }
        ),
    )
    ds_m27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": pd.Series(["0002", "2"], dtype=object),
                "person_household_id": pd.Series(["0002", "2"], dtype=object),
                "age": [36, 35],
                "months_since_last_birthday": [2, 2],
                "attends_private_school": [False, False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": pd.Series(["0002"], dtype=object)}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["0002"], dtype=object),
                "council_tax": [1000.0],
                "rent": [0.0],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "household_weight": [37.0],
            }
        ),
    )
    sim_m = Simulation(dataset=UKMultiYearDataset(datasets=[ds_m26, ds_m27]))
    filt_m = filter_dataset(sim_m, "0002", year=2027)
    assert len(filt_m.person) == 2
    sim_m_rep = Simulation(dataset=UKMultiYearDataset(datasets=[filt_m]))
    assert sim_m_rep.person.count == 2

    # R90 #5: apply_uprating with ID drift "2" -> "0002" preserves Scottish council tax growth and CTB
    def _mk_ct_ds(hh_id_27: str, p_hh_27: str):
        d26 = UKSingleYearDataset(
            fiscal_year=2026,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_benunit_id": pd.Series(["2"], dtype=object),
                    "person_household_id": pd.Series(["2"], dtype=object),
                    "age": [35],
                    "council_tax_benefit_reported": [200.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": pd.Series(["2"], dtype=object)}),
            household=pd.DataFrame(
                {
                    "household_id": pd.Series(["2"], dtype=object),
                    "oa_code": ["S00135307"],
                    "council_tax": [1000.0],
                    "rent": [0.0],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                    "household_weight": [1.0],
                }
            ),
        )
        d27 = UKSingleYearDataset(
            fiscal_year=2027,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_benunit_id": pd.Series([p_hh_27], dtype=object),
                    "person_household_id": pd.Series([p_hh_27], dtype=object),
                    "age": [36],
                    "council_tax_benefit_reported": [200.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": pd.Series([hh_id_27], dtype=object)}),
            household=pd.DataFrame(
                {
                    "household_id": pd.Series([hh_id_27], dtype=object),
                    "council_tax": [1000.0],
                    "rent": [0.0],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                    "household_weight": [1.0],
                }
            ),
        )
        return UKMultiYearDataset(datasets=[d26, d27])

    up_same = apply_uprating(_mk_ct_ds("2", "2"), uk_system.parameters, copy=True)
    up_drift = apply_uprating(_mk_ct_ds("0002", "2"), uk_system.parameters, copy=True)
    assert float(up_drift[2027].household["council_tax"].iloc[0]) == pytest.approx(
        float(up_same[2027].household["council_tax"].iloc[0]), abs=1e-4
    )
    assert float(
        up_drift[2027].person["council_tax_benefit_reported"].iloc[0]
    ) == pytest.approx(
        float(up_same[2027].person["council_tax_benefit_reported"].iloc[0]), abs=1e-4
    )

    # R90 #6: multi-year replay with earlier no-detail slice + filtered 2027 slice preserves ISA cash-interest charge
    def _mk_isa_det(y: int, det_val=None):
        p = {
            "person_id": [1],
            "person_benunit_id": [1],
            "person_household_id": [1],
            "age": [35],
            "months_since_last_birthday": [2],
            "attends_private_school": [False],
            "employment_income": [40_000.0],
            "savings_interest_income": [0.0],
        }
        if det_val is not None:
            p["non_cash_isa_cash_interest"] = [det_val]
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(p),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "oa_code": ["E00000001"],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                    "council_tax": [0.0],
                    "rent": [0.0],
                    "household_weight": [1.0],
                }
            ),
            isa_income_contract=ADDITIVE_CONTRACT,
        )

    sim_det_src = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[_mk_isa_det(2026, 2000.0), _mk_isa_det(2027)]
        )
    )
    filt_det_27 = filter_dataset(sim_det_src, 1, year=2027)
    solo_charge = float(
        Simulation(dataset=UKMultiYearDataset(datasets=[filt_det_27])).calculate(
            "isa_cash_interest_flat_rate_charge", 2027
        )[0]
    )
    multi_charge = float(
        Simulation(
            dataset=UKMultiYearDataset(datasets=[_mk_isa_det(2025), filt_det_27])
        ).calculate("isa_cash_interest_flat_rate_charge", 2027)[0]
    )
    assert solo_charge > 400.0
    assert multi_charge == pytest.approx(solo_charge, abs=1e-2)


def test_round91_uk_fixes():
    """Verify Round 91 UK fixes: multi-slice ISA detail sidecars, empty-group int64 export, subsample many-to-one, filter_dataset full-table disambiguation, student loan uprater ID drift."""
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.economic_assumptions import apply_uprating
    from policyengine_uk.data.filter_dataset import filter_dataset
    from policyengine_uk.data.isa_income import ADDITIVE_CONTRACT
    from policyengine_uk.system import system as uk_system

    # R91 #1: filtered 2025 (from 2024 £2k) + filtered 2027 (from 2026 £8k) replayed together
    def _mk_isa91(y: int, det_val=None):
        p = {
            "person_id": [1],
            "person_benunit_id": [1],
            "person_household_id": [1],
            "age": [35],
            "months_since_last_birthday": [2],
            "attends_private_school": [False],
            "employment_income": [40_000.0],
            "savings_interest_income": [0.0],
        }
        if det_val is not None:
            p["non_cash_isa_cash_interest"] = [det_val]
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(p),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "oa_code": ["E00000001"],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                    "council_tax": [0.0],
                    "rent": [0.0],
                    "household_weight": [1.0],
                }
            ),
            isa_income_contract=ADDITIVE_CONTRACT,
        )

    sim_src91 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_isa91(2024, 2000.0),
                _mk_isa91(2025),
                _mk_isa91(2026, 8000.0),
                _mk_isa91(2027),
            ]
        )
    )
    src_chg = float(sim_src91.calculate("isa_cash_interest_flat_rate_charge", 2027)[0])
    f25 = filter_dataset(sim_src91, 1, year=2025)
    f27 = filter_dataset(sim_src91, 1, year=2027)
    rep_chg = float(
        Simulation(dataset=UKMultiYearDataset(datasets=[f25, f27])).calculate(
            "isa_cash_interest_flat_rate_charge", 2027
        )[0]
    )
    assert rep_chg == pytest.approx(src_chg, abs=1e-2)
    assert rep_chg > 1500.0

    # R91 #2: empty first household + resident in 4294967297 household exports matching IDs & replays
    ds_emp = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [4294967297],
                "age": [35],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 4294967297],
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 1.0],
            }
        ),
    )
    sim_emp = Simulation(dataset=UKMultiYearDataset(datasets=[ds_emp]))
    df_emp = sim_emp.to_input_dataframe()
    assert (
        df_emp["household_id__2026"].tolist()
        == df_emp["person_household_id__2026"].tolist()
    )
    sim_emp_rep = Simulation(dataset=df_emp)
    assert sim_emp_rep.person.count == 1

    # R91 #3: subsample keeps both residents with mixed 2027 links ["0002", "2"]
    ds_s26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": pd.Series(["2", "2"], dtype=object),
                "person_household_id": pd.Series(["2", "2"], dtype=object),
                "age": [35, 34],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": pd.Series(["2"], dtype=object)}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["2"], dtype=object),
                "oa_code": ["S00135307"],
                "council_tax": [0.0],
                "rent": [0.0],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "household_weight": [1.0],
            }
        ),
    )
    ds_s27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": pd.Series(["0002", "2"], dtype=object),
                "person_household_id": pd.Series(["0002", "2"], dtype=object),
                "age": [36, 35],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": pd.Series(["0002"], dtype=object)}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["0002"], dtype=object),
                "council_tax": [0.0],
                "rent": [0.0],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "household_weight": [1.0],
            }
        ),
    )
    sim_sub = Simulation(dataset=UKMultiYearDataset(datasets=[ds_s26, ds_s27]))
    sim_sub.subsample(n=1, time_period=2027)
    assert len(sim_sub.dataset[2027].person) == 2

    # R91 #4: filter_dataset disambiguates ["1", "01"] -> ["001", "01"] using full table
    ds_d26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": pd.Series(["1", "01"], dtype=object),
                "age": [35, 40],
                "months_since_last_birthday": [2, 2],
                "attends_private_school": [False, False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["1", "01"], dtype=object),
                "oa_code": ["S00135307", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 1.0],
            }
        ),
    )
    ds_d27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": pd.Series(["001", "01"], dtype=object),
                "age": [36, 41],
                "months_since_last_birthday": [2, 2],
                "attends_private_school": [False, False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["001", "01"], dtype=object),
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 1.0],
            }
        ),
    )
    sim_d = Simulation(dataset=UKMultiYearDataset(datasets=[ds_d26, ds_d27]))
    filt_d = filter_dataset(sim_d, "001", year=2027)
    assert str(filt_d.household["oa_code"].iloc[0]) == "S00135307"

    # R91 #5: uprate_student_loan_plans assigns PLAN_4 to Scottish resident when link stays "2" and hh_id becomes "0002"
    ds_sl26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": pd.Series(["2"], dtype=object),
                "age": [33],
                "employment_income": [55_000.0],
                "highest_education": ["TERTIARY"],
                "student_loan_plan": ["NONE"],
                "student_loan_repayments": [0.0],
                "would_claim_student_loan": [True],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["2"], dtype=object),
                "oa_code": ["S00135307"],
                "council_tax": [0.0],
                "rent": [0.0],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "household_weight": [1.0],
            }
        ),
    )
    ds_sl27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": pd.Series(["2"], dtype=object),
                "age": [33],
                "employment_income": [55_000.0],
                "highest_education": ["TERTIARY"],
                "student_loan_plan": ["NONE"],
                "student_loan_repayments": [0.0],
                "would_claim_student_loan": [True],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["0002"], dtype=object),
                "council_tax": [0.0],
                "rent": [0.0],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "household_weight": [1.0],
            }
        ),
    )
    up_sl = apply_uprating(
        UKMultiYearDataset(datasets=[ds_sl26, ds_sl27]), uk_system.parameters, copy=True
    )
    assert str(up_sl[2027].person["student_loan_plan"].iloc[0]) == "PLAN_4"


def test_round92_uk_fixes():
    """Verify Round 92 UK fixes: explicit earlier slice + newer sidecar ISA replay, subsample empty-sibling ID drift, filter_dataset full-table benunit matching."""
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.filter_dataset import filter_dataset
    from policyengine_uk.data.isa_income import ADDITIVE_CONTRACT

    # R92 #1: filtered 2024 (explicit £2k) + filtered 2027 (sidecar from 2026 £8k) preserves £2,009.86 charge
    def _mk_isa92(y: int, det_val=None):
        p = {
            "person_id": [1],
            "person_benunit_id": [1],
            "person_household_id": [1],
            "age": [35],
            "months_since_last_birthday": [2],
            "attends_private_school": [False],
            "employment_income": [40_000.0],
            "savings_interest_income": [0.0],
        }
        if det_val is not None:
            p["non_cash_isa_cash_interest"] = [det_val]
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(p),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "oa_code": ["E00000001"],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                    "council_tax": [0.0],
                    "rent": [0.0],
                    "household_weight": [1.0],
                }
            ),
            isa_income_contract=ADDITIVE_CONTRACT,
        )

    sim_src92 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_isa92(2024, 2000.0),
                _mk_isa92(2025),
                _mk_isa92(2026, 8000.0),
                _mk_isa92(2027),
            ]
        )
    )
    src_chg = float(sim_src92.calculate("isa_cash_interest_flat_rate_charge", 2027)[0])
    f24 = filter_dataset(sim_src92, 1, year=2024)
    f27 = filter_dataset(sim_src92, 1, year=2027)
    rep_chg = float(
        Simulation(dataset=UKMultiYearDataset(datasets=[f24, f27])).calculate(
            "isa_cash_interest_flat_rate_charge", 2027
        )[0]
    )
    assert rep_chg == pytest.approx(src_chg, abs=1e-2)
    assert rep_chg > 1500.0

    # R92 #3: subsample keeps resident & benunit in 2027 when hh_ids drift ["1", "01"] -> ["001", "01"] and "01" is empty
    ds_sub26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": pd.Series(["1"], dtype=object),
                "age": [35],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["1", "01"], dtype=object),
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 0.0],
            }
        ),
    )
    ds_sub27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": pd.Series(["001"], dtype=object),
                "age": [36],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["001", "01"], dtype=object),
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 0.0],
            }
        ),
    )
    sim_sub92 = Simulation(dataset=UKMultiYearDataset(datasets=[ds_sub26, ds_sub27]))
    sim_sub92.subsample(n=1, time_period=2026)
    assert len(sim_sub92.dataset[2027].person) == 1
    assert len(sim_sub92.dataset[2027].benunit) == 1

    # R92 #4: filter_dataset resolves person -> benunit on full table before slicing so ["1", "01"] -> ["001", "01"] replays
    ds_fb26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": pd.Series(["1", "01"], dtype=object),
                "person_household_id": [1, 2],
                "age": [35, 40],
                "months_since_last_birthday": [2, 2],
                "attends_private_school": [False, False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": pd.Series(["1", "01"], dtype=object)}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 1.0],
            }
        ),
    )
    ds_fb27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": pd.Series(["1", "01"], dtype=object),
                "person_household_id": [1, 2],
                "age": [36, 41],
                "months_since_last_birthday": [2, 2],
                "attends_private_school": [False, False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": pd.Series(["001", "01"], dtype=object)}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 1.0],
            }
        ),
    )
    sim_fb = Simulation(dataset=UKMultiYearDataset(datasets=[ds_fb26, ds_fb27]))
    filt_fb = filter_dataset(sim_fb, 1, year=2027)
    assert len(filt_fb.benunit) == 1
    sim_fb_rep = Simulation(dataset=UKMultiYearDataset(datasets=[filt_fb]))
    assert sim_fb_rep.person.count == 1


def test_round93_uk_fixes():
    """Verify Round 93 UK fixes: co-promoting ISA total with promoted detail, subsample fallback to pop IDs, filter_dataset lookup via simulation pop ID."""
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.filter_dataset import filter_dataset
    from policyengine_uk.data.isa_income import ADDITIVE_CONTRACT

    # R93 #1: promoting newer 2027 detail co-promotes 2027 ISA total so detail doesn't clobber total
    def _mk_isa93(y: int, tot=None, det=None):
        p = {
            "person_id": [1],
            "person_benunit_id": [1],
            "person_household_id": [1],
            "age": [35],
            "months_since_last_birthday": [2],
            "attends_private_school": [False],
            "employment_income": [40_000.0],
            "savings_interest_income": [0.0],
        }
        if tot is not None:
            p["individual_savings_account_interest_income"] = [tot]
        if det is not None:
            p["non_cash_isa_cash_interest"] = [det]
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(p),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "oa_code": ["E00000001"],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                    "council_tax": [0.0],
                    "rent": [0.0],
                    "household_weight": [1.0],
                }
            ),
            isa_income_contract=ADDITIVE_CONTRACT,
        )

    sim93 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_isa93(2024, 10_000.0, 2_000.0),
                _mk_isa93(2025),
                _mk_isa93(2026, 10_017.66698147, 8_000.0),
                _mk_isa93(2027),
            ]
        )
    )
    src_tot = float(
        sim93.calculate("individual_savings_account_interest_income", 2027)[0]
    )
    f24 = filter_dataset(sim93, 1, year=2024)
    f27 = filter_dataset(sim93, 1, year=2027)
    rep_tot = float(
        Simulation(dataset=UKMultiYearDataset(datasets=[f24, f27])).calculate(
            "individual_savings_account_interest_income", 2027
        )[0]
    )
    assert rep_tot == pytest.approx(src_tot, abs=1e-2)
    assert rep_tot > 10_000.0

    # R93 #2 & #3: ["1", "01"] -> ["001", "01"] with empty "01"
    ds26_93 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": pd.Series(["1"], dtype=object),
                "age": [35],
                "months_since_last_birthday": [2],
                "attends_private_school": [False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["1", "01"], dtype=object),
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 0.0],
            }
        ),
    )
    ds27_93_link1 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": pd.Series(["1"], dtype=object),
                "age": [36],
                "months_since_last_birthday": [2],
                "attends_private_school": [False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["001", "01"], dtype=object),
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 0.0],
            }
        ),
    )
    sim_sub93 = Simulation(
        dataset=UKMultiYearDataset(datasets=[ds26_93, ds27_93_link1])
    )
    # R93 #3: filter_dataset with simulation ID "1" extracts household "001" and resident
    filt93 = filter_dataset(sim_sub93, "1", year=2027)
    assert len(filt93.household) == 1
    assert len(filt93.person) == 1
    # R93 #2: subsample retains resident and benunit when person_household_id stays "1"
    sim_sub93.subsample(n=1, time_period=2026)
    assert len(sim_sub93.dataset[2027].person) == 1
    assert len(sim_sub93.dataset[2027].benunit) == 1


def test_round94_uk_fixes():
    """Verify Round 94 UK fixes: TFSI does not mask ISA carry, member fallback in filter/subsample, benunit drift replay, bytes/str 1-to-1 subsample."""
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    from policyengine_uk.data.filter_dataset import filter_dataset
    from policyengine_uk.data.isa_income import ADDITIVE_CONTRACT

    # R94 #1: 2024 £10k ISA, 2025 £0 tax_free_savings_income, 2026 £0 ISA, 2027 blank -> replay [2024, 2025, 2027] gives £40k
    def _mk_isa94(y: int, isa=None, tfsi=None):
        p = {
            "person_id": [1],
            "person_benunit_id": [1],
            "person_household_id": [1],
            "age": [35],
            "months_since_last_birthday": [2],
            "attends_private_school": [False],
            "employment_income": [40_000.0],
            "savings_interest_income": [0.0],
        }
        if isa is not None:
            p["individual_savings_account_interest_income"] = [isa]
        if tfsi is not None:
            p["tax_free_savings_income"] = [tfsi]
        return UKSingleYearDataset(
            fiscal_year=y,
            person=pd.DataFrame(p),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "oa_code": ["E00000001"],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                    "council_tax": [0.0],
                    "rent": [0.0],
                    "household_weight": [1.0],
                }
            ),
            isa_income_contract=ADDITIVE_CONTRACT,
        )

    sim94_1 = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _mk_isa94(2024, isa=10_000.0),
                _mk_isa94(2025, tfsi=0.0),
                _mk_isa94(2026, isa=0.0),
                _mk_isa94(2027),
            ]
        )
    )
    f24 = filter_dataset(sim94_1, 1, year=2024)
    f25 = filter_dataset(sim94_1, 1, year=2025)
    f27 = filter_dataset(sim94_1, 1, year=2027)
    mi_rep = float(
        Simulation(dataset=UKMultiYearDataset(datasets=[f24, f25, f27])).calculate(
            "household_market_income", 2027
        )[0]
    )
    assert mi_rep == pytest.approx(40_000.0, abs=1e-2)

    # R94 #2: 3 people with 2026 links ["001", "001", "01"] and 2027 links ["001", "1", "01"]
    ds94_2_26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3],
                "person_benunit_id": [1, 1, 2],
                "person_household_id": pd.Series(["001", "001", "01"], dtype=object),
                "age": [35, 34, 40],
                "months_since_last_birthday": [2, 2, 2],
                "attends_private_school": [False, False, False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["001", "01"], dtype=object),
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 1.0],
            }
        ),
    )
    ds94_2_27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3],
                "person_benunit_id": [1, 1, 2],
                "person_household_id": pd.Series(["001", "1", "01"], dtype=object),
                "age": [36, 35, 41],
                "months_since_last_birthday": [2, 2, 2],
                "attends_private_school": [False, False, False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["001", "01"], dtype=object),
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [1.0, 1.0],
            }
        ),
    )
    sim94_2 = Simulation(dataset=UKMultiYearDataset(datasets=[ds94_2_26, ds94_2_27]))
    filt94_2 = filter_dataset(sim94_2, "001", year=2027)
    assert len(filt94_2.person) == 2
    sim94_2.subsample(n=2, time_period=2026)
    assert len(sim94_2.dataset[2027].person) == sim94_2.person.count

    # R94 #3: benunit IDs ["1", "01"] -> ["001", "01"] with empty "01" and resident linked to "1"
    ds94_3_26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": pd.Series(["1"], dtype=object),
                "person_household_id": [1],
                "age": [35],
                "months_since_last_birthday": [2],
                "attends_private_school": [False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": pd.Series(["1", "01"], dtype=object)}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "oa_code": ["E00000001"],
                "council_tax": [0.0],
                "rent": [0.0],
                "household_weight": [1.0],
            }
        ),
    )
    ds94_3_27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": pd.Series(["1"], dtype=object),
                "person_household_id": [1],
                "age": [36],
                "months_since_last_birthday": [2],
                "attends_private_school": [False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": pd.Series(["001", "01"], dtype=object)}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "oa_code": ["E00000001"],
                "council_tax": [0.0],
                "rent": [0.0],
                "household_weight": [1.0],
            }
        ),
    )
    sim94_3 = Simulation(dataset=UKMultiYearDataset(datasets=[ds94_3_26, ds94_3_27]))
    filt94_3 = filter_dataset(sim94_3, 1, year=2027)
    assert len(filt94_3.benunit) == 1
    assert Simulation(dataset=UKMultiYearDataset(datasets=[filt94_3])).person.count == 1
    sim94_3.subsample(n=1, time_period=2026)
    assert len(sim94_3.dataset[2027].benunit) == 1

    # R94 #4: household IDs ["1", "01"] -> ["1", b"1"] with weights [0, 1] does not collapse on subsample
    ds94_4_26 = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": pd.Series(["1", "01"], dtype=object),
                "age": [35, 40],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["1", "01"], dtype=object),
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [0.0, 1.0],
            }
        ),
    )
    ds94_4_27 = UKSingleYearDataset(
        fiscal_year=2027,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": pd.Series(["1", b"1"], dtype=object),
                "age": [36, 41],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": pd.Series(["1", b"1"], dtype=object),
                "oa_code": ["E00000001", "E00000001"],
                "council_tax": [0.0, 0.0],
                "rent": [0.0, 0.0],
                "household_weight": [0.0, 1.0],
            }
        ),
    )
    sim94_4 = Simulation(dataset=UKMultiYearDataset(datasets=[ds94_4_26, ds94_4_27]))
    sim94_4.subsample(n=1, time_period=2026)
    assert len(sim94_4.dataset[2027].household) == 1
    assert sim94_4.dataset[2027].household["household_id"].iloc[0] == b"1"
