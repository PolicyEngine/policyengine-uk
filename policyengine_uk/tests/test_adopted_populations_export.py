"""A simulation that takes another's populations describes that data (#3102).

``Simulation.build_from_populations`` copies the donor's populations, inputs
included. It also copies the dataset and what the donor records about it, so an
export for one year holds the donor's inputs for that year. The two share no
array, so a change to either does not reach the other. Populations that the
simulation could not describe, or whose inputs it would not read, are refused.
After any error both simulations are as they were.
"""

import ast
import copy
import threading
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st
from policyengine_core.periods import YEAR
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as CoreSimulation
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
from policyengine_uk.utils.state_pension import (
    SPLIT_INPUTS,
    StatePensionSplitIgnoredWarning,
)
from policyengine_uk.utils.supplied_inputs import set_model_value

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


def arrays(simulation):
    """Every array a simulation holds, by name: its inputs and values, the
    model's values, its identifiers and memberships, and its dataset's columns
    and row labels."""
    found = dict(getattr(simulation, "_model_values", None) or {})
    for key, population in simulation.populations.items():
        for name, held in vars(population).items():
            if name == "ids" or name.startswith(("_members", "_ordered")):
                found[key, name] = held
        for name, holder in population._holders.items():
            for slot, array in holder._memory_storage._arrays.items():
                found[key, name, slot] = array
            for slot, array in getattr(holder, "_split_omissions", {}).items():
                found[key, name, "omissions", slot] = array
            for slot, array in getattr(holder, "_september_inputs", {}).items():
                found[key, name, "september", slot] = array
    dataset = simulation.dataset
    for year, single in getattr(dataset, "datasets", {0: dataset}).items():
        for key, table in zip(single.table_names, single.tables):
            found.update({(year, key, name): table[name] for name in table})
            # A range of row numbers is worked out when asked for, not held.
            if not isinstance(table.index, pd.RangeIndex):
                found[year, key, "rows"] = table.index.to_numpy()
    return {
        name: np.asarray(array) for name, array in found.items() if array is not None
    }


def owners(simulation):
    """The simulation that each population and each of its holders names."""
    return {
        id(owner)
        for population in simulation.populations.values()
        for owner in (
            population.simulation,
            *(holder.simulation for holder in population._holders.values()),
            *(holder.population.simulation for holder in population._holders.values()),
        )
    }


def gains_records(simulation):
    application = simulation.capital_gains_projection_metadata["application"]
    return application["by_variable"][GAINS]


def test_an_export_after_adoption_reloads_to_the_donors_results():
    # The report of £5,967 is £114.75 a week. The full new State Pension rose
    # from £203.85 a week in 2023-24 to £221.20 in 2024-25 (SI 2023/316 and
    # SI 2024/242), so he gets £114.75 / £203.85 x £221.20 x 52 in 2024-25.
    # His £1,000 of interest grows by the model’s OBR savings-income growth
    # rate for 2024 (33.66% per person), following the donor’s rule.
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
        growth = simulation.tax_benefit_system.parameters(
            "2024-04-30"
        ).gov.economic_assumptions.yoy_growth.obr.per_capita
        assert growth.savings_income != growth.gdp
        assert value(simulation, "savings_interest_income", 2024) == pytest.approx(
            1_000 * (1 + growth.savings_income), abs=0.01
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


def test_a_change_to_a_column_the_donor_reads_does_not_reach_the_other():
    # The loader keeps a single-precision column as the input itself, and the
    # identifier column as the population's identifiers.
    donor = pensioner(
        1,
        OBR_SAVINGS_INCOME_2022_2025,
        state_pension_reported=np.array([5_967], dtype=np.float32),
        hours_worked=np.array([520], dtype=np.float32),
    )
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    table = donor.dataset[DATA_YEAR].tables[0]
    table[REPORT].array[0] = 5_200
    table["hours_worked"].array[0] = 104
    # The ages are whole numbers in the table, so the donor holds an array of its
    # own for them. Compare what each stores: reading it could make a copy.
    age = ("person", "age", f"default:{DATA_YEAR}")
    assert not np.shares_memory(arrays(recipient)[age], arrays(donor)[age])
    assert value(donor, REPORT, DATA_YEAR) == 5_200
    # None of these has been read yet.
    assert value(recipient, "state_pension", DATA_YEAR) == pytest.approx(5_967)
    assert value(recipient, "weekly_hours", DATA_YEAR) == 10
    exported = UKSingleYearDataset.from_simulation(recipient, DATA_YEAR)
    assert exported.person[REPORT].tolist() == [5_967]
    reloaded = Simulation(dataset=exported)
    assert value(reloaded, "state_pension", DATA_YEAR) == pytest.approx(5_967)


def test_a_value_the_model_stored_is_not_exported_as_supplied():
    # Income of £1,000 is under the allowance. If the model's own £50,000 came
    # back as a supplied amount, net income and the tax on it would follow it.
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025)
    set_model_value(donor, "adjusted_net_income", DATA_YEAR, [50_000])
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    assert value(recipient, "adjusted_net_income", DATA_YEAR) == 50_000
    assert "adjusted_net_income" not in recipient.input_variables
    exported = UKSingleYearDataset.from_simulation(recipient, DATA_YEAR)
    assert "adjusted_net_income" not in exported.person
    for source in (exported, recipient.to_input_dataframe()):
        reloaded = Simulation(dataset=source)
        assert value(reloaded, "net_income", DATA_YEAR) == pytest.approx(1_000)
        assert value(reloaded, "income_tax", DATA_YEAR) == 0


