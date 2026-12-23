"""``Simulation(dataset=<DataFrame>)`` loads a frame with one row per person.

The frame has a column for each input and period, named ``variable__period``,
which is the format ``Simulation.to_input_dataframe()`` exports. A benefit
unit or household value sits on the row of each member.

Before, the loader set every column as one value per person. It raised
``ValueError`` when a benefit unit or household had more than one person, and
gave single-person groups each other's values when their rows were not in
order of their identifiers. It also found the identifier columns by substring,
so ``household_id`` matched ``person_household_id``.

Invariants, for every frame of people in benefit units in households, in any
row order, whichever identifier columns name the groups:

1. People and groups: the simulation holds the frame's people in row order.
   Its benefit units and households are the distinct identifiers the frame
   names, in ascending order, and each person is in the ones their row names.
   This holds for identifiers that 32-bit floats cannot tell apart, and for
   columns that mix integer and float identifiers: a frame either loads its
   people and groups exactly or is refused.
2. Values: every person variable has the value on that person's row, and
   every benefit unit and household variable has the value its members' rows
   hold. Projected back to people, each variable gives its column again.
3. Dataset: ``dataset`` holds a year for each whole-year period the frame
   gives values for (identifier columns add none), with the same people,
   groups and values, and exact identifiers.
4. Row order: reordering the rows changes no person's, benefit unit's or
   household's values.
5. Round trip: the frame a simulation exports loads back to the same people,
   groups and inputs, and exports the same frame again; so does that frame
   saved as CSV, which holds the exported 32-bit identifiers as 64-bit floats.
   This holds for frames that name the identifiers and give values for
   different years, and for simulations given inputs for other years once
   built, as the Universal Credit rebalancing gives each benefit unit's
   health element status for each rebalancing year. The export gives every
   identifier for each whole year a column names, which is where a
   simulation built from it holds them, and person_id and the benefit unit
   and household identifiers exactly.
6. Differential: a simulation built from a dataset and one built from the
   frame it exports give the same value for every variable of the model.
7. Exact names: a column is read only if the part of its name before ``__``
   is exactly a variable of the model.
8. The frame is not changed.
9. Previous loader (differential): for every frame the previous loader read
   correctly (each benefit unit and household of one person, rows in order of
   identifier), both give every input the same value in every period they
   set. This includes a variable given for months and for the year, whose
   columns are set in the frame's order, as the previous loader set them.

Intended exceptions, each a ``ValueError``: a column not named
``variable__period``; a repeated column; no ``person_id`` column; a repeated
person identifier; missing identifiers; identifiers that are not whole numbers;
identifier columns that differ between periods; ``<group>_id`` and
``person_<group>_id`` columns that name different groups for a person; an
identifier that does not fit in 64 bits; an identifier read from a float
that may stand for more than one whole number
(2**24 or more for 32-bit floats: 2**24 + 1 rounds to 2**24), unless the
group's own integer identifier is given beside it; and members of a group that
give different values for one of its variables.

"""

import datetime
import inspect
import io
import re
import warnings
from dataclasses import dataclass
from typing import Dict

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.input_dataframe import (
    FLOAT32_EXACT_LIMIT,
    IDENTIFIER_VARIABLES,
    dataset_from_input_dataframe,
    split_column,
    with_identifiers_in_each_year,
)
from policyengine_uk.scenarios import no_economic_assumptions
from policyengine_uk.scenarios.uc_reform import REBALANCING_YEARS

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2025
GROUPS = ("benunit", "household")
PERSONAL_ALLOWANCE = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
# Input variables of each entity and type. None has a formula, so the
# simulation returns each as it was given. Numbers are whole, so that the
# model's 32-bit floats hold them exactly.
VARIABLES = {
    "age": "person",
    "hours_worked": "person",
    "gender": "person",
    "is_disabled_for_benefits": "person",
    "benunit_reported_capital": "benunit",
    "would_claim_uc": "benunit",
    "council_tax": "household",
    "household_weight": "household",
    "region": "household",
}
GENDERS = ["MALE", "FEMALE"]
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTH_EAST"]
# Starting points for identifiers: small ones, ones that straddle the largest
# whole number 32-bit floats count to, and ones of the size UK datasets use,
# where 32-bit floats are exact only at multiples of 64.
FIRST_IDS = [1, FLOAT32_EXACT_LIMIT - 2, 900_000_001]


@pytest.fixture(scope="module")
def tax_benefit_system():
    return CountryTaxBenefitSystem()


@dataclass
class Population:
    """People in benefit units in households, one row per person."""

    person_ids: np.ndarray
    # Each person's benefit unit and household identifier.
    groups: Dict[str, np.ndarray]
    # Each variable's value on each person's row.
    values: Dict[str, np.ndarray]

    def reordered(self, order) -> "Population":
        order = np.asarray(order)
        return Population(
            person_ids=self.person_ids[order],
            groups={group: ids[order] for group, ids in self.groups.items()},
            values={name: values[order] for name, values in self.values.items()},
        )

    def by_id(self, variable: str) -> dict:
        """The value of ``variable`` for each member of its entity."""
        entity = VARIABLES[variable]
        ids = self.person_ids if entity == "person" else self.groups[entity]
        return dict(zip(ids.tolist(), self.values[variable].tolist()))


def frame(population: Population, ids: str = "both", year: int = YEAR) -> pd.DataFrame:
    """The input frame of ``population``.

    ``ids`` chooses the columns that name each person's groups: ``"both"``,
    ``"own"`` (``benunit_id`` and ``household_id``), ``"person"``
    (``person_benunit_id`` and ``person_household_id``) or ``"exported"``,
    which holds the ``person_`` columns as the 32-bit floats the model stores
    and exports.
    """
    columns = {f"person_id__{year}": population.person_ids}
    for group in GROUPS:
        group_ids = population.groups[group]
        if ids in ("both", "person", "exported"):
            columns[f"person_{group}_id__{year}"] = (
                group_ids.astype(np.float32) if ids == "exported" else group_ids
            )
        if ids in ("both", "own", "exported"):
            columns[f"{group}_id__{year}"] = group_ids
    for variable, values in population.values.items():
        columns[f"{variable}__{year}"] = values
    return pd.DataFrame(columns)


@st.composite
def distinct_ids(draw, count: int) -> np.ndarray:
    """``count`` distinct identifiers near one starting point, in any order."""
    first = draw(st.sampled_from(FIRST_IDS))
    offsets = draw(
        st.lists(st.integers(0, 40), min_size=count, max_size=count, unique=True)
    )
    return first + np.array(offsets, dtype=np.int64)


@st.composite
def populations(draw) -> Population:
    # The number of people in each benefit unit of each household.
    households = draw(
        st.lists(
            st.lists(st.integers(1, 3), min_size=1, max_size=2),
            min_size=1,
            max_size=4,
        )
    )
    benunit_count = sum(len(benunits) for benunits in households)
    person_count = sum(sum(benunits) for benunits in households)
    household_ids = draw(distinct_ids(len(households)))
    benunit_ids = draw(distinct_ids(benunit_count))

    def per(count, strategy) -> list:
        return draw(st.lists(strategy, min_size=count, max_size=count))

    by_entity = {
        "person": {
            "age": per(person_count, st.integers(0, 90)),
            "hours_worked": per(person_count, st.integers(0, 3_000)),
            "gender": per(person_count, st.sampled_from(GENDERS)),
            "is_disabled_for_benefits": per(person_count, st.booleans()),
        },
        "benunit": {
            "benunit_reported_capital": per(benunit_count, st.integers(0, 90_000)),
            "would_claim_uc": per(benunit_count, st.booleans()),
        },
        "household": {
            "council_tax": per(len(households), st.integers(0, 5_000)),
            "household_weight": per(len(households), st.integers(0, 2_000)),
            "region": per(len(households), st.sampled_from(REGIONS)),
        },
    }
    # At least one household has weight: household_wealth_decile cannot rank a
    # population that has none.
    weights = by_entity["household"]["household_weight"]
    if not any(weights):
        weights[0] = 1
    index = {"person": [], "benunit": [], "household": []}
    for household, benunits in enumerate(households):
        for size in benunits:
            benunit = len(set(index["benunit"]))
            for _ in range(size):
                index["person"].append(len(index["person"]))
                index["benunit"].append(benunit)
                index["household"].append(household)
    population = Population(
        person_ids=draw(distinct_ids(person_count)),
        groups={
            "benunit": benunit_ids[index["benunit"]],
            "household": household_ids[index["household"]],
        },
        values={
            name: np.array(values)[index[entity]]
            for entity, variables in by_entity.items()
            for name, values in variables.items()
        },
    )
    return population.reordered(draw(st.permutations(range(person_count))))


def ids(simulation, entity) -> list:
    return np.asarray(simulation.populations[entity].ids).tolist()


def group_of_each_person(simulation, group) -> list:
    population = simulation.populations[group]
    return np.asarray(population.ids)[population.members_entity_id].tolist()


def calculated_by_id(simulation, variable, period=YEAR) -> dict:
    entity = simulation.tax_benefit_system.get_variable(variable).entity.key
    values = np.asarray(simulation.calculate(variable, period))
    return dict(zip(ids(simulation, entity), values.tolist()))


def assert_holds(simulation, population: Population, year: int = YEAR) -> None:
    """Invariants 1 to 3 for ``simulation``, built from ``population``."""
    # 1. People and groups.
    assert ids(simulation, "person") == population.person_ids.tolist()
    for group in GROUPS:
        assert ids(simulation, group) == sorted(set(population.groups[group].tolist()))
        assert (
            group_of_each_person(simulation, group) == population.groups[group].tolist()
        )
    # 2. Values.
    for variable in population.values:
        assert calculated_by_id(simulation, variable, year) == population.by_id(
            variable
        )
        on_rows = np.asarray(simulation.calculate(variable, year, map_to="person"))
        assert on_rows.tolist() == population.values[variable].tolist()
    # 3. Dataset.
    assert isinstance(simulation.dataset, UKMultiYearDataset)
    assert_tables_hold(simulation.dataset[year], population)


