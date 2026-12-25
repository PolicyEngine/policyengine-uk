"""Throwaway: a reused baseline against one built on the spot. Not for the pull request."""

import gc
import multiprocessing
import os
import shutil
from concurrent.futures import ThreadPoolExecutor

import h5py
import numpy as np
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.model_api import Scenario
from policyengine_uk.tests.test_prepared_baseline import (
    LOWER_ALLOWANCE,
    PERSONAL_ALLOWANCE,
    VAT,
    local_data,
    move_outside,
    zero_tax_reform,
)

FAMILIES = [(30_000, True), (18_000, True), (0, True), (125_000, False)]


def pair(cls, path, scenario=LOWER_ALLOWANCE, **options):
    prepared = cls.prepare_baseline(dataset=path, **options)
    fresh = cls(dataset=path, scenario=scenario, **options)
    reused = cls(
        dataset=path, scenario=scenario, prepared_baseline=prepared, **options
    )
    return fresh, reused, prepared


def outcome(simulation, name, period):
    try:
        return np.array(simulation.calculate(name, period))
    except Exception as error:  # the same failure counts as the same outcome
        return f"{type(error).__name__}"


def different(first, second, year, names=None):
    bad, good = [], 0
    variables = first.tax_benefit_system.variables
    for name in names or sorted(variables):
        unit = variables[name].definition_period
        period = f"{year}-05" if str(unit) == "month" else year
        a, b = outcome(first, name, period), outcome(second, name, period)
        if isinstance(a, str) or isinstance(b, str):
            if not (isinstance(a, str) and isinstance(b, str) and a == b):
                bad.append((name, str(a)[:60], str(b)[:60]))
            continue
        same = a.dtype == b.dtype and a.shape == b.shape
        if same and a.dtype.kind in "fc":
            same = a.tobytes() == b.tobytes()
        elif same:
            same = bool((a == b).all())
        good += same
        if not same:
            bad.append((name, a.tolist(), b.tolist()))
    return bad, good


@pytest.mark.parametrize("cls", [Simulation, Microsimulation])
@pytest.mark.parametrize("year", [2024, 2027])
def test_every_variable(tmp_path, cls, year):
    path = local_data(tmp_path / "all.h5", families=FAMILIES, gains=True)
    fresh, reused, _ = pair(cls, path)
    for one, other in (
        (fresh.baseline, reused.baseline),
        (fresh.baseline.baseline, reused.baseline.baseline),
        (fresh, reused),
    ):
        bad, good = different(one, other, year)
        assert not bad, bad[:5]
        assert good > 1_000


def test_every_variable_from_one_stored_year(tmp_path):
    path = local_data(tmp_path / "one.h5", families=FAMILIES, single_year=True)
    fresh, reused, _ = pair(Simulation, path)
    bad, good = different(fresh.baseline, reused.baseline, 2030)
    assert not bad, bad[:5]
    assert good > 1_000


NAMES = [
    "employment_income",
    "income_tax",
    "national_insurance",
    "universal_credit",
    "child_benefit",
    "vat",
    "household_net_income",
    "hbai_household_net_income",
    "region",
    "would_claim_uc",
    "capital_gains_tax",
    "state_pension",
]


def wages(sim):
    sim.set_input("employment_income_before_lsr", 2026, [50_000, 0, 1, 0, 9_000, 0, 7])


def early_wages(sim):
    sim.set_input("employment_income_before_lsr", 2025, [45_000, 0, 1, 0, 9_000, 0, 7])


def rent(sim):
    sim.set_input("rent", 2026, [12_000, 9_000, 6_000, 0])
    sim.set_input("tenure_type", 2026, ["RENT_PRIVATELY"] * 4)
    sim.set_input("would_claim_uc", 2026, [True] * 4)


def dictionary(sim):
    sim.apply_reform({PERSONAL_ALLOWANCE: {"2026": 11_000}})


def structural(sim):
    sim.apply_reform(zero_tax_reform())


def update(sim):
    sim.tax_benefit_system.parameters.get_child(PERSONAL_ALLOWANCE).update(
        period="year:2026:1", value=9_000
    )
    sim.tax_benefit_system.reset_parameter_caches()
    sim.drop_computed_arrays()


def drop_input(sim):
    sim.delete_arrays("employment_income_before_lsr", 2026)


def branch(sim):
    other = sim.get_branch("mine", clone_system=True)
    other.set_input("employment_income_before_lsr", 2026, [1_000.0] * 7)
    other.calculate("household_net_income", 2026)


def neutral(sim):
    sim.tax_benefit_system.neutralize_variable("child_benefit")
    sim.drop_computed_arrays()


def scenario(sim):
    Scenario(parameter_changes={VAT: 0.25}).apply(sim)


