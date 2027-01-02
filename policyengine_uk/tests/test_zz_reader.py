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
def adult(y,age,**k):
    d=dict(age=age,pipm=0,pipdl=0,gen=0,blind=0,dec=0,past=0,cred=0,pen=0,pay=0,hrs=0,cared=0); d.update(k); return d
def rnd_adult(y,r,prob_dec):
    a=adult(y,r.choice([23,24,30,35,45,55]) if r.random()<.25 else r.choice([30,38,45,55]))
    if r.random()<.5:
        a['pipm']=1
    if r.random()<.2: a['pipdl']=1
    if (a['pipm'] or a['pipdl']) and r.random()<.5: a['gen']=1
    if r.random()<.12: a['blind']=1
    u=r.random()
    a['dec']=0 if u>prob_dec else (1 if u<prob_dec*.35 else 2)
    if a['dec'] or r.random()<.2:
        a['past']=int(r.random()<.6); a['cred']=int(r.random()<.65)
    return a
def rnd_family(y,r,prob_dec=.65,pay=.35,kids=.15):
    couple=r.random()<.6
    ad=[rnd_adult(y,r,prob_dec) for _ in range(1+couple)]
    region=r.choice(['LONDON','WALES','SCOTLAND','NORTHERN_IRELAND'])
    ni=region=='NORTHERN_IRELAND'
    target=r.uniform(3500,16000)
    if r.random()<pay and not ni:
        w=r.choice(ad); w['hrs']=r.choice([8,15,16,20,24,30]); w['pay']=r.choice([4000,6000,8000,9000,10000,11000,12000])
        target-=w['pay']
    for a in ad:
        a['pen']=round(max(0,min(target/len(ad),12000-a['pay'])),2)
    kid=[]
    if r.random()<kids: kid=r.choice([[2],[2,7],[5],[7,4]])
    need=1+(1 if kid else 0)
    spare=0 if (ni and y<2018) else r.choice([0,0,1,2])
    return dict(ad=ad,kids=kid,named=r.choice([0,0,1,2]) if couple else 0,region=region,beds=need+spare,spare=spare,rent=r.choice([5000,6500,7000,8000,10000]),ans=None,main=None)
batches=[]
for y,n in [(2024,700),(2026,350),(2017,250),(2018,200),(2020,150),(2022,150),(2023,150),(2025,150),(2015,150),(2016,100)]:
    batches.append(dict(name=f'R{y}',year=y,fam=[rnd_family(y,R) for _ in range(n)]))
# no decision entered at all
for y,n in [(2015,80),(2017,80),(2024,250),(2026,150)]:
    f=[rnd_family(y,R,prob_dec=0) for _ in range(n)]
    for x in f:
        for a in x['ad']: a['dec']=None
    batches.append(dict(name=f'N{y}',year=y,fam=f))
# family answer entered for everybody
for y,n in [(2024,300),(2018,100)]:
    f=[rnd_family(y,R) for _ in range(n)]
    for x in f: x['ans']=int(R.random()<.5)
    batches.append(dict(name=f'A{y}',year=y,fam=f))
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
                private_pension_income=a["pen"],employment_income=a["pay"],weekly_hours=a["hrs"],housing_benefit_reported=5200 if j==0 else 0,
                is_housing_benefit_claimant=f["named"]==j+1)
            if a["dec"] is not None:
                d["uc_limited_capability_for_work"]=a["dec"]>=1; d["uc_limited_capability_for_WRA"]=a["dec"]==2
            P[n]=t(d)
        for j,g in enumerate(f["kids"]):
            n=f"c{i}_{j}"; m.append(n); P[n]=t(dict(age=g))
        u=dict(is_married=len(f["ad"])==2,would_claim_uc=False,would_claim_IS=False,would_claim_housing_benefit=True,would_claim_council_tax_reduction=True)
        if f["ans"] is not None: u["housing_benefit_claimant_has_limited_capability_for_work"]=bool(f["ans"])
        if f["main"] is not None: u["housing_benefit_has_main_phase_esa"]=bool(f["main"])
        B[f"b{i}"]={"members":m,**t(u)}
        H[f"h{i}"]={"members":m,**t(dict(region=f["region"],tenure_type="RENT_FROM_COUNCIL",num_bedrooms=f["beds"],rent=f["rent"]))}
    return Simulation(situation=dict(people=P,benunits=B,households=H)),y


def test_all():
    out=[]; out.append("digest "+hashlib.sha1(json.dumps(batches,separators=(",",":")).encode()).hexdigest()[:10])
    for b in batches:
        s,y=build(b)
        hb=np.asarray(s.calculate("housing_benefit",y)); aa=np.asarray(s.calculate("housing_benefit_applicable_amount",y))
        ctr=np.asarray(s.calculate("council_tax_reduction",y)); net=np.asarray(s.calculate("household_net_income",y))
        h=lambda a:hashlib.sha1(np.asarray(a).tobytes()).hexdigest()[:12]
        out.append(f"{b['name']} # hb {h(hb)} aa {h(aa)} ctr {h(ctr)} other {h(np.round(net-hb,1))} sumother {float(np.sum(net.astype(float)-hb)):.1f} n {len(hb)}")
        for tag,v in (("hb",hb),("aa",aa)):
            q="".join(code(x) for x in v)
            for k in range(0,len(q),360): out.append(f"{b['name']} {tag} {k//4} {q[k:k+360]}")
    raise AssertionError("\n".join("DIAG "+o for o in out))
