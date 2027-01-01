"""Synthetic donor and consumer contracts for the participation wage hierarchy."""

import copy

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.dynamics import participation as p
from policyengine_uk.model_api import WEEKS_IN_YEAR

YEAR = 2025
ANNUAL = 18.8 * WEEKS_IN_YEAR
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


class DonorSimulation:
    """Positional person arrays; household geography must be explicitly mapped."""

    def __init__(self, rows, *, labelled=False, retention=0.6):
        rates, ages, sexes, regions, weights = map(np.asarray, zip(*rows))
        self.data = {
            "employment_income": rates.astype(float) * 1000,
            "hours_worked": np.where(rates.astype(float) > 0, 1000.0, 0.0),
            "age": ages.astype(float),
            "gender": sexes,
            "region": regions,
            "household_weight": weights.astype(float),
            "adult_index": np.ones(len(rows), dtype=int),
        }
        self.labelled = labelled
        self.retention = retention
        self.baseline = None
        self.requests = []

    @property
    def compares_with_current_law(self):
        return self.baseline is not None

    def current_law_simulation(self):
        return self if self.baseline is None else self.baseline

    def calculate(self, variable, period=None, **kwargs):
        self.requests.append((variable, period, kwargs.get("map_to")))
        if variable in ("region", "household_weight"):
            assert kwargs.get("map_to") == "person"
        result = (
            1000 + self.retention * self.data["employment_income"]
            if variable == "household_net_income"
            else self.data[variable].copy()
        )
        if self.labelled:
            return pd.Series(result, index=np.arange(len(result))[::-1] + 100)
        return result

    def set_input(self, variable, year, values):
        self.data[variable] = np.asarray(values).copy()

    def reset_calculations(self):
        pass

    def clone(self):
        # set_input replaces arrays, so the copy needs only its own dictionary.
        copied = copy.copy(self)
        copied.data = dict(self.data)
        return copied


def donors(rate, *, age=42, sex="FEMALE", region="LONDON", n=5, weights=None):
    if weights is None:
        weights = np.ones(n)
    return [(rate, age, sex, region, weight) for weight in weights]


def recipient(*, age=42, sex="FEMALE", region="LONDON"):
    return [(0, age, sex, region, 1)]


def hourly(rows, **kwargs):
    return p.impute_wages_for_nonworkers(DonorSimulation(rows, **kwargs), YEAR) / ANNUAL


def regional_rows():
    return (
        donors(10)
        + donors(30, region="SCOTLAND")
        + recipient()
        + recipient(region="SCOTLAND")
    )


def test_supported_regions_produce_distinct_wages_and_workers_stay_zero():
    result = hourly(regional_rows())
    np.testing.assert_array_equal(result[:10], 0)
    np.testing.assert_allclose(result[-2:], [10, 30])


@pytest.mark.parametrize("young,old", [(22, 27), (16, 21), (63, 78)])
def test_actual_five_year_age_bands_are_not_legacy_clipped(young, old):
    rows = donors(10, age=young) + donors(30, age=old)
    rows += recipient(age=young) + recipient(age=old)
    np.testing.assert_allclose(hourly(rows)[-2:], [10, 30])


def test_sparse_region_pools_only_same_sex_and_five_year_band():
    rows = donors(100, n=2) + donors(20, region="SCOTLAND")
    rows += donors(50, age=47, n=10) + donors(200, sex="MALE", n=20) + recipient()
    assert hourly(rows)[-1] == pytest.approx(20)


@pytest.mark.parametrize("count,expected", [(4, 20), (5, 100)])
def test_raw_count_threshold_then_legacy_fallback(count, expected):
    rows = donors(100, n=count) + donors(20, age=47, n=6) + recipient()
    assert hourly(rows)[-1] == pytest.approx(expected)


@pytest.mark.parametrize("scale", [1e-250, 1, 1e250])
def test_effective_support_is_scale_invariant_and_rejects_concentration(scale):
    rows = donors(100, weights=np.array([100, 1, 1, 1, 1]) * scale)
    rows += donors(20, age=47, n=6, weights=np.repeat(100 * scale, 6)) + recipient()
    assert hourly(rows)[-1] == pytest.approx(20)
    rows = donors(100, weights=np.ones(5) * scale)
    rows += donors(20, age=47, n=6, weights=np.ones(6) * scale) + recipient()
    assert hourly(rows)[-1] == pytest.approx(100)