def assert_tables_hold(tables: UKSingleYearDataset, population: Population) -> None:
    person = tables.person
    assert person.person_id.tolist() == population.person_ids.tolist()
    for group in GROUPS:
        assert (
            person[f"person_{group}_id"].tolist() == population.groups[group].tolist()
        )
        table = getattr(tables, group)
        assert table[f"{group}_id"].tolist() == sorted(
            set(population.groups[group].tolist())
        )
    for variable, entity in VARIABLES.items():
        table = getattr(tables, entity)
        assert dict(
            zip(table[f"{entity}_id"].tolist(), table[variable].tolist())
        ) == population.by_id(variable)


# The issue's reproduction and the cases the old loader got wrong.


def test_a_household_and_benefit_unit_of_two_people_build():
    frame_ = pd.DataFrame(
        {
            "person_id__2025": [1, 2],
            "person_benunit_id__2025": [1, 1],
            "person_household_id__2025": [1, 1],
            "benunit_id__2025": [1, 1],
            "household_id__2025": [1, 1],
            "age__2025": [40, 38],
            "council_tax__2025": [1_500.0, 1_500.0],
        }
    )

    simulation = Simulation(dataset=frame_)

    assert ids(simulation, "benunit") == [1]
    assert ids(simulation, "household") == [1]
    assert simulation.calculate("council_tax", 2025).tolist() == [1_500.0]
    assert simulation.calculate("age", 2025).tolist() == [40, 38]
    assert simulation.calculate("household_id", 2025).tolist() == [1]
    assert simulation.calculate("benunit_id", 2025).tolist() == [1]


def test_groups_get_their_own_values_when_rows_are_not_in_identifier_order():
    # The old loader built this frame, and gave household 10 the council tax
    # of household 30.
    frame_ = pd.DataFrame(
        {
            "person_id__2025": [1, 2, 3],
            "person_benunit_id__2025": [30, 10, 20],
            "person_household_id__2025": [30, 10, 20],
            "benunit_id__2025": [30, 10, 20],
            "household_id__2025": [30, 10, 20],
            "council_tax__2025": [3_000.0, 1_000.0, 2_000.0],
            "benunit_reported_capital__2025": [300.0, 100.0, 200.0],
        }
    )

    simulation = Simulation(dataset=frame_)

    assert calculated_by_id(simulation, "council_tax") == {
        10: 1_000.0,
        20: 2_000.0,
        30: 3_000.0,
    }
    assert calculated_by_id(simulation, "benunit_reported_capital") == {
        10: 100.0,
        20: 200.0,
        30: 300.0,
    }
    assert simulation.calculate("council_tax", 2025, map_to="person").tolist() == [
        3_000.0,
        1_000.0,
        2_000.0,
    ]


def test_a_frame_without_group_columns_gives_each_person_their_own():
    # The frame in docs/book/usage/simulations.md.
    frame_ = pd.DataFrame(
        {
            "person_id__2025": [1, 2, 3],
            "age__2025": [25, 45, 65],
            "employment_income__2025": [20_000, 40_000, 0],
        }
    )

    simulation = Simulation(dataset=frame_)

    assert ids(simulation, "benunit") == [1, 2, 3]
    assert ids(simulation, "household") == [1, 2, 3]
    assert group_of_each_person(simulation, "household") == [1, 2, 3]
    income_tax = simulation.calculate("income_tax", 2025)
    assert income_tax[1] > income_tax[0] > income_tax[2] == 0


# Exact column names.


def test_split_column():
    assert split_column("age__2025") == ("age", "2025")
    assert split_column("person_household_id__2025") == ("person_household_id", "2025")
    assert split_column("fuel_duty__2025-01") == ("fuel_duty", "2025-01")


@pytest.mark.parametrize("column", ["age", "age__", "__2025", "age_2025", 0])
def test_a_column_not_named_for_a_variable_and_period_is_refused(column):
    with pytest.raises(ValueError, match="is not named 'variable__period'"):
        split_column(column)


def test_identifier_columns_are_matched_by_exact_name():
    # Every decoy contains an identifier's name. The old loader took the
    # first column containing "household_id__" for the households, and so on.
    frame_ = pd.DataFrame(
        {
            "previous_person_id__2025": [7, 7, 7],
            "previous_benunit_id__2025": [5, 5, 5],
            "previous_household_id__2025": [9, 9, 9],
            "previous_person_benunit_id__2025": [5, 5, 5],
            "previous_person_household_id__2025": [9, 9, 9],
            "person_id__2025": [1, 2, 3],
            "person_benunit_id__2025": [11, 11, 12],
            "person_household_id__2025": [21, 21, 22],
            "benunit_id__2025": [11, 11, 12],
            "household_id__2025": [21, 21, 22],
            "council_tax__2025": [1_000.0, 1_000.0, 2_000.0],
            "previous_council_tax__2025": [1.0, 2.0, 3.0],
        }
    )

    simulation = Simulation(dataset=frame_)

    assert ids(simulation, "person") == [1, 2, 3]
    assert ids(simulation, "benunit") == [11, 12]
    assert ids(simulation, "household") == [21, 22]
    assert group_of_each_person(simulation, "household") == [21, 21, 22]
    assert calculated_by_id(simulation, "council_tax") == {21: 1_000.0, 22: 2_000.0}


def test_rounded_person_columns_do_not_merge_households():
    # A frame as to_input_dataframe() exports it: person_household_id comes
    # before household_id and holds 32-bit floats, in which these three
    # households are the same number. The old loader took the households from
    # the first column containing "household_id__", and so built one.
    households = np.array([900_000_001, 900_000_001, 900_000_002, 900_000_003])
    benunits = np.array([906_000_001, 906_000_002, 906_000_003, 906_000_004])
    frame_ = pd.DataFrame(
        {
            "person_id__2025": [1, 2, 3, 4],
            "person_benunit_id__2025": benunits.astype(np.float32),
            "person_household_id__2025": households.astype(np.float32),
            "benunit_id__2025": benunits,
            "household_id__2025": households,
            "council_tax__2025": [1_000.0, 1_000.0, 2_000.0, 3_000.0],
        }
    )
    assert frame_["person_household_id__2025"].nunique() == 1

    simulation = Simulation(dataset=frame_)

    assert ids(simulation, "household") == [900_000_001, 900_000_002, 900_000_003]
    assert group_of_each_person(simulation, "household") == households.tolist()
    assert group_of_each_person(simulation, "benunit") == benunits.tolist()
    assert calculated_by_id(simulation, "council_tax") == {
        900_000_001: 1_000.0,
        900_000_002: 2_000.0,
        900_000_003: 3_000.0,
    }
    tables = simulation.dataset[2025]
    assert tables.person.person_household_id.tolist() == households.tolist()
    assert tables.person.person_benunit_id.tolist() == benunits.tolist()


# Periods.


def test_each_year_of_a_frame_is_loaded():
    frame_ = pd.DataFrame(
        {
            "person_id__2025": [1, 2],
            "household_id__2025": [1, 1],
            "benunit_id__2025": [1, 1],
            "age__2025": [40, 38],
            "council_tax__2025": [1_500.0, 1_500.0],
            "council_tax__2026": [1_600.0, 1_600.0],
            "hours_worked__2027": [1_000.0, 0.0],
        }
    )

    simulation = Simulation(dataset=frame_)

    assert simulation.dataset.years == [2025, 2026, 2027]
    assert simulation.calculate("council_tax", 2025).tolist() == [1_500.0]
    assert simulation.calculate("council_tax", 2026).tolist() == [1_600.0]
    assert simulation.calculate("hours_worked", 2027).tolist() == [1_000.0, 0.0]
    for year in (2025, 2026, 2027):
        tables = simulation.dataset[year]
        assert tables.person.person_household_id.tolist() == [1, 1]
        assert tables.household.household_id.tolist() == [1]
    assert simulation.dataset[2026].household.council_tax.tolist() == [1_600.0]
    assert "council_tax" not in simulation.dataset[2027].household


def test_a_value_for_a_month_is_set_on_its_group():
    # ebr_energy_bills_credit_eligible is a monthly household input.
    frame_ = pd.DataFrame(
        {
            "person_id__2025": [1, 2, 3],
            "household_id__2025": [20, 10, 20],
            "ebr_energy_bills_credit_eligible__2025-01": [True, False, True],
            "ebr_energy_bills_credit_eligible__2025-02": [False, True, False],
        }
    )

    simulation = Simulation(dataset=frame_)

    assert simulation.dataset.years == [2025]
    assert calculated_by_id(
        simulation, "ebr_energy_bills_credit_eligible", "2025-01"
    ) == {10: False, 20: True}
    assert calculated_by_id(
        simulation, "ebr_energy_bills_credit_eligible", "2025-02"
    ) == {10: True, 20: False}
    # The dataset holds whole years only, so a January value is not taken
    # for the year.
    assert "ebr_energy_bills_credit_eligible" not in simulation.dataset[2025].household


