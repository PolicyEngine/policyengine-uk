import copy, itertools
import numpy as np, pytest
from policyengine_core.reforms import set_parameter
from policyengine_uk import Simulation
from policyengine_uk.model_api import *
import random
from policyengine_uk.utils.scenario import Scenario
from policyengine_uk.tests.test_structural_reform_periods import (
    EXPAND, NEUTRAL, HOUSEHOLD_HICBC, SCP, MA_RATE, couple, scp_family, side_by_side,
    money, relabelled_payment, one_family_for_each_reform, annual,
)
UNDER = "gov.contrib.scotland.scottish_child_payment.under_one"
SW = (EXPAND, NEUTRAL, HOUSEHOLD_HICBC, SCP)
YS = (2025, 2026, 2027, 2028)

def show(name, **k):
    print("PROBE", name, k)

def report(name, **k):
    raise ValueError(f"PROBE {name} " + " ".join(f"{a}={b}" for a, b in k.items()))

def r2(x): return [round(float(v), 2) for v in x]

def cls(changes):
    class c(Reform):
        def apply(self):
            def edit(p):
                for path, (v, y, n) in changes.items():
                    p.get_child(path).update(value=v, period=f"year:{y}:{n}")
                return p
            self.modify_parameters(edit)
    return c

class both(Reform):
    def apply(self):
        class scottish_child_payment(Variable):
            label = "Relabelled"
            defined_for = "is_scp_eligible"
        self.update_variable(scottish_child_payment)
        def edit(p):
            p.get_child(SCP).update(value=True, period="year:2027:1"); return p
        self.modify_parameters(edit)

class adds_more(Reform):
    def apply(self):
        class allowances(Variable):
            label = "Relabelled allowances"
        self.update_variable(allowances)

class later_formula(Reform):
    def apply(self):
        class scottish_child_payment(Variable):
            label = "Later"
            defined_for = "is_scp_eligible"
            def formula_2028(person, period):
                return np.ones(person.count)
        self.update_variable(scottish_child_payment)

def test_relabel_more():
    out = {}
    sim = Simulation(situation=scp_family(2027), reform=both)
    out["both"] = r2(money(sim, "scottish_child_payment", 2027))
    for how, sw in (("jan", {EXPAND: {"2027-01-01": True}}), ("set", set_parameter(EXPAND, True, period="year:2027:1"))):
        for first in (True, False):
            sim = Simulation(situation=couple(years=YS), reform=(sw, adds_more) if first else (adds_more, sw))
            out[f"ma_{how}_{first}"] = r2(money(sim, "income_tax", 2027)) + r2(money(sim, "allowances", 2027))
    for how, sw in (("jan", {SCP: {"2027-01-01": True, "2028-01-01": True}}), ("set", set_parameter(SCP, True, period="year:2027:2"))):
        for first in (True, False):
            for y in (2027, 2028):
                sim = Simulation(situation=scp_family(y), reform=(sw, later_formula) if first else (later_formula, sw))
                out[f"later_{how}_{first}_{y}"] = r2(money(sim, "scottish_child_payment", y))
    report("relabel_more", **out)

# 3 drawn mixes: every route equals the bare-year dictionary
VARS = ("income_tax", "net_income", "adjusted_net_income", "allowances", "CB_HITC", "scottish_child_payment", "marriage_allowance", "marriage_allowance_tax_reduction", "household_net_income", "pension_contributions", "income_tax_charges")
def give(kind, path, v, y, n):
    if kind == "jan": return {path: {f"{y+i}-01-01": v for i in range(n)}}
    if kind == "month": return {path: {f"{y+i}-01": v for i in range(n)}}
    if kind == "core": return Reform.from_dict({path: {f"year:{y}:{n}": v}})
    if kind == "set": return set_parameter(path, v, period=f"year:{y}:{n}")
    if kind == "class": return cls({path: (v, y, n)})
    return {path: {str(y+i): v for i in range(n)}}

