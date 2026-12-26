"""Throwaway: what the parent commit gives."""
import pytest
from policyengine_uk import Simulation
H=[(2025,dict(self_employment_income=35000,personal_pension_contributions=4000,student_loan_plan="PLAN_2")),
(2025,dict(self_employment_income=100000,personal_pension_contributions=60000,student_loan_plan="PLAN_1")),
(2025,dict(employment_income=40000,savings_interest_income=9000,student_loan_plan="PLAN_1")),
(2025,dict(employment_income=26000,private_pension_income=60000,student_loan_plan="PLAN_1")),
(2027,dict(employment_income=30000,student_loan_plan="PLAN_1")),
(2027,dict(employment_income=21120,student_loan_plan="POSTGRADUATE")),
(2026,dict(self_employment_income=30000,jsa_contrib_reported=-500,student_loan_plan="PLAN_5")),
(2026,dict(self_employment_income=30000,jsa_contrib_reported=-500,dividend_income=2100,student_loan_plan="PLAN_5")),
(2026,dict(employment_income=30000,employment_expenses=3000,student_loan_plan="PLAN_5")),
(2026,dict(employment_income=20000,self_employment_income=20000,personal_pension_contributions=4000,student_loan_plan="PLAN_5")),
(2026,dict(employment_income=30000,payroll_giving=1000,self_employment_income=10000,student_loan_plan="PLAN_5")),
(2029,dict(employment_income=30000,pension_contributions_via_salary_sacrifice=6000,student_loan_plan="PLAN_2")),
(2025,dict(employment_income=20000,property_income=60000,student_loan_plan="PLAN_2")),
(2026,dict(employment_income=30385,private_pension_income=60000,student_loan_plan="PLAN_2")),
(2026,dict(self_employment_income=35385,personal_pension_contributions=5000,student_loan_plan="PLAN_2"))]
def test_print():
    out=[]
    for y,p in H:
        s=Simulation(situation={"people":{"a":{"age":{y:38},**{k:{y:v} for k,v in p.items()}}},"benunits":{"b":{"members":["a"]}},"households":{"h":{"members":["a"],"region":{y:"LONDON"}}}})
        out.append(f"{y} {p} REPAY {s.calculate('student_loan_repayment',y)[0]:.2f} RATE {s.calculate('student_loan_interest_rate',y)[0]:.6f}")
    pytest.fail("\n"+"\n".join(out),pytrace=False)

def test_negative():
    import numpy as np
    def sim(v):
        p={"age":{2026:35},"self_employment_income":{2026:30000},"student_loan_plan":{2026:"PLAN_5"},"esa_contrib_reported":{2026:v}}
        return Simulation(situation={"people":{"a":p},"benunits":{"b":{"members":["a"]}},"households":{"h":{"members":["a"],"region":{2026:"NORTH_WEST"}}}})
    a,b=sim(0),sim(-500); out=[]
    for n in sorted(a.tax_benefit_system.variables):
        try: u,w=np.asarray(a.calculate(n,2026)),np.asarray(b.calculate(n,2026))
        except Exception as e: continue
        if (u.astype(str)!=w.astype(str)).any(): out.append(f"{n} {u[0]} {w[0]}")
    k=[ "; ".join(out[i:i+5]) for i in range(0,len(out),5)]
    for n in "taxable_employment_income taxable_pension_income taxable_social_security_income taxable_self_employment_income taxable_property_income taxable_savings_interest_income taxable_dividend_income taxable_miscellaneous_income state_pension carers_allowance trading_allowance_deduction net_income pension_contributions_relief".split(): k.append(f"{n} {a.calculate(n,2026)[0]} {b.calculate(n,2026)[0]}")
    pytest.fail("\n"+"\n".join(k),pytrace=False)
