"""The firm entity: a root population of its own, beside people, benefit
units and households.

A simulation built from a household situation or dataset has no firms, and
its household results are those of a simulation without the entity. A
situation's ``firms`` entry, or a dataset's firm table, gives it firms, and
reforms, branches and clones keep them.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform
from policyengine_core.simulations import SimulationBuilder

from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.model_api import YEAR as YEAR_PERIOD, Firm, Variable

YEAR = 2025
HOUSEHOLD = {
    "people": {
        "adult": {"age": {YEAR: 40}, "employment_income": {YEAR: 45_000}},
        "child": {"age": {YEAR: 5}},
    },
    "benunits": {"benunit": {"members": ["adult", "child"]}},
    "households": {"household": {"members": ["adult", "child"]}},
}
FIRMS = {
    "acme": {
        "firm_paybill": {YEAR: 1_000_000},
        "firm_input_costs": {YEAR: 250_000},
        "firm_is_bank": {YEAR: True},
    },
    "corner_shop": {
        "firm_paybill": 40_000,
        "firm_legal_form": "SOLE_TRADER",
    },
}
HOUSEHOLD_OUTPUTS = [
    "income_tax",
    "national_insurance",
    "child_benefit",
    "household_tax",
    "household_benefits",
    "household_net_income",
]


class firm_test_costs(Variable):
    """A firm aggregate (``adds``) that only the test reform adds."""

    value_type = float
    entity = Firm
    label = "Firm paybill and input costs (test only)"
    definition_period = YEAR_PERIOD
    adds = ["firm_paybill", "firm_input_costs"]


class add_firm_test_costs(Reform):
    def apply(self):
        self.add_variable(firm_test_costs)


@pytest.fixture(scope="module")
def with_firms():
    return Simulation(situation={**HOUSEHOLD, "firms": FIRMS})


def test_a_household_situation_has_no_firms():
    simulation = Simulation(situation=HOUSEHOLD)
    assert simulation.populations["firm"].count == 0
    assert simulation.firm is simulation.populations["firm"]
    assert len(simulation.calculate("firm_paybill", YEAR)) == 0


def test_firms_leave_household_results_unchanged(with_firms):
    without = Simulation(situation=HOUSEHOLD)
    for variable in HOUSEHOLD_OUTPUTS:
        assert np.array_equal(
            without.calculate(variable, YEAR), with_firms.calculate(variable, YEAR)
        ), variable


def test_a_situation_gives_firms_their_inputs(with_firms):
    firm = with_firms.populations["firm"]
    assert firm.count == 2
    assert list(firm.ids) == ["acme", "corner_shop"]
    assert with_firms.calculate("firm_paybill", YEAR).tolist() == [
        1_000_000,
        40_000,
    ]
    assert with_firms.calculate("firm_is_bank", YEAR).tolist() == [True, False]
    assert with_firms.calculate("firm_legal_form", YEAR).tolist() == [
        "COMPANY",
        "SOLE_TRADER",
    ]
    assert with_firms.calculate("firm_weight", YEAR).tolist() == [1, 1]
    assert "firm_paybill" in with_firms.input_variables


def test_the_callers_situation_is_not_changed():
    situation = {**HOUSEHOLD, "firms": FIRMS}
    Simulation(situation=situation)
    assert situation["firms"] is FIRMS


def test_a_situation_of_firms_alone_has_no_people():
    simulation = Simulation(situation={"firms": FIRMS})
    assert simulation.populations["person"].count == 0
    assert simulation.populations["household"].count == 0
    assert simulation.calculate("firm_paybill", YEAR).tolist() == [1_000_000, 40_000]


def test_a_reform_simulation_and_its_baseline_keep_firms():
    simulation = Simulation(
        situation={**HOUSEHOLD, "firms": FIRMS},
        reform={"gov.hmrc.income_tax.rates.uk[0].rate": {"2025": 0.25}},
    )
    for each in (simulation, simulation.baseline):
        assert each.populations["firm"].count == 2
        assert each.calculate("firm_paybill", YEAR).tolist() == [1_000_000, 40_000]
    assert (
        simulation.calculate("income_tax", YEAR).sum()
        > simulation.baseline.calculate("income_tax", YEAR).sum()
    )


def test_a_structural_reform_keeps_firms_and_adds_a_firm_aggregate():
    simulation = Simulation(situation={**HOUSEHOLD, "firms": FIRMS})
    simulation.apply_reform(add_firm_test_costs)
    assert simulation.populations["firm"].count == 2
    assert simulation.firm.entity is next(
        entity
        for entity in simulation.tax_benefit_system.entities
        if entity.key == "firm"
    )
    assert simulation.calculate("firm_test_costs", YEAR).tolist() == [
        1_250_000,
        40_000,
    ]
    branch = simulation.get_branch("firm_branch")
    assert branch.calculate("firm_test_costs", YEAR).tolist() == [1_250_000, 40_000]
    clone = simulation.clone()
    assert clone.calculate("firm_test_costs", YEAR).tolist() == [1_250_000, 40_000]


def test_a_branch_keeps_firms_and_its_inputs_stay_its_own(with_firms):
    branch = with_firms.get_branch("firm_inputs")
    assert branch.firm is branch.populations["firm"]
    assert branch.firm is not with_firms.firm
    branch.set_input("firm_paybill", YEAR, np.array([0.0, 0.0]))
    assert branch.calculate("firm_paybill", YEAR).tolist() == [0, 0]
    assert with_firms.calculate("firm_paybill", YEAR).tolist() == [
        1_000_000,
        40_000,
    ]


def test_a_clone_has_its_own_firms():
    simulation = Simulation(situation={**HOUSEHOLD, "firms": FIRMS})
    clone = simulation.clone()
    assert clone.firm is clone.populations["firm"]
    assert clone.firm is not simulation.firm
    assert clone.firm.simulation is clone
    clone.set_input("firm_paybill", YEAR, np.array([1.0, 2.0]))
    assert clone.calculate("firm_paybill", YEAR).tolist() == [1, 2]
    assert simulation.calculate("firm_paybill", YEAR).tolist() == [
        1_000_000,
        40_000,
    ]


def test_firm_values_do_not_map_to_people(with_firms):
    with pytest.raises(ValueError, match="a firm has no members"):
        with_firms.calculate("firm_paybill", YEAR, map_to="person")


def test_input_export_leaves_firms_out(with_firms):
    frame = with_firms.to_input_dataframe()
    assert not any(str(column).startswith("firm_") for column in frame.columns)
    assert len(frame) == 2


def tables(firm: pd.DataFrame = None) -> UKSingleYearDataset:
    """Two single-person households, and optionally firms."""
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [30, 50],
                "employment_income": [20_000.0, 60_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        # With the columns that extending a dataset to later years reads.
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [100.0, 200.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
            }
        ),
        firm=firm,
        fiscal_year=YEAR,
    )


FIRM_TABLE = pd.DataFrame(
    {
        # Not in identifier order: firms keep the order the table gives.
        "firm_id": [30, 10, 20],
        "firm_weight": [5.0, 7.0, 11.0],
        "firm_paybill": [3e6, 1e5, 2e5],
        "firm_legal_form": ["PARTNERSHIP", "COMPANY", "SOLE_TRADER"],
    }
)


def test_a_dataset_without_a_firm_table_loads_with_no_firms():
    simulation = Microsimulation(dataset=tables())
    assert simulation.populations["firm"].count == 0
    assert simulation.calculate("employment_income", YEAR).sum() == (
        100 * 20_000 + 200 * 60_000
    )


def test_a_dataset_firm_table_loads_in_its_own_order():
    simulation = Microsimulation(dataset=tables(FIRM_TABLE.copy()))
    assert simulation.populations["firm"].count == 3
    assert simulation.calculate("firm_id", YEAR).tolist() == [30, 10, 20]
    paybill = simulation.calculate("firm_paybill", YEAR)
    # Weighted by firm_weight, never by a household or person weight.
    assert paybill.weights.tolist() == [5, 7, 11]
    assert paybill.sum() == 5 * 3e6 + 7 * 1e5 + 11 * 2e5
    assert simulation.calculate("firm_legal_form", YEAR).tolist() == [
        "PARTNERSHIP",
        "COMPANY",
        "SOLE_TRADER",
    ]
    # Later years carry the firms forward.
    assert simulation.calculate("firm_paybill", YEAR + 1).tolist() == [
        3e6,
        1e5,
        2e5,
    ]


def test_a_firm_table_survives_saving(tmp_path):
    path = str(tmp_path / "with_firms.h5")
    tables(FIRM_TABLE.copy()).save(path)
    loaded = UKSingleYearDataset(file_path=path)
    pd.testing.assert_frame_equal(
        loaded.firm.reset_index(drop=True), FIRM_TABLE, check_dtype=False
    )
    without = str(tmp_path / "without_firms.h5")
    tables().save(without)
    assert UKSingleYearDataset(file_path=without).firm is None


def test_a_dataset_keeps_three_household_tables():
    dataset = tables(FIRM_TABLE.copy())
    assert dataset.table_names == ("person", "benunit", "household")
    assert len(dataset.tables) == 3
    assert dataset.copy().firm.equals(dataset.firm)


def test_a_subsample_keeps_every_firm_whole():
    """The sample draws households; firms are not members of households, so
    every firm stays, with its inputs and weight."""
    simulation = Microsimulation(dataset=tables(FIRM_TABLE.copy()))
    weights = simulation.calculate("firm_weight", YEAR).tolist()
    simulation.subsample(n=1)
    assert simulation.populations["firm"].ids.tolist() == [30, 10, 20]
    assert simulation.calculate("firm_weight", YEAR).tolist() == weights


def test_yaml_variable_inputs_give_one_firm_per_value():
    """The YAML test runner builds with core's builder: variable-only input
    gives every population, the firm's included, one record per value."""
    system = CountryTaxBenefitSystem()
    builder = SimulationBuilder()
    builder.set_default_period(YEAR)
    simulation = builder.build_from_dict(system, {"firm_paybill": [1.0, 2.0, 3.0]})
    assert simulation.populations["firm"].count == 3
    assert simulation.calculate("firm_paybill", YEAR).tolist() == [1, 2, 3]