def test_a_deleted_input_is_not_exported_with_a_later_model_value():
    # £30,000 of adjusted net income was entered. Once it is deleted, the
    # £50,000 that the model stores must not come back as a supplied amount,
    # with £7,286 of tax on it.
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, adjusted_net_income=30_000.0)
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    assert "adjusted_net_income" in recipient.input_variables
    recipient.delete_arrays("adjusted_net_income")
    set_model_value(recipient, "adjusted_net_income", DATA_YEAR, [50_000])
    exported = UKSingleYearDataset.from_simulation(recipient, DATA_YEAR)
    assert "adjusted_net_income" not in exported.person
    for source in (exported, recipient.to_input_dataframe()):
        reloaded = Simulation(dataset=source)
        assert value(reloaded, "net_income", DATA_YEAR) == pytest.approx(1_000)
        assert value(reloaded, "income_tax", DATA_YEAR) == 0


def test_deleting_the_last_input_after_storing_a_model_value():
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, adjusted_net_income=30_000.0)
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    name = "adjusted_net_income"
    for period in recipient.get_holder(name).get_known_periods():
        if period.start.year > DATA_YEAR:
            recipient.delete_arrays(name, period)
    set_model_value(recipient, name, 2024, [50_000])
    recipient.delete_arrays(name, DATA_YEAR)
    exported = UKSingleYearDataset.from_simulation(recipient, 2024)
    # His only income is interest below the personal allowance.
    for source in (recipient.to_input_dataframe(), exported):
        assert value(Simulation(dataset=source), "income_tax", 2024) == 0
    assert name not in exported.person


def test_an_input_deleted_for_one_year_is_still_exported_for_another():
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, adjusted_net_income=30_000.0)
    donor.set_input("adjusted_net_income", DATA_YEAR + 1, [31_000])
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    recipient.delete_arrays("adjusted_net_income", DATA_YEAR + 1)
    exported = UKSingleYearDataset.from_simulation(recipient, DATA_YEAR)
    assert exported.person["adjusted_net_income"].tolist() == [30_000]


def test_populations_that_their_simulation_has_replaced_are_refused():
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, **{REPORT: 5_967.0})
    saved = donor.populations
    other = pensioner(2, GDP_PER_HEAD)
    donor.build_from_populations(other.populations)
    recipient = pensioner(3, GDP_PER_HEAD)
    before = recipient.populations
    with pytest.raises(ValueError, match="since replaced"):
        recipient.build_from_populations(saved)
    assert recipient.populations is before
    assert recipient.dataset[DATA_YEAR].person.person_id.tolist() == [3]
    recipient.build_from_populations(donor.populations)
    assert recipient.dataset[DATA_YEAR].person.person_id.tolist() == [2]


def test_a_simulation_cannot_restore_its_own_replaced_populations():
    recipient = pensioner(2, GDP_PER_HEAD, state_pension_reported=5_200.0)
    saved = recipient.populations
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    recipient.build_from_populations(donor.populations)
    current = recipient.populations
    with pytest.raises(ValueError, match="since replaced"):
        recipient.build_from_populations(saved)
    assert recipient.populations is current
    assert recipient.dataset[DATA_YEAR].person.person_id.tolist() == [1]
    assert value(recipient, REPORT, DATA_YEAR) == 5_967


