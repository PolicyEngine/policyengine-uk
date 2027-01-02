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
CASES=[
 c("W4",[s(pip_m=P,**{NM:True},**AW),{"age":40,W:True,PAY:12500,H:20,**no}]),
 c("W4_min",[s(**{NM:True},**AW),{"age":40,W:True,PAY:12500,H:20}]),
 c("W4_nodec",[s(**{NM:True},**AW),{"age":40,PAY:12500,H:20}]),
 c("W4_wra",[s(**{NM:True},**AW),{"age":40,A:True,PAY:12500,H:20}]),
 c("W4_un",[s(**AW),{"age":40,W:True,PAY:12500,H:20}]),
 c("W4_26",[s(**{NM:True},**AW),{"age":40,W:True,PAY:12500,H:20}],y=2026),
 c("W4_18",[s(**{NM:True},**AW),{"age":40,W:True,PAY:11000,H:20}],y=2018),
 c("W4_15h",[s(**{NM:True},**AW),{"age":40,W:True,PAY:12500,H:15}]),
 c("W4_sp",[s(**{NM:True},**AW),{"age":40,W:True,PAY:12500,H:20}],beds=2),
 c("W4_rep",[s(esa_contrib_reported=7186.4,**{NM:True}),{"age":40,W:True,PAY:12500,H:20}]),
 c("W4_repnodec",[s(esa_contrib_reported=7186.4,**{NM:True}),{"age":40,PAY:12500,H:20}]),
 c("W5_own",[s(**ill,**both,**{NM:True,PEN:2000}),{"age":40,W:True,PAY:12500,H:20,**both}]),
 c("W5_plain",[s(**ill,**both,**{NM:True,PEN:2000}),{"age":40,W:True,PAY:12500,H:20}]),
 c("V1_17c",[Q(s(**{A:True,NM:True,PEN:5000},**both),age=17),{"age":17,PEN:5000}],fam={"is_couple":True}),
 c("V2_lp17b",[Q(s(**{A:True,PEN:9000},**both),age=17,is_claimant_or_partner=True),{"age":0,"is_claimant_or_partner":False}],beds=4),
 c("V3_lp17lcw15",[Q(s(**{W:True,PEN:6000},**both),age=17),{"age":0}],beds=2,y=2015),
 c("V4_24aw",[Q(s(esa_contrib_use_assessed_award=True,esa_contrib_assessed_conditions_met=True,esa_contrib_assessed_assessment_phase_weeks=13,esa_contrib_assessed_support_group_weeks=39,**{A:True,PEN:4000}),age=24)]),
 c("V5_fam0",[Q(s(**{A:True,PEN:8500},**both),age=24)],beds=3,rent=10000,fam={ANS:True}),
 c("V6_24pay",[Q(s(**{A:True,PAY:10400,H:16},**both),age=24)],beds=2),
 c("V7_24_16",[Q(s(**{W:True,PAY:8000,H:20},**both),age=24)],beds=2,y=2016),
]

PIPM={2015:57.45,2016:57.45,2017:58.0,2018:59.75,2019:61.2,2020:62.25,2021:62.55,2022:64.5,2023:71.0,2024:75.75,2025:77.05,2026:80.0}
PIPDL={2015:82.3,2016:82.3,2017:83.1,2018:85.6,2019:87.65,2020:89.15,2021:89.6,2022:92.4,2023:101.75,2024:108.55,2025:110.4,2026:114.6}
R=random.Random(31)
S52="esa_contrib_assessed_support_group_weeks"; W52="esa_contrib_assessed_work_related_group_weeks"
def esa_pay(y,n):
    o=[]
    for _ in range(n):
        ad=[]
        for j in (0,1):
            a={"age":45 if j==0 else 40,"housing_benefit_reported":5200 if j==0 else 0,"pip_m":PIPM[y]*52*(R.random()<.35),G:False,PAST:False,CR:False,NM:False,PEN:0.,PAY:0.,H:0,
               "esa_contrib_use_assessed_award":False,"esa_contrib_assessed_conditions_met":False,W52:0,S52:0}
            d=R.choice([0,1,1,2]); a[W]=d>=1; a[A]=d==2; ad.append(a)
        k=R.randrange(2); e=ad[k]; w=ad[1-k]; e["esa_contrib_use_assessed_award"]=True; e["esa_contrib_assessed_conditions_met"]=True; e[PEN]=float(R.choice([0,2000,4400]))
        if R.random()<.6: e[S52]=52
        else: e[W52]=52; e[A]=False
        w[PAY]=float(R.choice([8000,10000,12000,12500])); w[H]=R.choice([10,15,16,20,24,30])
        q=R.choice([0,1,2])
        if q: ad[q-1][NM]=True
        sp=R.choice([0,0,1,2]); o.append(("E",ad,1+sp,R.choice([5000,7000,10000]),y,R.choice(["LONDON","WALES","SCOTLAND"]),{}))
    return o
