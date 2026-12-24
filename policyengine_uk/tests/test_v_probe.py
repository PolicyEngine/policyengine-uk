"""Throwaway: alone, with a Scot, and in a large mixed simulation, to the bit."""
import hashlib, os
import numpy as np, pytest
from policyengine_uk import Simulation
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
YEARS=list(range(2015,2028)); NATIONS=["ENGLAND","WALES","NORTHERN_IRELAND","SCOTLAND"]
V=["income_tax","earned_income_tax","property_income_tax","savings_income_tax","dividend_income_tax","personal_pension_contributions_tax","received_allowances_savings_income","received_allowances_dividend_income","meets_marriage_allowance_income_conditions","marriage_allowance_tax_reduction","marriage_allowance_appropriate_percentage","uc_income_tax_on_earnings","uc_income_tax_on_trade","uc_minimum_income_floor_income_tax","carers_allowance_earnings","esa_exempt_work_earnings","esa_income_mixed_age_limit","pension_credit_self_employment_deductions","council_tax_reduction_scotland_self_employment_deductions","council_tax_reduction_working_age_person_earned_income","tax_band"]
F=["employment_income","self_employment_income","property_income","savings_interest_income","dividend_income","gift_aid","personal_pension_contributions","employer_pension_contributions"]
rng=np.random.default_rng(2963)
def draw():
    on=rng.random(8)<[.6,.5,.35,.4,.35,.2,.2,.12]
    top=[90000,70000,30000,9000,20000,2000,6000,60000]
    return {f:round(float(rng.random()*t),2) for f,t,o in zip(F,top,on) if o}
U=[]
for k in range(48):
    n=NATIONS[k%4]; size=2 if k%6==5 or k%6==0 else 1
    U.append((n,[(int(a),draw()) for a in rng.integers(22,75,size)]))
E1=dict(self_employment_income=40000.44)
U[0]=("ENGLAND",[(40,E1)]); U[1]=("WALES",[(40,E1)]); U[2]=("NORTHERN_IRELAND",[(40,E1)]); U[3]=("SCOTLAND",[(40,E1)])
U[4]=("ENGLAND",[(40,dict(employment_income=20123.45)),(38,dict(self_employment_income=6543.21))])
U[7]=("SCOTLAND",[(40,dict(employment_income=20123.45)),(38,dict(self_employment_income=6543.21))])
MORE=[(NATIONS[int(rng.integers(4))],[(int(a),draw()) for a in rng.integers(18,80,int(rng.integers(1,3)))]) for _ in range(260)]
REFORMS={"law":{},"uk22":{"gov.hmrc.income_tax.rates.uk[0].rate":.22},"both":{"gov.hmrc.income_tax.rates.uk[0].rate":.22,"gov.hmrc.income_tax.rates.scotland.rates[1].rate":.21,"gov.hmrc.income_tax.rates.scotland.rates[3].rate":.41,"gov.hmrc.income_tax.rates.scotland.rates[4].rate":.46}}
def build(units,reform):
    P,B,H={},{},{}
    for i,(c,ms) in enumerate(units):
        names=[]
        for j,(a,inc) in enumerate(ms):
            nm=f"p{i}_{j}"; names.append(nm)
            P[nm]={"age":{y:a for y in YEARS},**{k:{y:v for y in YEARS} for k,v in inc.items()}}
        B[f"b{i}"]={"members":names,"is_married":{y:len(ms)==2 for y in YEARS}}
        H[f"h{i}"]={"members":names,"country":{y:c for y in YEARS}}
    s=Simulation(situation={"people":P,"benunits":B,"households":H})
    pr=s.tax_benefit_system.parameters
    if reform:
        for k,v in REFORMS[reform].items(): pr.get_child(k).update(period="2016",value=v)
        s.tax_benefit_system.reset_parameter_caches(); s.reset_calculations()
    return s
def vals(s,years):
    return {(v,y):np.asarray(s.calculate(v,y)) for y in years for v in V}
def at(s,v,arr,units,i):
    ent=s.tax_benefit_system.variables[v].entity.key
    if ent=="person":
        o=sum(len(u[1]) for u in units[:i]); return arr[o:o+len(units[i][1])]
    return arr[i:i+1]
CACHE={}
def big(reform):
    if reform not in CACHE:
        s=build(U+MORE,reform); CACHE[reform]=(s,vals(s,YEARS if reform=="law" else [2016]))
    return CACHE[reform]
SCOT=("SCOTLAND",[(45,dict(self_employment_income=33333.33,employment_income=12345.67,savings_interest_income=2345.67))])
def compare(i,reform,years):
    s,b=big(reform); units=U+MORE; bad=[]
    a=build([U[i]],reform); w=build([U[i],SCOT],reform)
    va,vw=vals(a,years),vals(w,years)
    for key in va:
        v,y=key; x=va[key]; m=at(s,v,b[key],units,i); z=at(w,v,vw[key],[U[i],SCOT],0)
        for nm,o in (("mixed",m),("withscot",z)):
            if not np.array_equal(x,o): bad.append(f"BIT {reform} {U[i][0][:2]}{i} {v} {y} {nm}: {[repr(float(q)) if x.dtype.kind=='f' else str(q) for q in x]} / {[repr(float(q)) if x.dtype.kind=='f' else str(q) for q in o]}")
    return bad
@pytest.mark.parametrize("i",range(len(U)))
def test_alone(i):
    bad=compare(i,"law",YEARS)
    if i<16:
        for r in ("uk22","both"): bad+=compare(i,r,[2016])
    if bad: pytest.fail(f"E   {len(bad)} "+" | ".join(bad[:4]),pytrace=False)
def test_hashes():
    s,b=big("law"); units=U+MORE
    P=np.array([u[0]=="SCOTLAND" for u in units for _ in u[1]]); Q=np.array([u[0]=="SCOTLAND" for u in units])
    out=[]
    for y in YEARS:
        row=[]
        for v in V:
            x=b[(v,y)]; m=P if len(x)==len(P) else Q
            row.append("/".join(hashlib.sha256(np.ascontiguousarray(x[k]).astype(str if x.dtype.kind in "OU" else x.dtype).tobytes()).hexdigest()[:4] for k in (~m,m)))
        out.append(f"HASH {y} "+" ".join(row))
    pytest.fail("\n".join(out),pytrace=False)
