"""Healthy Start uses a supplied amount before it works one out.

The survey records Healthy Start receipt in healthy_start_vouchers, which the
model now works out where nobody supplies it. The tests check:

1. An amount supplied for one year carries forward to later years, as it did
   when the variable was only an input, and is not added to the modelled one.
2. A simulation built from data keeps the reported amounts, and pays no other
   family.
3. A dataset without the reported amounts pays nothing unless it supplies
   would_claim_healthy_start.

All datasets here are synthetic: a parent of 30 and a child of one on
Universal Credit in London.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.system import system

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
YEAR = 2025
# A child of one all year at the 2025-26 rate: 52 x 4.25.
MODELLED = 221.0


def dataset(person_inputs=None, benunit_inputs=None):
    return UKMultiYearDataset(
        datasets=[
            UKSingleYearDataset(
                person=pd.DataFrame(
                    {
                        "person_id": [1, 2],
                        "person_benunit_id": [1, 1],
                        "person_household_id": [1, 1],
                        "age": [30, 1],
                        # Born on 6 April, so the child is one all year.
                        "months_since_last_birthday": [6.0, 6.0],
                        "employment_income": [0.0, 0.0],
                        **(person_inputs or {}),
                    }
                ),
                benunit=pd.DataFrame(
                    {
                        "benunit_id": [1],
                        "universal_credit": [5_000.0],
                        **(benunit_inputs or {}),
                    }
                ),
                household=pd.DataFrame(
                    {
                        "household_id": [1],
                        "household_weight": [1.0],
                        "region": ["LONDON"],
                        "tenure_type": ["OWNED_OUTRIGHT"],
                        "rent": [0.0],
                        "council_tax": [0.0],
                    }
                ),
                fiscal_year=YEAR,
            )
        ]
    )


def situation(child_inputs=None):
    return {
        "people": {
            "parent": {"age": {YEAR: 30, YEAR + 1: 31}},
            "child": {"age": {YEAR: 1, YEAR + 1: 2}, **(child_inputs or {})},
        },
        "benunits": {
            "benunit": {
                "members": ["parent", "child"],
                "universal_credit": {YEAR: 5_000, YEAR + 1: 5_000},
            }
        },
        "households": {
            "household": {
                "members": ["parent", "child"],
                "region": {YEAR: "LONDON", YEAR + 1: "LONDON"},
            }
        },
    }


def paid(simulation, year=YEAR):
    # Income and spending count this variable.
    return np.asarray(simulation.calculate("healthy_start_vouchers_in_income", year))


def test_the_model_works_out_an_amount_nobody_supplies():
    simulation = Simulation(situation=situation())
    np.testing.assert_allclose(paid(simulation), [0, MODELLED], atol=0.01)
    # 52 x 4.65.
    np.testing.assert_allclose(paid(simulation, YEAR + 1), [0, 241.80], atol=0.01)


@pytest.mark.parametrize("supplied", [0.0, 100.0])
def test_a_supplied_amount_carries_forward(supplied):
    simulation = Simulation(
        situation=situation({"healthy_start_vouchers": {YEAR: supplied}})
    )
    for year in (YEAR, YEAR + 1):
        np.testing.assert_allclose(paid(simulation, year), [0, supplied], atol=0.01)


@pytest.mark.parametrize("reported", [0.0, 100.0])
def test_a_dataset_keeps_its_reported_amounts(reported):
    simulation = Simulation(
        dataset=dataset(person_inputs={"healthy_start_vouchers": [0.0, reported]})
    )
    assert simulation.calculate("healthy_start_eligible_for_children", YEAR)[1]
    for year in (YEAR, YEAR + 1):
        np.testing.assert_allclose(paid(simulation, year), [0, reported], atol=0.01)


@pytest.mark.parametrize(
    "benunit_inputs, expected",
    [
        ({}, 0.0),
        ({"would_claim_healthy_start": [False]}, 0.0),
        ({"would_claim_healthy_start": [True]}, MODELLED),
    ],
    ids=["no-flag", "would-not-claim", "would-claim"],
)
def test_a_dataset_without_reported_amounts_pays_families_flagged_to_claim(
    benunit_inputs, expected
):
    simulation = Simulation(dataset=dataset(benunit_inputs=benunit_inputs))
    np.testing.assert_allclose(paid(simulation), [0, expected], atol=0.01)


def test_the_claim_flag_counts_only_in_years_that_have_it():
    flagged = dataset(benunit_inputs={"would_claim_healthy_start": [True]})
    np.testing.assert_allclose(
        paid(Simulation(dataset=flagged)), [0, MODELLED], atol=0.01
    )
    np.testing.assert_allclose(
        paid(Simulation(dataset=flagged), YEAR + 1), [0, 0], atol=0.01
    )
    # A projection copies the flag. The child stays one: 52 x 4.65.
    projected = extend_single_year_dataset(
        flagged[YEAR], system.parameters, end_year=YEAR + 1
    )
    np.testing.assert_allclose(
        paid(Simulation(dataset=projected), YEAR + 1), [0, 241.80], atol=0.01
    )
