import numpy as np, pytest, itertools
from policyengine_uk import Simulation

M="uc_benefit_cap_grace_period_months"; W="housing_benefit_benefit_cap_grace_period_weeks"

def fam(i, region, months=None, years=(2026,)):
    p={f"p{i}":{"age":{y:35 for y in years}, "is_disabled_for_benefits":{y:False for y in years}}}
    for k,a in enumerate((8,7,5)): p[f"c{i}_{k}"]={"age":{y:a for y in years}}
    m=list(p)
    b={"members":m,"would_claim_uc":{y:True for y in years}, "would_claim_child_benefit":{y:True for y in years}}
    if months is not None: b[M]={years[0]:months}
    h={"members":m,"region":{y:region for y in years},"rent":{y:6760 for y in years},"tenure_type":{y:"RENT_FROM_COUNCIL" for y in years},"bedrooms" if False else "num_bedrooms":{y:3 for y in years}}
    return p,b,h

def build(rows, years=(2026,)):
    P,B,H={}, {}, {}
    for i,(r,m) in enumerate(rows):
        p,b,h=fam(i,r,m,years); P.update(p); B[f"b{i}"]=b; H[f"h{i}"]=h
    return Simulation(situation={"people":P,"benunits":B,"households":H})

def test_show():
    rows=[(r,m) for r in ("NORTH_EAST","LONDON","SCOTLAND","WALES","NORTHERN_IRELAND") for m in (None,0,1,9,12,-2)]
    s=build(rows,(2026,2027))
    out=[]
    for y in (2026,2027):
        for v in ("universal_credit_pre_benefit_cap","child_benefit","benefit_cap_welfare_benefits","uc_benefit_cap_reduction","benefit_cap_reduction","universal_credit",M):
            out.append((y,v,np.round(s.calculate(v,y).values if hasattr(s.calculate(v,y),"values") else s.calculate(v,y),2).tolist()))
    c=s.clone(); out.append(("clone",c.calculate(M,2026).tolist()[:7],c.calculate("benefit_cap_reduction",2026).tolist()[:7]))
    raise AssertionError("\nE   SHOW ".join(map(str,out)))

def test_round_trip():
    s=build([("NORTH_EAST",9),("NORTH_EAST",None)],(2026,2027))
    d=s.to_input_dataframe()
    cols=[c for c in d.columns if "grace" in c]
    s2=Simulation(situation=None, dataset=None) if False else None
    raise AssertionError("\nE   SHOW cols %s %s"%(cols, d[cols].to_dict() if cols else None))

def test_dtype():
    s=build([("NORTH_EAST",9)],(2026,2027))
    raise AssertionError("SHOW %s %s"%(s.calculate(M,2026).dtype, s.calculate(M,2027).dtype))