@pytest.mark.parametrize("seed", range(14))
def test_mixes(seed):
    rnd = random.Random(seed)
    picks = [(p, True) for p in SW if rnd.random() < .7] + ([(MA_RATE, .2)] if rnd.random() < .5 else [])
    rnd.shuffle(picks)
    spans = [(rnd.choice(YS), rnd.choice((1, 2))) for _ in picks]
    kinds = [rnd.choice(("jan", "month", "core", "set", "class", "bare")) for _ in picks]
    ref = Simulation(situation=one_family_for_each_reform(), reform=tuple(give("bare", p, v, *s) for (p, v), s in zip(picks, spans)) or None)
    sim = Simulation(situation=one_family_for_each_reform(), reform=tuple(give(k, p, v, *s) for k, (p, v), s in zip(kinds, picks, spans)) or None)
    law = Simulation(situation=one_family_for_each_reform())
    order = list(YS); rnd.shuffle(order)
    bad = []; moved = 0
    for y in order:
        for v in VARS:
            a, b, c, d = (money(s, v, y) for s in (ref, sim, law, sim.baseline))
            if not np.array_equal(a, b): bad.append((y, v, r2(a), r2(b)))
            if not np.array_equal(c, d): bad.append(("base", y, v))
            moved += int(not np.array_equal(a, c))
    assert not bad, bad
    if picks: assert moved, (picks, spans)

# 4 things beside the switch
def test_beside():
    out = {}
    def stores(sim):
        sim.set_input("CB_HITC", 2027, np.array([7., 0, 0]))
        sim.tax_benefit_system.parameters.get_child(HOUSEHOLD_HICBC).update(value=True, period="year:2026:2")
    sim = Simulation(situation=couple((45_000, 45_000), child=True, years=YS), scenario=Scenario(simulation_modifier=stores))
    out["stored"] = [r2(money(sim, "CB_HITC", y)) for y in (2026, 2027, 2028)]
    c = sim.clone(); b = sim.get_branch("x"); sim.reset_calculations()
    out["clone"] = [r2(money(s, "CB_HITC", 2026)) + r2(money(s, "CB_HITC", 2027)) for s in (c, b, sim)]
    # a branch made in the modifier, a reform on it, parameter_changes in it
    def pc(sim): sim.apply_parameter_changes({HOUSEHOLD_HICBC: {"2026": True}})
    sim = Simulation(situation=couple((45_000, 45_000), child=True, years=YS), scenario=Scenario(simulation_modifier=pc))
    out["apply_parameter_changes"] = [r2(money(sim, "CB_HITC", y)) for y in (2025, 2026, 2027)]
    def ap(sim): sim.apply_reform({HOUSEHOLD_HICBC: {"2026-01-01": True}})
    sim = Simulation(situation=couple((45_000, 45_000), child=True, years=YS), scenario=Scenario(simulation_modifier=ap))
    out["apply_reform"] = [r2(money(sim, "CB_HITC", y)) for y in (2025, 2026, 2027)]
    def ed(sim): sim.tax_benefit_system.parameters.get_child(HOUSEHOLD_HICBC).update(value=True, period="year:2026:1")
    for before in (True, False):
        sim = Simulation(situation=couple((45_000, 45_000), child=True, years=YS), scenario=Scenario(simulation_modifier=ed, applied_before_data_load=before) + Scenario.from_reform({EXPAND: {"2027-01-01": True}}))
        out[f"sum_{before}"] = [r2(money(sim, "CB_HITC", y)) for y in (2025, 2026, 2027)]
    sim = Simulation(situation=couple(years=YS), reform=(set_parameter(MA_RATE, .2, period="year:2026:1"),))
    out["rate_set"] = [r2(money(sim, "marriage_allowance_tax_reduction", y)) for y in YS]
    sim = Simulation(situation=couple((40_000, 0), years=YS), reform=(set_parameter(MA_RATE, .2, period="year:2026:1"),))
    out["rate_set40"] = [r2(money(sim, "marriage_allowance_reduction_at_stake", y)) for y in YS]
    # built on, extended after
    sim = Simulation(situation=couple((45_000, 45_000), child=True, years=YS), reform={HOUSEHOLD_HICBC: {"2026": True}})
    sim.apply_reform({HOUSEHOLD_HICBC: {"2027-01-01": True}})
    out["extended"] = [r2(money(sim, "CB_HITC", y)) for y in YS]
    base = Simulation(situation=couple(years=YS))
    out["routed_by_default"] = [n for n, v in base.tax_benefit_system.variables.items() if any(hasattr(f, "_period_aware_definition") for f in v.formulas.values())]
    report("beside", **out)

