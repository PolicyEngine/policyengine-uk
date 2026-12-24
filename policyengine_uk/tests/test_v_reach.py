import pytest
from policyengine_uk import Simulation
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
I="gov.hmrc.income_tax.rates."
V=["earned_income_tax","property_income_tax","savings_income_tax","dividend_income_tax","income_tax","esa_exempt_work_earnings"]
P={"mix":dict(employment_income=25000,property_income=16000,savings_interest_income=3000,dividend_income=9000),"body":dict(employment_income=21000,savings_interest_income=2000),"trade":dict(self_employment_income=21000)}
RF={"law":{},"uk0 22":{"uk[0].rate":.22},"uk1 42":{"uk[1].rate":.42},"uklim 20k":{"uk[1].threshold":20000},"scot1 21":{"scotland.rates[1].rate":.21},"scotlim 20k":{"scotland.rates[3].threshold":20000},"sav 22":{"savings.basic":.22}}
def sim(inc,y,cs=("SCOTLAND","ENGLAND")):
    return Simulation(situation={"people":{f"p{i}":{"age":{y:40},**{k:{y:v} for k,v in inc.items()}} for i,_ in enumerate(cs)},"benunits":{f"b{i}":{"members":[f"p{i}"]} for i,_ in enumerate(cs)},"households":{f"h{i}":{"members":[f"p{i}"],"country":{y:c}} for i,c in enumerate(cs)}})
def ref(s,y,r):
    for k,v in r.items(): s.tax_benefit_system.parameters.get_child(I+k).update(period=str(y),value=v)
    s.tax_benefit_system.reset_parameter_caches(); s.reset_calculations()
def test_table():
    out=[]
    for y in (2015,2016):
        for n,inc in P.items():
            for r,ch in RF.items():
                s=sim(inc,y); ref(s,y,ch)
                out.append(f"T {y} {n} {r}: "+" ".join(f"{v[:8]}={s.calculate(v,y)[0]:.2f}/{s.calculate(v,y)[1]:.2f}" for v in V))
    s=sim(P["trade"],2025); a=s.calculate(V[5],2025).copy(); ref(s,2025,{"scotland.rates[0].rate":None}); out.append(f"T starter {a} {s.calculate(V[5],2025)}")
    for cs in (("ENGLAND",),("ENGLAND","SCOTLAND")):
        s=sim(P["trade"],2016,cs); ref(s,2016,{"scotland.rates[3].rate":None})
        try: out.append(f"T band {cs} {s.calculate('income_tax',2016)}")
        except Exception as e: out.append(f"T band {cs} {type(e).__name__} {str(e)[:60]}")
    pytest.fail("\n".join(out),pytrace=False)
