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
            value_type = float; entity = Person; definition_period = YEAR
            def formula(person, period): return np.full(person.count, 1000.0)
        class allowances(Variable):
            adds = [*law.adds, "extra_allowance"]
        self.add_variable(extra_allowance); self.update_variable(allowances)
class extra_tax(Reform):
    def apply(self):
        class extra_charge(Variable):
            value_type = float; entity = Person; definition_period = YEAR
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
        s = Simulation(situation=fam(80_000, 0), reform=SW["d2027"]); s.apply_reform(c)
        print("SUM built", cname, row(s, v), row(s, "income_tax"))
    assert False
def test_reviewer():
    print()
    for y in ("2027", "2027-01-01"):
        for how in ("reform", "scenario"):
            def sim(sit, path):
                r = {path: {y: True}}
                return Simulation(situation=sit, reform=r) if how == "reform" else Simulation(situation=sit, scenario=Scenario.from_reform(r))
            print("REV", y, how, "charge", row(sim(fam(45_000, 45_000), HH), "CB_HITC"))
            print("REV", y, how, "expand", row(sim(fam(80_000, 0), EX), "income_tax"))
            n = sim(fam(80_000, 0), NE); print("REV", y, how, "neutral", [[round(float(x)) for x in n.calculate("net_income", t)] for t in YS])
            print("REV", y, how, "baby", row(sim(fam(0, 0, 0, "SCOTLAND", 5000), SCP), "scottish_child_payment"))
    for y in ("2024", "2026", "2029"):
        print("REV2", y, row(Simulation(situation=fam(0, 0, 0, "SCOTLAND", 5000), reform={SCP: {y: True}}), "scottish_child_payment"))
    for reg in ("WALES", "NORTHERN_IRELAND", "LONDON"):
        print("REG", reg, row(Simulation(situation=fam(0, 0, 0, reg, 5000), reform={SCP: {"2027-01-01": True}}), "scottish_child_payment"), row(Simulation(situation=fam(45_000, 45_000, 10, reg), reform={HH: {"2027-01-01": True}}), "CB_HITC"))
    print("REV3", row(Simulation(situation=fam(40_000, 0), reform={RATE: {"2025": .2}}), "marriage_allowance_reduction_at_stake"))
    for a, b in ((60_000, 0), (60_200, 0), (30_000, 30_000), (30_100, 30_100), (0, 0), (90_000, -5_000), (40_000, 40_000), (39_999, 40_000)):
        s = Simulation(situation=fam(a, b), reform={HH: {"2027-01-01": True}}); l = Simulation(situation=fam(a, b))
        print("EDGE", a, b, [round(float(x), 2) for x in s.calculate("CB_HITC", 2027)], row(s, "CB_HITC"), "law", row(l, "CB_HITC"))
    assert False
