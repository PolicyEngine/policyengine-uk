"""Check how the model projects Universal Credit standard allowances.

The Universal Credit Act 2025 sets minimum allowances from 2026–27 through
2029–30. The model keeps the statutory 2026–27 rates and DWP's proposed
2027–28 rates in the baseline. A reform to the 2027–28 uplift projects
from the statutory 2026–27 amounts. Later projections apply September CPI
and the change in uplift. After 2029–30 CPI alone drives growth.
"""

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

CLAIMANT_TYPES = ["SINGLE_YOUNG", "SINGLE_OLD", "COUPLE_YOUNG", "COUPLE_OLD"]
# Universal Credit Act 2025 s. 1(4).
ACT_UPLIFT = {2026: 0.023, 2027: 0.031, 2028: 0.040, 2029: 0.048}
YEARS = range(2026, 2033)
UPLIFT = "gov.dwp.universal_credit.rebalancing.standard_allowance_uplift"
ACTIVE = "gov.dwp.universal_credit.rebalancing.active"
PROPERTY_SETTINGS = settings(
    max_examples=10,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)


def _amounts(scenario=None, reform=None):
    """Monthly standard allowance by claimant type and year, and the benefit
    CPI index, read through processed parameters."""
    sim = Simulation(
        situation={
            "people": {"p": {"age": {2026: 30}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
        },
        scenario=scenario,
        reform=reform,
    )
    parameters = sim.tax_benefit_system.parameters
    amounts = {
        year: {
            t: float(
                parameters(
                    f"{year}-06-01"
                ).gov.dwp.universal_credit.standard_allowance.amount[t]
            )
            for t in CLAIMANT_TYPES
        }
        for year in [2025, *YEARS]
    }
    cpi = {
        year: float(parameters(f"{year}-06-01").gov.benefit_uprating_cpi)
        for year in [2025, *YEARS]
    }
    return sim, amounts, cpi


def _uplift(year, schedule=ACT_UPLIFT):
    return schedule[min(year, 2029)] if year >= 2026 else 0.0


def test_single_claimant_aged_30_follows_the_act_uplift_schedule():
    """Use the published 2027–28 rate and apply the uplift to projections."""
    sim, amounts, cpi = _amounts()
    annual = {
        year: float(sim.calculate("uc_standard_allowance", year)[0])
        for year in range(2025, 2031)
    }
    assert annual[2025] == pytest.approx(400.14 * 12)
    assert annual[2026] == pytest.approx(424.90 * 12)
    assert annual[2027] == pytest.approx(443.21 * 12)
    for year in range(2028, 2031):
        cpi_growth = cpi[year] / cpi[year - 1]
        uplift_change = (1 + _uplift(year)) / (1 + _uplift(year - 1))
        # Simulated values are float32, so compare to the penny.
        assert annual[year] == pytest.approx(
            annual[year - 1] * cpi_growth * uplift_change, abs=0.01
        )


@pytest.mark.parametrize("active,annual", [(False, 5_158.60), (True, 5_318.52)])
def test_2027_standard_allowance_responds_to_rebalancing(active, annual):
    sim, _, _ = _amounts(Scenario(parameter_changes={ACTIVE: active}))

    assert sim.calculate("uc_standard_allowance", 2027)[0] == pytest.approx(
        annual, rel=0, abs=0.01
    )


def test_standard_allowances_meet_statutory_minimum():
    # SI 2025/295 Schedule 13 supplies the 2025–26 amounts. Section 1 of the
    # Universal Credit Act 2025 carries forward each year's CPI-only amount.
    _, amounts, cpi = _amounts()
    statutory_2025 = dict(zip(CLAIMANT_TYPES, (316.98, 400.14, 497.55, 628.10)))
    cpi_growth = {2026: 1.038, 2027: 1.035}
    for claimant_type, step_2 in statutory_2025.items():
        for year, uplift in ACT_UPLIFT.items():
            growth = cpi_growth.get(year, cpi[year] / cpi[year - 1])
            step_2 *= max(1.0, growth)
            assert amounts[year][claimant_type] >= step_2 * (1 + uplift)


def test_projection_uses_proposed_2027_rate_as_anchor():
    """Apply the Act's growth to the rates DWP published for 2027–28."""
    _, amounts, cpi = _amounts()
    for t in CLAIMANT_TYPES:
        # Start from the published 2027–28 amount before its uplift.
        step_2 = amounts[2027][t] / (1 + ACT_UPLIFT[2027])
        for year in range(2028, 2030):
            step_2 *= max(1.0, cpi[year] / cpi[year - 1])  # Steps 1 and 2
            projected = step_2 * (1 + ACT_UPLIFT[year])
            assert amounts[year][t] == pytest.approx(projected, rel=1e-9)
        # After 2029-30 the Act no longer applies: CPI uprating alone.
        for year in range(2030, 2033):
            assert amounts[year][t] == pytest.approx(
                amounts[year - 1][t] * cpi[year] / cpi[year - 1], rel=1e-9
            )


@pytest.mark.parametrize(
    "reformed_uplift,expected_2029",
    [(None, 443.21 / 1.031 * 1.048), (0.10, 443.21 / 1.031 * 1.10)],
)
def test_uplift_survives_dated_reform_rebuild_and_reprocessing(
    reformed_uplift, expected_2029
):
    """Dated reform rebuilding and reset/reprocess retain the allowance
    generator and an uplift reform applied through the reform= route."""
    changes = {
        "gov.benefit_uprating_cpi": {"2026-04-06.2100-12-31": 300.0},
    }
    if reformed_uplift is not None:
        changes[UPLIFT] = {"2029-04-06.2030-04-05": reformed_uplift}
    sim, amounts, _ = _amounts(reform=changes)
    # With flat CPI, apply the 2029 uplift to the 2027 amount before its uplift.
    assert amounts[2029]["SINGLE_OLD"] == pytest.approx(expected_2029, rel=1e-9)

    # An unrelated dated reform forces a further rebuild of the same tree.
    sim.apply_parameter_changes(
        {"gov.hmrc.income_tax.rates.uk[0].rate": {"2027-04-06.2100-12-31": 0.21}}
    )
    system = sim.tax_benefit_system

    def assert_uplift():
        allowance = system.parameters(
            "2029-06-01"
        ).gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD
        assert allowance == pytest.approx(expected_2029, rel=1e-9)

    assert_uplift()
    # Reprocessing more than once also guards against applying the uplift
    # twice while replaying the dated assignments.
    for _ in range(2):
        system.reset_parameters()
        system.process_parameters()
        assert_uplift()


uplift_schedule = st.fixed_dictionaries(
    {year: st.floats(0, 0.15) for year in range(2026, 2030)}
)


@PROPERTY_SETTINGS
@given(uplift_schedule)
def test_growth_is_cpi_times_the_change_in_uplift(schedule):
    scenario = Scenario(
        parameter_changes={UPLIFT: {str(y): u for y, u in schedule.items()}}
    )
    _, amounts, cpi = _amounts(scenario)
    _, baseline, _ = _amounts()
    for t in CLAIMANT_TYPES:
        # The 2026–27 statutory amount anchors the calculation after a
        # reform to the 2027–28 uplift.
        assert amounts[2026][t] == pytest.approx(baseline[2026][t], rel=1e-9)
        if schedule[2027] == ACT_UPLIFT[2027]:
            assert amounts[2027][t] == pytest.approx(baseline[2027][t], rel=1e-9)
            first_projected = 2028
        else:
            first_projected = 2027
        for year in range(first_projected, 2030):
            previous_uplift = ACT_UPLIFT[2026] if year == 2027 else schedule[year - 1]
            assert amounts[year][t] == pytest.approx(
                amounts[year - 1][t]
                * max(1.0, cpi[year] / cpi[year - 1])
                * (1 + schedule[year])
                / (1 + previous_uplift),
                rel=1e-9,
            )
        # Keyed to fiscal years, the reform ends with 2029-30, when the
        # statutory 4.8% applies again.
        assert amounts[2030][t] == pytest.approx(
            amounts[2029][t]
            * cpi[2030]
            / cpi[2029]
            * (1 + ACT_UPLIFT[2029])
            / (1 + schedule[2029]),
            rel=1e-9,
        )
        if first_projected == 2028:
            assert amounts[2030][t] == pytest.approx(baseline[2030][t], rel=1e-9)


@PROPERTY_SETTINGS
@given(st.integers(2026, 2030))
def test_switching_rebalancing_off_removes_the_uplift_from_that_year(first_off):
    scenario = Scenario(parameter_changes={ACTIVE: {str(first_off): False}})
    _, amounts, cpi = _amounts(scenario)
    _, baseline, _ = _amounts()
    for t in CLAIMANT_TYPES:
        for year in YEARS:
            in_force = 0.0 if year == first_off and year > 2026 else _uplift(year)
            if first_off == 2027 and year >= 2027:
                previous_uplift = 0.0 if year == 2028 else _uplift(year - 1)
                growth = cpi[year] / cpi[year - 1]
                expected = (
                    amounts[year - 1][t]
                    * (max(1.0, growth) if year <= 2029 else growth)
                    * (1 + in_force)
                    / (1 + previous_uplift)
                )
            else:
                expected = baseline[year][t] * (1 + in_force) / (1 + _uplift(year))
            assert amounts[year][t] == pytest.approx(expected, rel=1e-9)


def test_rebalancing_off_throughout_follows_cpi_after_the_statutory_rates():
    scenario = Scenario(parameter_changes={ACTIVE: False})
    _, amounts, cpi = _amounts(scenario)
    _, baseline, _ = _amounts()
    for t in CLAIMANT_TYPES:
        assert amounts[2026][t] == pytest.approx(baseline[2026][t], rel=1e-9)
        assert amounts[2027][t] == pytest.approx(
            amounts[2026][t] / (1 + ACT_UPLIFT[2026]) * cpi[2027] / cpi[2026],
            rel=1e-9,
        )
        for year in range(2028, 2033):
            assert amounts[year][t] == pytest.approx(
                amounts[year - 1][t] * cpi[year] / cpi[year - 1], rel=1e-9
            )


def test_amount_reforms_override_the_uplift():
    """A reform to the amount itself, as the fiscal-event replay's CPI-only
    counterfactual sets, is used as given."""
    reformed = Simulation(
        situation={
            "people": {"p": {"age": {2028: 30}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
        },
        reform={
            "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": {
                "2028": 430.0
            }
        },
    )
    assert reformed.calculate("uc_standard_allowance", 2028)[0] == pytest.approx(
        430.0 * 12
    )


def test_scalar_activation_matches_baseline():
    """Switching rebalancing on for all years (a scalar change from 2000)
    leaves the uplift nil before it starts and matches the baseline."""
    _, amounts, _ = _amounts(Scenario(parameter_changes={ACTIVE: True}))
    _, baseline, _ = _amounts()
    for year in YEARS:
        for t in CLAIMANT_TYPES:
            assert amounts[year][t] == pytest.approx(baseline[year][t], rel=1e-9)


@pytest.mark.parametrize(
    "other_change",
    [{ACTIVE: False}, {UPLIFT: {"2026": 0.10, "2027": 0.10}}],
)
def test_amount_set_by_a_reform_is_used_as_given(other_change):
    """An amount a reform sets is used as given, whatever the uplift."""
    scenario = Scenario(
        parameter_changes={
            "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": {
                "2026": 500.0
            },
            **other_change,
        }
    )
    _, amounts, _ = _amounts(scenario)
    assert amounts[2026]["SINGLE_OLD"] == pytest.approx(500.0, rel=1e-9)


def test_reform_to_the_benefit_index_is_followed():
    """With the benefit uprating index held flat, the allowance moves only
    with the change in uplift."""
    scenario = Scenario(parameter_changes={"gov.benefit_uprating_cpi": 300.0})
    _, amounts, cpi = _amounts(scenario)
    assert all(cpi[year] == pytest.approx(300.0) for year in YEARS)
    for t in CLAIMANT_TYPES:
        for year in range(2028, 2033):
            assert amounts[year][t] == pytest.approx(
                amounts[year - 1][t] * (1 + _uplift(year)) / (1 + _uplift(year - 1)),
                rel=1e-9,
            )


def test_amount_equal_to_the_legislated_one_set_by_a_reform_is_used_as_given():
    """A reform that sets the legislated amount itself is still a reform: it
    is used as given when rebalancing is off."""
    scenario = Scenario(
        parameter_changes={
            "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": {
                "year:2026-04-01": 424.9
            },
            ACTIVE: False,
        }
    )
    _, amounts, _ = _amounts(scenario)
    assert amounts[2026]["SINGLE_OLD"] == pytest.approx(424.9, rel=1e-9)


def test_explicit_proposed_amount_takes_precedence_over_an_uplift_reform():
    scenario = Scenario(
        parameter_changes={
            ACTIVE: False,
            "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": {
                "year:2027-04-01": 443.21
            },
        }
    )
    _, amounts, _ = _amounts(scenario)
    assert amounts[2027]["SINGLE_OLD"] == pytest.approx(443.21, rel=0, abs=1e-9)


def test_fiscal_year_reform_to_the_benefit_index_reaches_that_year():
    """A benefit index reform reaches the first projected year."""
    scenario = Scenario(parameter_changes={"gov.benefit_uprating_cpi": {"2028": 300.0}})
    _, amounts, cpi = _amounts(scenario)
    assert cpi[2028] == pytest.approx(300.0)
    for t in CLAIMANT_TYPES:
        assert amounts[2028][t] == pytest.approx(
            amounts[2027][t]
            * cpi[2028]
            / cpi[2027]
            * (1 + _uplift(2028))
            / (1 + _uplift(2027)),
            rel=1e-9,
        )


def test_amounts_after_a_bounded_reform_follow_the_uplift_in_force():
    """A reform to one year's amount before the legislated year leaves the
    legislated amounts and the later uprating as they would be without it
    (with rebalancing off, the CPI-only path)."""
    _, inactive, _ = _amounts(Scenario(parameter_changes={ACTIVE: False}))
    scenario = Scenario(
        parameter_changes={
            ACTIVE: False,
            "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": {
                "2025": 500.0
            },
        }
    )
    _, amounts, _ = _amounts(scenario)
    assert amounts[2025]["SINGLE_OLD"] == pytest.approx(500.0, rel=1e-9)
    for year in range(2026, 2030):
        assert amounts[year]["SINGLE_OLD"] == pytest.approx(
            inactive[year]["SINGLE_OLD"], rel=1e-9
        )
