"""Prepared baseline reuse must match fresh construction on synthetic local data.

The multi-year fixture deliberately stores every queried year; a separate
2024-only file exercises projection. No certified dataset, remote source, or
national performance measurement is used.
"""

from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
import copy
import datetime
import enum
import functools
from pathlib import Path, PurePath
import json
import os
import pickle
import shutil
import sys
import threading
import types
import warnings
import weakref
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from importlib import metadata

from hypothesis import example, given, settings
from hypothesis import strategies as st

import h5py

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data.dataset_schema import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.isa_income import ISA_INCOME_CONTRACT_KEY
from policyengine_uk.data.savings_income_projection import SAVINGS_INCOME_PROJECTION_KEY
from policyengine_core.entities import Entity, Role
from policyengine_core.parameters import Parameter
from policyengine_core.reforms import Reform
from policyengine_uk.data.capital_gains_projection import CapitalGainsProjection
from policyengine_uk.model_api import Scenario, Variable, Person, YEAR
from policyengine_uk.utils import prepared_baseline


YEARS = (2025, 2026, 2028)
VAT = "gov.hmrc.vat.standard_rate"
OUTPUTS = (
    "employment_income_before_lsr",
    "income_tax",
    "ni_class_1_employee",
    "universal_credit",
    "household_net_income",
)


def local_data(
    path: Path, families=None, *, gains=False, single_year=False, weights=None
) -> Path:
    """Synthetic families in five stored years or a single stored 2024 year."""
    families = [(30_000, True), (18_000, True)] if families is None else families
    people, units, homes, ages, parent_flags, earnings = [], [], [], [], [], []
    for index, (income, child) in enumerate(families):
        unit, home = 11 * (index + 1), 101 * (index + 1)
        for is_child in [False, True] if child else [False]:
            people.append(len(people) + 1)
            units.append(unit)
            homes.append(home)
            ages.append(5 + 3 * index if is_child else 40 + 5 * index)
            parent_flags.append(not is_child)
            earnings.append(0.0 if is_child else float(income))
    unit_ids = list(dict.fromkeys(units))
    home_ids = list(dict.fromkeys(homes))
    datasets = []
    for year in (2024,) if single_year else range(2024, 2029):
        person = pd.DataFrame(
            {
                "person_id": people,
                "person_benunit_id": units,
                "person_household_id": homes,
                "age": ages,
                "is_parent": parent_flags,
                "employment_income": earnings,
                "employee_pension_contributions": [0.0] * len(people),
                "capital_gains_before_response": [
                    1000.0 if gains and i == 0 else 0.0 for i in range(len(people))
                ],
            }
        )
        benunit = pd.DataFrame(
            {"benunit_id": unit_ids, "would_claim_uc": [False] * len(unit_ids)}
        )
        household = pd.DataFrame(
            {
                "household_id": home_ids,
                "household_weight": weights or [1.0] * len(home_ids),
                "region": ["LONDON"] * len(home_ids),
                "tenure_type": ["OWNED_OUTRIGHT"] * len(home_ids),
                "rent": [0.0] * len(home_ids),
                "council_tax": [0.0] * len(home_ids),
                "full_rate_vat_consumption": [
                    10_000.0 if i == 0 else 4_000.0 for i in range(len(home_ids))
                ],
                "reduced_rate_vat_consumption": [0.0] * len(home_ids),
            }
        )
        datasets.append(
            UKSingleYearDataset(
                person=person,
                benunit=benunit,
                household=household,
                fiscal_year=year,
            )
        )
    if single_year:
        datasets[0].save(str(path))
        assert path.stat().st_size <= 2 * 1024 * 1024
        return path
    multi = UKMultiYearDataset(datasets=datasets)
    # Fixed-format pandas groups are accepted by the same public loader and
    # avoid per-column index overhead on these tiny five-year tables.
    with pd.HDFStore(path, mode="w", complevel=9, complib="zlib") as store:
        for data in datasets:
            year = int(data.time_period)
            for entity in ("person", "benunit", "household"):
                store.put(f"{entity}/{year}", getattr(data, entity), format="fixed")
            store.put(f"time_period/{year}", pd.Series([year]), format="fixed")
    with h5py.File(path, "a") as output:
        output.attrs[ISA_INCOME_CONTRACT_KEY] = json.dumps(multi.isa_income_contract)
        output.attrs[SAVINGS_INCOME_PROJECTION_KEY] = multi.savings_income_projection
    assert path.stat().st_size <= 2 * 1024 * 1024
    return path


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year)).copy()


def snapshot(simulation, years=YEARS):
    return {
        (side, variable, year): values(world, variable, year)
        for side, world in (("reform", simulation), ("baseline", simulation.baseline))
        for year in years
        for variable in OUTPUTS
    }


def assert_same_snapshot(actual, expected):
    assert actual.keys() == expected.keys()
    for key in actual:
        np.testing.assert_array_equal(actual[key], expected[key], strict=True)


def test_fresh_reference_fixture_control(tmp_path):
    """The existing constructor works before any new prepared API exists."""
    path = local_data(tmp_path / "public-tiny.h5")
    simulation = Simulation(dataset=path)
    for year in YEARS:
        np.testing.assert_allclose(
            values(simulation, "employment_income_before_lsr", year),
            [30_000, 0, 18_000, 0],
            atol=0.01,
        )
    # Ordinary non-savings earnings: (30,000 - 12,570) * .20 and
    # (18,000 - 12,570) * .20. No pension contribution, gain or other income.
    np.testing.assert_allclose(
        values(simulation, "income_tax", 2025), [3_486, 0, 1_086, 0], atol=0.01
    )
    assert all(np.isfinite(array).all() for array in snapshot(simulation).values())
    np.testing.assert_array_equal(simulation.person.ids, [1, 2, 3, 4])
    np.testing.assert_array_equal(simulation.household.ids, [101, 202])


def test_prepared_matches_fresh_ordinary_parameter(tmp_path):
    """Only this body reaches the new API in the two-case initial baseline."""
    path = local_data(tmp_path / "public-tiny.h5")
    scenario = Scenario(parameter_changes={VAT: 0.22})
    fresh = Simulation(dataset=path, scenario=scenario)
    expected = snapshot(fresh)
    prepared = Simulation.prepare_baseline(dataset=path)
    reused = Simulation(dataset=path, scenario=scenario, prepared_baseline=prepared)
    assert_same_snapshot(snapshot(reused), expected)
    assert (
        reused.tax_benefit_system.parameters.gov.hmrc.vat.standard_rate("2026") == 0.22
    )
    assert (
        reused.baseline.tax_benefit_system.parameters.gov.hmrc.vat.standard_rate("2026")
        == 0.20
    )
    assert (values(reused, "vat", 2026) > values(reused.baseline, "vat", 2026)).all()


PERSONAL_ALLOWANCE = "gov.hmrc.income_tax.allowances.personal_allowance.amount"


def projection():
    return CapitalGainsProjection(
        name="prepared-baseline-test",
        base_year=2024,
        annual_growth={year: 0.10 for year in range(2025, 2029)},
        source="Synthetic engineering fixture",
        vintage="test",
        assumptions="Common growth for synthetic gains",
    )


