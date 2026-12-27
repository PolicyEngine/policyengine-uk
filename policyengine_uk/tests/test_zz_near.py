import random
import numpy as np, pytest
from policyengine_uk import Simulation
def cut(r,total,n):
    c=sorted(r.randrange(0,total+1) for _ in range(n-1)); return [b-a for a,b in zip([0]+c,c+[total])]
def test_near():
    rows=[]
    for year,limit,kinds in ((2017,100_000,5),(2022,100_000,5),(2023,150_000,5),(2023,150_000,5),(2022,100_000,0),(2023,150_000,0)):
        r=random.Random(year*7+len(rows)); people=[]; facts=[]
        for n in range(2500):
            d=r.choice([-3,-2,-1,0,0,0,1,1,1,2,3]); k=r.randrange(kinds) if kinds else 5
            names=[["employment_income_before_lsr","salary_sacrifice_returned_to_income","private_pension_income"],["employment_income_before_lsr","statutory_sick_pay","statutory_maternity_pay","company_car_benefit","car_fuel_benefit","private_pension_income"],["employment_income_before_lsr","salary_sacrifice_returned_to_income","company_car_benefit","car_fuel_benefit","savings_interest_income","private_pension_income"],["state_pension","private_pension_income","dividend_income","widowed_parents_allowance"],["employment_income_before_lsr","salary_sacrifice_returned_to_income","savings_interest_income","other_investment_income","property_income"],["employment_income","benefits_in_kind","private_pension_income","miscellaneous_income"]][k]
            contrib=r.choice([0,r.randrange(1,3_000_000)]) if k in (0,2,4,5) else 0; giving=r.choice([0,0,r.randrange(1,300_000)]) if k!=3 else 0; exp=r.choice([0,0,r.randrange(1,249_999)]) if k!=3 else 0
            # total income before job expenses: income - contributions (with the returned sacrifice) - giving
            gross=limit*100+d+contrib+giving
            vals=cut(r,gross,len(names)); p=dict(zip(names,vals)); back=p.get("salary_sacrifice_returned_to_income",0)
            if back:
                p["private_pension_income"if"private_pension_income" in p else "savings_interest_income"]+=back
            pay=p.get("employment_income_before_lsr",p.get("employment_income",0))+back
            if k!=3 and pay+p.get("company_car_benefit",0)+p.get("car_fuel_benefit",0)+p.get("benefits_in_kind",0) < contrib+back+giving+exp: continue
            big=max(v for v in p.values())>=13_107_200
            age=38 if k!=3 else 70
            people.append({"age":{year:age},"student_loan_plan":{year:"PLAN_2"},"employee_pension_contributions_reported":{year:contrib/100},"payroll_giving":{year:giving/100},"employment_expenses":{year:exp/100},**{a:{year:v/100} for a,v in p.items()}}); facts.append((k,d,big,p,contrib,giving,exp))
        ids=[f"p{i}" for i in range(len(people))]
        s=Simulation(situation=dict(people=dict(zip(ids,people)),benunits={f"b{i}":dict(members=[i]) for i in ids},households={f"h{i}":dict(members=[i],region={year:"LONDON"}) for i in ids}))
        from policyengine_uk.utils.student_loan_interest import total_income_before_job_expenses_exceeds as f
        got=np.asarray(f(limit,s.persons,s.get_holder("age").get_known_periods()[0],s.tax_benefit_system.parameters))
        c={}
        for (k,d,big,p,contrib,giving,exp),g in zip(facts,got):
            w="same" if bool(g)==(d>0) else ("missed" if d>0 else "false"); c[(k,w,"big" if big else "")]=c.get((k,w,"big" if big else ""),0)+1
            if w!="same" and not big: rows.append((year,k,d,p,contrib,giving,exp))
        rows.insert(0,(year,len(people),sorted(c.items())))
    pytest.fail("\n".join(str(x)[:420] for x in rows[:26]),pytrace=False)
