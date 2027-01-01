import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import policyengine_uk.scenarios.uc_reform as uc_reform
from policyengine_uk import Scenario, Simulation

YEARS = range(2025, uc_reform.REBALANCING_YEARS[-1] + 1)


def _uc_claimant(age_2025: int) -> dict:
    return {
        "people": {
            "person": {
                "age": {year: age_2025 + year - 2025 for year in YEARS},
                "employment_income": {year: 0 for year in YEARS},
                "uc_limited_capability_for_WRA": {year: True for year in YEARS},
            }
        },
        "benunits": {"benunit": {"members": ["person"]}},
        "households": {"household": {"members": ["person"]}},
    }


class _FixedRng:
    def __init__(self, values):
        self.values = np.array(values, dtype=float)

    def random(self, size):
        assert size == len(self.values)
        return self.values


def _force_uc_seed(monkeypatch, values):
    monkeypatch.setattr(
        uc_reform.np.random, "default_rng", lambda seed: _FixedRng(values)
    )


# UC Regs 2013 reg. 36 table, monthly: 2025-26 as up-rated in April 2025, and
# 2026-27 as SI 2026/113 reg. 3(3) substitutes it
# (https://www.legislation.gov.uk/uksi/2026/113/made).
STANDARD_ALLOWANCE_2025 = {
    "SINGLE_YOUNG": 316.98,
    "SINGLE_OLD": 400.14,
    "COUPLE_YOUNG": 497.55,
    "COUPLE_OLD": 628.10,
}
STANDARD_ALLOWANCE_2026 = {
    "SINGLE_YOUNG": 338.58,
    "SINGLE_OLD": 424.90,
    "COUPLE_YOUNG": 528.34,
    "COUPLE_OLD": 666.97,
}
LCWRA_2025 = 423.27
PROTECTED_LCWRA_2026 = 429.80
# Relevant CPI percentage for 2026-27: CPI rose 3.8% in the year to September
# 2025, the rate the 2026-27 up-rating applied.
CPI_FACTOR_2026 = 1.038


def _standard_allowances(sim: Simulation, year: int) -> dict:
    amounts = sim.tax_benefit_system.parameters(
        str(year)
    ).gov.dwp.universal_credit.standard_allowance.amount
    return {
        claimant_type: float(amounts[claimant_type])
        for claimant_type in uc_reform.STANDARD_ALLOWANCE_TYPES
    }


def _cpi_factor(sim: Simulation, year: int) -> float:
    # s. 4(4)(a): the CPI 12-month rate in the September before the tax year.
    inputs = sim.tax_benefit_system.parameters.gov.economic_assumptions.statutory_uprating_inputs
    return 1 + float(inputs.cpi_september(f"{year - 1}-09-01"))


@pytest.mark.parametrize("age_2025", [20, 30])
def test_pre_2026_claimants_get_the_legislated_2026_27_amount(monkeypatch, age_2025):
    # SI 2026/113 reg. 3(3)(b) sets one amount, £429.80, for every pre-2026
    # claimant, whatever their age.
    _force_uc_seed(monkeypatch, [0.99])
    sim = Simulation(situation=_uc_claimant(age_2025))

    assert sim.calculate("uc_LCWRA_element", 2026)[0] == pytest.approx(
        PROTECTED_LCWRA_2026 * 12
    )


@pytest.mark.parametrize("age_2025", [20, 30])
def test_projected_years_take_the_section_4_floor(monkeypatch, age_2025):
    _force_uc_seed(monkeypatch, [0.99])
    sim = Simulation(situation=_uc_claimant(age_2025))

    previous = sim.calculate("uc_LCWRA_element", 2026)[0] / 12
    for year in range(2027, 2030):
        amount = sim.calculate("uc_LCWRA_element", year)[0] / 12
        factor = max(_cpi_factor(sim, year), 1.0)
        before = _standard_allowances(sim, year - 1)
        now = _standard_allowances(sim, year)
        shortfalls = [
            (previous + before[t]) * factor - (amount + now[t])
            for t in uc_reform.STANDARD_ALLOWANCE_TYPES
        ]
        # Simulation outputs are float32, so compare to a tenth of a penny.
        # s. 4(2): every pairing keeps up with CPI, and the amount never falls.
        assert max(shortfalls) <= 1e-3
        assert amount >= previous - 1e-3
        # The lowest such amount: it stayed put, or some pairing binds.
        assert amount == pytest.approx(previous, rel=0, abs=1e-3) or max(
            shortfalls
        ) == pytest.approx(0, rel=0, abs=1e-3)
        previous = amount


def test_section_4_floor_reproduces_the_legislated_2026_27_amount():
    # Differential against the published figure: the s. 4 floor from the
    # 2025-26 amounts at the 3.8% relevant CPI percentage is SI 2026/113's
    # £429.80.
    floor = uc_reform.protected_lcwra_floor(
        LCWRA_2025, STANDARD_ALLOWANCE_2025, STANDARD_ALLOWANCE_2026, CPI_FACTOR_2026
    )
    assert round(floor, 2) == PROTECTED_LCWRA_2026


CPI_SEPTEMBER = "gov.economic_assumptions.statutory_uprating_inputs.cpi_september"
PROTECTED = "gov.dwp.universal_credit.rebalancing.protected_health_element"


def _protected_monthly(sim: Simulation, year: int) -> float:
    return sim.calculate("uc_LCWRA_element", year)[0] / 12


