"""Throwaway: compare the change with main's rule on made-up homes. Not for merging."""
import contextlib, hashlib, itertools, time
T0=time.time()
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


def test_claims():
    rows=[]; mains=[]; Y=(2025,2026,2027,2028)
    def add(lab,s,o=(SD,),y=Y):
        m,c=both(s,list(o),y); mains.append(m); rows.append(f"{lab}: main {m} change {c}")
    for p in ("2026-01-01","day:2026-01-01","2026-01-15","2026-04-03","day:2026-06-01:30","year:2026-04-06","2026-06"):
        add("one home "+p,homes({ADD:{p:300_000}},isa=False))
    add("A 2026:3, B 2027",homes({ADD:{"year:2026:3":300_000}},{ADD:{2027:200_000}},isa=False))
    add("Jan and June",homes({ADD:{"2026-01":300_000,"2026-06":200_000}},isa=False))
    add("2-year April, 2026",homes({ADD:{"year:2026-04:2":300_000}},isa=False))
    add("2025 + June 2026, other home 2025 only",homes({ADD:{2025:300_000,"2026-06":300_000}},{ADD:{2025:200_000}},isa=False))
    add("each year by month 24-27",homes({ADD:{f"{y}-06":300_000 for y in range(2024,2028)}},isa=False))
    n=homes({ADD:{2024:300_000}},isa=False); n["households"]["h0"]["region"]={2023:"NORTHERN_IRELAND"}
    add("NI 2024",n,y=(2024,2025))
    for reg,o in (("SCOTLAND","land_and_buildings_transaction_tax"),("WALES","land_transaction_tax")):
        s=homes({ADD:{2025:300_000,"2026-06":300_000}},isa=False); s["households"]["h0"]["region"]={2023:reg}
        add(reg+" 2025 + June 2026",s,(o,"household_net_income"),(2025,2026))
    finish("claims",rows,mains)