@pytest.mark.parametrize("bad_weight", [0, -1, np.nan, np.inf])
def test_invalid_weight_does_not_complete_fine_support(bad_weight):
    rows = donors(100, n=4) + donors(100, n=1, weights=[bad_weight])
    rows += donors(20, region="SCOTLAND", n=6) + recipient()
    assert hourly(rows)[-1] == pytest.approx(20)


def test_nonfinite_hourly_wage_does_not_complete_fine_support():
    rows = donors(100, n=4) + donors(np.inf, n=1)
    rows += donors(20, region="SCOTLAND", n=6) + recipient()
    assert hourly(rows)[-1] == pytest.approx(20)


def test_fine_median_remains_robust_to_low_implied_wages():
    assert hourly(donors(0.001, n=1) + donors(10, n=4) + recipient())[
        -1
    ] == pytest.approx(10)


@pytest.mark.parametrize("region", ["UNKNOWN", "NOT_A_REGION"])
def test_unknown_region_bypasses_regional_cell(region):
    rows = donors(100, region=region) + donors(20, region="SCOTLAND", n=10)
    assert hourly(rows + recipient(region=region))[-1] == pytest.approx(20)


def test_sparse_legacy_and_zero_weights_retain_original_median():
    assert hourly(donors(12, n=1, weights=[0]) + recipient())[-1] == pytest.approx(12)
    assert hourly(donors(17, age=70, n=1) + recipient(age=99))[-1] == pytest.approx(17)


def test_missing_age_or_empty_sex_cell_uses_overall_and_no_donors_returns_zero():
    rows = donors(19, n=1) + recipient(age=np.nan) + recipient(sex="MALE")
    np.testing.assert_allclose(hourly(rows)[-2:], [19, 19])
    assert hourly(recipient())[0] == 0


def test_year_units_order_labels_and_no_random_draws():
    rows = regional_rows()
    sim = DonorSimulation(rows, labelled=True)
    state = np.random.get_state()
    result = p.impute_wages_for_nonworkers(sim, 2027, 25)
    np.testing.assert_allclose(result[-2:], np.array([10, 30]) * 25 * WEEKS_IN_YEAR)
    assert ("region", 2027, "person") in sim.requests
    assert all(period == 2027 for _, period, _ in sim.requests)
    after = np.random.get_state()
    assert state[0] == after[0] and state[2:] == after[2:]
    np.testing.assert_array_equal(state[1], after[1])
    permutation = np.random.RandomState(5).permutation(len(rows))
    shuffled = hourly([rows[i] for i in permutation])
    np.testing.assert_allclose(shuffled[np.argsort(permutation)], hourly(rows))
    np.testing.assert_allclose(hourly(rows, labelled=True), hourly(rows))


def mapped_situation():
    rows = regional_rows()
    order = [item for pair in zip(range(5), range(5, 10)) for item in pair] + [10, 11]
    people = {
        f"p{i}": {
            "age": {str(YEAR): rows[i][1]},
            "gender": rows[i][2],
            "employment_income": {str(YEAR): rows[i][0] * 1000},
            "hours_worked": {str(YEAR): 1000 if rows[i][0] else 0},
        }
        for i in order
    }
    london = [f"p{i}" for i in [0, 1, 2, 3, 4, 10]]
    scotland = [f"p{i}" for i in [5, 6, 7, 8, 9, 11]]
    groups = {"scot": {"members": scotland}, "london": {"members": london}}
    households = {
        "scot": {
            "members": scotland,
            "region": {str(YEAR): "SCOTLAND"},
            "household_weight": 7,
        },
        "london": {
            "members": london,
            "region": {str(YEAR): "LONDON"},
            "household_weight": 2,
        },
    }
    return {"people": people, "benunits": groups, "households": households}


def test_real_microsimulation_maps_region_to_person_and_matches_arrays():
    situation = mapped_situation()
    micro = Microsimulation(situation=situation)
    plain = Simulation(situation=situation)
    np.testing.assert_allclose(
        p.impute_wages_for_nonworkers(micro, YEAR),
        p.impute_wages_for_nonworkers(plain, YEAR),
    )
    np.testing.assert_allclose(
        p.impute_wages_for_nonworkers(micro, YEAR)[-2:] / ANNUAL, [10, 30]
    )
    np.testing.assert_array_equal(
        np.asarray(micro.calculate("household_weight", YEAR, map_to="person"))[-2:],
        [2, 7],
    )
    # A real omitted region defaults to London, not observed-location metadata.
    del situation["households"]["london"]["region"]
    default = Simulation(situation=situation)
    np.testing.assert_allclose(
        p.impute_wages_for_nonworkers(default, YEAR)[-2:] / ANNUAL, [10, 30]
    )