def test_projection_uses_the_september_cpi_rate(monkeypatch):
    # s. 4(4)(a): September 2026 CPI sets the 2027-28 floor. A 9% September
    # 2026 rate, far above any standard allowance growth, must lift the
    # protected amount by exactly the floor.
    _force_uc_seed(monkeypatch, [0.99])
    sim = Simulation(
        situation=_uc_claimant(30),
        # The rebalancing modifier runs when the simulation is built, so the
        # change must apply before then.
        scenario=Scenario(
            parameter_changes={CPI_SEPTEMBER: {"2026-09-01": 0.09}},
            applied_before_data_load=True,
        ),
    )
    expected = uc_reform.protected_lcwra_floor(
        PROTECTED_LCWRA_2026,
        _standard_allowances(sim, 2026),
        _standard_allowances(sim, 2027),
        1.09,
    )
    assert expected > PROTECTED_LCWRA_2026 * 1.05
    assert _protected_monthly(sim, 2027) == pytest.approx(expected, rel=0, abs=1e-3)


def test_a_one_year_override_is_projected_from(monkeypatch):
    # A reform that sets 2027-28 only: 2028-29 is not legislated and takes the
    # floor from the reformed £500, not the carried £429.80.
    _force_uc_seed(monkeypatch, [0.99])
    sim = Simulation(
        situation=_uc_claimant(30),
        scenario=Scenario(
            parameter_changes={PROTECTED: {"2027": 500}},
            applied_before_data_load=True,
        ),
    )
    assert _protected_monthly(sim, 2027) == pytest.approx(500, rel=0, abs=1e-3)
    expected = uc_reform.protected_lcwra_floor(
        500,
        _standard_allowances(sim, 2027),
        _standard_allowances(sim, 2028),
        _cpi_factor(sim, 2028),
    )
    assert _protected_monthly(sim, 2028) == pytest.approx(expected, rel=0, abs=1e-3)
    assert _protected_monthly(sim, 2028) >= 500 - 1e-3


def test_a_scalar_override_applies_in_every_year(monkeypatch):
    _force_uc_seed(monkeypatch, [0.99])
    sim = Simulation(
        situation=_uc_claimant(30),
        scenario=Scenario(
            parameter_changes={PROTECTED: 500}, applied_before_data_load=True
        ),
    )
    for year in uc_reform.REBALANCING_YEARS:
        assert _protected_monthly(sim, year) == pytest.approx(500, rel=0, abs=1e-3)


def test_a_two_year_override_is_used_then_projected_from(monkeypatch):
    _force_uc_seed(monkeypatch, [0.99])
    sim = Simulation(
        situation=_uc_claimant(30),
        scenario=Scenario(
            parameter_changes={PROTECTED: {"2027": 500, "2028": 520}},
            applied_before_data_load=True,
        ),
    )
    assert _protected_monthly(sim, 2026) == pytest.approx(
        PROTECTED_LCWRA_2026, rel=0, abs=1e-3
    )
    assert _protected_monthly(sim, 2027) == pytest.approx(500, rel=0, abs=1e-3)
    assert _protected_monthly(sim, 2028) == pytest.approx(520, rel=0, abs=1e-3)
    expected = uc_reform.protected_lcwra_floor(
        520,
        _standard_allowances(sim, 2028),
        _standard_allowances(sim, 2029),
        _cpi_factor(sim, 2029),
    )
    assert _protected_monthly(sim, 2029) == pytest.approx(expected, rel=0, abs=1e-3)


money = st.floats(min_value=0, max_value=5_000, allow_nan=False)
allowances = st.fixed_dictionaries(
    {claimant_type: money for claimant_type in uc_reform.STANDARD_ALLOWANCE_TYPES}
)
factors = st.floats(min_value=0.8, max_value=1.3, allow_nan=False)


@settings(max_examples=300, deadline=None)
@given(previous=money, before=allowances, now=allowances, factor=factors)
def test_section_4_floor_properties(previous, before, now, factor):
    floor = uc_reform.protected_lcwra_floor(previous, before, now, factor)
    growth = max(factor, 1.0)
    shortfalls = [
        (previous + before[t]) * growth - (floor + now[t])
        for t in uc_reform.STANDARD_ALLOWANCE_TYPES
    ]
    tolerance = 1e-9 * max(1.0, previous + max(before.values()))
    assert max(shortfalls) <= tolerance
    assert floor >= previous
    assert floor == pytest.approx(previous, rel=0, abs=tolerance) or max(
        shortfalls
    ) == pytest.approx(0, rel=0, abs=tolerance)


@settings(max_examples=200, deadline=None)
@given(previous=money, before=allowances, now=allowances, factor=st.floats(0.5, 1.0))
def test_section_4_floor_treats_a_cpi_fall_as_zero(previous, before, now, factor):
    assert uc_reform.protected_lcwra_floor(
        previous, before, now, factor
    ) == uc_reform.protected_lcwra_floor(previous, before, now, 1.0)


@settings(max_examples=200, deadline=None)
@given(
    previous=money,
    extra=st.floats(0, 1_000),
    before=allowances,
    now=allowances,
    factor=factors,
)
def test_section_4_floor_rises_with_the_previous_amount(
    previous, extra, before, now, factor
):
    assert uc_reform.protected_lcwra_floor(
        previous + extra, before, now, factor
    ) >= uc_reform.protected_lcwra_floor(previous, before, now, factor)


def _new_claimant_rate(sim: Simulation, year: int) -> float:
    return float(
        sim.tax_benefit_system.parameters(
            str(year)
        ).gov.dwp.universal_credit.rebalancing.new_claimant_health_element
    )


def test_new_claimants_use_fixed_health_element():
    situation = _uc_claimant(30)
    situation["benunits"]["benunit"]["uc_receives_new_claimant_health_element"] = {
        year: True for year in YEARS
    }
    sim = Simulation(situation=situation)

    for year in uc_reform.REBALANCING_YEARS:
        health_element = sim.calculate("uc_LCWRA_element", year)[0] / 12
        assert health_element == pytest.approx(_new_claimant_rate(sim, year))