def old(y,n):
    o=[]
    for _ in range(n):
        ad=[]
        for j in range(R.choice([1,2])):
            a={"age":R.choice([60,64,67,70,76]),"housing_benefit_reported":5200 if j==0 else 0,"pip_m":PIPM[y]*52*(R.random()<.4),PAST:R.random()<.6,CR:R.random()<.6,NM:False,PEN:float(R.choice([3000,6000,9000,12000])),PAY:0.,H:0}
            d=R.choice([0,1,2,2]); a[W]=d>=1; a[A]=d==2; ad.append(a)
        sp=R.choice([0,1,2]); o.append(("O",ad,1+sp,R.choice([5000,7000,10000]),y,R.choice(["LONDON","WALES","SCOTLAND"]),{}))
    return o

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


def uc_homes(batch,y,sa):
    t=lambda d:{k:{y:v} for k,v in d.items()}; PP,B,HH={}, {}, {}
    for i,(name,ad,beds,rent,_,region,fam) in enumerate(batch):
        m=[]
        for j,a in enumerate(ad): PP[f"p{i}_{j}"]=t({**a,"housing_benefit_reported":0}); m.append(f"p{i}_{j}")
        B[f"b{i}"]={"members":m,**t(dict(is_married=len(ad)==2,would_claim_uc=True,would_claim_IS=False,would_claim_housing_benefit=True))}
        HH[f"h{i}"]={"members":m,**t(dict(region=region,tenure_type="RENT_FROM_COUNCIL",num_bedrooms=beds,rent=rent,council_tax=1500,**({sa:True} if sa else {})))}
    sim=Simulation(situation=dict(people=PP,benunits=B,households=HH))
    return [[float(x) for x in np.asarray(sim.calculate(v,y))] for v in ("universal_credit","housing_benefit","council_tax_reduction","household_net_income")]


def test_all():
    out=["CASES"]
    for x in CASES:
        try: v=f"{run([x])[0][0]:.4f}"
        except Exception as e: v="STOP"+type(e).__name__+str(e)[-60:].replace(" ","_")
        if len(out[-1])>330: out.append("CASES")
        out[-1]+=f" {x[0]}={v}"
    for y,n in ((2024,300),(2018,120),(2026,120)):
        hb,aa,inc=run(esa_pay(y,n))
        for tag,v in (("hb",hb),("aa",aa),("in",inc)):
            q="".join(code(z) for z in v); out+=[f"P{y} {tag} {k//4} {q[k:k+372]}" for k in range(0,len(q),372)]
    hb,aa,inc=run(old(2024,200))
    for tag,v in (("hb",hb),("aa",aa)):
        q="".join(code(z) for z in v); out+=[f"O2024 {tag} {k//4} {q[k:k+372]}" for k in range(0,len(q),372)]
    for sa in (None,"in_specified_accommodation"):
        for y in (2024,2026):
            try:
                r=uc_homes(esa_homes_uc(y,80),y,sa); out.append(f"UC {sa} {y} ucpos {sum(z>0 for z in r[0])} hbpos {sum(z>0 for z in r[1])} ctrpos {sum(z>0 for z in r[2])} sums "+" ".join(f"{sum(z):.2f}" for z in r))
            except Exception as e: out.append(f"UC {sa} {y} STOP {type(e).__name__} {str(e)[-120:]}")
    raise AssertionError("\n".join("DIAG "+o for o in out))


def esa_homes_uc(y,n): return [h for h in old(y,0)]+[("U",[dict(a,age=40) for a in x[1]],*x[2:]) for x in old(y,n)]