@pytest.mark.parametrize(
    "order, february",
    [(["2025-01", "2025"], 1_000 / 11), (["2025", "2025-01"], 100)],
    ids=["month then year", "year then month"],
)
def test_a_months_and_its_years_values_are_set_in_column_order(order, february):
    # A year's value spreads over the months not yet set. Given first, the
    # January value stays and the year's other 1,000 is split over eleven
    # months; given after the year, it replaces January's twelfth. Setting
    # each column in turn, as the previous loader did, gives the same.
    given = {"2025-01": [200.0], "2025": [1_200.0]}
    frame_ = pd.DataFrame(
        {
            "person_id__2025": [1],
            **{f"ni_class_1_employee__{period}": given[period] for period in order},
        }
    )

    simulation = Simulation(dataset=frame_)

    def month(number):
        return simulation.calculate("ni_class_1_employee", f"2025-{number:02d}")

    assert month(1).tolist() == [200.0]
    assert month(2).tolist() == pytest.approx([february])
    assert month(12).tolist() == pytest.approx([february])
    # The year's value stays in the dataset, which holds whole years.
    assert simulation.dataset[2025].person.ni_class_1_employee.tolist() == [1_200.0]


def test_the_data_year_is_the_first_year_the_frame_gives_data_for():
    # The State Pension formulas take the data year from the dataset. An
    # identifier column named for an earlier year must not become it, or the
    # reported pension, given for 2027, would be read for 2025 and be zero.
    frame_ = pd.DataFrame(
        {
            "person_id__2025": [1],
            "benunit_id__2025": [1],
            "household_id__2025": [1],
            "person_benunit_id__2025": [1],
            "person_household_id__2025": [1],
            "age__2027": [70],
            "state_pension_reported__2027": [9_000.0],
            "state_pension_type__2027": ["BASIC"],
        }
    )

    simulation = Simulation(dataset=frame_)
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(
            Simulation, "build_from_dataframe", legacy_build_from_dataframe
        )
        previous = Simulation(dataset=frame_)

    assert simulation.dataset.years == [2027]
    pension = simulation.calculate("state_pension", 2027).tolist()
    assert pension[0] > 0
    assert pension == previous.calculate("state_pension", 2027).tolist()


def test_a_cps_debit_given_with_the_data_keeps_the_data_year():
    # The CPS debit describes a supplied allowances total, so it is given for
    # that total's year. Given with the data, it adds no year, and the State
    # Pension still reads the report for 2027.
    columns = {
        "person_id__2025": [1],
        "benunit_id__2025": [1],
        "household_id__2025": [1],
        "person_benunit_id__2025": [1],
        "person_household_id__2025": [1],
        "age__2027": [70],
        "state_pension_reported__2027": [9_000.0],
        "state_pension_type__2027": ["BASIC"],
        "allowances__2027": [12_570.0],
    }
    debit = {"cps_baseline_marriage_allowance_debit__2027": [0.0]}

    plain = Simulation(dataset=pd.DataFrame(columns))
    with_debit = Simulation(dataset=pd.DataFrame({**columns, **debit}))

    debit_values = with_debit.get_array("cps_baseline_marriage_allowance_debit", 2027)
    assert debit_values.tolist() == [0.0]
    assert with_debit.dataset.years == [2027]
    pension = with_debit.calculate("state_pension", 2027).tolist()
    assert pension[0] > 0
    assert pension == plain.calculate("state_pension", 2027).tolist()


@pytest.mark.parametrize("identifier_year, data_year", [(2025, 2027), (2027, 2025)])
def test_identifiers_hold_in_the_years_their_columns_name(identifier_year, data_year):
    # The dataset's years are those with data, where it holds the
    # identifiers too. A year only an identifier column names is not one of
    # them, but the identifiers are set for it, as the previous loader set
    # them: inputs carry forward, not back, so they would otherwise be zero
    # in a year before the data.
    frame_ = pd.DataFrame(
        {
            f"person_id__{identifier_year}": [5, 6, 7],
            f"benunit_id__{identifier_year}": [50, 50, 70],
            f"household_id__{identifier_year}": [500, 500, 500],
            f"age__{data_year}": [40, 38, 70],
        }
    )

    simulation = Simulation(dataset=frame_)

    assert simulation.dataset.years == [data_year]
    for year in (identifier_year, data_year):
        assert simulation.calculate("person_id", year).tolist() == [5, 6, 7]
        assert simulation.calculate("benunit_id", year).tolist() == [50, 70]
        assert simulation.calculate("household_id", year).tolist() == [500]
        assert simulation.calculate("person_benunit_id", year).tolist() == [50, 50, 70]
        assert simulation.calculate("person_household_id", year).tolist() == [500] * 3
    exported = simulation.to_input_dataframe()
    assert exported[f"person_id__{identifier_year}"].tolist() == [5, 6, 7]


def test_a_frame_that_names_no_whole_year_is_held_in_the_default_input_year():
    frame_ = pd.DataFrame(
        {
            "person_id__2025-01": [1, 2],
            "household_id__2025-01": [1, 1],
            "ebr_energy_bills_credit_eligible__2025-01": [True, True],
        }
    )

    simulation = Simulation(dataset=frame_)

    assert simulation.dataset.years == [Simulation.default_input_period]
    assert ids(simulation, "household") == [1]
    assert calculated_by_id(
        simulation, "ebr_energy_bills_credit_eligible", "2025-01"
    ) == {1: True}


def test_an_export_gives_its_identifiers_for_each_year_it_gives_values_for(
    tax_benefit_system,
):
    # Values for 2024, 2025, 2027 and 2029 make those years of the dataset,
    # which holds the identifiers in each, and the loader sets them all for
    # 2028, which an identifier names. A month and a column that names no
    # variable add no year. Each added column copies the identifier's latest
    # earlier column, or else its earliest: here person_id__2028 is given as
    # floats, so person_id__2029 is too.
    frame_ = pd.DataFrame(
        {
            "benunit_id__2025": [7, 7],
            "person_id__2025": [1, 2],
            "person_id__2028": [1.0, 2.0],
            "age__2024": [39, 37],
            "age__2025": [40, 38],
            "age__2027": [42, 40],
            "ebr_energy_bills_credit_eligible__2026-01": [True, True],
            "council_tax__2029": [1_500.0, 1_500.0],
            "previous_household_id__2030": [5, 5],
        }
    )
    before = frame_.copy()

    exported = with_identifiers_in_each_year(frame_, tax_benefit_system)

    assert exported.columns.tolist() == [
        "benunit_id__2024",
        "benunit_id__2025",
        "benunit_id__2027",
        "benunit_id__2028",
        "benunit_id__2029",
        "person_id__2024",
        "person_id__2025",
        "person_id__2027",
        "person_id__2028",
        "person_id__2029",
        *frame_.columns[3:],
    ]
    for identifier, year, source in [
        ("person_id", 2024, 2025),
        ("person_id", 2027, 2025),
        ("person_id", 2029, 2028),
        ("benunit_id", 2028, 2025),
    ]:
        pd.testing.assert_series_equal(
            exported[f"{identifier}__{year}"],
            frame_[f"{identifier}__{source}"],
            check_names=False,
        )
    pd.testing.assert_frame_equal(exported[frame_.columns], frame_)
    pd.testing.assert_frame_equal(frame_, before)
    # A frame that gives its identifiers for each such year gains nothing.
    pd.testing.assert_frame_equal(
        with_identifiers_in_each_year(exported, tax_benefit_system), exported
    )


# The dataset a frame-built simulation holds.


def test_a_frame_is_loaded_like_the_multi_year_dataset_it_describes():
    # A scenario that freezes uprated inputs at the first year applies to a
    # frame as it does to a multi-year dataset.
    frame_ = pd.DataFrame(
        {
            "person_id__2025": [1],
            "employment_income__2025": [30_000.0],
            "employment_income__2026": [35_000.0],
            "age__2025": [40],
            "age__2026": [41],
        }
    )
    before = frame_.copy()

    simulation = Simulation(dataset=frame_)
    frozen = Simulation(dataset=frame_, scenario=no_economic_assumptions)

    assert simulation.calculate("employment_income", 2026).tolist() == [35_000.0]
    assert frozen.calculate("employment_income", 2026).tolist() == [30_000.0]
    assert frozen.calculate("age", 2026).tolist() == [41]
    assert simulation.dataset[2026].person.employment_income.tolist() == [35_000.0]
    pd.testing.assert_frame_equal(frame_, before)


def dataset(state_pension: bool = False) -> UKSingleYearDataset:
    """Seven households of one or two benefit units, with children, people
    in work and pensioners, and identifiers of the size UK datasets use.

    Every column but ``state_pension_reported`` is an input that the default
    export keeps.
    """
    sizes = [[1, 1], [1], [2, 2], [1], [1, 1], [2], [2, 3]]
    ages = [34, 31, 6, 71, 68, 2, 45, 16]
    people, benunits, households = [], [], []
    for index, units in enumerate(sizes):
        household_id = 900_000_001 + index
        households.append(
            {
                "household_id": household_id,
                "household_weight": 100.0 * (index + 1),
                "region": REGIONS[index % len(REGIONS)],
                "rent": 6_000.0 * (index % 3),
                "tenure_type": ["OWNED_OUTRIGHT", "RENT_PRIVATELY"][index % 2],
                "council_tax": 1_000.0 + 100 * index,
                "corporate_wealth": 10_000.0 * index,
                "food_and_non_alcoholic_beverages_consumption": 3_000.0 + index,
            }
        )
        for size in units:
            benunit_id = 906_000_001 + len(benunits)
            benunits.append({"benunit_id": benunit_id, "would_claim_uc": True})
            for position in range(size):
                age = ages[len(people) % len(ages)] if position < 2 else 4
                working = 18 <= age < 66
                person = {
                    "person_id": 967_000_001 + len(people),
                    "person_benunit_id": benunit_id,
                    "person_household_id": household_id,
                    "age": age,
                    "employment_income": 9_000.0 * (1 + len(people) % 5) * working,
                    "gender": GENDERS[len(people) % 2],
                }
                if state_pension:
                    person["state_pension_reported"] = 9_500.0 * (age >= 66)
                people.append(person)
    return UKSingleYearDataset(
        person=pd.DataFrame(people),
        benunit=pd.DataFrame(benunits),
        household=pd.DataFrame(households),
        fiscal_year=YEAR,
    )


