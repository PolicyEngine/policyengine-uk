"""Diagnose the final CTR selection without treating cash differences as sources."""

import importlib

import numpy as np
import pandas as pd
import pytest
from policyengine_core.periods import period as period_

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario, Variable, BenUnit, YEAR

YEAR_VALUE = 2026
AWARD = "council_tax_benefit"


def api():
    return importlib.import_module("policyengine_uk.utils.council_tax_benefit_sources")


def selector_sim(
    claimants=(True,),
    supported=(True,),
    simulated=(250,),
    reported=(300,),
    household_simulates=(True,),
    shared=False,
):
    """Isolate selector branches; these inputs are not policy cash oracles."""
    if len(household_simulates) == 1:
        household_simulates = household_simulates * len(claimants)
    people, families, households = {}, {}, {}
    for i, claimant in enumerate(claimants):
        person = f"p{i}"
        people[person] = {
            "age": {YEAR_VALUE: 40},
            "council_tax_benefit_reported": {YEAR_VALUE: reported[i]},
        }
        families[f"b{i}"] = {
            "members": [person],
            "council_tax_reduction_claimant_benunit": {YEAR_VALUE: claimant},
            "council_tax_reduction_scheme_supported": {YEAR_VALUE: supported[i]},
            "simulated_council_tax_reduction_benunit": {YEAR_VALUE: simulated[i]},
            "council_tax_reduction_joint_liability_share": {
                YEAR_VALUE: 1 / len(claimants) if shared else 1
            },
        }
        if not shared:
            households[f"h{i}"] = {
                "members": [person],
                "council_tax": {YEAR_VALUE: 1000},
                "council_tax_reduction_household_has_simulated_claim": {
                    YEAR_VALUE: household_simulates[i]
                },
            }
    if shared:
        households["h"] = {
            "members": list(people),
            "council_tax": {YEAR_VALUE: 1000},
            "council_tax_reduction_household_has_simulated_claim": {YEAR_VALUE: True},
        }
    return Simulation(
        situation={"people": people, "benunits": families, "households": households}
    )


def test_api_is_available():
    assert callable(api().council_tax_benefit_sources)
    assert callable(api().compare_council_tax_benefit_sources)


@pytest.mark.parametrize(
    "claimant,supported,household_simulates,expected,amount",
    [
        (True, True, True, "SIMULATED", 250),
        (True, True, False, "SIMULATED", 250),
        (True, False, True, "REPORTED", 300),
        (True, False, False, "REPORTED", 300),
        (False, True, True, "SUPPRESSED", 0),
        (False, False, True, "SUPPRESSED", 0),
        (False, True, False, "REPORTED", 300),
        (False, False, False, "REPORTED", 300),
    ],
)
def test_actual_selector_truth_table(
    claimant, supported, household_simulates, expected, amount
):
    sim = selector_sim(
        (claimant,), (supported,), household_simulates=(household_simulates,)
    )
    result = api().council_tax_benefit_sources(sim, YEAR_VALUE)
    assert result.source.tolist() == [expected]
    np.testing.assert_array_equal(result.amount, [amount])
    np.testing.assert_array_equal(result.amount, sim.calculate(AWARD, YEAR_VALUE))
    assert result.index.tolist() == list(sim.populations["benunit"].ids)


def test_zero_awards_keep_three_distinct_sources():
    sim = selector_sim((True, True, False), (True, False, True), (0, 0, 0), (0, 0, 0))
    result = api().council_tax_benefit_sources(sim, YEAR_VALUE)
    assert result.source.tolist() == ["SIMULATED", "REPORTED", "SUPPRESSED"]
    np.testing.assert_array_equal(result.amount, [0, 0, 0])


def test_equal_award_switch_and_same_source_cash_change():
    baseline = selector_sim(simulated=(300,))
    switch = selector_sim(supported=(False,))
    result = api().compare_council_tax_benefit_sources(baseline, switch, YEAR_VALUE)
    assert result.source_changed.tolist() == [True]
    np.testing.assert_array_equal(result.baseline_amount, result.reform_amount)
    cash_change = selector_sim(simulated=(100,))
    result = api().compare_council_tax_benefit_sources(
        baseline, cash_change, YEAR_VALUE
    )
    assert result.source_changed.tolist() == [False]
    assert result.baseline_amount.iloc[0] != result.reform_amount.iloc[0]