def test_a_branch_opened_before_reads_the_people_taken():
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, **{REPORT: 5_967.0})
    recipient = pensioner(2, GDP_PER_HEAD, **{REPORT: 5_200.0})
    assert value(recipient.get_branch("existing"), REPORT, DATA_YEAR) == 5_200
    recipient.build_from_populations(donor.populations)
    for reader in (recipient, recipient.get_branch("existing")):
        assert value(reader, REPORT, DATA_YEAR) == 5_967


@pytest.mark.parametrize("entered", [False, True])
def test_a_universal_credit_health_element_is_exported_only_if_entered(entered):
    # Building a simulation no longer stores the health element.
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025)
    if entered:
        donor.set_input("uc_LCWRA_element", DATA_YEAR, [1_200])
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    exported = UKSingleYearDataset.from_simulation(recipient, DATA_YEAR)
    assert ("uc_LCWRA_element" in exported.benunit) == entered
    if entered:
        assert exported.benunit["uc_LCWRA_element"].tolist() == [1_200]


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


def test_a_household_subset_does_not_take_other_populations():
    whole = pensioner([1, 2], GDP_PER_HEAD, state_pension_reported=5_200.0)
    donor = pensioner(3, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    with household_subset(whole, "first", np.array([True, False])) as subset:
        populations = subset.simulation.populations
        for branch in (subset.simulation, subset.simulation.get_branch("inner")):
            with pytest.raises(ValueError, match="household subset"):
                branch.build_from_populations(donor.populations)
        assert subset.simulation.populations is populations
        assert value(subset.simulation, "state_pension", DATA_YEAR) == pytest.approx(
            5_200
        )
    assert owners(donor) == {id(donor)}


def test_populations_of_a_core_simulation_are_refused():
    person = {"age": {2023: 40}, "employment_income": {2023: 30_000}}
    donor = CoreSimulation(
        tax_benefit_system=CountryTaxBenefitSystem(),
        situation={
            "people": {"person": person},
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {"household": {"members": ["person"]}},
        },
    )
    recipient = pensioner(2, GDP_PER_HEAD, state_pension_reported=5_200.0)
    before = recipient.__dict__.copy()
    with pytest.raises(ValueError, match="policyengine-core simulation"):
        recipient.build_from_populations(donor.populations)
    assert all(recipient.__dict__[name] is before[name] for name in before)
    assert owners(recipient) == {id(recipient)}
    assert owners(donor) == {id(donor)}
    assert value(recipient, "state_pension", DATA_YEAR) == pytest.approx(5_200)
    assert value(donor, "employment_income", DATA_YEAR) == 30_000


def test_populations_of_two_simulations_are_refused():
    donors = [pensioner(number, GDP_PER_HEAD) for number in (1, 2)]
    recipient = pensioner(3, GDP_PER_HEAD)
    mixed = {**donors[0].populations, "household": donors[1].populations["household"]}
    with pytest.raises(ValueError, match="more than one simulation"):
        recipient.build_from_populations(mixed)
    for simulation in (*donors, recipient):
        assert owners(simulation) == {id(simulation)}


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


def test_a_note_that_cannot_be_copied_is_shared():
    # A table's attrs are no data. A lock among them stopped the calculation.
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    notes = donor.dataset[DATA_YEAR].tables[0].attrs
    notes.update(lock=threading.Lock(), source=["survey"])
    recipient = pensioner(2, GDP_PER_HEAD, state_pension_reported=5_200.0)
    recipient.build_from_populations(donor.populations)
    assert value(recipient, "state_pension", DATA_YEAR) == pytest.approx(5_967)
    taken = recipient.dataset[DATA_YEAR].tables[0].attrs
    assert taken["lock"] is notes["lock"]
    assert taken["source"] == ["survey"] and taken["source"] is not notes["source"]


@pytest.mark.parametrize(
    "home",
    [
        {},
        {"rent": {2024: 0}},
        {"tenure_type": {2024: "OWNED_OUTRIGHT"}, "rent": {2024: 0}},
    ],
    ids=["region alone", "no tenure", "a bill left out"],
)
@pytest.mark.parametrize("entered", [True, False])
def test_a_household_without_a_council_tax_bill_reloads(home, entered):
    # 12 x (£393.45 + £416.19) = £9,715.68. Pay of £500 a month is below the
    # work allowance of £673.
    health = {"uc_LCWRA_element": {2024: 4_994.28}} if entered else {}
    donor = Simulation(
        situation={
            "people": {
                "claimant": {
                    "person_id": {2024: 1},
                    "person_benunit_id": {2024: 1},
                    "person_household_id": {2024: 1},
                    "age": {2024: 36},
                    "employment_income": {2024: 6_000},
                    "uc_limited_capability_for_WRA": {2024: True},
                }
            },
            "benunits": {
                "one": {
                    "members": ["claimant"],
                    "benunit_id": {2024: 1},
                    "would_claim_uc": {2024: True},
                    **health,
                }
            },
            "households": {
                "home": {
                    "members": ["claimant"],
                    "household_id": {2024: 1},
                    "region": {2024: "LONDON"},
                    **home,
                }
            },
        }
    )
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    for simulation in (donor, recipient):
        exported = UKSingleYearDataset.from_simulation(simulation, 2024)
        assert "council_tax" not in exported.household
        reloaded = Simulation(dataset=exported)
        for each in (simulation, reloaded):
            award = value(each, "universal_credit", 2024)
            assert award == pytest.approx(9_715.68, abs=0.01)


@pytest.mark.parametrize(
    "bills",
    [
        {},
        {"rent": 9_600},
        {"council_tax": 1_500},
        {"rent": 9_600, "council_tax": 1_500, "water_and_sewerage_charges": 500},
    ],
    ids=["no bills", "rent", "council tax", "three bills"],
)
@pytest.mark.parametrize("identified", [True, False])
def test_a_home_without_a_region_or_identifiers_reloads(identified, bills):
    # 20% of £30,000 less the £12,570 allowance is £3,486.
    def ids(*names):
        return {name: {2025: 1} for name in names} if identified else {}

    donor = Simulation(
        situation={
            "people": {
                "person": {
                    **ids("person_id", "person_benunit_id", "person_household_id"),
                    "age": {2025: 40},
                    "employment_income": {2025: 30_000},
                }
            },
            "benunits": {"one": {"members": ["person"], **ids("benunit_id")}},
            "households": {
                "home": {
                    "members": ["person"],
                    **ids("household_id"),
                    **{name: {2025: bill} for name, bill in bills.items()},
                }
            },
        }
    )
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    exported = UKSingleYearDataset.from_simulation(recipient, 2025)
    # The home isn't in the replaced pensioner's data, whose bills are zero.
    assert {"council_tax", "rent"} & set(exported.household) == (
        {"council_tax", "rent"} & set(bills)
    )
    reloaded = Simulation(dataset=exported)
    for simulation in (recipient, reloaded):
        assert value(simulation, "income_tax", 2025) == pytest.approx(3_486)
        for name, bill in bills.items():
            assert value(simulation, name, 2025) == pytest.approx(bill)


def test_a_loan_without_an_age_or_region_reloads():
    donor = Simulation(
        situation={
            "people": {
                "person": {
                    "employment_income": {2025: 30_000},
                    "student_loan_plan": {2025: "PLAN_1"},
                    "highest_education": {2025: "TERTIARY"},
                }
            }
        }
    )
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    reloaded = Simulation(dataset=UKSingleYearDataset.from_simulation(recipient, 2025))
    for simulation in (recipient, reloaded):
        assert simulation.calculate("student_loan_plan", 2025)[0] == "PLAN_1"
        # 9% of the £327.92 a month above Plan 1's threshold of £26,065 a year,
        # rounded down to £29.
        assert value(simulation, "student_loan_repayment", 2025) == 348
        assert value(simulation, "income_tax", 2025) == pytest.approx(3_486)


def test_deleting_a_region_the_export_adds_keeps_its_column():
    donor = Simulation(
        situation={"people": {"person": {"employment_income": {2025: 30_000}}}}
    )
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    recipient.set_input("region", 2025, np.array(["WALES"]))
    exported = UKSingleYearDataset.from_simulation(recipient, 2025)
    assert list(exported.household["region"]) == ["WALES"]
    recipient.delete_arrays("region")
    exported = UKSingleYearDataset.from_simulation(recipient, 2025)
    assert list(exported.household["region"]) == ["LONDON"]


def test_an_error_while_copying_leaves_the_simulation_as_it_was(monkeypatch):
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)

    def stop(dataset):
        raise TypeError("cannot pickle a lock")

    monkeypatch.setattr(uk_simulation, "_separate_copy", stop)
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
    assert owners(donor) == {id(donor)}