def differing_variables(left, right, years) -> list:
    """Each variable and year for which two simulations disagree."""
    differing = []
    for variable in left.tax_benefit_system.variables:
        for year in years:
            ours = np.asarray(left.calculate(variable, year))
            theirs = np.asarray(right.calculate(variable, year))
            if not np.array_equal(ours, theirs, equal_nan=ours.dtype.kind == "f"):
                differing.append((variable, year))
    return differing


@pytest.mark.parametrize(
    "state_pension, include_computed_variables",
    [(False, False), (True, True)],
    ids=["default export", "export of every stored value"],
)
def test_an_exported_frame_gives_the_results_of_its_dataset(
    state_pension, include_computed_variables
):
    original = Simulation(dataset=dataset(state_pension))
    exported = original.to_input_dataframe(
        include_computed_variables=include_computed_variables
    )
    before = exported.copy()

    reloaded = Simulation(dataset=exported)

    for entity in ("person", "benunit", "household"):
        assert ids(reloaded, entity) == ids(original, entity)
    for group in GROUPS:
        assert group_of_each_person(reloaded, group) == group_of_each_person(
            original, group
        )
    assert reloaded.dataset.years == original.dataset.years
    # 6. Differential, over every variable of the model, in the data year and
    # a later one.
    assert differing_variables(original, reloaded, [YEAR, YEAR + 2]) == []
    # 8. The frame is not changed. From policyengine-core 3.33 the default
    # export holds an enum input as the stored EnumArray, which pandas 3
    # keeps until a copy makes it a plain array, and assert_frame_equal
    # compares array classes; so compare a copy, which still shows any
    # change the loader made to the values.
    pd.testing.assert_frame_equal(exported.copy(), before)
    if state_pension:
        # The State Pension formulas read the data year from the dataset.
        assert original.calculate("state_pension", YEAR + 2).sum() > 0


def test_a_reform_on_an_exported_frame_gives_the_results_of_its_dataset():
    # The reformed simulation and its baseline are each built from the frame.
    reform = {PERSONAL_ALLOWANCE: 20_000}
    original = Microsimulation(dataset=dataset(), reform=reform)
    reloaded = Microsimulation(
        dataset=Simulation(dataset=dataset()).to_input_dataframe(), reform=reform
    )

    def values(simulation, variable) -> np.ndarray:
        return np.asarray(simulation.calculate(variable, 2026))

    for variable in ("income_tax", "household_net_income", "universal_credit"):
        for ours, theirs in (
            (original, reloaded),
            (original.baseline, reloaded.baseline),
        ):
            assert values(ours, variable).tolist() == values(theirs, variable).tolist()
        # Weighted totals use the household weights the frame carries.
        assert reloaded.calculate(variable, 2026).sum() == pytest.approx(
            original.calculate(variable, 2026).sum()
        )
    assert (
        values(reloaded, "income_tax").sum()
        < values(reloaded.baseline, "income_tax").sum()
    )


def without_corporate_wealth() -> UKSingleYearDataset:
    """``dataset()`` without corporate wealth. In seven households, that
    wealth carries the corporate tax of a whole population, which makes most
    of their incomes negative."""
    data = dataset()
    data.household = data.household.drop(columns="corporate_wealth")
    return data


@pytest.mark.parametrize("budget", ["nhs", "education", "other_public_spending"])
def test_spending_on_a_small_frame_goes_to_the_deciles_it_holds(budget):
    # With a dataset, each income decile's share of extra spending goes to
    # its households. Seven households leave some deciles empty; those shares
    # go to nobody, rather than raising KeyError. A household with negative
    # income is in decile -1, which gets nothing.
    reform = {f"gov.contrib.policyengine.budget.{budget}": 1}
    variable = f"{budget}_budget_change"
    original = Microsimulation(dataset=without_corporate_wealth(), reform=reform)
    reloaded = Microsimulation(
        dataset=Simulation(dataset=without_corporate_wealth()).to_input_dataframe(),
        reform=reform,
    )

    def values(simulation, name) -> np.ndarray:
        return np.asarray(simulation.calculate(name, YEAR, unweighted=True))

    change = values(reloaded, variable)
    weights = values(reloaded, "household_weight")
    deciles = values(reloaded, "pre_budget_change_ons_household_income_decile")
    occupied = set(deciles.tolist()) - {-1}

    assert change.tolist() == values(original, variable).tolist()
    assert 1 < len(occupied) < 10
    assert np.isfinite(change).all()
    assert ((change > 0) == np.isin(deciles, list(occupied))).all()
    assert 0 < (change * weights).sum() < 1e9
    for decile in occupied:
        assert len(set(change[deciles == decile].tolist())) == 1


@pytest.mark.parametrize("budget", ["nhs", "education", "other_public_spending"])
def test_spending_skips_a_decile_whose_households_have_no_weight(budget):
    # The deciles are given as inputs here, so that one holds only a
    # household of zero weight: its share has nobody to go to, and dividing
    # it by that weight must not give an infinite or missing amount.
    frame_ = pd.DataFrame(
        {
            "person_id__2025": [1, 2, 3],
            "household_weight__2025": [0.0, 2.0, 2.0],
            "pre_budget_change_ons_household_income_decile__2025": [1, 2, 2],
        }
    )

    simulation = Simulation(
        dataset=frame_, reform={f"gov.contrib.policyengine.budget.{budget}": 1}
    )
    change = np.asarray(simulation.calculate(f"{budget}_budget_change", YEAR))

    assert np.isfinite(change).all()
    assert change[0] == 0
    assert change[1] == change[2] > 0
    # Decile 2's share is under the whole budget, split over its weight of 4.
    assert change[1] * 4 < 1e9


# Refusals.


def refused(frame_: pd.DataFrame, match: str) -> None:
    before = frame_.copy()
    with pytest.raises(ValueError, match=match):
        Simulation(dataset=frame_)
    pd.testing.assert_frame_equal(frame_, before)


def couple(**columns) -> pd.DataFrame:
    """Two people in one benefit unit and household, with other columns."""
    return pd.DataFrame(
        {
            "person_id__2025": [1, 2],
            "benunit_id__2025": [1, 1],
            "household_id__2025": [1, 1],
            **columns,
        }
    )


def test_a_frame_without_person_id_is_refused():
    refused(pd.DataFrame({"age__2025": [40, 38]}), "needs a person_id column")


def test_a_frame_with_a_column_that_names_no_period_is_refused():
    refused(couple(age=[40, 38]), "'age' is not named 'variable__period'")


def test_a_frame_with_a_repeated_column_is_refused():
    frame_ = pd.concat([couple(), pd.DataFrame({"person_id__2025": [1, 2]})], axis=1)
    refused(frame_, "'person_id__2025' appears more than once")


def test_missing_identifiers_are_refused():
    frame_ = couple()
    frame_["household_id__2025"] = [1.0, np.nan]
    refused(frame_, "'household_id__2025' has missing identifiers")


def test_a_repeated_person_identifier_is_refused():
    # Without group columns each person is a group of their own, so the two
    # rows would otherwise be one household.
    refused(
        pd.DataFrame({"person_id__2025": [1, 1], "age__2025": [30, 40]}),
        "'person_id__2025' repeats 1",
    )


@pytest.mark.parametrize(
    "column",
    ["person_id__2025", "person_household_id__2025", "person_benunit_id__2025"],
)
def test_identifiers_that_32_bit_floats_round_are_refused(column):
    # 2**24 + 1 rounds to 2**24, so as 32-bit floats these two identifiers are
    # one number: the smallest case that would merge two people or groups.
    frame_ = pd.DataFrame(
        {
            "person_id__2025": [1, 2],
            column: np.array([FLOAT32_EXACT_LIMIT + 1, FLOAT32_EXACT_LIMIT], "float32"),
        }
    )
    assert frame_[column].nunique() == 1
    refused(frame_, f"'{column}' holds identifiers of 16,777,216 or more")


@pytest.mark.parametrize(
    "column", ["person_id__2025", "benunit_id__2025", "household_id__2025"]
)
def test_mixed_identifiers_that_32_bit_floats_round_are_refused(column):
    # In an object column each identifier keeps its own type, and
    # np.float32(2**24) compares equal to 2**24 + 1, so read together they
    # would be one person or group.
    mixed = pd.Series(
        [np.float32(FLOAT32_EXACT_LIMIT), FLOAT32_EXACT_LIMIT + 1], dtype=object
    )
    frame_ = pd.DataFrame({"person_id__2025": [1, 2], "age__2025": [25, 45]})
    frame_[column] = mixed
    refused(frame_, f"'{column}' holds identifiers of 16,777,216 or more as 32-bit")


@pytest.mark.parametrize(
    "values",
    [
        [1.5, 2.0],
        ["a", "b"],
        [True, False],
        pd.Series([1, "2"], dtype=object),
        pd.Series([1, 2.5], dtype=object),
        pd.Series([1, np.float32(2.5)], dtype=object),
    ],
    ids=[
        "fraction",
        "text",
        "booleans",
        "mixed text",
        "mixed fraction",
        "mixed float32",
    ],
)
def test_identifiers_that_are_not_whole_numbers_are_refused(values):
    refused(couple(**{"household_id__2025": values}), "which is not a whole number")


