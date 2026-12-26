"""Throwaway: compare the change with main's rule on made-up homes. Not for merging."""
import contextlib, hashlib, itertools
import pytest
from policyengine_uk import Simulation

ADD="additional_residential_property_purchased"; NON="non_residential_property_purchased"; MAIN="property_purchased"
GROSS="lifetime_isa_withdrawals"; ALLOC="lifetime_isa_withdrawals_towards_first_home"
SD="stamp_duty_land_tax"; ISA="lifetime_isa_withdrawal_charge"
VAL={MAIN:True,ADD:300_000,NON:400_000,GROSS:10_000,ALLOC:10_000}
ALT={MAIN:True,ADD:200_000,NON:200_000,GROSS:4_000,ALLOC:4_000}
CH={(MAIN,1):5000,(ADD,1):20000,(NON,1):9500,(GROSS,1):2500}
NEW=hasattr(Simulation,"_entered_for_its_year")

@contextlib.contextmanager
def as_main(on):
    if not (on and NEW):
        yield; return
    old=Simulation._entered_for_its_year
    Simulation._entered_for_its_year=lambda self,v: False
    try: yield
    finally: Simulation._entered_for_its_year=old

def homes(*entries, isa, fh=False, extra=None):
    s={"people":{},"benunits":{},"households":{}}
    for i,e in enumerate(entries):
        p={"age":{2023:35}}
        h={"members":[f"a{i}"],"region":{2023:"LONDON"},"rent":{2023:0},"main_residence_value":{y:300_000 for y in range(2023,2031)}}
        (p if isa else h).update(e)
        if fh:
            p.update({"lifetime_isa_first_time_buyer":{2023:True},"lifetime_isa_months_since_first_payment":{2023:24}})
            h.update({MAIN:{2025:True},"main_residential_property_purchased_is_first_home":{2025:True},"main_residential_property_purchased_with_mortgage":{2025:True},"main_residential_property_purchased_is_in_uk":{2025:True}})
        s["people"][f"a{i}"]=p; s["benunits"][f"b{i}"]={"members":[f"a{i}"]}; s["households"][f"h{i}"]=h
    return s

def run(s, outs, years, edits=()):
    try:
        sim=Simulation(situation=s)
        for n,p,v in edits: sim.set_input(n,p,v)
        return [[float(x).hex() if False else round(float(x),4) for o in outs for x in sim.calculate(o,y)] for y in years]
    except Exception as e:
        return "ERR "+type(e).__name__+" "+str(e)[:70].replace("\n"," ")

def both(s,outs,years,edits=()):
    with as_main(True): m=run(s,outs,years,edits)
    with as_main(False): c=run(s,outs,years,edits)
    return m,c

def finish(name,rows,mains):
    dig=hashlib.sha256(repr(mains).encode()).hexdigest()[:16]
    pytest.fail("\n".join([f"ZZ {name} new={NEW} main digest {dig} n={len(mains)}"]+[f"ZZ {name} {r}" for r in rows]),pytrace=False)

def test_named_savers():
    Y=(2024,2025,2026); rows=[]; mains=[]
    may={"2025-05":8000,"2025-08":2000}
    cases={
     "two dated, year before 10,000":homes({GROSS:{2024:10_000,**may}},isa=True),
     "dated first in the text":homes({GROSS:{**may,2024:10_000}},isa=True),
     "first home, all by month, year before same":homes({GROSS:{2024:10_000,**may},ALLOC:{2024:8000,"2025-05":8000}},isa=True,fh=True),
     "first home, gross by month, part by year":homes({GROSS:{2024:10_000,**may},ALLOC:{2025:8000}},isa=True,fh=True),
     "first home, alloc only by month":homes({GROSS:{2025:10_000},ALLOC:{2024:8000,"2025-05":8000}},isa=True,fh=True),
     "no year before":homes({GROSS:may},isa=True),
     "two savers in two homes":homes({GROSS:{2024:10_000,**may}},{GROSS:{2024:10_000}},isa=True),
     "every year by month":homes({GROSS:{"2024-06":10_000,"2025-06":10_000}},isa=True),
    }
    for k,s in cases.items():
        m,c=both(s,[ISA],Y); mains.append(m); rows.append(f"{k}: {Y} main {m} change {c}")
    finish("savers",rows,mains)

def test_second_not_entered():
    Y=(2025,2026,2027); rows=[]; mains=[]
    for n in (MAIN,ADD,NON,GROSS):
        o=ISA if n==GROSS else SD
        for lab,e in (("annual",{2025:VAL[n]}),("annual both",{2025:VAL[n],2026:VAL[n]}),("annual, then June",{2025:VAL[n],"2026-06":VAL[n]}),("June, then June",{"2025-06":VAL[n],"2026-06":VAL[n]}),("annual then cheaper June",{2025:VAL[n],"2026-06":ALT[n]}),("April 2 years",{"year:2025-04:2":VAL[n]}),("April 1 year",{"year:2025-04":VAL[n]}),("day",{"2025-06-15":VAL[n]}),("annual then day",{2025:VAL[n],"2026-06-15":VAL[n]})):
            m,c=both(homes({n:e},isa=n==GROSS),[o],Y); mains.append(m); rows.append(f"{n[:12]} {lab}: {Y} main {m} change {c}")
    finish("second",rows,mains)

DATED=["2026-06","2026-02","2026-12","2026-06-15","2026-01-20","day:2026-06-01:30","year:2026-04","month:2026-04:12","month:2026-04:3","year:2026-04:2","2026-01","month:2026-01:12"]
BESIDE=[None,2024,2025,2026,2027,"year:2024:2","year:2025:3","year:2026:3","2025-06","2026-03"]
@pytest.mark.parametrize("name",[MAIN,ADD,NON,GROSS,ALLOC])
def test_grid(name):
    Y=range(2024,2030); isa=name in(GROSS,ALLOC); outs=[name]+([ISA] if isa else [SD]); mains=[]; same=diff=0
    groups={}
    for d,b,place,order in itertools.product(DATED,BESIDE,("one","two"),(0,1)):
        if b is None and place=="one" and order: continue
        if b is None: e=[{name:{d:VAL[name]}}]+([{}] if place=="two" else []); 
        elif place=="one":
            it=[(str(b),ALT[name]),(d,VAL[name])]; e=[{name:dict(it[::-1] if order else it)}]
        else: e=[{name:{str(b):ALT[name]}},{name:{d:VAL[name]}}]
        if place=="two" and order: e=e[::-1]
        s=homes(*e,isa=isa)
        m,c=both(s,outs,Y); mains.append(m)
        if m==c: same+=1; continue
        diff+=1
        if isinstance(m,str) or isinstance(c,str): key=(place,"main "+(m[:60] if isinstance(m,str) else "value"),"change "+(c[:60] if isinstance(c,str) else "value"),d); 
        else:
            ys=[y for y,a,z in zip(Y,m,c) if a!=z]
            key=(place,"own year 2026" if 2026 in ys else "other years only")
            if 2026 in ys:
                key+=(str(b),f"main {m[2]} change {c[2]}")
        groups.setdefault(key,[]).append(d if len(key)<4 or key[1].startswith("own") else str(b))
    rows=[f"same {same} differ {diff}"]+[f"{k}: {len(v)} {sorted(set(v))[:12]}" for k,v in groups.items()]
    finish("grid "+name[:14]+("_h" if name==ALLOC else ""),rows,mains)
