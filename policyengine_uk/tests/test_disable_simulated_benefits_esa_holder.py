"""Scotland's Winter Heating Payment beside an award that
disable_simulated_benefits holds.

The reform pays the dataset year's income-related ESA in later years, but keeps
no record of whose it was (#3568). So the payment accepts either member's
support component there, and doesn't look for a holder in later reports.
"""

import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.utils.scenario import Scenario

REFORM_ON = Scenario(
    applied_before_data_load=True,
    parameter_changes={"gov.contrib.policyengine.disable_simulated_benefits": True},
)


def couple(year, younger_reports, elder_reports):
    """The younger member alone has the support component. The elder is head."""
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 1],
                "person_household_id": [1, 1],
                "age": [42, 45],
                "is_household_head": [False, True],
                "is_benunit_head": [False, True],
                "esa_income_reported": [younger_reports, elder_reports],
                "esa_includes_support_component": [True, False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1], "would_claim_uc": [False]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "region": ["SCOTLAND"],
                "household_weight": [1.0],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "council_tax": [0.0],
                "rent": [0.0],
            }
        ),
        fiscal_year=year,
    )


@pytest.mark.parametrize("elder_reports", [4_000.0, 0.0])
@pytest.mark.parametrize("first, amount", [(2023, 58.75), (2024, 59.75)])
def test_a_held_award_keeps_the_payment_when_its_holder_stops_reporting(
    first, amount, elder_reports
):
    data = UKMultiYearDataset(
        datasets=[
            couple(first, 4_000.0, 0.0),
            couple(first + 1, 0.0, elder_reports),
        ]
    )
    simulation = Simulation(dataset=data, scenario=REFORM_ON)
    year = first + 1
    assert simulation.calculate("claimant_or_partner_esa_income", year)[0] == 4_000
    paid = simulation.calculate("winter_heating_payment", year)
    assert float(paid[0]) == pytest.approx(amount, abs=0.001)
