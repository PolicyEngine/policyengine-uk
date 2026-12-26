import pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation
from policyengine_uk.simulation import CountryTaxBenefitSystem
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
OFF = "gov.contrib.policyengine.disable_simulated_benefits"; AB = "gov.contrib.abolish_domestic_rates"
class no_uc(Reform):
    def apply(self): self.neutralize_variable("universal_credit")
def run(fams, bill=1200, region="NORTHERN_IRELAND", bu=None, reform=None, y=2025, hh=None):
    known = set(CountryTaxBenefitSystem().variables)
    P, B = {}, {}
    for i, ppl in enumerate(fams):
        for j, d in enumerate(ppl): P[f"p{i}{j}"] = {k: {y: v} for k, v in d.items() if k in known}
        B[f"b{i}"] = {"members": [f"p{i}{j}" for j in range(len(ppl))], **{k: {y: v} for k, v in (bu or {}).items() if k in known}}
    h = dict(region=region, domestic_rates=bill, tenure_type="OWNED_OUTRIGHT", tv_licence=0, winter_fuel_allowance=0, **(hh or {}))
    s = Simulation(situation=dict(people=P, benunits=B, households={"h": {"members": list(P), **{k: {y: v} for k, v in h.items() if k in known}}}), reform=reform)
    net = s.calculate("household_net_income", y)[0]; pay = s.calculate("domestic_rates_payable" if "domestic_rates_payable" in known else "domestic_rates", y)[0]
    return f"bill {pay:9.2f} net {net:10.2f} hbai {s.calculate('hbai_household_net_income', y)[0]:10.2f} tax {s.calculate('household_tax', y)[0]:9.2f} uc {s.calculate('universal_credit', y)[0]:9.2f}"
def test_t():
    lp = [dict(age=35), dict(age=6)]; reb = dict(housing_benefit_reported=360, housing_benefit_report_is_rate_rebate_only=True)
    U = lambda x: [dict(age=35, universal_credit_reported=x), dict(age=6)]
    C = {
     "lp calc": dict(fams=[lp]), "lp OFF none": dict(fams=[lp], reform={OFF: True}), "lp UC=0": dict(fams=[lp], bu=dict(universal_credit=0)),
     "lp OFF 5000": dict(fams=[U(5000)], reform={OFF: True}), "lp UC=0.01": dict(fams=[lp], bu=dict(universal_credit=.01)),
     "80+78 reb OFF": dict(fams=[[dict(age=80, state_pension_reported=9000, **reb), dict(age=78)]], reform={OFF: True}),
     "80+78 reb": dict(fams=[[dict(age=80, state_pension_reported=9000, **reb), dict(age=78)]]),
     "50 earn reb OFF": dict(fams=[[dict(age=50, employment_income=9000, **reb)]], reform={OFF: True}),
     "lp 5000 reb OFF": dict(fams=[[dict(age=35, universal_credit_reported=5000, **reb), dict(age=6)]], reform={OFF: True}),
     "75 alone reb OFF": dict(fams=[[dict(age=75, state_pension_reported=9000, **reb)]], reform={OFF: True}),
     "75 alone reb": dict(fams=[[dict(age=75, state_pension_reported=9000, **reb)]]),
     "75 CTB700 OFF AB": dict(fams=[[dict(age=75, council_tax_benefit_reported=700)]], reform={OFF: True, AB: True}),
     "75 CTB700 AB": dict(fams=[[dict(age=75, council_tax_benefit_reported=700)]], reform={AB: True}), "75 CTB700": dict(fams=[[dict(age=75, council_tax_benefit_reported=700)]]),
     "900/-40": dict(fams=[[dict(age=40, council_tax_benefit_reported=900)], [dict(age=45, council_tax_benefit_reported=-40)]], bu=dict(would_claim_uc=False)),
     "900/-40 AB": dict(fams=[[dict(age=40, council_tax_benefit_reported=900)], [dict(age=45, council_tax_benefit_reported=-40)]], bu=dict(would_claim_uc=False), reform={AB: True}),
     "London -80": dict(fams=[[dict(age=40)]], region="LONDON", bill=-80), "London -80 AB": dict(fams=[[dict(age=40)]], region="LONDON", bill=-80, reform={AB: True}),
     "lp no UC reform": dict(fams=[lp], reform=no_uc), "OFF 5000 savings 20000": dict(fams=[U(5000)], hh=dict(savings=20000), reform={OFF: True}),
     "OFF 5000 age 70+60": dict(fams=[[dict(age=70, universal_credit_reported=5000), dict(age=60)]], reform={OFF: True}),
     "lp10 14000": dict(fams=[[dict(age=35, employment_income=14000), dict(age=10)]]), "lp10 14000 reb": dict(fams=[[dict(age=35, employment_income=14000, **reb), dict(age=10)]]),
     "75 earn 30000": dict(fams=[[dict(age=75, employment_income=30000)]]), "75 earn 30000 AB": dict(fams=[[dict(age=75, employment_income=30000)]], reform={AB: True}),
     "69": dict(fams=[[dict(age=69)]]), "70": dict(fams=[[dict(age=70)]]), "neg NI": dict(fams=[[dict(age=40)]], bill=-80),
    }
    pytest.fail("\n".join(f"T {k:24s} {run(**v)}" for k, v in C.items()), pytrace=False)