def test_whole_number_floats_are_identifiers():
    frame_ = couple(
        **{
            "household_id__2025": [7.0, 7.0],
            "person_household_id__2025": pd.Series([np.float32(7), 7], dtype=object),
        }
    )

    simulation = Simulation(dataset=frame_)

    assert ids(simulation, "household") == [7]
    assert simulation.dataset[2025].household.household_id.dtype == np.int64


@pytest.mark.parametrize(
    "values",
    [
        pd.Series([1, 2**63], dtype=object),
        np.array([1, 2**63], dtype=np.uint64),
    ],
    ids=["python int", "uint64"],
)
def test_identifiers_too_large_for_64_bits_are_refused(values):
    refused(
        pd.DataFrame({"person_id__2025": values}),
        "'person_id__2025' holds identifiers too large for 64-bit integers",
    )


def test_an_exported_frame_saved_as_csv_loads_back():
    # Membership identifiers stay exact integers through export and CSV,
    # including neighbouring groups that float32 would round together.
    original = Simulation(dataset=dataset())
    exported = original.to_input_dataframe()
    from_csv = pd.read_csv(io.StringIO(exported.to_csv(index=False)))
    for group in GROUPS:
        column = f"person_{group}_id__{YEAR}"
        expected = group_of_each_person(original, group)
        assert exported[column].dtype.kind == "i"
        assert exported[column].tolist() == expected
        assert from_csv[column].dtype == np.int64
        assert from_csv[column].tolist() == expected

    reloaded = Simulation(dataset=from_csv)

    for entity in ("person", "benunit", "household"):
        assert ids(reloaded, entity) == ids(original, entity)
    for group in GROUPS:
        assert group_of_each_person(reloaded, group) == group_of_each_person(
            original, group
        )
    for variable in ("council_tax", "employment_income", "region", "income_tax"):
        assert (
            reloaded.calculate(variable, YEAR).tolist()
            == original.calculate(variable, YEAR).tolist()
        )


