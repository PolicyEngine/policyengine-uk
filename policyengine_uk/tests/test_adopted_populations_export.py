"""A simulation that takes another's populations describes that data (#3102).

``Simulation.build_from_populations`` copies the donor's populations, inputs
included. The dataset, the names of the inputs and the savings projection rule
are the donor's too, so an export of the simulation reloads to what the donor
gives.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.savings_income_projection import (
    GDP_PER_HEAD,
    OBR_SAVINGS_INCOME_2022_2025,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

DATA_YEAR = 2023
REPORT = "state_pension_reported"


def pensioner(person_id, rule, **report):
    """A single man aged 70 with £1,000 of savings interest in 2023-24."""
    return Simulation(
        dataset=UKSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": [person_id],
                    "person_benunit_id": [person_id],
                    "person_household_id": [person_id],
                    "age": [70],
                    "gender": ["MALE"],
                    "months_since_last_birthday": [0],
                    "savings_interest_income": [1_000.0],
                    **{name: [amount] for name, amount in report.items()},
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [person_id]}),
            household=pd.DataFrame(
                {
                    "household_id": [person_id],
                    "household_weight": [1.0],
                    "region": ["LONDON"],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                    "rent": [0.0],
                    "council_tax": [0.0],
                }
            ),
            fiscal_year=DATA_YEAR,
            savings_income_projection=rule,
        )
    )


def value(simulation, variable, year):
    return float(np.asarray(simulation.calculate(variable, year))[0])


def test_an_export_after_adoption_reloads_to_the_donors_results():
    # The report of £5,967 is £114.75 a week. The full new State Pension rose
    # from £203.85 a week in 2023-24 to £221.20 in 2024-25 (SI 2023/316 and
    # SI 2024/242), so he gets £114.75 / £203.85 x £221.20 x 52 in 2024-25.
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    assert recipient.dataset is donor.dataset
    assert REPORT in recipient.input_variables

    exported = UKSingleYearDataset.from_simulation(recipient, DATA_YEAR)
    assert exported.savings_income_projection == OBR_SAVINGS_INCOME_2022_2025
    assert exported.person[REPORT].tolist() == [5_967]
    reloaded = Simulation(dataset=exported)
    for simulation in (donor, recipient, reloaded):
        assert value(simulation, "state_pension", 2023) == pytest.approx(5_967)
        assert value(simulation, "state_pension", 2024) == pytest.approx(
            5_967 / 203.85 * 221.20, abs=0.01
        )
        # The file stores £1,000 in single precision, so allow for rounding.
        assert value(simulation, "savings_interest_income", 2024) == pytest.approx(
            value(donor, "savings_interest_income", 2024)
        )

    later = UKSingleYearDataset.from_simulation(recipient, 2024)
    donors = UKSingleYearDataset.from_simulation(donor, 2024)
    assert later.person[REPORT].tolist() == donors.person[REPORT].tolist()
    assert later.person[REPORT].iloc[0] > 0


def test_a_data_simulation_that_takes_a_situation_exports_it():
    donor = Simulation(
        situation={
            "people": {"person": {"age": {2025: 40}, "hours_worked": {2025: 1_000}}},
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {"household": {"members": ["person"]}},
        }
    )
    recipient = pensioner(1, GDP_PER_HEAD, state_pension_reported=5_967.0)
    recipient.build_from_populations(donor.populations)
    assert not recipient.built_from_dataset
    assert REPORT not in recipient.input_variables
    frame = recipient.to_input_dataframe()
    assert frame["hours_worked__2025"].tolist() == [1_000]
    assert not any(column.startswith(REPORT) for column in frame)


def test_adoption_leaves_the_donors_records_alone():
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    dataset, names = donor.dataset, list(donor.input_variables)
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    recipient.set_input("hours_worked", DATA_YEAR, [100])
    assert donor.dataset is dataset
    assert donor.input_variables == names
    assert f"hours_worked__{DATA_YEAR}" not in donor.to_input_dataframe()
