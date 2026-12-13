"""Projection mechanics on synthetic records, not estimates for the UK population."""

from dataclasses import FrozenInstanceError, replace
import copy
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from policyengine_core.data_storage import OnDiskStorage
from policyengine_core.holders.helpers import (
    get_stored_array,
    set_input_divide_by_period,
)
from policyengine_core.periods import period

from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.data.capital_gains_projection import (
    CGT_GROWTH_PATH,
    CGT_INDEX_PATH,
    CapitalGainsProjection,
    UnusedCapitalGainsProjectionWarning,
    obr_eot_projection,
)
from policyengine_uk.data.dataset_schema import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.model_api import MONTH, Reform, Scenario, Variable
from policyengine_uk.variables.gov.hmrc.capital_gains_tax.capital_gains_residential_property import (
    capital_gains_residential_property,
)


COMPONENTS = (
    "capital_gains_badr",
    "capital_gains_residential_property",
    "capital_gains_carried_interest",
)
INPUTS = ("capital_gains_before_response", *COMPONENTS)


@pytest.fixture
def projection():
    return CapitalGainsProjection(
        name="synthetic-test-projection",
        base_year=2024,
        annual_growth={2025: 0.10, 2026: 0.20, 2027: -0.10},
        source="Synthetic growth rates for an engineering test",
        vintage="2026-10-10",
        assumptions="Common growth for every gains component; uniform weight growth",
    )


@pytest.fixture
def dataset():
    """One positive gainer, a non-gainer, and a record with a net loss."""
    ids = np.arange(1, 4)
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": [45, 45, 45],
                "employment_income": [150_000.0, 0.0, 0.0],
                "capital_gains_before_response": [100_000.0, 0.0, -10_000.0],
                "capital_gains_badr": [10_000.0, 0.0, 0.0],
                "capital_gains_residential_property": [20_000.0, 0.0, 0.0],
                "capital_gains_carried_interest": [5_000.0, 0.0, 0.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": [2.0, 3.0, 5.0],
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=2024,
    )


def situation_from(dataset):
    year = int(dataset.time_period)
    people, benunits, households = {}, {}, {}
    for i, row in dataset.person.iterrows():
        name = f"person{i}"
        people[name] = {
            variable: {year: float(row[variable])}
            for variable in (*INPUTS, "age", "employment_income")
        }
        benunits[f"benunit{i}"] = {"members": [name]}
        households[f"household{i}"] = {
            "members": [name],
            "household_weight": {
                year: float(dataset.household.iloc[i].household_weight)
            },
        }
    return {"people": people, "benunits": benunits, "households": households}


def aggregate_factor(projection, year):
    return np.prod([1 + growth for y, growth in projection.annual_growth if y <= year])


def population_factor(parameters, base_year, year):
    growth = parameters.gov.economic_assumptions.yoy_growth.ons.population
    return np.prod([1 + growth(y) for y in range(base_year + 1, year + 1)])


def test_projection_is_immutable_and_fingerprint_tracks_content(projection):
    growth = {2026: 0.20, 2025: 0.10, 2027: -0.10}
    equivalent = replace(projection, annual_growth=growth)
    assert equivalent.fingerprint == projection.fingerprint
    assert equivalent.end_year == 2027
    growth[2025] = 0.90
    assert dict(equivalent.annual_growth)[2025] == 0.10
    with pytest.raises(FrozenInstanceError):
        equivalent.vintage = "changed"
    assert (
        replace(projection, vintage="2026-10-11").fingerprint != projection.fingerprint
    )
    assert (
        replace(
            projection, annual_growth={2025: 0.11, 2026: 0.20, 2027: -0.10}
        ).fingerprint
        != projection.fingerprint
    )
    metadata = json.loads(json.dumps(projection.metadata))
    assert metadata["source"] == projection.source
    assert metadata["vintage"] == projection.vintage
    assert metadata["assumptions"] == projection.assumptions


@pytest.mark.parametrize(
    "changes",
    [
        {"annual_growth": {}},
        {"annual_growth": {2026: 0.1}},
        {"annual_growth": {2025: 0.1, 2027: 0.1}},
        {"annual_growth": {2024: 0.1, 2025: 0.1}},
        {"annual_growth": {"2025": 0.1}},
        {"annual_growth": {2025: -1.0}},
        {"annual_growth": {2025: -1.1}},
        {"annual_growth": {2025: float("nan")}},
        {"annual_growth": {2025: float("inf")}},
        {"source": ""},
        {"vintage": " "},
        {"assumptions": ""},
        {"experimental": 1},
        {"experimental": "false"},
        {"experimental": None},
    ],
)
def test_invalid_projection_is_rejected(projection, changes):
    with pytest.raises((TypeError, ValueError)):
        replace(projection, **changes)


def test_obr_candidate_is_explicit_and_has_a_finite_horizon():
    candidate = obr_eot_projection()
    assert candidate.experimental is True
    assert candidate.metadata["experimental"] is True
    assert candidate.base_year == 2024
    assert candidate.end_year == 2030
    assert dict(candidate.annual_growth) == {
        2025: -0.016,
        2026: 0.234,
        2027: 0.116,
        2028: 0.107,
        2029: 0.102,
        2030: 0.101,
    }
    assert "obr.uk" in candidate.source
    assert "experimental" in json.dumps(candidate.metadata).lower()


def test_default_uprating_retains_gdp_per_capita(dataset):
    simulation = Simulation(situation=situation_from(dataset))
    parameters = simulation.tax_benefit_system.parameters
    index = parameters.gov.economic_assumptions.indices.obr.per_capita.gdp
    expected = (
        dataset.person["capital_gains_before_response"] * index(2026) / index(2024)
    )
    assert simulation.calculate("capital_gains_before_response", 2026) == pytest.approx(
        expected, rel=1e-6
    )
    extended = extend_single_year_dataset(dataset, parameters, end_year=2026)
    growth = parameters.gov.economic_assumptions.yoy_growth.obr.per_capita.gdp
    expected_dataset = dataset.person["capital_gains_before_response"] * np.prod(
        [1 + growth(year) for year in (2025, 2026)]
    )
    np.testing.assert_allclose(
        extended[2026].person["capital_gains_before_response"],
        expected_dataset,
        rtol=1e-6,
    )


def test_parameters_net_aggregate_growth_of_population(projection):
    parameters = CountryTaxBenefitSystem(capital_gains_projection=projection).parameters
    economic = parameters.gov.economic_assumptions
    for year, growth in projection.annual_growth:
        population_growth = economic.yoy_growth.ons.population(year)
        assert economic.yoy_growth.capital_gains(year) == pytest.approx(
            (1 + growth) / (1 + population_growth) - 1
        )
        assert economic.indices.capital_gains(year) / economic.indices.capital_gains(
            projection.base_year
        ) == pytest.approx(
            aggregate_factor(projection, year)
            / population_factor(parameters, projection.base_year, year),
            rel=1e-6,
        )


def test_projection_preserves_observed_inputs_and_does_not_mutate_dataset(
    projection, dataset
):
    original = dataset.copy()
    simulation = Simulation(dataset=dataset, capital_gains_projection=projection)
    for variable in INPUTS:
        assert simulation.calculate(variable, 2024) == pytest.approx(
            original.person[variable]
        )
    for before, after in zip(original.tables, dataset.tables):
        pd.testing.assert_frame_equal(before, after)


def test_direct_and_dataset_projection_agree_and_preserve_component_mix(
    projection, dataset
):
    direct = Simulation(
        situation=situation_from(dataset), capital_gains_projection=projection
    )
    micro = Microsimulation(dataset=dataset, capital_gains_projection=projection)
    for year in (2025, 2026, 2027):
        factor = aggregate_factor(projection, year) / population_factor(
            direct.tax_benefit_system.parameters, 2024, year
        )
        for variable in INPUTS:
            expected = dataset.person[variable] * factor
            assert direct.calculate(variable, year) == pytest.approx(expected, rel=1e-6)
            assert micro.calculate(variable, year, unweighted=True) == pytest.approx(
                expected, rel=1e-6
            )
        # Includes the loss; weighted sums test growth without adding population twice.
        assert micro.calculate("capital_gains_before_response", year).sum() == (
            pytest.approx(150_000 * aggregate_factor(projection, year), rel=1e-6)
        )


def test_supplied_requested_year_gains_override_projection(projection):
    simulation = Simulation(
        situation={
            "capital_gains": {2024: 100_000, 2026: 12_345, 2031: 54_321},
            "capital_gains_badr": {2024: 10_000, 2026: 5_000, 2031: 4_000},
        },
        capital_gains_projection=projection,
    )
    for year, total, badr in ((2026, 12_345, 5_000), (2031, 54_321, 4_000)):
        assert simulation.calculate("capital_gains_before_response", year)[0] == total
        assert simulation.calculate("capital_gains_badr", year)[0] == badr


def test_multi_year_supplied_gains_are_authoritative_beyond_horizon(
    projection, dataset
):
    future = dataset.copy()
    future.time_period = "2031"
    future.person["capital_gains_before_response"] = [45_678.0, 0.0, -123.0]
    simulation = Simulation(
        dataset=UKMultiYearDataset(datasets=[dataset, future]),
        capital_gains_projection=projection,
    )
    assert simulation.calculate("capital_gains_before_response", 2031) == pytest.approx(
        [45_678.0, 0.0, -123.0]
    )


@pytest.mark.parametrize("source_year,target_year", [(2024, 2031), (2023, 2025)])
def test_missing_year_cannot_silently_extend_projection(
    projection, source_year, target_year
):
    simulation = Simulation(
        situation={"capital_gains": {source_year: 100_000}},
        capital_gains_projection=projection,
    )
    with pytest.raises(ValueError):
        simulation.calculate("capital_gains_before_response", target_year)


def test_absent_gains_remain_zero_beyond_projection_horizon(projection):
    simulation = Simulation(situation={"age": 45}, capital_gains_projection=projection)
    for variable in INPUTS:
        assert simulation.calculate(variable, 2031)[0] == 0


def test_dataset_extension_caps_default_and_rejects_explicit_unsupported_end(
    projection, dataset
):
    parameters = CountryTaxBenefitSystem(capital_gains_projection=projection).parameters
    extended = extend_single_year_dataset(dataset, parameters)
    assert extended.years == [2024, 2025, 2026, 2027]
    with pytest.raises(ValueError):
        extend_single_year_dataset(dataset, parameters, end_year=2031)
    dataset.time_period = "2023"
    with pytest.raises(ValueError):
        extend_single_year_dataset(dataset, parameters, end_year=2025)


