"""Properties of `benunit_reported_capital`, the benefit unit's recorded capital.

A dataset records financial capital (the benefit unit's savings and
investments, -1 when nothing is recorded). Universal Credit replaces only
financial proxies with that observation. `uc_reported_capital` and
`pension_credit_reported_capital` are separate complete overrides and both
default to -1; Pension Credit also assesses the financial input separately.

Invariants, over generated households of one or two benefit units:

1. Separation: both programmes' complete overrides remain -1 without an
   explicit value, including when the financial input is supplied.
2. Differential: without property or person-level capital, a financial
   observation gives the same assessment as explicitly setting that unit's
   complete override too. Each unit consumes the same amount from the financial
   pool in both cases, preserving the residual available to other units.
3. Precedence: a programme variable set directly wins for that programme only.
4. Financial identity and bounds: without property or person-level capital,
   a unit with recorded R >= 0 has UC assessable capital R. Assessable capital
   is never negative.
5. Monotonicity: assessable capital never falls, and eligibility and the award
   never rise, as recorded capital rises. Tariff income never falls while the
   unit remains eligible; it is zero once the capital limit excludes the unit.
6. Uprating: a dataset that stores the input, or either programme variable
   directly as datasets built before the input did, projects it to later years
   exactly as it projects `savings`.
7. Periods: the input set for one year is uprated into later years. A
   programme variable set directly applies only to the years it is set, as for
   any formula variable. Later years use the financial input, when present,
   while both complete programme overrides return to -1.
"""

from pathlib import Path

import numpy as np
import pytest
import yaml
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

