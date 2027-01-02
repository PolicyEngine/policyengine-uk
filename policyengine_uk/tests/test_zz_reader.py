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

 c("K1_om",[s(**Q(ill,pip_m=80.0*52),**{PAST:True,PEN:11000})],beds=3,rent=10000,y=2026),
 c("K2_nogen",[s(pip_dl=108.55*52,**{W:True,A:True,NM:True},**both),{"age":40,PAY:12500,H:20}]),
 c("K2_ser",[s(pip_dl=108.55*52,**{A:True,NM:True},**both),{"age":40,PAY:12500,H:20}],region="SCOTLAND"),
 c("K3_ans",[s(**ill,**both,**{PEN:7000}),{"age":40,CR:True,PEN:7000}],beds=3,rent=10000,fam={ANS:True}),
 c("K4_13000",[s(pip_m=P,**{A:True,NM:True},**no),{"age":40,PAY:12000,H:20}],beds=2,rent=5500,fam={ANS:True}),
 c("K5_lcwonly",[s(pip_m=P,**{W:True,PEN:7000},**both)],beds=2),
 c("K6_25",[s(pip_m=77.05*52,**{G:True,W:True,PAY:10400,H:17},**no)],y=2025),
 c("W1",[s(pip_dl=108.55*52,**{W:True,A:True,G:True,NM:True,PEN:2000},**both),{"age":40,W:True,PAY:12500,H:20,**no}]),
 c("W1_nogen",[s(pip_dl=108.55*52,**{W:True,A:True,NM:True,PEN:2000},**both),{"age":40,W:True,PAY:12500,H:20,**no}]),
 c("W1_15h",[s(pip_dl=108.55*52,**{W:True,A:True,G:True,NM:True,PEN:2000},**both),{"age":40,W:True,PAY:12500,H:15,**no}]),
 c("W1_nodec",[s(pip_dl=108.55*52,**{W:True,A:True,G:True,NM:True,PEN:2000},**both),{"age":40,W:False,A:False,PAY:12500,H:20,**no}]),
 c("W1_wra",[s(pip_dl=108.55*52,**{W:True,A:True,G:True,NM:True,PEN:2000},**both),{"age":40,W:True,A:True,PAY:12500,H:20,**no}]),
 c("W2",[s(**ill,**both,**{G:True,NM:True,PEN:2000}),{"age":40,W:True,PAY:12500,H:20,**no}]),
 c("W2_sco",[s(**{W:True,A:True,NM:True,PEN:2000},adult_disability_payment=P,**both),{"age":40,W:True,PAY:12500,H:20,**no}],region="SCOTLAND"),
 c("W2_26",[s(pip_dl=114.6*52,**{W:True,A:True,G:True,NM:True,PEN:2000},**both),{"age":40,W:True,PAY:12500,H:20,**no}],y=2026),
 c("W3_2017",[s(pip_dl=83.1*52,**{W:True,A:True,G:True,NM:True,PEN:2000},**both),{"age":40,W:True,PAY:8000,H:20,PEN:2000,**no}],y=2017),
 c("U1_17",[Q(s(**{A:True,PEN:9000},**both),age=17)]),
 c("U1_lp17",[Q(s(**{A:True,PEN:9000},**both),age=17),{"age":0}],beds=2),
 c("U1_c17",[Q(s(**{A:True,NM:True,PEN:5000},**both),age=17.0),{"age":19,PEN:5000}]),
 c("U2_lcw15",[Q(s(**{W:True,PEN:6000},**both),age=22)],y=2015),
 c("U2_lcw24",[Q(s(**{W:True,PEN:6000},**both),age=22)]),
 c("U2_no24",[Q(s(**{A:True,PEN:6000},**no),age=22)]),
 c("U3_ans",[Q(s(**{A:True,PEN:8500},**both),age=24)],beds=2,fam={ANS:True}),
 c("U3_main",[Q(s(**{A:True,PEN:8500},**both),age=24)],beds=2,fam={"housing_benefit_has_main_phase_esa":True}),
 c("U3_ansno",[Q(s(**{A:True,PEN:8500,G:True},**both),age=24)],beds=2,fam={ANS:False}),
]