def test_yaml_firms_block_gives_the_firms():
    """Core's builder reads a ``firms:`` block: Firm is a root entity."""
    system = CountryTaxBenefitSystem()
    builder = SimulationBuilder()
    builder.set_default_period(YEAR)
    simulation = builder.build_from_dict(
        system,
        {
            "people": {"adult": {"age": 40}},
            "firms": {"acme": {"firm_paybill": 1.0}},
        },
    )
    assert simulation.populations["firm"].count == 1
    assert simulation.calculate("firm_paybill", YEAR).tolist() == [1.0]


def test_a_firm_cannot_read_household_values_through_a_shortcut(with_firms):
    """Core treats a non-group population as people, so ``firm.household``
    would project household values onto people. Firms refuse it, in
    branches and clones too."""
    for simulation in (with_firms, with_firms.clone(), with_firms.get_branch("x")):
        with pytest.raises(AttributeError, match="no members"):
            simulation.populations["firm"].household


def test_a_multi_year_dataset_keeps_its_firm_tables(tmp_path):
    path = str(tmp_path / "multi_year.h5")
    single = tables(FIRM_TABLE.copy())
    later = tables(FIRM_TABLE.iloc[[2, 0, 1]].copy())
    later.time_period = str(YEAR + 1)
    UKMultiYearDataset(datasets=[single, later]).save(path)
    loaded = UKMultiYearDataset(file_path=path)
    assert loaded[YEAR + 1].firm["firm_id"].tolist() == [20, 30, 10]
    simulation = Microsimulation(dataset=loaded)
    # Each year's rows follow the first year's order of firms.
    assert simulation.calculate("firm_weight", YEAR + 1).tolist() == [5, 7, 11]
    without = str(tmp_path / "multi_year_without_firms.h5")
    UKMultiYearDataset(datasets=[tables()]).save(without)
    assert UKMultiYearDataset(file_path=without)[YEAR].firm is None