def test_a_simulation_whose_reform_adds_a_variable_takes_other_populations():
    class made_up_amount(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Made-up amount"

    class AddVariable(Reform):
        def apply(self):
            self.add_variable(made_up_amount)

    class StoreAmount(Reform):
        def apply(self):
            set_model_value(self.simulation, "adjusted_net_income", DATA_YEAR, [50_000])

    donor = pensioner(
        1,
        OBR_SAVINGS_INCOME_2022_2025,
        reform=StoreAmount,
        state_pension_reported=5_967.0,
    )
    recipient = pensioner(2, GDP_PER_HEAD, reform=AddVariable)
    assert "made_up_amount" in recipient.tax_benefit_system.variables
    recipient.build_from_populations(donor.populations)
    # The donor also lists the amount its reform stored, which nobody entered.
    assert set(donor.input_variables) - set(recipient.input_variables) == {
        "adjusted_net_income"
    }
    assert set(recipient.input_variables) < set(donor.input_variables)
    assert recipient._user_input_keys == donor._user_input_keys
    assert value(recipient, "state_pension", DATA_YEAR) == pytest.approx(5_967)


@pytest.mark.parametrize("name", SPLIT_INPUTS)
def test_a_simulation_whose_reform_removes_a_split_variable_takes_a_split(name):
    class RemoveVariable(Reform):
        def apply(self):
            del self.variables[name]

    split = {"state_pension_flat_share": 0.5, "state_pension_addon_weekly_base": 10.0}
    donor = pensioner(
        1,
        OBR_SAVINGS_INCOME_2022_2025,
        state_pension_reported=5_967.0,
        **{**split, "state_pension_split_type": "NEW"},
    )
    recipient = pensioner(2, GDP_PER_HEAD, reform=RemoveVariable)
    assert name not in recipient.tax_benefit_system.variables
    recipient.build_from_populations(donor.populations)
    assert value(recipient, "person_id", DATA_YEAR) == 1
    # It holds no input of the variable, as if built from the donor's data, so
    # it still takes later inputs.
    assert name not in {key[0] for key in recipient._user_input_keys}
    recipient.set_input("hours_worked", DATA_YEAR, [520])
    assert value(recipient, "weekly_hours", DATA_YEAR) == 10
    # Its own file leaves the split out; the donor's still holds it.
    assert name not in recipient.dataset[DATA_YEAR]._person_for_export()
    assert name in donor.dataset[DATA_YEAR]._person_for_export()


def test_a_split_that_does_not_fit_is_reported_for_the_people_taken():
    # Both reports are far below what their splits add up to.
    split = {
        "state_pension_flat_share": 0.9,
        "state_pension_addon_weekly_base": 99.0,
        "state_pension_split_type": "NEW",
    }
    donor = pensioner(1, GDP_PER_HEAD, state_pension_reported=5_967.0, **split)
    recipient = pensioner(2, GDP_PER_HEAD, state_pension_reported=5_200.0, **split)
    recipient.calculate("state_pension", 2024)
    assert recipient._state_pension_split_ignored_warned
    recipient.build_from_populations(donor.populations)
    with pytest.warns(StatePensionSplitIgnoredWarning, match="1 split that does"):
        recipient.calculate("state_pension", 2024)


def test_removed_gains_have_no_application_record():
    class RemoveGains(Reform):
        def apply(self):
            del self.variables[GAINS]

    donor = pensioner(1, GDP_PER_HEAD, capital_gains_badr=100.0)
    recipient = pensioner(2, GDP_PER_HEAD, reform=RemoveGains)
    recipient.build_from_populations(donor.populations)
    application = recipient.capital_gains_projection_metadata["application"]
    assert GAINS not in application["by_variable"]
    assert gains_records(donor)["2023"]["status"] == "supplied"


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


# What the property below reads. The first two years are the data's and one it
# projects.
RESULTS = (
    "age",
    "employment_income",
    "savings_interest_income",
    "hours_worked",
    "state_pension",
    "income_tax",
    "national_insurance",
    "universal_credit",
    "household_net_income",
)
RESULT_YEARS = (2023, 2026)
BASIC_RATE_25 = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2023": 0.25}}
PERSON = st.tuples(
    st.integers(16, 90),
    st.sampled_from([0, 12_570, 30_000, 60_000]),
    st.sampled_from([0, 1_000]),
    st.sampled_from([0, 5_200]),
)
SOURCE = st.tuples(st.booleans(), st.lists(PERSON, min_size=1, max_size=3))


def built(source, first_id, reform=None):
    """A simulation of single people, from data or from a situation."""
    from_data, people = source
    names = ("age", "employment_income", "savings_interest_income", REPORT)
    if from_data:
        columns = {
            name: np.array(amounts, dtype=np.float32)
            for name, amounts in zip(names, zip(*people))
        }
        ids = first_id + np.arange(len(people))
        return pensioner(ids, OBR_SAVINGS_INCOME_2022_2025, reform=reform, **columns)
    each = {
        f"p{first_id + number}": {
            name: {DATA_YEAR: amount} for name, amount in zip(names, person)
        }
        for number, person in enumerate(people)
    }
    return Simulation(
        situation={
            "people": each,
            "benunits": {f"b{name}": {"members": [name]} for name in each},
            "households": {
                f"h{name}": {"members": [name], "region": {DATA_YEAR: "LONDON"}}
                for name in each
            },
        },
        reform=reform,
    )


def results(simulation):
    return {
        (name, year): np.array(simulation.calculate(name, year), dtype=float)
        for name in RESULTS
        for year in RESULT_YEARS
    }


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[
        HealthCheck.too_slow,
        HealthCheck.function_scoped_fixture,
        HealthCheck.data_too_large,
    ],
)
@example(
    given_source=(True, [(40, 30_000, 1_000, 0), (70, 0, 1_000, 5_200)]),
    own_source=(False, [(30, 12_570, 0, 0)]),
    reformed=True,
    later=520,
    model=50_000,
)
@example(
    given_source=(False, [(70, 0, 0, 5_200)]),
    own_source=(True, [(40, 60_000, 0, 0), (20, 0, 0, 0)]),
    reformed=False,
    later=None,
    model=None,
)
@given(
    given_source=SOURCE,
    own_source=SOURCE,
    reformed=st.booleans(),
    later=st.sampled_from([None, 0, 520]),
    model=st.sampled_from([None, 0, 50_000]),
)
def test_the_simulation_answers_as_one_built_from_the_donors_facts(
    given_source, own_source, reformed, later, model
):
    """For the people drawn here, from data or a situation, with or without a
    reform to the donor, an input set later and a value stored by the model: the
    recipient gives what a new simulation with the donor's facts and its own
    policy gives, whatever happens to the donor afterwards."""

    def with_facts(reform=None):
        simulation = built(given_source, 1, reform)
        count = simulation.populations["person"].count
        if later is not None:
            simulation.set_input("hours_worked", DATA_YEAR, np.full(count, later))
        if model is not None:
            set_model_value(
                simulation, "adjusted_net_income", DATA_YEAR, np.full(count, model)
            )
        return simulation

    donor = with_facts(BASIC_RATE_25 if reformed else None)
    donors = results(donor)
    recipient = built(own_source, 11)
    recipient.calculate("household_net_income", DATA_YEAR)
    recipient.build_from_populations(donor.populations)

    assert owners(donor) == {id(donor)}
    assert owners(recipient) == {id(recipient)}
    held = arrays(donor)
    shared = [
        (name, other)
        for name, taken in arrays(recipient).items()
        for other, array in held.items()
        if array.size and np.may_share_memory(taken, array)
    ]
    assert shared == []
    for key, amounts in results(donor).items():
        np.testing.assert_array_equal(amounts, donors[key], err_msg=str(key))
    # Overwrite the donor's numbers before the recipient reads any.
    for array in held.values():
        if array.dtype.kind in "fiu" and array.flags.writeable:
            array[...] = 7
    expected = results(with_facts())
    for key, amounts in results(recipient).items():
        np.testing.assert_array_equal(amounts, expected[key], err_msg=str(key))


