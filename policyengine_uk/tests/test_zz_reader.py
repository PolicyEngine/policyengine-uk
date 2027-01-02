"""Made-up households only: prints results, always fails."""
import json, hashlib, random
import numpy as np
from policyengine_uk import Simulation

P=1492.40
PAST="had_main_phase_esa_claim"; CR="receives_limited_capability_for_work_credits"; W="uc_limited_capability_for_work"; A="uc_limited_capability_for_WRA"
ANS="housing_benefit_claimant_has_limited_capability_for_work"; NM="is_housing_benefit_claimant"; G="is_disabled_for_benefits"; PEN="private_pension_income"; PAY="employment_income"; H="weekly_hours"
both={PAST:True,CR:True}; no={PAST:False,CR:False}
def s(**k): return dict(dict(age=45,housing_benefit_reported=5200),**k)
def c(name,ad,beds=1,rent=7000,y=2024,region="LONDON",fam=None): return (name,ad,beds,rent,y,region,fam or {})
Q=dict
ill=Q(pip_m=P,**{W:True,A:True})
AW=dict(esa_contrib_use_assessed_award=True,esa_contrib_assessed_conditions_met=True,esa_contrib_assessed_support_group_weeks=52)
F=dict(pip_m=P,**{CR:True,PAST:False,PEN:7000}); SE={"age":40,W:True,A:True,PAST:False,CR:False,PEN:7000}
CASES=[
 c("Z1",[s(**F),SE],beds=3,rent=10000),
 c("Z1_noentry",[s(pip_m=P,**{CR:True,PEN:7000}),{"age":40,A:True,PEN:7000}],beds=3,rent=10000),
 c("Z1_decno",[s(**F,**{W:False,A:False}),SE],beds=3,rent=10000),
 c("Z1_sco",[s(**F),SE],beds=3,rent=10000,region="SCOTLAND"),
 c("Z1_1room",[s(**F),SE],beds=2,rent=10000),
 c("Z1_7000",[s(**F),SE],beds=3,rent=7000),
 c("Z1_26",[s(**Q(F,pip_m=80.0*52)),SE],beds=3,rent=10000,y=2026),
 c("Z1_18",[s(**Q(F,pip_m=59.75*52)),SE],beds=3,rent=10000,y=2018),
 c("Z1_blind",[s(**Q(F,pip_m=0,is_blind=True)),SE],beds=3,rent=10000),
 c("Z1_gen",[s(**F,**{G:True}),SE],beds=3,rent=10000),
 c("Z1_nocr",[s(**Q(F,**{CR:False})),SE],beds=3,rent=10000),
 c("Z1_named1",[s(**F,**{NM:True}),SE],beds=3,rent=10000),
 c("Z1_named2",[s(**F),Q(SE,**{NM:True})],beds=3,rent=10000),
 c("Z1_lcw1",[s(**F,**{W:True}),SE],beds=3,rent=10000),
 c("Z1_lcw2",[s(**F),Q(SE,**{A:False})],beds=3,rent=10000),
 c("Z1_ansyes",[s(**F),SE],beds=3,rent=10000,fam={ANS:True}),
 c("Z1_ib",[s(**F,incapacity_benefit=100.),SE],beds=3,rent=10000),
 c("Z1_9000",[s(**Q(F,**{PEN:5500})),Q(SE,**{PEN:5500})],beds=2,rent=7000),
]

