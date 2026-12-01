import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import apply_uprating
from policyengine_uk.scenarios import no_economic_assumptions
from policyengine_uk.system import system


ADDITIVE_ISA = {"version": 1, "representation": "additive", "projection": "additive"}
INPUTS_BY_ENTITY = {
    "person": (
        "employment_income_before_lsr",
        "self_employment_income",
        "savings_interest_income",
        "capital_gains_before_response",
    ),
    "benunit": ("benunit_reported_capital",),
    "household": (
        "household_weight",
        "rail_usage",
        "main_residence_value",
        "food_and_non_alcoholic_beverages_consumption",
        "housing_service_charges",
    ),
}
UPRATED_INPUTS = [
    (entity, variable)
    for entity, variables in INPUTS_BY_ENTITY.items()
    for variable in variables
]


def make_snapshot(year, person_inputs=None, household_inputs=None, ids=(1,)):
    person_ids = np.array(ids)
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": person_ids,
                "person_benunit_id": person_ids + 100,
                "person_household_id": person_ids + 200,
                **(person_inputs or {}),
            }
        ),
        benunit=pd.DataFrame({"benunit_id": person_ids + 100}),
        household=pd.DataFrame(
            {"household_id": person_ids + 200, **(household_inputs or {})}
        ),
        fiscal_year=year,
        isa_income_contract=ADDITIVE_ISA,
    )


@pytest.fixture
def dataset():
    households = np.arange(1, 21)

    def snapshot(year, earnings, rent):
        sample = make_snapshot(
            year,
            {
                "age": np.full(20, 45),
                "employment_income_before_lsr": earnings + households * 500,
                "self_employment_income": households * 50.0,
                "savings_interest_income": households * 40.0,
                "capital_gains_before_response": households * 80.0,
            },
            {
                "region": "LONDON",
                "tenure_type": "RENT_PRIVATELY",
                "rent": rent + households * 60.0,
                "council_tax": 0.0,
                "household_weight": 1 + households / 10,
                "rail_usage": households * 12.0,
                "main_residence_value": households * 20_000.0,
                "food_and_non_alcoholic_beverages_consumption": households * 140.0,
                "housing_service_charges": households * 30.0,
            },
            ids=households,
        )
        sample.benunit["benunit_reported_capital"] = households * 500.0
        return sample

    earlier = snapshot(2025, 23_000.0, 8_000.0)
    later = snapshot(2026, 31_000.0, 9_000.0)
    later.person.loc[0, "employment_income_before_lsr"] = 0.0
    return UKMultiYearDataset(datasets=[earlier, later])


def index_ratio(simulation, variable, source_year, target_year):
    path = simulation.tax_benefit_system.variables[variable].uprating
    index = simulation.tax_benefit_system.parameters.get_child(path)
    return index(f"{target_year}-01-01") / index(f"{source_year}-01-01")


def test_year_lookup_returns_only_stored_snapshots(dataset):
    assert dataset.years == [2025, 2026]
    assert dataset.time_period == 2025
    for year in dataset.years:
        assert dataset.get_year(year) is dataset[year]
        assert dataset[year].time_period == str(year)
    with pytest.raises(ValueError, match="No dataset found for year 2027"):
        dataset.get_year(2027)


@pytest.mark.filterwarnings("ignore::tables.NaturalNameWarning")
def test_h5_round_trip_preserves_tables_labels_and_isa_metadata(dataset, tmp_path):
    path = tmp_path / "snapshots.h5"
    dataset.save(path)
    restored = UKMultiYearDataset(file_path=path)

    assert restored.years == dataset.years
    assert restored.isa_income_contract == dataset.isa_income_contract
    arrays = restored.load()
    for year in restored.years:
        assert restored[year].time_period == str(year)
        for name in restored[year].table_names:
            table = getattr(dataset[year], name)
            pd.testing.assert_frame_equal(getattr(restored[year], name), table)
            for variable in table:
                np.testing.assert_array_equal(arrays[variable][year], table[variable])

    simulation = Microsimulation(dataset=path)
    np.testing.assert_array_equal(
        np.asarray(simulation.calculate("employment_income_before_lsr", 2026)),
        dataset[2026].person["employment_income_before_lsr"],
    )