STATE_PENSION_SPLIT = {
    "state_pension_flat_share": {YEAR: 0},
    "state_pension_addon_weekly_base": {YEAR: 100},
    "state_pension_split_type": {YEAR: "BASIC"},
}


@pytest.mark.parametrize(
    "second, complete",
    [
        (STATE_PENSION_SPLIT, True),
        ({}, False),
        ({"state_pension_flat_share": {YEAR: 0}}, False),
    ],
    ids=["both_give_a_split", "one_gives_none", "one_gives_half"],
)
def test_a_dataset_keeps_a_state_pension_split_and_a_firm_table_apart(second, complete):
    """A situation can give both a State Pension split and firms. The person
    table keeps the split and the firm table keeps the firms' inputs,
    including the missing values of an input only one firm gives. An export
    clears the split of a person who gives none or half of one. For half of
    one it reads both tables from a copy of the simulation."""
    pensioner = {
        "age": {YEAR: 75},
        "state_pension_type": {YEAR: "BASIC"},
        "state_pension_reported": {YEAR: 5_200},
    }
    people = {
        "first": {**pensioner, **STATE_PENSION_SPLIT},
        "second": {**pensioner, **second},
    }
    members = {"members": list(people)}
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {"benunit": members},
            "households": {"household": members},
            "firms": {
                **{
                    name: {**firm, ABOVE_THRESHOLD: {YEAR: None}}
                    for name, firm in FIRMS.items()
                },
                "third": {"firm_paybill": {YEAR: 5}, ABOVE_THRESHOLD: {YEAR: 1}},
            },
        }
    )
    exported = UKSingleYearDataset.from_simulation(simulation, fiscal_year=YEAR)
    for dataset in (simulation.dataset, exported):
        assert not any(name.startswith("firm_") for name in dataset.person.columns)
        assert not any(name.startswith("state_pension") for name in dataset.firm)
        assert dataset.firm["firm_paybill"].tolist() == [1_000_000, 40_000, 5]
        assert dataset.firm[ABOVE_THRESHOLD].isna().tolist() == [True, True, False]
        assert dataset.person["state_pension_addon_weekly_base"].tolist() == [
            100,
            100 if complete else 0,
        ]
    assert exported.person["state_pension_split_type"].tolist() == [
        "BASIC",
        "BASIC" if complete else "NOT_SUPPLIED",
    ]


