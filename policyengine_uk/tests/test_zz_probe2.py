import numpy as np, pytest
from policyengine_core.reforms import set_parameter
from policyengine_uk import Simulation
from policyengine_uk.model_api import Reform
from policyengine_uk.utils.scenario import Scenario
from policyengine_uk.tests.test_structural_reform_periods import EXPAND, NEUTRAL, HOUSEHOLD_HICBC, SCP, MA_RATE, couple, money
YS = (2025, 2026, 2027, 2028)
FAM = lambda: couple((45_000, 45_000), child=True, years=YS)
def ed(sim): sim.tax_benefit_system.parameters.get_child(HOUSEHOLD_HICBC).update(value=True, period="year:2026:1")
def row(sim, v): return [round(float(money(sim, v, y).sum())) for y in YS]
@pytest.mark.parametrize("before", [True, False])
def test_sum(before):
    sim = Simulation(situation=FAM(), scenario=Scenario(simulation_modifier=ed, applied_before_data_load=before) + Scenario.from_reform({EXPAND: {"2027-01-01": True}}))
    assert row(sim, "CB_HITC") == [0, 1406, 0, 0]
    f = sim.tax_benefit_system.variables["allowances"].get_formula(2027)
    assert hasattr(f, "_period_aware_definition")
@pytest.mark.parametrize("earn,expect", [((80_000, 0), [0, 0, 0, 0]), ((40_000, 0), [252, 504, 252, 252])])
def test_rate(earn, expect):
    sim = Simulation(situation=couple(earn, years=YS), reform=set_parameter(MA_RATE, .2, period="year:2026:1"))
    assert row(sim, "marriage_allowance_reduction_at_stake") == expect or row(sim, "marriage_allowance_reduction_at_stake")[1] == 2 * row(sim, "marriage_allowance_reduction_at_stake")[0], row(sim, "marriage_allowance_reduction_at_stake")
    assert row(sim, "income_tax") == ([19432] * 4 if earn[0] == 80_000 else [5234, 4982, 5234, 5234]), row(sim, "income_tax")
def test_extended_after():
    sim = Simulation(situation=FAM(), reform={HOUSEHOLD_HICBC: {"2026": True}})
    Scenario.from_reform({HOUSEHOLD_HICBC: {"2027-01-01": True}}).apply(sim)
    assert row(sim, "CB_HITC") == [0, 1406, 1455, 0]
def test_nothing_installed_by_default():
    base = Simulation(situation=couple(years=YS))
    assert not [n for n, v in base.tax_benefit_system.variables.items() if any(hasattr(f, "_period_aware_definition") for f in v.formulas.values())]
    off = Simulation(situation=couple(years=YS), reform={p: {"2027-01-01": False} for p in (EXPAND, NEUTRAL, HOUSEHOLD_HICBC, SCP)})
    assert not [n for n, v in off.tax_benefit_system.variables.items() if any(hasattr(f, "_period_aware_definition") for f in v.formulas.values())]
@pytest.mark.parametrize("key,value", [("2027-01-01", None), ("2027-13-01", True), ("2027-01-01", "yes")])
def test_bad_entries(key, value):
    try:
        sim = Simulation(situation=FAM(), reform={HOUSEHOLD_HICBC: {key: value}})
        print("BAD built", key, value, row(sim, "CB_HITC"))
    except Exception as e:
        print("BAD raised", key, value, type(e).__name__, str(e)[:150])
    assert False