@pytest.mark.parametrize("before_data_load", [False, True])
def test_rate_reform_shares_projected_inputs_and_applies_response_afterward(
    projection, before_data_load
):
    simulation = Simulation(
        situation={
            "age": {2024: 45},
            "employment_income": {2024: 150_000},
            "capital_gains": {2024: 100_000},
        },
        capital_gains_projection=projection,
        scenario=Scenario(
            applied_before_data_load=before_data_load,
            parameter_changes={
                "gov.hmrc.cgt.higher_rate": {"2026": 0.40},
                "gov.hmrc.cgt.additional_rate": {"2026": 0.40},
                "gov.simulation.capital_gains_responses.elasticity": {"2026": 1.0},
            },
        ),
    )
    before = simulation.calculate("capital_gains_before_response", 2026)[0]
    baseline_before = simulation.baseline.calculate(
        "capital_gains_before_response", 2026
    )[0]
    expected = (
        100_000
        * 1.1
        * 1.2
        / population_factor(simulation.tax_benefit_system.parameters, 2024, 2026)
    )
    assert before == pytest.approx(expected, rel=1e-6)
    assert baseline_before == pytest.approx(expected, rel=1e-6)
    assert simulation.baseline.calculate("capital_gains", 2026)[0] == pytest.approx(
        before
    )
    assert 0 < simulation.calculate("capital_gains", 2026)[0] < before
    assert simulation.calculate("capital_gains_behavioural_response", 2026)[0] < 0


def test_parameter_reset_preserves_projection_without_changing_default_system(
    projection, dataset
):
    simulation = Simulation(
        situation=situation_from(dataset), capital_gains_projection=projection
    )
    simulation.apply_parameter_changes(
        {"gov.hmrc.cgt.annual_exempt_amount": {"2026": 6_000}}
    )
    expected = dataset.person["capital_gains_before_response"] * 1.1 * 1.2
    expected /= population_factor(simulation.tax_benefit_system.parameters, 2024, 2026)
    assert simulation.calculate("capital_gains_before_response", 2026) == pytest.approx(
        expected, rel=1e-6
    )
    default = Simulation(situation=situation_from(dataset))
    index = default.tax_benefit_system.parameters.gov.economic_assumptions.indices.obr.per_capita.gdp
    assert default.calculate("capital_gains_before_response", 2026) == pytest.approx(
        dataset.person["capital_gains_before_response"] * index(2026) / index(2024),
        rel=1e-6,
    )


@pytest.mark.parametrize("reform_type", ["parameter_changes", "reform_dict"])
def test_population_reform_uses_effective_processed_growth(
    projection, dataset, reform_type
):
    changes = {"gov.economic_assumptions.yoy_growth.ons.population": {"2025": 0.02}}
    scenario = (
        Scenario(parameter_changes=changes)
        if reform_type == "parameter_changes"
        else Scenario.from_reform(changes)
    )
    scenario.applied_before_data_load = True
    simulation = Microsimulation(
        dataset=dataset,
        capital_gains_projection=projection,
        scenario=scenario,
    )
    economic = simulation.tax_benefit_system.parameters.gov.economic_assumptions
    assert economic.yoy_growth.ons.population(2025) == pytest.approx(0.02)
    assert economic.yoy_growth.capital_gains(2025) == pytest.approx(1.1 / 1.02 - 1)
    assert simulation.calculate("capital_gains_before_response", 2025).sum() == (
        pytest.approx(150_000 * 1.1, rel=1e-6)
    )
    assert simulation.calculate("capital_gains_before_response", 2025, unweighted=True)[
        0
    ] == pytest.approx(100_000 * 1.1 / 1.02, rel=1e-6)
    baseline_growth = simulation.baseline.tax_benefit_system.parameters.gov.economic_assumptions.yoy_growth.capital_gains
    metadata = economic.yoy_growth.capital_gains.metadata["projection"]
    assert metadata["population_growth"][2025] == pytest.approx(0.02)
    assert (
        metadata["fingerprint"]
        != (baseline_growth.metadata["projection"]["fingerprint"])
    )


@pytest.mark.parametrize("before_data_load", [False, True])
def test_explicit_projection_cannot_disable_economic_assumptions(
    projection, dataset, before_data_load
):
    from policyengine_uk.scenarios.no_economic_assumptions import (
        remove_economic_assumptions,
    )

    with pytest.raises(ValueError):
        Simulation(
            dataset=dataset,
            capital_gains_projection=projection,
            scenario=Scenario(
                simulation_modifier=remove_economic_assumptions,
                applied_before_data_load=before_data_load,
            ),
        )


@pytest.mark.parametrize("reform_type", ["dict", "class"])
def test_default_gains_track_gdp_index_after_late_reform(reform_type):
    from policyengine_core.reforms import Reform

    class ChangeGDPIndex(Reform):
        def apply(self):
            self.parameters.gov.economic_assumptions.indices.obr.per_capita.gdp.update(
                period="2026", value=20
            )

    changes = {"gov.economic_assumptions.indices.obr.per_capita.gdp": {"2026": 20}}
    simulation = Simulation(
        situation={
            "capital_gains": {2024: 100_000},
            "dividend_income": {2024: 100_000},
        },
        reform=changes if reform_type == "dict" else ChangeGDPIndex,
    )
    index = simulation.tax_benefit_system.parameters.gov.economic_assumptions.indices.obr.per_capita.gdp
    assert index(2026) == 20
    expected = 100_000 * 20 / index(2024)
    assert simulation.calculate("capital_gains_before_response", 2026)[
        0
    ] == pytest.approx(expected, rel=1e-6)
    assert simulation.calculate("dividend_income", 2026)[0] == pytest.approx(
        expected, rel=1e-6
    )


@pytest.mark.parametrize(
    "source",
    ["hf://fixture/synthetic/cgt.h5", "gs://fixture/synthetic/cgt.h5@1"],
    ids=["huggingface", "gcs"],
)
def test_remote_dataset_cache_separates_projection_paths(
    projection, dataset, monkeypatch, tmp_path, source
):
    import policyengine_uk.simulation as simulation_module

    path = tmp_path / "synthetic.h5"
    dataset.save(str(path))
    monkeypatch.setattr(simulation_module, "_url_dataset_cache", {})
    monkeypatch.setattr(
        simulation_module, "download_huggingface_dataset", lambda **kwargs: str(path)
    )
    monkeypatch.setattr(
        simulation_module, "materialize_gcs_dataset_url", lambda url: str(path)
    )
    default = Simulation(dataset=source)
    projected = Simulation(dataset=source, capital_gains_projection=projection)
    different = replace(projection, annual_growth={2025: 0.30, 2026: 0.10, 2027: 0.10})
    alternative = Simulation(dataset=source, capital_gains_projection=different)
    repeated = Simulation(dataset=source, capital_gains_projection=projection)
    expected = (
        100_000
        * 1.1
        * 1.2
        / population_factor(projected.tax_benefit_system.parameters, 2024, 2026)
    )
    assert projected.calculate("capital_gains_before_response", 2026)[
        0
    ] == pytest.approx(expected, rel=1e-6)
    assert repeated.calculate("capital_gains_before_response", 2026)[
        0
    ] == pytest.approx(expected, rel=1e-6)
    assert default.calculate("capital_gains_before_response", 2026)[0] != pytest.approx(
        expected
    )
    assert alternative.calculate("capital_gains_before_response", 2026)[0] != (
        pytest.approx(expected)
    )