def test_reset_uprating_copies_the_earliest_tables_and_keeps_fiscal_years(dataset):
    third = dataset[2026].copy()
    third.time_period = "2027"
    dataset = UKMultiYearDataset(datasets=[dataset[2025], dataset[2026], third])

    dataset.reset_uprating()

    assert dataset.years == [2025, 2026, 2027]
    for year in (2026, 2027):
        assert dataset[year].time_period == str(year)
        for name in dataset[year].table_names:
            original = getattr(dataset[2025], name)
            copied = getattr(dataset[year], name)
            pd.testing.assert_frame_equal(copied, original)
            copied.iloc[0, 0] = -year
            assert original.iloc[0, 0] != -year


@pytest.fixture
def microsimulation(dataset):
    return Microsimulation(dataset=dataset)


@pytest.mark.parametrize(("entity", "variable"), UPRATED_INPUTS)
def test_microsimulation_projects_each_input_by_its_declared_index(
    dataset, microsimulation, entity, variable
):
    for year in dataset.years:
        expected = getattr(dataset[year], entity)[variable]
        np.testing.assert_allclose(
            np.asarray(microsimulation.calculate(variable, year)), expected, rtol=1e-7
        )

    base = getattr(dataset[2026], entity)[variable].to_numpy()
    for year in range(2027, 2031):
        expected = base * index_ratio(microsimulation, variable, 2026, year)
        np.testing.assert_allclose(
            np.asarray(microsimulation.calculate(variable, year)), expected, rtol=2e-7
        )


def test_later_input_replaces_cached_projection_and_becomes_the_base(
    dataset, microsimulation
):
    variable = "employment_income_before_lsr"
    previous = np.asarray(microsimulation.calculate(variable, 2028)).copy()
    microsimulation.calculate(variable, 2030)
    explicit = np.arange(20, dtype=float) * 3_000
    assert not np.allclose(previous, explicit)

    microsimulation.set_input(variable, 2028, explicit)

    np.testing.assert_array_equal(
        np.asarray(microsimulation.calculate(variable, 2028)), explicit
    )
    np.testing.assert_allclose(
        np.asarray(microsimulation.calculate(variable, 2030)),
        explicit * index_ratio(microsimulation, variable, 2028, 2030),
        rtol=2e-7,
    )
    np.testing.assert_array_equal(
        np.asarray(microsimulation.calculate(variable, 2026)),
        dataset[2026].person[variable],
    )


def test_rent_without_an_index_carries_forward_latest_supplied_amount(
    dataset, microsimulation
):
    np.testing.assert_array_equal(
        np.asarray(microsimulation.calculate("rent", 2030)),
        dataset[2026].household["rent"],
    )


def test_microsimulation_uses_each_years_weights_for_income_tax(microsimulation):
    totals = []
    for year in (2025, 2026, 2030):
        weighted = microsimulation.calculate("income_tax", year)
        tax = np.asarray(weighted)
        weights = np.asarray(microsimulation.calculate("household_weight", year))
        assert tax.shape == weights.shape == (20,)
        assert np.isfinite(tax).all()
        assert (tax >= 0).all()
        assert weighted.sum() == pytest.approx(np.dot(tax, weights))
        totals.append(weighted.sum())
    assert totals[1] > totals[0] > 0
    assert totals[2] > totals[1]


# The dataset uses a different savings-interest series from its declaration (#1862).
@pytest.mark.parametrize(
    ("entity", "variable"),
    [
        (entity, variable)
        for entity, variable in UPRATED_INPUTS
        if variable != "savings_interest_income"
    ],
)
def test_single_year_projection_matches_declared_indices(dataset, entity, variable):
    base = dataset[2025]
    simulation = Microsimulation(dataset=base)

    for year in range(2027, 2031):
        expected = getattr(base, entity)[variable].to_numpy() * index_ratio(
            simulation, variable, 2025, year
        )
        np.testing.assert_allclose(
            np.asarray(simulation.calculate(variable, year)), expected, rtol=2e-5
        )


