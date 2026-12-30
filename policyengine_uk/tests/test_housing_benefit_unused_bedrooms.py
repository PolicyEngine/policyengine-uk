"""The Housing Benefit bedroom assessment belongs to the supplied year."""

import pandas as pd
import pytest

from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset

COUNT = "housing_benefit_unused_bedrooms"
EXEMPTION = "has_other_housing_benefit_shared_rate_exemption"


@pytest.mark.parametrize("entry", [None, 0, 1])
def test_foster_carer_moves_to_two_bedrooms(entry):
    def both(value):
        return {2020: value, 2021: value}

    counts = {2020: 0}
    if entry is not None:
        counts[2021] = entry
    members = ["carer", "child"]
    simulation = Simulation(
        situation={
            "people": {
                "carer": {
                    "age": {2020: 40, 2021: 41},
                    "is_household_head": both(True),
                    "is_claimant_or_partner": both(True),
                },
                "child": {
                    "age": {2020: 5, 2021: 6},
                    "is_looked_after_by_local_authority": both(True),
                    "is_claimant_or_partner": both(False),
                },
            },
            "benunits": {
                "family": {
                    "members": members,
                    "housing_benefit_shares_accommodation": both(False),
                }
            },
            "households": {
                "home": {
                    "members": members,
                    "region": both("SOUTH_EAST"),
                    "brma": both("MAIDSTONE"),
                    "tenure_type": both("RENT_PRIVATELY"),
                    "rent": both(12000),
                    "num_bedrooms": {2020: 1, 2021: 2},
                    COUNT: counts,
                }
            },
        }
    )
    # Maidstone retained its weekly B and C rates in 2021–22.
    for year, spare in [(2020, False), (2021, entry != 0)]:
        rate = simulation.calculate("housing_benefit_LHA_rate", year)[0]
        assert rate == pytest.approx(52 * (187.56 if spare else 149.59), abs=0.01)
        assert simulation.calculate("housing_benefit_LHA_additional_bedrooms", year)[
            0
        ] == int(spare)
        assert simulation.calculate(COUNT, year)[0] == counts.get(year, -1)


def test_projection_drops_the_previous_bedroom_assessment():
    source = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [40],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["SOUTH_EAST"],
                "tenure_type": ["RENT_PRIVATELY"],
                "rent": [12000.0],
                "council_tax": [0.0],
                COUNT: [0],
            }
        ),
        fiscal_year=2020,
    )
    projected = extend_single_year_dataset(source, parameters, end_year=2021)
    assert COUNT not in projected[2021].household
    simulation = Simulation(dataset=projected)
    assert simulation.calculate(COUNT, 2020)[0] == 0
    assert simulation.calculate(COUNT, 2021)[0] == -1


@pytest.mark.parametrize("later", [None, False])
def test_care_leavers_exemption_ends_with_its_year(later):
    def both(value):
        return {2024: value, 2025: value}

    exemption = {2024: True}
    if later is not None:
        exemption[2025] = later
    simulation = Simulation(
        situation={
            "people": {
                "care_leaver": {
                    "age": {2024: 24, 2025: 25},
                    "is_household_head": both(True),
                    "housing_benefit_reported": both(1),
                }
            },
            "benunits": {
                "family": {
                    "members": ["care_leaver"],
                    "claims_universal_credit": both(False),
                    "housing_benefit_shares_accommodation": both(False),
                    EXEMPTION: exemption,
                }
            },
            "households": {
                "home": {
                    "members": ["care_leaver"],
                    "region": both("SOUTH_EAST"),
                    "brma": both("MAIDSTONE"),
                    "tenure_type": both("RENT_PRIVATELY"),
                    "rent": both(21000),
                }
            },
        }
    )
    # The exception for care leavers ends at 25. Maidstone kept its weekly B
    # and A rates, £172.60 and £102.37, in 2025–26.
    assert simulation.calculate("housing_benefit", 2024)[0] == pytest.approx(
        8975.20, abs=0.01
    )
    assert simulation.calculate("housing_benefit", 2025)[0] == pytest.approx(
        5323.24, abs=0.01
    )
    assert not simulation.calculate(EXEMPTION, 2025)[0]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("income", [6915.99, 6916, 6916.01])
def test_placement_beside_carer_with_unknown_count(income, reverse):
    # HB regs 2 and 13D. A placed child does not supply a spare bedroom.
    # A valid non-dependant deduction cannot supply one either.
    members = ["child", "parent"] if reverse else ["parent", "child"]
    people = {
        "parent": {"age": {2024: 40}, "is_household_head": {2024: True}},
        "child": {"age": {2024: 5}, "is_looked_after_by_local_authority": {2024: True}},
    }
    if reverse:
        people = dict(reversed(people.items()))
    people["other"] = {
        "age": {2024: 40},
        "is_household_head": {2024: True},
        "is_housing_benefit_approved_foster_parent_without_placement": {2024: True},
    }
    units = {}
    homes = {}
    for name, family, count in [("placed", members, 0), ("unknown", ["other"], -1)]:
        units[name] = {
            "members": family,
            "housing_benefit_applicable_amount": {2024: 6916},
            "housing_benefit_applicable_income": {2024: income},
            "housing_benefit_non_dep_deductions": {2024: 824.20},
        }
        homes[name] = {"members": family, COUNT: {2024: count}}
    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))
    assert sim.calculate(
        "is_housing_benefit_qualifying_parent_or_carer", 2024
    ).tolist() == [False, True]
