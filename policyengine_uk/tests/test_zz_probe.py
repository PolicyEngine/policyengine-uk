import numpy as np, pytest
from policyengine_core.reforms import set_parameter
from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Reform, Variable
from policyengine_uk.utils.scenario import Scenario
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.allowances import allowances as law
C = "gov.contrib.cps.marriage_tax_reforms."
EX, NE, RATE = C + "expanded_ma.remove_income_condition", C + "marriage_neutral_it.neutralise_income_tax", C + "expanded_ma.ma_rate"
HH = "gov.contrib.conservatives.cb_hitc_household"; SCP = "gov.contrib.scotland.scottish_child_payment.in_effect"
YS = range(2024, 2030)
A = lambda v: {y: v for y in YS}
def fam(a, b, age=10, region="LONDON", uc=None):
    s = {"people": {"a": {"age": A(40), "employment_income": A(a), "marital_status": A("MARRIED"), "would_claim_marriage_allowance": A(True)}, "b": {"age": A(39), "employment_income": A(b), "marital_status": A("MARRIED"), "would_claim_marriage_allowance": A(True)}, "c": {"age": A(age), "would_claim_scp": A(True)}},
         "benunits": {"u": {"members": ["a", "b", "c"], "is_married": A(True), "would_claim_child_benefit": A(True), "child_benefit_opts_out": A(False)}}, "households": {"h": {"members": ["a", "b", "c"], "region": A(region)}}}
    if uc is not None: s["benunits"]["u"]["universal_credit"] = A(uc)
    return s
def row(sim, v): return [round(float(sim.calculate(v, y).sum()), 2) for y in YS]
class extra(Reform):
    def apply(self):
        class extra_allowance(Variable):
            label = "Extra"; value_type = float; entity = Person; definition_period = YEAR
            def formula(person, period): return np.full(person.count, 1000.0)
        class allowances(Variable):
            adds = [*law.adds, "extra_allowance"]
        self.add_variable(extra_allowance); self.update_variable(allowances)
class extra_tax(Reform):
    def apply(self):
        class extra_charge(Variable):
            label = "Extra"; value_type = float; entity = Person; definition_period = YEAR
            def formula(person, period): return np.full(person.count, 100.0)
        class income_tax_charges(Variable):
            adds = ["CB_HITC", "extra_charge"]
        self.add_variable(extra_charge); self.update_variable(income_tax_charges)
SW = {"d2027": {EX: {"2027": True}}, "d2025": {EX: {"2025": True}}, "s2027": set_parameter(EX, True, period="year:2027:1")}
def test_sums():
    print()
    print("SUM law", row(Simulation(situation=fam(80_000, 0)), "allowances"), row(Simulation(situation=fam(80_000, 0)), "income_tax"))
    for cname, c, v in (("extra", extra, "allowances"), ("tax", extra_tax, "income_tax_charges")):
        s = Simulation(situation=fam(80_000, 0), reform=c)
        print("SUM alone", cname, row(s, v), row(s, "income_tax"))
        for k, sw in SW.items():
            for order in ("switch-first", "class-first"):
                s = Simulation(situation=fam(80_000, 0), reform=(sw, c) if order[0] == "s" else (c, sw))
                print("SUM", cname, k, order, row(s, v), row(s, "income_tax"))
        class sub(Reform):
            def apply(self):
                c.apply(self)
                class allowances(Variable):
                    subtracts = ["extra_allowance"]
                self.update_variable(allowances)
        if c is extra:
            for k, sw in SW.items():
                s = Simulation(situation=fam(80_000, 0), reform=(sw, sub)); print("SUM subtracts", k, row(s, v))
        m = Simulation(situation=fam(40_000, 0), reform=(SW["d2027"], c)); print("SUM ma", cname, row(m, "marriage_allowance"), row(m, "income_tax"))
        m = Simulation(situation=fam(40_000, 0), reform=c); print("SUM ma-alone", cname, row(m, "marriage_allowance"), row(m, "income_tax"))
        s = Simulation(situation=fam(80_000, 0), reform=SW["d2027"]); s.apply_reform(c)
        print("SUM built", cname, row(s, v), row(s, "income_tax"))
    assert False