@pytest.mark.parametrize("freeze", [False, True], ids=["ordinary", "frozen"])
def test_later_person_rows_follow_base_population_ids(freeze):
    first = make_snapshot(
        2025, {"employment_income": [100, 200], "age": [40, 50]}, ids=(2, 1)
    )
    second = make_snapshot(
        2026, {"employment_income": [220, 110], "age": [51, 41]}, ids=(1, 2)
    )
    dataset = UKMultiYearDataset(datasets=[first, second])
    simulation = Microsimulation(
        dataset=dataset, scenario=no_economic_assumptions if freeze else None
    )

    for year in dataset.years:
        np.testing.assert_array_equal(simulation.calculate("person_id", year), [2, 1])
    np.testing.assert_array_equal(
        simulation.calculate("employment_income", 2026),
        [100, 200] if freeze else [110, 220],
    )
    np.testing.assert_array_equal(simulation.calculate("age", 2026), [41, 51])
    np.testing.assert_array_equal(
        simulation.calculate("person_household_id", 2026), [202, 201]
    )
    np.testing.assert_array_equal(second.person["person_id"], [1, 2])
    np.testing.assert_array_equal(second.person["employment_income"], [220, 110])


@pytest.mark.filterwarnings("ignore::tables.NaturalNameWarning")
@pytest.mark.parametrize("route", ["object", "h5"])
@pytest.mark.parametrize("freeze", [False, True], ids=["ordinary", "frozen"])
def test_legacy_interest_uses_the_same_persons_earlier_isa_interest(
    tmp_path, route, freeze
):
    first = make_snapshot(
        2025,
        {
            "savings_interest_income": [100.0, 200.0],
            "individual_savings_account_interest_income": [20.0, 10.0],
        },
        ids=(2, 1),
    )
    second = make_snapshot(
        2026, {"savings_interest_income": [220.0, 110.0]}, ids=(1, 2)
    )
    for snapshot in (first, second):
        snapshot.isa_income_contract = {
            "version": 1,
            "representation": "legacy_gross",
            "projection": "legacy_gross",
        }

    dataset = UKMultiYearDataset(datasets=[first, second])
    if route == "h5":
        path = tmp_path / "legacy-isa.h5"
        dataset.save(path)
        dataset = path
    simulation = Microsimulation(
        dataset=dataset, scenario=no_economic_assumptions if freeze else None
    )

    np.testing.assert_array_equal(
        simulation.calculate("savings_interest_income", 2026),
        [80.0, 190.0] if freeze else [90.0, 210.0],
    )


@pytest.mark.parametrize("group", ["household", "benunit"])
def test_multi_year_load_rejects_changes_to_person_membership(group):
    first = make_snapshot(2025, ids=(1, 2))
    second = make_snapshot(2026, {"employment_income": [110, 220]}, ids=(1, 2))
    column = f"person_{group}_id"
    second.person[column] = first.person[column].to_numpy()[::-1]
    dataset = UKMultiYearDataset(datasets=[first, second])

    with pytest.raises(ValueError, match=rf"Year 2026.*{column}.*2025"):
        Microsimulation(dataset=dataset)


@pytest.mark.filterwarnings("ignore::tables.NaturalNameWarning")
@pytest.mark.parametrize("route", ["object", "h5"])
def test_multi_year_load_accepts_legacy_positional_person_rows(tmp_path, route):
    first = make_snapshot(2025)
    second = make_snapshot(2026, {"employment_income": [120]})
    second.person = second.person.drop(columns="person_id")
    dataset = UKMultiYearDataset(datasets=[first, second])
    if route == "h5":
        path = tmp_path / "positional.h5"
        dataset.save(path)
        dataset = path

    simulation = Microsimulation(dataset=dataset)

    np.testing.assert_array_equal(simulation.calculate("person_id", 2026), [1])
    np.testing.assert_array_equal(
        simulation.calculate("employment_income", 2026), [120]
    )
    assert "person_id" not in second.person


def test_multi_year_load_rejects_ambiguous_positional_person_rows():
    first = make_snapshot(2025, ids=(1, 2))
    second = make_snapshot(2026, ids=(2, 1))
    second.person = second.person.drop(columns="person_id")
    dataset = UKMultiYearDataset(datasets=[first, second])

    with pytest.raises(ValueError, match=r"Year 2026.*person_household_id.*2025"):
        Microsimulation(dataset=dataset)