def test_reported_joint_liability_cap_keeps_reported_identity():
    sim = selector_sim((True, True), (True, False), (200, 0), (0, 900), shared=True)
    result = api().council_tax_benefit_sources(sim, YEAR_VALUE)
    assert result.source.tolist() == ["SIMULATED", "REPORTED"]
    np.testing.assert_array_equal(result.amount, [200, 500])


def test_native_mixed_age_uc_reform_switch():
    situation = {
        "people": {
            "older": {
                "age": {YEAR_VALUE: 70},
                "is_household_head": {YEAR_VALUE: True},
                "basic_state_pension": {YEAR_VALUE: 5200},
                "council_tax_benefit_reported": {YEAR_VALUE: 300},
            },
            "partner": {
                "age": {YEAR_VALUE: 55},
                "employment_income": {YEAR_VALUE: 5500},
            },
        },
        "benunits": {
            "family": {
                "members": ["older", "partner"],
                "would_claim_uc": {YEAR_VALUE: True},
            }
        },
        "households": {
            "home": {
                "members": ["older", "partner"],
                "region": {YEAR_VALUE: "SOUTH_EAST"},
                "local_authority": {YEAR_VALUE: "MAIDSTONE"},
                "tenure_type": {YEAR_VALUE: "OWNED_OUTRIGHT"},
                "council_tax": {YEAR_VALUE: 3000},
            }
        },
    }
    baseline = Simulation(situation=situation)
    prefix = "gov.dwp.universal_credit.standard_allowance.amount"
    old = baseline.tax_benefit_system.parameters(
        YEAR_VALUE
    ).gov.dwp.universal_credit.standard_allowance.amount
    names = ("SINGLE_YOUNG", "SINGLE_OLD", "COUPLE_YOUNG", "COUPLE_OLD")
    changes = {
        f"{prefix}.{name}": {"2026-04-30": float(getattr(old, name)) + 30}
        for name in names
    }
    reform = Simulation(
        situation=situation, scenario=Scenario(parameter_changes=changes)
    )
    new = reform.tax_benefit_system.parameters(
        YEAR_VALUE
    ).gov.dwp.universal_credit.standard_allowance.amount
    for name in names:
        assert float(getattr(new, name)) - float(getattr(old, name)) == pytest.approx(
            30
        )
    assert baseline.calculate("universal_credit", YEAR_VALUE)[0] == 0
    assert reform.calculate("universal_credit", YEAR_VALUE)[0] > 0
    for variable in (
        "council_tax_reduction_pensioner",
        "council_tax_reduction_scheme_supported",
    ):
        assert baseline.calculate(variable, YEAR_VALUE)[0]
        assert not reform.calculate(variable, YEAR_VALUE)[0]
    for sim in (baseline, reform):
        assert sim.calculate("is_uc_eligible", YEAR_VALUE)[0]
        assert sim.calculate("is_claimant_or_partner", YEAR_VALUE).tolist() == [
            True,
            True,
        ]
        assert sim.calculate("council_tax_reduction_claimant_benunit", YEAR_VALUE)[0]
        assert (
            sim.calculate("council_tax_benefit_reported", YEAR_VALUE, map_to="benunit")[
                0
            ]
            == 300
        )
        assert sim.calculate(AWARD, YEAR_VALUE)[0] > 0
    result = api().compare_council_tax_benefit_sources(baseline, reform, YEAR_VALUE)
    assert result.baseline_source.tolist() == ["SIMULATED"]
    assert result.reform_source.tolist() == ["REPORTED"]
    assert result.source_changed.tolist() == [True]
    np.testing.assert_array_equal(
        result.baseline_amount, baseline.calculate(AWARD, YEAR_VALUE)
    )
    np.testing.assert_array_equal(
        result.reform_amount, reform.calculate(AWARD, YEAR_VALUE)
    )


