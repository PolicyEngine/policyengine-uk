import itertools, random
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.utils import pip as P

def sim(people, region="LONDON", years=range(2015,2031)):
    names=list(people)
    return Simulation(situation={
      "people":{n:{"age":{y:40 for y in years},**d} for n,d in people.items()},
      "benunits":{f"b{n}":{"members":[n]} for n in names},
      "households":{f"h{n}":{"members":[n],"region":{y:region for y in years}} for n in names}})

def test_reviewer_table():
    out=[]
    for region in ("LONDON","SCOTLAND","NORTHERN_IRELAND"):
        for comp,act in (("dl","pip_dl_communicating_verbally"),("m","pip_m_moving_around")):
            for y in (None,2025,2026,2027):
                b={} if y is None else {f"pip_{comp}_category":{y:"STANDARD"}}
                s=sim({"a":{act:{2026:"E"}},"b":b},region)
                var=(f"pip_{comp}" if region!="SCOTLAND" else f"adult_disability_payment_{'daily_living' if comp=='dl' else 'mobility'}")
                try: v=[round(float(x),2) for x in s.calculate(var,2026)]
                except Exception as e: v=[repr(e)[:80]]
                out.append((region,comp,y,v,list(s.calculate(f"pip_{comp}_activity_points",2026)),[round(float(x),2) for x in s.calculate("household_benefits",2026)]))
    raise AssertionError("\nE   SHOW ".join(map(str,out)))

def test_years():
    out=[]
    for region in ("LONDON","SCOTLAND","WALES","NORTHERN_IRELAND"):
        for y in range(2015,2031):
            s=sim({"a":{"pip_dl_preparing_food":{y:"E"},"pip_dl_washing_and_bathing":{y:"E"},"pip_dl_managing_therapy":{y:"B"}},"b":{}},region)
            out.append((region,y,list(map(str,s.calculate("pip_dl_category",y))),[round(float(x),2) for x in s.calculate("household_benefits",y)]))
    raise AssertionError("\nE   SHOW ".join(map(str,out)))

def spec(comp, ev, year, sched):
    """independent rule for one person when nobody else has a category"""
    pass

def test_random_against_independent_rule():
    rng=random.Random(5)
    pts={"pip_dl_preparing_food":dict(zip("ABCDEF",(0,2,2,2,4,8))),"pip_dl_washing_and_bathing":dict(zip("ABCDEFG",(0,2,2,2,3,4,8))),"pip_dl_communicating_verbally":dict(zip("ABCDE",(0,2,4,8,12)))}
    ys=(2024,2025,2026)
    for trial in range(25):
        people={}; catyears=set()
        for i in range(12):
            d={}
            for v,t in pts.items():
                for y in ys:
                    if rng.random()<.3: d.setdefault(v,{})[y]=rng.choice(list(t))
            for y in ys:
                if rng.random()<.2: d.setdefault("pip_dl_points",{})[y]=rng.choice([0,7,8,11,12])
            if trial%2 and rng.random()<.2:
                y=rng.choice(ys); d.setdefault("pip_dl_category",{})[y]=rng.choice(["STANDARD","ENHANCED","NONE"])
            catyears|=set(d.get("pip_dl_category",{})); people[f"p{i}"]=d
        region=rng.choice(["LONDON","SCOTLAND"])
        s=sim(people,region,years=ys)
        got=list(s.calculate("pip_dl_category",2026))
        for (n,d),gc in zip(people.items(),got):
            best=None  # (year, rank, category)
            band=lambda p: "ENHANCED" if p>=12 else "STANDARD" if p>=8 else "NONE"
            latest={}
            dy=None
            for y in ys:
                for v in pts:
                    if y in d.get(v,{}): latest[v]=pts[v][d[v][y]]; dy=y
            c=[]
            if dy: c.append((dy,0,band(sum(latest.values()))))
            for y,p in d.get("pip_dl_points",{}).items(): c.append((y,1,band(p)))
            for y in catyears: c.append((y,2,d.get("pip_dl_category",{}).get(y,"NONE")))
            exp=max(c)[2] if c else "NONE"
            assert str(gc)==exp,(trial,region,n,d,catyears,gc,exp)
