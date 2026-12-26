import random
from datetime import date,timedelta
YEARS=list(range(2015,2031))
EDGE=["2001-02-28","2001-03-01","2006-03-22","2006-03-23","2017-03-31","2017-04-01","2018-03-31","2018-04-01","2019-03-31","2019-04-01","2020-03-31","2020-04-01","2025-03-31","2025-04-01"]
CO2=[-1,0,0,1,30,50,51,75,76,90,91,100,101,110,111,120,121,130,131,140,150,151,165,166,170,171,175,185,186,190,191,200,225,226,255,256,320]
def car(r,y):
    k=r.random()
    if k<.25: reg=r.choice(EDGE)
    elif k<.55:
        reg=(date(y,1,1)+timedelta(days=r.randrange(0,480))).isoformat()
    elif k<.85: reg=(date(max(y-8,1999),1,1)+timedelta(days=r.randrange(0,365*8))).isoformat()
    else: reg=(date(1985,1,1)+timedelta(days=r.randrange(0,365*32))).isoformat()
    fuel=r.choice(["PETROL","DIESEL_RDE2","DIESEL_NON_RDE2","ALTERNATIVE_FUEL","ELECTRIC"])
    co2=0 if fuel=="ELECTRIC" else r.choice(CO2)
    return dict(reg=reg,fuel=fuel,co2=co2,price=r.choice([0,25000,40000,40000.01,41000,50000,50001,65000]),cc=r.choice([0,998,1549,1550,2500]),exempt=r.random()<.05,taxi=r.random()<.12)
def homes(y,n=60):
    r=random.Random(77000+y); out=[]
    for h in range(n):
        ad=[]
        for a in range(r.choice([1,2,3,4])):
            ad.append(dict(age=r.choice([19,30,45,70]),pay=r.choice([0,9000,21000.5,60000]),loss=r.choice([0,0,0,3000]),car=car(r,y) if r.random()<.85 else None))
        out.append(dict(nation=["ENGLAND","SCOTLAND","WALES","NORTHERN_IRELAND"][h%4],adults=ad,kids=r.choice([0,0,1,2]),uc=r.random()<.3))
    return out
STD={2017:(130,140),2018:(130,140),2019:(135,145),2020:(140,150),2021:(145,155),2022:(155,165),2023:(170,180),2024:(180,190),2025:(195,195),2026:(200,200)}
HIGH={2017:(440,450),2018:(440,450),2019:(440,450),2020:(465,475),2021:(480,490),2022:(510,520),2023:(560,570),2024:(590,600),2025:(620,620),2026:(640,640)}
def law(c,y,V):
    if c is None or c["exempt"]: return 0
    reg=c["reg"]; Y,M=int(reg[:4]),int(reg[5:7]); nth=y-(Y-(M<4))
    if nth<0: return 0
    v=V[str(y)]; el=c["fuel"]=="ELECTRIC"; alt=c["fuel"]=="ALTERNATIVE_FUEL" and y<2025
    col=(lambda row:(row[2] or 0) if alt and len(row)==4 else row[-1])
    def table(t,g):
        for row in t:
            if g<=(row[1] if row[1] is not None else 1e9) and (g>row[0] or (g==0==row[0])): return col(row)
        return 0
    G=v["groups"]
    if reg<"2001-03-01":
        if el and y<2025: return 0
        return v["general"][1] if (c["cc"]<=1549 or el) else v["general"][0]
    g=c["co2"]
    if g<0: return None
    zero=el or g==0
    if reg<"2017-04-01":
        if y<2025 and (g<=100 or (nth==0 and g<=130)): return 0
        t=G[0] if (y in(2015,2016) and nth==0) else G[1 if y in(2015,2016) else 0]
        if reg<"2006-03-23": g=min(g,225)
        return table(t,g)
    if nth==0:
        if zero and y<2025: return 0
        t=G[2] if c["fuel"]=="DIESEL_NON_RDE2" and y>=2018 else G[1]
        return table(t,g)
    red,std=STD[y]; dear=c["price"]>40000 and nth<=5; taxi=c["taxi"] and y>=2019
    if y<2025 and zero:
        if y>=2020 or not dear: return 0
        return std if taxi else {2017:310,2018:310,2019:320}[y]
    if y>=2025 and zero: dear=c["price"]>(50000 if y==2026 else 40000) and nth<=5 and reg>="2025-04-01"
    if dear and not taxi: return HIGH[y][0 if alt else 1]
    return red if alt else std
import json
import pytest
from policyengine_uk import Simulation
H=["vehicle_excise_duty","household_net_income","household_tax","gov_tax","household_benefits","income_tax","universal_credit","pension_credit"]
def build(y,hs,has):
    pe,bu,ho={}, {}, {}
    for i,h in enumerate(hs):
        mem=[]; a1=[];a2=[]
        for k,a in enumerate(h["adults"]):
            n=f"h{i}a{k}"; mem.append(n); (a1 if k<2 else a2).append(n); c=a["car"]
            pe[n]={"age":{y:a["age"]},"employment_income":{y:a["pay"]},"trading_loss":{y:a["loss"]}}
            if c:
                pe[n].update({"car_first_registration_date":{y:c["reg"]},"car_co2_emissions":{y:c["co2"]},"car_fuel_type":{y:c["fuel"]},"car_list_price":{y:c["price"]},"car_engine_size":{y:c["cc"]},"car_is_ved_exempt":{y:c["exempt"]}})
                if has: pe[n]["car_is_qualifying_taxi"]={y:c["taxi"]}
        for k in range(h["kids"]):
            n=f"h{i}k{k}"; mem.append(n); a1.append(n); pe[n]={"age":{y:7+k}}
        bu[f"h{i}x"]={"members":a1,"would_claim_uc":{y:h["uc"]}}
        if a2: bu[f"h{i}y"]={"members":a2,"would_claim_uc":{y:h["uc"]}}
        ho[f"h{i}"]={"members":mem,"country":{y:h["nation"]}}
    return dict(people=pe,benunits=bu,households=ho)
def test_table():
    L=[]; V=Simulation(situation={"people":{"a":{"age":{2024:30}}}}).tax_benefit_system.variables
    for y in YEARS:
        s=Simulation(situation=build(y,homes(y),"car_is_qualifying_taxi" in V)); row={}
        row["car"]=[round(float(x),2) for x in s.calculate("car_vehicle_excise_duty",y)]
        for v in H:
            if v in V: row[v]=[round(float(x),2) for x in s.calculate(v,y,map_to="household")]
        L.append(f"ZZ {y} "+json.dumps(row,separators=(",",":")))
    pytest.fail("\n".join(L))
