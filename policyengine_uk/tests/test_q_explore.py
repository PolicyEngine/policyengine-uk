import numpy as np, itertools, time
from policyengine_uk import Simulation
V=["legacy_means_test_deducted_income_tax","pension_credit_employment_income_tax","pension_credit_self_employment_income_tax","pension_credit_income","housing_benefit_net_earnings","housing_benefit_applicable_income","income_support_applicable_income","council_tax_reduction_tax_deduction","council_tax_reduction_applicable_income"]
rng=np.random.default_rng(3)
def sim(cases,paid,year=2026):
    s={"people":{},"benunits":{},"households":{}}
    for i,c in enumerate(cases):
        a=dict(c["a"]); b=dict(c["b"])
        if not paid: a.pop("discretionary_trust_payments"); 
        s["people"][f"a{i}"]={k:{year:v} for k,v in a.items()}
        s["people"][f"b{i}"]={k:{year:v} for k,v in b.items()}
        s["people"][f"k{i}"]={"age":{year:5}}
        m=[f"a{i}",f"b{i}",f"k{i}"]
        s["benunits"][f"u{i}"]={"members":m,"is_married":{year:c["m"]},"would_claim_uc":{year:False},"would_claim_pc":{year:False},"would_claim_child_benefit":{year:True}}
        s["households"][f"h{i}"]={"members":m,"country":{year:c["c"]},"council_tax":{year:2000},"savings":{year:0}}
    return Simulation(situation=s)
def test_explore():
    out=[]
    for married in (False,True):
        cases=[]
        for i in range(250):
            old=rng.random()<.5
            g=lambda *x: float(rng.choice(x))
            mk=lambda: {"age":75 if old else 40,"private_pension_income":g(0,3000,10000,14000,30000),"employment_income":g(0,0,250,9000,20000),"self_employment_income":g(0,0,-3000,2000)}
            a=mk(); a["discretionary_trust_payments"]=g(1650,5500,16500)
            cases.append(dict(a=a,b=mk(),m=married,c=str(rng.choice(["ENGLAND","SCOTLAND","WALES"]))))
        w,o=sim(cases,True),sim(cases,False)
        for v in V:
            x,y=np.asarray(w.calculate(v,2026),float),np.asarray(o.calculate(v,2026),float)
            d=np.abs(x-y)>.05
            out.append(f"married={married} {v}: {d.sum()} of {len(d)}")
            n=len(x)//len(cases)
            for j in np.flatnonzero(d)[:4]: out.append(f"   {x[j]:.2f} {y[j]:.2f} {cases[j//n]}")
    raise AssertionError("\n".join(out))
