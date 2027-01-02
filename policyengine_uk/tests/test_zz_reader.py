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
 c("F1a",[s(**ill,**both,**{G:True,PAY:10400,H:16})]),
 c("F1a15",[s(**ill,**both,**{G:True,PAY:10400,H:15})]),
 c("F1a_nogen",[s(**ill,**both,**{PAY:10400,H:16})]),
 c("F1b_adp",[s(**{W:True,A:True},adult_disability_payment=P,**both,**{PAY:10400,H:16})],region="SCOTLAND"),
 c("F1e_pdl",[s(pip_dl=108.55*52,**{W:True,A:True},**both,**{G:True,PAY:14000,H:20})],rent=7000),
 c("F1f_spare",[s(**ill,**both,**{PAY:10400,H:15})],beds=3,rent=10000),
 c("F1f26",[s(**Q(ill,pip_m=80.0*52),**both,**{PAY:11000,H:15})],beds=3,rent=10000,y=2026),
 c("F1c_couple",[s(**ill,**both,**{G:True,NM:True,PEN:2000}),{"age":40,PAY:12000,H:20}]),
 c("F1c_low",[s(**ill,**both,**{G:True,NM:True,PEN:600}),{"age":40,PAY:12000,H:20}]),
 c("F1g_pw",[s(**ill,**both,**{G:True,PAY:9000,H:15})]),
 c("F2a",[s(**ill,**no,**{PAY:10400,H:10})],beds=2,fam={ANS:True}),
 c("F2a_omit",[s(**ill,**{PAY:10400,H:10})],beds=2,fam={ANS:True}),
 c("F2a_noans",[s(**ill,**no,**{PAY:10400,H:10})],beds=2),
 c("F2c",[s(**ill,**both,**{PAY:12000,H:20})],beds=3,rent=10000,fam={ANS:True}),
 c("F2e",[s(**ill,**no,**{NM:True}),{"age":40,PAY:12000,H:20}],beds=2,fam={ANS:True}),
 c("F2e_omit",[s(**ill,**{NM:True}),{"age":40,PAY:12000,H:20}],beds=2,fam={ANS:True}),
 c("F2e_blind",[s(is_blind=True,**{W:True,A:True,NM:True}),{"age":40,PAY:12000,H:20}],beds=2,fam={ANS:True}),
 c("F2e_noans",[s(**ill,**no,**{NM:True}),{"age":40,PAY:12000,H:20}],beds=2),
 c("F2e_lcw",[s(pip_m=P,**{W:True,NM:True},**no),{"age":40,PAY:12000,H:20}],beds=2,fam={ANS:True}),
 c("F2e26",[s(**Q(ill,pip_m=80.0*52),**no,**{NM:True}),{"age":40,PAY:12000,H:20}],beds=2,y=2026,fam={ANS:True}),
 c("F3a",[s(**ill,**both,**{PEN:7000}),{"age":40,CR:True,PEN:7000}],beds=3,rent=10000),
 c("F3a_1sp",[s(**ill,**both,**{PEN:7000}),{"age":40,CR:True,PEN:7000}],beds=2,rent=10000),
 c("F3a_7000",[s(**ill,**both,**{PEN:7000}),{"age":40,CR:True,PEN:7000}],beds=3,rent=7000),
 c("F3a_named1",[s(**ill,**both,**{PEN:7000,NM:True}),{"age":40,CR:True,PEN:7000}],beds=3,rent=10000),
 c("F3a_named2",[s(**ill,**both,**{PEN:7000}),{"age":40,CR:True,PEN:7000,NM:True}],beds=3,rent=10000),
 c("F3a_lcw2",[s(**ill,**both,**{PEN:7000}),{"age":40,CR:True,W:True,PEN:7000}],beds=3,rent=10000),
 c("F3a_nocr2",[s(**ill,**both,**{PEN:7000}),{"age":40,PEN:7000}],beds=3,rent=10000),
 c("F3b",[s(pip_m=P,**{NM:True,PEN:5750},**both),{"age":40,W:True,A:True,PEN:5750}],beds=2,rent=10000),
 c("F3b_7000",[s(pip_m=P,**{NM:True,PEN:5750},**both),{"age":40,W:True,A:True,PEN:5750}],beds=2,rent=7000),
 c("F3a26",[s(**Q(ill,pip_m=80.0*52),**both,**{PEN:7000}),{"age":40,CR:True,PEN:7000}],beds=3,rent=10000,y=2026),
 # the description's rows
 c("D1_yes",[s(is_blind=True,**{W:True,A:True,NM:True,PEN:10000}),{"age":40}],beds=2,fam={ANS:True}),
 c("D1_none",[s(is_blind=True,**{W:True,A:True,NM:True,PEN:10000}),{"age":40}],beds=2),
 c("D2",[s(**ill,**{CR:True,PAST:False,PEN:7000})],beds=2),
 c("D3",[s(**ill,**both,**{PEN:7000})],beds=2),
 c("D4",[s(**{W:True,A:True,PEN:7500}),{"age":2},{"age":7}],beds=4),
 c("D4_wra",[s(**{A:True,PEN:7500}),{"age":2},{"age":7}],beds=4),
 c("D5",[s(pip_m=P,**{W:True,NM:True,PEN:11000}),{"age":40},{"age":2},{"age":7}],beds=2),
 c("D5_none",[s(**{W:True,NM:True,PEN:11000}),{"age":40},{"age":2},{"age":7}],beds=2),
 c("L1",[s(is_blind=True,**{G:True,W:True,PEN:7400},**both)],y=2015),
 c("L2",[s(**both,**{W:True,NM:True,PEN:9500}),Q(age=40,**both,**{W:True,A:True})],beds=2,rent=7013.50,y=2015,fam={ANS:True}),
 c("L3",[s(**ill,**{PAST:True,PEN:7000})],beds=2),
 c("L3no",[s(**ill,**{PAST:True,CR:False,PEN:7000})],beds=2),
 c("L4",[Q(s(**ill,**both,**{PEN:8500}),age=24)],beds=2),
 c("L5_pay",[s(pip_m=57.45*52,**both,**{G:True,W:True,PAY:10000,H:15})],rent=10000,y=2016),
 # hand households
 c("H1",[s(pip_m=P,**{W:True,PEN:6500})],beds=2),
 c("H2",[s(**ill,**both,**{NM:True,PEN:12000}),{"age":40}],beds=1),
 c("H3",[s(**ill,**{NM:True,PEN:9500,PAST:True,CR:False}),{"age":40,CR:True}],beds=1),
 c("H4",[s(pip_m=P,**{PEN:11000}),{"age":40,A:True,W:True}],beds=1),
 c("H5",[s(**{NM:True,PEN:6000,A:True,W:True}),{"age":40,PAY:5000,H:10}],beds=2),
 c("H6",[s(**{A:True,W:True,PEN:6112.60})],beds=2,y=2026),
 c("H6p",[s(**{A:True,W:True,PEN:6112.61})],beds=2,y=2026),
 c("H7",[s(**{A:True,W:True,PEN:9000},**both)],beds=2,y=2026),
 c("H8",[s(pip_m=80.0*52,**{NM:True,W:True,PEN:10000}),{"age":40}],beds=1,y=2026),
 c("H9",[s(pip_m=80.0*52,**{G:True,W:True,PAY:10400,H:17},**no)],beds=1,y=2026),
 c("H10",[s(**{NM:True,PEN:13000,A:True,W:True},**both),{"age":40},{"age":5}],beds=2,y=2026),
 c("HP",[s(would_receive_aa_or_dla_care_but_for_hospital_stay=True,**{W:True,PEN:7800})]),
 c("PA",[Q(s(**ill,**both,**{PEN:14000}),age=72)],beds=2),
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
    # a family without any decision, alone and beside a home whose family answer is entered
    fa=("fa",[s(pip_m=P,**{G:True,"esa_contrib_use_assessed_award":True,"esa_contrib_assessed_conditions_met":True,"esa_contrib_assessed_support_group_weeks":52}),{"age":40,PEN:6000}],1,7000,2024,"LONDON",{})
    for v in (True,False):
        fb=("fb",[s(pip_m=P,**{PEN:6000}),{"age":40}],1,7000,2024,"LONDON",{ANS:v})
        out.append(f"MIX {v} alone {run([fa])} beside {run([fa,fb])}")
    r=random.Random(77)
    for y,n in ((2024,300),(2026,100)):
        hb,aa,inc=run(esa_homes(y,n,r))
        for tag,v in (("hb",hb),("aa",aa),("in",inc)):
            q="".join(code(z) for z in v)
            for k in range(0,len(q),360): out.append(f"E{y} {tag} {k//4} {q[k:k+360]}")
    raise AssertionError("\n".join("DIAG "+o for o in out))