@pytest.mark.parametrize("single", [False, True])
@pytest.mark.parametrize(
    "edits",
    [
        [wages, early_wages],
        [rent, dictionary],
        [structural, wages],
        [update, rent],
        [drop_input, wages],
        [branch, neutral, wages],
        [scenario, early_wages, dictionary],
    ],
    ids=lambda edits: "+".join(edit.__name__ for edit in edits),
)
def test_edits_after_reuse(tmp_path, edits, single):
    path = local_data(tmp_path / "e.h5", families=FAMILIES, single_year=single)
    fresh, reused, prepared = pair(Simulation, path)
    for level in ("baseline", "inner"):
        one, other = fresh.baseline, reused.baseline
        if level == "inner":
            one, other = one.baseline, other.baseline
        for edit in edits:
            outcomes = []
            for sim in (one, other):
                try:
                    edit(sim)
                    outcomes.append(None)
                except Exception as error:
                    outcomes.append(f"{type(error).__name__}: {error}"[:200])
            assert outcomes[0] == outcomes[1]
            for year in (2025, 2026, 2028):
                bad, _ = different(one, other, year, NAMES)
                assert not bad, (level, edit.__name__, year, bad[:3])
    later = Simulation(
        dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
    )
    new = Simulation(dataset=path, scenario=LOWER_ALLOWANCE)
    for year in (2025, 2026, 2028):
        assert not different(new.baseline, later.baseline, year, NAMES)[0]
        assert not different(
            new.baseline.baseline, later.baseline.baseline, year, NAMES
        )[0]


@pytest.mark.parametrize("single", [False, True])
def test_exports_clones_and_subsets(tmp_path, single):
    path = local_data(tmp_path / "x.h5", families=FAMILIES, single_year=single)
    fresh, reused, _ = pair(Microsimulation, path)
    one, other = fresh.baseline, reused.baseline
    a, b = one.to_input_dataframe(), other.to_input_dataframe()
    assert list(a.columns) == list(b.columns)
    assert a.equals(b)
    c = UKSingleYearDataset.from_simulation(one, 2026)
    d = UKSingleYearDataset.from_simulation(other, 2026)
    for table in ("person", "benunit", "household"):
        assert getattr(c, table).equals(getattr(d, table))
    bad, _ = different(one.clone(), other.clone(), 2026, NAMES)
    assert not bad
    halves = [sim.subsample(n=2, seed="a") for sim in (one, other)]
    np.testing.assert_array_equal(halves[0].household.ids, halves[1].household.ids)
    assert not different(*halves, 2026, NAMES)[0]


def test_reforms_that_look_at_the_baseline(tmp_path):
    path = local_data(tmp_path / "r.h5", families=FAMILIES, gains=True)
    prepared = Microsimulation.prepare_baseline(dataset=path)
    lsr = "gov.simulation.labor_supply_responses."
    for changes in (
        {lsr + "income_elasticity": -0.1, lsr + "substitution_elasticity": 0.2},
        {"gov.simulation.capital_gains_responses.elasticity": -0.5},
        {"gov.contrib.policyengine.disable_simulated_benefits": True},
        {"gov.contrib.policyengine.budget.nhs": 10},
        {"gov.abolitions.child_benefit": True},
    ):
        both = {**changes, PERSONAL_ALLOWANCE: {"2026": 10_000}}
        outcomes = []
        for token in (None, prepared):
            try:
                outcomes.append(
                    Microsimulation(
                        dataset=path,
                        scenario=Scenario(parameter_changes=both),
                        prepared_baseline=token,
                    )
                )
            except Exception as error:
                outcomes.append(f"{type(error).__name__}: {error}"[:300])
        if isinstance(outcomes[0], str):
            assert outcomes[0] == outcomes[1]
            print("both refused", changes, outcomes[0])
            continue
        one, other = outcomes
        for year in (2025, 2026):
            assert not different(one, other, year, NAMES)[0]
            assert not different(one.baseline, other.baseline, year, NAMES)[0]


def test_threads_give_a_refusal_or_the_right_answer(tmp_path):
    path = local_data(tmp_path / "t.h5", families=FAMILIES)
    prepared = Simulation.prepare_baseline(dataset=path)
    expected = np.array(Simulation(dataset=path).calculate("household_net_income", 2026))

    def consume(_):
        try:
            sim = Simulation(
                dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared
            )
        except ValueError as error:
            return str(error)
        return np.array(sim.baseline.calculate("household_net_income", 2026))

    with ThreadPoolExecutor(3) as pool:
        got = list(pool.map(consume, range(6)))
    for item in got:
        if isinstance(item, str):
            assert "another thread" in item
        else:
            np.testing.assert_array_equal(item, expected)
    np.testing.assert_array_equal(consume(0), expected)


