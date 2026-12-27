from policyengine_uk import Simulation
def test_show():
    y=2024; out=[]
    for a,b,age,pay in ((16.3,7.7,2,7500),(16.5,7.5,2,7500),(16.3,7.7,3,0)):
        s=Simulation(situation={"people":{"a":{"age":{y:40},"weekly_hours":{y:a},"employment_income":{y:pay},"working_tax_credit_reported":{y:3000},"child_tax_credit_reported":{y:3000}},"b":{"age":{y:40},"weekly_hours":{y:b},"employment_income":{y:pay}},"c":{"age":{y:age}}},"benunits":{"f":{"members":["a","b","c"],"would_claim_uc":{y:False},"would_claim_pc":{y:False}}},"households":{"h":{"members":["a","b","c"],"region":{y:"LONDON"}}}})
        out.append((a,age,[round(float(s.calculate(v,y).sum()),2) for v in ("working_tax_credit","child_tax_credit","targeted_childcare_entitlement","universal_childcare_entitlement","household_net_income")]))
    print("PLACE",out); assert False,out
