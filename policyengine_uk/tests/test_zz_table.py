import pytest
from policyengine_uk import Simulation

def on(a=70): return {"age":a}
def rich(a=70): return {"age":a,"private_pension_income":30_000}
def w(p,x): return {**p,"winter_fuel_payment":x}

def test_table():
    H={}
    for n in range(1,8):
        for s in (0,1,2):
            if n+s<2: continue
            H[f"{n} credit {s} sharers, nothing entered",300*n+150*s,150*(n+s)]=[on()]*n+[rich()]*s
            H[f"{n} credit {s} sharers, 100 entered each",'-',150*(n+s)]=[w(on(),100)]*n+[w(rich(),100)]*s
    H["credit+sharer, 200 and 0",'-',300]=[w(on(),200),w(rich(),0)]
    H["2 credit, 200 and 0",'-',300]=[w(on(),200),w(on(),0)]
    H["200,100,omitted",'-',600]=[w(on(),200),w(rich(),100),rich()]
    H["200,100,100",'-',600]=[w(on(),200),w(rich(),100),w(rich(),100)]
    out=[]
    for year in (2021,2022,2023,2024):
        for (name,week,ended),people in H.items():
            P={f"p{i}":{k:{year:v} for k,v in p.items()} for i,p in enumerate(people)}
            sim=Simulation(situation={"people":P,"benunits":{f"b{i}":{"members":[f"p{i}"]} for i in range(len(people))},"households":{"h":{"members":list(P),"region":{year:"LONDON"}}}})
            pay=sim.calculate("cost_of_living_support_payment",year)[0]-sim.calculate("cost_of_living_means_tested_payment",year,map_to="household")[0]
            if year in (2022,2023) or pay: out.append(f"{year} | {name} | pays {pay:.0f} | law, credit in the week {week} | law, not in it {ended}")
    pytest.fail("TABLE\n"+"\n".join(out)+"\nEND")
