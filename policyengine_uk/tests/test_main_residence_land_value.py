"""Main-home land is a component of existing wealth, not a new asset (#3099).

Synthetic households exercise the actual situation and dataset projection paths.
The pinned regional rates retain PR 2688's existing fallback; this change does
not recalibrate them or infer land from a default local authority.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import (
    PROJECTION_END_YEAR,
    extend_single_year_dataset,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
BASE_YEAR = 2024
LAND = "main_residence_land_value"
SUPPLIED = "main_residence_land_value_supplied"
HOME = "main_residence_value"
# Pinned here so that a change to the parameter file shows up in the tests.
# scripts/build_regional_land_shares.py prints them (issue 3099).
REGIONAL_RATES = {
    "LONDON": 0.874,
    "SOUTH_EAST": 0.787,
    "EAST_OF_ENGLAND": 0.759,
    "SOUTH_WEST": 0.756,
    "WEST_MIDLANDS": 0.705,
    "EAST_MIDLANDS": 0.679,
    "NORTH_WEST": 0.696,
    "YORKSHIRE": 0.684,
    "SCOTLAND": 0.63,
    "WALES": 0.656,
    "NORTH_EAST": 0.594,
    "NORTHERN_IRELAND": 0.63,
    "UNKNOWN": 0.73,
}
ASSETS = {
    HOME: 100_000,
    "other_residential_property_value": 20_000,
    "non_residential_property_value": 30_000,
    "other_property_value": 40_000,
    "owned_land": 10_000,
    "overseas_property_value": 50_000,
}


def _situation(homes, *, year=BASE_YEAR, age=40):
    return {
        "people": {f"p{i}": {"age": {year: age}} for i in range(len(homes))},
        "benunits": {
            f"b{i}": {
                "members": [f"p{i}"],
                "claims_all_entitled_benefits": {year: False},
            }
            for i in range(len(homes))
        },
        "households": {
            f"h{i}": {
                "members": [f"p{i}"],
                "region": {year: "LONDON"},
                **{name: {year: value} for name, value in home.items()},
            }
            for i, home in enumerate(homes)
        },
    }


def _dataset(homes, *, year=BASE_YEAR):
    ids = np.arange(1, len(homes) + 1)
    records = [
        {
            "household_id": i,
            "household_weight": 1.0,
            "region": "LONDON",
            "tenure_type": "OWNED_OUTRIGHT",
            "rent": 0.0,
            "council_tax": 0.0,
            **home,
        }
        for i, home in zip(ids, homes)
    ]
    # A missing cell in an otherwise present numeric/Boolean column is not
    # a valid public dataset. Keep entirely absent columns absent, while
    # expressing their input defaults explicitly for mixed coverage rows.
    for name, default in ((LAND, 0), (SUPPLIED, False)):
        if any(name in home for home in homes):
            for record in records:
                record.setdefault(name, default)
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": 40,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(records),
        fiscal_year=year,
    )


def _simulation(homes, source):
    if source == "dataset":
        return Simulation(dataset=_dataset(homes))
    return Simulation(situation=_situation(homes))


@pytest.mark.parametrize("source", ["situation", "dataset"])
def test_absent_column_preserves_every_region_and_unknown_fallback(source):
    homes = [{**ASSETS, "region": region} for region in REGIONAL_RATES]
    sim = _simulation(homes, source)
    # 190,000 of UK buildings/unclassified property and 10,000 direct UK land;
    # 50,000 overseas property is excluded from household UK land value.
    expected = [190_000 * rate + 10_000 for rate in REGIONAL_RATES.values()]
    np.testing.assert_allclose(
        sim.calculate("household_land_value", BASE_YEAR), expected
    )
    np.testing.assert_array_equal(sim.calculate(LAND, BASE_YEAR), np.zeros(13))
    np.testing.assert_array_equal(
        sim.calculate(SUPPLIED, BASE_YEAR), np.zeros(13, dtype=bool)
    )
    # No authority was supplied; the engine's Maidstone default must not
    # select the intensity, even for UNKNOWN or a non-English region.
    assert np.all(sim.calculate("local_authority", BASE_YEAR) == "MAIDSTONE")


@pytest.mark.parametrize("source", ["situation", "dataset"])
def test_zero_missing_and_supplied_land_coexist_without_double_counting(source):
    homes = [
        {**ASSETS, LAND: value, SUPPLIED: supplied}
        for value, supplied in ((0, True), (0, False), (25_000, True))
    ]
    sim = _simulation(homes, source)
    np.testing.assert_allclose(
        sim.calculate("household_land_value", BASE_YEAR), [88_660, 176_060, 113_660]
    )
    np.testing.assert_array_equal(
        sim.calculate("property_wealth", BASE_YEAR), [250_000] * 3
    )
    np.testing.assert_array_equal(
        sim.calculate("total_wealth", BASE_YEAR), [250_000] * 3
    )


@pytest.mark.parametrize(
    "land,supplied,expected",
    [(0, False, 176_060), (0, True, 88_660), (25_000, True, 113_660)],
)
@pytest.mark.parametrize("source", ["situation", "dataset"])
def test_local_authority_never_changes_supplied_land_or_regional_fallback(
    land, supplied, expected, source
):
    common = {**ASSETS, LAND: land, SUPPLIED: supplied}
    homes = [
        {**common, "local_authority": "MAIDSTONE"},
        {**common, "local_authority": "WESTMINSTER"},
    ]
    # With no authority column, the engine uses its default. Compare that
    # path with two explicitly supplied authorities at the same region.
    absent = _simulation([common], source)
    explicit = _simulation(homes, source)
    np.testing.assert_array_equal(
        absent.calculate("household_land_value", BASE_YEAR), [expected]
    )
    np.testing.assert_array_equal(
        explicit.calculate("household_land_value", BASE_YEAR), [expected] * 2
    )


@pytest.mark.parametrize("source", ["situation", "dataset"])
def test_projection_keeps_home_land_share_and_coverage_state(source):
    homes = [
        {HOME: 400_000, LAND: land, SUPPLIED: supplied}
        for land, supplied in ((0, True), (0, False), (100_000, True))
    ]
    sim = _simulation(homes, source)
    hpi = sim.tax_benefit_system.parameters.get_child(
        "gov.economic_assumptions.indices.obr.house_prices"
    )
    # Every materialized year, and the Core fallback after the dataset horizon.
    for year in range(BASE_YEAR, PROJECTION_END_YEAR + 2):
        factor = hpi(str(year)) / hpi(str(BASE_YEAR))
        main = np.asarray(sim.calculate(HOME, year))
        land = np.asarray(sim.calculate(LAND, year))
        np.testing.assert_allclose(main, 400_000 * factor, rtol=2e-7)
        np.testing.assert_allclose(land[[0, 2]], [0, 100_000 * factor], rtol=2e-7)
        assert land[1] == 0
        coverage = np.asarray(sim.calculate(SUPPLIED, year))
        assert coverage.dtype == np.dtype(bool)
        np.testing.assert_array_equal(coverage, [True, False, True])
        assert land[2] / main[2] == pytest.approx(0.25, rel=2e-7)
        np.testing.assert_allclose(
            sim.calculate("household_land_value", year),
            [0, 349_600 * factor, 100_000 * factor],
            rtol=2e-7,
            atol=0.05,
        )
        np.testing.assert_array_equal(sim.calculate(LAND, f"{year}-01"), land)
        np.testing.assert_array_equal(
            sim.calculate("household_land_value", f"{year}-01"),
            sim.calculate("household_land_value", year),
        )
        if source == "dataset" and year <= PROJECTION_END_YEAR:
            # Stored arrays take precedence over variable-level uprating:
            # exercise the actual dataset projector, not just its metadata.
            np.testing.assert_allclose(sim.dataset[year].household[LAND], land)
            stored_coverage = sim.dataset[year].household[SUPPLIED]
            assert stored_coverage.dtype == np.dtype(bool)
            np.testing.assert_array_equal(stored_coverage, coverage)


@pytest.mark.parametrize("later_land,supplied", [(0, True), (75_000, True), (0, False)])
def test_later_explicit_input_replaces_the_projected_observation(later_land, supplied):
    situation = _situation([{HOME: 400_000, LAND: 100_000, SUPPLIED: True}])
    situation["households"]["h0"][LAND][2028] = later_land
    situation["households"]["h0"][SUPPLIED][2028] = supplied
    sim = Simulation(situation=situation)
    assert sim.calculate(LAND, 2028)[0] == later_land
    assert sim.calculate(SUPPLIED, 2027)[0]
    assert bool(sim.calculate(SUPPLIED, 2028)[0]) is supplied
    expected = (
        REGIONAL_RATES["LONDON"] * sim.calculate(HOME, 2028)[0]
        if not supplied
        else later_land
    )
    assert sim.calculate("household_land_value", 2028)[0] == pytest.approx(expected)


@pytest.mark.parametrize("age", [40, 70])
def test_supplied_land_leaves_native_wealth_and_means_test_capital_unchanged(age):
    homes = [
        {**ASSETS, "savings": 12_000},
        *[
            {**ASSETS, "savings": 12_000, LAND: value, SUPPLIED: supplied}
            for value, supplied in ((0, True), (0, False), (25_000, True))
        ],
    ]
    sim = Simulation(situation=_situation(homes, year=2026, age=age))
    np.testing.assert_array_equal(sim.calculate("property_wealth", 2026), [250_000] * 4)
    np.testing.assert_array_equal(sim.calculate("total_wealth", 2026), [262_000] * 4)
    capitals = [
        "uc_assessable_capital",
        "housing_benefit_assessable_capital",
        "income_support_assessable_capital",
        "jsa_income_assessable_capital",
        "esa_income_assessable_capital",
        "council_tax_reduction_assessable_capital",
    ]
    if age == 70:
        capitals.append("pension_credit_assessable_capital")
    for variable in capitals:
        values = sim.calculate(variable, 2026)
        # Positive native assessments rule out passing through a disabled or
        # zero-capital path. No capital formula or capital input is replaced.
        assert values[0] > 12_000, variable
        np.testing.assert_array_equal(values, np.repeat(values[0], 4), err_msg=variable)


def test_supplied_home_land_uses_other_components_with_a_saved_residential_total():
    sim = Simulation(
        situation=_situation(
            [
                {
                    **ASSETS,
                    LAND: 25_000,
                    SUPPLIED: True,
                    "residential_property_value": 999_999,
                }
            ]
        )
    )
    # A legacy aggregate must neither add the main home again nor replace
    # the explicit 20,000 of other residential property in the supplied path.
    assert sim.calculate("household_land_value", BASE_YEAR)[0] == 113_660


@pytest.mark.parametrize("source", ["situation", "dataset"])
@pytest.mark.parametrize("land", [None, 0], ids=["absent", "uncovered-zero"])
def test_missing_home_land_preserves_an_explicit_residential_total(source, land):
    home = {**ASSETS, "residential_property_value": 900_000}
    if land is not None:
        home[LAND] = land
        home[SUPPLIED] = False
    sim = _simulation([home], source)
    # PR 2688 honors the saved 900,000 total over its 120,000 component sum:
    # 87.4% of (900,000 + 30,000 + 40,000) + 10,000 direct land.
    assert sim.calculate("household_land_value", BASE_YEAR)[0] == 857_780


@pytest.mark.parametrize("later_land,supplied", [(0, True), (75_000, True), (0, False)])
def test_a_later_dataset_observation_starts_its_own_land_projection(
    later_land, supplied
):
    early = _dataset([{HOME: 400_000, LAND: 100_000, SUPPLIED: True}])
    later = _dataset([{HOME: 800_000, LAND: later_land, SUPPLIED: supplied}], year=2028)
    projected = extend_single_year_dataset(later, parameters, end_year=2030)
    sim = Simulation(
        dataset=UKMultiYearDataset(datasets=[early, *projected.datasets.values()])
    )
    assert sim.calculate(LAND, BASE_YEAR)[0] == 100_000
    hpi = sim.tax_benefit_system.parameters.get_child(
        "gov.economic_assumptions.indices.obr.house_prices"
    )
    # Stored later arrays are authoritative; after their horizon Core also
    # carries from the later observation rather than the old 25% land share.
    for year in range(2028, 2032):
        factor = hpi(str(year)) / hpi("2028")
        assert sim.calculate(HOME, year)[0] == pytest.approx(800_000 * factor)
        assert sim.calculate(LAND, year)[0] == pytest.approx(later_land * factor)
        assert bool(sim.calculate(SUPPLIED, year)[0]) is supplied
        expected = (699_200 if not supplied else later_land) * factor
        assert sim.calculate("household_land_value", year)[0] == pytest.approx(expected)


@pytest.mark.parametrize("source", ["situation", "dataset"])
@pytest.mark.parametrize("region", ["SCOTLAND", "NORTHERN_IRELAND"])
def test_producer_coverage_flag_selects_each_household_independently(source, region):
    common = {**ASSETS, "region": region}
    homes = [
        common,
        {**common, LAND: 0, SUPPLIED: False},
        {**common, LAND: 0, SUPPLIED: True},
        {**common, LAND: 25_000, SUPPLIED: True},
        {**common, LAND: 25_000, SUPPLIED: False},
        {**common, LAND: 25_000},
        {**common, SUPPLIED: True},
    ]
    sim = _simulation(homes, source)
    # Both regions retain the independently pinned 63% fallback: 190,000
    # of buildings and other property, plus 10,000 direct land. A covered
    # home uses only 63% of the 90,000 non-home components, plus direct land.
    np.testing.assert_allclose(
        sim.calculate("household_land_value", BASE_YEAR),
        [129_700, 129_700, 66_700, 91_700, 129_700, 129_700, 66_700],
    )
    np.testing.assert_array_equal(
        sim.calculate(SUPPLIED, BASE_YEAR),
        [False, False, True, True, False, False, True],
    )
    np.testing.assert_array_equal(
        sim.calculate(LAND, BASE_YEAR), [0, 0, 0, 25_000, 25_000, 25_000, 0]
    )
    np.testing.assert_array_equal(
        sim.calculate("property_wealth", BASE_YEAR), [250_000] * len(homes)
    )
    np.testing.assert_array_equal(
        sim.calculate("total_wealth", BASE_YEAR), [250_000] * len(homes)
    )


@pytest.mark.parametrize("source", ["situation", "dataset"])
@pytest.mark.parametrize("initially_supplied", [False, True])
def test_future_coverage_change_does_not_change_earlier_source(
    source, initially_supplied
):
    home = {HOME: 400_000, LAND: 100_000, SUPPLIED: initially_supplied}
    if source == "dataset":
        early = _dataset([home])
        later = _dataset([{SUPPLIED: not initially_supplied}], year=2028)
        projected = extend_single_year_dataset(later, parameters, end_year=2030)
        sim = Simulation(
            dataset=UKMultiYearDataset(datasets=[early, *projected.datasets.values()])
        )
    else:
        sim = _simulation([home], source)
        sim.set_input(SUPPLIED, 2028, [not initially_supplied])
    # Change only coverage. Later dataset observations replace their projected
    # flags; a single set_input does not overwrite other materialized years.
    # Money keeps its earlier HPI history, and future flags never select an
    # earlier source.
    hpi = sim.tax_benefit_system.parameters.get_child(
        "gov.economic_assumptions.indices.obr.house_prices"
    )
    for year in (BASE_YEAR, 2027, 2028, 2029):
        supplied = initially_supplied if year < 2028 else not initially_supplied
        factor = hpi(str(year)) / hpi(str(BASE_YEAR))
        assert bool(sim.calculate(SUPPLIED, year)[0]) is supplied
        assert sim.calculate(LAND, year)[0] == pytest.approx(100_000 * factor)
        expected = (100_000 if supplied else 349_600) * factor
        assert sim.calculate("household_land_value", year)[0] == pytest.approx(expected)


@pytest.mark.parametrize("source", ["situation", "dataset"])
def test_default_main_home_land_raw_totals_stay_zero_after_projection(source):
    homes = [
        {HOME: 400_000, "region": region}
        for region in ("LONDON", "SCOTLAND", "NORTHERN_IRELAND")
    ]
    sim = _simulation(homes, source)
    for year in (BASE_YEAR, PROJECTION_END_YEAR, PROJECTION_END_YEAR + 1):
        values = np.asarray(sim.calculate(LAND, year))
        np.testing.assert_array_equal(values, np.zeros(len(homes)))
        assert values.sum() == 0
        np.testing.assert_array_equal(
            sim.calculate(SUPPLIED, year), np.zeros(len(homes), dtype=bool)
        )