def generated_parameter_reform(path, kind):
    """Exercise the public reform routes without depending on the guard's class."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.reforms import Reform

    changes = {path: {"2026": 0.10}}

    class UpdateGeneratedParameter(Reform):
        def apply(self):
            self.parameters.get_child(path).update(period="2026", value=0.10)

    class ReplaceGeneratedParameter(Reform):
        def apply(self):
            parent_path, name = path.rsplit(".", 1)
            parent = self.parameters.get_child(parent_path)
            parent.children.pop(name)
            parent.add_child(
                name, Parameter(path, data={"values": {"2026-01-01": 0.10}})
            )

    if kind == "dict":
        return changes
    if kind == "from_dict":
        return Reform.from_dict(changes, country_id="uk")
    if kind == "tuple":
        return ({"gov.hmrc.cgt.annual_exempt_amount": {"2026": 6_000}}, changes)
    if kind == "custom_update":
        return UpdateGeneratedParameter
    if kind == "custom_replacement":
        return ReplaceGeneratedParameter
    raise AssertionError(f"Unknown test reform kind: {kind}")


@pytest.mark.parametrize("path", [CGT_GROWTH_PATH, CGT_INDEX_PATH])
@pytest.mark.parametrize("configured", [False, True], ids=["default", "configured"])
@pytest.mark.parametrize(
    "kind", ["dict", "from_dict", "tuple", "custom_update", "custom_replacement"]
)
def test_generated_parameters_reject_constructor_reforms(
    projection, path, configured, kind
):
    with pytest.raises(ValueError, match="generated.*CapitalGainsProjection"):
        Simulation(
            situation={"capital_gains": {2024: 100_000}},
            capital_gains_projection=projection if configured else None,
            reform=generated_parameter_reform(path, kind),
        )


@pytest.mark.parametrize("path", [CGT_GROWTH_PATH, CGT_INDEX_PATH])
@pytest.mark.parametrize("configured", [False, True], ids=["default", "configured"])
@pytest.mark.parametrize("before_data_load", [False, True])
def test_generated_parameters_reject_scenario_parameter_changes(
    projection, path, configured, before_data_load
):
    with pytest.raises(ValueError, match="generated.*CapitalGainsProjection"):
        Simulation(
            situation={"capital_gains": {2024: 100_000}},
            capital_gains_projection=projection if configured else None,
            scenario=Scenario(
                parameter_changes={path: {"2026": 0.10}},
                applied_before_data_load=before_data_load,
            ),
        )


@pytest.mark.parametrize("path", [CGT_GROWTH_PATH, CGT_INDEX_PATH])
@pytest.mark.parametrize("configured", [False, True], ids=["default", "configured"])
@pytest.mark.parametrize(
    "route",
    [
        "dict",
        "custom_update",
        "custom_replacement",
        "parameter_changes",
        "scenario_apply",
    ],
)
def test_generated_parameters_reject_runtime_changes(
    projection, path, configured, route
):
    simulation = Simulation(
        situation={"capital_gains": {2024: 100_000}},
        capital_gains_projection=projection if configured else None,
    )
    with pytest.raises(ValueError, match="generated.*CapitalGainsProjection"):
        if route == "parameter_changes":
            simulation.apply_parameter_changes({path: {"2026": 0.10}})
        elif route == "scenario_apply":
            # On an already-built simulation, parameter_changes accepts a
            # scalar or nested parameter children, rather than year-keyed values.
            Scenario(parameter_changes={path: 0.10}).apply(simulation)
        else:
            simulation.apply_reform(generated_parameter_reform(path, route))


@pytest.mark.parametrize("path", [CGT_GROWTH_PATH, CGT_INDEX_PATH])
@pytest.mark.parametrize("configured", [False, True], ids=["default", "configured"])
def test_generated_parameters_reject_runtime_scenario_modifier_replacement(
    projection, path, configured
):
    from policyengine_core.parameters import Parameter

    simulation = Simulation(
        situation={"capital_gains": {2024: 100_000}},
        capital_gains_projection=projection if configured else None,
    )

    def replace_generated(simulation):
        parent_path, name = path.rsplit(".", 1)
        parent = simulation.tax_benefit_system.parameters.get_child(parent_path)
        parent.children.pop(name)
        parent.add_child(name, Parameter(path, data={"values": {"2026-01-01": 0.50}}))

    with pytest.raises(ValueError, match="generated.*CapitalGainsProjection"):
        Scenario(simulation_modifier=replace_generated).apply(simulation)


def test_runtime_scenario_modifier_supports_simulations_without_projection_hook():
    from types import SimpleNamespace

    simulation = SimpleNamespace(modified=False)

    def modifier(simulation):
        simulation.modified = True

    Scenario(simulation_modifier=modifier).apply(simulation)
    assert simulation.modified
    assert not hasattr(simulation, "_scenario_apply_to_built_simulation")


def test_dated_reform_cache_does_not_share_projection_configuration(projection):
    """The same dated tax reform must retain each caller's gains assumptions."""
    changes = {"gov.hmrc.cgt.annual_exempt_amount": {"2026": 6_123}}
    simulations = [
        Simulation(
            situation={"capital_gains": {2024: 100_000}},
            capital_gains_projection=configuration,
            reform=changes,
        )
        for configuration in (None, projection, None)
    ]
    default, configured, default_again = simulations
    index = default.tax_benefit_system.parameters.gov.economic_assumptions.indices.obr.per_capita.gdp
    default_expected = 100_000 * index(2026) / index(2024)
    configured_expected = (
        100_000
        * aggregate_factor(projection, 2026)
        / population_factor(configured.tax_benefit_system.parameters, 2024, 2026)
    )
    for simulation, expected in (
        (default, default_expected),
        (configured, configured_expected),
        (default_again, default_expected),
    ):
        assert (
            simulation.tax_benefit_system.parameters.gov.hmrc.cgt.annual_exempt_amount(
                2026
            )
            == pytest.approx(6_123)
        )
        assert simulation.calculate("capital_gains_before_response", 2026)[
            0
        ] == pytest.approx(expected, rel=1e-6)
        assert simulation.baseline.calculate("capital_gains_before_response", 2026)[
            0
        ] == pytest.approx(expected, rel=1e-6)
    assert configured.capital_gains_projection_metadata[
        "configuration_fingerprint"
    ] == (projection.fingerprint)
    assert (
        default_again.capital_gains_projection_metadata["name"]
        == (default.capital_gains_projection_metadata["name"])
    )
    assert default_expected != pytest.approx(configured_expected)


def test_shared_horizon_extension_preserves_finite_cgt_boundary(dataset, monkeypatch):
    from policyengine_uk.data import economic_assumptions

    # Model #2376's integration without importing its unmerged horizon change.
    monkeypatch.setattr(economic_assumptions, "PROJECTION_END_YEAR", 2032)
    default = Simulation(dataset=dataset)
    finite = Simulation(dataset=dataset, capital_gains_projection=obr_eot_projection())
    assert default.dataset.years == list(range(2024, 2033))
    assert finite.dataset.years == list(range(2024, 2031))
    with pytest.raises(ValueError, match="supports.*2030"):
        extend_single_year_dataset(
            dataset, finite.tax_benefit_system.parameters, end_year=2032
        )
    with pytest.raises(ValueError, match="supports.*2030"):
        finite.calculate("capital_gains_before_response", 2031)


def test_supplied_gains_report_unused_projection_without_changing_values(dataset):
    """A selected scenario must not claim credit for GDP-preprojected inputs."""
    import warnings

    materialized = extend_single_year_dataset(
        dataset, CountryTaxBenefitSystem().parameters, end_year=2030
    )
    original = Simulation(dataset=materialized)
    expected = {
        variable: original.calculate(variable, 2026).copy() for variable in INPUTS
    }
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        simulation = Simulation(
            dataset=materialized, capital_gains_projection=obr_eot_projection()
        )
        # Inspecting configuration is not an attempt to project a requested year.
        initial_metadata = simulation.capital_gains_projection_metadata
        assert not caught
        for variable in INPUTS:
            np.testing.assert_array_equal(
                simulation.calculate(variable, 2026), expected[variable]
            )
        first_warning_count = len(caught)
        simulation.calculate("capital_gains_before_response", 2026)
        assert len(caught) == first_warning_count

    application = initial_metadata["application"]
    assert initial_metadata["configuration_scope"] == "configured_assumptions"
    for variable in INPUTS:
        record = application["by_variable"][variable]["2026"]
        assert record["status"] == "supplied"
        assert record["projection_fingerprint"] is None
    assert application["by_period"]["2026"]["status"] == "supplied"
    assert set(application["by_period"]["2026"]["covered_variables"]) == set(INPUTS)
    unused = [
        warning
        for warning in caught
        if warning.category.__name__ == "UnusedCapitalGainsProjectionWarning"
    ]
    assert len(unused) == 1
    assert "supplied" in str(unused[0].message).lower()


def test_single_year_extension_records_applied_projection(dataset, projection):
    simulation = Simulation(dataset=dataset, capital_gains_projection=projection)
    metadata = simulation.capital_gains_projection_metadata
    records = metadata["application"]["by_variable"]
    for variable in INPUTS:
        assert records[variable]["2024"]["status"] == "supplied"
        for year in (2025, 2026, 2027):
            record = records[variable][str(year)]
            assert record["status"] == "projected"
            assert record["method"] == "dataset_extension"
            assert record["source_period"] is not None
            assert record["projection_fingerprint"] == metadata["fingerprint"]
            expected = dataset.person[variable] * aggregate_factor(projection, year)
            expected /= population_factor(
                simulation.tax_benefit_system.parameters, 2024, year
            )
            assert simulation.calculate(variable, year) == pytest.approx(
                expected, rel=1e-6
            )
    assert metadata["application"]["by_period"]["2026"]["status"] == "projected"
    # Returning provenance does not expose the simulation's mutable records.
    records[INPUTS[0]]["2026"]["status"] = "corrupted"
    assert (
        simulation.capital_gains_projection_metadata["application"]["by_variable"][
            INPUTS[0]
        ]["2026"]["status"]
        == "projected"
    )


def test_household_projection_records_mixed_components_and_periods(projection):
    import warnings

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        simulation = Simulation(
            situation={
                "capital_gains": {2024: 100_000, 2026: 0},
                "capital_gains_badr": {2024: 10_000},
            },
            capital_gains_projection=projection,
        )
        simulation.capital_gains_projection_metadata
        assert not caught
        # Calculate a projected component before the explicit zero so the
        # completed calculations demonstrate mixed application in the year.
        assert simulation.calculate("capital_gains_badr", 2026)[0] > 10_000
        assert simulation.calculate("capital_gains_before_response", 2026)[0] == 0
        assert simulation.calculate("capital_gains_residential_property", 2026)[0] == 0
        assert simulation.calculate("capital_gains_before_response", 2025)[0] > 100_000

    application = simulation.capital_gains_projection_metadata["application"]
    records = application["by_variable"]
    assert records["capital_gains_before_response"]["2026"]["status"] == "supplied"
    for variable, year in (
        ("capital_gains_before_response", "2025"),
        ("capital_gains_badr", "2026"),
    ):
        assert records[variable][year]["status"] == "projected"
        assert records[variable][year]["method"] == "input_uprating"
        assert records[variable][year]["source_period"] == "2024"
    assert records["capital_gains_residential_property"]["2026"]["status"] == "default"
    assert application["by_period"]["2026"]["status"] == "mixed"
    assert not [
        warning
        for warning in caught
        if warning.category.__name__ == "UnusedCapitalGainsProjectionWarning"
    ]


def test_absent_gains_do_not_claim_projection_or_warn(projection):
    import warnings

    simulation = Simulation(situation={"age": 45}, capital_gains_projection=projection)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for variable in INPUTS:
            assert simulation.calculate(variable, 2031)[0] == 0
    records = simulation.capital_gains_projection_metadata["application"]["by_variable"]
    for variable in INPUTS:
        record = records[variable]["2031"]
        assert record["status"] == "default"
        assert record["projection_fingerprint"] is None
    assert not [
        warning
        for warning in caught
        if warning.category.__name__ == "UnusedCapitalGainsProjectionWarning"
    ]


def test_an_uncached_default_is_recorded_until_its_value_is_deleted_or_superseded(
    projection,
):
    """From policyengine-core 3.34.10 a root simulation leaves a fallback
    default uncached (policyengine-core#552), so the record of a default
    calculation must not depend on the holder storing it (#2971). The record
    ends where the stored default ended on core 3.34.9: when that year's
    calculated value is deleted, reset or dropped, or an earlier input
    supersedes it."""
    variable = "capital_gains_before_response"
    simulation = Simulation(situation={"age": 45}, capital_gains_projection=projection)
    default_record = {
        "status": "default",
        "method": "default",
        "source_period": None,
        "projection_fingerprint": None,
    }

    def record_for(year):
        by_variable = simulation.capital_gains_projection_metadata["application"][
            "by_variable"
        ]
        return by_variable.get(variable, {}).get(year)

    simulation.calculate(variable, 2026)
    assert record_for("2026") == default_record
    # Deleting another year's values leaves it; deleting its own year ends it.
    simulation.delete_arrays(variable, 2030)
    assert record_for("2026") == default_record
    simulation.delete_arrays(variable, 2026)
    assert record_for("2026") is None
    # Resetting or dropping the calculated values ends it too.
    for discard_calculated_values in (
        simulation.reset_calculations,
        simulation.drop_computed_arrays,
    ):
        simulation.calculate(variable, 2026)
        assert record_for("2026") == default_record
        discard_calculated_values()
        assert record_for("2026") is None
    # An earlier input means 2026 would now be projected from it, so the
    # default no longer describes 2026 until 2026 is calculated again.
    simulation.calculate(variable, 2026)
    simulation.set_input(variable, 2025, [100_000])
    assert record_for("2026") is None
    simulation.calculate(variable, 2026)
    assert record_for("2026")["status"] == "projected"
    assert record_for("2026")["source_period"] == "2025"