def couple(pay):
    """A married couple in London in 2026-27: one has the pay, £9,000 of
    savings interest and £1,570 of dividends, the other has nothing."""
    people = {
        "earner": {
            "age": {2026: 40},
            "employment_income": {2026: pay},
            "savings_interest_income": {2026: 9_000},
            "dividend_income": {2026: 1_570},
        },
        "spouse": {"age": {2026: 40}},
    }
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "couple": {"members": list(people), "is_married": {2026: True}}
            },
            "households": {
                "home": {"members": list(people), "region": {2026: "LONDON"}}
            },
        }
    )


@pytest.mark.parametrize(
    "own, taken, tax", [(40_200, 40_200.001, 7_440), (40_200.001, 40_200, 7_288)]
)
def test_an_entry_a_tenth_of_a_penny_over_a_limit_comes_with_its_people(
    own, taken, tax
):
    """Pay of £40,200.001 is held as £40,200, and a mark says that it is over
    the Marriage Allowance rate limit. The mark belongs to the people taken."""
    donor = couple(taken)
    simulation = couple(own)
    simulation.build_from_populations(donor.populations)
    for each in (donor, simulation):
        assert each.calculate("income_tax", 2026).sum() == pytest.approx(tax, abs=0.01)


def couples(number):
    """That couple in a dataset, as many times as asked."""
    homes = np.arange(1, number + 1)
    both = np.repeat(homes, 2)
    first = np.tile([True, False], number)
    return Simulation(
        dataset=UKSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": np.arange(1, 2 * number + 1),
                    "person_benunit_id": both,
                    "person_household_id": both,
                    "age": 40,
                    "gender": np.where(first, "MALE", "FEMALE"),
                    "employment_income": np.where(first, 40_200.001, 0.0),
                    "savings_interest_income": np.where(first, 9_000.0, 0.0),
                    "dividend_income": np.where(first, 1_570.0, 0.0),
                }
            ),
            benunit=pd.DataFrame({"benunit_id": homes, "is_married": True}),
            household=pd.DataFrame(
                {
                    "household_id": homes,
                    "household_weight": 1.0,
                    "region": "LONDON",
                    "tenure_type": "OWNED_OUTRIGHT",
                    "rent": 0.0,
                    "council_tax": 0.0,
                }
            ),
            fiscal_year=2025,
        )
    )


