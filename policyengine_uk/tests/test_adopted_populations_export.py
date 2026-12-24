"""A simulation that takes another's populations describes that data (#3102).

``Simulation.build_from_populations`` copies the donor's populations, inputs
included. It also copies the dataset and what the donor records about it, so an
export for one year holds the donor's inputs for that year. A change to either
dataset does not reach the other. Populations whose dataset holds other
households, or whose inputs the simulation would not read, are refused. After any
error the simulation is as it was.
"""

import copy
import threading

import numpy as np
import pandas as pd
import pytest
from policyengine_core.periods import YEAR
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

import policyengine_uk.simulation as uk_simulation
from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.data import UKSingleYearDataset, filter_dataset
from policyengine_uk.data.capital_gains_projection import (
    CapitalGainsProjection,
    UnusedCapitalGainsProjectionWarning,
)
from policyengine_uk.data.savings_income_projection import (
    GDP_PER_HEAD,
    OBR_SAVINGS_INCOME_2022_2025,
)
from policyengine_uk.entities import Person
from policyengine_uk.utils.household_subset import household_subset

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

DATA_YEAR = 2023
REPORT = "state_pension_reported"
GAINS = "capital_gains_badr"


def pensioner(person_id, rule, reform=None, **report):
    """A single man aged 70 with £1,000 of savings interest in 2023-24, or one
    for each identifier in a list."""
    ids = np.atleast_1d(person_id)
    return Simulation(
        dataset=UKSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": 70,
                    "gender": "MALE",
                    "months_since_last_birthday": 0,
                    "savings_interest_income": 1_000.0,
                    **report,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": 1.0,
                    "region": "LONDON",
                    "tenure_type": "OWNED_OUTRIGHT",
                    "rent": 0.0,
                    "council_tax": 0.0,
                }
            ),
            fiscal_year=DATA_YEAR,
            savings_income_projection=rule,
        ),
        reform=reform,
    )


def value(simulation, variable, year):
    return float(np.asarray(simulation.calculate(variable, year))[0])


def tables(dataset):
    """A full copy of each table of a multi-year dataset."""
    return [table.copy() for year in dataset.years for table in dataset[year].tables]


def metadata(dataset):
    """A copy of what a multi-year dataset records beside its tables."""
    declared = {
        year: (
            single.energy_price_basis,
            single.isa_income_contract,
            single.savings_income_projection,
        )
        for year, single in dataset.datasets.items()
    }
    return copy.deepcopy((declared, dataset._cgt_extension_provenance))


def gains_records(simulation):
    application = simulation.capital_gains_projection_metadata["application"]
    return application["by_variable"][GAINS]


def test_an_export_after_adoption_reloads_to_the_donors_results():
    # The report of £5,967 is £114.75 a week. The full new State Pension rose
    # from £203.85 a week in 2023-24 to £221.20 in 2024-25 (SI 2023/316 and
    # SI 2024/242), so he gets £114.75 / £203.85 x £221.20 x 52 in 2024-25.
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    assert metadata(recipient.dataset) == metadata(donor.dataset)
    for taken, given in zip(
        tables(recipient.dataset), tables(donor.dataset), strict=True
    ):
        pd.testing.assert_frame_equal(taken, given)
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
    # The situation gives the identifiers a frame needs to load. The frame loads
    # as data, so variables the model draws or imputes for data, such as benefit
    # take-up, can differ from the situation's. What was supplied does not, nor
    # does the tax on it: 20% of £30,000 less the £12,570 allowance.
    donor = Simulation(
        situation={
            "people": {
                "person": {
                    "person_id": {2025: 1},
                    "age": {2025: 40},
                    "hours_worked": {2025: 1_000},
                    "employment_income": {2025: 30_000},
                }
            },
            "benunits": {"benunit": {"members": ["person"], "benunit_id": {2025: 1}}},
            "households": {
                "household": {
                    "members": ["person"],
                    "household_id": {2025: 1},
                    "region": {2025: "LONDON"},
                }
            },
        }
    )
    recipient = pensioner(2, GDP_PER_HEAD, state_pension_reported=5_967.0)
    recipient.build_from_populations(donor.populations)
    assert not recipient.built_from_dataset
    assert REPORT not in recipient.input_variables
    frame = recipient.to_input_dataframe()
    assert not any(column.startswith(REPORT) for column in frame)
    for simulation in (donor, recipient, Simulation(dataset=frame)):
        assert value(simulation, "hours_worked", 2025) == 1_000
        assert value(simulation, "income_tax", 2025) == pytest.approx(3_486)