def _many_uc_claimants(count: int) -> dict:
    people = {
        f"person_{i}": {
            "age": {year: 30 for year in YEARS},
            "employment_income": {year: 0 for year in YEARS},
            "uc_limited_capability_for_WRA": {year: True for year in YEARS},
        }
        for i in range(count)
    }
    return {
        "people": people,
        "benunits": {
            f"benunit_{i}": {"members": [f"person_{i}"]} for i in range(count)
        },
        "households": {
            f"household_{i}": {"members": [f"person_{i}"]} for i in range(count)
        },
    }


def test_household_award_does_not_depend_on_its_position():
    # Before the fix, a seeded draw over the benefit units in the simulation
    # gave about 11% of these identical households the new-claimant rate in
    # 2026, depending only on their position.
    sim = Simulation(situation=_many_uc_claimants(40))
    alone = Simulation(situation=_uc_claimant(30))

    for year in uc_reform.REBALANCING_YEARS:
        health_elements = sim.calculate("uc_LCWRA_element", year)
        assert np.all(health_elements == health_elements[0])
        assert health_elements[0] == pytest.approx(
            alone.calculate("uc_LCWRA_element", year)[0]
        )
        assert health_elements[0] / 12 > _new_claimant_rate(sim, year)


def _dataset(new_claimant_status=None):
    from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
    import pandas as pd

    benunit = {"benunit_id": [1, 2]}
    if new_claimant_status is not None:
        benunit["uc_receives_new_claimant_health_element"] = new_claimant_status
    single_year = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [30, 30],
                "uc_limited_capability_for_WRA": [True, True],
            }
        ),
        benunit=pd.DataFrame(benunit),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0, 1.0],
                "region": ["NORTH_EAST", "NORTH_EAST"],
            }
        ),
        fiscal_year=2026,
    )
    return UKMultiYearDataset(datasets=[single_year])


def test_data_without_a_status_keeps_the_seeded_draw(monkeypatch):
    _force_uc_seed(monkeypatch, [0.0, 0.99])
    sim = Simulation(dataset=_dataset())

    health_elements = np.asarray(sim.calculate("uc_LCWRA_element", 2026)) / 12
    assert health_elements[0] == pytest.approx(_new_claimant_rate(sim, 2026))
    assert health_elements[1] == pytest.approx(429.80)
    assert list(sim.calculate("uc_receives_new_claimant_health_element", 2026)) == [
        True,
        False,
    ]


def test_data_that_supplies_the_status_overrides_the_draw(monkeypatch):
    _force_uc_seed(monkeypatch, [0.0, 0.99])
    sim = Simulation(dataset=_dataset(new_claimant_status=[False, True]))

    health_elements = np.asarray(sim.calculate("uc_LCWRA_element", 2026)) / 12
    assert health_elements[0] == pytest.approx(429.80)
    assert health_elements[1] == pytest.approx(_new_claimant_rate(sim, 2026))


def test_standard_allowance_reforms_still_change_standard_allowance(monkeypatch):
    _force_uc_seed(monkeypatch, [0.99])
    baseline = Simulation(situation=_uc_claimant(30))
    reformed = Simulation(
        situation=_uc_claimant(30),
        reform={
            "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": {
                "2025-01-01.2100-12-31": 800
            }
        },
    )

    baseline_standard_allowance = baseline.calculate("uc_standard_allowance", 2026)[0]
    reformed_standard_allowance = reformed.calculate("uc_standard_allowance", 2026)[0]

    assert reformed_standard_allowance / baseline_standard_allowance > 1.5


def test_a_branch_can_state_its_own_status():
    sim = Simulation(situation=_uc_claimant(30))
    parent = sim.calculate("uc_LCWRA_element", 2026)[0]
    branch = sim.get_branch("new_claimant")
    branch.set_input("uc_receives_new_claimant_health_element", 2026, [True])
    branch.delete_arrays("uc_LCWRA_element", 2026)
    uc_reform.universal_credit_july_2025_reform.simulation_modifier(branch)

    assert branch.calculate("uc_LCWRA_element", 2026)[0] / 12 == pytest.approx(
        _new_claimant_rate(sim, 2026)
    )
    assert sim.calculate("uc_LCWRA_element", 2026)[0] == pytest.approx(parent)

    # A branch of that branch inherits its status.
    nested = branch.get_branch("nested")
    nested.delete_arrays("uc_LCWRA_element", 2026)
    uc_reform.universal_credit_july_2025_reform.simulation_modifier(nested)
    assert nested.calculate("uc_LCWRA_element", 2026)[0] / 12 == pytest.approx(
        _new_claimant_rate(sim, 2026)
    )
    assert sim.calculate("uc_LCWRA_element", 2026)[0] == pytest.approx(parent)


# The inactive health-component counterfactual starts from pre-Act 2025 law,
# independently of the new/protected claimant split (issue #2283).
# The independently sourced 2026 CPI-only monthly-penny anchor is £439.35.
def _inactive_lcwra_expected(sim, year):
    parameters = sim.tax_benefit_system.parameters

    def index(y):
        return float(parameters(str(y)).gov.benefit_uprating_cpi)

    return 439.35 * index(year) / index(2026) * 12


@pytest.mark.parametrize("year", [2026, 2027])
def test_inactive_health_element_restores_pre_act_uprated_amount(year):
    sim = Simulation(
        situation=_uc_claimant(30),
        scenario=Scenario(
            parameter_changes={
                "gov.dwp.universal_credit.rebalancing.active": False,
            },
            applied_before_data_load=True,
        ),
    )
    actual = sim.calculate("uc_LCWRA_element", year)[0]
    # Nonzero verifies that this is the explicit-year claimant, not the
    # nondiagnostic scalar-input/default-2025 situation from preflight.
    assert actual > 0
    assert actual == pytest.approx(_inactive_lcwra_expected(sim, year), rel=0, abs=1e-3)


