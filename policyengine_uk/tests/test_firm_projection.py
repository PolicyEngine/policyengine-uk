"""Firm inputs over time (``policyengine_uk.data.firm_projection``).

Firm inputs declare their ``uprating``, and policyengine-core grows each one
from its latest earlier input, as it does household inputs past the
projection horizon. A dataset that declares ``firm_projection`` loads its firm
table once, for its data year; a column ``<variable>__<YYYY>`` is the input
for YYYY. Synthetic firms beside two households: no survey data.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import uprating_input_paths
from policyengine_uk.data.filter_dataset import filter_dataset
from policyengine_uk.data.firm_projection import (
    FIRM_INPUTS_HELD_FLAT,
    FIRM_INPUTS_NEVER_UPRATED,
    FIRM_UPRATING_VERSION,
)
from policyengine_uk.system import system
from policyengine_uk.utils.supplied_inputs import firm_input_mask

YEAR = 2024
DECLARATION = {"data_year": YEAR, "map_version": FIRM_UPRATING_VERSION}
INDICES = "gov.economic_assumptions.indices."
PAYBILL = [1_000_000.0, 2_500_000.0, 333_333.0]
TURNOVER = [5_000_000.0, 9_000_000.0, 1_000_000.0]
TURNOVER_2026 = [6_000_000.0, 10_000_000.0, 1_200_000.0]
LIST_2023 = [100_000.0, 100_000.0, 150_000.0]
LIST_2026 = [130_000.0, 90_000.0, 300_000.0]
SUPPLIES = [500_000.0, 700_000.0, 900_000.0]
FIRM_TAXES = ["firm_employer_ni", "corporation_tax", "firm_business_rates"]

# The index each firm input grows by, for FIRM_UPRATING_VERSION. Changing an
# input's uprating changes how declared data are projected: raise the version
# with this table.
UPRATING = {
    **dict.fromkeys(
        (
            "firm_class_1a_benefits",
            "firm_off_payroll_deemed_payments",
            "firm_paybill",
            "firm_paybill_above_auto_enrolment_upper_limit",
            "firm_paybill_below_auto_enrolment_earnings_trigger",
            "firm_paybill_below_secondary_threshold",
            "firm_psa_chargeable_earnings",
            "firm_psa_income_tax",
            "firm_rd_staff_paye_nic",
            "firm_relevant_paye_nic_liabilities",
            "firm_special_tax_site_paybill",
            "firm_termination_awards",
            "firm_zero_rated_class_1_earnings",
        ),
        "uk_totals.average_earnings",
    ),
    **dict.fromkeys(
        (
            "firm_low_paid_18_to_20_paybill",
            "firm_low_paid_apprentice_paybill",
            "firm_low_paid_paybill",
            "firm_low_paid_under_18_paybill",
        ),
        "obr.national_living_wage",
    ),
    "firm_petrol_diesel_litres": "obr.road_fuel_volume",
    # Per-employee weekly pay, with average earnings per head.
    **dict.fromkeys(
        (
            "firm_protective_award_weekly_pay",
            "firm_sap_normal_weekly_earnings",
            "firm_shpp_normal_weekly_earnings",
            "firm_smp_normal_weekly_earnings",
            "firm_sncp_normal_weekly_earnings",
            "firm_spbp_normal_weekly_earnings",
            "firm_spp_normal_weekly_earnings",
            "firm_ssp_normal_weekly_earnings",
            "firm_ssp_normal_weekly_earnings_below_lower_earnings_limit",
        ),
        "obr.average_earnings",
    ),
}


def households() -> dict:
    return dict(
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
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1_000.0, 1_500.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
            }
        ),
    )


def firm_table(**columns) -> pd.DataFrame:
    firm = {
        "firm_id": [1, 2, 3],
        "firm_weight": [5.0, 7.0, 11.0],
        "firm_region": ["WEST_MIDLANDS"] * 3,
        "firm_employees": [30, 60, 10],
        "firm_paybill": PAYBILL,
        "firm_turnover": TURNOVER,
        "firm_taxable_trading_profit": [400_000.0, 900_000.0, 60_000.0],
        "firm_rateable_value": LIST_2023,
    }
    firm.update(columns)
    return pd.DataFrame(firm)


def dataset(firm=None, declared=True, year=YEAR) -> UKSingleYearDataset:
    return UKSingleYearDataset(
        **households(),
        firm=firm_table() if firm is None else firm,
        fiscal_year=year,
        firm_projection=DECLARATION if declared else None,
    )


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year))


def ratio(path, anchor, year, parameters=system.parameters):
    index = parameters.get_child(INDICES + path)
    return float(index(f"{year}-01-01") / index(f"{anchor}-01-01"))


@pytest.fixture(scope="module")
def declared():
    return Microsimulation(dataset=dataset())


@pytest.fixture(scope="module")
def keyed():
    table = firm_table(
        firm_turnover__2026=TURNOVER_2026,
        firm_rateable_value__2026=LIST_2026,
    )
    return Microsimulation(dataset=dataset(table))


# 1. The firm inputs' uprating.


def test_the_firm_inputs_uprating_is_the_pinned_version():
    declared = {
        name: variable.uprating.removeprefix(INDICES)
        for name, variable in system.variables.items()
        if variable.entity.key == "firm" and variable.uprating is not None
    }
    gdp = {
        name for name, index in declared.items() if index == "uk_totals.per_capita_gdp"
    }
    assert {name: declared[name] for name in UPRATING} == UPRATING
    assert set(declared) == set(UPRATING) | gdp
    assert len(gdp) == 45
    assert FIRM_UPRATING_VERSION == 1


def firm_inputs() -> set:
    return {
        name
        for name, variable in system.variables.items()
        if variable.entity.key == "firm"
        and not (variable.formulas or variable.adds or variable.subtracts)
    }


def test_every_firm_input_grows_or_is_listed_flat_or_never():
    # A new firm input must take an index or a list, so none is left flat by
    # accident.
    uprated = {name for name in firm_inputs() if system.variables[name].uprating}
    listed = [*FIRM_INPUTS_HELD_FLAT, *FIRM_INPUTS_NEVER_UPRATED]
    assert len(listed) == len(set(listed))
    assert not uprated & set(listed)
    assert uprated | set(listed) == firm_inputs()
    assert {"firm_weight", "firm_employees"} <= FIRM_INPUTS_NEVER_UPRATED
    assert "firm_rateable_value" in FIRM_INPUTS_NEVER_UPRATED


def test_only_firm_inputs_declare_uprating():
    for name, variable in system.variables.items():
        if variable.entity.key == "firm" and variable.uprating is not None:
            assert not variable.formulas, name
            assert not variable.adds and not variable.subtracts, name
            system.parameters.get_child(variable.uprating)


def test_the_pay_series_combines_earnings_and_population():
    growth = system.parameters.gov.economic_assumptions.yoy_growth
    for year in (2025, 2026, 2027):
        expected = (1 + growth.obr.average_earnings(year)) * (
            1 + growth.ons.population(year)
        ) - 1
        assert growth.uk_totals.average_earnings(year) == pytest.approx(expected)


def test_firm_indices_are_not_household_table_uprating():
    # Core grows firm inputs at run time; the household tables never hold them.
    assert INDICES + "uk_totals.average_earnings" not in uprating_input_paths()


# 2. An undeclared table loads for every year.


def test_an_undeclared_table_gives_every_year_its_own_values():
    simulation = Microsimulation(dataset=dataset(declared=False))
    for year in (YEAR, 2026, 2028):
        assert values(simulation, "firm_paybill", year).tolist() == PAYBILL
        assert values(simulation, "firm_turnover", year).tolist() == TURNOVER


def test_a_keyed_column_needs_a_declaration():
    table = firm_table(firm_turnover__2026=TURNOVER_2026)
    with pytest.raises(ValueError, match="does not declare"):
        Microsimulation(dataset=dataset(table, declared=False))


@pytest.mark.parametrize(
    "column, message",
    [
        ("firm_turnoverr__2026", "names no firm variable"),
        ("employment_income__2026", "names no firm variable"),
        ("firm_turnover__soon", "names no period"),
    ],
)
def test_a_keyed_column_that_cannot_load_is_refused(column, message):
    table = firm_table(**{column: TURNOVER_2026})
    with pytest.raises(ValueError, match=message):
        Microsimulation(dataset=dataset(table))


# 3. A declared table loads once and grows by each input's index.


def test_the_data_year_is_as_given(declared):
    assert values(declared, "firm_paybill", YEAR).tolist() == PAYBILL
    assert values(declared, "firm_turnover", YEAR).tolist() == TURNOVER


def test_inputs_grow_by_their_index_and_counts_stay_flat(declared):
    for year in (2026, 2029):
        paybill = np.asarray(PAYBILL) * ratio("uk_totals.average_earnings", YEAR, year)
        turnover = np.asarray(TURNOVER) * ratio("uk_totals.per_capita_gdp", YEAR, year)
        assert np.allclose(values(declared, "firm_paybill", year), paybill, rtol=1e-6)
        assert np.allclose(values(declared, "firm_turnover", year), turnover, rtol=1e-6)
        assert values(declared, "firm_employees", year).tolist() == [30, 60, 10]
        assert values(declared, "firm_weight", year).tolist() == [5, 7, 11]
        assert values(declared, "firm_rateable_value", year).tolist() == LIST_2023
    assert ratio("uk_totals.average_earnings", YEAR, 2026) > 1


def test_flat_indices_give_the_same_answers_as_every_year_loaded():
    reform = {
        "gov.economic_assumptions.yoy_growth." + path: {"2000-01-01.2100-12-31": 0.0}
        for path in (
            "uk_totals.average_earnings",
            "uk_totals.per_capita_gdp",
            "obr.national_living_wage",
            "obr.road_fuel_volume",
        )
    }
    once = Microsimulation(dataset=dataset(), reform=reform)
    every = Microsimulation(dataset=dataset(declared=False), reform=reform)
    for year in (2025, 2027):
        for variable in FIRM_TAXES + ["firm_paybill", "firm_turnover"]:
            assert np.allclose(
                values(once, variable, year), values(every, variable, year)
            ), (variable, year)


def test_values_grown_from_the_data_rest_on_supplied_data(declared):
    for year in (YEAR, 2027):
        assert firm_input_mask(declared, "firm_paybill", year).all()
    exact = firm_input_mask(declared, "firm_paybill", 2027, follow_inputs=False)
    assert not exact.any()


# 4. A keyed column is the input for its year.


def test_a_keyed_value_holds_from_its_year_and_grows_from_there(keyed):
    gdp = "uk_totals.per_capita_gdp"
    expected = {
        2024: np.asarray(TURNOVER),
        2025: np.asarray(TURNOVER) * ratio(gdp, YEAR, 2025),
        2026: np.asarray(TURNOVER_2026),
        2027: np.asarray(TURNOVER_2026) * ratio(gdp, 2026, 2027),
    }
    for year, turnover in expected.items():
        assert np.allclose(values(keyed, "firm_turnover", year), turnover, rtol=1e-6)


def test_a_keyed_rateable_value_stays_flat(keyed):
    for year in (2024, 2025):
        assert values(keyed, "firm_rateable_value", year).tolist() == LIST_2023
    for year in (2026, 2027, 2030):
        assert values(keyed, "firm_rateable_value", year).tolist() == LIST_2026


# 5. A situation's firm inputs grow the same way.


def test_a_situation_firm_input_grows_by_its_index():
    simulation = Simulation(
        situation={
            "firms": {
                "firm": {
                    "firm_paybill": {YEAR: 1_000_000},
                    "firm_employees": {YEAR: 20},
                }
            }
        }
    )
    expected = 1_000_000 * ratio("uk_totals.average_earnings", YEAR, 2026)
    assert values(simulation, "firm_paybill", 2026) == pytest.approx([expected])
    assert values(simulation, "firm_employees", 2026).tolist() == [20]


# 6. The declaration is kept, checked and exported.


def test_the_declaration_survives_save_load_copy_and_filter(tmp_path):
    original = dataset(firm_table(firm_turnover__2026=TURNOVER_2026))
    path = tmp_path / "firms.h5"
    original.save(str(path))
    loaded = UKSingleYearDataset(str(path))
    for copy in (loaded, loaded.copy(), original.copy()):
        assert copy.firm_projection == DECLARATION
        assert copy.firm["firm_turnover__2026"].tolist() == TURNOVER_2026
    filtered = filter_dataset(
        Microsimulation(dataset=original), household_id=1, year=YEAR
    )
    assert filtered.firm_projection == DECLARATION


@pytest.mark.parametrize(
    "declaration, message",
    [
        ({"data_year": YEAR}, "must contain"),
        ({"data_year": "2024", "map_version": 1}, "integer year"),
        ({"data_year": YEAR, "map_version": 0}, "positive integer"),
        ({"data_year": YEAR, "map_version": 2}, "Rebuild the dataset"),
    ],
)
def test_a_malformed_declaration_is_refused(declaration, message):
    with pytest.raises(ValueError, match=message):
        UKSingleYearDataset(
            **households(),
            firm=firm_table(),
            fiscal_year=YEAR,
            firm_projection=declaration,
        )


@pytest.mark.parametrize("data_year", [2019, 2026])
def test_a_data_year_other_than_the_first_is_refused(data_year):
    # Before the data year a table that loads once would give defaults.
    table = dataset()
    table.firm_projection = {"data_year": data_year, "map_version": 1}
    with pytest.raises(ValueError, match="first year is 2024"):
        Microsimulation(dataset=table)


def test_a_multi_year_dataset_starting_after_the_data_year_is_refused():
    years = [dataset(year=year) for year in (YEAR + 1, YEAR + 2)]
    with pytest.raises(ValueError, match="for 2024, but its first year is 2025"):
        Microsimulation(dataset=UKMultiYearDataset(datasets=years))


def test_a_reform_to_average_earnings_reaches_firm_pay(declared):
    reform = {
        "gov.economic_assumptions.yoy_growth.obr.average_earnings": {
            "2026-01-01.2026-12-31": 0.5
        }
    }
    reformed = Microsimulation(dataset=dataset(), reform=reform)
    parameters = reformed.tax_benefit_system.parameters
    expected = np.asarray(PAYBILL) * ratio(
        "uk_totals.average_earnings", YEAR, 2026, parameters
    )
    assert np.allclose(values(reformed, "firm_paybill", 2026), expected, rtol=1e-6)
    assert (
        values(reformed, "firm_paybill", 2026)[0]
        > 1.4 * values(declared, "firm_paybill", 2025)[0]
    )
    assert values(reformed, "firm_turnover", 2026).tolist() == pytest.approx(
        values(declared, "firm_turnover", 2026).tolist()
    )


def test_a_subsample_keeps_the_declaration_and_the_grown_values():
    simulation = Microsimulation(
        dataset=dataset(firm_table(firm_turnover__2026=TURNOVER_2026))
    )
    before = [values(simulation, "firm_turnover", year) for year in (2025, 2027)]
    simulation.subsample(n=1, seed=0)
    after = [values(simulation, "firm_turnover", year) for year in (2025, 2027)]
    assert all(np.array_equal(a, b) for a, b in zip(before, after))
    exported = UKSingleYearDataset.from_simulation(simulation, fiscal_year=2025)
    assert exported.firm_projection == {
        "data_year": 2025,
        "map_version": 1,
        "source_data_year": YEAR,
    }


def test_a_projected_export_reloads_to_the_same_values(declared):
    exported = UKSingleYearDataset.from_simulation(declared, fiscal_year=2027)
    assert exported.firm_projection == {
        "data_year": 2027,
        "map_version": 1,
        "source_data_year": YEAR,
    }
    reloaded = Microsimulation(dataset=exported)
    for year in (2027, 2029):
        for variable in FIRM_TAXES + ["firm_paybill", "firm_turnover"]:
            assert np.allclose(
                values(reloaded, variable, year),
                values(declared, variable, year),
                rtol=1e-6,
            ), (variable, year)


def test_a_multi_year_dataset_of_declared_years_loads_the_data_year_only():
    years = [dataset(year=year) for year in range(YEAR, YEAR + 3)]
    simulation = Microsimulation(dataset=UKMultiYearDataset(datasets=years))
    grown = np.asarray(PAYBILL) * ratio("uk_totals.average_earnings", YEAR, 2026)
    assert np.allclose(values(simulation, "firm_paybill", 2026), grown, rtol=1e-6)


def test_no_economic_assumptions_keeps_firm_inputs_flat():
    from policyengine_uk.scenarios import no_economic_assumptions

    simulation = Microsimulation(dataset=dataset(), scenario=no_economic_assumptions)
    assert values(simulation, "firm_paybill", 2027).tolist() == PAYBILL
    assert values(simulation, "firm_turnover", 2027).tolist() == TURNOVER


# Ported from #3143 and #3146, under load-once.


def test_the_latest_key_at_or_before_the_year_applies(keyed):
    table = firm_table(
        firm_rateable_value__2025=[110_000.0, 110_000.0, 160_000.0],
        firm_rateable_value__2026=LIST_2026,
    )
    simulation = Microsimulation(dataset=dataset(table))
    expected = {
        2024: LIST_2023,
        2025: [110_000, 110_000, 160_000],
        2026: LIST_2026,
        2028: LIST_2026,
    }
    for year, rateable_values in expected.items():
        assert values(simulation, "firm_rateable_value", year).tolist() == (
            rateable_values
        )


def test_a_keyed_input_must_give_every_firm_a_value():
    # A firm left missing would take 0 from 2026 on, not its 2024 list value.
    table = firm_table(firm_rateable_value__2026=[130_000.0, np.nan, 300_000.0])
    with pytest.raises(ValueError, match="leaves firms missing"):
        Microsimulation(dataset=dataset(table))


def test_other_columns_naming_no_variable_are_skipped():
    simulation = Microsimulation(dataset=dataset(firm_table(firm_notes=["a"] * 3)))
    assert values(simulation, "firm_paybill", YEAR).tolist() == PAYBILL


def test_a_stored_formula_output_holds_for_its_year_only():
    # firm_vat_taxable_turnover adds the firm's taxable supplies. A stored
    # value, or a keyed one, is that year's; other years run the formula, and
    # a missing keyed value runs it for that firm.
    table = firm_table(
        firm_standard_rated_supplies=SUPPLIES,
        firm_vat_taxable_turnover=[1_000_000.0, 2_000_000.0, 3_000_000.0],
        firm_vat_taxable_turnover__2026=[1_100_000.0, np.nan, 3_300_000.0],
    )
    simulation = Microsimulation(dataset=dataset(table))
    assert values(simulation, "firm_vat_taxable_turnover", YEAR).tolist() == [
        1_000_000,
        2_000_000,
        3_000_000,
    ]
    for year in (2025, 2027):
        assert np.allclose(
            values(simulation, "firm_vat_taxable_turnover", year),
            values(simulation, "firm_standard_rated_supplies", year),
        ), year
    supplies = values(simulation, "firm_standard_rated_supplies", 2026)
    assert np.allclose(
        values(simulation, "firm_vat_taxable_turnover", 2026),
        [1_100_000, supplies[1], 3_300_000],
    )


def test_low_paid_pay_road_fuel_and_weekly_pay_grow_by_their_own_index():
    low_paid = [20_000.0, 0.0, 50_000.0]
    litres = [10_000.0, 200_000.0, 0.0]
    weekly = [500.0, 600.0, 700.0]
    table = firm_table(
        firm_low_paid_paybill=low_paid,
        firm_low_paid_hours=[2_000.0, 0.0, 4_000.0],
        firm_petrol_diesel_litres=litres,
        firm_ssp_normal_weekly_earnings=weekly,
        firm_ssp_weeks=[10.0, 20.0, 0.0],
    )
    simulation = Microsimulation(dataset=dataset(table))
    for variable, base, path in (
        ("firm_low_paid_paybill", low_paid, "obr.national_living_wage"),
        ("firm_petrol_diesel_litres", litres, "obr.road_fuel_volume"),
        ("firm_ssp_normal_weekly_earnings", weekly, "obr.average_earnings"),
    ):
        expected = np.asarray(base) * ratio(path, YEAR, 2026)
        assert np.allclose(values(simulation, variable, 2026), expected), variable
    assert ratio("obr.national_living_wage", YEAR, 2026) != ratio(
        "obr.road_fuel_volume", YEAR, 2026
    )
    # Per head grows less than the total paybill, by population.
    assert ratio("obr.average_earnings", YEAR, 2026) < ratio(
        "uk_totals.average_earnings", YEAR, 2026
    )
    # Hours and employee-weeks stay flat.
    assert values(simulation, "firm_low_paid_hours", 2026).tolist() == [2_000, 0, 4_000]
    assert values(simulation, "firm_ssp_weeks", 2026).tolist() == [10, 20, 0]


def test_an_adult_block_at_the_national_living_wage_stays_compliant():
    hours = np.array([2_000.0, 1_500.0, 3_000.0])
    adult_rate = system.parameters(f"{YEAR}-04-30").gov.hmrc.minimum_wage
    adult_rate = adult_rate.non_apprentice.amounts[-1]
    assert adult_rate == 11.44
    table = firm_table(
        firm_low_paid_hours=hours, firm_low_paid_paybill=hours * adult_rate
    )
    simulation = Microsimulation(dataset=dataset(table))
    for year in (2025, 2026, 2027):
        cost = values(simulation, "firm_minimum_wage_cost", year)
        assert cost.tolist() == [0, 0, 0], (year, cost)


def test_the_source_data_year_survives_export_save_and_reprojection(declared, tmp_path):
    exported = UKSingleYearDataset.from_simulation(declared, fiscal_year=2027)
    declaration = {"data_year": 2027, "map_version": 1, "source_data_year": YEAR}
    assert exported.firm_projection == declaration
    path = tmp_path / "year.h5"
    exported.save(str(path))
    year_file = UKSingleYearDataset(str(path))
    assert year_file.firm_projection == declaration
    reprojected = Microsimulation(dataset=year_file)
    again = UKSingleYearDataset.from_simulation(reprojected, fiscal_year=2028)
    assert again.firm_projection["source_data_year"] == YEAR
    # Grown from 2027 once, not again from 2024.
    for year in (2028, 2030):
        for variable in ("firm_paybill", "firm_turnover"):
            np.testing.assert_allclose(
                values(reprojected, variable, year),
                values(declared, variable, year),
                rtol=2.4e-7,
            )


def test_a_source_data_year_after_the_data_year_is_refused():
    with pytest.raises(ValueError, match="no later than data_year"):
        UKSingleYearDataset(
            **households(),
            firm=firm_table(),
            fiscal_year=YEAR,
            firm_projection={**DECLARATION, "source_data_year": YEAR + 1},
        )


NEW_FIRMS = {
    "firms": {"firm": {"firm_paybill": {2026: 1_000_000}, "firm_employees": {2026: 20}}}
}


def export(simulation, year):
    return UKSingleYearDataset.from_simulation(simulation, fiscal_year=year)


@pytest.mark.parametrize("kind", [Simulation, Microsimulation])
def test_a_new_source_drops_the_previous_declaration(kind):
    # The declaration belongs to the dataset that made it, not to firms a
    # situation later puts in its place.
    simulation = kind(dataset=dataset())
    simulation.build_from_situation(NEW_FIRMS)
    fresh = Simulation(situation=NEW_FIRMS)
    assert simulation.dataset.firm_projection is None
    for year in (2026, 2028):
        rebuilt, new = export(simulation, year), export(fresh, year)
        assert rebuilt.firm_projection is None
        pd.testing.assert_frame_equal(rebuilt.firm, new.firm)


def test_a_clone_keeps_the_declaration_and_a_rebuilt_clone_drops_its_own():
    original = Simulation(dataset=dataset())
    declaration = {"data_year": 2026, "map_version": 1, "source_data_year": YEAR}
    assert export(original.clone(), 2026).firm_projection == declaration
    rebuilt = original.clone()
    rebuilt.build_from_situation(NEW_FIRMS)
    assert export(rebuilt, 2026).firm_projection is None
    assert export(original, 2026).firm_projection == declaration
    branch = original.get_branch("reform")
    assert export(branch, 2026).firm_projection == declaration


def test_the_declaration_follows_adopted_firms():
    declared = Simulation(dataset=dataset())
    situation = Simulation(situation=NEW_FIRMS)
    # The declared simulation takes the situation's firms, and its own
    # declaration goes with its firms.
    took_new = Simulation(dataset=dataset())
    took_new.build_from_populations(situation.populations)
    assert export(took_new, 2028).firm_projection is None
    pd.testing.assert_frame_equal(
        export(took_new, 2028).firm, export(situation, 2028).firm
    )
    # A situation simulation that takes the declared firms takes their
    # declaration too.
    took_declared = Simulation(situation=NEW_FIRMS)
    took_declared.build_from_populations(declared.populations)
    assert (
        export(took_declared, 2028).firm_projection
        == export(declared, 2028).firm_projection
        == {"data_year": 2028, "map_version": 1, "source_data_year": YEAR}
    )


def test_expected_income_next_year_applies_to_its_own_year_only():
    # A continuing member over the 230,000 leaving limit stays in on expected
    # income of at most 191,500, for the year it is given, not later years.
    flat_rate = dict(
        firm_flat_rate_scheme_continuing_member=[True] * 3,
        firm_standard_rated_supplies=[200_000.0] * 3,
    )
    expected = [150_000.0] * 3
    base = firm_table(**flat_rate, firm_flat_rate_expected_income_next_year=expected)
    simulation = Microsimulation(dataset=dataset(base))
    keyed = Microsimulation(
        dataset=dataset(
            firm_table(
                **flat_rate,
                firm_flat_rate_expected_income_next_year=expected,
                firm_flat_rate_expected_income_next_year__2025=expected,
            )
        )
    )
    variable = "firm_flat_rate_scheme_eligible"
    assert values(simulation, variable, YEAR).tolist() == [True] * 3
    assert values(simulation, variable, 2025).tolist() == [False] * 3
    assert values(keyed, variable, 2025).tolist() == [True] * 3
