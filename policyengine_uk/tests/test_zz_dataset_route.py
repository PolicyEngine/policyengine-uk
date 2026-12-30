"""A dataset never reaches the function that completes a typed-in home."""

import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.utils import situation_builder


class Reached(Exception):
    pass


def stop(*args, **kwargs):
    raise Reached


def dataset():
    ids = [1, 2, 3]
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": [1, 1, 2],
                "person_household_id": [1, 1, 2],
                "age": [40, 8, 70],
                "employment_income": [20_000.0, 0.0, 0.0],
                "state_pension_reported": [0.0, 0.0, 9_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0, 1.0],
                "region": ["LONDON", "WALES"],
                "tenure_type": ["RENT_PRIVATELY", "OWNED_OUTRIGHT"],
                "council_tax": [1_500.0, 1_500.0],
                "rent": [9_000.0, 0.0],
            }
        ),
        fiscal_year=2025,
    )


@pytest.mark.parametrize(
    "reform", [None, {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.21}}]
)
def test_a_dataset_does_not_reach_it(monkeypatch, reform):
    monkeypatch.setattr(situation_builder, "with_everyone_in_a_group", stop)
    monkeypatch.setattr(situation_builder, "_members", stop)
    sim = Microsimulation(dataset=dataset(), reform=reform)
    for year in (2025, 2026, 2031):
        for name in ("household_net_income", "gov_balance", "universal_credit"):
            print(name, year, sim.calculate(name, year).sum())
    # The same patch stops a typed-in home, so it does what it should.
    with pytest.raises(Reached):
        Simulation(situation={"people": {"a": {"age": {2025: 40}}}})