def test_every_export_leaves_firms_out(with_firms):
    frame = with_firms.to_input_dataframe(include_computed_variables=True)
    assert not any(str(column).startswith("firm_") for column in frame.columns)
    exported = with_firms.to_input_dict()
    assert not any(name.startswith("firm_") for name in exported)
    assert "age" in exported


def test_a_variable_only_situation_gives_one_firm_per_value():
    """As in core's builder, which the YAML runner uses."""
    simulation = Simulation(situation={"firm_paybill": [1.0, 2.0]})
    assert simulation.populations["firm"].count == 2
    assert simulation.calculate("firm_paybill", YEAR).tolist() == [1.0, 2.0]


def multi_year(first_firm, later_firm) -> UKMultiYearDataset:
    first = tables(first_firm)
    later = tables(later_firm)
    later.time_period = str(YEAR + 1)
    return UKMultiYearDataset(datasets=[first, later])


@pytest.mark.parametrize(
    "later_rows",
    [
        # A firm only in the later year.
        pd.concat(
            [
                FIRM_TABLE,
                pd.DataFrame(
                    {
                        "firm_id": [40],
                        "firm_weight": [1.0],
                        "firm_paybill": [1.0],
                        "firm_legal_form": ["COMPANY"],
                    }
                ),
            ],
            ignore_index=True,
        ),
        # A firm missing from the later year.
        FIRM_TABLE.iloc[:2],
        # The same number of firms, but a different one.
        FIRM_TABLE.assign(firm_id=[30, 10, 99]),
    ],
)
def test_a_later_year_must_give_the_first_years_firms(later_rows):
    dataset = multi_year(FIRM_TABLE.copy(), later_rows.copy())
    with pytest.raises(ValueError, match="same firms"):
        Microsimulation(dataset=dataset)


def test_a_later_year_cannot_give_firms_the_first_year_lacks():
    dataset = multi_year(None, FIRM_TABLE.copy())
    with pytest.raises(ValueError, match="first year"):
        Microsimulation(dataset=dataset)


def test_filtering_to_a_household_keeps_the_firm_table():
    from policyengine_uk.data.filter_dataset import filter_dataset

    simulation = Microsimulation(dataset=tables(FIRM_TABLE.copy()))
    filtered = filter_dataset(simulation, household_id=1, year=YEAR)
    assert len(filtered.household) == 1
    assert filtered.firm["firm_id"].tolist() == [30, 10, 20]


def test_a_firm_table_without_firm_ids_numbers_its_firms():
    simulation = Microsimulation(dataset=tables(FIRM_TABLE.drop(columns="firm_id")))
    assert simulation.calculate("firm_id", YEAR).tolist() == [0, 1, 2]
    assert simulation.calculate("firm_paybill", YEAR).tolist() == [3e6, 1e5, 2e5]
    dataset = multi_year(
        FIRM_TABLE.drop(columns="firm_id"), FIRM_TABLE.drop(columns="firm_id")
    )
    simulation = Microsimulation(dataset=dataset)
    assert simulation.calculate("firm_paybill", YEAR + 1).tolist() == [3e6, 1e5, 2e5]