@pytest.mark.parametrize("own, taken", [(3, 12), (4, 8), (12, 3)])
def test_income_tax_of_a_population_of_another_size(own, taken):
    donor, simulation = couples(taken), couples(own)
    simulation.build_from_populations(donor.populations)
    np.testing.assert_array_equal(
        simulation.calculate("income_tax", 2025), donor.calculate("income_tax", 2025)
    )


# What a simulation keeps, by what taking another's populations does with it.
# Anything new must be named here: decide whether it describes the people and
# homes (copy it from the donor, or clear it) or the simulation itself.
COPIED = {
    # Entries follow the people. The simulation keeps its own rules.
    "_pending_leave_inputs",
    "dataset",
    "built_from_dataset",
    "start_instant",
    "has_axes",
    "input_variables",
    "_adopted_names",
    "_isa_income_contracts",
    "_savings_income_projection",
    "_entered_fractions",
    "_user_input_keys",
    "_model_values",
    "_cgt_input_provenance",
}
CLEARED = {
    "_cgt_calculation_provenance",
    "_cgt_default_cutoffs",
    "_cgt_defaulted_periods",
    "_fast_cache",
    "branches",
    "_state_pension_split_decisions",
    "_state_pension_split_ignored_warned",
    "_cgt_operation_inputs",
    "_cgt_warned_unused",
}
ITS_OWN = {
    # Its rules, and how they were built.
    "_definitions_before_modifier",
    "_installed_reforms",
    "_variables_before_modifier",
    "baseline",
    "branch_name",
    "changed_from_baseline",
    "disable_economic_assumptions",
    "tax_benefit_system",
    "_building_dated_reforms",
    "_construction_reform_state",
    "_scenario_before_data_load",
    # Settings, logs and the state of a calculation under way.
    "calculated_periods",
    "debug",
    "invalidated_caches",
    "macro_cache_read",
    "max_spiral_loops",
    "memory_config",
    "opt_out_cache",
    "trace",
    # A new one of the same kind: see test_a_trace_starts_again_for_the_people_taken.
    "tracer",
    "_cgt_calculation_depth",
    "_cgt_warning_enabled",
    "_data_storage_dir",
    "_defer_uc_health_warning",
    "_entry_lost_fractions",
    "_example_simulation",
    "_external_input_change_pending",
    "_store_history",
    "_uc_health_amount_warning_emitted",
    "_variable_dependencies",
}