def warned(frame_: pd.DataFrame, tax_benefit_system) -> list:
    """The rounding warnings loading ``frame_`` gives."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        dataset_from_input_dataframe(frame_, tax_benefit_system, YEAR)
    return [
        str(each.message) for each in caught if "may share one" in str(each.message)
    ]


def test_large_float_person_columns_alone_give_a_warning(tax_benefit_system):
    # 64-bit floats hold these identifiers exactly, but if they were saved
    # from the model's 32-bit person_household_id, neighbouring households
    # were rounded to one before the frame was made, which no check can see.
    large = pd.DataFrame(
        {
            "person_id__2025": [1, 2],
            "person_household_id__2025": [900_000_000.0, 900_000_064.0],
        }
    )
    messages = warned(large, tax_benefit_system)
    assert len(messages) == 1
    assert "'person_household_id__2025'" in messages[0]
    assert "'household_id' column" in messages[0]

    with_own = large.assign(household_id__2025=[900_000_001, 900_000_064])
    small = large.assign(person_household_id__2025=[1.0, 2.0])
    integers = large.assign(person_household_id__2025=[900_000_001, 900_000_064])
    for frame_ in (with_own, small, integers):
        assert warned(frame_, tax_benefit_system) == []


def test_rounded_person_columns_are_checked_at_their_own_precision():
    # 900,000,001 and 900,000,030 are the same 32-bit float, so a rounded
    # person_household_id agrees with either; 900,000,128 is a different one.
    exact = np.array([900_000_001, 900_000_030])
    agreeing = couple(
        **{
            "household_id__2025": exact,
            "person_household_id__2025": exact[::-1].astype(np.float32),
        }
    )
    simulation = Simulation(dataset=agreeing)
    assert group_of_each_person(simulation, "household") == exact.tolist()

    refused(
        couple(
            **{
                "household_id__2025": exact,
                "person_household_id__2025": np.array(
                    [900_000_001, 900_000_128], "float32"
                ),
            }
        ),
        "put the person in row 1 in different groups",
    )


def test_exact_floats_that_share_a_32_bit_float_must_still_agree():
    # 900,000,001 and 900,000,002 are the same 32-bit float, but these 64-bit
    # floats hold them exactly, and neither is that 32-bit float (900,000,000)
    # as the model exports it or as CSV writes it. So they name the other
    # household, not a rounded copy of the person's own.
    refused(
        couple(
            **{
                "household_id__2025": [900_000_001, 900_000_002],
                "person_household_id__2025": [900_000_002.0, 900_000_001.0],
            }
        ),
        "put the person in row 0 in different groups",
    )


def test_object_person_columns_are_checked_value_by_value():
    # Each value of a mixed column is read at its own precision: the 32-bit
    # float agrees with household 900,000,001 as its rounded copy, and the
    # other values must name the person's household too.
    households = {"household_id__2025": [900_000_001, 900_000_002]}
    agreeing = pd.Series([np.float32(900_000_001), 900_000_002], dtype=object)
    simulation = Simulation(
        dataset=couple(**households, **{"person_household_id__2025": agreeing})
    )
    assert group_of_each_person(simulation, "household") == [
        900_000_001,
        900_000_002,
    ]

    for wrong in (np.float32(900_000_128), 900_000_128.0, 900_000_001, "a"):
        named = pd.Series([np.float32(900_000_001), wrong], dtype=object)
        refused(
            couple(**households, **{"person_household_id__2025": named}),
            "put the person in row 1 in different groups",
        )


def test_integer_group_columns_must_agree_exactly():
    # Integer columns hold identifiers exactly, so they must name the same group.
    refused(
        couple(
            **{
                "household_id__2025": [900_000_001, 900_000_001],
                "person_household_id__2025": [900_000_001, 900_000_002],
            }
        ),
        "'household_id__2025' and 'person_household_id__2025' put the person in "
        "row 1 in different groups",
    )


def test_identifiers_that_differ_between_periods_are_refused():
    refused(
        couple(**{"household_id__2026": [1, 2]}),
        "'household_id__2025' and 'household_id__2026' differ",
    )


@pytest.mark.parametrize("group", GROUPS)
def test_group_columns_that_name_different_groups_are_refused(group):
    refused(
        couple(**{f"person_{group}_id__2025": [1, 2]}),
        f"'{group}_id__2025' and 'person_{group}_id__2025' put the person in "
        "row 1 in different groups",
    )


@pytest.mark.parametrize(
    "column, values, entity",
    [
        ("council_tax__2025", [1_500.0, 900.0], "household"),
        ("would_claim_uc__2025", [True, False], "benunit"),
        ("region__2025", ["LONDON", "WALES"], "household"),
        ("council_tax__2025", [1_500.0, np.nan], "household"),
        ("ebr_energy_bills_credit_eligible__2025-01", [True, False], "household"),
    ],
)
def test_members_that_give_different_values_for_their_group_are_refused(
    column, values, entity
):
    refused(
        couple(**{column: values}),
        f"'{column}' gives {entity} 1 more than one value",
    )


def test_members_may_all_leave_a_group_value_missing(tax_benefit_system):
    frame_ = couple(**{"council_tax__2025": [np.nan, np.nan]})

    tables, *_ = dataset_from_input_dataframe(frame_, tax_benefit_system, YEAR)

    assert tables[YEAR].household.council_tax.isna().tolist() == [True]


# Properties.

SIMULATION_SETTINGS = settings(
    max_examples=25,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
ROUND_TRIP_SETTINGS = settings(SIMULATION_SETTINGS, max_examples=15)
# The smallest example of the round trip failing once the Universal Credit
# rebalancing recorded each benefit unit's health element status for its
# rebalancing years (2026 to 2029 when #2251 landed). The export gave that
# status for those years but the person and their groups for 2025 alone.
# Loaded back, the frame was a dataset with a year for each of 2025 to 2029,
# which holds the identifiers in each, so the second export gave them for
# those years as well: 38 columns, not 18.
ONE_PERSON = Population(
    person_ids=np.array([1]),
    groups={"benunit": np.array([1]), "household": np.array([1])},
    values={
        "age": np.array([0]),
        "hours_worked": np.array([0]),
        "gender": np.array(["MALE"]),
        "is_disabled_for_benefits": np.array([False]),
        "benunit_reported_capital": np.array([0]),
        "would_claim_uc": np.array([False]),
        "council_tax": np.array([0]),
        "household_weight": np.array([0]),
        "region": np.array(["LONDON"]),
    },
)
# Years around the data year, for frames and inputs that span several.
YEARS = list(range(YEAR - 1, YEAR + 6))
TABLE_SETTINGS = settings(
    max_examples=200,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
id_columns = st.sampled_from(["both", "own", "person", "exported"])


@SIMULATION_SETTINGS
@given(population=populations(), id_columns=id_columns)
def test_a_frame_builds_its_people_groups_and_values(population, id_columns):
    frame_ = frame(population, id_columns)
    before = frame_.copy()

    simulation = Simulation(dataset=frame_)

    # 1 to 3.
    assert_holds(simulation, population)
    # 8. The frame is not changed.
    pd.testing.assert_frame_equal(frame_, before)


@ROUND_TRIP_SETTINGS
@given(population=populations(), id_columns=id_columns)
@example(population=ONE_PERSON, id_columns="both")
def test_an_exported_frame_loads_back_and_exports_itself(population, id_columns):
    simulation = Simulation(dataset=frame(population, id_columns))
    exported = simulation.to_input_dataframe()

    reloaded = Simulation(dataset=exported)

    # 5. Round trip: the same people, groups and inputs, with exact identifiers.
    assert_holds(reloaded, population)
    pd.testing.assert_frame_equal(reloaded.to_input_dataframe(), exported)
    for group in GROUPS:
        exact = population.groups[group]
        assert exported[f"{group}_id__{YEAR}"].tolist() == exact.tolist()
        assert exported[f"person_{group}_id__{YEAR}"].dtype.kind == "i"
        assert exported[f"person_{group}_id__{YEAR}"].tolist() == exact.tolist()
    # CSV parses the integer text without passing the memberships through float32.
    from_csv = pd.read_csv(io.StringIO(exported.to_csv(index=False)))
    for group in GROUPS:
        column = f"person_{group}_id__{YEAR}"
        assert from_csv[column].dtype == np.int64
        assert from_csv[column].tolist() == population.groups[group].tolist()
    assert_holds(Simulation(dataset=from_csv), population)


def columns_of(frame_: pd.DataFrame, variable: str) -> list:
    return [column for column in frame_ if split_column(column)[0] == variable]


def test_an_export_names_the_people_in_each_year_the_rebalancing_records():
    # The rebalancing records the status of a simulation built from data for
    # 2025 for each rebalancing year, where it holds its people and groups by
    # carrying them forward from 2025.
    exported = Simulation(dataset=frame(ONE_PERSON)).to_input_dataframe()

    status = "uc_receives_new_claimant_health_element"
    identifier_years = range(YEAR, REBALANCING_YEARS[-1] + 1)
    assert columns_of(exported, status) == [
        f"{status}__{year}" for year in REBALANCING_YEARS
    ]
    for identifier in IDENTIFIER_VARIABLES:
        columns = columns_of(exported, identifier)
        assert columns == [f"{identifier}__{year}" for year in identifier_years]
        # Together, where the exporter puts an input set for each year.
        start = exported.columns.get_loc(columns[0])
        assert exported.columns[start : start + len(columns)].tolist() == columns
        for column in columns:
            assert exported[column].tolist() == [1]
    reloaded = Simulation(dataset=exported)
    pd.testing.assert_frame_equal(reloaded.to_input_dataframe(), exported)


@pytest.mark.parametrize(
    "variable, year, value",
    [
        ("hours_worked", YEAR - 1, 1_000),
        ("hours_worked", YEAR + 2, 1_000),
        ("hours_worked", YEAR + 7, 1_000),
        # One identifier for a year: the loader sets them all for it.
        ("person_id", YEAR + 7, 1),
    ],
)
def test_an_input_set_once_built_for_another_year_round_trips(variable, year, value):
    # Not only the rebalancing: any input set for a year the data does not
    # give, before it, among the rebalancing's years or after them.
    simulation = Simulation(dataset=frame(ONE_PERSON))
    simulation.set_input(variable, year, np.array([value]))
    exported = simulation.to_input_dataframe()

    for identifier in IDENTIFIER_VARIABLES:
        assert exported[f"{identifier}__{year}"].tolist() == [1]
    reloaded = Simulation(dataset=exported)
    assert reloaded.calculate(variable, year).tolist() == [value]
    pd.testing.assert_frame_equal(reloaded.to_input_dataframe(), exported)


def multi_year_frame(
    population: Population, id_columns: str, identifier_years, data_years
) -> pd.DataFrame:
    """The frame of ``population`` with its identifiers given for
    ``identifier_years`` and its values for ``data_years``."""
    columns = {}
    for year in sorted(set(identifier_years) | set(data_years)):
        for column, values in frame(population, id_columns, year).items():
            identifier = split_column(column)[0] in IDENTIFIER_VARIABLES
            if year in (identifier_years if identifier else data_years):
                columns[column] = values
    return pd.DataFrame(columns)


@ROUND_TRIP_SETTINGS
@given(
    population=populations(),
    id_columns=id_columns,
    identifier_years=st.sets(st.sampled_from(YEARS), min_size=1, max_size=2),
    data_years=st.sets(st.sampled_from(YEARS), min_size=1, max_size=3),
    later_years=st.sets(st.sampled_from(YEARS), max_size=2),
    later_identifier_years=st.sets(st.sampled_from(YEARS), max_size=1),
)
@example(
    population=ONE_PERSON,
    id_columns="both",
    identifier_years={YEAR},
    data_years={YEAR},
    later_years=set(),
    later_identifier_years=set(),
)
@example(
    population=ONE_PERSON,
    id_columns="own",
    identifier_years={YEAR + 2},
    data_years={YEAR - 1, YEAR + 3},
    later_years={YEAR + 5},
    later_identifier_years={YEAR + 4},
)
def test_a_frame_over_several_years_exports_the_same_frame_again(
    population,
    id_columns,
    identifier_years,
    data_years,
    later_years,
    later_identifier_years,
):
    # 5. Round trip, for frames that name the identifiers and give values
    # for different years, and simulations given an input, or a person's
    # identifier, for other years once built.
    simulation = Simulation(
        dataset=multi_year_frame(population, id_columns, identifier_years, data_years)
    )
    for year in sorted(later_years):
        simulation.set_input(
            "hours_worked", year, population.values["hours_worked"] + year
        )
    for year in sorted(later_identifier_years):
        simulation.set_input("person_id", year, population.person_ids)
    exported = simulation.to_input_dataframe()

    reloaded = Simulation(dataset=exported)

    pd.testing.assert_frame_equal(reloaded.to_input_dataframe(), exported)
    # The export gives the exact identifiers in every whole year it names.
    years = {
        int(period)
        for _, period in map(split_column, exported.columns)
        if period.isdigit()
    }
    assert years >= set(data_years) | set(later_years) | set(identifier_years)
    for year in years:
        assert exported[f"person_id__{year}"].tolist() == population.person_ids.tolist()
        for group in GROUPS:
            exact = population.groups[group].tolist()
            assert exported[f"{group}_id__{year}"].tolist() == exact


# A formula that reads an identifier, such as ``person("person_id", period)``.
READS_AN_IDENTIFIER = re.compile(
    r"""\(\s*["'](?:%s)["']""" % "|".join(sorted(IDENTIFIER_VARIABLES))
)


@pytest.fixture(scope="module")
def identifier_readers(tax_benefit_system) -> list:
    """The variables whose formulas read an identifier."""
    readers = sorted(
        name
        for name, variable in tax_benefit_system.variables.items()
        if any(
            READS_AN_IDENTIFIER.search(inspect.getsource(formula))
            for formula in variable.formulas.values()
        )
    )
    # The scan finds at least the readers known when it was written.
    assert set(readers) >= {
        "is_benunit_eldest_child",
        "months_since_last_birthday",
        "uc_deduction_random_draw",
        "uc_deduction_type_random_draw",
    }
    return readers


def give_values_for(
    simulation, population: Population, year: int, weight: int = 1
) -> None:
    """Set each of ``population``'s values on ``simulation`` for ``year``, with
    household weights ``weight`` times theirs.

    A weight of a million makes the benefit units of any household of weight
    one or more add up to the weight of representative data, for which the
    Universal Credit deduction draws read the benefit unit identifiers.
    """
    for variable, entity in VARIABLES.items():
        by_id = population.by_id(variable)
        values = np.array([by_id[id_] for id_ in ids(simulation, entity)])
        if variable == "household_weight":
            values = values * weight
        simulation.set_input(variable, year, values)


# Years before the data year, the data year and years after it.
YEARS_AROUND = list(range(YEAR - 3, YEAR + 3))
# Two children of one age in a benefit unit, in a household of weight one.
# The tie on age falls to their identifiers (is_benunit_eldest_child), the
# draw that places each in their year of age reads them
# (months_since_last_birthday), and at a million times the weight so do the
# Universal Credit deduction draws. Before simulations held their identifiers
# in a year before their data, each of the four differed there between a
# simulation and the one its export loads back to.
TWINS = Population(
    person_ids=np.array([1, 2]),
    groups={"benunit": np.array([1, 1]), "household": np.array([1, 1])},
    values={
        "age": np.array([10, 10]),
        "hours_worked": np.array([0, 0]),
        "gender": np.array(["MALE", "MALE"]),
        "is_disabled_for_benefits": np.array([False, False]),
        "benunit_reported_capital": np.array([0, 0]),
        "would_claim_uc": np.array([False, False]),
        "council_tax": np.array([0, 0]),
        "household_weight": np.array([1, 1]),
        "region": np.array(["LONDON", "LONDON"]),
    },
)
# Two people who live alone, the first in a household with no weight. No one of
# the first person's age and sex has weight, so their place in their year of
# age is their own draw, which reads their identifier. A person alone in a group
# with weight goes to the middle of the year whatever their identifier. The
# second household has weight so that household_wealth_decile can rank the two.
ONE_WITHOUT_WEIGHT = Population(
    person_ids=np.array([1, 2]),
    groups={"benunit": np.array([1, 2]), "household": np.array([1, 2])},
    values={
        "age": np.array([0, 1]),
        "hours_worked": np.array([0, 0]),
        "gender": np.array(["MALE", "MALE"]),
        "is_disabled_for_benefits": np.array([False, False]),
        "benunit_reported_capital": np.array([0, 0]),
        "would_claim_uc": np.array([False, False]),
        "council_tax": np.array([0, 0]),
        "household_weight": np.array([0, 1]),
        "region": np.array(["LONDON", "LONDON"]),
    },
)


@ROUND_TRIP_SETTINGS
@given(
    population=populations(),
    id_columns=id_columns,
    input_years=st.sets(st.sampled_from(YEARS_AROUND), min_size=1, max_size=2),
    weight=st.sampled_from([1, 1_000_000]),
)
# A small example of the identifiers differing: the draw of a person with no
# weight for their place in their year of age, in a year before the data.
@example(
    population=ONE_WITHOUT_WEIGHT,
    id_columns="both",
    input_years={YEAR - 3},
    weight=1,
)
@example(population=TWINS, id_columns="own", input_years={YEAR - 1}, weight=1_000_000)
@example(
    population=Population(
        person_ids=np.array([900_000_034, 900_000_035]),
        groups={
            "benunit": np.array([900_000_036, 900_000_036]),
            "household": np.array([900_000_037, 900_000_037]),
        },
        values=TWINS.values,
    ),
    id_columns="exported",
    input_years={YEAR - 1},
    weight=1_000_000,
)
def test_a_reloaded_simulation_reads_the_same_identifiers_in_each_year_given_inputs(
    identifier_readers, population, id_columns, input_years, weight
):
    # 10. Identifiers in each year: a simulation built from a frame and given
    # values for other years, before the data year or after it, and the
    # simulation its export loads back to compute the same values from the
    # identifiers in each of those years. Both hold the people and groups'
    # own identifiers there.
    simulation = Simulation(dataset=frame(population, id_columns))
    for year in sorted(input_years):
        give_values_for(simulation, population, year, weight)
    exported = simulation.to_input_dataframe()

    reloaded = Simulation(dataset=exported)

    for year in sorted(input_years):
        for variable in identifier_readers:
            np.testing.assert_array_equal(
                reloaded.calculate(variable, year),
                simulation.calculate(variable, year),
                err_msg=f"{variable} for {year}",
            )
        for built in (simulation, reloaded):
            people = built.calculate("person_id", year)
            assert people.tolist() == population.person_ids.tolist()
            for group in GROUPS:
                assert built.calculate(f"{group}_id", year).tolist() == ids(
                    built, group
                )
                membership = built.calculate(f"person_{group}_id", year)
                exact = population.groups[group]
                assert membership.dtype.kind == "i"
                assert membership.tolist() == exact.tolist()
    pd.testing.assert_frame_equal(reloaded.to_input_dataframe(), exported)


def identifier_inputs(simulation, branch: str = "default") -> dict:
    """The periods each identifier is held for as an input, by identifier."""
    return {
        identifier: sorted(
            str(period)
            for period in simulation.get_holder(identifier).get_input_periods(branch)
        )
        for identifier in sorted(IDENTIFIER_VARIABLES)
    }


def test_an_input_before_the_data_gives_the_identifiers_for_its_year():
    simulation = Simulation(dataset=frame(TWINS))
    data_years = [str(YEAR)]
    assert set(map(tuple, identifier_inputs(simulation).values())) == {
        tuple(data_years)
    }

    # A month two years before the data: the identifiers are given for its
    # year, and carry forward from there to the next.
    simulation.set_input(
        "ebr_energy_bills_credit_eligible", f"{YEAR - 2}-01", np.array([True])
    )

    for periods in identifier_inputs(simulation).values():
        assert periods == [str(YEAR - 2), *data_years]
    for year in (YEAR - 2, YEAR - 1):
        assert simulation.calculate("person_id", year).tolist() == [1, 2]
        assert simulation.calculate("benunit_id", year).tolist() == [1]
        assert simulation.calculate("person_household_id", year).tolist() == [1, 1]
    # Before that year the simulation holds no input, nor any identifier.
    assert simulation.calculate("person_id", YEAR - 3).tolist() == [0, 0]
    # An input for a later year gives none: they carry forward to it.
    simulation.set_input("hours_worked", YEAR + 7, np.array([1, 2]))
    for periods in identifier_inputs(simulation).values():
        assert periods == [str(YEAR - 2), *data_years]
    assert simulation.calculate("person_id", YEAR + 7).tolist() == [1, 2]
    # The month and the identifiers for its year load back as given.
    exported = simulation.to_input_dataframe()
    assert exported[f"person_id__{YEAR - 2}"].tolist() == [1, 2]
    reloaded = Simulation(dataset=exported)
    for periods in identifier_inputs(reloaded).values():
        assert periods[0] == str(YEAR - 2)
    assert reloaded.calculate("person_id", YEAR - 1).tolist() == [1, 2]
    pd.testing.assert_frame_equal(reloaded.to_input_dataframe(), exported)


def test_an_identifier_given_alone_before_the_data_brings_the_others():
    # One identifier for an earlier year, as a frame can name for a year it
    # gives no values for: the person's groups are given for it too.
    simulation = Simulation(dataset=frame(TWINS))
    simulation.set_input("person_id", YEAR - 1, np.array([1, 2]))

    for periods in identifier_inputs(simulation).values():
        assert periods[0] == str(YEAR - 1)
    assert simulation.calculate("household_id", YEAR - 1).tolist() == [1]
    assert simulation.calculate("person_benunit_id", YEAR - 1).tolist() == [1, 1]


def test_a_branch_given_an_input_before_the_data_holds_the_identifiers_itself():
    simulation = Simulation(dataset=frame(TWINS))
    branch = simulation.get_branch("earlier")
    branch.set_input("hours_worked", YEAR - 1, np.array([10, 20]))

    assert branch.calculate("person_id", YEAR - 1).tolist() == [1, 2]
    assert identifier_inputs(branch, "earlier")["person_id"][0] == str(YEAR - 1)
    # The branch it was made from holds no input for that year, nor any
    # identifier.
    assert identifier_inputs(simulation)["person_id"][0] == str(YEAR)
    assert simulation.calculate("person_id", YEAR - 1).tolist() == [0, 0]


@pytest.fixture
def ending():
    """Give a variable of a simulation an end date for one test, then take
    it away: ``ending(simulation, variable, year)`` ends it on the last day
    of ``year``."""
    ended = []

    def end(simulation, name: str, year: int) -> None:
        variable = simulation.tax_benefit_system.get_variable(name)
        ended.append((variable, variable.end))
        variable.end = datetime.date(year, 12, 31)

    yield end
    for variable, end in ended:
        variable.end = end


def test_an_input_core_stores_nothing_for_gives_no_identifiers(ending):
    # policyengine-core ignores an input for a period after its variable
    # ends, so the simulation holds no input in that year.
    simulation = Simulation(dataset=frame(TWINS))
    ending(simulation, "hours_worked", YEAR - 3)

    simulation.set_input("hours_worked", YEAR - 2, np.array([1, 2]))

    assert set(map(tuple, identifier_inputs(simulation).values())) == {(str(YEAR),)}


def test_an_identifier_core_would_not_store_is_left_out(ending):
    # Core stores nothing for an identifier that has ended. The attempt to
    # give it ends there, since an input core ignores gives no identifiers,
    # and the other identifiers are still given.
    simulation = Simulation(dataset=frame(TWINS))
    ending(simulation, "household_id", YEAR - 3)

    simulation.set_input("hours_worked", YEAR - 2, np.array([1, 2]))

    held = identifier_inputs(simulation)
    assert held.pop("household_id") == [str(YEAR)]
    for periods in held.values():
        assert periods == [str(YEAR - 2), str(YEAR)]


def test_a_simulation_that_holds_no_identifiers_is_given_none():
    # A household situation names its people and groups but sets no
    # identifier as an input, so an input for another year gives none.
    simulation = Simulation(
        situation={
            "people": {"adult": {"age": {YEAR: 40}}},
            "benunits": {"benunit": {"members": ["adult"]}},
            "households": {"household": {"members": ["adult"]}},
        }
    )
    simulation.set_input("hours_worked", YEAR - 1, np.array([10]))

    assert identifier_inputs(simulation) == {
        identifier: [] for identifier in sorted(IDENTIFIER_VARIABLES)
    }


@pytest.mark.parametrize("descending", [False, True])
def test_a_dataset_gives_the_identifiers_for_its_own_years_only(descending):
    # As H5 files load: the identifiers are inputs in each year of the
    # dataset, and loading gives them for no other year, in whichever order
    # the dataset holds its years.
    built = Simulation(
        dataset=multi_year_frame(TWINS, "both", {YEAR}, {YEAR, YEAR + 2})
    ).dataset
    years = [YEAR + 2, YEAR] if descending else [YEAR, YEAR + 2]
    dataset = UKMultiYearDataset(datasets=[built[year] for year in years])

    simulation = Simulation(dataset=dataset)

    assert identifier_inputs(simulation) == {
        identifier: [str(YEAR), str(YEAR + 2)]
        for identifier in sorted(IDENTIFIER_VARIABLES)
    }
    for year in (YEAR, YEAR + 2):
        assert simulation.calculate("person_id", year).tolist() == [1, 2]


@TABLE_SETTINGS
@given(
    population=populations(),
    id_columns=id_columns,
    identifier_years=st.sets(st.sampled_from(YEARS), min_size=1, max_size=2),
    data_years=st.sets(st.sampled_from(YEARS), max_size=3),
    lone_years=st.sets(st.sampled_from(YEARS), max_size=1),
    month_years=st.sets(st.sampled_from(YEARS), max_size=1),
)
def test_the_export_and_the_loader_find_the_same_years(
    tax_benefit_system,
    population,
    id_columns,
    identifier_years,
    data_years,
    lone_years,
    month_years,
):
    # The export gives each identifier for the years a simulation built from
    # the frame holds it in: the dataset's years and the years only an
    # identifier column names. The loader and the export each work these out
    # from the frame's columns, so the round trip relies on them agreeing.
    # A person_id column alone names a year for every identifier; months
    # name no year in either.
    frame_ = multi_year_frame(population, id_columns, identifier_years, data_years)
    for year in sorted(lone_years):
        frame_[f"person_id__{year}"] = population.person_ids
    for year in sorted(month_years):
        frame_[f"ebr_energy_bills_credit_eligible__{year}-01"] = True

    dataset, _, identifier_inputs = dataset_from_input_dataframe(
        frame_, tax_benefit_system, YEAR
    )
    exported = with_identifiers_in_each_year(frame_, tax_benefit_system)

    held = {int(year) for year in dataset.years} | {
        int(period) for _, period, _ in identifier_inputs
    }
    assert held == set(identifier_years) | set(data_years) | set(lone_years)
    named = {split_column(column)[0] for column in frame_}
    for identifier in IDENTIFIER_VARIABLES:
        given_for = {
            int(split_column(column)[1]) for column in columns_of(exported, identifier)
        }
        assert given_for == (held if identifier in named else set())


@pytest.mark.parametrize("year", [YEAR - 2, YEAR + 2])
def test_an_export_whose_identifiers_differ_between_years_is_refused(year):
    # The export copies an identifier into the years it does not give it
    # for; that never makes columns that differ agree, so the loader still
    # refuses them.
    simulation = Simulation(dataset=frame(TWINS))
    simulation.set_input("person_id", year, np.array([1, 3]))
    exported = simulation.to_input_dataframe()

    with pytest.raises(ValueError, match="differ"):
        Simulation(dataset=exported)


@TABLE_SETTINGS
@given(population=populations(), id_columns=id_columns, data=st.data())
def test_tables_hold_the_frame_in_any_row_order(
    tax_benefit_system, population, id_columns, data
):
    order = data.draw(st.permutations(range(len(population.person_ids))))
    reordered = population.reordered(order)

    tables, other_inputs, _ = dataset_from_input_dataframe(
        frame(population, id_columns), tax_benefit_system, YEAR
    )
    reordered_tables, *_ = dataset_from_input_dataframe(
        frame(reordered, id_columns), tax_benefit_system, YEAR
    )

    # 3. Dataset.
    assert other_inputs == []
    assert tables.years == [YEAR]
    assert_tables_hold(tables[YEAR], population)
    # 4. Row order: the same benefit units and households, and the same
    # people once in the same order.
    assert_tables_hold(reordered_tables[YEAR], reordered)
    for group in GROUPS:
        pd.testing.assert_frame_equal(
            getattr(reordered_tables[YEAR], group), getattr(tables[YEAR], group)
        )
    pd.testing.assert_frame_equal(
        reordered_tables[YEAR].person.sort_values("person_id", ignore_index=True),
        tables[YEAR].person.sort_values("person_id", ignore_index=True),
    )


@TABLE_SETTINGS
@given(population=populations(), data=st.data())
def test_columns_that_name_no_variable_are_left_out(
    tax_benefit_system, population, data
):
    # 7. Exact names: a column whose name only contains a variable's name
    # changes nothing, wherever it sits and whatever it holds.
    frame_ = frame(population)
    people = len(population.person_ids)
    decoys = data.draw(
        st.lists(
            st.sampled_from(sorted(VARIABLES) + ["person_id", "household_id"]),
            min_size=1,
            max_size=4,
            unique=True,
        )
    )
    for variable in decoys:
        prefixed = data.draw(st.booleans())
        name = f"previous_{variable}" if prefixed else f"{variable}_previous"
        assert name not in tax_benefit_system.variables
        position = data.draw(st.integers(0, len(frame_.columns)))
        values = data.draw(
            st.lists(st.integers(0, 5), min_size=people, max_size=people)
        )
        frame_.insert(position, f"{name}__{YEAR}", values)

    tables, *_ = dataset_from_input_dataframe(frame_, tax_benefit_system, YEAR)
    plain, *_ = dataset_from_input_dataframe(
        frame(population), tax_benefit_system, YEAR
    )

    for entity in ("person", "benunit", "household"):
        pd.testing.assert_frame_equal(
            getattr(tables[YEAR], entity), getattr(plain[YEAR], entity)
        )


@TABLE_SETTINGS
@given(population=populations())
def test_rounded_identifiers_alone_never_merge_groups(tax_benefit_system, population):
    # A frame that names the groups only in 32-bit float columns either holds
    # every identifier exactly, and builds the same groups, or is refused.
    frame_ = frame(population, "exported").drop(
        columns=[f"{group}_id__{YEAR}" for group in GROUPS]
    )
    exact = all(
        (np.abs(population.groups[group]) < FLOAT32_EXACT_LIMIT).all()
        for group in GROUPS
    )

    if exact:
        tables, *_ = dataset_from_input_dataframe(frame_, tax_benefit_system, YEAR)
        assert_tables_hold(tables[YEAR], population)
    else:
        with pytest.raises(ValueError, match="as 32-bit floats"):
            dataset_from_input_dataframe(frame_, tax_benefit_system, YEAR)


# Each way an identifier can be written in an object column.
REPRESENTATIONS = {
    "int": int,
    "int32": np.int32,
    "int64": np.int64,
    "float64": float,
    "float32": np.float32,
}


@TABLE_SETTINGS
@given(
    population=populations(),
    id_columns=st.sampled_from(["both", "own", "person"]),
    data=st.data(),
)
def test_identifiers_of_mixed_types_never_merge_people_or_groups(
    tax_benefit_system, population, id_columns, data
):
    # 1. Each identifier is written as a Python or NumPy integer or float, in
    # object columns. The frame loads its people and groups exactly, or is
    # refused, just when an identifier it reads them from is a 32-bit float
    # that may stand for more than one whole number.
    frame_ = frame(population, id_columns)
    people = len(population.person_ids)
    group_source = "" if id_columns in ("both", "own") else "person_"
    sources = {"person_id"} | {f"{group_source}{group}_id" for group in GROUPS}
    ambiguous = False
    for column in list(frame_.columns):
        variable, _ = split_column(column)
        if variable not in IDENTIFIER_VARIABLES:
            continue
        kinds = data.draw(
            st.lists(
                st.sampled_from(sorted(REPRESENTATIONS)),
                min_size=people,
                max_size=people,
            )
        )
        written = [
            REPRESENTATIONS[kind](value)
            for kind, value in zip(kinds, frame_[column].tolist())
        ]
        frame_[column] = pd.Series(written, dtype=object)
        ambiguous |= variable in sources and any(
            kind == "float32" and abs(value) >= FLOAT32_EXACT_LIMIT
            for kind, value in zip(kinds, written)
        )

    if ambiguous:
        with pytest.raises(ValueError, match="as 32-bit floats"):
            dataset_from_input_dataframe(frame_, tax_benefit_system, YEAR)
    else:
        tables, *_ = dataset_from_input_dataframe(frame_, tax_benefit_system, YEAR)
        assert_tables_hold(tables[YEAR], population)


def legacy_build_from_dataframe(self, df: pd.DataFrame) -> None:
    """``Simulation.build_from_dataframe`` before #2266, unchanged."""

    def get_first_array(variable_name: str) -> pd.Series:
        columns = df.columns[df.columns.str.contains(variable_name + "__")]
        return df[columns[0]]

    self.build_from_ids(
        *map(
            get_first_array,
            [
                "person_id",
                "person_benunit_id",
                "person_household_id",
                "benunit_id",
                "household_id",
            ],
        )
    )
    for column in df:
        variable, time_period = column.split("__")
        if variable not in self.tax_benefit_system.variables:
            continue
        self.set_input(variable, time_period, df[column])


MONTHS = [f"{YEAR}-{month:02d}" for month in range(1, 13)]
# Monthly inputs: one whose yearly value is divided between the months not
# yet set, and one whose yearly value is given to each of them.
MONTHLY_VARIABLES = {
    "ni_class_1_employee": st.integers(0, 400).map(float),
    "ebr_energy_bills_credit_eligible": st.booleans(),
}


@st.composite
def frames_the_previous_loader_read(draw) -> pd.DataFrame:
    """Frames of single-person benefit units and households, with rows in
    order of identifier, and monthly inputs given for some months and perhaps
    the year, in any column order."""
    people = draw(st.integers(1, 4))
    person_ids = np.array(
        sorted(draw(st.sets(st.integers(1, 60), min_size=people, max_size=people)))
    )
    columns = {
        f"person_id__{YEAR}": person_ids,
        f"person_benunit_id__{YEAR}": person_ids + 100,
        f"person_household_id__{YEAR}": person_ids + 200,
        f"benunit_id__{YEAR}": person_ids + 100,
        f"household_id__{YEAR}": person_ids + 200,
    }

    def given(strategy) -> list:
        return draw(st.lists(strategy, min_size=people, max_size=people))

    inputs = {
        f"age__{YEAR}": given(st.integers(0, 90)),
        f"council_tax__{YEAR}": given(st.integers(0, 5_000).map(float)),
        f"would_claim_uc__{YEAR}": given(st.booleans()),
        f"region__{YEAR}": given(st.sampled_from(REGIONS)),
        f"age__{YEAR + 1}": given(st.integers(0, 90)),
    }
    for variable, strategy in MONTHLY_VARIABLES.items():
        months = draw(st.lists(st.sampled_from(MONTHS), max_size=4, unique=True))
        periods = months + ([str(YEAR)] if draw(st.booleans()) else [])
        for period in periods:
            inputs[f"{variable}__{period}"] = given(strategy)
    order = draw(st.permutations(sorted(inputs)))
    columns.update({column: inputs[column] for column in order})
    return pd.DataFrame(columns)


@SIMULATION_SETTINGS
@given(frame_=frames_the_previous_loader_read())
def test_frames_the_previous_loader_read_give_the_same_inputs(frame_):
    # 9. Differential against the previous loader, on the frames it read
    # correctly.
    current = Simulation(dataset=frame_)
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(
            Simulation, "build_from_dataframe", legacy_build_from_dataframe
        )
        previous = Simulation(dataset=frame_)

    for column in frame_.columns:
        variable, period = split_column(column)
        periods = [period]
        if variable in MONTHLY_VARIABLES and f"{variable}__{YEAR}" in frame_:
            # The yearly value set every month.
            periods = MONTHS
        for each in periods:
            ours = np.asarray(current.calculate(variable, each))
            theirs = np.asarray(previous.calculate(variable, each))
            assert ours.tolist() == theirs.tolist(), (variable, each)