def test_a_core_dataset_without_firm_ids_numbers_its_firms():
    from policyengine_uk.simulation import _core_dataset_firm_ids

    system = CountryTaxBenefitSystem()
    data = {
        "person_id": {YEAR: np.array([1, 2])},
        "firm_paybill": {YEAR: np.array([1.0, 2.0, 3.0])},
    }
    assert _core_dataset_firm_ids(data, system).tolist() == [0, 1, 2]
    assert _core_dataset_firm_ids({"person_id": data["person_id"]}, system) is None
    data["firm_id"] = {YEAR: np.array([7, 8, 9])}
    assert _core_dataset_firm_ids(data, system).tolist() == [7, 8, 9]


def test_a_firm_table_cannot_give_other_entities_variables():
    dataset = tables(FIRM_TABLE.assign(employment_income=1.0, not_a_variable=1.0))
    with pytest.raises(ValueError, match="'employment_income' \\(a person"):
        dataset.validate()
    tables(FIRM_TABLE.assign(not_a_variable=1.0)).validate()


def test_loading_rejects_a_household_variable_in_a_firm_table():
    """The explicit multi-year route too: a firm table's person variable
    would otherwise overwrite the people's values."""
    firm = FIRM_TABLE.iloc[:2].assign(employment_income=[1.0, 2.0])
    for dataset in (
        UKMultiYearDataset(datasets=[tables(firm.copy())]),
        multi_year(FIRM_TABLE.iloc[:2].copy(), firm.copy()),
        tables(firm.copy()),
    ):
        with pytest.raises(ValueError, match="'employment_income' \\(a person"):
            Microsimulation(dataset=dataset)


def test_loading_a_household_dataset_does_not_check_for_missing_values():
    """Only the firm table's columns are checked when a dataset loads."""
    dataset = tables()
    dataset.household["not_a_variable"] = np.nan
    simulation = Microsimulation(dataset=UKMultiYearDataset(datasets=[dataset]))
    assert simulation.calculate("employment_income", YEAR).sum() > 0


def test_saving_without_firms_clears_an_earlier_firm_table(tmp_path):
    path = str(tmp_path / "reused.h5")
    tables(FIRM_TABLE.copy()).save(path)
    tables().save(path)
    loaded = UKSingleYearDataset(file_path=path)
    assert loaded.firm is None
    assert Microsimulation(dataset=loaded).populations["firm"].count == 0
    several = str(tmp_path / "reused_multi_year.h5")
    multi_year(FIRM_TABLE.copy(), FIRM_TABLE.copy()).save(several)
    UKMultiYearDataset(datasets=[tables()]).save(several)
    assert UKMultiYearDataset(file_path=several)[YEAR].firm is None


def test_a_later_year_must_give_a_firm_table_when_the_first_year_does():
    dataset = multi_year(FIRM_TABLE.copy(), None)
    with pytest.raises(ValueError, match=f"no firm table for {YEAR + 1}"):
        Microsimulation(dataset=dataset)


@pytest.mark.parametrize("ids", [[30, 10, 30], [30, 30, 30]])
def test_a_firm_table_gives_each_firm_once(ids):
    repeated = FIRM_TABLE.assign(firm_id=ids)
    for dataset in (
        tables(repeated.copy()),
        UKMultiYearDataset(datasets=[tables(repeated.copy())]),
        multi_year(repeated.copy(), repeated.copy()),
        multi_year(FIRM_TABLE.copy(), repeated.copy()),
    ):
        with pytest.raises(ValueError, match="firm ids? more than once"):
            Microsimulation(dataset=dataset)


@pytest.mark.parametrize(
    "ids, message",
    [
        ([30, 10, 10 + 2**32], "same 32-bit integer"),
        ([30.0, 10.2, 10.7], "firm_id"),
    ],
)
def test_firm_ids_are_whole_and_stay_distinct_when_stored(ids, message):
    """The contract person, benefit unit and household ids meet."""
    table = FIRM_TABLE.assign(firm_id=ids)
    for dataset in (tables(table.copy()), multi_year(FIRM_TABLE.copy(), table.copy())):
        with pytest.raises(ValueError, match=message):
            Microsimulation(dataset=dataset)