PIPM={2015:57.45,2016:57.45,2017:58.0,2018:59.75,2019:61.2,2020:62.25,2021:62.55,2022:64.5,2023:71.0,2024:75.75,2025:77.05,2026:80.0}
PIPDL={2015:82.3,2016:82.3,2017:83.1,2018:85.6,2019:87.65,2020:89.15,2021:89.6,2022:92.4,2023:101.75,2024:108.55,2025:110.4,2026:114.6}
R=random.Random(909)
def two(y,n):
    o=[]
    for _ in range(n):
        ad=[]
        for j in (0,1):
            d=R.choice([0,0,1,2,2])
            a={"age":R.choice([24,35,45,55]) if j==0 else R.choice([26,40,50]),"housing_benefit_reported":5200 if j==0 else 0,"pip_m":PIPM[y]*52*(R.random()<.35),G:False,W:d>=1,A:d==2,
               PAST:R.random()<.6,CR:False,NM:False,PEN:float(R.choice([0,2000,5000])),PAY:0.,H:0}
            a[G]=bool(a["pip_m"]>0 and R.random()<.5); ad.append(a)
        k=R.randrange(2); ad[k][CR]=R.random()<.75
        for a in ad:
            if R.random()<.65: a[PAY]=float(R.choice([2080,5000,7000,9000,10000])); a[H]=R.choice([16,18,20,24,30] if a[CR] else [6,10,15,16,20,24,30])
            a[PEN]=min(a[PEN],12500-a[PAY])
        q=R.choice([0,1,2])
        if q: ad[q-1][NM]=True
        sp=R.choice([0,0,1,2]); o.append(("T",ad,1+sp,R.choice([5000,7000,10000]),y,R.choice(["LONDON","WALES","SCOTLAND"]),{}))
    return o
def shared(y,n):
    return two(y,n)

def run(batch):
    """batch: list of (name, adults, beds, rent, year, region, fam), one year"""
    y=batch[0][4]; t=lambda d:{k:{y:v} for k,v in d.items()}; PP,B,HH={}, {}, {}
    for i,(name,ad,beds,rent,_,region,fam) in enumerate(batch):
        m=[]
        for j,a in enumerate(ad): PP[f"p{i}_{j}"]=t(a); m.append(f"p{i}_{j}")
        n=sum(a["age"]>18 for a in ad)
        B[f"b{i}"]={"members":m,**t(dict(is_married=n==2,would_claim_uc=False,would_claim_IS=False,would_claim_housing_benefit=True,would_claim_council_tax_reduction=True,**fam))}
        HH[f"h{i}"]={"members":m,**t(dict(region=region,tenure_type="RENT_FROM_COUNCIL",num_bedrooms=beds,rent=rent))}
    s=Simulation(situation=dict(people=PP,benunits=B,households=HH))
    f=lambda v:[float(x) for x in np.asarray(s.calculate(v,y))]
    return [f(v) for v in ("housing_benefit","housing_benefit_applicable_amount","housing_benefit_applicable_income")]


D="0123456789abcdefghijklmnopqrstuvwxyz"


def code(v):
    n=int(round(float(v)*100)); s=""
    for _ in range(4): s=D[n%36]+s; n//=36
    return s


def both_families(batch,y):
    t=lambda d:{k:{y:v} for k,v in d.items()}; PP,B,HH={}, {}, {}
    for i,(name,ad,beds,rent,_,region,fam) in enumerate(batch):
        m=[]
        for j,a in enumerate(ad): PP[f"p{i}_{j}"]=t(a); m.append(f"p{i}_{j}")
        B[f"b{i}"]={"members":m,**t(dict(is_married=True,would_claim_uc=False,would_claim_IS=False,would_claim_housing_benefit=True,would_claim_council_tax_reduction=True))}
        h=f"h{i//2}"
        if h not in HH: HH[h]={"members":[],**t(dict(region=region,tenure_type="RENT_FROM_COUNCIL",num_bedrooms=beds+1,rent=rent,council_tax=1800))}
        HH[h]["members"]+=m
    sim=Simulation(situation=dict(people=PP,benunits=B,households=HH))
    return [[float(x) for x in np.asarray(sim.calculate(v,y))] for v in ("housing_benefit","council_tax_reduction")]


def test_all():
    out=["CASES"]
    for x in CASES:
        try: v=f"{run([x])[0][0]:.4f}"
        except Exception as e: v="STOP"+type(e).__name__+str(e)[-60:].replace(" ","_")
        if len(out[-1])>330: out.append("CASES")
        out[-1]+=f" {x[0]}={v}"
    raise AssertionError("\n".join("DIAG "+o for o in out))
