import numpy as np
import pytest
from policyengine_core.periods import period

from policyengine_uk import Scenario, Simulation
from policyengine_uk.scenarios.uc_reform import (
    LCWRA_AMOUNT,
    REBALANCING_YEARS,
    UCHealthElementOverrideWarning,
)
from policyengine_uk.utils.aggregate_impact.guard import (
    _restore,
    _set_guard_value,
    snapshot_inputs,
)
from policyengine_uk.utils.supplied_inputs import supplied_input


def _claimant(disabled, *, new_claimant=None, supplied_award=None, year=2027):
    benunit = {"members": ["person"]}
    if new_claimant is not None:
        benunit["uc_receives_new_claimant_health_element"] = {year: new_claimant}
    if supplied_award is not None:
        benunit["uc_LCWRA_element"] = {year: supplied_award}
    return {
        "people": {
            "person": {
                "age": {2025: 40},
                "is_disabled_for_benefits": {2025: disabled},
            }
        },
        "benunits": {"benunit": benunit},
        "households": {"household": {"members": ["person"]}},
    }


def _uc_awards(simulation):
    return [
        [float(simulation.calculate(variable, year)[0]) for year in REBALANCING_YEARS]
        for variable in ("uc_LCWRA_element", "universal_credit")
    ]


@pytest.fixture(scope="module")
def _eligible_awards():
    return _uc_awards(Simulation(situation=_claimant(True)))


@pytest.mark.parametrize("route", ["simulation", "reset", "branch", "holder"])
def test_rebalanced_awards_follow_a_later_eligibility_input(route, _eligible_awards):
    original = Simulation(situation=_claimant(False))
    simulation = original.get_branch("edited") if route == "branch" else original
    before = _uc_awards(simulation)
    assert before[0] == [0] * len(REBALANCING_YEARS)
    assert all(amount > 0 for amount in _eligible_awards[0])

    name = "is_disabled_for_benefits"
    if route == "holder":
        simulation.get_holder(name).set_input(2025, np.array([True]))
    else:
        simulation.set_input(name, 2025, np.array([True]))
    if route == "reset":
        simulation.reset_calculations()

    assert _uc_awards(simulation) == _eligible_awards
    if route == "branch":
        assert _uc_awards(original) == before


@pytest.mark.parametrize("supplied_award", [None, 8_000])
def test_rebalanced_award_follows_a_later_claimant_status(supplied_award):
    simulation = Simulation(situation=_claimant(True, supplied_award=supplied_award))
    before = simulation.calculate("uc_LCWRA_element", 2027)[0]
    simulation.set_input("uc_receives_new_claimant_health_element", 2027, [True])
    fresh = Simulation(
        situation=_claimant(True, new_claimant=True, supplied_award=supplied_award)
    )
    expected = fresh.calculate("uc_LCWRA_element", 2027)[0]
    assert before > expected > 0
    assert simulation.calculate("uc_LCWRA_element", 2027)[0] == expected

    simulation.set_input("uc_receives_new_claimant_health_element", 2027, [False])
    assert simulation.calculate("uc_LCWRA_element", 2027)[0] == before


def test_a_later_award_overrides_the_rebalanced_award():
    simulation = Simulation(situation=_claimant(True, supplied_award=8_000))
    before = simulation.calculate("uc_LCWRA_element", 2027)[0]
    simulation.set_input("uc_LCWRA_element", 2027, [8_000])
    simulation.set_input("uc_receives_new_claimant_health_element", 2027, [True])

    assert before != 8_000
    assert simulation.calculate("uc_LCWRA_element", 2027)[0] == 8_000


def test_a_modifier_award_takes_precedence_over_a_repriced_build_award():
    def override(simulation):
        simulation.set_input("uc_LCWRA_element", 2027, [9_000])

    simulation = Simulation(
        situation=_claimant(True, supplied_award=8_000),
        scenario=Scenario(simulation_modifier=override),
    )
    assert simulation.calculate("uc_LCWRA_element", 2027)[0] == 9_000
    simulation.set_input("uc_receives_new_claimant_health_element", 2027, [True])

    assert simulation.calculate("uc_LCWRA_element", 2027)[0] == 9_000


def _assert_2026_awards(simulation, lcwra, universal_credit):
    actual = tuple(
        float(simulation.calculate(name, 2026)[0])
        for name in ("uc_LCWRA_element", "universal_credit")
    )
    assert actual == pytest.approx((lcwra, universal_credit), rel=0, abs=0.005)


