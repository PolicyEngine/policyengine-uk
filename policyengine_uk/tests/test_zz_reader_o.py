import random
YEARS=list(range(2015,2027))
NAT=["ENGLAND","SCOTLAND","WALES","NORTHERN_IRELAND"]
def homes(y,n=48):
    r=random.Random(99000+y); out=[]
    pick=lambda *a:r.choice(a)
    for h in range(n):
        fams=[]
        for f in range(1+(r.random()<.4)):
            kind=pick("lone","lone","couple","couple","single","childless","older")
            na=2 if kind in("couple","childless") else 1
            adults=[]
            for a in range(na):
                works=(a==0) or r.random()<.5
                adults.append(dict(
                    age=pick(24,31,40,58) if kind!="older" else pick(66,71),
                    employment_income=round(pick(0,r.uniform(3000,16000),r.uniform(8000,34000),r.uniform(12000,20000),16190),2) if works else 0,
                    self_employment_income=round(pick(0,0,0,r.uniform(500,9000)),2),
                    statutory_sick_pay=round(pick(0,0,0,r.uniform(200,2800)),2),
                    savings_interest_income=round(pick(0,0,120,r.uniform(200,2500)),2),
                    dividend_income=round(pick(0,0,0,900.5),2),
                    private_pension_income=round(pick(0,r.uniform(1000,9000)),2) if kind=="older" else 0,
                    property_income=round(pick(0,0,0,0,r.uniform(400,6000),-700),2),
                    trading_loss=round(pick(0,0,0,0,r.uniform(300,7000)),2),
                    gift_aid=round(pick(0,0,0,80,160,r.uniform(5,1500)),2),
                    employee_pension_contributions=round(pick(0,0,0,r.uniform(200,3000)),2),
                    personal_pension_contributions=round(pick(0,0,0,0,1000),2),
                    payroll_giving=round(pick(0,0,0,0,0,240),2),
                    hours_worked=52*pick(16,20,30,38) if works else 0,
                ))
                if adults[-1]["employment_income"]<300: adults[-1]["payroll_giving"]=0
            kids=[] if kind in("single","childless") else [pick(1,2,2,4,8,13) for _ in range(r.randint(1,3))]
            prev=pick(None,None,0,-5,"same",round(r.uniform(0,40000),2),round(r.uniform(6000,24000),2),"up","down","up","down")
            fams.append(dict(kind=kind,adults=adults,kids=kids,prev=prev,d=pick(100,2499.99,2500,2500.01,2600,4000,5000,5000.01,9000)))
        out.append(dict(nation=NAT[h%4],fams=fams,rent=pick(0,0,5200,7800)))
    return out
def law(f,pension):
    A=f["adults"]; s=lambda k:sum(round(100*a[k]) for a in A)
    one=max(s("savings_interest_income")+s("dividend_income")+s("private_pension_income")+s("property_income")-30000,0)
    x=one+s("employment_income")+s("statutory_sick_pay")+s("self_employment_income")-s("payroll_giving")
    before=max(0,x-s("trading_loss"))
    net=max(0,before-s("gift_aid")*1.25)
    if pension: net=max(0,net-s("employee_pension_contributions")-s("personal_pension_contributions"))
    return before/100,net/100
def previous(f):
    p=f["prev"]
    if p is None: return None
    n=law(f,True)[1]
    if p=="same": return n
    if p=="up": return max(0,round(n-f["d"],2))
    if p=="down": return round(n+f["d"],2)
    return p
def relevant(f,y):
    p=previous(f)
    if p is None or p<0: return law(f,False)[1]
    n=law(f,True)[1]; up=5000 if y==2015 else 2500
    if n>p: return p if n-p<=up+1e-9 else n-up
    return p if p-n<=2500+1e-9 else n+2500
import json
import numpy as np
import pytest
from policyengine_uk import Simulation, Scenario
B=["WTC_maximum_rate","CTC_maximum_rate","tax_credits","working_tax_credit","child_tax_credit","tax_credits_current_year_income","tax_credits_applicable_income","housing_benefit","council_tax_benefit","universal_credit","pension_credit","extended_childcare_entitlement","tax_free_childcare"]
P=["targeted_childcare_entitlement"]
H=["household_net_income","household_benefits","household_tax","income_tax","cost_of_living_means_tested_payment","best_start_foods","scottish_child_payment"]
def build(y,hs,has):
    pe,bu,ho={}, {}, {}
    for i,h in enumerate(hs):
        mem=[]
        for j,f in enumerate(h["fams"]):
            m=[]
            for k,a in enumerate(f["adults"]):
                n=f"h{i}f{j}a{k}"; m.append(n)
                pe[n]={**{q:{y:v} for q,v in a.items()},"child_tax_credit_reported":{y:1 if k==0 else 0},"working_tax_credit_reported":{y:1 if k==0 else 0}}
            for k,g in enumerate(f["kids"]):
                n=f"h{i}f{j}k{k}"; m.append(n)
                pe[n]={"age":{y:g},**{q:{y:0} for q in f["adults"][0] if q!="age"},"child_tax_credit_reported":{y:0},"working_tax_credit_reported":{y:0}}
                pe[n]["gift_aid"]={y:40 if g==13 else 0}; pe[n]["employment_income"]={y:900 if g==13 else 0}
            b={"members":m,"would_claim_CTC":{y:True},"would_claim_WTC":{y:True},"would_claim_uc":{y:False},"would_claim_targeted_childcare":{y:True},"would_claim_extended_childcare":{y:True}}
            p=previous(f)
            if has: b["tax_credits_previous_year_income"]={y:-1 if p is None else p}
            bu[f"h{i}f{j}"]=b; mem+=m
        ho[f"h{i}"]={"members":mem,"country":{y:h["nation"]},"rent":{y:h["rent"]}}
    return dict(people=pe,benunits=bu,households=ho)
def test_table():
    L=[]
    probe=Simulation(situation={"people":{"a":{"age":{2024:30}}}})
    V=probe.tax_benefit_system.variables; has="tax_credits_previous_year_income" in V
    b=B+(["tax_credits_relevant_income"] if has else [])
    b=[v for v in b if v in V]; h=[v for v in H if v in V]
    ents={v:V[v].entity.key for v in b+P+h}
    L.append("ZZH "+json.dumps([b,P,h,ents]))
    for y in YEARS:
        s=Simulation(situation=build(y,homes(y),has))
        row={}
        for v in b+P+h: row[v]=[round(float(x),2) for x in s.calculate(v,y)]
        m=s.tax_benefit_system.parameters(f"{y}-06-01").gov.dwp.tax_credits
        row["param"]=[m.means_test.income_threshold,m.means_test.income_threshold_CTC_only,m.means_test.income_reduction_rate,m.min_benefit]
        L.append(f"ZZ {y} "+json.dumps(row,separators=(",",":")))
    pytest.fail("\n".join(L))
