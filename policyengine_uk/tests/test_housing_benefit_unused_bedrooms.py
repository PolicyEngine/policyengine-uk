"""The Housing Benefit bedroom assessment belongs to the supplied year."""

import pandas as pd
import pytest

from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset

COUNT = "housing_benefit_unused_bedrooms"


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