def _child(prepared, path, queue):
    sim = Simulation(dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared)
    queue.put(np.array(sim.baseline.calculate("household_net_income", 2026)).tolist())


def test_fork_and_a_consumer_that_outlives_its_token(tmp_path):
    path = local_data(tmp_path / "f.h5")
    prepared = Simulation.prepare_baseline(dataset=path)
    expected = np.array(Simulation(dataset=path).calculate("household_net_income", 2026))
    context = multiprocessing.get_context("fork")
    queue = context.Queue()
    child = context.Process(target=_child, args=(prepared, path, queue))
    child.start()
    assert queue.get(timeout=300) == expected.tolist()
    child.join()
    sim = Simulation(dataset=path, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared)
    del prepared
    gc.collect()
    np.testing.assert_array_equal(
        sim.baseline.calculate("household_net_income", 2026), expected
    )


def test_a_failed_consumer_leaves_the_token_usable(tmp_path):
    path = local_data(tmp_path / "b.h5")
    prepared = Simulation.prepare_baseline(dataset=path)

    def broken(sim):
        raise RuntimeError("stop")

    with pytest.raises(RuntimeError):
        Simulation(
            dataset=path,
            scenario=Scenario(simulation_modifier=broken),
            prepared_baseline=prepared,
        )
    os.chdir(tmp_path)
    for name in ("b.h5", str(path), path):
        sim = Simulation(dataset=name, scenario=LOWER_ALLOWANCE, prepared_baseline=prepared)
        assert sim.baseline.calculate("income_tax", 2026)[0] == pytest.approx(3_486)


def test_every_block_moved_outside_is_refused(tmp_path):
    source = local_data(tmp_path / "s.h5")
    blocks = []
    with h5py.File(source, "r") as file:
        file.visititems(
            lambda name, item: blocks.append(name)
            if isinstance(item, h5py.Dataset) and item.dtype.kind in "fib" and item.size
            else None
        )
    assert len(blocks) > 20
    for block in blocks:
        path = tmp_path / "moved.h5"
        shutil.copyfile(source, path)
        with h5py.File(path, "a") as file:
            data = file[block][()]
            outside = tmp_path / "out.bin"
            outside.write_bytes(np.ascontiguousarray(data).tobytes())
            del file[block]
            file.create_dataset(
                block, shape=data.shape, dtype=data.dtype,
                external=[(str(outside), 0, data.nbytes)],
            )
        with pytest.raises(ValueError, match="external storage"):
            Simulation.prepare_baseline(dataset=path)
    whole = tmp_path / "whole.h5"
    with h5py.File(whole, "w") as file:
        for name in ("person", "benunit", "household", "time_period"):
            file[name] = h5py.ExternalLink(str(source), f"/{name}")
    with pytest.raises(ValueError, match="an external link"):
        Simulation.prepare_baseline(dataset=whole)


def test_the_report_in_figures(tmp_path):
    """Fails on purpose so that its figures are printed."""
    path = local_data(tmp_path / "report.h5")
    scenario = Scenario(parameter_changes={VAT: 0.22})
    prepared = Simulation.prepare_baseline(dataset=path)

    def consume():
        return Simulation(dataset=path, scenario=scenario, prepared_baseline=prepared)

    def net(sim):
        return np.array(sim.calculate("household_net_income", 2026)).tolist()

    lines = []
    first = consume()
    first.baseline.tax_benefit_system.get_variable("household_net_income").adds.append(
        "household_market_income"
    )
    lines.append(("fresh", net(Simulation(dataset=path, scenario=scenario).baseline)))
    lines.append(("later consumer", net(consume().baseline)))
    lines.append(("changed consumer", net(first.baseline)))
    definition = prepared._simulation.tax_benefit_system.get_variable(
        "household_net_income"
    ).adds
    lines.append(("definition in the preparation", list(definition)))
    target = tmp_path / "noending"
    shutil.copyfile(path, target)
    link = tmp_path / "link.h5"
    link.symlink_to(target)
    token = Simulation.prepare_baseline(dataset=link)
    sim = Simulation(dataset=link, scenario=scenario, prepared_baseline=token)
    lines.append(
        ("link earnings", float(sim.baseline.calculate("employment_income", 2026).sum()))
    )
    move_outside(path, "external storage", tmp_path / "out.bin")
    for make in (consume, lambda: Simulation.prepare_baseline(dataset=path)):
        try:
            make()
            lines.append(("external", "ACCEPTED"))
        except ValueError as error:
            lines.append(("external", str(error)))
    pytest.fail("\n".join(f"E> {name}: {value}" for name, value in lines))