def test_large_firm_ids_held_as_decimals_stay_distinct():
    """They are stored as the same ids held as integers are."""
    stored = [
        Microsimulation(dataset=tables(FIRM_TABLE.assign(firm_id=ids)))
        .calculate("firm_id", YEAR)
        .tolist()
        for ids in ([3e9, 4e9, 8.0], [3_000_000_000, 4_000_000_000, 8])
    ]
    assert stored[0] == stored[1]
    assert len(set(stored[0])) == 3


def test_a_rejected_dataset_changes_nothing():
    simulation = Microsimulation(dataset=tables(FIRM_TABLE.copy()))
    reordered = FIRM_TABLE.iloc[::-1]
    with pytest.raises(ValueError, match="same firms"):
        simulation.build_from_multi_year_dataset(
            multi_year(reordered.copy(), FIRM_TABLE.iloc[:2].copy())
        )
    assert simulation.calculate("firm_id", YEAR).tolist() == [30, 10, 20]
    assert simulation.calculate("firm_paybill", YEAR).tolist() == [3e6, 1e5, 2e5]


# A company with one employee, its only director, paid 60,000: no Employment
# Allowance, so it owes 15% x (60,000 - 5,000) = 8,250 in 2025-26.
DIRECTOR_COMPANY = {
    "firm_legal_form": "COMPANY",
    "firm_employees": 1,
    "firm_paybill": 60_000,
    "firm_is_single_director_company": True,
}
ABOVE_THRESHOLD = "firm_class_1_earnings_above_secondary_threshold"


def firm_values(simulation, variable, period=YEAR):
    return np.asarray(simulation.calculate(variable, period)).tolist()


def partly_supplied(**second) -> Simulation:
    """Two firms; the second supplies ``second``, which the first leaves to
    the formula by giving ``null`` (None)."""
    return Simulation(
        situation={
            "firms": {
                "first": {**DIRECTOR_COMPANY, **dict.fromkeys(second)},
                "second": {**DIRECTOR_COMPANY, **second},
            }
        }
    )


def test_one_firms_input_leaves_the_others_their_formula():
    simulation = partly_supplied(**{ABOVE_THRESHOLD: 55_000})
    assert firm_values(simulation, ABOVE_THRESHOLD) == [55_000, 55_000]
    assert firm_values(simulation, "firm_employer_ni") == [8_250, 8_250]
    assert firm_values(simulation, "firm_tax") == [8_250, 8_250]
    # The supplied value is used as given, not the formula's 55,000.
    simulation = partly_supplied(**{ABOVE_THRESHOLD: 40_000})
    assert firm_values(simulation, "firm_employer_ni") == [8_250, 6_000]
    # Another year runs the formula for every firm, as it does for a
    # variable supplied by them all: the paybill grown to that year by its
    # index, less the £5,000 secondary threshold.
    paybill = firm_values(simulation, "firm_paybill", YEAR + 1)
    assert paybill[0] > 60_000
    assert firm_values(simulation, ABOVE_THRESHOLD, YEAR + 1) == pytest.approx(
        [paybill[0] - 5_000] * 2
    )


def test_partly_supplied_variables_feed_each_other():
    """The second firm's supplied earnings feed its own liability, and the
    third's supplied liability replaces its formula."""
    simulation = Simulation(
        situation={
            "firms": {
                "first": {
                    **DIRECTOR_COMPANY,
                    ABOVE_THRESHOLD: None,
                    "firm_employer_ni_before_allowance": None,
                },
                "second": {
                    **DIRECTOR_COMPANY,
                    ABOVE_THRESHOLD: 40_000,
                    "firm_employer_ni_before_allowance": None,
                },
                "third": {
                    **DIRECTOR_COMPANY,
                    ABOVE_THRESHOLD: None,
                    "firm_employer_ni_before_allowance": 1_234,
                },
            }
        }
    )
    assert firm_values(simulation, "firm_employer_ni_before_allowance") == [
        8_250,
        6_000,
        1_234,
    ]
    assert firm_values(simulation, "firm_employer_ni") == [8_250, 6_000, 1_234]


