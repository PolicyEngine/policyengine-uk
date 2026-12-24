"""Throwaway look at made-up households."""
import numpy as np, pytest
from policyengine_uk import Simulation
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
R="gov.hmrc.income_tax.rates."
D=["carers_allowance_earnings","esa_exempt_work_earnings","pension_credit_self_employment_deductions","council_tax_reduction_scotland_self_employment_deductions","council_tax_reduction_working_age_person_earned_income","marriage_allowance_appropriate_percentage"]
V=["income_tax","earned_income_tax","property_income_tax","savings_income_tax","dividend_income_tax","personal_pension_contributions_tax","uc_income_tax_on_earnings","uc_minimum_income_floor_income_tax","marriage_allowance_tax_reduction","tax_band"]+D
def sim(units,ys,reform=None,flags=None):
    P,B,H={},{},{}
    for i,(c,ms) in enumerate(units):
        n=[f"p{i}_{j}" for j in range(len(ms))]
        for j,m in enumerate(ms):
            P[n[j]]={"age":{y:40 for y in ys},**{k:{y:v for y in ys} for k,v in m.items()}}
        B[f"b{i}"]={"members":n,"is_married":{y:len(n)==2 for y in ys}}
        H[f"h{i}"]={"members":n,"country":{y:c for y in ys}}
    kw={"reform":reform} if reform else {}
    return Simulation(situation={"people":P,"benunits":B,"households":H},**kw)
def law(s,y,ch):
    for k,v in ch.items(): s.tax_benefit_system.parameters.get_child(R+k).update(period=str(y),value=v)
    s.tax_benefit_system.reset_parameter_caches(); s.reset_calculations()
def show(s,y,vs): return " ".join(f"{v[:14]}="+"/".join(str(x) if s.calculate(v,y).dtype.kind in "OU" else f"{x:.4f}" for x in s.calculate(v,y)) for v in vs)
def units():
    rng=np.random.default_rng(77); U=[]
    PA={2015:10600,2016:11000}
    for e in (0,1,10600,11000,42100,42385,42500,42500.01,43000,43000.01,42999.99,150000,150000.01,161000,31500,250000): U.append([dict(employment_income=e)])
    U+= [[dict(self_employment_income=-5000)],[dict(self_employment_income=-5000,employment_income=43000)],[dict(property_income=-3000,employment_income=43000)],[dict(property_income=43000)],[dict(employment_income=42000,employer_pension_contributions=42000)],[dict(employment_income=42500,savings_interest_income=1500)],[dict(employment_income=44000,gift_aid=800)],[dict(employment_income=43000),dict(employment_income=5000)],[dict(employment_income=42800,dividend_income=3000),dict()]]
    F=["employment_income","self_employment_income","property_income","savings_interest_income","dividend_income","gift_aid","personal_pension_contributions","employer_pension_contributions"]
    for k in range(150):
        ms=[]
        for _ in range(1+(k%3==0)):
            m={f:round(float(rng.random()*t),2) for f,t,o in zip(F,[60000,20000,20000,6000,9000,2000,4000,60000],[.85,.3,.3,.4,.4,.2,.2,.25]) if rng.random()<o}
            ms.append(m)
        U.append(ms)
    return U
def test_look():
    out=[]
    e=dict(self_employment_income=40000.44)
    for us in ([("ENGLAND",[e])],[("ENGLAND",[e]),("SCOTLAND",[e])]):
        out.append("Q A "+show(sim(us,[2025]),2025,D[2:4]))
    b=dict(employment_income=21000,savings_interest_income=2000)
    for y in (2015,2016):
        s=sim([("SCOTLAND",[b]),("ENGLAND",[b])],[y]); law(s,y,{"uk[0].rate":.22}); out.append(f"Q B {y} "+show(s,y,V[:5]))
    t=dict(self_employment_income=21000); two=[("SCOTLAND",[t]),("ENGLAND",[t])]
    for y,n,ch in ((2015,"uk22",{"uk[0].rate":.22}),(2016,"uk22",{"uk[0].rate":.22}),(2015,"sc21",{"scotland.rates[1].rate":.21}),(2017,"starter",{"scotland.rates[0].threshold":0,"scotland.rates[0].rate":.19,"scotland.rates[1].threshold":2000}),(2025,"nostarter",{"scotland.rates[0].rate":None})):
        s=sim(two,[y]); out.append(f"Q C {y} {n} before "+show(s,y,D)); law(s,y,ch); out.append(f"Q C {y} {n} after "+show(s,y,D))
    # dictionary reform, open-ended and one year; other years and the baseline stay
    q=dict(employment_income=44000)
    for per in ("2016-01-01.2016-12-31","2016-01-01.2100-12-31"):
        s=sim([("SCOTLAND",[q]),("ENGLAND",[q])],[2015,2016,2017],reform={R+"scotland.rates[1].rate":{per:.21}})
        out.append(f"Q E {per} "+" ".join(f"{y}:"+"/".join(f"{x:.2f}" for x in s.calculate("income_tax",y)) for y in (2015,2016,2017)))
    # one partner a Scottish taxpayer by input
    s=Simulation(situation={"people":{"a":{"age":{2016:40},"employment_income":{2016:44000},"pays_scottish_income_tax":{2016:True}},"b":{"age":{2016:40},"employment_income":{2016:44000},"pays_scottish_income_tax":{2016:False}}},"benunits":{"u":{"members":["a","b"]}},"households":{"h":{"members":["a","b"],"country":{2016:"SCOTLAND"}}}})
    law(s,2016,{"scotland.rates[1].rate":.21,"scotland.rates[3].rate":.41,"scotland.rates[4].rate":.46}); out.append("Q F "+show(s,2016,["income_tax"]+D))
    U=units(); n=sum(map(len,U))
    s=sim([(c,u) for c in ("SCOTLAND","ENGLAND") for u in U],[2015,2016])
    for y in (2015,2016):
        for v in V:
            x=s.calculate(v,y); a,b=x[:n],x[n:]
            if x.dtype.kind in "OU" or v=="tax_band": k=int(np.sum(np.asarray(a)!=np.asarray(b))); out.append(f"Q D {y} {v} differ {k}")
            else: out.append(f"Q D {y} {v} max gap {np.abs(a.astype(float)-b).max():.6f}")
        for v in ("income_tax","carers_allowance_earnings","uc_income_tax_on_earnings"):
            out.append(f"Q X {y} {v} "+",".join(f"{q:.2f}" for q in s.calculate(v,y)[:n]))
        out.append(f"Q X {y} nonsav "+",".join(f"{q:.2f}" for q in s.calculate("non_savings_income_after_allowances",y)[:n]))
    pytest.fail("\n".join(out),pytrace=False)
