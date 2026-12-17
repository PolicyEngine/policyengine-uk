"""The opt-in firm projection (``policyengine_uk.data.firm_projection``).

A dataset that declares ``firm_projection`` has its firm inputs grown by
their class index in ``firm_uprating_indices.yaml``, in one multiplication
from their anchor; an undeclared firm table stays at its data-year values in
every year. Synthetic firms beside two households: no survey data.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.dataset_schema import firm_table_for_year, has_formula
from policyengine_uk.data.economic_assumptions import (
    reset_growthfactor_uprating,
    reset_uprating,
    uprating_input_fingerprint,
    uprating_input_paths,
)
from policyengine_uk.data.firm_projection import (
    firm_flat_inputs,
    firm_never_uprated_inputs,
    firm_uprating_classes,
    firm_uprating_map_version,
    index_level_path,
)
from policyengine_uk.scenarios import no_economic_assumptions
from policyengine_uk.system import system

YEAR = 2024
DECLARATION = {"data_year": YEAR, "map_version": 1}
PROJECTED_2027 = {"data_year": 2027, "map_version": 1, "source_data_year": YEAR}
PAY_SERIES = "gov.economic_assumptions.yoy_growth.uk_totals.average_earnings"
PAY_INDEX = "gov.economic_assumptions.indices.uk_totals.average_earnings"
NLW_INDEX = "gov.economic_assumptions.indices.obr.national_living_wage"
ROAD_FUEL_INDEX = "gov.economic_assumptions.indices.obr.road_fuel_volume"
GDP_INDEX = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
# float32, as a dataset stores money amounts, so the test checks the
# projection keeps the stored precision.
PAYBILL = np.array([1_000_000.0, 2_500_000.0, 333_333.3], dtype=np.float32)
TURNOVER = [5_000_000.0, 9_000_000.0, 1_000_000.0]
TURNOVER_2026 = [6_000_000.0, 10_000_000.0, 1_200_000.0]
LIST_2023 = [100_000.0, 100_000.0, 150_000.0]
LIST_2026 = [130_000.0, 90_000.0, 300_000.0]
SUPPLIES = [500_000.0, 700_000.0, 900_000.0]
FIRM_TAXES = ["firm_employer_ni", "corporation_tax", "firm_business_rates"]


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


def ratio(parameters, path, anchor, year):
    index = parameters.get_child(path)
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


# 1. The class map.


def firm_inputs() -> set:
    return {
        name
        for name, variable in system.variables.items()
        if variable.entity.key == "firm" and not has_formula(variable)
    }


def test_every_firm_input_is_in_exactly_one_class_or_list():
    listed = [
        name for spec in firm_uprating_classes().values() for name in spec["variables"]
    ]
    listed += list(firm_flat_inputs()) + list(firm_never_uprated_inputs())
    repeated = sorted({name for name in listed if listed.count(name) > 1})
    assert repeated == []
    assert set(listed) == firm_inputs()


def test_every_class_index_exists():
    for spec in firm_uprating_classes().values():
        system.parameters.get_child(spec["index"])
        system.parameters.get_child(index_level_path(spec["index"]))


def test_the_firm_indices_are_uprating_inputs():
    paths = set(uprating_input_paths())
    for spec in firm_uprating_classes().values():
        assert spec["index"] in paths
        assert index_level_path(spec["index"]) in paths


def test_the_pay_series_combines_earnings_and_population():
    growth = system.parameters.gov.economic_assumptions.yoy_growth
    for year in (2025, 2026, 2027):
        expected = (1 + growth.obr.average_earnings(year)) * (
            1 + growth.ons.population(year)
        ) - 1
        assert growth.uk_totals.average_earnings(year) == pytest.approx(expected)


# 2. No class-level uprating.


def test_no_firm_variable_has_class_level_uprating():
    uprated = [
        name
        for name, variable in system.variables.items()
        if variable.entity.key == "firm" and variable.uprating is not None
    ]
    assert uprated == []


# 3. Undeclared tables stay at their data-year values.


def test_an_undeclared_firm_table_is_the_base_in_every_year():
    table = firm_table(firm_turnover__2026=TURNOVER_2026)
    simulation = Microsimulation(dataset=dataset(table, declared=False))
    for year in simulation.dataset.years:
        assert simulation.dataset[year].firm.equals(table), year
        assert simulation.dataset[year].firm_projection is None
    # The same results as every year given the data-year table itself.
    explicit = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                dataset(table, declared=False, year=year) for year in range(2024, 2028)
            ]
        )
    )
    for year in (2025, 2027):
        for variable in FIRM_TAXES + ["firm_paybill", "firm_turnover"]:
            assert np.array_equal(
                values(simulation, variable, year), values(explicit, variable, year)
            ), (variable, year)


# 4. A declared table grows in one multiplication from the data year.


def test_the_data_year_is_unchanged(declared):
    assert declared.dataset[YEAR].firm.equals(firm_table())
    assert values(declared, "firm_paybill", YEAR).tolist() == PAYBILL.tolist()


def test_the_paybill_grows_by_one_index_ratio(declared):
    stored = declared.dataset[2026].firm["firm_paybill"].to_numpy()
    expected = PAYBILL * ratio(system.parameters, PAY_INDEX, YEAR, 2026)
    assert stored.dtype == np.float32
    assert np.array_equal(stored, expected)
    assert np.array_equal(values(declared, "firm_paybill", 2026), expected)
    # Headcount and weights stay flat; turnover grows with nominal GDP.
    assert values(declared, "firm_employees", 2026).tolist() == [30, 60, 10]
    assert values(declared, "firm_weight", 2026).tolist() == [5, 7, 11]
    turnover = np.asarray(TURNOVER) * ratio(system.parameters, GDP_INDEX, YEAR, 2026)
    assert np.array_equal(
        declared.dataset[2026].firm["firm_turnover"].to_numpy(), turnover
    )


# 5. A key in an uprated class re-anchors the variable.


def test_a_key_in_an_uprated_class_reanchors_it(keyed):
    gdp = {
        year: ratio(system.parameters, GDP_INDEX, anchor, year)
        for anchor, year in ((YEAR, 2025), (2026, 2027))
    }
    expected = {
        2024: np.asarray(TURNOVER),
        2025: np.asarray(TURNOVER) * gdp[2025],
        2026: np.asarray(TURNOVER_2026),
        2027: np.asarray(TURNOVER_2026) * gdp[2027],
    }
    for year, turnover in expected.items():
        loaded = firm_table_for_year(keyed.dataset[year].firm, year)
        assert np.array_equal(loaded["firm_turnover"].to_numpy(), turnover), year
        assert np.allclose(values(keyed, "firm_turnover", year), turnover, rtol=1e-7)
    # The key is not grown before its year.
    stored = keyed.dataset[2025].firm["firm_turnover__2026"].to_numpy()
    assert stored.tolist() == TURNOVER_2026


# 6. A keyed rateable value stays flat.


def test_a_keyed_rateable_value_stays_flat(keyed):
    for year in (2024, 2025):
        assert values(keyed, "firm_rateable_value", year).tolist() == LIST_2023
    for year in (2026, 2027, 2030):
        assert values(keyed, "firm_rateable_value", year).tolist() == LIST_2026


# 7. Disabling economic assumptions restores the anchors.


def test_reset_returns_firm_columns_to_their_anchors(keyed):
    projected = keyed.dataset.copy()
    reset_growthfactor_uprating(projected)
    base = keyed.dataset[YEAR].firm
    for year in projected.years:
        table = projected[year].firm
        for column in ("firm_paybill", "firm_turnover", "firm_turnover__2026"):
            assert np.array_equal(table[column].to_numpy(), base[column].to_numpy())
        assert projected[year].firm_projection == DECLARATION


def test_no_economic_assumptions_keeps_the_anchors():
    table = firm_table(firm_turnover__2026=TURNOVER_2026)
    simulation = Microsimulation(
        dataset=dataset(table), scenario=no_economic_assumptions
    )
    assert values(simulation, "firm_paybill", 2027).tolist() == PAYBILL.tolist()
    assert values(simulation, "firm_turnover", 2025).tolist() == TURNOVER
    assert values(simulation, "firm_turnover", 2027).tolist() == TURNOVER_2026


# 8. A reform to a firm index changes the fingerprint and the result.


def test_a_reform_to_a_firm_index_changes_the_projection(declared):
    reform = {PAY_SERIES: {"2026-01-01.2026-12-31": 0.5}}
    reformed = Microsimulation(dataset=dataset(), reform=reform)
    parameters = reformed.tax_benefit_system.parameters
    assert uprating_input_fingerprint(parameters) != uprating_input_fingerprint(
        system.parameters
    )
    expected = PAYBILL * ratio(parameters, PAY_INDEX, YEAR, 2026)
    assert np.array_equal(values(reformed, "firm_paybill", 2026), expected)
    assert not np.array_equal(expected, values(declared, "firm_paybill", 2026))


# 9. A situation is not projected.


def test_a_situation_firm_is_not_projected():
    simulation = Simulation(
        situation={
            "firms": {
                "firm": {
                    "firm_paybill": {YEAR: 1_000_000},
                    "firm_turnover": {YEAR: 5_000_000},
                }
            }
        }
    )
    assert values(simulation, "firm_paybill", 2026).tolist() == [1_000_000]
    assert values(simulation, "firm_turnover", 2026).tolist() == [5_000_000]


# 10. A supplied multi-year dataset is not projected.


def test_a_supplied_multi_year_dataset_is_not_projected():
    years = [dataset(year=year) for year in range(2024, 2028)]
    simulation = Microsimulation(dataset=UKMultiYearDataset(datasets=years))
    for year in range(2024, 2028):
        assert simulation.dataset[year].firm.equals(firm_table()), year
        assert values(simulation, "firm_paybill", year).tolist() == PAYBILL.tolist()


# 11. Stored formula outputs are dropped from projected years.


def test_a_stored_formula_output_is_dropped_from_projected_years():
    # firm_vat_taxable_turnover adds the firm's taxable supplies.
    table = firm_table(
        firm_standard_rated_supplies=SUPPLIES,
        firm_vat_taxable_turnover=[1_000_000.0, 2_000_000.0, 3_000_000.0],
    )
    simulation = Microsimulation(dataset=dataset(table))
    assert values(simulation, "firm_vat_taxable_turnover", YEAR).tolist() == [
        1_000_000,
        2_000_000,
        3_000_000,
    ]
    assert "firm_vat_taxable_turnover" not in simulation.dataset[2026].firm
    supplies = simulation.dataset[2026].firm["firm_standard_rated_supplies"]
    assert np.allclose(
        values(simulation, "firm_vat_taxable_turnover", 2026),
        supplies.to_numpy(),
        rtol=1e-7,
    )
    # Disabling economic assumptions brings the stored output back.
    projected = simulation.dataset.copy()
    reset_growthfactor_uprating(projected)
    assert projected[2026].firm["firm_vat_taxable_turnover"].tolist() == [
        1_000_000,
        2_000_000,
        3_000_000,
    ]


def test_a_keyed_formula_output_applies_from_its_year():
    table = firm_table(
        firm_standard_rated_supplies=SUPPLIES,
        firm_vat_taxable_turnover=[1_000_000.0, 2_000_000.0, 3_000_000.0],
        firm_vat_taxable_turnover__2026=[1_100_000.0, np.nan, 3_300_000.0],
    )
    simulation = Microsimulation(dataset=dataset(table))
    supplies = {
        year: simulation.dataset[year].firm["firm_standard_rated_supplies"]
        for year in (2025, 2026)
    }
    assert np.allclose(
        values(simulation, "firm_vat_taxable_turnover", 2025),
        supplies[2025].to_numpy(),
        rtol=1e-7,
    )
    assert np.allclose(
        values(simulation, "firm_vat_taxable_turnover", 2026),
        [1_100_000, supplies[2026].iloc[1], 3_300_000],
        rtol=1e-7,
    )


# 12. The declaration travels with the dataset.


def test_the_declaration_survives_save_load_and_copy(tmp_path):
    original = dataset()
    assert original.copy().firm_projection == DECLARATION
    path = tmp_path / "single.h5"
    original.save(str(path))
    assert UKSingleYearDataset(str(path)).firm_projection == DECLARATION
    # A matching caller declaration is accepted; a conflicting one is not.
    UKSingleYearDataset(str(path), firm_projection=DECLARATION)
    with pytest.raises(ValueError, match="Conflicting firm_projection"):
        UKSingleYearDataset(
            str(path), firm_projection={"data_year": 2025, "map_version": 1}
        )
    # Resaving without a declaration removes it.
    undeclared = dataset(declared=False)
    undeclared.save(str(path))
    assert UKSingleYearDataset(str(path)).firm_projection is None


def test_a_projected_year_file_matches_a_direct_run(declared, tmp_path):
    # Each year records the year its values are at, so a saved year file is
    # not grown a second time.
    assert declared.dataset[2027].firm_projection == PROJECTED_2027
    path = tmp_path / "year.h5"
    declared.dataset[2027].save(str(path))
    year_file = Microsimulation(dataset=UKSingleYearDataset(str(path)))
    for variable in FIRM_TAXES + ["firm_paybill"]:
        assert np.array_equal(
            values(year_file, variable, 2027), values(declared, variable, 2027)
        ), variable
    multi_path = tmp_path / "multi.h5"
    declared.dataset.save(str(multi_path))
    reloaded = UKMultiYearDataset(str(multi_path))
    for year in declared.dataset.years:
        assert reloaded[year].firm_projection == declared.dataset[year].firm_projection
    assert reloaded.copy()[2026].firm_projection == {
        "data_year": 2026,
        "map_version": 1,
        "source_data_year": YEAR,
    }
    supplied = Microsimulation(dataset=reloaded)
    assert np.array_equal(
        values(supplied, "firm_paybill", 2027), values(declared, "firm_paybill", 2027)
    )


def test_reset_uprating_keeps_keys_and_the_declaration(keyed):
    projected = keyed.dataset.copy()
    reset_uprating(projected)
    base = keyed.dataset[YEAR].firm
    for year in projected.years:
        assert projected[year].firm.equals(base), year
        assert projected[year].firm_projection == DECLARATION


@pytest.mark.parametrize(
    "declaration, message",
    [
        ({"data_year": 2024}, "must contain data_year and map_version"),
        ({"data_year": 2024, "map_version": 1, "year": 1}, "must contain"),
        ({"data_year": "2024", "map_version": 1}, "integer year"),
        ({"data_year": 2024, "map_version": 0}, "positive integer"),
        (
            {"data_year": 2024, "map_version": 1, "source_data_year": 2025},
            "at or before data_year",
        ),
    ],
)
def test_a_malformed_declaration_is_refused(declaration, message):
    with pytest.raises(ValueError, match=message):
        dataset().firm_projection = declaration


def test_another_map_version_is_refused():
    other = {"data_year": YEAR, "map_version": firm_uprating_map_version() + 1}
    data = UKSingleYearDataset(**households(), firm=firm_table(), fiscal_year=YEAR)
    data.firm_projection = other
    with pytest.raises(ValueError, match="map version"):
        Microsimulation(dataset=data)


# A data year before the dataset's own year is refused (C1).


def test_a_data_year_before_the_dataset_year_is_refused():
    data = dataset(year=2025)
    with pytest.raises(ValueError, match="declares firm data year 2024, before"):
        Microsimulation(dataset=data)


def test_a_data_year_after_the_dataset_year_grows_from_the_data_year():
    simulation = Microsimulation(dataset=dataset(year=2023))
    for year in (2023, 2024):
        assert values(simulation, "firm_paybill", year).tolist() == PAYBILL.tolist()
    expected = PAYBILL * ratio(system.parameters, PAY_INDEX, YEAR, 2026)
    assert np.array_equal(values(simulation, "firm_paybill", 2026), expected)
    assert simulation.dataset[2024].firm_projection == DECLARATION


def test_a_year_file_saved_without_economic_assumptions_is_refused(tmp_path):
    simulation = Microsimulation(dataset=dataset(), scenario=no_economic_assumptions)
    path = tmp_path / "flat.h5"
    simulation.dataset[2026].save(str(path))
    message = (
        "The dataset declares firm data year 2024, before its own year 2026: "
        "its firm table would hold 2024 values in 2026."
    )
    with pytest.raises(ValueError, match=message):
        Microsimulation(dataset=UKSingleYearDataset(str(path)))


# The original data year is kept (C2).


def test_the_source_data_year_survives_save_load_and_reprojection(declared, tmp_path):
    path = tmp_path / "year.h5"
    declared.dataset[2027].save(str(path))
    year_file = UKSingleYearDataset(str(path))
    assert year_file.firm_projection == PROJECTED_2027
    multi_path = tmp_path / "multi.h5"
    declared.dataset.save(str(multi_path))
    assert UKMultiYearDataset(str(multi_path))[2027].firm_projection == (PROJECTED_2027)
    reprojected = Microsimulation(dataset=year_file)
    assert reprojected.dataset[2028].firm_projection == {
        "data_year": 2028,
        "map_version": 1,
        "source_data_year": YEAR,
    }
    # Grown once more from 2027, not again from 2024: within one float32 unit
    # in the last place of the direct run.
    for year in (2028, 2030):
        np.testing.assert_allclose(
            values(reprojected, "firm_paybill", year),
            values(declared, "firm_paybill", year),
            rtol=2.4e-7,
        )
        np.testing.assert_allclose(
            values(reprojected, "firm_turnover", year),
            values(declared, "firm_turnover", year),
            rtol=2.4e-7,
        )


def test_filter_dataset_keeps_the_declaration():
    from policyengine_uk.data import filter_dataset

    simulation = Microsimulation(dataset=dataset())
    filtered = filter_dataset(simulation, 1, year=2026)
    assert filtered.firm_projection == simulation.dataset[2026].firm_projection
    assert filtered.firm_projection["source_data_year"] == YEAR


# Each class grows by its own index.


def test_low_paid_pay_and_road_fuel_grow_by_their_own_index():
    low_paid = [20_000.0, 0.0, 50_000.0]
    litres = [10_000.0, 200_000.0, 0.0]
    table = firm_table(
        firm_low_paid_paybill=low_paid,
        firm_low_paid_hours=[2_000.0, 0.0, 4_000.0],
        firm_petrol_diesel_litres=litres,
    )
    simulation = Microsimulation(dataset=dataset(table))
    stored = simulation.dataset[2026].firm
    nlw = ratio(system.parameters, NLW_INDEX, YEAR, 2026)
    road_fuel = ratio(system.parameters, ROAD_FUEL_INDEX, YEAR, 2026)
    assert nlw != road_fuel
    assert np.array_equal(
        stored["firm_low_paid_paybill"].to_numpy(), np.asarray(low_paid) * nlw
    )
    assert np.array_equal(
        stored["firm_petrol_diesel_litres"].to_numpy(), np.asarray(litres) * road_fuel
    )
    # Hours stay flat.
    assert stored["firm_low_paid_hours"].tolist() == [2_000, 0, 4_000]


def test_an_adult_block_at_the_national_living_wage_stays_compliant():
    hours = np.array([2_000.0, 1_500.0, 3_000.0])
    adult_rate = system.parameters(f"{YEAR}-04-30").gov.hmrc.minimum_wage
    adult_rate = adult_rate.non_apprentice.amounts[-1]
    assert adult_rate == 11.44
    paybill = hours * adult_rate
    table = firm_table(firm_low_paid_hours=hours, firm_low_paid_paybill=paybill)
    simulation = Microsimulation(dataset=dataset(table))
    for year in (2025, 2026, 2027):
        cost = values(simulation, "firm_minimum_wage_cost", year)
        low_paid = values(simulation, "firm_low_paid_paybill", year)
        assert (cost <= 1e-6 * low_paid).all(), (year, cost)
        assert cost.tolist() == [0, 0, 0], (year, cost)


# A reform to a growth series the pay series is built from.


def test_a_reform_to_average_earnings_regenerates_the_pay_index(declared):
    reform = {
        "gov.economic_assumptions.yoy_growth.obr.average_earnings": {
            "2026-01-01.2026-12-31": 0.2
        }
    }
    reformed = Microsimulation(dataset=dataset(), reform=reform)
    parameters = reformed.tax_benefit_system.parameters
    assert ratio(parameters, PAY_INDEX, YEAR, 2026) != ratio(
        system.parameters, PAY_INDEX, YEAR, 2026
    )
    expected = PAYBILL * ratio(parameters, PAY_INDEX, YEAR, 2026)
    assert np.array_equal(values(reformed, "firm_paybill", 2026), expected)
    assert not np.array_equal(expected, values(declared, "firm_paybill", 2026))