@pytest.mark.parametrize("entity", ["person", "benunit", "household"])
def test_multi_year_load_rejects_duplicate_ids_in_identical_rows(entity):
    snapshots = [make_snapshot(year, ids=(1, 2)) for year in (2025, 2026)]
    id_column = f"{entity}_id"
    for snapshot in snapshots:
        table = getattr(snapshot, entity)
        table[id_column] = table[id_column].iloc[0]
        if entity != "person":
            snapshot.person[f"person_{id_column}"] = table[id_column].iloc[0]
    dataset = UKMultiYearDataset(datasets=snapshots)

    with pytest.raises(ValueError, match=rf"Year 2025.*unique {id_column}"):
        Microsimulation(dataset=dataset)


@pytest.mark.parametrize("entity", ["benunit", "household"])
def test_multi_year_load_rejects_a_different_group_id_set(entity):
    first = make_snapshot(2025, ids=(1, 2))
    second = make_snapshot(2026, ids=(1, 2))
    # Add a group with no members, leaving the person links unchanged.
    table = getattr(second, entity)
    setattr(second, entity, pd.concat([table, pd.DataFrame({f"{entity}_id": [999]})]))
    dataset = UKMultiYearDataset(datasets=[first, second])

    with pytest.raises(ValueError, match=rf"Year 2026.*same {entity}_id.*2025"):
        Microsimulation(dataset=dataset)


@pytest.mark.parametrize("has_region", [False, True], ids=["ids-only", "with-region"])
def test_single_year_projection_skips_unreported_housing_amounts(has_region):
    variable = "employment_income_before_lsr"
    snapshot = make_snapshot(
        2025,
        {variable: [100.0]},
        {"region": ["LONDON"]} if has_region else None,
    )
    simulation = Microsimulation(dataset=snapshot)

    assert "rent" not in simulation.dataset[2027].household
    assert "council_tax" not in simulation.dataset[2027].household
    assert "water_and_sewerage_charges" not in simulation.dataset[2027].household
    expected = 100 * index_ratio(simulation, variable, 2025, 2027)
    assert simulation.calculate(variable, 2027)[0] == pytest.approx(expected, rel=2e-5)


def test_single_year_projection_uses_private_rent_for_omitted_tenure():
    snapshot = make_snapshot(2025, household_inputs={"region": "LONDON", "rent": 100.0})
    simulation = Microsimulation(dataset=snapshot)
    growth = system.parameters.gov.economic_assumptions.yoy_growth
    expected = 100 * (1 + growth.ons.private_rental_prices.LONDON(2026))

    assert simulation.calculate("rent", 2026)[0] == pytest.approx(expected)
    np.testing.assert_array_equal(
        simulation.calculate("tenure_type", 2026), ["RENT_PRIVATELY"]
    )


def test_single_year_projection_grows_reported_reduction_without_a_council_tax_bill():
    snapshot = make_snapshot(
        2025, {"council_tax_benefit_reported": [100.0]}, {"region": "LONDON"}
    )
    simulation = Microsimulation(dataset=snapshot)
    growth = system.parameters.gov.economic_assumptions.yoy_growth
    expected = (
        100
        * (1 + growth.obr.council_tax.england(2026))
        / (1 + growth.ons.population(2026))
    )

    assert "council_tax" not in simulation.dataset[2026].household
    reduction = simulation.calculate("council_tax_benefit_reported", 2026)[0]
    assert reduction == pytest.approx(expected)


@pytest.mark.filterwarnings("ignore::tables.NaturalNameWarning")
def test_unsorted_snapshots_list_chronological_years_before_and_after_save(tmp_path):
    dataset = UKMultiYearDataset(
        datasets=[make_snapshot(year) for year in (2027, 2026, 2025)]
    )
    path = tmp_path / "unsorted.h5"
    dataset.save(path)

    assert dataset.years == [2025, 2026, 2027]
    assert UKMultiYearDataset(file_path=path).years == dataset.years