def test_a_partly_supplied_value_survives_where_the_variable_does_not_apply():
    """employment_allowance is defined for eligible firms only: a supplied
    value stands, as when every firm supplies one."""
    simulation = partly_supplied(employment_allowance=500)
    assert firm_values(simulation, "employment_allowance") == [0, 500]


def test_partly_supplied_inputs_follow_reforms_clones_and_branches():
    simulation = Simulation(
        situation={
            "firms": {
                "first": {**DIRECTOR_COMPANY, ABOVE_THRESHOLD: None},
                "second": {**DIRECTOR_COMPANY, ABOVE_THRESHOLD: 40_000},
            }
        },
        reform={
            "gov.hmrc.national_insurance.class_1.employer_scale[1].threshold": {
                "2020-01-01.2035-12-31": 200
            }
        },
    )
    # 60,000 - 200 x 52 = 49,600 under the reform; 55,000 without it. The
    # supplied 40,000 stays.
    assert firm_values(simulation, ABOVE_THRESHOLD) == [49_600, 40_000]
    assert firm_values(simulation.baseline, ABOVE_THRESHOLD) == [55_000, 40_000]
    clone = simulation.clone()
    clone.set_input("firm_paybill", YEAR, np.array([70_400.0, 60_000.0]))
    assert firm_values(clone, ABOVE_THRESHOLD) == [60_000, 40_000]
    branch = simulation.get_branch("other")
    branch.set_input(ABOVE_THRESHOLD, YEAR, np.array([1.0, 2.0]))
    assert firm_values(branch, ABOVE_THRESHOLD) == [1, 2]
    assert firm_values(simulation, ABOVE_THRESHOLD) == [49_600, 40_000]
    simulation.reset_calculations()
    assert firm_values(simulation, ABOVE_THRESHOLD) == [49_600, 40_000]
    simulation.delete_arrays(ABOVE_THRESHOLD, YEAR)
    assert firm_values(simulation, ABOVE_THRESHOLD) == [49_600, 49_600]


def test_adopting_populations_brings_their_partly_supplied_inputs_only():
    """A simulation rebuilt from another's populations has that simulation's
    supplied values: none of its own earlier ones, and all of the other's."""

    def adopt(simulation, other):
        simulation.build_from_populations(other.populations)
        return firm_values(simulation, "firm_employer_ni")

    supplied = {ABOVE_THRESHOLD: 10_000}
    assert adopt(partly_supplied(**supplied), partly_supplied()) == [8_250, 8_250]
    other = partly_supplied(**supplied)
    assert adopt(partly_supplied(), other) == [8_250, 1_500]
    three = Simulation(situation={"firms": {k: dict(DIRECTOR_COMPANY) for k in "abc"}})
    assert adopt(partly_supplied(**supplied), three) == [8_250] * 3
    # The two keep separate records.
    adopter = partly_supplied()
    adopter.build_from_populations(other.populations)
    adopter.delete_arrays(ABOVE_THRESHOLD)
    assert firm_values(adopter, "firm_employer_ni") == [8_250, 8_250]
    assert firm_values(other, "firm_employer_ni") == [8_250, 1_500]


def test_a_partly_supplied_input_survives_export_and_reload(tmp_path):
    """The exported table leaves the first firm's value missing, and loading
    reads a missing value of a formula variable as not supplied."""
    dataset = partly_supplied(**{ABOVE_THRESHOLD: 40_000}).dataset
    assert dataset.firm[ABOVE_THRESHOLD].isna().tolist() == [True, False]
    table = dataset.firm.assign(firm_weight=1.0)
    household = tables(table)
    household.validate()
    path = str(tmp_path / "partly_supplied.h5")
    household.save(path)
    for source in (household, UKSingleYearDataset(file_path=path)):
        simulation = Microsimulation(dataset=source)
        assert firm_values(simulation, ABOVE_THRESHOLD) == [55_000, 40_000]
    # A true or false column with a missing value saves and loads too.
    eligible = "firm_flat_rate_scheme_eligible"
    household.firm = table.assign(**{eligible: [None, True]})
    household.validate()
    household.save(path)
    assert UKSingleYearDataset(file_path=path).firm[eligible].isna().tolist() == [
        True,
        False,
    ]
    years = UKMultiYearDataset(datasets=[household])
    years.save(path)
    simulation = Microsimulation(dataset=UKMultiYearDataset(file_path=path))
    assert simulation.calculate(eligible, YEAR).tolist()[1]
    # A plain input marks a firm that does not supply it: that firm takes the
    # default and is recorded as not supplying it, through a save and load.
    household.firm = table.assign(firm_paybill=[np.nan, 60_000.0])
    household.validate()
    household.save(path)
    for source in (household, UKSingleYearDataset(file_path=path)):
        simulation = Microsimulation(dataset=source)
        assert firm_values(simulation, "firm_paybill") == [0, 60_000]
        supplied = simulation.populations["firm"].supplied("firm_paybill", YEAR)
        assert supplied.tolist() == [False, True]
    # Its export writes NaN for that firm again, and validates: the export
    # of a firm that leaves out a plain input such as firm_weight used to be
    # refused.
    exported = UKSingleYearDataset.from_simulation(simulation, YEAR)
    assert exported.firm["firm_paybill"].isna().tolist() == [True, False]
    exported.validate()
    # firm_id has no default: every firm must give it.
    household.firm = table.assign(firm_id=[np.nan, 1.0])
    with pytest.raises(ValueError, match="'firm_id' contains NaN"):
        household.validate()