@pytest.mark.parametrize("new_claimant", [False, True])
def test_inactive_health_amount_is_independent_of_claimant_cohort(new_claimant):
    situation = _uc_claimant(30)
    situation["benunits"]["benunit"]["uc_receives_new_claimant_health_element"] = {
        year: new_claimant for year in YEARS
    }
    sim = Simulation(
        situation=situation,
        scenario=Scenario(
            parameter_changes={
                "gov.dwp.universal_credit.rebalancing.active": False,
            },
            applied_before_data_load=True,
        ),
    )
    assert sim.calculate("uc_LCWRA_element", 2026)[0] == pytest.approx(
        _inactive_lcwra_expected(sim, 2026), rel=0, abs=1e-3
    )


def test_mixed_toggle_uses_independent_inactive_years_and_retains_active_path():
    baseline = Simulation(situation=_uc_claimant(30))
    sim = Simulation(
        situation=_uc_claimant(30),
        scenario=Scenario(
            parameter_changes={
                "gov.dwp.universal_credit.rebalancing.active": {
                    "2026": False,
                    "2027": True,
                    "2028": False,
                },
            },
            applied_before_data_load=True,
        ),
    )
    for year in [2026, 2028]:
        assert sim.calculate("uc_LCWRA_element", year)[0] == pytest.approx(
            _inactive_lcwra_expected(sim, year), rel=0, abs=1e-3
        )
    assert sim.calculate("uc_LCWRA_element", 2027)[0] == pytest.approx(
        baseline.calculate("uc_LCWRA_element", 2027)[0], rel=0, abs=1e-3
    )


@pytest.mark.parametrize("route", ["scenario", "legacy_reform"])
def test_inactive_health_element_keeps_explicit_parameter_amount(route):
    changes = {
        "gov.dwp.universal_credit.rebalancing.active": False,
        "gov.dwp.universal_credit.elements.disabled.amount": {"2026": 300},
    }
    kwargs = {
        "scenario": Scenario(parameter_changes=changes, applied_before_data_load=True)
    }
    if route == "legacy_reform":
        kwargs = {
            "reform": {
                "gov.dwp.universal_credit.rebalancing.active": {"2026": False},
                "gov.dwp.universal_credit.elements.disabled.amount": {
                    "2026-01-01": 300
                },
            }
        }
    sim = Simulation(situation=_uc_claimant(30), **kwargs)
    assert sim.calculate("uc_LCWRA_element", 2026)[0] == pytest.approx(300 * 12)


def test_inactive_health_element_keeps_directly_supplied_award():
    situation = _uc_claimant(30)
    situation["benunits"]["benunit"]["uc_LCWRA_element"] = {"2026": 7_200}
    sim = Simulation(
        situation=situation,
        scenario=Scenario(
            parameter_changes={
                "gov.dwp.universal_credit.rebalancing.active": False,
            },
            applied_before_data_load=True,
        ),
    )
    assert sim.calculate("uc_LCWRA_element", 2026)[0] == 7_200


def test_inactive_health_element_reaches_final_uc_without_forced_intermediates():
    sim = Simulation(
        situation=_uc_claimant(30),
        scenario=Scenario(
            parameter_changes={
                "gov.dwp.universal_credit.rebalancing.active": False,
            },
            applied_before_data_load=True,
        ),
    )
    # No earnings, other benefits, housing or children: the standard allowance
    # plus the independent inactive health amount is the whole UC award.
    expected = STANDARD_ALLOWANCE_2026["SINGLE_OLD"] * 12 + _inactive_lcwra_expected(
        sim, 2026
    )
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        expected, rel=0, abs=1e-3
    )


def test_inactive_health_modifier_is_idempotent():
    sim = Simulation(
        situation=_uc_claimant(30),
        scenario=Scenario(
            parameter_changes={
                "gov.dwp.universal_credit.rebalancing.active": False,
            },
            applied_before_data_load=True,
        ),
    )
    expected = _inactive_lcwra_expected(sim, 2026)
    uc_reform.add_universal_credit_reform(sim)
    assert sim.calculate("uc_LCWRA_element", 2026)[0] == pytest.approx(
        expected, rel=0, abs=1e-3
    )


def test_inactive_health_amount_reform_on_a_built_simulation_keeps_precedence():
    sim = Simulation(
        situation=_uc_claimant(30),
        scenario=Scenario(
            parameter_changes={
                "gov.dwp.universal_credit.rebalancing.active": False,
            },
            applied_before_data_load=True,
        ),
    )
    Scenario(
        parameter_changes={
            "gov.dwp.universal_credit.elements.disabled.amount": 300,
        }
    ).apply(sim)
    uc_reform.add_universal_credit_reform(sim)
    assert sim.calculate("uc_LCWRA_element", 2026)[0] == pytest.approx(300 * 12)


@pytest.mark.parametrize("repeat_modifier", [False, True])
def test_inactive_cached_awards_follow_public_late_amount_reform(repeat_modifier):
    sim = Simulation(
        situation=_uc_claimant(30),
        scenario=Scenario(
            parameter_changes={
                "gov.dwp.universal_credit.rebalancing.active": False,
            },
            applied_before_data_load=True,
        ),
    )
    # Prime both caches before using the public parameter-change lifecycle.
    assert sim.calculate("uc_LCWRA_element", 2026)[0] > 3_600
    assert sim.calculate("universal_credit", 2026)[0] > 8_698.80
    Scenario(
        parameter_changes={
            "gov.dwp.universal_credit.elements.disabled.amount": 300,
        }
    ).apply(sim)
    if repeat_modifier:
        uc_reform.add_universal_credit_reform(sim)
    # The 2026 single-25+ standard allowance is £424.90/month (SI 2026/113),
    # plus the explicitly reformed £300/month LCWRA amount, with no reductions.
    assert [
        sim.calculate("uc_LCWRA_element", 2026)[0],
        sim.calculate("universal_credit", 2026)[0],
    ] == pytest.approx([3_600, 8_698.80], rel=0, abs=0.01)


