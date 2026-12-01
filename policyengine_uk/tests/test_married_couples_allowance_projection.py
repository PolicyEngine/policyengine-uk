import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset


@pytest.mark.parametrize(
    "year,months,allowance",
    [
        (2020, [6, 0], [4_537.50, 0]),
        (2021, [0, 0], [0, 0]),
        (2033, [0, 0], [0, 0]),
    ],
)
def test_primary_married_couples_allowance_claim_applies_only_in_its_year(
    year, months, allowance
):
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 1],
                "person_household_id": [1, 1],
                "age": [92, 90],
                "employment_income": [20_000.0, 1_000.0],
                "married_couples_allowance_qualifying_months": [6, 0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1], "is_married": [True]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["LONDON"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "council_tax": [0.0],
                "rent": [0.0],
            }
        ),
        fiscal_year=2020,
    )
    sim = Simulation(dataset=dataset)
    computed_months = sim.calculate("married_couples_allowance_qualifying_months", year)
    computed_allowance = sim.calculate("married_couples_allowance", year)
    assert (computed_months.tolist(), computed_allowance.tolist()) == (
        months,
        allowance,
    )