def attributes_set_on_a_simulation():
    """The attribute names that the package's source gives a simulation."""
    package = Path(uk_simulation.__file__).parent
    names = set()
    for path in sorted(package.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        if "tests" in path.relative_to(package).parts or "imulation" not in source:
            continue
        tree = ast.parse(source)
        holders = {"simulation", "sim", "clone", "branch"}
        if path.name == "simulation.py" and path.parent == package:
            tree = next(
                node
                for node in tree.body
                if isinstance(node, ast.ClassDef) and node.name == "Simulation"
            )
            holders.add("self")
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
                if isinstance(node.value, ast.Name) and node.value.id in holders:
                    names.add(node.attr)
            elif isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
                if (
                    isinstance(node.value, ast.Attribute)
                    and node.value.attr == "__dict__"
                    and isinstance(node.slice, ast.Constant)
                ):
                    names.add(node.slice.value)
    return names


def test_everything_a_simulation_keeps_is_copied_cleared_or_its_own():
    assert not COPIED & CLEARED and not (COPIED | CLEARED) & ITS_OWN
    found = attributes_set_on_a_simulation()
    assert {"dataset", "_entered_fractions", "_fast_cache", "baseline"} <= found
    unnamed = found - COPIED - CLEARED - ITS_OWN
    assert not unnamed, (
        f"Does taking another simulation's populations copy or clear {sorted(unnamed)}, "
        "or is it the simulation's own? See _adopt_data_records."
    )


def same(left, right):
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(
            same(left[key], right[key]) for key in left
        )
    if isinstance(left, np.ndarray) or isinstance(right, np.ndarray):
        return np.array_equal(left, right)
    return left == right


def test_the_records_of_the_people_taken_are_the_donors():
    """The simulation has calculated for its own people first."""
    donor, simulation = couples(12), couples(3)
    simulation.calculate("household_net_income", 2025)
    simulation.build_from_populations(donor.populations)
    for name in (
        "built_from_dataset",
        "start_instant",
        "has_axes",
        "_isa_income_contracts",
        "_savings_income_projection",
        "_entered_fractions",
        "_user_input_keys",
        "_model_values",
    ):
        own, donors = (getattr(each, name, None) for each in (simulation, donor))
        assert same(own or None, donors or None), name
    assert donor._entered_fractions
    for name in CLEARED:
        assert not getattr(simulation, name, None), name


def test_a_trace_starts_again_for_the_people_taken():
    # Core's flat trace keeps the first result for each variable and year.
    donor, simulation = couples(12), couples(3)
    simulation.trace = True
    simulation.calculate("income_tax", 2025)
    kept = simulation.tracer
    simulation.build_from_populations(donor.populations)
    assert type(simulation.tracer) is type(kept) and simulation.tracer is not kept
    tax = simulation.calculate("income_tax", 2025)
    traced = [
        step["value"]
        for key, step in simulation.tracer.get_flat_trace().items()
        if key.startswith("income_tax<2025")
    ]
    assert traced
    for value_traced in traced:
        np.testing.assert_array_equal(value_traced, tax)


def test_a_trace_goes_on_where_a_formula_takes_other_people():
    donor = Simulation(situation={"age": 55})

    class employment_income(Variable):
        def formula_2025(person, period):
            person.simulation.build_from_populations(donor.populations)
            return person.filled_array(500)

    class TakesOthers(Reform):
        def apply(self):
            self.update_variable(employment_income)

    simulation = Simulation(situation={"age": 45}, reform=TakesOthers)
    simulation.trace = True
    kept = simulation.tracer
    assert simulation.calculate("employment_income", 2025).tolist() == [500]
    assert simulation.tracer is kept and not kept.stack


@pytest.mark.parametrize("entered", [True, False])
def test_pending_maternity_pay_follows_the_people(entered):
    from policyengine_core.periods import period

    from policyengine_uk.utils.statutory_parental_pay import retain_leave_inputs

    pay = "statutory_maternity_pay"

    def parent(identifier, payments):
        person = {"person_id": {2023: identifier}, "age": {2023: 32}}
        if payments:
            person[pay] = payments
        simulation = Simulation(situation={"people": {"parent": person}})
        if payments:
            # Pause at the point where conversion has retained both years.
            retain_leave_inputs(simulation, period(2023))
        return simulation

    donor = parent(1, {2023: 1_200, 2024: 800} if entered else None)
    recipient = parent(2, {2023: 300, 2024: 400})
    recipient.build_from_populations(donor.populations)

    def amounts(simulation):
        return [value(simulation, pay, year) for year in (2023, 2024)]

    expected = [1_200, 800] if entered else [0, 0]
    assert amounts(recipient) == pytest.approx(expected, abs=0.01)
    assert amounts(donor) == pytest.approx(expected, abs=0.01)
    recipient.set_input(pay, 2024, [600])
    assert amounts(donor) == pytest.approx(expected, abs=0.01)
    donor.set_input(pay, 2023, [500])
    assert amounts(recipient) == pytest.approx([expected[0], 600], abs=0.01)