def test_inactive_2026_uses_penny_rounded_september_cpi_anchor():
    # Declared CPI-only counterfactual: DWP 2025 LCWRA £423.27, September
    # 2025 CPI 3.8%; round the monthly £439.35426 to £439.35, then annualise.
    # SSAA 1992 s.150 permits discretion; this is not an enacted LCWRA rate.
    sim = Simulation(
        situation=_uc_claimant(30),
        scenario=Scenario(
            parameter_changes={
                "gov.dwp.universal_credit.rebalancing.active": False,
            },
            applied_before_data_load=True,
        ),
    )
    actual = sim.calculate("uc_LCWRA_element", 2026)[0]
    assert actual > 0
    assert actual == pytest.approx(5_272.20, rel=0, abs=0.01)
    assert actual / 12 == pytest.approx(439.35, rel=0, abs=0.001)
    # Existing legislated SA stays separate: single25+ £424.90/month.
    assert sim.calculate("uc_standard_allowance", 2026)[0] == pytest.approx(
        424.90 * 12, rel=0, abs=0.01
    )
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        10_371.00, rel=0, abs=0.01
    )


@pytest.mark.parametrize("protected_floor", [0, 0.85])
def test_inactive_health_cash_reconciles_with_currentmain_deductions(protected_floor):
    # Natural LCWRA circumstances make this claimant benefit-cap exempt.
    # The 15% deduction rate is an explicit interface input, not imputed
    # debt incidence. A protected floor is a separate modeled reform.
    situation = _uc_claimant(30)
    situation["benunits"]["benunit"]["uc_deduction_rate"] = {2026: 0.15}
    sim = Simulation(
        situation=situation,
        scenario=Scenario(
            parameter_changes={
                "gov.dwp.universal_credit.rebalancing.active": False,
                "gov.dwp.universal_credit.deductions.protected_floor": protected_floor,
            },
            applied_before_data_load=True,
        ),
    )
    # Declared CPI-only monthly-penny counterfactual, not an enacted rate:
    # LCWRA 5272.20 + legislated SA 5098.80 = 10371; debt is 764.82.
    assert sim.calculate("uc_LCWRA_element", 2026)[0] == pytest.approx(
        5_272.20, rel=0, abs=0.01
    )
    assert sim.calculate("uc_standard_allowance", 2026)[0] == pytest.approx(
        5_098.80, rel=0, abs=0.01
    )
    assert sim.calculate("uc_benefit_cap_reduction", 2026)[0] == 0
    assert sim.calculate("uc_benefit_cap_reduction_after_floor", 2026)[0] == 0
    assert sim.calculate("universal_credit_pre_benefit_cap", 2026)[0] == pytest.approx(
        10_371.00, rel=0, abs=0.01
    )
    assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(
        764.82, rel=0, abs=0.01
    )
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        9_606.18, rel=0, abs=0.01
    )
    assert (
        sim.calculate("uc_deductions", 2026)[0]
        + sim.calculate("uc_benefit_cap_reduction_after_floor", 2026)[0]
    ) == pytest.approx(
        sim.calculate("universal_credit_pre_benefit_cap", 2026)[0]
        - sim.calculate("universal_credit", 2026)[0],
        rel=0,
        abs=0.01,
    )
    # Both caches are now primed. The public late amount reform retains
    # precedence while the new deduction components still reconcile.
    Scenario(
        parameter_changes={
            "gov.dwp.universal_credit.elements.disabled.amount": 300,
        }
    ).apply(sim)
    assert sim.calculate("uc_LCWRA_element", 2026)[0] == pytest.approx(
        3_600, rel=0, abs=0.01
    )
    assert sim.calculate("uc_deductions", 2026)[0] == pytest.approx(
        764.82, rel=0, abs=0.01
    )
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        7_933.98, rel=0, abs=0.01
    )
    assert sim.calculate("uc_benefit_cap_reduction", 2026)[0] == 0
    assert sim.calculate("uc_benefit_cap_reduction_after_floor", 2026)[0] == 0


LCWRA_AMOUNT = "gov.dwp.universal_credit.elements.disabled.amount"
NEW_CLAIMANT_AMOUNT = "gov.dwp.universal_credit.rebalancing.new_claimant_health_element"
AFTER_REBALANCING_YEAR = uc_reform.REBALANCING_YEARS[-1] + 1
EXTENDED_YEARS = range(2025, AFTER_REBALANCING_YEAR + 1)

# Hand-worked 2026-27 annual amounts for a single claimant aged 40 (25 or over)
# with no income:
# - Standard allowance (UC Regs 2013 reg. 36 table, as substituted by
#   SI 2026/113 reg. 3(3)(a)): £424.90/month * 12 = £5,098.80/year.
# - Protected LCWRA element (UC Regs 2013 reg. 36 table, relabelled by UC Act
#   2025 s. 2(1)(b) and substituted by SI 2026/113 reg. 3(3)(b)):
#   £429.80/month * 12 = £5,157.60/year;
#   total UC = £5,098.80 + £5,157.60 = £10,256.40/year.
# - New-claimant LCWRA element (inserted into UC Regs 2013 reg. 36 table by
#   UC Act 2025 s. 2(1)(a) from 6 April 2026, frozen for 2026-27 to 2029-30 by
#   s. 3(1)): £217.26/month * 12 = £2,607.12/year;
#   total UC = £5,098.80 + £2,607.12 = £7,705.92/year.
SINGLE_OLD_SA_2026_ANNUAL = 5_098.80
PROTECTED_LCWRA_2026_ANNUAL = 5_157.60
NEW_CLAIMANT_LCWRA_ANNUAL = 2_607.12
PROTECTED_UC_2026_ANNUAL = 10_256.40
NEW_CLAIMANT_UC_2026_ANNUAL = 7_705.92


