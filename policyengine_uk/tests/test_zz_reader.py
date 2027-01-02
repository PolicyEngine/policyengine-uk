"""Made-up households only: prints results, always fails."""
import json, hashlib, random
import numpy as np
from policyengine_uk import Simulation

PIPM={2015:57.45,2016:57.45,2017:58.0,2018:59.75,2019:61.2,2020:62.25,2021:62.55,2022:64.5,2023:71.0,2024:75.75,2025:77.05,2026:80.0}
PIPDL={2015:82.3,2016:82.3,2017:83.1,2018:85.6,2019:87.65,2020:89.15,2021:89.6,2022:92.4,2023:101.75,2024:108.55,2025:110.4,2026:114.6}
R=random.Random(41610)
PIPM={2015:57.45,2016:57.45,2017:58.0,2018:59.75,2019:61.2,2020:62.25,2021:62.55,2022:64.5,2023:71.0,2024:75.75,2025:77.05,2026:80.0}
PIPM_S={2024:28.70}
PIPDL={2015:82.3,2016:82.3,2017:83.1,2018:85.6,2019:87.65,2020:89.15,2021:89.6,2022:92.4,2023:101.75,2024:108.55,2025:110.4,2026:114.6}

P=1492.40
PAST="had_main_phase_esa_claim"; CR="receives_limited_capability_for_work_credits"; W="uc_limited_capability_for_work"; A="uc_limited_capability_for_WRA"
ANS="housing_benefit_claimant_has_limited_capability_for_work"; NM="is_housing_benefit_claimant"; G="is_disabled_for_benefits"; PEN="private_pension_income"; PAY="employment_income"; H="weekly_hours"
both={PAST:True,CR:True}; no={PAST:False,CR:False}
def s(**k): return dict(dict(age=45,housing_benefit_reported=5200),**k)
def c(name,ad,beds=1,rent=7000,y=2024,region="LONDON",fam=None): return (name,ad,beds,rent,y,region,fam or {})
Q=dict
ill=Q(pip_m=P,**{W:True,A:True})
CASES=[
 c("J1_om",[s(**ill,**{NM:True,PAST:True,PEN:7000}),{"age":40,PEN:7000}],beds=3,rent=10000),
 c("J1_no",[s(**ill,**{NM:True,PAST:True,CR:False,PEN:7000}),{"age":40,CR:False,PEN:7000}],beds=3,rent=10000),
 c("J1_yes",[s(**ill,**{NM:True,PAST:True,CR:True,PEN:7000}),{"age":40,PEN:7000}],beds=3,rent=10000),
 c("J1s26_om",[s(**Q(ill,pip_m=80.0*52),**{PAST:True,PEN:9440})],beds=3,rent=10000,y=2026),
 c("J2_16h",[s(**ill,**both,**{G:True,PAY:10400,H:16})],beds=2),
 c("J2_26",[s(**Q(ill,pip_m=80.0*52),**both,**{G:True,PAY:11000,H:16})],y=2026),
 c("J2_couple",[s(pip_dl=108.55*52,**{W:True,A:True,G:True,NM:True},**both),{"age":40,PAY:12500,H:20,PEN:0}],rent=7000),
 c("J2_2017",[s(pip_m=58.0*52,**{W:True,A:True,G:True,NM:True},**both),{"age":40,PAY:8000,H:20,PEN:3000}],rent=7000,y=2017),
 c("J3_wra",[s(pip_m=P,**{A:True,NM:True}),{"age":40,PAY:12000,H:20}],beds=2,fam={ANS:True}),
 c("J3_2sp",[s(pip_m=P,**{A:True,NM:True},**no),{"age":40,PAY:12000,H:20}],beds=3,rent=10000,fam={ANS:True}),
 c("J3_pw0",[s(pip_m=P,**{A:True,NM:True},**no),{"age":40,PAY:12000,H:20}],beds=2,fam={ANS:True,"housing_benefit_permitted_work_disregard":0}),
 c("J3_pen",[s(pip_m=P,**{A:True,NM:True,PEN:3000},**no),{"age":40,PEN:8480}],beds=2,fam={ANS:True}),
 c("J4_blind",[s(is_blind=True,**{A:True,PEN:6500},**both),{"age":40,CR:True,PEN:6500}],beds=3,rent=8000),
 c("J4_sco",[s(**ill,**both,**{PEN:7000}),{"age":40,CR:True,PEN:7000}],beds=3,rent=10000,region="SCOTLAND"),
 c("J4_3rdno",[s(**ill,**both,**{PEN:7000}),{"age":40,CR:True,PAST:False,W:False,A:False,PEN:7000}],beds=3,rent=10000),
]

D="0123456789abcdefghijklmnopqrstuvwxyz"


def code(v):
    n=int(round(float(v)*100)); s=""
    for _ in range(4): s=D[n%36]+s; n//=36
    return s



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


def esa_homes(y,n,r):
    o=[]
    for _ in range(n):
        cpl=r.random()<.7; ad=[]
        for j in range(1+cpl):
            a={"age":45 if j==0 else 40,"housing_benefit_reported":5200 if j==0 else 0,"pip_m":PIPM[y]*52*(r.random()<.5),G:r.random()<.3,PAST:r.random()<.5,CR:r.random()<.4,
               NM:False,PEN:float(r.choice([0,2000,4000,4400])),PAY:0,H:0,"esa_contrib_use_assessed_award":False,"esa_contrib_assessed_conditions_met":False,
               "esa_contrib_assessed_work_related_group_weeks":0,"esa_contrib_assessed_support_group_weeks":0}
            d=r.choice([0,0,1,2,2]); a[W]=d>=1; a[A]=d==2; ad.append(a)
        k=r.randrange(len(ad)); e=ad[k]; e["esa_contrib_use_assessed_award"]=True; e["esa_contrib_assessed_conditions_met"]=True
        e["esa_contrib_assessed_"+r.choice(["work_related","support"])+"_group_weeks"]=52
        if cpl:
            q=r.choice([0,0,1,2]); 
            if q: ad[q-1][NM]=True
            o_=ad[1-k]; o_[PEN]=float(r.choice([0,4000,8000,12000]))
        sp=r.choice([0,1,2]); o.append(("E",ad,1+sp,r.choice([5000,7000,10000]),y,r.choice(["LONDON","WALES","SCOTLAND"]),{}))
    return o


def test_all():
    out=[]
    for x in CASES:
        hb,aa,inc=run([x]); out.append(f"CASE {x[0]} hb {hb[0]:.4f} aa {aa[0]:.2f} in {inc[0]:.2f}")
    raise AssertionError("\n".join("DIAG "+o for o in out))