def test_deleting_a_partly_supplied_input_recalculates_what_read_it():
    """Deleting the value one firm supplied leaves every firm to the formula,
    and what was calculated from that value is calculated again, as it is
    when every firm supplied the value."""
    for first in (None, 40_000):
        simulation = Simulation(
            situation={
                "firms": {
                    "first": {**DIRECTOR_COMPANY, ABOVE_THRESHOLD: first},
                    "second": {**DIRECTOR_COMPANY, ABOVE_THRESHOLD: 40_000},
                }
            }
        )
        assert firm_values(simulation, "firm_employer_ni")[1] == 6_000
        simulation.delete_arrays(ABOVE_THRESHOLD, YEAR)
        assert firm_values(simulation, ABOVE_THRESHOLD) == [55_000, 55_000]
        assert firm_values(simulation, "firm_employer_ni") == [8_250, 8_250]


def test_a_firm_that_leaves_out_a_plain_input_takes_its_default():
    """firm_paybill has no formula: as in any core situation, a firm that
    leaves out a period another firm gives takes the default, 0."""
    firms = {
        "first": {**DIRECTOR_COMPANY, "firm_paybill": {YEAR: 60_000}},
        "second": {
            **DIRECTOR_COMPANY,
            "firm_paybill": {YEAR: 60_000, YEAR + 1: 70_000},
        },
    }
    simulation = Simulation(situation={"firms": firms})
    assert firm_values(simulation, "firm_paybill", YEAR + 1) == [0, 70_000]


def test_an_export_for_a_later_year_keeps_inputs_given_for_an_earlier_one():
    """A firm input given for 2024 alone grows by its uprating, or carries,
    to later years, so a later year's export writes that year's value, and
    the exported table gives the same results when loaded. Inputs given for
    a later year stay out of an earlier year's table."""
    simulation = Simulation(
        situation={
            "firms": {
                "acme": {
                    "firm_paybill": {2024: 1_000_000},
                    "firm_turnover": {2024: 5_000_000, 2026: 6_000_000},
                },
                "corner_shop": {
                    "firm_paybill": {2024: 40_000},
                    "firm_turnover": {2024: 90_000, 2026: 95_000},
                },
            }
        }
    )
    for year in (2025, 2026):
        exported = UKSingleYearDataset.from_simulation(simulation, fiscal_year=year)
        assert sorted(exported.firm.columns) == [
            "firm_id",
            "firm_paybill",
            "firm_turnover",
        ]
        for name in ("firm_paybill", "firm_turnover"):
            assert exported.firm[name].tolist() == firm_values(simulation, name, year)
    # The paybill grows from 2024; 2026's turnover is the one given for it.
    assert firm_values(simulation, "firm_paybill", 2025)[0] > 1_000_000
    assert firm_values(simulation, "firm_turnover", 2026) == [6_000_000, 95_000]
    # The 2025 table, loaded as 2025 data (tables() is for 2025), gives
    # 2025's results.
    exported = UKSingleYearDataset.from_simulation(simulation, fiscal_year=2025)
    loaded = Microsimulation(dataset=tables(exported.firm.assign(firm_weight=1.0)))
    for name in ("firm_paybill", "firm_turnover", "firm_vat_registered"):
        assert firm_values(loaded, name, 2025) == firm_values(simulation, name, 2025)