def test_dataset_report_column_does_not_override_final_award():
    # Public dataset schema: one row per person and explicit numeric IDs.
    frame = pd.DataFrame(
        {
            "person_id__2026": [101],
            "person_benunit_id__2026": [201],
            "person_household_id__2026": [301],
            "benunit_id__2026": [201],
            "household_id__2026": [301],
            "age__2026": [40],
            "council_tax_benefit_reported__2026": [300],
            "council_tax_reduction_claimant_benunit__2026": [True],
            "council_tax_reduction_scheme_supported__2026": [False],
            "simulated_council_tax_reduction_benunit__2026": [250],
            "council_tax_reduction_joint_liability_share__2026": [1],
            "council_tax__2026": [1000],
            "council_tax_reduction_household_has_simulated_claim__2026": [True],
        }
    )
    sim = Simulation(dataset=frame)
    assert sim.get_holder("council_tax_benefit_reported").get_input_periods(
        sim.branch_name
    )
    assert not sim.get_holder(AWARD).get_input_periods(sim.branch_name)
    result = api().council_tax_benefit_sources(sim, YEAR_VALUE)
    assert result.source.tolist() == ["REPORTED"]
    np.testing.assert_array_equal(result.amount, [300])


def test_scottish_computed_award_is_simulated():
    sim = Simulation(
        situation={
            "age": 40,
            "region": "SCOTLAND",
            "council_tax": 1000,
            "council_tax_benefit_reported": 300,
        }
    )
    assert sim.calculate("council_tax_reduction_scheme_supported", YEAR_VALUE)[0]
    assert sim.calculate("council_tax_reduction_claimant_benunit", YEAR_VALUE)[0]
    assert api().council_tax_benefit_sources(sim, YEAR_VALUE).source.tolist() == [
        "SIMULATED"
    ]


@pytest.mark.parametrize("period", ["2026-01", "year:2026:2", "year:2026-02:1"])
def test_non_calendar_year_periods_are_rejected(period):
    with pytest.raises(ValueError, match="calendar year"):
        api().council_tax_benefit_sources(selector_sim(), period)


def test_comparison_requires_two_simulations():
    sim = selector_sim()
    assert "source_changed" not in api().council_tax_benefit_sources(sim, YEAR_VALUE)
    with pytest.raises(ValueError, match="two simulations"):
        api().compare_council_tax_benefit_sources(None, sim, YEAR_VALUE)


@pytest.mark.parametrize("difference", ["reorder", "duplicate", "membership", "role"])
def test_comparison_rejects_misaligned_populations(difference):
    a = selector_sim((True, True), (True, True), (250, 250), (300, 300))
    b = selector_sim((True, True), (True, True), (250, 250), (300, 300))
    if difference == "reorder":
        b.populations["person"].ids = b.populations["person"].ids[::-1]
    elif difference == "duplicate":
        b.populations["benunit"].ids = np.array(["b0", "b0"])
    elif difference == "membership":
        b.populations["benunit"].members_entity_id = np.array([1, 0])
    else:
        b.populations["benunit"].members_role = np.array([None, None], dtype=object)
    with pytest.raises(ValueError, match="align"):
        api().compare_council_tax_benefit_sources(a, b, YEAR_VALUE)
    assert a.get_holder(AWARD).get_array(period_(YEAR_VALUE), a.branch_name) is None


@pytest.mark.parametrize("period", [2025, YEAR_VALUE, 2027])
def test_final_award_inputs_are_rejected(period):
    sim = selector_sim()
    sim.set_input(AWARD, period, [123])
    with pytest.raises(ValueError, match="override"):
        api().council_tax_benefit_sources(sim, YEAR_VALUE)


def test_inherited_final_input_and_model_stored_awards_are_rejected():
    sim = selector_sim()
    sim.set_input(AWARD, YEAR_VALUE, [123])
    child = sim.get_branch("child")
    with pytest.raises(ValueError, match="override"):
        api().council_tax_benefit_sources(child, YEAR_VALUE)
    stored = selector_sim()
    stored.get_holder(AWARD).put_in_cache(
        np.array([123], dtype=np.float32), period_(YEAR_VALUE), stored.branch_name
    )
    with pytest.raises(ValueError, match="override"):
        api().council_tax_benefit_sources(stored, YEAR_VALUE)


def test_neutralized_and_replaced_final_formulas_are_rejected():
    sim = selector_sim()
    sim.tax_benefit_system.neutralize_variable(AWARD)
    with pytest.raises(ValueError, match="formula"):
        api().council_tax_benefit_sources(sim, YEAR_VALUE)

    class council_tax_benefit(Variable):
        value_type = float
        entity = BenUnit
        definition_period = YEAR
        label = "Custom final award"

        def formula(benunit, period, parameters):
            return 123

    custom = selector_sim()
    custom.tax_benefit_system.update_variable(council_tax_benefit)
    with pytest.raises(ValueError, match="formula"):
        api().council_tax_benefit_sources(custom, YEAR_VALUE)


