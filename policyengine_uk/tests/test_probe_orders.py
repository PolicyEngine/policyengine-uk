import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_switch_call_orders import *
from policyengine_uk.reforms.cps.marriage_tax_reforms import expanded_ma_reform_rate_only


def test_probe():
    out = {}
    def go(name, f):
        try:
            out[name] = float(f())
        except Exception as e:
            out[name] = f"{type(e).__name__}: {str(e)[:120]}"
    def late_scottish():
        s = Simulation(situation=scottish_family())
        s.apply_reform(({BONUS: {"2027": True}}, HalfThePayment))
        return s.calculate("scottish_child_payment", 2027).sum()
    def marriage(late, off=False):
        def f():
            s = Simulation(situation=family(70_000, 0, None), reform=None if off else expanded_ma_reform_rate_only)
            s.apply_reform(late)
            return s.calculate("income_tax", 2026).sum()
        return f
    def direct():
        s = Simulation(situation=family())
        first = s.calculate("CB_HITC", 2026).sum()
        s.tax_benefit_system.parameters.get_child(CHARGE).update(period="year:2026:1", value=True)
        s.drop_computed_arrays()
        return s.calculate("CB_HITC", 2026).sum()
    go("3 late tuple", late_scottish)
    go("4 class then setting", marriage({EXPANDED: {"2026": True}}))
    go("4 parameter only", marriage({EXPANDED: {"2026": True}}, off=True))
    go("5 direct", direct)
    pytest.fail(f"PROBE {out}")
