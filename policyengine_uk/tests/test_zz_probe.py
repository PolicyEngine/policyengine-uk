from policyengine_uk import Simulation
from policyengine_uk.model_api import Reform
from policyengine_uk.utils.scenario import Scenario
HH = "gov.contrib.conservatives.cb_hitc_household"; SCP = "gov.contrib.scotland.scottish_child_payment.in_effect"
YS = range(2024, 2029)
def fam(a, b):
    return {"people": {"a": {"age": {y: 40 for y in YS}, "employment_income": {y: a for y in YS}}, "b": {"age": {y: 39 for y in YS}, "employment_income": {y: b for y in YS}}, "c": {"age": {y: 10 for y in YS}}}, "benunits": {"u": {"members": ["a", "b", "c"], "is_married": {y: True for y in YS}, "would_claim_child_benefit": {y: True for y in YS}, "child_benefit_opts_out": {y: False for y in YS}}}, "households": {"h": {"members": ["a", "b", "c"]}}}
class gone(Reform):
    def apply(self): self.neutralize_variable("CB_HITC")
def row(sim, v): return [round(float(sim.calculate(v, y).sum()), 2) for y in YS]
def test_main():
    out = {}
    s = Scenario.from_reform(gone); s.applied_before_data_load = True
    out["gone+2026"] = row(Simulation(situation=fam(70_000, 0), scenario=s + Scenario.from_reform({HH: {"2026": True}})), "CB_HITC")
    for k in ("2025", "2026", "2026-01-01"):
        out[k] = row(Simulation(situation=fam(45_000, 45_000), reform={HH: {k: True}}), "CB_HITC")
    for k in ("2024", "2026", "2027", "2031"):
        b = fam(0, 0); b["people"]["c"]["age"] = {y: 0 for y in YS}; b["people"]["c"]["would_claim_scp"] = {y: True for y in YS}
        b["benunits"]["u"]["universal_credit"] = {y: 5000 for y in YS}; b["households"]["h"]["region"] = {y: "SCOTLAND" for y in YS}
        out["scp" + k] = row(Simulation(situation=b, reform={SCP: {k: True}}), "scottish_child_payment")
    for k, v in out.items(): print("MAIN", k, v)
    assert False