def test_a_superseded_legacy_amount_cannot_erase_a_refreshed_native_award():
    simulation = Simulation(situation=_claimant(True))
    _assert_2026_awards(simulation, 5_157.60, 10_256.40)

    with pytest.warns(UCHealthElementOverrideWarning, match="superseded in 2026"):
        Scenario.from_reform({LCWRA_AMOUNT: {"2026-01-01.2026-12-31": 0}}).apply(
            simulation
        )
    _assert_2026_awards(simulation, 5_157.60, 10_256.40)
    assert simulation.calculate("uc_disability_elements", 2026)[0] == pytest.approx(
        5_157.60, rel=0, abs=0.005
    )
    assert simulation.calculate("is_uc_benefit_cap_exempt_specified_benefit", 2026)[0]

    simulation.set_input("uc_limited_capability_for_WRA", 2026, [True])

    _assert_2026_awards(simulation, 5_157.60, 10_256.40)
    assert simulation.calculate("uc_disability_elements", 2026)[0] == pytest.approx(
        5_157.60, rel=0, abs=0.005
    )
    assert simulation.calculate("is_uc_benefit_cap_exempt_specified_benefit", 2026)[0]


@pytest.mark.parametrize(
    "refresh_before_snapshot", [False, True], ids=["stored", "refreshed"]
)
def test_a_guard_restored_native_award_follows_later_eligibility(
    refresh_before_snapshot,
):
    simulation = Simulation(situation=_claimant(False))
    if refresh_before_snapshot:
        simulation.set_input("is_disabled_for_benefits", 2025, [True])
        _assert_2026_awards(simulation, 5_157.60, 10_256.40)

    name = "uc_LCWRA_element"
    snapshot = snapshot_inputs(simulation, [name])
    _set_guard_value(simulation, name, 2026, [8_888])
    _restore(simulation, name, snapshot)
    simulation.set_input("is_disabled_for_benefits", 2025, [True])

    _assert_2026_awards(simulation, 5_157.60, 10_256.40)
    assert supplied_input(simulation.benunit, name, period(2026)) is None


def test_a_guard_restored_supplied_award_follows_later_status():
    simulation = Simulation(situation=_claimant(True, supplied_award=8_000, year=2026))
    name = "uc_LCWRA_element"
    snapshot = snapshot_inputs(simulation, [name])
    _set_guard_value(simulation, name, 2026, [8_888])
    _restore(simulation, name, snapshot)
    simulation.set_input("uc_receives_new_claimant_health_element", 2026, [True])

    _assert_2026_awards(simulation, 2_607.12, 7_705.92)
    assert supplied_input(simulation.benunit, name, period(2026))[0] == pytest.approx(
        2_607.12, rel=0, abs=0.005
    )


def test_an_after_data_modifier_refreshes_native_eligibility():
    simulation = Simulation(
        situation=_claimant(False),
        scenario=Scenario(
            simulation_modifier=lambda sim: sim.set_input(
                "is_disabled_for_benefits", 2025, [True]
            )
        ),
    )

    assert simulation.calculate("uc_limited_capability_for_WRA", 2026)[0]
    _assert_2026_awards(simulation, 5_157.60, 10_256.40)


def test_a_later_status_edit_changes_the_computed_2026_rate():
    simulation = Simulation(situation=_claimant(True))
    _assert_2026_awards(simulation, 5_157.60, 10_256.40)

    simulation.set_input("uc_receives_new_claimant_health_element", 2026, [True])

    _assert_2026_awards(simulation, 2_607.12, 7_705.92)


def test_a_holder_input_reaches_a_balance_already_grown():
    def situation(balances):
        return {"people": {"person": {"cash_isa_balance": balances}}}

    name = "cash_isa_balance"
    simulation = Simulation(situation=situation({2025: 3_000}))
    before = simulation.calculate(name, 2035)[0]
    holder = simulation.get_holder(name)
    with pytest.raises(ValueError, match="NaN"):
        holder.set_input(2030, np.array([np.nan]))
    assert not simulation._external_input_change_pending
    assert simulation.calculate(name, 2035)[0] == before
    holder.set_input(2030, np.array([10_000.0]))

    fresh = Simulation(situation=situation({2025: 3_000, 2030: 10_000}))
    expected = fresh.calculate(name, 2035)[0]
    assert expected > before
    assert simulation.calculate(name, 2035)[0] == expected