def test_uprating_visits_each_year_after_its_predecessor():
    housing = {
        "region": "LONDON",
        "council_tax": 0.0,
        "rent": 0.0,
        "tenure_type": "RENT_PRIVATELY",
    }
    dataset = UKMultiYearDataset(
        datasets=[
            make_snapshot(year, {"employment_income": [earnings]}, housing)
            for year, earnings in [(2027, 0.0), (2026, 0.0), (2025, 100.0)]
        ]
    )

    projected = apply_uprating(dataset, system.parameters)

    growth = system.parameters.gov.economic_assumptions.yoy_growth.obr.average_earnings
    assert projected[2026].person["employment_income"].iloc[0] == pytest.approx(
        100 * (1 + growth(2026))
    )
    assert projected[2027].person["employment_income"].iloc[0] == pytest.approx(
        100 * (1 + growth(2026)) * (1 + growth(2027))
    )
    assert dataset[2027].person["employment_income"].iloc[0] == 0


def test_uprating_defaults_to_current_law_parameters():
    snapshots = [
        make_snapshot(
            year,
            {"employment_income": [100.0]},
            {
                "region": "LONDON",
                "council_tax": 0.0,
                "rent": 0.0,
                "tenure_type": "RENT_PRIVATELY",
            },
        )
        for year in (2025, 2026)
    ]
    dataset = UKMultiYearDataset(datasets=snapshots)

    projected = apply_uprating(dataset)

    growth = system.parameters.gov.economic_assumptions.yoy_growth.obr.average_earnings
    assert projected[2026].person["employment_income"].iloc[0] == pytest.approx(
        100 * (1 + growth(2026))
    )


def test_single_year_projection_uses_historical_london_rent_for_omitted_tenure():
    snapshot = make_snapshot(
        2022, household_inputs={"region": "LONDON", "council_tax": 0.0, "rent": 100.0}
    )

    simulation = Microsimulation(dataset=snapshot)

    assert simulation.calculate("rent", 2023)[0] == pytest.approx(108.4473)
    np.testing.assert_array_equal(
        simulation.calculate("tenure_type", 2023), ["RENT_PRIVATELY"]
    )


@pytest.mark.parametrize(
    "explicit_parameters", [False, True], ids=["default", "explicit"]
)
@pytest.mark.parametrize(
    ("entity", "variable", "expected", "first_id"),
    [
        ("person", "employment_income", [207.46, 103.73], 1),
        ("benunit", "benunit_reported_capital", [208.0, 104.0], 101),
        ("household", "rent", [206.82, 103.41], 201),
    ],
)
def test_uprating_matches_predecessor_amounts_by_entity_id(
    entity, variable, expected, first_id, explicit_parameters
):
    housing = {"region": "LONDON", "council_tax": 0.0, "rent": 0.0}
    first = make_snapshot(2025, household_inputs=housing, ids=(2, 1))
    second = make_snapshot(2026, household_inputs=housing, ids=(1, 2))
    getattr(first, entity)[variable] = [100.0, 200.0]
    getattr(second, entity)[variable] = [0.0, 0.0]
    dataset = UKMultiYearDataset(datasets=[first, second])

    projected = (
        apply_uprating(dataset, system.parameters)
        if explicit_parameters
        else apply_uprating(dataset)
    )

    id_column = f"{entity}_id"
    output = getattr(projected[2026], entity).set_index(id_column)
    assert output.loc[[first_id, first_id + 1], variable].tolist() == pytest.approx(
        expected
    )
    np.testing.assert_array_equal(
        getattr(projected[2026], entity)[id_column], [first_id, first_id + 1]
    )
    np.testing.assert_array_equal(getattr(second, entity)[variable], [0, 0])


def test_uprating_rejects_a_year_gap_before_mutating_snapshots():
    housing = {"region": "LONDON", "council_tax": 0.0, "rent": 0.0}
    dataset = UKMultiYearDataset(
        datasets=[
            make_snapshot(year, {"employment_income": [earnings]}, housing)
            for year, earnings in [(2025, 100.0), (2026, 0.0), (2028, 0.0)]
        ]
    )
    before = dataset.copy()

    with pytest.raises(
        ValueError, match=r"^apply_uprating requires consecutive fiscal years\.$"
    ):
        apply_uprating(dataset, copy=False)

    for year in before.years:
        for table in before[year].table_names:
            pd.testing.assert_frame_equal(
                getattr(dataset[year], table), getattr(before[year], table)
            )
