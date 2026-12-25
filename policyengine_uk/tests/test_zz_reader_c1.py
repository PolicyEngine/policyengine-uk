import hashlib
import numpy as np, pytest
from policyengine_uk import Simulation
P="gov.hmrc.national_insurance."
def sim(people,year,ch):
    names=[f"p{i}" for i in range(len(people))]
    return Simulation(situation={"people":{n:{k:{year:v} for k,v in d.items()} for n,d in zip(names,people)},"benunits":{n:{"members":[n]} for n in names},"households":{n:{"members":[n]} for n in names}},
      reform={k:{"2015-01-01.2030-12-31":v} for k,v in ch.items()} if ch else None)
V=["ni_class_1_employee_primary","ni_class_1_employee_additional","ni_class_1_employee","ni_class_1_employer","ni_class_4_main","ni_class_4_maximum","ni_class_4","national_insurance","household_net_income"]
def test_t():
    out=[]
    facts=[(40,30000,0),(40,60000,18000),(70,12000,70000),(40,0,20000),(40,12000,0),(40,15600,0),(40,15601,0)]
    base=[dict(age=a,employment_income=w,self_employment_income=s) for a,w,s in facts]
    PT,UL,LP,UP=P+"class_1.employee_scale[1].threshold",P+"class_1.employee_scale[2].threshold",P+"class_4.contribution_scale[1].threshold",P+"class_4.contribution_scale[2].threshold"
    for ch in ({PT:300,UL:200},{LP:20000,UP:10000}):
        s=sim(base,2026,ch); out.append(str(list(ch.values())))
        for v in V[:-1]: out.append(f"  {v}: "+" ".join(f"{x:.2f}" for x in s.calculate(v,2026)))
    rng=np.random.default_rng(77)
    for year in range(2015,2031):
        ppl=[dict(age=int(rng.integers(18,60)),employment_income=float(rng.choice([0,rng.uniform(0,20000),rng.uniform(0,150000)])),self_employment_income=float(rng.choice([0,0,rng.uniform(0,90000),-rng.uniform(0,9000)]))) for _ in range(60)]
        s=sim(ppl,year,None); h=hashlib.sha256(b"".join(np.asarray(s.calculate(v,year)).tobytes() for v in V)).hexdigest()[:12]
        r=np.random.default_rng(year)
        lo=float(r.uniform(150,900)); hi=float(r.uniform(0,lo)); l4=float(r.uniform(9000,40000)); u4=float(r.uniform(0,l4))
        s=sim(ppl,year,{PT:lo,UL:hi,LP:l4,UP:u4}); pay=np.array([p["employment_income"] for p in ppl]); prof=np.maximum(0,[p["self_employment_income"] for p in ppl])
        c1=s.calculate("ni_class_1_employee",year); c4=s.calculate("ni_class_4",year)
        k=s.tax_benefit_system.parameters(f"{year}-10-01").gov.hmrc.national_insurance
        a1=k.class_1.employee_scale.components[2].rate; a4=k.class_4.contribution_scale.components[2].rate
        e1=np.where(pay>lo*52,a1*np.maximum(0,pay-hi*52),0); e4=a4*np.maximum(0,prof-u4)
        d1=np.abs(c1-e1); d4=np.abs(c4-e4)
        out.append(f"{year} base {h} crossed: c1 min {c1.min():.2f} off {int((d1>.05).sum())} max {d1.max():.2f} rate {a1:.4f}; c4 min {c4.min():.2f} off {int((d4>.05).sum())} max {d4.max():.2f}; c4 prim min {s.calculate('ni_class_4_main',year).min():.2f}")
    pytest.fail("\n".join(out))