def test_a_situation_build_records_no_default_from_its_input_snapshot(projection):
    """Building from a situation stores a snapshot of its inputs at the
    default input year (2025), which calculates each supplied input variable
    there. With gains supplied only for 2026, 2025 gets the default, which
    core never stored, even before 3.34.10 (a later year holds an input), so
    the build adds no record for it (#2971)."""
    simulation = Simulation(
        situation={"capital_gains_before_response": {2026: 50_000}},
        capital_gains_projection=projection,
    )
    by_variable = simulation.capital_gains_projection_metadata["application"][
        "by_variable"
    ]
    assert set(by_variable) == {"capital_gains_before_response"}
    assert set(by_variable["capital_gains_before_response"]) == {"2026"}


def test_projection_provenance_survives_cache_and_input_replacement(projection):
    import warnings

    simulation = Simulation(
        situation={"capital_gains": {2024: 100_000}},
        capital_gains_projection=projection,
    )
    first = simulation.calculate("capital_gains_before_response", 2026).copy()
    first_record = simulation.capital_gains_projection_metadata["application"][
        "by_variable"
    ]["capital_gains_before_response"]["2026"]
    np.testing.assert_array_equal(
        simulation.calculate("capital_gains_before_response", 2026), first
    )
    assert (
        simulation.capital_gains_projection_metadata["application"]["by_variable"][
            "capital_gains_before_response"
        ]["2026"]
        == first_record
    )
    assert first_record["status"] == "projected"

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        simulation.set_input("capital_gains_before_response", 2026, [0])
        assert simulation.calculate("capital_gains_before_response", 2026)[0] == 0
    replacement = simulation.capital_gains_projection_metadata["application"][
        "by_variable"
    ]["capital_gains_before_response"]["2026"]
    assert replacement["status"] == "supplied"
    assert replacement["projection_fingerprint"] is None
    simulation.delete_arrays("capital_gains_before_response", 2026)
    np.testing.assert_array_equal(
        simulation.calculate("capital_gains_before_response", 2026), first
    )
    assert (
        simulation.capital_gains_projection_metadata["application"]["by_variable"][
            "capital_gains_before_response"
        ]["2026"]["status"]
        == "projected"
    )


def test_projection_application_records_are_independent_of_baseline(projection):
    simulation = Simulation(
        situation={"capital_gains": {2024: 100_000}},
        capital_gains_projection=projection,
        reform={"gov.hmrc.cgt.higher_rate": {"2026": 0.4}},
    )
    baseline_before = simulation.baseline.capital_gains_projection_metadata
    expected = simulation.calculate("capital_gains_before_response", 2026)
    assert simulation.baseline.capital_gains_projection_metadata == baseline_before
    actual = simulation.baseline.calculate("capital_gains_before_response", 2026)
    np.testing.assert_array_equal(actual, expected)
    assert (
        simulation.capital_gains_projection_metadata["application"]
        == (simulation.baseline.capital_gains_projection_metadata["application"])
    )
    clone = simulation.clone()
    clone.calculate("capital_gains_before_response", 2027)
    original_records = simulation.capital_gains_projection_metadata["application"][
        "by_variable"
    ]["capital_gains_before_response"]
    assert "2027" not in original_records


def test_cached_dataset_extension_retains_application_provenance(
    dataset, projection, monkeypatch, tmp_path
):
    import policyengine_uk.simulation as simulation_module

    path = tmp_path / "synthetic.h5"
    dataset.save(str(path))
    monkeypatch.setattr(simulation_module, "_url_dataset_cache", {})
    downloads = []

    def download(**kwargs):
        downloads.append(kwargs)
        return str(path)

    monkeypatch.setattr(simulation_module, "download_huggingface_dataset", download)
    source = "hf://synthetic/uk/synthetic.h5"
    first = Simulation(dataset=source, capital_gains_projection=projection)
    second = Simulation(dataset=source, capital_gains_projection=projection)
    assert len(downloads) == 1
    for simulation in (first, second):
        metadata = simulation.capital_gains_projection_metadata
        record = metadata["application"]["by_variable"][
            "capital_gains_before_response"
        ]["2026"]
        assert record["status"] == "projected"
        assert record["method"] == "dataset_extension"
        assert record["projection_fingerprint"] == metadata["fingerprint"]
    np.testing.assert_array_equal(
        first.calculate("capital_gains_before_response", 2026),
        second.calculate("capital_gains_before_response", 2026),
    )


@pytest.mark.parametrize("data_source", ["household", "dataset"])
def test_runtime_population_reform_reports_fingerprint_actually_applied(
    projection, dataset, data_source
):
    kwargs = (
        {"situation": situation_from(dataset)}
        if data_source == "household"
        else {"dataset": dataset}
    )
    simulation = Simulation(capital_gains_projection=projection, **kwargs)
    before = simulation.calculate("capital_gains_before_response", 2026).copy()
    old_fingerprint = simulation.capital_gains_projection_metadata["fingerprint"]
    simulation.apply_reform(
        {"gov.economic_assumptions.yoy_growth.ons.population": {"2026": 0.05}}
    )
    after = simulation.calculate("capital_gains_before_response", 2026)
    metadata = simulation.capital_gains_projection_metadata
    record = metadata["application"]["by_variable"]["capital_gains_before_response"][
        "2026"
    ]
    assert metadata["fingerprint"] != old_fingerprint
    if data_source == "household":
        expected = dataset.person["capital_gains_before_response"]
        expected = (
            expected
            * aggregate_factor(projection, 2026)
            / population_factor(simulation.tax_benefit_system.parameters, 2024, 2026)
        )
        assert after == pytest.approx(expected, rel=1e-6)
        assert after[0] != pytest.approx(before[0])
        assert record["projection_fingerprint"] == metadata["fingerprint"]
    else:
        np.testing.assert_array_equal(after, before)
        assert record["projection_fingerprint"] == old_fingerprint
    assert record["status"] == "projected"