import pandas as pd

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2025
SETTINGS = settings(
    max_examples=15,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
recorded = st.one_of(st.just(-1), st.integers(min_value=0, max_value=40_000))
PROGRAMME_VARIABLES = ["uc_reported_capital", "pension_credit_reported_capital"]
OUTPUTS = [
    "uc_reported_capital",
    "pension_credit_reported_capital",
    "uc_assessable_capital",
    "pension_credit_assessable_capital",
    "is_uc_eligible",
    "uc_tariff_income",
    "universal_credit",
    "pension_credit",
]


@st.composite
def households(draw):
    units = []
    for _ in range(draw(st.integers(min_value=1, max_value=2))):
        units.append(
            {
                "ages": draw(
                    st.lists(
                        st.sampled_from([25, 40, 58, 70, 82]), min_size=1, max_size=2
                    )
                ),
                "children": draw(st.integers(min_value=0, max_value=2)),
                "earnings": draw(st.sampled_from([0, 0, 9_000, 30_000])),
                "state_pension": draw(st.sampled_from([0, 9_000])),
                "recorded": draw(recorded),
            }
        )
    household = {
        "savings": draw(st.sampled_from([0, 4_000, 30_000, 120_000])),
        "corporate_wealth": draw(st.sampled_from([0, 50_000])),
        "rent": draw(st.sampled_from([0, 7_200])),
    }
    return units, household


def simulate(units, household, benunit_inputs):
    year = str(YEAR)
    people, benunits, members = {}, {}, []
    for i, unit in enumerate(units):
        names = []
        for j, age in enumerate(unit["ages"]):
            name = f"a{i}_{j}"
            people[name] = {
                "age": {year: age},
                "is_claimant_or_partner": {year: True},
                "employment_income": {year: unit["earnings"] if j == 0 else 0},
                "state_pension": {year: unit["state_pension"] if age >= 66 else 0},
            }
            names.append(name)
        for k in range(unit["children"]):
            name = f"c{i}_{k}"
            people[name] = {
                "age": {year: 4 + 3 * k},
                "is_claimant_or_partner": {year: False},
            }
            names.append(name)
        benunits[f"b{i}"] = {
            "members": names,
            **{k: {year: v} for k, v in benunit_inputs[i].items()},
        }
        members += names
    situation = {
        "people": people,
        "benunits": benunits,
        "households": {
            "h": {
                "members": members,
                "tenure_type": {
                    year: "RENT_PRIVATELY" if household["rent"] else "OWNED_OUTRIGHT"
                },
                **{k: {year: v} for k, v in household.items()},
            }
        },
    }
    return Simulation(situation=situation)


def outputs(sim):
    return {v: np.asarray(sim.calculate(v, YEAR), dtype=float) for v in OUTPUTS}


@SETTINGS
@given(households())
def test_financial_capital_matches_complete_override_without_nonfinancial_assets(case):
    units, household = case
    via_input = simulate(
        units,
        household,
        [{"benunit_reported_capital": u["recorded"]} for u in units],
    )
    via_programmes = simulate(
        units,
        household,
        [
            {
                "benunit_reported_capital": u["recorded"],
                **{v: u["recorded"] for v in PROGRAMME_VARIABLES},
            }
            for u in units
        ],
    )
    a, b = outputs(via_input), outputs(via_programmes)
    for i, unit in enumerate(units):
        assert a["uc_reported_capital"][i] == -1
        assert a["pension_credit_reported_capital"][i] == -1
        if unit["recorded"] >= 0:
            assert a["uc_assessable_capital"][i] == unit["recorded"]
    for v in OUTPUTS:
        if v in PROGRAMME_VARIABLES:
            continue
        np.testing.assert_allclose(a[v], b[v], rtol=0, atol=1e-6, err_msg=v)
    for v in ["uc_assessable_capital", "pension_credit_assessable_capital"]:
        assert np.all(a[v] >= 0)


@SETTINGS
@given(households(), recorded, st.integers(min_value=0, max_value=40_000))
def test_programme_variable_set_directly_wins_for_that_programme(case, base, uc):
    units, household = case
    inputs = [{"benunit_reported_capital": base}] + [
        {"benunit_reported_capital": u["recorded"]} for u in units[1:]
    ]
    inputs[0]["uc_reported_capital"] = uc
    sim = simulate(units, household, inputs)
    assert sim.calculate("uc_reported_capital", YEAR)[0] == uc
    assert sim.calculate("pension_credit_reported_capital", YEAR)[0] == -1
    assert sim.calculate("uc_assessable_capital", YEAR)[0] == uc


@SETTINGS
@given(
    households(),
    st.integers(min_value=0, max_value=40_000),
    st.integers(min_value=0, max_value=40_000),
)
def test_uc_never_rises_with_recorded_capital(case, x, y):
    units, household = case
    low, high = sorted([x, y])

    def run(value):
        inputs = [{"benunit_reported_capital": value}] + [
            {"benunit_reported_capital": u["recorded"]} for u in units[1:]
        ]
        return outputs(simulate(units, household, inputs))

    lo, hi = run(low), run(high)
    assert hi["uc_assessable_capital"][0] >= lo["uc_assessable_capital"][0]
    if hi["is_uc_eligible"][0]:
        assert hi["uc_tariff_income"][0] >= lo["uc_tariff_income"][0]
    assert hi["is_uc_eligible"][0] <= lo["is_uc_eligible"][0]
    assert hi["universal_credit"][0] <= lo["universal_credit"][0] + 1e-6


def test_recorded_capital_uprates_with_savings():
    """Reports retain rounded GDP levels. The programme variables are formulas,
    which cannot also carry an uprating index, but stay in the same
    uprating_indices.yaml group so a dataset that stores them directly (such
    as one built before the input existed) projects them the same way."""
    from policyengine_uk.system import system

    variables = system.variables
    indices = yaml.safe_load(
        (Path(__file__).parents[1] / "data" / "uprating_indices.yaml").read_text()
    )
    # Only savings compound GDP growth without rounding the index (#4032).
    growth = "gov.economic_assumptions.yoy_growth.obr.per_capita"
    assert [k for k, v in indices.items() if "savings" in v] == [f"{growth}.savings"]
    assert indices[f"{growth}.savings"] == ["savings"]
    recorded = variables["benunit_reported_capital"]
    index = "gov.economic_assumptions.indices.obr.per_capita"
    assert recorded.uprating == f"{index}.gdp"
    assert variables["savings"].uprating == f"{index}.savings"
    assert recorded.default_value == -1
    assert not recorded.formulas
    for name in ["benunit_reported_capital", *PROGRAMME_VARIABLES]:
        assert name in indices[f"{growth}.gdp"]
    for name in PROGRAMME_VARIABLES:
        assert variables[name].formulas
        assert variables[name].uprating is None
        assert variables[name].default_value == -1


def _dataset(benunit_columns, savings):
    """Three single adults, one per benefit unit and household, aged 30, 50
    and 75 so that both programmes assess them."""
    ids = np.arange(1, 4)
    person = pd.DataFrame(
        {
            "person_id": ids,
            "person_benunit_id": ids,
            "person_household_id": ids,
            "age": [30, 50, 75],
        }
    )
    household = pd.DataFrame(
        {
            "household_id": ids,
            "household_weight": 1.0,
            "region": "LONDON",
            "rent": 0.0,
            "tenure_type": "OWNED_OUTRIGHT",
            "council_tax": 0.0,
            "savings": savings,
        }
    )
    benunit = pd.DataFrame({"benunit_id": ids, **benunit_columns})
    return UKSingleYearDataset(
        person=person, benunit=benunit, household=household, fiscal_year=2025
    )


def test_stored_financial_observations_and_explicit_overrides_project_like_savings():
    recorded = [10_000.0, -1.0, 0.0]
    savings = [10_000.0, 20_000.0, 30_000.0]
    for columns in [
        {"benunit_reported_capital": recorded},
        # As a dataset built before the input existed stores them.
        {"uc_reported_capital": recorded, "pension_credit_reported_capital": recorded},
    ]:
        sim = Microsimulation(dataset=_dataset(columns, savings))
        growth = (
            sim.calculate("savings", 2027).values
            / sim.calculate("savings", 2025).values
        )
        assert np.all(growth > 1)
        projected_names = list(columns)
        for name in PROGRAMME_VARIABLES:
            if name in columns:
                continue
            for year in [2025, 2027]:
                np.testing.assert_array_equal(
                    sim.calculate(name, year).values,
                    [-1, -1, -1],
                )
        for name in projected_names:
            first = sim.calculate(name, 2025).values
            later = sim.calculate(name, 2027).values
            np.testing.assert_array_equal(first, recorded)
            np.testing.assert_allclose(later, np.array(recorded) * growth, rtol=1e-6)
            # A stored -1 stays negative, so "nothing recorded" survives.
            assert later[1] < 0
        expected_assessable = np.array([recorded[0], savings[1], recorded[2]])
        np.testing.assert_allclose(
            sim.calculate("uc_assessable_capital", 2025).values,
            expected_assessable,
            rtol=1e-6,
        )
        np.testing.assert_allclose(
            sim.calculate("uc_assessable_capital", 2027).values,
            expected_assessable * growth,
            rtol=1e-6,
        )


def _single_adult(benunit_inputs, age=30):
    return Simulation(
        situation={
            "people": {"p": {"age": {"2025": age}}},
            "benunits": {"b": {"members": ["p"], **benunit_inputs}},
            "households": {"h": {"members": ["p"], "savings": {"2025": 50_000}}},
        }
    )


def test_input_set_once_is_uprated_into_later_years():
    sim = _single_adult({"benunit_reported_capital": {"2025": 10_000}}, age=75)
    index = sim.tax_benefit_system.parameters.get_child(
        "gov.economic_assumptions.indices.obr.per_capita.gdp"
    )
    expected = 10_000 * index("2026-01-01") / index("2025-01-01")
    assert sim.calculate("uc_reported_capital", 2026)[0] == -1
    assert sim.calculate("pension_credit_reported_capital", 2026)[0] == -1
    np.testing.assert_allclose(
        sim.calculate("pension_credit_assessable_capital", 2026)[0],
        expected,
        rtol=1e-6,
    )
    np.testing.assert_allclose(
        sim.calculate("uc_assessable_capital", 2026)[0], expected, rtol=1e-6
    )


def test_programme_variable_set_directly_applies_to_its_year_only():
    """Intended: set the input to have a value carried into later years."""
    for name in PROGRAMME_VARIABLES:
        sim = _single_adult({name: {"2025": 3_000}})
        assert sim.calculate(name, 2025)[0] == 3_000
        assert sim.calculate(name, 2026)[0] == -1
    # With nothing recorded for 2026, UC falls back to the household proxy.
    sim = _single_adult({"uc_reported_capital": {"2025": 3_000}})
    np.testing.assert_allclose(
        sim.calculate("uc_assessable_capital", 2026)[0],
        sim.calculate("savings", 2026)[0],
        rtol=1e-6,
    )
    assert sim.calculate("savings", 2026)[0] > 50_000