@pytest.mark.parametrize("edited", ["recipient", "donor"])
def test_a_change_to_one_dataset_does_not_reach_the_other(edited):
    donor = pensioner(
        1,
        OBR_SAVINGS_INCOME_2022_2025,
        state_pension_reported=5_967.0,
        capital_gains_badr=100.0,
        attends_private_school=False,
    )
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    if edited == "recipient":
        changed, other = recipient.dataset, donor
    else:
        changed, other = donor.dataset, recipient
    tables_before, metadata_before = tables(other.dataset), metadata(other.dataset)

    for single in changed.datasets.values():
        # Write into the memory of a column, then into the stored person table,
        # and replace the household table.
        single.tables[0]["savings_interest_income"].array[0] = 1_234.0
        single.tables[0]["age"].array[0] = 99
        single.tables[0].loc[:, REPORT] = 999.0
        single.household = single.household.assign(household_weight=7.0)
        single.isa_income_contract["projection"] = "changed"
        single.savings_income_projection = GDP_PER_HEAD
        single.energy_price_basis = {
            "period_type": "fiscal_year",
            "period_value": DATA_YEAR,
        }
    changed._cgt_extension_provenance[GAINS]["2024"]["source_period"] = "changed"
    del changed.datasets[2025]
    assert changed[DATA_YEAR].person[REPORT].tolist() == [999]

    assert metadata(other.dataset) == metadata_before
    for now, before in zip(tables(other.dataset), tables_before, strict=True):
        pd.testing.assert_frame_equal(now, before)
    extract = filter_dataset(other, household_id=1, year=DATA_YEAR)
    assert extract.person[REPORT].tolist() == [5_967]
    assert value(other, "state_pension", DATA_YEAR) == pytest.approx(5_967)


def test_a_household_subset_is_refused_before_anything_changes():
    donor = pensioner(
        [1, 2, 3], OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0
    )
    recipient = pensioner(4, GDP_PER_HEAD, state_pension_reported=5_200.0)
    populations, dataset = recipient.populations, recipient.dataset
    with household_subset(donor, "first", np.array([True, False, False])) as subset:
        assert subset.person.tolist() == [0]
        with pytest.raises(ValueError, match="household subset"):
            recipient.build_from_populations(subset.simulation.populations)
    assert recipient.populations is populations
    assert recipient.dataset is dataset
    assert recipient._savings_income_projection == GDP_PER_HEAD
    assert value(recipient, "state_pension", DATA_YEAR) == pytest.approx(5_200)

    # The whole simulation's populations describe its whole dataset.
    recipient.build_from_populations(donor.populations)
    taken = recipient.dataset[DATA_YEAR].household["household_id"]
    assert taken.tolist() == [1, 2, 3]


def test_inputs_set_on_a_named_branch_are_read_or_refused():
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    unchanged, higher = donor.get_branch("unchanged"), donor.get_branch("higher")
    higher.set_input(REPORT, DATA_YEAR, [8_000])
    recipient = pensioner(2, GDP_PER_HEAD, state_pension_reported=5_200.0)
    populations, dataset = recipient.populations, recipient.dataset
    with pytest.raises(ValueError, match="'higher'"):
        recipient.build_from_populations(higher.populations)
    assert recipient.populations is populations
    assert recipient.dataset is dataset
    assert value(recipient, "state_pension", DATA_YEAR) == pytest.approx(5_200)

    # A branch with no inputs of its own reads those of its parent.
    recipient.build_from_populations(unchanged.populations)
    assert value(recipient, "state_pension", DATA_YEAR) == pytest.approx(5_967)

    # A branch of the same name reads what was set on the donor's.
    same_name = pensioner(3, GDP_PER_HEAD).get_branch("higher")
    same_name.build_from_populations(higher.populations)
    assert value(same_name, "state_pension", DATA_YEAR) == pytest.approx(8_000)
    exported = UKSingleYearDataset.from_simulation(same_name, DATA_YEAR)
    assert exported.person[REPORT].tolist() == [8_000]