def test_default_component_does_not_warn_about_other_supplied_gains(projection):
    import warnings

    simulation = Simulation(
        situation={"capital_gains": {2024: 100_000, 2026: 120_000}},
        capital_gains_projection=projection,
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        assert simulation.calculate("capital_gains_residential_property", 2026)[0] == 0
    assert not [
        warning
        for warning in caught
        if warning.category.__name__ == "UnusedCapitalGainsProjectionWarning"
    ]
    with pytest.warns(UserWarning, match="supplied"):
        assert simulation.calculate("capital_gains_before_response", 2026)[0] == 120_000


def test_frozen_dataset_does_not_retain_extension_application_claim(
    dataset, projection
):
    from policyengine_uk.scenarios import no_economic_assumptions

    projected = Simulation(dataset=dataset, capital_gains_projection=projection)
    frozen = Simulation(dataset=projected.dataset, scenario=no_economic_assumptions)
    for variable in INPUTS:
        assert frozen.calculate(variable, 2026) == pytest.approx(
            dataset.person[variable], rel=1e-6
        )
        record = frozen.capital_gains_projection_metadata["application"]["by_variable"][
            variable
        ]["2026"]
        assert record["status"] == "unknown"
        assert record["projection_fingerprint"] is None
    # Freezing a copy must not change the original simulation's receipt.
    original = projected.capital_gains_projection_metadata
    assert (
        original["application"]["by_variable"]["capital_gains_before_response"]["2026"][
            "projection_fingerprint"
        ]
        == original["fingerprint"]
    )


@pytest.mark.parametrize("route", ["neutralize_variable", "synthetic_abolition"])
def test_neutralized_supplied_gains_report_default_without_unused_warning(
    projection, route
):
    import warnings

    from policyengine_core.parameters import Parameter, ParameterNode
    from policyengine_core.reforms import Reform
    from policyengine_uk.variables.gov.hmrc.capital_gains_tax.capital_gains_before_response import (
        capital_gains_before_response,
    )

    class NeutralizeGains(Reform):
        def apply(self):
            if route == "neutralize_variable":
                self.neutralize_variable("capital_gains_before_response")
            else:
                # Core omits input variables from its generated abolition flags.
                # Add one explicitly to exercise its parameter-based default route.
                if "abolitions" not in self.parameters.gov.children:
                    self.parameters.gov.add_child(
                        "abolitions", ParameterNode("gov.abolitions", data={})
                    )
                self.parameters.gov.abolitions.add_child(
                    "capital_gains_before_response",
                    Parameter(
                        "gov.abolitions.capital_gains_before_response",
                        data={"values": {"2026-01-01": True}},
                    ),
                )

    class RestoreGains(Reform):
        def apply(self):
            self.replace_variable(capital_gains_before_response)

    simulation = Simulation(
        situation={"capital_gains": {2024: 100_000, 2026: 120_000}},
        capital_gains_projection=projection,
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        simulation.apply_reform(NeutralizeGains)
        assert simulation.calculate("capital_gains_before_response", 2026)[0] == 0
        record = simulation.capital_gains_projection_metadata["application"][
            "by_variable"
        ]["capital_gains_before_response"]["2026"]
        simulation.delete_arrays("capital_gains_before_response", 2030)
        after_delete = simulation.capital_gains_projection_metadata["application"][
            "by_variable"
        ]["capital_gains_before_response"]["2026"]
        assert after_delete == record
        simulation.set_input("capital_gains_before_response", 2026, [555])
        after_replacement = simulation.capital_gains_projection_metadata["application"][
            "by_variable"
        ]["capital_gains_before_response"]["2026"]
        assert after_replacement == record
        assert simulation.calculate("capital_gains_before_response", 2026)[0] == 0
    assert record["status"] == "default"
    assert record["method"] == "default"
    assert record["projection_fingerprint"] is None
    assert not [
        warning
        for warning in caught
        if warning.category.__name__ == "UnusedCapitalGainsProjectionWarning"
    ]
    if route == "neutralize_variable":
        simulation.apply_reform(RestoreGains)
    else:
        simulation.apply_reform(
            {"gov.abolitions.capital_gains_before_response": {"2026": False}}
        )
    # Core ignores inputs to a neutralized variable
    # (TaxBenefitSystem.neutralize_variable), so it drops the 555 set under
    # NeutralizeGains and the restored variable reads the situation's 120,000.
    # The abolition parameter leaves the variable's definition in place, so
    # core stores that 555.
    expected = 120_000 if route == "neutralize_variable" else 555
    with pytest.warns(UserWarning, match="supplied"):
        assert (
            simulation.calculate("capital_gains_before_response", 2026)[0] == expected
        )
    restored_record = simulation.capital_gains_projection_metadata["application"][
        "by_variable"
    ]["capital_gains_before_response"]["2026"]
    assert restored_record["status"] == "supplied"
    assert restored_record["projection_fingerprint"] is None


def test_restoring_neutralized_projection_preserves_applied_fingerprint(
    dataset, projection
):
    from policyengine_core.reforms import Reform
    from policyengine_uk.variables.gov.hmrc.capital_gains_tax.capital_gains_before_response import (
        capital_gains_before_response,
    )

    class NeutralizeGains(Reform):
        def apply(self):
            self.neutralize_variable("capital_gains_before_response")

    class RestoreGains(Reform):
        def apply(self):
            self.replace_variable(capital_gains_before_response)

    simulation = Simulation(dataset=dataset, capital_gains_projection=projection)
    original = simulation.calculate("capital_gains_before_response", 2026).copy()
    original_record = simulation.capital_gains_projection_metadata["application"][
        "by_variable"
    ]["capital_gains_before_response"]["2026"]
    simulation.apply_reform(NeutralizeGains)
    np.testing.assert_array_equal(
        simulation.calculate("capital_gains_before_response", 2026), np.zeros(3)
    )
    neutralized_record = simulation.capital_gains_projection_metadata["application"][
        "by_variable"
    ]["capital_gains_before_response"]["2026"]
    assert neutralized_record["status"] == "default"
    assert neutralized_record["projection_fingerprint"] is None
    simulation.delete_arrays("capital_gains_before_response", 2030)
    assert (
        simulation.capital_gains_projection_metadata["application"]["by_variable"][
            "capital_gains_before_response"
        ]["2026"]
        == neutralized_record
    )
    simulation.apply_reform(RestoreGains)
    np.testing.assert_array_equal(
        simulation.calculate("capital_gains_before_response", 2026), original
    )
    restored_record = simulation.capital_gains_projection_metadata["application"][
        "by_variable"
    ]["capital_gains_before_response"]["2026"]
    assert restored_record == original_record


def test_failed_population_override_preserves_generated_projection_and_recovers():
    from policyengine_uk.utils.dated_reforms import LegacyOverride

    population_path = "gov.economic_assumptions.yoy_growth.ons.population"
    projection = obr_eot_projection()
    simulation = Simulation(
        situation={"capital_gains": {2024: 100_000}},
        capital_gains_projection=projection,
    )
    original_values = simulation.calculate("capital_gains_before_response", 2026).copy()
    original_metadata = simulation.capital_gains_projection_metadata
    system = simulation.tax_benefit_system
    original_population = system.parameters.get_child(population_path)(2026)
    original_nodes = {
        path: system.parameters.get_child(path)
        for path in (CGT_GROWTH_PATH, CGT_INDEX_PATH)
    }
    original_factors = {path: node(2026) for path, node in original_nodes.items()}

    with pytest.raises(ValueError, match="population"):
        system.add_legacy_overrides([LegacyOverride(population_path, "2026", -1)])
    assert system.legacy_overrides == []
    assert system.parameters.get_child(population_path)(2026) == original_population
    for path, node in original_nodes.items():
        assert system.parameters.get_child(path) is node
        assert node(2026) == original_factors[path]
    assert simulation.capital_gains_projection_metadata == original_metadata
    simulation.delete_arrays("capital_gains_before_response", 2026)
    np.testing.assert_array_equal(
        simulation.calculate("capital_gains_before_response", 2026), original_values
    )

    simulation.apply_reform({population_path: {"2026": 0.05}})
    expected = (
        100_000
        * aggregate_factor(projection, 2026)
        / population_factor(system.parameters, 2024, 2026)
    )
    after = simulation.calculate("capital_gains_before_response", 2026)
    assert after[0] == pytest.approx(expected, rel=1e-6)
    assert after[0] != pytest.approx(original_values[0])
    assert (
        simulation.capital_gains_projection_metadata["fingerprint"]
        != (original_metadata["fingerprint"])
    )


@pytest.mark.parametrize(
    "source, expects_warning, status, has_supplied_inputs",
    [
        ("supplied_dataset", True, "supplied", True),
        ("projected_total", False, "mixed", False),
        ("mixed_inputs", False, "mixed", True),
        ("supplied_zero", True, "mixed", True),
        ("absent", False, "default", False),
    ],
)
def test_monthly_cgt_warning_and_period_application_summary(
    dataset, projection, source, expects_warning, status, has_supplied_inputs
):
    import warnings

    from policyengine_uk.data.capital_gains_projection import (
        UnusedCapitalGainsProjectionWarning,
    )

    if source == "supplied_dataset":
        supplied = extend_single_year_dataset(
            dataset, CountryTaxBenefitSystem().parameters, end_year=2027
        )
        simulation = Simulation(dataset=supplied, capital_gains_projection=projection)
    else:
        situations = {
            "projected_total": {"capital_gains": {2024: 100_000}},
            "mixed_inputs": {
                "capital_gains": {2024: 100_000, 2026: 120_000},
                "capital_gains_badr": {2024: 10_000},
            },
            "supplied_zero": {"capital_gains": {2026: 0}},
            "absent": {"age": {2024: 45}},
        }
        simulation = Simulation(
            situation=situations[source], capital_gains_projection=projection
        )

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        monthly = simulation.calculate("capital_gains_tax", "2026-01")
        unused = [
            w
            for w in caught
            if issubclass(w.category, UnusedCapitalGainsProjectionWarning)
        ]
        # Check the cold monthly call before an annual call could mask the bug.
        assert len(unused) == int(expects_warning)
        if unused:
            assert "for 2026:" in str(unused[0].message)
        annual = simulation.calculate("capital_gains_tax", 2026)
        simulation.calculate("capital_gains_tax", "2026-02")
        for variable in INPUTS:
            simulation.calculate(variable, 2026)
    assert monthly == pytest.approx(annual / 12, rel=1e-6)
    assert len(
        [
            w
            for w in caught
            if issubclass(w.category, UnusedCapitalGainsProjectionWarning)
        ]
    ) == int(expects_warning)
    summary = simulation.capital_gains_projection_metadata["application"]["by_period"][
        "2026"
    ]
    assert summary["status"] == status
    assert summary["has_supplied_inputs"] is has_supplied_inputs
    assert set(summary["covered_variables"]) == set(INPUTS)


def test_experimental_marker_changes_cache_identity_but_not_values(
    dataset, projection, monkeypatch, tmp_path
):
    import policyengine_uk.simulation as simulation_module

    experimental = replace(projection, experimental=True)
    assert projection.experimental is False
    assert projection.metadata["experimental"] is False
    assert experimental.fingerprint != projection.fingerprint
    assert experimental.annual_growth == projection.annual_growth
    assert (
        Simulation(situation={"age": 45}).capital_gains_projection_metadata[
            "experimental"
        ]
        is False
    )

    path = tmp_path / "synthetic.h5"
    dataset.save(str(path))
    monkeypatch.setattr(simulation_module, "_url_dataset_cache", {})
    downloads = []

    def download(**kwargs):
        downloads.append(kwargs)
        return str(path)

    monkeypatch.setattr(simulation_module, "download_huggingface_dataset", download)
    source = "hf://synthetic/uk/synthetic.h5"
    normal = Simulation(dataset=source, capital_gains_projection=projection)
    marked = Simulation(dataset=source, capital_gains_projection=experimental)
    repeated = Simulation(dataset=source, capital_gains_projection=projection)
    assert len(downloads) == 2
    normal_metadata = normal.capital_gains_projection_metadata
    marked_metadata = marked.capital_gains_projection_metadata
    assert normal_metadata["experimental"] is False
    assert marked_metadata["experimental"] is True
    assert normal_metadata["fingerprint"] != marked_metadata["fingerprint"]
    for name in ("annual_per_record_growth", "per_record_index"):
        assert normal_metadata[name] == marked_metadata[name]
    for variable in INPUTS:
        for other in (marked, repeated):
            np.testing.assert_array_equal(
                normal.calculate(variable, 2026), other.calculate(variable, 2026)
            )


def test_rebuilding_population_discards_old_projection_provenance(dataset, projection):
    import warnings

    from policyengine_uk.data.capital_gains_projection import (
        UnusedCapitalGainsProjectionWarning,
    )

    simulation = Simulation(
        situation={"capital_gains": {2026: 120_000}},
        capital_gains_projection=projection,
    )
    with pytest.warns(UnusedCapitalGainsProjectionWarning):
        simulation.calculate("capital_gains_before_response", 2026)
    original_metadata = simulation.capital_gains_projection_metadata
    rebuilt = simulation.clone()
    rebuilt.build_from_situation(situation_from(dataset))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        projected = rebuilt.calculate("capital_gains_before_response", 2026)
    assert not [
        w for w in caught if issubclass(w.category, UnusedCapitalGainsProjectionWarning)
    ]
    expected = (
        dataset.person["capital_gains_before_response"]
        * aggregate_factor(projection, 2026)
        / population_factor(rebuilt.tax_benefit_system.parameters, 2024, 2026)
    )
    assert projected == pytest.approx(expected, rel=1e-6)
    record = rebuilt.capital_gains_projection_metadata["application"]["by_variable"][
        "capital_gains_before_response"
    ]["2026"]
    assert record["status"] == "projected"
    assert record["source_period"] == "2024"
    assert simulation.capital_gains_projection_metadata == original_metadata
    np.testing.assert_array_equal(
        simulation.calculate("capital_gains_before_response", 2026), [120_000]
    )

    with warnings.catch_warnings(record=True) as rebuild_warnings:
        warnings.simplefilter("always")
        rebuilt.build_from_situation(
            {
                "people": {"person": {"capital_gains_before_response": {2026: 50_000}}},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        fresh = rebuilt.capital_gains_projection_metadata["application"]
    assert not rebuild_warnings
    assert set(fresh["by_variable"]) == {"capital_gains_before_response"}
    assert set(fresh["by_variable"]["capital_gains_before_response"]) == {"2026"}
    assert (
        fresh["by_variable"]["capital_gains_before_response"]["2026"]["status"]
        == "supplied"
    )
    assert fresh["by_period"]["2026"]["has_supplied_inputs"] is True
    with pytest.warns(UnusedCapitalGainsProjectionWarning) as caught:
        assert rebuilt.calculate("capital_gains_before_response", 2026)[0] == 50_000
        rebuilt.calculate("capital_gains_before_response", 2026)
    assert len(caught) == 1
    record = rebuilt.capital_gains_projection_metadata["application"]["by_variable"][
        "capital_gains_before_response"
    ]["2026"]
    assert record["status"] == "supplied"
    assert record["projection_fingerprint"] is None


def _cgt_records(simulation, variable):
    return simulation.capital_gains_projection_metadata["application"][
        "by_variable"
    ].get(variable, {})


def test_cgt_move_keeps_named_branch_only_values():
    donor, recipient, _ = COMPONENTS
    root = Simulation(situation={"age": 45})
    branch = root.get_branch("review")
    year = period(2026)
    gains = branch.calculate(donor, year)

    root.move_values(donor, recipient)

    np.testing.assert_array_equal(branch.get_array(donor, year), gains)
    assert branch.get_array(recipient, year) is None
    assert _cgt_records(branch, donor)["2026"]["status"] == "default"


@pytest.mark.parametrize("case", ["neutralised", "named-branch-only", "multi-period"])
def test_non_cgt_move_matches_main(case):
    """Pin main's current behaviour when moving other variables."""
    donor = "employment_income"
    recipient = "employment_income_before_lsr"
    root = Simulation(situation={"age": 45})
    year = period(2026)
    two_years = period("year:2026:2")
    simulation = root
    if case == "neutralised":
        root.set_input(donor, year, [120])
        root.tax_benefit_system.neutralize_variable(donor)
        np.testing.assert_array_equal(
            get_stored_array(root.get_holder(donor), year, "default"), [120]
        )
        root.move_values(donor, recipient)
    elif case == "named-branch-only":
        simulation = root.get_branch("review")
        simulation.set_input(donor, year, [100])
        with pytest.raises(ValueError, match="input contains NaN values") as error:
            root.move_values(donor, recipient)
        print(case, str(error.value))
    else:
        root.set_input(donor, two_years, [450])
        root.set_input(donor, year, [120])
        with pytest.raises(ValueError, match="input contains NaN values") as error:
            root.move_values(donor, recipient)
        print(case, str(error.value))

    periods = (year, two_years) if case == "multi-period" else (year,)
    observed = {}
    for variable in (donor, recipient):
        holder = simulation.get_holder(variable)
        for stored_period in periods:
            array = get_stored_array(holder, stored_period, simulation.branch_name)
            observed[variable, str(stored_period)] = (
                array.tolist() if array is not None else None
            )
    print(case, observed)
    if case == "neutralised":
        assert observed == {(donor, "2026"): None, (recipient, "2026"): [0.0]}
    elif case == "named-branch-only":
        assert observed == {(donor, "2026"): [100.0], (recipient, "2026"): None}
    else:
        assert observed == {
            (donor, "2026"): None,
            (donor, "year:2026:2"): None,
            (recipient, "2026"): None,
            (recipient, "year:2026:2"): [450.0],
        }


def test_cgt_move_reads_neutralised_donors_stored_input():
    donor, recipient, _ = COMPONENTS
    simulation = Simulation(situation={"age": 45, donor: {2026: 120}})
    year = period(2026)
    simulation.tax_benefit_system.neutralize_variable(donor)

    simulation.move_values(donor, recipient)

    assert get_stored_array(simulation.get_holder(donor), year, "default") is None
    np.testing.assert_array_equal(simulation.get_array(recipient, year), [120])
    assert _cgt_records(simulation, recipient)["2026"]["status"] == "supplied"


@pytest.mark.parametrize("monthly", [False, True], ids=["annual", "monthly-recipient"])
def test_cgt_move_keeps_contained_and_containing_inputs(monthly):
    donor, recipient, _ = COMPONENTS
    simulation = Simulation(situation={"age": 45})
    if monthly:

        class capital_gains_residential_property(Variable):
            definition_period = MONTH

        class MonthlyResidentialGains(Reform):
            def apply(self):
                self.update_variable(capital_gains_residential_property)

        simulation.apply_reform(MonthlyResidentialGains)
    inputs = [(period("year:2026:2"), [450]), (period(2026), [120])]
    for year, amount in inputs:
        simulation.set_input(donor, year, amount)

    simulation.move_values(donor, recipient)

    for year, amount in inputs:
        assert simulation.get_array(donor, year) is None
        if not monthly:
            np.testing.assert_array_equal(simulation.get_array(recipient, year), amount)
    if monthly:
        assert simulation.calculate(recipient, 2026)[0] == pytest.approx(120)
        assert simulation.calculate(recipient, 2027)[0] == pytest.approx(330)


def test_cgt_move_orders_periods_past_year_9999():
    donor, recipient, _ = COMPONENTS
    simulation = Simulation(situation={"age": 45})
    amounts = {"year:9999:2": [450], "9999": [120]}
    for year, amount in amounts.items():
        simulation.set_input(donor, year, amount)

    simulation.move_values(donor, recipient)

    for year, amount in amounts.items():
        assert simulation.get_array(donor, year) is None
        np.testing.assert_array_equal(simulation.get_array(recipient, year), amount)
        assert _cgt_records(simulation, recipient)[year]["status"] == "supplied"


def test_cgt_move_reads_disk_slots_one_at_a_time(tmp_path, monkeypatch):
    donor, recipient, _ = COMPONENTS
    simulation = Simulation(situation={"age": 45})
    holder = simulation.get_holder(donor)
    holder._disk_storage = OnDiskStorage(str(tmp_path), preserve_storage_dir=True)
    holder._on_disk_storable = True
    simulation.memory_config = SimpleNamespace(max_memory_occupation_pc=-1)
    years = [period(2025), period(2026)]
    for year in years:
        simulation.set_input(donor, year, [100])
    holder._on_disk_storable = False
    simulation.memory_config = None

    events = []
    registry = simulation._user_input_keys
    decode = OnDiskStorage._decode_file
    set_input = simulation.set_input

    def disk_read(storage, file):
        events.append("read")
        return decode(storage, file)

    def target_write(variable, year, amount):
        if variable == recipient:
            events.append(year)
            assert simulation._user_input_keys is registry
        set_input(variable, year, amount)

    monkeypatch.setattr(OnDiskStorage, "_decode_file", disk_read)
    monkeypatch.setattr(simulation, "set_input", target_write)
    simulation.move_values(donor, recipient)

    assert events == ["read", years[0], "read", years[1]]
    assert simulation._user_input_keys is registry
    for year in years:
        assert simulation.get_array(donor, year) is None
        np.testing.assert_array_equal(simulation.get_array(recipient, year), [100])


def test_cgt_move_reads_all_donors_before_recipient_branch_invalidation():
    _, recipient, donor = COMPONENTS
    root = Simulation(situation={"age": 45, donor: {2025: 100}, recipient: {2025: 10}})
    root.calculate(recipient, 2025)
    year = period(2026)
    amount = root.calculate(donor, year).copy()
    branch = root.get_branch("review")

    root.move_values(donor, recipient)

    np.testing.assert_array_equal(
        get_stored_array(branch.get_holder(recipient), year, branch.branch_name),
        amount,
    )
    record = _cgt_records(branch, recipient)["2026"]
    assert record["status"] == "projected"
    assert record["source_period"] == "2025"


def test_cgt_move_transfers_origin_to_each_month_written():
    class capital_gains_residential_property(Variable):
        definition_period = MONTH

    class MonthlyResidentialGains(Reform):
        def apply(self):
            self.update_variable(capital_gains_residential_property)

    _, recipient, donor = COMPONENTS
    simulation = Simulation(situation={"age": 45, donor: {2025: 100}})
    simulation.apply_reform(MonthlyResidentialGains)
    simulation.calculate(donor, 2026)
    origin = _cgt_records(simulation, donor)["2026"]
    assert origin["status"] == "projected"

    simulation.move_values(donor, recipient)

    records = _cgt_records(simulation, recipient)
    assert {
        month: records[month] for month in records if month.startswith("2026-")
    } == {f"2026-{month:02d}": origin for month in range(1, 13)}


def test_cgt_move_transfers_origin_when_a_recipient_handler_partially_writes():
    class capital_gains_residential_property(Variable):
        definition_period = MONTH

        def set_input(holder, requested, amount):
            if requested == period(2025):
                set_input_divide_by_period(holder, requested, amount)
                return
            holder.set_input(requested.first_month, amount)
            raise RuntimeError("partial residential gains write")

    class MonthlyResidentialGains(Reform):
        def apply(self):
            self.update_variable(capital_gains_residential_property)

    _, recipient, donor = COMPONENTS
    simulation = Simulation(situation={"age": 45, donor: {2025: 100}})
    simulation.apply_reform(MonthlyResidentialGains)
    year = period(2026)
    amount = simulation.calculate(donor, year).copy()
    origin = _cgt_records(simulation, donor)["2026"]
    assert origin["status"] == "projected"

    with pytest.raises(RuntimeError, match="partial residential gains write"):
        simulation.move_values(donor, recipient)

    np.testing.assert_array_equal(simulation.get_array(donor, year), amount)
    np.testing.assert_array_equal(simulation.get_array(recipient, "2026-01"), amount)
    assert simulation.get_array(recipient, "2026-02") is None
    assert _cgt_records(simulation, recipient)["2026-01"] == origin


def test_cgt_move_records_writes_only_to_its_recipient():
    other, recipient, donor = COMPONENTS

    class capital_gains_residential_property(Variable):
        definition_period = MONTH

        def set_input(holder, requested, amount):
            month = requested.first_month
            holder.set_input(month, amount)
            holder.simulation.get_holder(other)._set(month, amount)

    class MonthlyResidentialGains(Reform):
        def apply(self):
            self.update_variable(capital_gains_residential_property)

    simulation = Simulation(situation={"age": 45, donor: {2025: 100}})
    simulation.apply_reform(MonthlyResidentialGains)
    simulation.calculate(donor, 2026)
    origin = _cgt_records(simulation, donor)["2026"]
    assert origin["status"] == "projected"

    simulation.move_values(donor, recipient)

    assert _cgt_records(simulation, recipient)["2026-01"] == origin
    assert _cgt_records(simulation, other)["2026-01"]["status"] == "supplied"


def test_cgt_move_keeps_existing_origin_when_recipient_ignores_write():
    donor, recipient, _ = COMPONENTS
    simulation = Simulation(
        situation={"age": 45, donor: {2025: 100}, recipient: {2026: 120}}
    )
    year = period(2026)
    simulation.calculate(donor, year)
    origin = _cgt_records(simulation, recipient)["2026"]
    assert origin["status"] == "supplied"
    system = simulation.tax_benefit_system
    system.neutralize_variable(recipient)

    with pytest.warns(Warning, match="ignored"):
        simulation.move_values(donor, recipient)

    system.replace_variable(capital_gains_residential_property)
    np.testing.assert_array_equal(simulation.get_array(recipient, year), [120])
    assert _cgt_records(simulation, recipient)["2026"] == origin


def test_cgt_move_uses_origin_of_the_physical_default_slot():
    donor, shadowed, recipient = COMPONENTS
    root = Simulation(situation={"age": 45, donor: {2025: 100}})
    year = period(2026)
    amount = root.calculate(donor, year).copy()
    root.move_values(donor, shadowed)
    origin = _cgt_records(root, shadowed)["2026"]
    assert origin["status"] == "projected"
    branch = root.get_branch("review")
    branch.set_input(shadowed, year, [9])

    branch.move_values(shadowed, recipient)

    np.testing.assert_array_equal(branch.get_array(recipient, year), amount)
    np.testing.assert_array_equal(branch.get_array(shadowed, year), [9])
    assert _cgt_records(branch, recipient)["2026"] == origin
    assert _cgt_records(branch, shadowed)["2026"]["status"] == "supplied"
    assert _cgt_records(root, shadowed)["2026"] == origin


def test_cgt_move_reports_unknown_origin_for_a_stale_default_cache():
    class capital_gains_badr(Variable):
        default_value = 1.0

    donor, recipient, _ = COMPONENTS
    simulation = Simulation(situation={"age": 45})
    year = period(2026)
    amount = simulation.calculate(donor, year)
    assert _cgt_records(simulation, donor)["2026"]["status"] == "default"
    # Make the completed default transferable on Core versions that omit the slot.
    holder = simulation.get_holder(donor)
    if get_stored_array(holder, year, "default") is None:
        holder.put_in_cache(amount, year, derived=True)
    simulation.tax_benefit_system.update_variable(capital_gains_badr)

    simulation.move_values(donor, recipient)

    np.testing.assert_array_equal(simulation.get_array(recipient, year), amount)
    assert _cgt_records(simulation, recipient)["2026"]["status"] == "unknown"


def test_cgt_adopting_populations_discards_old_default():
    variable = COMPONENTS[0]
    original = Simulation(situation={"age": 45})
    assert original.calculate(variable, 2026).tolist() == [0]
    default_records = _cgt_records(original, variable)
    assert default_records["2026"]["status"] == "default"

    replacement = Simulation(situation={"age": 55})
    rebuilt = original.clone()
    rebuilt.build_from_populations(replacement.populations)

    assert _cgt_records(rebuilt, variable) == {}
    assert _cgt_records(original, variable) == default_records


def test_cgt_adopting_populations_records_their_supplied_gain():
    variable = COMPONENTS[0]
    simulation = Simulation(situation={"age": 45, variable: {2025: 100}})
    assert simulation.calculate(variable, 2026)[0] > 0
    previous = _cgt_records(simulation, variable)
    assert previous["2026"]["status"] == "projected"

    simulation.build_from_populations(simulation.populations)
    assert _cgt_records(simulation, variable) == previous

    replacement = Simulation(situation={"age": 55, variable: {2026: 120}})
    simulation.build_from_populations(replacement.populations)

    assert _cgt_records(simulation, variable)["2026"]["status"] == "supplied"
    assert simulation.calculate(variable, 2026).tolist() == [120]
    assert _cgt_records(simulation, variable)["2026"]["status"] == "supplied"


def test_cgt_adopting_populations_discards_neutralisation_observation():
    variable = COMPONENTS[0]
    simulation = Simulation(situation={"age": 45, variable: {2026: 120}})
    simulation.tax_benefit_system.neutralize_variable(variable)
    assert simulation.calculate(variable, 2026).tolist() == [0]
    assert _cgt_records(simulation, variable)["2026"]["status"] == "default"

    replacement = Simulation(situation={"age": 55})
    simulation.build_from_populations(replacement.populations)

    assert _cgt_records(simulation, variable) == {}


def test_cgt_adopting_populations_warns_about_their_supplied_gain(projection):
    variable = COMPONENTS[0]
    simulation = Simulation(
        situation={"age": 45, variable: {2026: 100}},
        capital_gains_projection=projection,
    )
    with pytest.warns(UnusedCapitalGainsProjectionWarning):
        assert simulation.calculate(variable, 2026).tolist() == [100]

    replacement = Simulation(situation={"age": 55, variable: {2026: 120}})
    simulation.build_from_populations(replacement.populations)

    with pytest.warns(UnusedCapitalGainsProjectionWarning):
        assert simulation.calculate(variable, 2026).tolist() == [120]


def test_cgt_full_reform_discards_defaults_and_preserves_supplied_inputs():
    variable = COMPONENTS[0]
    simulation = Simulation(situation={"age": 45, variable: {2027: 120}})
    assert simulation.calculate(variable, 2026).tolist() == [0]
    records = _cgt_records(simulation, variable)
    assert records["2026"]["status"] == "default"
    assert records["2027"]["status"] == "supplied"

    simulation.apply_reform(
        {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2026": 12_000}}
    )

    assert _cgt_records(simulation, variable) == {"2027": records["2027"]}


def test_cgt_annual_read_of_monthly_gains_does_not_report_a_default():
    variable = COMPONENTS[0]

    class capital_gains_badr(Variable):
        definition_period = MONTH

    class MonthlyGains(Reform):
        def apply(self):
            self.update_variable(capital_gains_badr)

    simulation = Simulation(situation={"age": 45})
    simulation.apply_reform(MonthlyGains)
    simulation.set_input(variable, "2026-07", [120])

    assert simulation.calculate(variable, 2026)[0] > 0
    record = _cgt_records(simulation, variable).get("2026", {})
    assert record.get("status") != "default"


@pytest.mark.parametrize("named_branch", [False, True], ids=["root", "named-branch"])
def test_cgt_changed_definition_retires_a_default_observation(named_branch):
    class capital_gains_badr(Variable):
        default_value = 1.0

    variable = COMPONENTS[0]
    simulation = Simulation(situation={"age": 45})
    if named_branch:
        simulation = simulation.get_branch("review")
    assert simulation.calculate(variable, 2026).tolist() == [0]
    assert _cgt_records(simulation, variable)["2026"]["status"] == "default"

    simulation.tax_benefit_system.update_variable(capital_gains_badr)

    assert _cgt_records(simulation, variable) == {}
    repeated = simulation.calculate(variable, 2026).tolist()
    if repeated == [0]:
        record = _cgt_records(simulation, variable).get("2026", {})
        assert record.get("status") != "default"


@pytest.mark.parametrize("refill", [False, True], ids=["empty", "derived-refill"])
def test_cgt_direct_holder_deletion_retires_branch_default(refill):
    variable = COMPONENTS[0]
    branch = Simulation(situation={"age": 45}).get_branch("review")
    year = period(2026)
    assert branch.calculate(variable, year).tolist() == [0]
    assert _cgt_records(branch, variable)["2026"]["status"] == "default"
    holder = branch.get_holder(variable)
    assert holder.get_array(year, branch.branch_name).tolist() == [0]

    holder.delete_arrays(year, branch.branch_name)

    assert branch.get_array(variable, year) is None
    if refill:
        holder.put_in_cache(
            np.array([80], dtype=np.float32), year, branch.branch_name, derived=True
        )
        assert branch.get_array(variable, year).tolist() == [80]
    assert _cgt_records(branch, variable) == {}


@pytest.mark.parametrize("origin", ["supplied", "projected"])
def test_cgt_direct_holder_refill_does_not_revive_deleted_input_origin(origin):
    donor, recipient, _ = COMPONENTS
    situation = {"age": 45}
    if origin == "projected":
        situation[donor] = {2025: 100}
    root = Simulation(situation=situation)
    year = period(2026)
    if origin == "projected":
        assert root.calculate(donor, year)[0] > 0
    branch = root.get_branch("review")
    if origin == "supplied":
        branch.set_input(recipient, year, [120])
    else:
        branch.move_values(donor, recipient)
    assert _cgt_records(branch, recipient)["2026"]["status"] == origin

    holder = branch.get_holder(recipient)
    holder.delete_arrays(year, branch.branch_name)
    assert branch.get_array(recipient, year) is None
    assert "2026" not in _cgt_records(branch, recipient)
    holder.put_in_cache(
        np.array([80], dtype=np.float32), year, branch.branch_name, derived=True
    )

    assert branch.get_array(recipient, year).tolist() == [80]
    assert "2026" not in _cgt_records(branch, recipient)


@pytest.mark.parametrize("custom_handler", [False, True], ids=["divide", "custom"])
def test_cgt_annual_alias_records_the_accepted_input(custom_handler):
    _, variable, _ = COMPONENTS
    simulation = Simulation(situation={"age": 45, variable: {2025: 100}})
    if custom_handler:

        class capital_gains_residential_property(Variable):
            def set_input(holder, requested, amount):
                holder._set(requested.this_year, np.asarray(amount) * 2)

        class DoubleAnnualAlias(Reform):
            def apply(self):
                self.update_variable(capital_gains_residential_property)

        simulation.apply_reform(DoubleAnnualAlias)
    assert simulation.calculate(variable, 2026)[0] > 0
    assert _cgt_records(simulation, variable)["2026"]["status"] == "projected"

    simulation.set_input(variable, "month:2026-01:12", [120])

    expected = 240 if custom_handler else 120
    assert simulation.get_array(variable, 2026).tolist() == [expected]
    record = _cgt_records(simulation, variable)["2026"]
    assert record["status"] == "supplied"
    assert record["source_period"] is None


@pytest.mark.parametrize("route", ["reform", "formula", "deepcopy"])
def test_cgt_holder_write_replaces_the_moved_origin(route):
    trigger, recipient, donor = COMPONENTS
    year = period(2026)
    original = Simulation(situation={"age": 45, donor: {2025: 100}})
    assert original.calculate(donor, year)[0] > 0
    original.move_values(donor, recipient)
    projected = _cgt_records(original, recipient)["2026"]
    assert projected["status"] == "projected"
    assert projected["source_period"] == "2025"
    simulation = original

    if route == "reform":

        class ReplaceGains(Reform):
            def apply(self):
                self.simulation.get_holder(recipient).set_input(year, [120])

        simulation.apply_reform(ReplaceGains)
    elif route == "formula":

        class capital_gains_badr(Variable):
            def formula_2026(person, period):
                person.simulation.get_holder(recipient).set_input(period, [120])
                return person.filled_array(80)

        class ReplaceGains(Reform):
            def apply(self):
                self.update_variable(capital_gains_badr)

        simulation.apply_reform(ReplaceGains)
        assert _cgt_records(simulation, recipient)["2026"] == projected
        assert simulation.calculate(trigger, year).tolist() == [80]
    else:
        simulation = copy.deepcopy(original)
        simulation.get_holder(recipient).set_input(year, [120])
        assert _cgt_records(original, recipient)["2026"] == projected

    assert simulation.get_array(recipient, year).tolist() == [120]
    assert _cgt_records(simulation, recipient)["2026"]["status"] == "supplied"
    assert simulation.calculate(recipient, year).tolist() == [120]
    assert _cgt_records(simulation, recipient)["2026"]["status"] == "supplied"


def test_cgt_formula_can_supply_the_period_it_calculates():
    variable = COMPONENTS[0]

    class capital_gains_badr(Variable):
        def formula_2026(person, period):
            simulation = person.simulation
            simulation.set_input(variable, period, [120])
            assert _cgt_records(simulation, variable)["2026"]["status"] == "supplied"
            return person.filled_array(80)

    class SupplyGains(Reform):
        def apply(self):
            self.update_variable(capital_gains_badr)

    simulation = Simulation(situation={"age": 45})
    simulation.apply_reform(SupplyGains)

    assert simulation.calculate(variable, 2026).tolist() == [120]
    assert _cgt_records(simulation, variable)["2026"]["status"] == "supplied"


def test_cgt_input_retires_defaults_without_scanning_origins():
    class Records(dict):
        def items(self):
            raise AssertionError("input writes must not scan recorded origins")

    variable = COMPONENTS[0]
    simulation = Simulation(situation={"age": 45})
    simulation.set_input(variable, 2030, [100])
    for year in (2024, 2026):
        assert simulation.calculate(variable, year).tolist() == [0]
    assert _cgt_records(simulation, variable)["2026"]["status"] == "default"
    inputs = simulation._cgt_input_provenance
    calculations = simulation._cgt_calculation_provenance
    inputs[variable] = Records(inputs[variable])
    calculations[variable] = Records(calculations[variable])

    holder = simulation.get_holder(variable)
    earlier = period(2025)
    holder.set_input(earlier, [20])
    holder.delete_arrays(earlier)

    inputs[variable] = dict(inputs[variable])
    calculations[variable] = dict(calculations[variable])
    records = _cgt_records(simulation, variable)
    assert records["2024"]["status"] == "default"
    assert "2026" not in records
    assert records["2030"]["status"] == "supplied"


def test_cgt_deleting_an_earlier_holder_input_does_not_revive_default():
    variable = COMPONENTS[0]
    root = Simulation(situation={"age": 45})
    assert root.calculate(variable, 2026).tolist() == [0]
    expected_root = _cgt_records(root, variable)
    assert expected_root["2026"]["status"] == "default"
    branch = root.get_branch("review")
    assert _cgt_records(branch, variable) == expected_root

    branch.get_holder(variable).set_input(period(2025), [120], branch.branch_name)
    branch.delete_arrays(variable, 2025)

    assert branch.get_array(variable, 2026) is None
    assert _cgt_records(branch, variable) == {}
    assert _cgt_records(root, variable) == expected_root


def test_cgt_earlier_holder_input_does_not_label_cached_zero_projected():
    variable = COMPONENTS[0]
    year = period(2026)
    simulation = Simulation(situation={"age": 45})
    holder = simulation.get_holder(variable)
    amount = simulation.calculate(variable, year)
    assert amount.tolist() == [0]
    holder.put_in_cache(amount, year, derived=True)
    assert holder.get_array(year).tolist() == [0]

    holder.set_input(period(2025), [120])

    assert simulation.calculate(variable, year).tolist() == [0]
    record = _cgt_records(simulation, variable)["2026"]
    assert record["status"] == "unknown"
    assert record["source_period"] is None


def test_cgt_reform_restores_the_projected_disk_input_origin(tmp_path, projection):
    _, recipient, donor = COMPONENTS
    year = period(2026)
    simulation = Simulation(
        situation={"age": 45, donor: {2025: 100}},
        capital_gains_projection=projection,
    )
    projected_amount = simulation.calculate(donor, year).copy()
    projected_origin = _cgt_records(simulation, donor)["2026"]
    assert projected_origin["status"] == "projected"
    fingerprint = simulation.capital_gains_projection_metadata["fingerprint"]
    assert fingerprint
    assert projected_origin["projection_fingerprint"] == fingerprint
    holder = simulation.get_holder(recipient)
    holder._disk_storage = OnDiskStorage(str(tmp_path), preserve_storage_dir=True)
    holder._on_disk_storable = True
    simulation.memory_config = SimpleNamespace(max_memory_occupation_pc=-1)
    try:
        simulation.move_values(donor, recipient)
    finally:
        holder._on_disk_storable = False
        simulation.memory_config = None

    assert holder._memory_storage.get(year) is None
    np.testing.assert_array_equal(holder._disk_storage.get(year), projected_amount)
    np.testing.assert_array_equal(
        simulation.calculate(recipient, year), projected_amount
    )
    assert _cgt_records(simulation, recipient)["2026"] == projected_origin

    holder.set_input(year, [120])
    np.testing.assert_array_equal(holder._memory_storage.get(year), [120])
    np.testing.assert_array_equal(holder._disk_storage.get(year), projected_amount)
    with pytest.warns(UnusedCapitalGainsProjectionWarning):
        np.testing.assert_array_equal(simulation.calculate(recipient, year), [120])
    assert _cgt_records(simulation, recipient)["2026"] == {
        "status": "supplied",
        "method": "supplied_input",
        "source_period": None,
        "projection_fingerprint": None,
    }

    holder.put_in_cache(np.array([999.0]), year)
    np.testing.assert_array_equal(holder._memory_storage.get(year), [999.0])
    np.testing.assert_array_equal(holder._disk_storage.get(year), projected_amount)
    np.testing.assert_array_equal(simulation.calculate(recipient, year), [999.0])
    assert _cgt_records(simulation, recipient)["2026"]["status"] == "unknown"

    simulation.apply_reform(
        {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2026": 12_000}}
    )

    assert holder._memory_storage.get(year) is None
    np.testing.assert_array_equal(holder._disk_storage.get(year), projected_amount)
    np.testing.assert_array_equal(
        simulation.calculate(recipient, year), projected_amount
    )
    assert _cgt_records(simulation, recipient)["2026"] == projected_origin


def test_cgt_move_uses_the_origin_of_a_surviving_disk_calculation(tmp_path):
    _, recipient, donor = COMPONENTS
    year = period(2026)
    simulation = Simulation(situation={"age": 45, donor: {2025: 100}})
    holder = simulation.get_holder(donor)
    holder._disk_storage = OnDiskStorage(str(tmp_path), preserve_storage_dir=True)
    holder._on_disk_storable = True
    simulation.memory_config = SimpleNamespace(max_memory_occupation_pc=-1)
    try:
        projected_amount = simulation.calculate(donor, year).copy()
    finally:
        holder._on_disk_storable = False
        simulation.memory_config = None
    origin = _cgt_records(simulation, donor)["2026"]
    assert origin["status"] == "projected"
    assert holder._memory_storage.get(year) is None
    np.testing.assert_array_equal(holder._disk_storage.get(year), projected_amount)

    # A custom input handler can write without the overlap cleanup of
    # Holder.set_input. The earlier disk calculation stays in storage.
    holder._set(year, np.array([120.0]), is_input=True)
    assert _cgt_records(simulation, donor)["2026"]["status"] == "supplied"
    holder.put_in_cache(np.array([999.0]), year)
    np.testing.assert_array_equal(simulation.calculate(donor, year), [999])
    assert _cgt_records(simulation, donor)["2026"]["status"] == "unknown"

    holder._drop_computed(since=holder._stored_sequence_number(year))
    assert holder._memory_storage.get(year) is None
    np.testing.assert_array_equal(holder.get_array(year), projected_amount)

    simulation.move_values(donor, recipient)

    np.testing.assert_array_equal(
        simulation.calculate(recipient, year), projected_amount
    )
    assert _cgt_records(simulation, recipient)["2026"] == origin


def test_cgt_adoption_during_calculation_restarts_warning_observations(projection):
    import warnings

    gain = COMPONENTS[0]
    replacement = Simulation(situation={"age": 55, gain: {2026: 120}})

    class employment_income(Variable):
        def formula_2026(person, period):
            simulation = person.simulation
            np.testing.assert_array_equal(simulation.calculate(gain, period), [100])
            simulation.build_from_populations(replacement.populations)
            return person.filled_array(500)

    class AdoptPopulation(Reform):
        def apply(self):
            self.update_variable(employment_income)

    simulation = Simulation(
        situation={"age": 45, gain: {2026: 100}},
        capital_gains_projection=projection,
        reform=AdoptPopulation,
    )

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", UnusedCapitalGainsProjectionWarning)
        np.testing.assert_array_equal(
            simulation.calculate("employment_income", 2026), [500]
        )
    assert not [w for w in caught if w.category is UnusedCapitalGainsProjectionWarning]
    with pytest.warns(UnusedCapitalGainsProjectionWarning):
        np.testing.assert_array_equal(simulation.calculate(gain, 2026), [120])