def test_named_branch_input_changes_and_detached_frames():
    parent = selector_sim()
    before = api().council_tax_benefit_sources(parent, YEAR_VALUE)
    child = parent.get_branch("child")
    child.set_input("council_tax_reduction_scheme_supported", YEAR_VALUE, [False])
    comparison = api().compare_council_tax_benefit_sources(parent, child, YEAR_VALUE)
    assert comparison.source_changed.tolist() == [True]
    before.loc[:, "source"] = "ALTERED"
    before.loc[:, "amount"] = -1
    again = api().council_tax_benefit_sources(parent, YEAR_VALUE)
    assert again.source.tolist() == ["SIMULATED"]
    np.testing.assert_array_equal(again.amount, [250])
    child.set_input("council_tax_benefit_reported", YEAR_VALUE, [900])
    assert api().council_tax_benefit_sources(child, YEAR_VALUE).amount.tolist() == [900]


def test_disabled_simulated_benefits_final_inputs_are_rejected():
    simulation = Simulation(
        situation={"age": 40, "council_tax_benefit_reported": 300},
        scenario=Scenario(
            parameter_changes={
                "gov.contrib.policyengine.disable_simulated_benefits": {
                    "2025-04-30": True
                }
            }
        ),
    )
    assert simulation.get_holder(AWARD).get_input_periods(simulation.branch_name)
    with pytest.raises(ValueError, match="override"):
        api().council_tax_benefit_sources(simulation, YEAR_VALUE)


def test_uncached_native_award_keeps_its_computed_source():
    situation = {
        "age": 40,
        "region": "SCOTLAND",
        "council_tax": 1000,
        "council_tax_benefit_reported": 300,
    }
    ordinary = Simulation(situation=situation)
    uncached = Simulation(situation=situation)
    # Core's real cache opt-out path; the final formula and its inputs stay native.
    uncached.opt_out_cache = True
    uncached.tax_benefit_system.cache_blacklist = [AWARD]
    expected = ordinary.calculate(AWARD, YEAR_VALUE)
    assert expected[0] > 0
    assert uncached.calculate("council_tax_reduction_claimant_benunit", YEAR_VALUE)[0]
    assert uncached.calculate("council_tax_reduction_scheme_supported", YEAR_VALUE)[0]
    holder = uncached.get_holder(AWARD)
    assert holder.get_array(period_(YEAR_VALUE), uncached.branch_name) is None
    result = api().council_tax_benefit_sources(uncached, YEAR_VALUE)
    assert holder.get_array(period_(YEAR_VALUE), uncached.branch_name) is None
    assert result.source.tolist() == ["SIMULATED"]
    np.testing.assert_array_equal(result.amount, expected)


def test_added_final_formula_mask_is_rejected():
    class council_tax_benefit(Variable):
        defined_for = "is_couple"

    sim = selector_sim()
    sim.tax_benefit_system.update_variable(council_tax_benefit)
    with pytest.raises(ValueError, match="formula"):
        api().council_tax_benefit_sources(sim, YEAR_VALUE)


def test_transparent_wrapper_is_rejected_with_formula_context():
    baseline = selector_sim()
    original_formula = baseline.tax_benefit_system.variables[AWARD].get_formula(
        period_(YEAR_VALUE)
    )

    class council_tax_benefit(Variable):
        value_type = float
        entity = BenUnit
        definition_period = YEAR
        label = "Wrapped final award"

        def formula(benunit, period, parameters):
            return original_formula(benunit, period, parameters)

    wrapped = selector_sim()
    wrapped.tax_benefit_system.update_variable(council_tax_benefit)
    np.testing.assert_array_equal(
        wrapped.calculate(AWARD, YEAR_VALUE), baseline.calculate(AWARD, YEAR_VALUE)
    )
    with pytest.raises(
        ValueError, match="standard final award formula; wrapped or replaced formulas"
    ):
        api().council_tax_benefit_sources(wrapped, YEAR_VALUE)