R=random.Random(75009)
PIPM={2015:57.45,2016:57.45,2017:58.0,2018:59.75,2019:61.2,2020:62.25,2021:62.55,2022:64.5,2023:71.0,2024:75.75,2025:77.05,2026:80.0}
PIPDL={2015:82.3,2016:82.3,2017:83.1,2018:85.6,2019:87.65,2020:89.15,2021:89.6,2022:92.4,2023:101.75,2024:108.55,2025:110.4,2026:114.6}
LAS=["WESTMINSTER","NEWHAM","MERTON","KINGSTON_UPON_THAMES","BARNET"]
def one(r,age,pd,young):
    a=dict(age=age,pipm=0,pipdl=0,gen=0,blind=0,dec=0,past=0,cred=0,pen=0,pay=0,se=0,hrs=0)
    if r.random()<.45: a['pipm']=1
    if r.random()<.2: a['pipdl']=1
    if (a['pipm'] or a['pipdl']) and r.random()<.5: a['gen']=1
    if r.random()<.1: a['blind']=1
    u=r.random(); a['dec']=0 if u>pd else (1 if u<pd*.4 else 2)
    if a['dec'] or r.random()<.25: a['past']=int(r.random()<.65); a['cred']=int(r.random()<.65)
    return a
def fam(y,r,pd=.65,pay=.45,kids=.15,young=.2,nd=0.,pcpl=.6):
    c=r.random()<pcpl
    ys=r.random()<young
    ad=[one(r,(r.choice([17,18,22,24,24,25]) if ys else r.choice([26,35,45,55])),pd,ys) for _ in range(1+c)]
    reg=r.choice(['LONDON','LONDON','WALES','SCOTLAND','NORTHERN_IRELAND'])
    target=r.uniform(3000,17000)
    if r.random()<pay:
        w=r.choice(ad); w['hrs']=r.choice([8,15,16,16,20,24,30]); v=r.choice([500,1040,4000,8000,10000,10400,12000,12500]); w['se' if r.random()<.1 else 'pay']=v; target-=v
    for a in ad: a['pen']=round(max(0,min(target/len(ad),12500-a['pay']-a['se'])),2)
    k=[]
    if r.random()<kids: k=r.choice([[2],[2,7],[5],[7,4]])
    n=int(r.random()<nd)
    sp=r.choice([0,0,1,2]); ans=None
    return dict(ad=ad,kids=k,named=r.choice([0,0,1,2]) if c else 0,region=reg,nd=n,spare=sp,beds=1+(1 if k else 0)+n+sp,rent=r.choice([5000,7000,8000,10000,12000]),ans=ans,main=None,
        ct=r.choice([1100,1500,2100]) if r.random()<.45 else 0,la=r.choice(LAS) if reg=='LONDON' else None,uc=0,esai=0)
batches=[]
def add(n,y,k,**o):
    f=[fam(y,R,**o) for _ in range(k)]; batches.append(dict(name=n,year=y,fam=f)); return f
for y,k in ((2015,220),(2016,220),(2017,220),(2018,120),(2019,60),(2020,60),(2021,60),(2022,60),(2023,120),(2024,700),(2025,120),(2026,260)):
    add(f"R{y}",y,k,nd=.2 if y==2024 else 0.)
add("Y2015",2015,80,young=1.,pcpl=.2); add("Y2024",2024,160,young=1.,pcpl=.2); add("Y2026",2026,80,young=1.,pcpl=.2)
for x in add("A2024",2024,260)+add("A2018",2018,80)+add("A2016",2016,80): x['ans']=int(R.random()<.6)
for y,k in ((2015,60),(2017,60),(2024,200),(2026,60)):
    for x in add(f"N{y}",y,k,pd=0.,young=.3):
        for a in x['ad']: a['dec']=None
for x in add("NA2024",2024,100,pd=0.):
    x['ans']=int(R.random()<.6)
    for a in x['ad']: a['dec']=None
for x in add("UC2024",2024,80): x['uc']=1
for y in (2019,2024):
    for x in add(f"EI{y}",y,60): x['esai']=1
add("K2024",2024,150,kids=1.)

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


