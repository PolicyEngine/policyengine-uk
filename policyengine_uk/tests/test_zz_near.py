import math, random
from decimal import Decimal as D
import numpy as np, pytest
from policyengine_uk import Simulation
CASES=[(2017,"PLAN_4","SCOTLAND",17775,25000,100000),(2020,"PLAN_4","SCOTLAND",19390,25000,100000),(2022,"PLAN_2","LONDON",27295,27295,100000),(2023,"PLAN_2","LONDON",27295,27295,150000),(2023,"PLAN_4","SCOTLAND",27660,27660,150000)]
def test_near():
    rows=[]
    for year,plan,region,T1,T0,limit in CASES:
        r=random.Random(year+len(plan+region)); people=[]; facts=[]
        for n in range(2000):
            delta=r.choice([-200,-30,-26,-25,-24,-10,-3,-2,-1,0,0,0,1,1,1,2,3,10,24,25,26,30,200]); total=limit*100+delta
            exp=r.choice([0,0,50002,r.randrange(1,249999),50000]); interest=r.randrange(100,990000); 
            ben=r.choice([0,0,r.randrange(1,900000)]); fuel=0
            if n%2: ben=r.randrange(4_000_000,7_500_000); fuel=r.randrange(1,1_300_000)
            pension=r.randrange(100,int((total-ben-fuel)*.6)) if r.random()<.6 else r.randrange(100,90000)
            pay=total-interest-pension-ben-fuel
            if n%5==0: interest-=interest%100; pension-=pension%100; exp-=exp%100; ben-=ben%100; fuel-=fuel%100; pay=(total-interest-pension-ben-fuel)
            if n%5==1 and ben: pension-=pension%100; interest-=interest%100; pay=(total-interest-pension-ben-fuel)
            people.append(dict(age={year:38},employment_income={year:pay/100},**{r.choice(["company_car_benefit","benefits_in_kind"]) if False else "company_car_benefit":{year:ben/100}},car_fuel_benefit={year:fuel/100},private_pension_income={year:pension/100},savings_interest_income={year:interest/100},employment_expenses={year:exp/100},student_loan_plan={year:plan})); facts.append((delta,exp,interest,pension,ben+fuel,pay))
        ids=[f"p{i}" for i in range(len(people))]
        s=Simulation(situation=dict(people=dict(zip(ids,people)),benunits={f"b{i}":dict(members=[i]) for i in ids},households={f"h{i}":dict(members=[i],region={year:region}) for i in ids}))
        got=np.asarray(s.calculate("student_loan_repayment",year),float); files=s.calculate("student_loan_repaid_through_tax_return",year)
        k=dict(year=year,plan=plan,ambiguous=0,same=0,over_missed=0,at_or_under_filed=0,whole_at_filed=0,further=0,worst=0.0)
        for (delta,exp,interest,pension,ben,pay),g,f in zip(facts,got,files):
            tot=pay+interest+pension+ben-exp; rep=pay+pension-exp+(interest if interest>200000 else 0); ret=max(0,.09*(rep/100-T1)); ret0=max(0,.09*(rep/100-T0)); payroll=12*math.floor(.09*max(0,(pay/100-T1)/12)+1e-9)
            should=(delta>0); law=max(ret,payroll) if should else payroll; main=ret0
            if bool(f)==should: k["same"]+=1
            elif should: k["over_missed"]+=1
            else:
                k["at_or_under_filed"]+=1; k["ambiguous"]+= pay>=13107200 and pay%100!=0; k["worst"]=min(k["worst"],delta)
                k["whole_at_filed"]+= all(x%100==0 for x in (interest,pension,ben,exp,pay))
            if abs(g-law)>abs(main-law)+.03: k["further"]+=1; rows.append((year,delta,exp,interest,pension,ben,pay,round(g,2),round(law,2),round(main,2)))
        rows.insert(0,k)
    pytest.fail("\n".join(str(x)[:390] for x in rows[:24]))
