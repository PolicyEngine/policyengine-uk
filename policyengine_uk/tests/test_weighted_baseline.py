"""A simulation built with a reform has a baseline of its own type (#3212).

``Microsimulation(reform=...).baseline`` was a plain ``Simulation``, so its
results carried no weights and their sum added up the sample. Without a reform
the baseline is a clone, which is weighted, so the same line meant two things.

All data here are made up: three people in two households.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

pytestmark = [
    pytest.mark.usefixtures("cloned_uk_tax_benefit_system"),
    pytest.mark.filterwarnings("ignore:Dataset-built Microsimulation"),
]

YEAR = 2025
LOWER_ALLOWANCE = {
    "gov.hmrc.income_tax.allowances.personal_allowance.amount": {str(YEAR): 10_000}
}


def dataset():
    """A couple who stand for 100 households, and one person for 2,000."""
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3],
                "person_benunit_id": [1, 1, 2],
                "person_household_id": [1, 1, 2],
                "age": [40, 38, 50],
                "employment_income": [30_000.0, 15_000.0, 20_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [100.0, 2_000.0],
                "region": ["LONDON", "WALES"],
                "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                "rent": [0.0, 0.0],
                "council_tax": [1_500.0, 1_200.0],
            }
        ),
        fiscal_year=YEAR,
    )


@pytest.mark.parametrize("reform", [None, LOWER_ALLOWANCE], ids=["no-reform", "reform"])
@pytest.mark.parametrize("simulation_class", [Simulation, Microsimulation])
def test_the_baseline_has_the_simulations_own_type(simulation_class, reform):
    simulation = simulation_class(dataset=dataset(), reform=reform)
    assert type(simulation.baseline) is simulation_class


def test_a_reformed_microsimulation_has_a_weighted_baseline():
    reformed = Microsimulation(dataset=dataset(), reform=LOWER_ALLOWANCE)
    current_law = Microsimulation(dataset=dataset())

    earnings = reformed.baseline.calculate("employment_income", YEAR)
    assert earnings.sum() == 100 * (30_000 + 15_000) + 2_000 * 20_000
    assert earnings.weights.tolist() == [100, 100, 2_000]

    for variable in ("income_tax", "universal_credit", "household_net_income"):
        baseline = reformed.baseline.calculate(variable, YEAR)
        expected = current_law.calculate(variable, YEAR)
        np.testing.assert_array_equal(np.array(baseline), np.array(expected))
        np.testing.assert_array_equal(baseline.weights, expected.weights)
        assert baseline.sum() == expected.sum()
    # The baseline keeps current law's allowance.
    assert (
        reformed.calculate("income_tax", YEAR).sum()
        > reformed.baseline.calculate("income_tax", YEAR).sum()
    )