def test_branches_made_in_another_order_are_taken_if_they_read_the_same_inputs():
    # The donor's branch y is made from x, and the recipient's x from y.
    x = pensioner(
        1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0
    ).get_branch("x")
    x.set_input(REPORT, DATA_YEAR, [8_000])
    y = x.get_branch("y")
    y.set_input("hours_worked", DATA_YEAR, [777])

    def reversed_branch():
        return pensioner(2, GDP_PER_HEAD).get_branch("y").get_branch("x")

    # Each branch holds another variable, so the order does not matter.
    recipient = reversed_branch()
    recipient.build_from_populations(y.populations)
    for simulation in (y, recipient):
        assert value(simulation, REPORT, DATA_YEAR) == 8_000
        assert value(simulation, "hours_worked", DATA_YEAR) == 777

    # Both branches hold this one for another year too: still no conflict.
    y.set_input(REPORT, 2024, [8_500])
    recipient = reversed_branch()
    recipient.build_from_populations(y.populations)
    for simulation in (y, recipient):
        assert value(simulation, REPORT, DATA_YEAR) == 8_000
        assert value(simulation, REPORT, 2024) == 8_500

    # For one year the donor reads £9,000 from y; the recipient would read x.
    y.set_input(REPORT, DATA_YEAR, [9_000])
    with pytest.raises(ValueError, match="'y'"):
        reversed_branch().build_from_populations(y.populations)


def test_an_error_while_copying_leaves_the_simulation_as_it_was():
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    # pandas copies a table's attributes with it, and a lock cannot be copied.
    donor.dataset[DATA_YEAR].tables[0].attrs["lock"] = threading.Lock()
    recipient = pensioner(2, GDP_PER_HEAD, state_pension_reported=5_200.0)
    before = recipient.__dict__.copy()
    keys = set(recipient._user_input_keys)
    with pytest.raises(TypeError, match="lock"):
        recipient.build_from_populations(donor.populations)
    after = recipient.__dict__
    assert after.keys() == before.keys()
    assert all(after[name] is before[name] for name in before)
    assert recipient._user_input_keys == keys
    assert value(recipient, "person_id", DATA_YEAR) == 2
    assert value(recipient, "state_pension", DATA_YEAR) == pytest.approx(5_200)
    assert value(donor, "state_pension", DATA_YEAR) == pytest.approx(5_967)


def test_a_simulation_whose_reform_adds_a_variable_takes_other_populations():
    class made_up_amount(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Made-up amount"

    class AddVariable(Reform):
        def apply(self):
            self.add_variable(made_up_amount)

    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    recipient = pensioner(2, GDP_PER_HEAD, reform=AddVariable)
    assert "made_up_amount" in recipient.tax_benefit_system.variables
    recipient.build_from_populations(donor.populations)
    assert recipient.input_variables == donor.input_variables
    assert value(recipient, "state_pension", DATA_YEAR) == pytest.approx(5_967)


def test_gains_the_donor_projected_stay_projected():
    donor = pensioner(1, GDP_PER_HEAD, capital_gains_badr=100.0)
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    for simulation in (donor, recipient, recipient.clone()):
        records = gains_records(simulation)
        assert records["2023"]["status"] == "supplied"
        assert records["2024"]["status"] == "projected"
        assert records["2024"]["method"] == "dataset_extension"
        assert records["2024"]["source_period"] == "2023"
    # An amount set later is supplied, and only where it is set.
    recipient.set_input(GAINS, 2024, [120])
    assert gains_records(recipient)["2024"]["status"] == "supplied"
    assert gains_records(donor)["2024"]["status"] == "projected"


def test_gains_projected_by_another_projection_still_warn(monkeypatch):
    # The donor projected its gains by GDP per head, so this simulation's own
    # projection does not apply to them, and it says so.
    # The clone the other tests build from takes no projection.
    monkeypatch.setattr(
        uk_simulation, "CountryTaxBenefitSystem", CountryTaxBenefitSystem
    )
    donor = pensioner(1, GDP_PER_HEAD, capital_gains_badr=100.0)
    recipient = Simulation(
        situation={"age": 45},
        capital_gains_projection=CapitalGainsProjection(
            name="made-up growth",
            base_year=2023,
            annual_growth={2024: 0.1, 2025: 0.1, 2026: 0.1, 2027: 0.1},
            source="Made-up growth rates for a test",
            vintage="2026-12-23",
            assumptions="The same growth for every kind of gain",
        ),
    )
    recipient.build_from_populations(donor.populations)
    with pytest.warns(UnusedCapitalGainsProjectionWarning, match="made-up growth"):
        recipient.calculate(GAINS, 2024)
    assert gains_records(recipient)["2024"]["status"] == "projected"


def test_adoption_leaves_the_donors_records_alone():
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    dataset, names = donor.dataset, list(donor.input_variables)
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    recipient.set_input("hours_worked", DATA_YEAR, [100])
    assert donor.dataset is dataset
    assert donor.input_variables == names
    assert f"hours_worked__{DATA_YEAR}" not in donor.to_input_dataframe()