def zero_tax_reform():
    class income_tax(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            return person.filled_array(0)

    class zero_income_tax(Reform):
        def apply(self):
            self.update_variable(income_tax)

    return zero_income_tax


def route(name, events):
    def record(stage, *, edit=False):
        def modifier(simulation):
            events.append((stage, hasattr(simulation, "populations")))
            if edit:
                for year in YEARS:
                    simulation.set_input(
                        "private_pension_income", year, [1000, 0, 500, 0]
                    )

        return modifier

    if name == "dated_reform":
        return Scenario.from_reform({VAT: {"2026": 0.22}})
    if name == "before_load_structural":
        return Scenario.from_reform(zero_tax_reform()).model_copy(
            update={"applied_before_data_load": True}
        )
    if name == "after_load_input_modifier":
        return Scenario(simulation_modifier=record("after", edit=True))
    if name == "ordered_mixed_scenario":
        return Scenario(
            parameter_changes={VAT: 0.22},
            simulation_modifier=record("before"),
            applied_before_data_load=True,
        ) + Scenario(simulation_modifier=record("after", edit=True))
    if name == "uprating_change":
        return Scenario(
            parameter_changes={
                "gov.economic_assumptions.yoy_growth.obr.average_earnings": {
                    "2026": 0.03
                }
            },
            applied_before_data_load=True,
        )
    return Scenario(parameter_changes={VAT: 0.22})


@pytest.mark.parametrize(
    "name",
    [
        "dated_reform",
        "before_load_structural",
        "after_load_input_modifier",
        "ordered_mixed_scenario",
        "uprating_change",
        "microsimulation_custom_cgt",
    ],
)
def test_other_routes_match_fresh(tmp_path, name):
    is_micro = name == "microsimulation_custom_cgt"
    path = local_data(tmp_path / "route.h5", gains=is_micro)
    cls = Microsimulation if is_micro else Simulation
    options = (
        {"trace": True, "capital_gains_projection": projection()} if is_micro else {}
    )
    fresh_events = []
    fresh = cls(dataset=path, scenario=route(name, fresh_events), **options)
    expected = snapshot(fresh)
    if is_micro:
        # Save the complete independent reference, then end its lifetime
        # before constructing the preparation and reuse worlds. No forced GC.
        fresh_ids = (
            np.asarray(fresh.person.ids).copy(),
            np.asarray(fresh.household.ids).copy(),
        )
        fresh_gains = {
            year: values(fresh.baseline, "capital_gains_before_response", year)
            for year in YEARS
        }
        fresh_tracer = fresh.baseline.tracer
        del fresh
    prepared = cls.prepare_baseline(dataset=path, **options)
    events = []
    reused = cls(
        dataset=path,
        scenario=route(name, events),
        prepared_baseline=prepared,
        **options,
    )
    assert_same_snapshot(snapshot(reused), expected)
    assert events == fresh_events
    np.testing.assert_array_equal(
        reused.person.ids, fresh_ids[0] if is_micro else fresh.person.ids
    )
    np.testing.assert_array_equal(
        reused.household.ids, fresh_ids[1] if is_micro else fresh.household.ids
    )
    assert type(reused.baseline) is cls
    assert reused.changed_from_baseline and not reused.baseline.changed_from_baseline
    if name == "before_load_structural":
        assert (values(reused, "income_tax", 2026) == 0).all()
        assert (values(reused.baseline, "income_tax", 2026) > 0).any()
    if name == "ordered_mixed_scenario":
        assert events == [("before", False), ("after", True)]
    if is_micro:
        for year in YEARS:
            np.testing.assert_array_equal(
                values(reused.baseline, "capital_gains_before_response", year),
                fresh_gains[year],
                strict=True,
            )
            assert values(reused.baseline, "capital_gains_before_response", year)[0] > 0
        assert reused.baseline.tracer is not fresh_tracer


def test_preparation_avoids_nested_current_law_construction(tmp_path, monkeypatch):
    path = local_data(tmp_path / "constructor.h5")
    prepared = Simulation.prepare_baseline(dataset=path)
    original = Simulation.__init__
    calls = []

    def recorded(self, *args, **kwargs):
        calls.append((kwargs.get("scenario"), kwargs.get("reform")))
        original(self, *args, **kwargs)

    monkeypatch.setattr(Simulation, "__init__", recorded)
    fresh = Simulation(dataset=path, scenario=Scenario(parameter_changes={VAT: 0.22}))
    expected = snapshot(fresh)
    assert sum(scenario is None and reform is None for scenario, reform in calls) == 1
    calls.clear()
    for _ in range(2):
        reused = Simulation(
            dataset=path,
            scenario=Scenario(parameter_changes={VAT: 0.22}),
            prepared_baseline=prepared,
        )
        assert_same_snapshot(snapshot(reused), expected)
    assert len(calls) == 2
    assert not any(scenario is None and reform is None for scenario, reform in calls)


@pytest.mark.parametrize(
    "kind",
    ["inputs_arrays", "parameters_variables", "dataset_metadata", "IDs_branches_inner"],
)
def test_reuses_isolate_mutable_state(tmp_path, kind):
    path = local_data(tmp_path / "isolation.h5")
    prepared = Simulation.prepare_baseline(dataset=path)

    def consume():
        return Simulation(
            dataset=path,
            scenario=Scenario(parameter_changes={VAT: 0.22}),
            prepared_baseline=prepared,
        )

    first, sibling = consume(), consume()
    expected = snapshot(sibling)
    base = first.baseline
    inner_expected = values(
        sibling.baseline.baseline, "employment_income_before_lsr", 2026
    )
    if kind == "inputs_arrays":
        assert not np.shares_memory(
            base.calculate("employment_income_before_lsr", 2026),
            sibling.baseline.calculate("employment_income_before_lsr", 2026),
        )
        base.set_input("employment_income_before_lsr", 2026, [50_000, 0, 18_000, 0])
        base.drop_computed_arrays()
        assert not np.shares_memory(
            base.calculate("income_tax", 2026),
            sibling.baseline.calculate("income_tax", 2026),
        )
    elif kind == "parameters_variables":
        base.apply_reform(zero_tax_reform())
        base.tax_benefit_system.parameters.get_child(VAT).update(
            period="year:2026:1", value=0.40
        )
        base.tax_benefit_system.reset_parameter_caches()
        base.drop_computed_arrays()
        assert (values(base, "income_tax", 2026) == 0).all()
        assert (values(sibling.baseline, "income_tax", 2026) > 0).any()
    elif kind == "dataset_metadata":
        base.dataset[2026].person.loc[0, "employment_income"] = 99_999
        base.dataset[2026].person.attrs["test_nested_metadata"] = {"values": [1]}
        base.input_variables.append("test_sentinel")
        base.calculated_periods.append("test_sentinel")
        assert "test_sentinel" not in sibling.baseline.input_variables
        assert "test_sentinel" not in sibling.baseline.calculated_periods
    else:
        original_ids = np.asarray(sibling.baseline.person.ids).copy()
        base.person.ids[0] = 999
        base.benunit.members_entity_id[0] = 1
        branch = base.get_branch("owned-test")
        branch.set_input("employment_income_before_lsr", 2026, [60_000, 0, 18_000, 0])
        base.baseline.set_input(
            "employment_income_before_lsr", 2026, [70_000, 0, 18_000, 0]
        )
        np.testing.assert_array_equal(sibling.baseline.person.ids, original_ids)
        assert "owned-test" not in sibling.baseline.branches
    assert_same_snapshot(snapshot(sibling), expected)
    np.testing.assert_array_equal(
        values(sibling.baseline.baseline, "employment_income_before_lsr", 2026),
        inner_expected,
        strict=True,
    )
    later = consume()
    assert_same_snapshot(snapshot(later), expected)
    np.testing.assert_array_equal(later.baseline.person.ids, [1, 2, 3, 4])
    assert later.baseline.dataset[2026].person.employment_income.iloc[0] == 30_000
    assert "test_nested_metadata" not in later.baseline.dataset[2026].person.attrs
    assert "test_sentinel" not in later.baseline.input_variables
    assert "test_sentinel" not in later.baseline.calculated_periods
    assert "owned-test" not in later.baseline.branches
    assert first.baseline is not sibling.baseline
    assert first.baseline.baseline is not sibling.baseline.baseline


def change_fingerprint(monkeypatch, helper, package):
    """As if the files of ``package`` had changed since the preparation."""
    fingerprint = helper._package_fingerprint
    monkeypatch.setattr(
        helper,
        "_package_fingerprint",
        lambda name: fingerprint(name) + ("-changed" if name == package else ""),
    )


@pytest.mark.parametrize(
    "kind",
    [
        "file_bytes",
        "model_source",
        "UK_version",
        "Core_identity",
        "CGT",
        "options_calendar",
        "unsupported_source",
        "invalid_token_metadata",
    ],
)
def test_incompatible_prepared_fails_before_reuse(tmp_path, monkeypatch, kind):
    import policyengine_uk.utils.prepared_baseline as helper
    import policyengine_uk.tax_benefit_system as tax_system

    path = local_data(tmp_path / "identity.h5")
    prepared = Simulation.prepare_baseline(dataset=path)
    scenario = Scenario(parameter_changes={VAT: 0.22})

    def rejected(**kwargs):
        options = {"dataset": path, "scenario": scenario, "prepared_baseline": prepared}
        options.update(kwargs)
        with pytest.raises(ValueError) as error:
            Simulation(**options)
        assert str(error.value)

    if kind == "file_bytes":
        with h5py.File(path, "a") as data:
            data.attrs["test_content_identity"] = "changed"
        rejected()
    elif kind == "model_source":
        change_fingerprint(monkeypatch, helper, "policyengine_uk")
        rejected()
    elif kind == "UK_version":
        version = metadata.version
        monkeypatch.setattr(
            metadata,
            "version",
            lambda name: (
                version(name) + "-changed"
                if name == "policyengine-uk"
                else version(name)
            ),
        )
        rejected()
    elif kind == "Core_identity":
        version = metadata.version
        with monkeypatch.context() as patch:
            patch.setattr(
                metadata,
                "version",
                lambda name: (
                    version(name) + "-changed"
                    if name == "policyengine-core"
                    else version(name)
                ),
            )
            rejected()
        change_fingerprint(monkeypatch, helper, "policyengine_core")
        rejected()
    elif kind == "CGT":
        rejected(capital_gains_projection=projection())
    elif kind == "options_calendar":
        rejected(trace=True)
        for name in ("default_input_period", "default_calculation_period"):
            with monkeypatch.context() as patch:
                patch.setattr(Simulation, name, getattr(Simulation, name) + 1)
                rejected()
        predicate = tax_system.parameter_reads_calendar_years()
        monkeypatch.setattr(
            tax_system,
            "parameter_reads_calendar_years",
            lambda: (
                lambda name: not predicate(name) if name == VAT else predicate(name)
            ),
        )
        rejected()
    elif kind == "unsupported_source":
        same_bytes = tmp_path / "different-path.h5"
        shutil.copyfile(path, same_bytes)
        rejected(dataset=same_bytes)
        # Explicit unsupported sources must fail before any materializer or
        # builder can run. These strings identify no real remote data.
        fail = Mock(side_effect=AssertionError("unsupported source reached builder"))
        for method in (
            "build_from_dataset_source",
            "build_from_dataframe",
            "build_from_single_year_dataset",
            "build_from_multi_year_dataset",
            "build_from_situation",
        ):
            monkeypatch.setattr(Simulation, method, fail)
        monkeypatch.setenv(
            "POLICYENGINE_UK_DEFAULT_DATASET", "hf://synthetic/never-download.h5"
        )
        for dataset in (
            "hf://synthetic/never-download.h5",
            "gs://synthetic/never-download.h5",
            None,
            pd.DataFrame({"age": [40]}),
            UKMultiYearDataset(file_path=str(path)),
        ):
            rejected(dataset=dataset)
        rejected(dataset=None, situation={"people": {"adult": {"age": 40}}})
        fail.assert_not_called()
    else:
        raw = Simulation(dataset=path)
        for token in (object(), raw):
            rejected(prepared_baseline=token)
        bad = tmp_path / "invalid-metadata.h5"
        shutil.copyfile(path, bad)
        with h5py.File(bad, "a") as data:
            data.attrs[ISA_INCOME_CONTRACT_KEY] = json.dumps({"version": 999})
        with pytest.raises(ValueError):
            Simulation.prepare_baseline(dataset=bad)
        with pytest.raises(ValueError):
            Simulation(dataset=path, prepared_baseline=prepared)


def test_omitted_or_none_keeps_fresh_behavior(tmp_path):
    path = local_data(tmp_path / "none.h5")
    scenario = Scenario(parameter_changes={VAT: 0.22})
    omitted = Simulation(dataset=path, scenario=scenario)
    explicit_none = Simulation(dataset=path, scenario=scenario, prepared_baseline=None)
    assert_same_snapshot(snapshot(explicit_none), snapshot(omitted))


@settings(max_examples=6, deadline=None, derandomize=True, database=None)
@example(families=[(0, False)], year=2025, allowance=12_570)
@example(families=[(30_000, True)], year=2026, allowance=14_000)
@example(
    families=[(120_000, False), (20_000, True), (0, True)], year=2028, allowance=17_000
)
@given(
    families=st.lists(
        st.tuples(st.integers(0, 120_000), st.booleans()), min_size=1, max_size=3
    ),
    year=st.sampled_from(YEARS),
    allowance=st.integers(12_000, 18_000),
)
def test_prepared_differential_property(families, year, allowance):
    # A directory belongs to each example, not a function-scoped pytest
    # fixture. No health-check suppression or fixture reuse across examples.
    with TemporaryDirectory(prefix="prepared-baseline-public-") as directory:
        path = local_data(Path(directory) / "property.h5", families=families)
        scenario = Scenario(
            parameter_changes={PERSONAL_ALLOWANCE: {str(year): allowance}}
        )
        fresh = Simulation(dataset=path, scenario=scenario)
        expected = snapshot(fresh, years=(year,))
        reference_wages = values(fresh.baseline, "employment_income_before_lsr", year)
        del fresh
        prepared = Simulation.prepare_baseline(dataset=path)
        reused = Simulation(dataset=path, scenario=scenario, prepared_baseline=prepared)
        assert_same_snapshot(snapshot(reused, years=(year,)), expected)
        branch = reused.baseline.get_branch("property-input")
        wages = values(branch, "employment_income_before_lsr", year)
        branch.set_input("employment_income_before_lsr", year, wages + 100)
        np.testing.assert_array_equal(
            values(reused.baseline, "employment_income_before_lsr", year),
            reference_wages,
            strict=True,
        )
        del branch, reused
        later = Simulation(dataset=path, scenario=scenario, prepared_baseline=prepared)
        assert_same_snapshot(snapshot(later, years=(year,)), expected)


@pytest.mark.parametrize("name", ["ordinary_parameter", "uprating_change"])
def test_single_year_projection_matches_fresh(tmp_path, name):
    path = local_data(tmp_path / "single-year-2024.h5", single_year=True)
    with pd.HDFStore(path, mode="r") as store:
        assert set(store.keys()) == {
            "/person",
            "/benunit",
            "/household",
            "/time_period",
        }
        assert store["time_period"].tolist() == ["2024"]
    assert UKSingleYearDataset.validate_file_path(str(path))
    assert not UKMultiYearDataset.validate_file_path(str(path), False)

    fresh = Simulation(dataset=path, scenario=route(name, []))
    expected = snapshot(fresh, years=(2026,))
    baseline_wages = values(fresh.baseline, "employment_income", 2026)
    del fresh

    prepared = Simulation.prepare_baseline(dataset=path)
    reused = Simulation(
        dataset=path,
        scenario=route(name, []),
        prepared_baseline=prepared,
    )
    assert_same_snapshot(snapshot(reused, years=(2026,)), expected)
    np.testing.assert_array_equal(
        values(reused.baseline, "employment_income", 2026),
        baseline_wages,
        strict=True,
    )
    if name == "uprating_change":
        assert not np.array_equal(
            values(reused, "employment_income", 2026),
            values(reused.baseline, "employment_income", 2026),
        )


LOWER_ALLOWANCE = Scenario(parameter_changes={PERSONAL_ALLOWANCE: {"2026": 10_000}})


@pytest.mark.parametrize(
    "cls, total",
    [(Simulation, 48_000), (Microsimulation, 100 * 30_000 + 2_000 * 18_000)],
)
def test_prepared_baseline_equals_one_built_on_the_spot(tmp_path, cls, total):
    """Same class, values, weights and totals, for both classes."""
    path = local_data(tmp_path / "weighted.h5", weights=[100.0, 2_000.0])
    fresh = cls(dataset=path, scenario=LOWER_ALLOWANCE).baseline
    prepared = cls.prepare_baseline(dataset=path)
    reused = cls(
        dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
    ).baseline

    assert type(reused) is type(fresh) is cls
    assert type(reused.baseline) is type(fresh.baseline) is cls
    assert reused.calculate("employment_income_before_lsr", 2025).sum() == total
    for variable in (*OUTPUTS, "household_weight"):
        for year in YEARS:
            actual = reused.calculate(variable, year)
            expected = fresh.calculate(variable, year)
            assert type(actual) is type(expected)
            np.testing.assert_array_equal(
                np.asarray(actual), np.asarray(expected), strict=True
            )
            assert actual.sum() == expected.sum()
            if cls is Microsimulation:
                np.testing.assert_array_equal(
                    np.asarray(actual.weights), np.asarray(expected.weights)
                )


@pytest.mark.parametrize(
    "prepared_by, used_by",
    [(Simulation, Microsimulation), (Microsimulation, Simulation)],
)
def test_token_of_the_other_class_is_refused(
    tmp_path, monkeypatch, prepared_by, used_by
):
    path = local_data(tmp_path / "other-class.h5", weights=[100.0, 2_000.0])
    prepared = prepared_by.prepare_baseline(dataset=path)
    load = Mock(side_effect=AssertionError("the data was loaded before the refusal"))
    monkeypatch.setattr(Simulation, "build_from_dataset_source", load)
    with pytest.raises(ValueError, match=rf"with {used_by.__name__}\.prepare_baseline"):
        used_by(dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared)
    load.assert_not_called()


def test_only_the_reformed_simulation_gives_the_takeup_warning(tmp_path):
    path = local_data(tmp_path / "takeup.h5")

    def takeup_warnings(build):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            built = build()
        return built, [w for w in caught if "take-up defaults" in str(w.message)]

    prepared, given = takeup_warnings(
        lambda: Microsimulation.prepare_baseline(dataset=path)
    )
    assert given == []
    for token in (None, prepared):
        _, given = takeup_warnings(
            lambda: Microsimulation(
                dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=token
            )
        )
        assert len(given) == 1


# What any two simulations in a process may share: the model's code, immutable
# values, and the entities that variables name, with their roles.
SHARED_BY_DESIGN = (
    type(None),
    bool,
    int,
    float,
    str,
    bytes,
    type,
    types.FunctionType,
    types.BuiltinFunctionType,
    types.ModuleType,
    np.dtype,
    np.generic,
    datetime.date,
    enum.Enum,
    PurePath,
    Entity,
    Role,
)


def mutable_parts(root):
    """The path to each mutable object and array buffer that ``root`` reaches."""
    paths, kept, pending = {}, [], [(root, "")]
    while pending:
        item, path = pending.pop()
        if isinstance(item, SHARED_BY_DESIGN) or id(item) in paths:
            continue
        paths[id(item)] = path
        kept.append(item)  # an id is only good while its object lives
        if isinstance(item, pd.DataFrame):
            pending.append((item.attrs, f"{path}.attrs"))
            pending += [(item[name].array, f"{path}[{name}]") for name in item]
        elif isinstance(item, np.ndarray):
            if item.size:
                paths["buffer", item.__array_interface__["data"][0]] = path
        elif isinstance(item, types.MethodType):
            pending.append((item.__self__, f"{path}.__self__"))
        else:
            if isinstance(item, Mapping):
                pending += [(value, f"{path}[{key}]") for key, value in item.items()]
            elif isinstance(item, (list, tuple, set, frozenset)):
                pending += [(value, f"{path}[]") for value in item]
            pending += [
                (value, f"{path}.{name}")
                for name, value in getattr(item, "__dict__", {}).items()
            ]
    immutable = {id(item) for item in kept if isinstance(item, (tuple, frozenset))}
    return {key: path for key, path in paths.items() if key not in immutable}, kept


def test_a_consumer_shares_no_mutable_part_with_the_preparation(tmp_path):
    """Follows attributes, containers and arrays, not slots."""
    path = local_data(tmp_path / "shared.h5", gains=True)
    prepared = Microsimulation.prepare_baseline(dataset=path)
    consumer = Microsimulation(
        dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
    )
    source, kept_source = mutable_parts(prepared._simulation)
    owned, kept_owned = mutable_parts(consumer.baseline)
    assert len(owned) > 10_000
    shared = sorted(source[key] for key in source.keys() & owned.keys())
    assert shared == []


NET_INCOME = "household_net_income"


def list_parameter(system):
    """A parameter whose value is a list, such as the names a variable adds."""
    return next(
        node
        for node in system.parameters.get_descendants()
        if isinstance(node, Parameter)
        and any(isinstance(point.value, list) for point in node.values_list)
    )


def nested_metadata(system):
    """The first metadata entry of a parameter that is itself a list or dict."""
    return next(
        value
        for node in system.parameters.get_descendants()
        for value in node.metadata.values()
        if isinstance(value, (list, dict)) and value
    )


def grow(container):
    if isinstance(container, dict):
        container["test_sentinel"] = 1
    else:
        container.append("test_sentinel")


# Every kind of definition a consumer's baseline holds: where it is, and a
# change to it in place.
DEFINITIONS = {
    "adds": (
        lambda system: system.variables[NET_INCOME].adds,
        lambda system: system.variables[NET_INCOME].adds.append(
            "household_market_income"
        ),
    ),
    "subtracts": (
        lambda system: system.variables[NET_INCOME].subtracts,
        lambda system: system.variables[NET_INCOME].subtracts.clear(),
    ),
    "reference": (
        lambda system: system.variables["income_tax"].reference,
        lambda system: grow(system.variables["income_tax"].reference),
    ),
    "formulas": (
        lambda system: list(system.variables["vat"].formulas),
        lambda system: system.variables["vat"].formulas.clear(),
    ),
    "possible values": (
        lambda system: system.variables["region"].possible_values,
        lambda system: setattr(system.variables["region"], "possible_values", None),
    ),
    "new variable": (
        lambda system: sorted(system.variables),
        lambda system: system.variables.pop("vat"),
    ),
    "neutralized variable": (
        lambda system: system.variables["income_tax"].is_neutralized,
        lambda system: system.neutralize_variable("income_tax"),
    ),
    "parameter value": (
        lambda system: system.parameters.get_child(VAT)("2026-01-01"),
        lambda system: system.parameters.get_child(VAT).update(
            period="year:2020:20", value=0.5
        ),
    ),
    "parameter list": (
        lambda system: [point.value for point in list_parameter(system).values_list],
        lambda system: [
            point.value.append("household_market_income")
            for point in list_parameter(system).values_list
            if isinstance(point.value, list)
        ],
    ),
    "nested metadata": (
        lambda system: nested_metadata(system),
        lambda system: grow(nested_metadata(system)),
    ),
    "enacted parameters": (
        lambda system: system._enacted_parameters.get_child(VAT)("2026-01-01"),
        lambda system: system._enacted_parameters.get_child(VAT).update(
            period="year:2020:20", value=0.5
        ),
    ),
    "module metadata": (
        lambda system: system.variable_module_metadata,
        lambda system: system.variable_module_metadata.clear(),
    ),
    "entity keys": (
        lambda system: system.group_entity_keys,
        lambda system: system.group_entity_keys.clear(),
    ),
    "dated assignments": (
        lambda system: system.dated_assignments,
        lambda system: grow(system.dated_assignments),
    ),
    "legacy overrides": (
        lambda system: system.legacy_overrides,
        lambda system: grow(system.legacy_overrides),
    ),
}


@pytest.mark.parametrize("level", ["baseline", "inner baseline"])
def test_changed_definitions_stay_in_the_consumer(tmp_path, monkeypatch, level):
    """Each part of the law's definitions, changed in place at either level."""
    path = local_data(tmp_path / "definitions.h5")
    fresh = Simulation(dataset=path, scenario=LOWER_ALLOWANCE)
    expected = snapshot(fresh)
    np.testing.assert_allclose(
        expected["baseline", "household_net_income", 2026],
        values(fresh.baseline.baseline, "household_net_income", 2026),
    )
    prepared = Simulation.prepare_baseline(dataset=path)

    def consume():
        simulation = Simulation(
            dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
        )
        world = simulation.baseline
        if level == "inner baseline":
            world = world.baseline
        return simulation, world.tax_benefit_system

    _, original = consume()
    before = {
        name: copy.deepcopy(read(original)) for name, (read, _) in DEFINITIONS.items()
    }
    for name, (read, change) in DEFINITIONS.items():
        change(original)
        assert read(original) != before[name], f"{name}: the change changed nothing"
    # Only an explicit path counts, so this setting changes nothing.
    monkeypatch.setenv("POLICYENGINE_UK_DEFAULT_DATASET", "hf://synthetic/none.h5")
    later, system = consume()
    assert {name: read(system) for name, (read, _) in DEFINITIONS.items()} == before
    assert_same_snapshot(snapshot(later), expected)
    np.testing.assert_array_equal(
        values(later.baseline.baseline, "household_net_income", 2026),
        values(fresh.baseline.baseline, "household_net_income", 2026),
        strict=True,
    )


def test_a_changed_component_list_changes_only_its_own_consumer(tmp_path):
    """Parents earning £30,000 and £18,000, and an allowance of £10,000 in 2026.

    Income tax rises from 20% of (30,000 - 12,570) = £3,486 to 20% of
    (30,000 - 10,000) = £4,000, and from £1,086 to £1,600. Counting market
    income twice adds the earnings to one consumer's net income, and to no other's.
    """
    path = local_data(tmp_path / "components.h5")
    prepared = Simulation.prepare_baseline(dataset=path)

    def consume():
        return Simulation(
            dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
        )

    changed = consume().baseline
    adds = changed.tax_benefit_system.get_variable("household_net_income").adds
    adds.append("household_market_income")
    later = consume()
    net_income = values(Simulation(dataset=path), "household_net_income", 2026)
    np.testing.assert_allclose(
        values(changed, "household_net_income", 2026),
        net_income + [30_000, 18_000],
        atol=0.01,
    )
    np.testing.assert_array_equal(
        values(later.baseline, "household_net_income", 2026), net_income, strict=True
    )
    for world, tax in ((later.baseline, [3_486, 1_086]), (later, [4_000, 1_600])):
        np.testing.assert_allclose(
            values(world, "income_tax", 2026)[[0, 2]], tax, atol=0.01
        )


def test_changed_code_objects_are_refused(tmp_path, monkeypatch):
    """Formulas and Enums are shared, so a change to one refuses the token."""
    path = local_data(tmp_path / "code.h5")
    prepared = Simulation.prepare_baseline(dataset=path)

    def consume():
        return Simulation(
            dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
        )

    variables = consume().baseline.tax_benefit_system.variables
    region = variables["region"].possible_values
    formula = variables["vat"].formulas.values()[0]
    london = region.LONDON.index
    for owner, name, value in (
        (region.LONDON, "index", region.WALES.index),
        # Core compares stored positions with the index as it is.
        (region.LONDON, "index", london + 0.5),
        (region.LONDON, "index", float(london)),
        (formula, "__code__", (lambda person, period, parameters: 0).__code__),
    ):
        with monkeypatch.context() as patch:
            patch.setattr(owner, name, value)
            with pytest.raises(ValueError, match="changed in memory"):
                consume()
    consume()


def test_consumers_in_turn_with_reforms_that_add_and_replace_variables(tmp_path):
    class test_only_levy(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "A variable that only this reform has"

        def formula(person, period, parameters):
            return person("employment_income_before_lsr", period) * 0.01

    class add_levy(Reform):
        def apply(self):
            self.add_variable(test_only_levy)

    path = local_data(tmp_path / "turns.h5")
    prepared = Simulation.prepare_baseline(dataset=path)
    reforms = [add_levy, zero_tax_reform(), {VAT: {"2026": 0.22}}, add_levy]
    for reform in reforms:
        reused = Simulation(dataset=path, reform=reform, prepared_baseline=prepared)
        fresh = Simulation(dataset=path, reform=reform)
        assert_same_snapshot(
            snapshot(reused, years=(2026,)), snapshot(fresh, years=(2026,))
        )
        assert "test_only_levy" not in reused.baseline.tax_benefit_system.variables
        if reform is add_levy:
            np.testing.assert_allclose(
                values(reused, "test_only_levy", 2026), [300, 0, 180, 0]
            )
        # A consumer may reform its own baseline as well.
        reused.baseline.apply_reform(add_levy)
        reused.baseline.calculate("test_only_levy", 2026)


def move_outside(path, kind, outside):
    """Keep the file's shape, and move one block's data out of it."""
    if kind == "external link":
        shutil.copyfile(path, outside)
    with h5py.File(path, "a") as file:
        group = file["person/2026"]
        name = next(key for key in group if group[key].dtype == np.float64)
        block = group[name]
        data, attributes = block[()], dict(block.attrs)
        del group[name]
        if kind == "external link":
            group[name] = h5py.ExternalLink(str(outside), f"/person/2026/{name}")
            return
        if kind == "external storage":
            outside.write_bytes(data.tobytes())
            new = group.create_dataset(
                name,
                shape=data.shape,
                dtype=data.dtype,
                external=[(str(outside), 0, data.nbytes)],
            )
        else:
            with h5py.File(outside, "w") as other:
                other["data"] = data
            layout = h5py.VirtualLayout(shape=data.shape, dtype=data.dtype)
            layout[...] = h5py.VirtualSource(str(outside), "data", shape=data.shape)
            new = group.create_virtual_dataset(name, layout)
        for key, value in attributes.items():
            new.attrs[key] = value


@pytest.mark.parametrize(
    "kind", ["external storage", "external link", "virtual dataset"]
)
def test_data_outside_the_file_is_refused(tmp_path, kind):
    """The digest covers the named file alone, so all the data must be in it."""
    path = local_data(tmp_path / "inside.h5")
    prepared = Simulation.prepare_baseline(dataset=path)
    move_outside(path, kind, tmp_path / "outside.bin")
    if kind == "external storage":
        # An ordinary simulation reads such a file, wherever its numbers are.
        np.testing.assert_allclose(
            values(Simulation(dataset=path), "employment_income_before_lsr", 2026),
            [30_000, 0, 18_000, 0],
        )
    with pytest.raises(ValueError, match=f"in the H5 file is .*{kind}"):
        Simulation.prepare_baseline(dataset=path)
    with pytest.raises(ValueError, match=f"in the H5 file is .*{kind}"):
        Simulation(dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared)


def test_links_inside_the_file_are_accepted_unless_they_lead_out(tmp_path):
    path, other = tmp_path / "links.h5", tmp_path / "other.h5"
    with h5py.File(other, "w") as file:
        file["data"] = [1.0]
    with h5py.File(path, "w") as file:
        file["group/data"] = [1.0]
        file["group/again"] = file["group"]
        file["soft"] = h5py.SoftLink("/group/data")
        file["nowhere"] = h5py.SoftLink("/missing")
    prepared_baseline._require_self_contained(path)
    with h5py.File(path, "a") as file:
        file["group/door"] = h5py.ExternalLink(str(other), "/")
        file["through"] = h5py.SoftLink("/group/door/data")
    with pytest.raises(ValueError, match="/group/door in the H5 file is an external"):
        prepared_baseline._require_self_contained(path)


def test_a_file_that_is_not_h5_is_refused(tmp_path):
    path = tmp_path / "text.h5"
    path.write_text("not an H5 file")
    with pytest.raises(ValueError, match="cannot be read as an H5 file"):
        Simulation.prepare_baseline(dataset=path)


def test_a_file_of_the_same_size_and_time_is_refused(tmp_path):
    path = local_data(tmp_path / "same.h5", single_year=True)
    prepared = Simulation.prepare_baseline(dataset=path)
    before = path.stat()
    content = path.read_bytes()
    earnings = np.array(30_000.0).tobytes()
    assert earnings in content
    path.write_bytes(content.replace(earnings, np.array(60_000.0).tobytes()))
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    after = path.stat()
    assert (after.st_size, after.st_mtime_ns) == (before.st_size, before.st_mtime_ns)
    with pytest.raises(ValueError, match="dataset_sha256"):
        Simulation(dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared)


@pytest.mark.parametrize("name", ["link.h5", ".h5"])
def test_a_symbolic_link_is_read_as_ordinary_construction_reads_it(tmp_path, name):
    """The loaders go by the name that the caller gave, not by its target's."""
    target = tmp_path / "stored-without-an-ending"
    local_data(tmp_path / "made.h5").rename(target)
    link = tmp_path / name
    link.symlink_to(target)
    fresh = Simulation(dataset=link, scenario=LOWER_ALLOWANCE)
    prepared = Simulation.prepare_baseline(dataset=link)
    reused = Simulation(
        dataset=link, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
    )
    assert_same_snapshot(snapshot(reused), snapshot(fresh))
    upper = tmp_path / "link.H5"
    if not upper.exists():
        upper.symlink_to(target)
    for other in (target, upper):
        with pytest.raises(ValueError, match="ends in .h5"):
            Simulation.prepare_baseline(dataset=other)


class ScaledMicrosimulation(Microsimulation):
    """Weights times a number, which its baseline takes from the options."""

    _baseline_options = {**Microsimulation._baseline_options, "scale": 1}

    def __init__(self, *args, scale=1, baseline_scale=None, **kwargs):
        self.scale = scale
        if baseline_scale is not None:
            self._baseline_options = {**self._baseline_options, "scale": baseline_scale}
        super().__init__(*args, **kwargs)

    def get_weights(self, *args, **kwargs):
        return super().get_weights(*args, **kwargs) * self.scale


class SlottedMicrosimulation(Microsimulation):
    """``ScaledMicrosimulation`` with its number outside ``__dict__``."""

    __slots__ = ("scale", "__record")
    _baseline_options = {**Microsimulation._baseline_options, "scale": 2}

    def __init__(self, *args, scale=1, **kwargs):
        self.scale = scale
        self.__record = [scale]
        super().__init__(*args, **kwargs)

    def get_weights(self, *args, **kwargs):
        return super().get_weights(*args, **kwargs) * self.scale

    @property
    def record(self):
        return self.__record


def test_a_subclass_keeps_what_it_holds_in_slots(tmp_path):
    # 2 x (100 x £30,000 + 2,000 x £18,000) = £78,000,000.
    path = local_data(tmp_path / "slots.h5", weights=[100.0, 2_000.0])
    prepared = SlottedMicrosimulation.prepare_baseline(dataset=path)

    def baseline(token):
        return SlottedMicrosimulation(
            dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=token
        ).baseline

    for each in (baseline(None), baseline(prepared)):
        assert each.calculate("employment_income_before_lsr", 2026).sum() == 78_000_000
        assert each.record == [2]
        each.record.append("changed")
    assert baseline(prepared).record == [2]


def test_the_consumers_own_baseline_options_must_match(tmp_path, monkeypatch):
    path = local_data(tmp_path / "options.h5", weights=[1_000.0, 500.0])
    prepared = ScaledMicrosimulation.prepare_baseline(dataset=path)

    def total(token, **options):
        simulation = ScaledMicrosimulation(
            dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=token, **options
        )
        return simulation.baseline.calculate("employment_income_before_lsr", 2026).sum()

    assert total(None) == total(prepared) == 1_000 * 30_000 + 500 * 18_000
    # The options are the consumer's own, so one object may set others.
    assert total(None, baseline_scale=2) == 78_000_000
    with pytest.raises(ValueError, match="baseline_options"):
        total(prepared, baseline_scale=2)
    options = ScaledMicrosimulation._baseline_options
    for changed in ({**options, "scale": 2}, {**options, "scale": 1.0}):
        monkeypatch.setattr(ScaledMicrosimulation, "_baseline_options", changed)
        assert total(None) == changed["scale"] * 39_000_000
        with pytest.raises(ValueError, match="baseline_options"):
            total(prepared)
    # An option changed in place, and one that cannot be compared.
    monkeypatch.setattr(ScaledMicrosimulation, "_baseline_options", options)
    monkeypatch.setitem(options, "scale", 2)
    with pytest.raises(ValueError, match="baseline_options"):
        total(prepared)
    monkeypatch.setitem(options, "scale", np.ones(1))
    with pytest.raises(ValueError, match="option scale is a ndarray"):
        ScaledMicrosimulation.prepare_baseline(dataset=path)


def test_only_files_that_can_change_a_result_count(tmp_path, monkeypatch):
    (tmp_path / "__init__.py").write_text("")
    (tmp_path / "parameters").mkdir()
    (tmp_path / "rate.py").write_text("RATE = 1")
    monkeypatch.setattr(
        prepared_baseline.util,
        "find_spec",
        lambda name: Mock(origin=str(tmp_path / "__init__.py")),
    )

    def fingerprint():
        return prepared_baseline._package_fingerprint("package")

    first = fingerprint()
    for leftover in (
        ".DS_Store",
        "parameters/.DS_Store",
        "Thumbs.db",
        "desktop.ini",
        ".rate.py.swp",
        "rate.py~",
        "rate.pyc",
        "__pycache__/rate.cpython-313.pyc",
        "tests/test_rate.py",
        "utils/aggregate_impact/measure.py",
    ):
        path = tmp_path / leftover
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("left behind")
        assert fingerprint() == first, leftover
    seen = {first}
    # Core reads any YAML file in the parameter folders, a hidden one too.
    for counted in ("parameters/.rate.yaml", "parameters/rate.yaml", "table.csv"):
        (tmp_path / counted).write_text("1")
        seen.add(fingerprint())
    (tmp_path / "rate.py").write_text("RATE = 2")
    seen.add(fingerprint())
    assert len(seen) == 5


def test_a_token_stays_in_its_process_and_serves_one_consumer_at_a_time(tmp_path):
    path = local_data(tmp_path / "process.h5")
    prepared = Simulation.prepare_baseline(dataset=path)
    for duplicate in (pickle.dumps, copy.copy, copy.deepcopy):
        with pytest.raises(TypeError, match="in the process that uses it"):
            duplicate(prepared)

    def consume():
        return Simulation(
            dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
        )

    # The first consumer has checked the token and is building when the second
    # starts, in another thread.
    refused = []

    def use_it_elsewhere(simulation):
        with ThreadPoolExecutor(1) as pool:
            refused.append(pool.submit(consume).exception())

    def fail(simulation):
        raise RuntimeError("stopped while building")

    for modifier, early in ((use_it_elsewhere, True), (use_it_elsewhere, False)):
        scenario = Scenario(
            simulation_modifier=modifier, applied_before_data_load=early
        )
        first = Simulation(dataset=path, scenario=scenario, prepared_baseline=prepared)
        assert values(first.baseline, "income_tax", 2026)[0] == pytest.approx(3_486)
        assert isinstance(refused[-1], ValueError)
        assert "another thread" in str(refused[-1])
    with pytest.raises(RuntimeError, match="stopped while building"):
        Simulation(
            dataset=path,
            scenario=Scenario(simulation_modifier=fail),
            prepared_baseline=prepared,
        )
    # The same thread may build one consumer while it builds another.
    nested = []
    Simulation(
        dataset=path,
        scenario=Scenario(simulation_modifier=lambda _: nested.append(consume())),
        prepared_baseline=prepared,
    )
    assert values(nested[0].baseline, "income_tax", 2026)[0] == pytest.approx(3_486)
    # Another thread may use it afterwards.
    with ThreadPoolExecutor(1) as pool:
        elsewhere = pool.submit(consume).result()
    assert_same_snapshot(
        snapshot(elsewhere, years=(2026,)), snapshot(consume(), years=(2026,))
    )


class SystemInASlot(Microsimulation):
    """Its slots are named by a generator, and one refers to its own system."""

    __slots__ = (name for name in ("system", "people", "note"))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.system = self.tax_benefit_system
        self.people = self.populations["person"]
        self.note = "outer"


class NoteTwice(SystemInASlot):
    """The same name as its base's slot, for another value."""

    __slots__ = ("note",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        SystemInASlot.note.__set__(self, "inner")


def test_a_slot_that_refers_to_the_simulation_itself_still_does(tmp_path):
    path = local_data(tmp_path / "families.h5")
    prepared = NoteTwice.prepare_baseline(dataset=path)
    baseline = NoteTwice(
        dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
    ).baseline
    assert baseline.system is baseline.tax_benefit_system
    assert baseline.people is baseline.populations["person"]
    assert baseline.note == "outer"
    assert SystemInASlot.note.__get__(baseline) == "inner"


class LockHolder(Microsimulation):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.lock = threading.Lock()


def test_a_simulation_that_cannot_be_copied_is_refused(tmp_path):
    path = local_data(tmp_path / "families.h5")
    with pytest.raises(ValueError, match="cannot be copied"):
        LockHolder.prepare_baseline(dataset=path)


class AllowanceInASlot(Simulation):
    """One slot refers to a parameter of its system, one to its inner baseline."""

    __slots__ = ("allowance", "inner", "kept")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        system = self.tax_benefit_system
        self.allowance = system.parameters.get_child(PERSONAL_ALLOWANCE)
        self.inner = self.baseline
        rates = system.parameters.gov.hmrc.income_tax.rates.uk
        self.kept = {
            "tree": system.parameters,
            "values": [self.allowance.values_list],
            "bracket": rates.brackets[1],
            "variable": system.variables["income_tax"],
            "entity": system.person_entity,
            "holder": self.person.get_holder("age"),
        }


def test_a_slot_that_holds_a_parameter_changes_its_own_baseline(tmp_path):
    """A parent earning £30,000, whose baseline's saved allowance becomes £10,000.

    20% of (30,000 - 10,000) = £4,000, however the baseline was made. The next
    consumer still has current law's 20% of (30,000 - 12,570) = £3,486.
    """
    path = local_data(tmp_path / "slot.h5", families=[(30_000, False)])
    prepared = AllowanceInASlot.prepare_baseline(dataset=path)

    def baseline(token):
        return AllowanceInASlot(
            dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=token
        ).baseline

    for token in (None, prepared):
        world = baseline(token)
        # An update gives the parameter a new list.
        assert world.kept["values"][0] is world.allowance.values_list
        world.allowance.update(period="year:2026:1", value=10_000)
        world.tax_benefit_system.reset_parameter_caches()
        world.drop_computed_arrays()
        assert values(world, "income_tax", 2026) == pytest.approx(4_000)

        system, kept = world.tax_benefit_system, world.kept
        rates = system.parameters.gov.hmrc.income_tax.rates.uk
        assert world.inner is world.baseline
        assert kept["tree"] is system.parameters
        assert kept["bracket"] is rates.brackets[1]
        assert kept["variable"] is system.variables["income_tax"]
        assert kept["entity"].get_variable("age") is system.variables["age"]
        assert kept["holder"] is world.person.get_holder("age")
    assert values(baseline(prepared), "income_tax", 2026) == pytest.approx(3_486)


def test_a_changed_bracket_history_stays_in_its_consumer(tmp_path):
    """The thresholds a scale was loaded with settle which of two equal ones applies.

    With the higher rate's threshold at zero, all taxable income pays it: 40% of
    (30,000 - 12,570) = £6,972. A baseline whose basic rate was loaded with a
    threshold of £50,000 takes the basic rate instead: £3,486.
    """
    path = local_data(tmp_path / "brackets.h5", families=[(30_000, False)])
    prepared = Simulation.prepare_baseline(dataset=path)

    def tax(*, change):
        world = Simulation(
            dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
        ).baseline
        system = world.tax_benefit_system
        basic, higher = system.parameters.gov.hmrc.income_tax.rates.uk.brackets[:2]
        if change:
            history = basic.loaded_values["threshold"]
            history.update(dict.fromkeys(history, 50_000))
        higher.threshold.update(period="year:2026:1", value=0)
        system.reset_parameter_caches()
        world.drop_computed_arrays()
        return values(world, "income_tax", 2026)

    assert tax(change=True) == pytest.approx(3_486)
    assert tax(change=False) == pytest.approx(6_972)


def test_a_token_is_held_until_the_microsimulation_is_built(tmp_path, monkeypatch):
    """Its missing take-up warning comes last, and is still part of building it."""
    path = local_data(tmp_path / "held.h5")
    prepared = Microsimulation.prepare_baseline(dataset=path)

    def consume(**options):
        return Microsimulation(
            dataset=path,
            scenario=LOWER_ALLOWANCE,
            prepared_baseline=prepared,
            **options,
        )

    refused, places = [], []

    def use_it_elsewhere(message, category, filename, *_):
        if "take-up defaults" in str(message):
            places.append(filename)
            with ThreadPoolExecutor(1) as pool:
                refused.append(
                    pool.submit(consume, warn_on_missing_takeup_inputs=False)
                )

    with warnings.catch_warnings():
        warnings.simplefilter("always")
        monkeypatch.setattr(warnings, "showwarning", use_it_elsewhere)
        consume()
    assert [str(each.exception())[:60] for each in refused] == [
        "Cannot use a prepared baseline: another thread is using it n"
    ]
    # The warning names the line that asked for the simulation.
    assert places == [__file__]
    consume(warn_on_missing_takeup_inputs=False)


def held_by(kind, simulation):
    allowance = simulation.tax_benefit_system.parameters.get_child(PERSONAL_ALLOWANCE)
    variable = simulation.tax_benefit_system.variables["household_net_income"]
    seen = []
    return {
        "function": lambda: allowance,
        "function's own list": lambda: seen,
        "function's variable": lambda: variable,
        "function's default": lambda parameter=allowance: parameter,
        "function in a partial": functools.partial(lambda: simulation),
        "weak reference": weakref.ref(simulation),
        "list's method": seen.append,
        "dated view": simulation.tax_benefit_system.parameters("2026-01-01").gov,
    }[kind]


class Holder(Simulation):
    kind = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.held = held_by(self.kind, self)


@pytest.mark.parametrize(
    "kind",
    [
        "function",
        "function's own list",
        "function's variable",
        "function's default",
        "function in a partial",
        "weak reference",
        "list's method",
        "dated view",
    ],
)
def test_what_a_copy_cannot_make_its_own_is_refused(tmp_path, monkeypatch, kind):
    """Python copies these by name, so a copy's would act on the original."""
    path = local_data(tmp_path / "held.h5", families=[(30_000, False)])
    monkeypatch.setattr(Holder, "kind", kind)
    with pytest.raises(ValueError, match="cannot be copied"):
        Holder.prepare_baseline(dataset=path)


def test_what_a_copy_can_make_its_own_is_kept(tmp_path, monkeypatch):
    path = local_data(tmp_path / "method.h5", families=[(30_000, False)])

    def held(kind, simulation):
        system = simulation.tax_benefit_system
        allowance = system.parameters.get_child(PERSONAL_ALLOWANCE)
        return [allowance.update, functools.partial(simulation.calculate), len, values]

    monkeypatch.setattr(sys.modules[__name__], "held_by", held)
    prepared = Holder.prepare_baseline(dataset=path)
    world = Holder(
        dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
    ).baseline
    update, calculate, *_ = world.held
    update(period="year:2026:1", value=10_000)
    world.tax_benefit_system.reset_parameter_caches()
    world.drop_computed_arrays()
    assert np.asarray(calculate("income_tax", 2026)) == pytest.approx(4_000)


class FormulaOverAllowance(Simulation):
    """Its own variable's formula reads the allowance that the simulation saved."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        allowance = self.tax_benefit_system.parameters.get_child(PERSONAL_ALLOWANCE)

        class basic_rate_tax(Variable):
            value_type = float
            entity = Person
            definition_period = YEAR
            label = "basic rate tax"

            def formula(person, period, parameters):
                taxable = person("employment_income", period) - allowance(period.start)
                return 0.2 * np.maximum(taxable, 0)

        self.tax_benefit_system.add_variable(basic_rate_tax)


class BranchKeeper(Simulation):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.get_branch("raise")


@pytest.mark.parametrize(
    "cls, reason",
    [
        (FormulaOverAllowance, "a function that refers to a Parameter"),
        (BranchKeeper, "branches .raise."),
    ],
)
def test_a_formula_or_branch_that_a_copy_would_lose_is_refused(tmp_path, cls, reason):
    """A copy's formula would read the original's allowance; its branch would go."""
    path = local_data(tmp_path / "own.h5", families=[(30_000, False)])
    with pytest.raises(ValueError, match=reason):
        cls.prepare_baseline(dataset=path)


class RaisedWages(Simulation):
    """Its constructor gives its own wages for 2026."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.set_input("employment_income_before_lsr", 2026, np.array([50_000.0]))


class WagesWithoutScenario(Simulation):
    """Raises the wages only where no scenario argument was given at all."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "scenario" not in kwargs or "situation" not in kwargs:
            self.set_input("employment_income_before_lsr", 2026, np.array([50_000.0]))


def test_preparation_passes_the_arguments_that_ordinary_construction_passes(tmp_path):
    """Income tax is 20% of (30,000 - 12,570) = £3,486, however the baseline is made."""
    path = local_data(tmp_path / "arguments.h5", families=[(30_000, False)])
    prepared = WagesWithoutScenario.prepare_baseline(dataset=path)
    for token in (None, prepared):
        baseline = WagesWithoutScenario(
            dataset=path,
            scenario=LOWER_ALLOWANCE,
            situation=None,
            prepared_baseline=token,
        ).baseline
        assert values(baseline, "income_tax", 2026) == pytest.approx(3_486)


def test_a_subclass_may_set_an_input_in_its_constructor(tmp_path):
    """Income tax is 20% of (50,000 - 12,570) = £7,486, however the baseline is made."""
    path = local_data(tmp_path / "raised.h5", families=[(30_000, False)])
    prepared = RaisedWages.prepare_baseline(dataset=path)
    for token in (None, prepared, prepared):
        baseline = RaisedWages(
            dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=token
        ).baseline
        assert values(baseline, "income_tax", 2026) == pytest.approx(7_486)
        # The next consumer still has the wages that the constructor set.
        baseline.set_input("employment_income_before_lsr", 2026, np.zeros(1))
        assert values(baseline, "income_tax", 2026) == pytest.approx(0)
