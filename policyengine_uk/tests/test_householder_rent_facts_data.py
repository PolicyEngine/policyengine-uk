"""Supplied relationship/agreement facts survive public synthetic data paths."""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.filter_dataset import filter_dataset

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
YEAR = 2026
RELATIONSHIPS = ["UNKNOWN", "CLOSE_RELATIVE", "NOT_CLOSE_RELATIVE", "UNKNOWN"]
AGREEMENTS = ["UNKNOWN", "COMMERCIAL", "NON_COMMERCIAL", "UNKNOWN"]


def synthetic_dataset(year=YEAR):
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [101, 102, 103, 201],
                "person_benunit_id": [11, 12, 13, 21],
                "person_household_id": [1, 1, 1, 2],
                "age": [60, 30, 30, 40],
                "is_household_head": [True, False, False, True],
                "is_claimant_or_partner": [True, True, True, True],
                "householder_relationship": RELATIONSHIPS,
                "householder_rent_agreement_type": AGREEMENTS,
                "rent_paid_as_lodger": [0, 5200, 5200, 0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [11, 12, 13, 21]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "tenure_type": ["RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"],
                "region": ["SCOTLAND", "SCOTLAND"],
                "rent": [10400, 0],
            }
        ),
        fiscal_year=year,
    )


def assert_facts(simulation, count=4):
    for variable, expected in (
        ("householder_relationship", RELATIONSHIPS),
        ("householder_rent_agreement_type", AGREEMENTS),
    ):
        assert simulation.calculate(variable, YEAR).tolist() == expected[:count]
    # Actual policy behavior follows the supplied columns, not a dummy passthrough.
    assert (
        simulation.calculate("housing_benefit_eligible_rent", YEAR).tolist()
        == [10400, 0, 0, 0][:count]
    )
    assert (
        simulation.calculate("uc_individual_non_dep_deduction_eligible", YEAR).tolist()
        == [False, False, True, False][:count]
    )


def test_person_columns_survive_dataset_copy_export_and_input_frame():
    data = synthetic_dataset()
    assert data.load()["householder_relationship"].tolist() == RELATIONSHIPS
    simulation = Simulation(dataset=UKMultiYearDataset(datasets=[data.copy()]))
    assert_facts(simulation)
    assert_facts(simulation.clone())
    assert_facts(simulation.get_branch("copied"))
    exported = UKSingleYearDataset.from_simulation(simulation, fiscal_year=YEAR)
    assert_facts(Simulation(dataset=UKMultiYearDataset(datasets=[exported])))
    assert_facts(Simulation(dataset=simulation.to_input_dataframe()))


def test_single_and_multi_year_h5_keep_enum_facts(tmp_path):
    single_path = tmp_path / "single.h5"
    synthetic_dataset().save(str(single_path))
    single = UKSingleYearDataset(file_path=str(single_path))
    assert_facts(Simulation(dataset=UKMultiYearDataset(datasets=[single])))
    multi_path = tmp_path / "multi.h5"
    later = synthetic_dataset(YEAR + 1)
    later.person.loc[1, "householder_relationship"] = "NOT_CLOSE_RELATIVE"
    UKMultiYearDataset(datasets=[single, later]).save(str(multi_path))
    reloaded = Simulation(dataset=UKMultiYearDataset(file_path=str(multi_path)))
    assert_facts(reloaded)
    assert reloaded.calculate("householder_relationship", YEAR + 1).tolist() == [
        "UNKNOWN",
        "NOT_CLOSE_RELATIVE",
        "NOT_CLOSE_RELATIVE",
        "UNKNOWN",
    ]


def test_parent_survives_h5_as_a_specific_close_relative(tmp_path):
    data = synthetic_dataset()
    # The 30-year-old commercial lodger pays their resident parent.
    data.person.loc[1, "householder_relationship"] = "PARENT"
    path = tmp_path / "parent.h5"
    data.save(str(path))
    loaded = UKSingleYearDataset(file_path=str(path))
    simulation = Simulation(dataset=UKMultiYearDataset(datasets=[loaded]))
    assert (
        simulation.calculate("householder_relationship", YEAR).tolist()[1] == "PARENT"
    )
    assert simulation.calculate("housing_benefit_eligible_rent", YEAR)[1] == 0
    assert simulation.calculate("uc_eligible_rent", YEAR)[1] == 0


def test_filter_retains_facts_and_unknown_values():
    simulation = Simulation(dataset=UKMultiYearDataset(datasets=[synthetic_dataset()]))
    # Avoid population-imputed birthday/school calculations in this schema test.
    simulation.dataset[YEAR].person = simulation.dataset[YEAR].person.assign(
        months_since_last_birthday=np.zeros(4),
        attends_private_school=np.zeros(4, dtype=bool),
    )
    extracted = filter_dataset(simulation, household_id=1, year=YEAR)
    assert_facts(Simulation(dataset=UKMultiYearDataset(datasets=[extracted])), count=3)