def _single_40_situation(
    entitled: bool = True, new_claimant: bool = False, years=YEARS
) -> dict:
    situation = {
        "people": {
            "person": {
                "age": {year: 40 + year - 2026 for year in years},
                "employment_income": {year: 0 for year in years},
                "uc_limited_capability_for_WRA": {year: entitled for year in years},
            }
        },
        "benunits": {"benunit": {"members": ["person"]}},
        "households": {"household": {"members": ["person"]}},
    }
    if new_claimant:
        situation["benunits"]["benunit"]["uc_receives_new_claimant_health_element"] = {
            year: True for year in years
        }
    return situation


def _build_with_lcwra_amount(situation: dict, route: str, amount: float) -> Simulation:
    if route == "at_start":
        return Simulation(
            situation=situation,
            reform={LCWRA_AMOUNT: {"2026-01-01.2100-12-31": amount}},
        )
    if route == "applied_parameter_changes":
        sim = Simulation(situation=situation)
        sim.calculate("universal_credit", 2026)
        Scenario(parameter_changes={LCWRA_AMOUNT: amount}).apply(sim)
        return sim
    if route == "year_key":
        return Simulation(
            situation=situation,
            reform={LCWRA_AMOUNT: {"2026": amount}},
        )
    raise ValueError(route)


@pytest.mark.parametrize("route", ["at_start", "applied_parameter_changes", "year_key"])
@pytest.mark.parametrize("new_claimant", [False, True])
@pytest.mark.parametrize("amount", [0, 0.01, 1])
def test_zero_lcwra_amount_keeps_rebalancing_health_element(
    route, new_claimant, amount
):
    with pytest.warns(uc_reform.UCHealthElementOverrideWarning):
        sim = _build_with_lcwra_amount(
            _single_40_situation(entitled=True, new_claimant=new_claimant),
            route,
            amount,
        )

    expected_lcwra = (
        NEW_CLAIMANT_LCWRA_ANNUAL if new_claimant else PROTECTED_LCWRA_2026_ANNUAL
    )
    expected_uc = (
        NEW_CLAIMANT_UC_2026_ANNUAL if new_claimant else PROTECTED_UC_2026_ANNUAL
    )
    assert sim.calculate("uc_LCWRA_element", 2026)[0] == pytest.approx(
        expected_lcwra, rel=0, abs=0.01
    )
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        expected_uc, rel=0, abs=0.01
    )


@pytest.mark.parametrize("new_claimant", [False, True])
def test_unentitled_claimant_gets_nothing_with_zero_lcwra_amount(new_claimant):
    with pytest.warns(uc_reform.UCHealthElementOverrideWarning):
        sim = Simulation(
            situation=_single_40_situation(entitled=False, new_claimant=new_claimant),
            reform={LCWRA_AMOUNT: {"2026-01-01.2100-12-31": 0}},
        )

    assert sim.calculate("uc_LCWRA_element", 2026)[0] == 0
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        SINGLE_OLD_SA_2026_ANNUAL, rel=0, abs=0.01
    )


@pytest.mark.parametrize("new_claimant", [False, True])
def test_formula_replacement_reform_decides_who_gets_element_with_zero_amount(
    new_claimant,
):
    from policyengine_core.reforms import Reform
    from policyengine_uk.model_api import BenUnit, YEAR, Variable

    class custom_lcwra_element(Variable):
        value_type = float
        entity = BenUnit
        definition_period = YEAR
        label = "uc_LCWRA_element (custom age>=50 condition)"

        def formula(benunit, period, parameters):
            return benunit.any(benunit.members("age", period) >= 50) * 1_000.0

    custom_lcwra_element.__name__ = "uc_LCWRA_element"

    class ReplaceLCWRAFormula(Reform):
        def apply(self):
            self.update_variable(custom_lcwra_element)

    situation = {
        "people": {
            "older_without_lcwra": {
                "age": {2026: 55},
                "employment_income": {2026: 0},
                "uc_limited_capability_for_WRA": {2026: False},
            },
            "younger_with_lcwra": {
                "age": {2026: 40},
                "employment_income": {2026: 0},
                "uc_limited_capability_for_WRA": {2026: True},
            },
        },
        "benunits": {
            "older_unit": {
                "members": ["older_without_lcwra"],
                "uc_receives_new_claimant_health_element": {2026: new_claimant},
            },
            "younger_unit": {
                "members": ["younger_with_lcwra"],
                "uc_receives_new_claimant_health_element": {2026: new_claimant},
            },
        },
        "households": {
            "older_household": {"members": ["older_without_lcwra"]},
            "younger_household": {"members": ["younger_with_lcwra"]},
        },
    }

    # Wrapped by rebalancing: the replacement formula decides who has an
    # element, and rebalancing pays its statutory 2026-27 rate even with £0.
    before_load = Scenario.from_reform(
        (ReplaceLCWRAFormula, {LCWRA_AMOUNT: {"2026-01-01.2100-12-31": 0}})
    )
    before_load.applied_before_data_load = True
    with pytest.warns(uc_reform.UCHealthElementOverrideWarning):
        wrapped = Simulation(situation=situation, scenario=before_load)

    expected_lcwra = (
        NEW_CLAIMANT_LCWRA_ANNUAL if new_claimant else PROTECTED_LCWRA_2026_ANNUAL
    )
    expected_uc = (
        NEW_CLAIMANT_UC_2026_ANNUAL if new_claimant else PROTECTED_UC_2026_ANNUAL
    )
    assert list(wrapped.calculate("uc_LCWRA_element", 2026)) == pytest.approx(
        [expected_lcwra, 0.0], rel=0, abs=0.01
    )
    assert list(wrapped.calculate("universal_credit", 2026)) == pytest.approx(
        [expected_uc, SINGLE_OLD_SA_2026_ANNUAL], rel=0, abs=0.01
    )

    # Applied after rebalancing: the replacement formula directly governs.
    with pytest.warns(uc_reform.UCHealthElementOverrideWarning):
        direct = Simulation(
            situation=situation,
            reform=(
                ReplaceLCWRAFormula,
                {LCWRA_AMOUNT: {"2026-01-01.2100-12-31": 0}},
            ),
        )
    assert list(direct.calculate("uc_LCWRA_element", 2026)) == pytest.approx(
        [1_000.0, 0.0], rel=0, abs=0.01
    )


