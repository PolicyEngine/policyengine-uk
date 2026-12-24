import copy
import numpy as np, pytest
from policyengine_core.reforms import Reform, set_parameter
from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

DSB = "gov.contrib.policyengine.disable_simulated_benefits"
NHS = "gov.dhsc.spending"
FOUR = {
    "gov.contrib.conservatives.cb_hitc_household": "CB_HITC",
    "gov.contrib.cps.marriage_tax_reforms.expanded_ma.remove_income_condition": "allowances",
    "gov.contrib.cps.marriage_tax_reforms.marriage_neutral_it.neutralise_income_tax": "net_income",
    "gov.contrib.scotland.scottish_child_payment.in_effect": "scottish_child_payment",
}

def cls(path, value, **d):
    class r(Reform):
        def apply(self):
            self.parameters.get_child(path).update(value=value, **d)
    return r

def ways(path, v, y):
    n = y + 1
    return {
        "dict bare year": {path: {str(y): v}},
        "dict 1 January": {path: {f"{y}-01-01": v}},
        "dict month": {path: {f"{y}-01": v}},
        "dict 6 April day": {path: {f"{y}-04-06": v}},
        "dict fiscal interval": {path: {f"{y}-04-06.{n}-04-05": v}},
        "dict calendar interval": {path: {f"{y}-01-01.{y}-12-31": v}},
        "dict year:N:2": {path: {f"year:{y}:2": v}},
        "dict scalar": {path: v},
        "from_dict 1 January": Reform.from_dict({path: {f"{y}-01-01": v}}),
        "from_dict year": Reform.from_dict({path: {f"year:{y}:1": v}}),
        "set_parameter period": set_parameter(path, v, period=f"year:{y}:1"),
        "set_parameter start": set_parameter(path, v, start=f"{y}-01-01"),
        "class": cls(path, v, period=f"year:{y}:1"),
        "parameter_changes year": Scenario(parameter_changes={path: {str(y): v}}),
        "parameter_changes 1 January": Scenario(parameter_changes={path: {f"{y}-01-01": v}}),
        "parameter_changes scalar": Scenario(parameter_changes={path: v}),
        "BUILT apply_reform dict": ("built", {path: {f"{y}-01-01": v}}),
        "BUILT Scenario.apply": ("apply", {path: {str(y): v}}),
    }

SIT = {"people": {"a": {"age": {2025: 40}, "nhs_spending": {2025: 1000, 2026: 1000, 2027: 1000, 2028: 1000}, "esa_income_reported": {2025: 3000}}},
       "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}}

def build(r):
    s = copy.deepcopy(SIT)
    if isinstance(r, tuple) and r[0] in ("built", "apply"):
        sim = Simulation(situation=s)
        (sim.apply_reform if r[0] == "built" else lambda d: Scenario.from_reform(d).apply(sim))(r[1])
        return sim
    return Simulation(situation=s, scenario=r) if isinstance(r, Scenario) else Simulation(situation=s, reform=r)

NAMES = list(ways("x", 1, 2025))

@pytest.mark.parametrize("name", NAMES)
def test_probe(name):
    out = []
    for path, var in FOUR.items():
        sim = build(ways(path, True, 2027)[name])
        f = sim.tax_benefit_system.variables[var].get_formula(2027)
        on = [y for y in range(2025, 2030) if sim.tax_benefit_system.parameters.get_child(path)(f"{y}-01-01")]
        out.append(f"{var}={'I' if hasattr(f, '_period_aware_definition') else '-'}{on}")
    sim = build(ways(DSB, True, 2025)[name])
    out.append(f"DSB={len(sim.get_holder('esa_income').get_known_periods())}")
    base = Simulation(situation=copy.deepcopy(SIT))
    try:
        now = base.tax_benefit_system.parameters.get_child(NHS)("2027-01-01")
        sim = build(ways(NHS, now + 10, 2027)[name])
        out.append(f"NHS={[float(sim.calculate('nhs_spending', y).sum()) for y in (2025, 2027, 2028)]} from {float(base.calculate('nhs_spending', 2027).sum())}")
    except Exception as e:
        out.append(f"NHS error {type(e).__name__} {str(e)[:80]}")
    raise ValueError("PROBE " + name + " | " + " | ".join(out))