def build(b):
    y=b["year"]; t=lambda d:{k:{y:v} for k,v in d.items()}
    P,B,H={}, {}, {}
    for i,f in enumerate(b["fam"]):
        m=[]
        for j,a in enumerate(f["ad"]):
            n=f"p{i}_{j}"; m.append(n)
            d=dict(age=a["age"],pip_m=a["pipm"]*PIPM[y]*52,pip_dl=a["pipdl"]*PIPDL[y]*52,is_disabled_for_benefits=bool(a["gen"]),is_blind=bool(a["blind"]),
                had_main_phase_esa_claim=bool(a["past"]),receives_limited_capability_for_work_credits=bool(a["cred"]),
                private_pension_income=a["pen"],employment_income=a["pay"],self_employment_income=a["se"],weekly_hours=a["hrs"],housing_benefit_reported=5200 if j==0 else 0,
                is_housing_benefit_claimant=f["named"]==j+1,esa_income_reported=(3000 if f["esai"] and j==0 else 0))
            if a["dec"] is not None:
                d["uc_limited_capability_for_work"]=a["dec"]>=1; d["uc_limited_capability_for_WRA"]=a["dec"]==2
            P[n]=t(d)
        for j,g in enumerate(f["kids"]):
            n=f"c{i}_{j}"; m.append(n); P[n]=t(dict(age=g))
        u=dict(is_married=len(f["ad"])==2,would_claim_uc=bool(f["uc"]),would_claim_IS=False,would_claim_housing_benefit=True,would_claim_council_tax_reduction=True)
        if f["ans"] is not None: u["housing_benefit_claimant_has_limited_capability_for_work"]=bool(f["ans"])
        B[f"b{i}"]={"members":list(m),**t(u)}
        if f["nd"]:
            P[f"n{i}"]=t(dict(age=33)); B[f"n{i}"]={"members":[f"n{i}"],**t(dict(is_married=False,would_claim_uc=False,would_claim_IS=False,would_claim_housing_benefit=False,would_claim_council_tax_reduction=False))}
            m=m+[f"n{i}"]
        h=dict(region=f["region"],tenure_type="RENT_FROM_COUNCIL",num_bedrooms=f["beds"],rent=f["rent"],council_tax=f["ct"])
        if f["la"]: h["local_authority"]=f["la"]
        H[f"h{i}"]={"members":m,**t(h)}
    return Simulation(situation=dict(people=P,benunits=B,households=H)),y


def test_all():
    out=["digest "+hashlib.sha1(json.dumps(batches,separators=(",",":")).encode()).hexdigest()[:10]]; L=[]
    h=lambda a:hashlib.sha1(np.asarray(a).tobytes()).hexdigest()[:8]
    for b in batches:
        s,y=build(b); own=s.calculate("housing_benefit_eligible",y); own=np.asarray(s.calculate("housing_benefit",y))
        ids=[k for k in range(len(own))]
        names=list(s.benefit_units.ids if hasattr(s,"benefit_units") else s.populations["benunit"].ids); pick=[q for q,z in enumerate(names) if str(z).startswith("b")]
        hb=own[pick]; aa=np.asarray(s.calculate("housing_benefit_applicable_amount",y))[pick]
        ctr=np.asarray(s.calculate("council_tax_reduction",y)); net=np.asarray(s.calculate("household_net_income",y)).astype(float)
        uc=np.asarray(s.calculate("universal_credit",y)); hhb=np.zeros(len(net)); 
        hhb=np.asarray(s.calculate("housing_benefit",y,map_to="household")).astype(float)
        L.append(f"{b['name']} hb {h(hb)} ctr {h(ctr)} n+ {int((ctr>0).sum())}/{len(ctr)} sum {ctr.sum():.2f} rest {np.sum(net-hhb):.0f} uc {h(uc)} {int((uc>0).sum())}")
        q="".join(code(x) for x in hb); out+= [f"{b['name']} hb {k//4} {q[k:k+372]}" for k in range(0,len(q),372)]
        if b["name"] in ("R2024","R2026","A2024","R2016"):
            q="".join(code(x) for x in aa); out+= [f"{b['name']} aa {k//4} {q[k:k+372]}" for k in range(0,len(q),372)]
    for k in range(0,len(L),3): out.append("META "+" | ".join(L[k:k+3]))
    for x in CASES:
        try: hb=run([x])[0][0]; v=f"{hb:.4f}"
        except Exception as e: v="STOP"+type(e).__name__
        if not out[-1].startswith("CASES") or len(out[-1])>340: out.append("CASES")
        out[-1]+=f" {x[0]}={v}"
    raise AssertionError("\n".join("DIAG "+o for o in out))