@pytest.mark.parametrize("new_claimant", [False, True])
def test_zero_rebalancing_amounts_abolish_health_element(new_claimant):
    sim = Simulation(
        situation=_single_40_situation(entitled=True, new_claimant=new_claimant),
        scenario=Scenario(
            parameter_changes={
                PROTECTED: 0,
                NEW_CLAIMANT_AMOUNT: 0,
            }
        ),
    )

    assert sim.calculate("uc_LCWRA_element", 2026)[0] == 0
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        SINGLE_OLD_SA_2026_ANNUAL, rel=0, abs=0.01
    )


@pytest.mark.parametrize("new_claimant", [False, True])
def test_zero_compared_with_one_penny_in_2029_and_first_year_after_rebalancing(
    new_claimant,
):
    situation = _single_40_situation(
        entitled=True, new_claimant=new_claimant, years=EXTENDED_YEARS
    )
    with pytest.warns(uc_reform.UCHealthElementOverrideWarning):
        zero_sim = Simulation(
            situation=situation,
            reform={LCWRA_AMOUNT: {"2026-01-01.2100-12-31": 0}},
        )
    with pytest.warns(uc_reform.UCHealthElementOverrideWarning):
        penny_sim = Simulation(
            situation=situation,
            reform={LCWRA_AMOUNT: {"2026-01-01.2100-12-31": 0.01}},
        )

    for year in (2029, 2030):
        assert zero_sim.calculate("uc_LCWRA_element", year)[0] == pytest.approx(
            penny_sim.calculate("uc_LCWRA_element", year)[0], rel=0, abs=0.01
        )
        assert zero_sim.calculate("universal_credit", year)[0] == pytest.approx(
            penny_sim.calculate("universal_credit", year)[0], rel=0, abs=0.01
        )
    if new_claimant:
        # UC Act 2025 ss. 2(1)(a) and 3(1): frozen at £217.26/month through 2029-30
        # (£217.26 * 12 = £2,607.12/year).
        assert zero_sim.calculate("uc_LCWRA_element", 2029)[0] == pytest.approx(
            NEW_CLAIMANT_LCWRA_ANNUAL, rel=0, abs=0.01
        )
    else:
        # UC Act 2025 s. 4(2) protects the sum of the standard allowance and
        # the element. The model also projects at least £429.80 per month
        # for the protected element itself.
        assert (
            zero_sim.calculate("uc_LCWRA_element", 2029)[0]
            >= PROTECTED_LCWRA_2026_ANNUAL
        )

    # UC Act 2025 s. 2 keeps both reg. 36 rows after the data projection.
    # Uprate the s. 3 frozen rate or s. 4 floor from 2029-30 to 2033-34.
    monthly = 217.26 if new_claimant else 460.8043321372
    expected = 12 * monthly * 1.9183695205 / 1.768807584
    for sim in (zero_sim, penny_sim):
        assert sim.calculate("uc_LCWRA_element", AFTER_REBALANCING_YEAR)[
            0
        ] == pytest.approx(expected, rel=0, abs=0.01)
    assert (
        penny_sim.calculate("universal_credit", AFTER_REBALANCING_YEAR)[0]
        - zero_sim.calculate("universal_credit", AFTER_REBALANCING_YEAR)[0]
    ) == pytest.approx(0, rel=0, abs=0.01)


@pytest.mark.parametrize("new_claimant", [False, True])
def test_two_benefit_units_one_entitled_and_one_not_with_zero_amount(new_claimant):
    situation = {
        "people": {
            "entitled_person": {
                "age": {2026: 40},
                "employment_income": {2026: 0},
                "uc_limited_capability_for_WRA": {2026: True},
            },
            "unentitled_person": {
                "age": {2026: 40},
                "employment_income": {2026: 0},
                "uc_limited_capability_for_WRA": {2026: False},
            },
        },
        "benunits": {
            "entitled_unit": {
                "members": ["entitled_person"],
                "uc_receives_new_claimant_health_element": {2026: new_claimant},
            },
            "unentitled_unit": {
                "members": ["unentitled_person"],
                "uc_receives_new_claimant_health_element": {2026: new_claimant},
            },
        },
        "households": {
            "entitled_household": {"members": ["entitled_person"]},
            "unentitled_household": {"members": ["unentitled_person"]},
        },
    }
    with pytest.warns(uc_reform.UCHealthElementOverrideWarning):
        sim = Simulation(
            situation=situation,
            reform={LCWRA_AMOUNT: {"2026-01-01.2100-12-31": 0}},
        )

    expected_lcwra = (
        NEW_CLAIMANT_LCWRA_ANNUAL if new_claimant else PROTECTED_LCWRA_2026_ANNUAL
    )
    expected_uc = (
        NEW_CLAIMANT_UC_2026_ANNUAL if new_claimant else PROTECTED_UC_2026_ANNUAL
    )
    assert list(sim.calculate("uc_LCWRA_element", 2026)) == pytest.approx(
        [expected_lcwra, 0.0], rel=0, abs=0.01
    )
    assert list(sim.calculate("universal_credit", 2026)) == pytest.approx(
        [expected_uc, SINGLE_OLD_SA_2026_ANNUAL], rel=0, abs=0.01
    )