def test_real_gain_quintile_and_entry_consume_regional_imputation(monkeypatch):
    rows = regional_rows()
    sim = DonorSimulation(rows, retention=0.9)
    sim.baseline = DonorSimulation(rows, retention=0.6)
    expected = np.array([10, 30]) * ANNUAL
    gain = p.calculate_gain_to_work(sim, YEAR)
    np.testing.assert_allclose(gain.gain_to_work.to_numpy()[-2:], 0.9 * expected)
    np.testing.assert_array_equal(sim.data["employment_income"][-2:], 0)
    # Observed earnings are 10k/30k (1,000 hours). FTE entrant earnings are
    # 19.5k/58.5k, so unchanged thresholds [10k,16k,24k,30k] imply ranks 3/5.
    np.testing.assert_array_equal(p.calculate_earnings_quintile(sim, YEAR)[-2:], [3, 5])
    from policyengine_uk.dynamics import labour_supply

    monkeypatch.setattr(
        labour_supply,
        "calculate_excluded_from_labour_supply_responses",
        lambda *args: np.zeros(len(rows), dtype=bool),
    )
    monkeypatch.setattr(
        p,
        "calculate_participation_elasticities",
        lambda *args: np.repeat(10.0, len(rows)),
    )
    original = sim.data["employment_income"].copy()
    result = p.apply_participation_responses(sim, YEAR, random_seed=92)
    np.testing.assert_allclose(sim.data["employment_income"][-2:], expected)
    np.testing.assert_array_equal(sim.data["employment_income"][:-2], original[:-2])
    np.testing.assert_allclose(sim.data["hours_worked"][-2:], ANNUAL)
    assert np.asarray(result.participation_response)[-2:].all()
    np.testing.assert_allclose(np.asarray(result.gtw_pct_change)[-2:], 0.5)


@pytest.mark.parametrize("large_weight,expected", [(4, 100), (5, 20)])
def test_effective_support_boundary_controls_fallback(large_weight, expected):
    # neff=64/20=3.2 versus81/29<3, with the same five raw donors.
    rows = donors(100, weights=[large_weight, 1, 1, 1, 1])
    rows += donors(20, age=47, n=10, weights=np.repeat(10, 10)) + recipient()
    assert hourly(rows)[-1] == pytest.approx(expected)


def test_real_simulation_entry_uses_hierarchical_wages_and_annual_hours(monkeypatch):
    # 1,800 donor hours put the entrant FTE values strictly between/outside
    # observed thresholds, avoiding an unrelated floating-point tie boundary.
    people, benunits, households = {}, {}, {}
    for i, (rate, age, sex, region, _) in enumerate(regional_rows()):
        name = f"p{i}"
        people[name] = {
            "age": {str(YEAR): age},
            "gender": sex,
            "employment_income": {str(YEAR): rate * 1800},
            "hours_worked": {str(YEAR): 1800 if rate else 0},
        }
        benunits[name] = {"members": [name]}
        households[name] = {"members": [name], "region": {str(YEAR): region}}
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform={
            "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
                str(YEAR): 100000
            }
        },
    )
    expected = np.array([10, 30]) * ANNUAL
    original = np.asarray(sim.calculate("employment_income", YEAR)).copy()
    np.testing.assert_allclose(p.impute_wages_for_nonworkers(sim, YEAR)[-2:], expected)
    # Real net-income calculations, with supplied public households only.
    baseline = p.calculate_gain_to_work(sim.baseline, YEAR)
    reform = p.calculate_gain_to_work(sim, YEAR)
    assert (baseline.gain_to_work.to_numpy() > 0).all()
    assert (
        reform.gain_to_work.to_numpy()[:-2] > baseline.gain_to_work.to_numpy()[:-2]
    ).all()
    np.testing.assert_array_equal(
        np.asarray(sim.calculate("employment_income", YEAR)), original
    )
    np.testing.assert_array_equal(p.calculate_earnings_quintile(sim, YEAR)[-2:], [2, 5])
    # The Scottish recipient has a positive gain change; make that entry
    # deterministic with an explicit coefficient. Do not force entry for the
    # London recipient, whose earnings are already below the personal allowance.
    assert reform.gain_to_work.iloc[-1] > baseline.gain_to_work.iloc[-1]
    coefficients = np.repeat(100000.0, len(people))
    from policyengine_uk.dynamics import labour_supply

    monkeypatch.setattr(
        labour_supply,
        "calculate_excluded_from_labour_supply_responses",
        lambda *args: np.zeros(len(people), dtype=bool),
    )
    monkeypatch.setattr(
        p, "calculate_participation_elasticities", lambda *args: coefficients
    )
    result = p.apply_participation_responses(sim, YEAR, random_seed=92)
    np.testing.assert_allclose(
        np.asarray(sim.calculate("employment_income", YEAR))[-1],
        expected[-1],
        rtol=1e-7,
    )
    np.testing.assert_array_equal(
        np.asarray(sim.calculate("employment_income", YEAR))[:-2], original[:-2]
    )
    np.testing.assert_allclose(
        np.asarray(sim.calculate("hours_worked", YEAR))[-1], ANNUAL
    )
    assert np.asarray(result.participation_response)[-1]