def _rewrap_after_label_change(sim):
    from policyengine_core.reforms import Reform
    from policyengine_uk.model_api import Variable

    class uc_LCWRA_element(Variable):
        label = "Health element"

    class Relabel(Reform):
        def apply(self):
            self.update_variable(uc_LCWRA_element)

    Scenario.from_reform(Relabel).apply(sim)
    uc_reform.add_universal_credit_reform(sim)


@pytest.mark.parametrize("amount", [0, 0.01, 1])
def test_repeated_wrappers_keep_protected_award(amount):
    situation = _uc_claimant(24)  # 25 in 2026
    situation["benunits"]["benunit"]["uc_receives_new_claimant_health_element"] = {
        2026: False
    }
    with pytest.warns(uc_reform.UCHealthElementOverrideWarning):
        sim = _build_with_lcwra_amount(situation, "year_key", amount)
    expected = pytest.approx(PROTECTED_UC_2026_ANNUAL, rel=0, abs=0.001)
    assert sim.calculate("universal_credit", 2026)[0] == expected
    uc_reform.add_universal_credit_reform(sim)
    for _ in range(2):
        _rewrap_after_label_change(sim)
        assert sim.calculate("universal_credit", 2026)[0] == expected
        assert sim.calculate("is_uc_benefit_cap_exempt_specified_benefit", 2026)[0]


@pytest.mark.parametrize("direct", [True, False])
@pytest.mark.parametrize("reverse", [True, False])
def test_repeated_wrappers_respect_entries_and_replacement_formulas(direct, reverse):
    from policyengine_core.reforms import Reform
    from policyengine_uk.model_api import Variable

    amounts = [-100, -0.01, 0, 0.01]
    if reverse:
        amounts.reverse()
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, amount in enumerate(amounts):
        name = f"person{i}"
        # Give the model the opposite eligibility to the entry or reform.
        situation["people"][name] = {
            "age": {2026: 25},
            "employment_income": {2026: 0},
            "uc_limited_capability_for_WRA": {2026: amount <= 0},
        }
        unit = {"members": [name]}
        if direct:
            unit["uc_LCWRA_element"] = {2026: amount}
        situation["benunits"][f"unit{i}"] = unit
        situation["households"][f"home{i}"] = {"members": [name]}

    class uc_LCWRA_element(Variable):
        def formula(benunit, period, parameters):
            return np.array(amounts)

    class Replace(Reform):
        def apply(self):
            self.update_variable(uc_LCWRA_element)

    with pytest.warns(uc_reform.UCHealthElementOverrideWarning):
        sim = _build_with_lcwra_amount(situation, "year_key", 0)
    if not direct:
        Scenario.from_reform(Replace).apply(sim)
        uc_reform.add_universal_credit_reform(sim)
    for _ in range(2):
        _rewrap_after_label_change(sim)
    included = np.array(amounts) > 0
    expected = included * PROTECTED_LCWRA_2026_ANNUAL
    assert sim.calculate("uc_LCWRA_element", 2026) == pytest.approx(
        expected, rel=0, abs=0.001
    )
    assert sim.calculate("universal_credit", 2026) == pytest.approx(
        SINGLE_OLD_SA_2026_ANNUAL + expected, rel=0, abs=0.001
    )
    np.testing.assert_array_equal(
        sim.calculate("is_uc_benefit_cap_exempt_specified_benefit", 2026), included
    )


def test_carer_taper_only_recognises_the_model_formula_after_rewrapping():
    from policyengine_core.periods import period
    from policyengine_core.reforms import Reform
    from policyengine_uk.model_api import Variable
    from policyengine_uk.utils.carers_allowance_taper import calculated_by_model
    from policyengine_uk.variables.gov.dwp.carers_allowance_pre_couple_limit import (
        carers_allowance_pre_couple_limit as model,
    )

    class carers_allowance_pre_couple_limit(Variable):
        def formula(person, period, parameters):
            return model.formula(person, period, parameters)

    class Replace(Reform):
        def apply(self):
            self.update_variable(carers_allowance_pre_couple_limit)

    sim = Simulation(situation=_uc_claimant(24))
    _rewrap_after_label_change(sim)
    assert calculated_by_model(sim.populations["person"], period(2030), model)
    Scenario.from_reform(Replace).apply(sim)
    _rewrap_after_label_change(sim)
    assert not calculated_by_model(sim.populations["person"], period(2030), model)


def test_missing_or_cyclic_wrapper_origin_is_not_the_model(monkeypatch):
    from types import SimpleNamespace
    from policyengine_core.periods import period
    from policyengine_uk.utils.formula_origin import calculated_by

    def outer():
        pass

    def inner():
        pass

    year = period(2026)
    variable = SimpleNamespace(get_formula=lambda p: outer)
    system = SimpleNamespace(get_variable=lambda name: variable)
    population = SimpleNamespace(simulation=SimpleNamespace(tax_benefit_system=system))
    model = SimpleNamespace(formula=outer)
    origins = uc_reform._REBALANCING_FORMULA_ORIGINS
    monkeypatch.setitem(origins, outer, SimpleNamespace(get_formula=lambda p: inner))
    for target in (None, outer):
        monkeypatch.setitem(
            origins, inner, SimpleNamespace(get_formula=lambda p: target)
        )
        assert not calculated_by(population, "uc_LCWRA_element", year, model)