@pytest.mark.parametrize("scale", [1e-250, 1.0, 1e250])
def test_inclusive_effective_support_is_invariant_for_all_donor_orders(scale):
    from itertools import permutations

    # Exact neff=(1+1+1+3+6)^2/(1+1+1+9+36)=3 meets the inclusive gate.
    weights = np.array([1, 1, 1, 3, 6], dtype=float) * scale
    for order in permutations(range(5)):
        assert p._supported_fine_wage(
            np.repeat(100.0, 5), weights[list(order)]
        ) == pytest.approx(100)


@pytest.mark.parametrize("scale", [1e-250, 1.0, 1e250])
@pytest.mark.parametrize("delta,expected", [(-1e-10, 100), (1e-10, 0)])
def test_rounding_guard_does_not_relax_nearby_support_cutoff(scale, delta, expected):
    # Near weight6, increasing the last weight reduces neff at about0.25/unit.
    # These support differences (~2.5e-11) exceed the eight-ULP guard by >7,000x.
    weights = np.array([1, 1, 1, 3, 6 + delta], dtype=float) * scale
    assert p._supported_fine_wage(np.repeat(100.0, 5), weights) == pytest.approx(
        expected
    )


def support_boundary_situation(order):
    weights = [1, 1, 1, 3, 6]
    people, benunits, households = {}, {}, {}
    for i in list(order) + list(range(5, 12)):
        name = f"p{i}"
        rate = 100 if i < 5 else 20 if i < 11 else 0
        age = 42 if i < 5 or i == 11 else 47
        weight = weights[i] if i < 5 else 100 if i < 11 else 1
        people[name] = {
            "age": {str(YEAR): age},
            "gender": "FEMALE",
            "employment_income": {str(YEAR): rate * 1000},
            "hours_worked": {str(YEAR): 1000 if rate else 0},
        }
        benunits[name] = {"members": [name]}
        households[name] = {
            "members": [name],
            "region": {str(YEAR): "LONDON"},
            "household_weight": {str(YEAR): weight},
        }
    return {"people": people, "benunits": benunits, "households": households}


def test_support_boundary_permutation_preserves_real_gain_and_quintile():
    results = []
    for order in ([0, 1, 3, 2, 4], [0, 1, 2, 3, 4]):
        sim = Simulation(situation=support_boundary_situation(order))
        original = np.asarray(sim.calculate("employment_income", YEAR)).copy()
        runtime_weights = np.asarray(
            sim.calculate("household_weight", YEAR, map_to="person")
        )
        # Exercise the public float32 storage path from the review reproducer.
        assert runtime_weights.dtype == np.float32
        imputed = p.impute_wages_for_nonworkers(sim, YEAR)
        assert imputed[-1] == pytest.approx(100 * 18.8 * WEEKS_IN_YEAR)
        gain = p.calculate_gain_to_work(sim, YEAR)
        quintile = p.calculate_earnings_quintile(sim, YEAR)
        results.append((imputed[-1], gain.gain_to_work.iloc[-1], quintile[-1]))
        np.testing.assert_array_equal(
            np.asarray(sim.calculate("employment_income", YEAR)), original
        )
        assert quintile[-1] == 5
    np.testing.assert_array_equal(results[0], results[1])
