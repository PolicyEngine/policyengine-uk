from policyengine_uk import Simulation
import sys
sys.path.insert(0,"policyengine_uk/tests")
Y=2026
def sim(people,reform,married=False):
    n=list(people); g={"h":{"members":n}} if married else {k:{"members":[k]} for k in n}
    b={k:dict(v,is_married={Y:married}) for k,v in g.items()}
    return Simulation(situation={"people":{k:{"age":{Y:35},**{a:{Y:c} for a,c in v.items()}} for k,v in people.items()},"benunits":b,"households":g},reform={p:{"2015-01-01.2030-12-31":x} for p,x in reform.items()})
def test_figures():
    o=[]
    def add(l,s,*v):
        for x in v: o.append(f"@F {l} {x} {[round(float(z),2) for z in s.calculate(x,Y)]}")
    d={"a":{"employment_income":60000,"gift_aid":800},"b":{"employment_income":30000}}
    for r in (1,1.2): add(f"gift{r}",sim(d,{"gov.hmrc.income_tax.rates.uk[0].rate":r}),"gift_aid_grossed_up","income_tax")
    p={f"p{x}":{"employment_income":x} for x in (10000,30000,60000,100000)}
    N="gov.hmrc.national_insurance.class_1.employee_scale"
    add("uel0",sim(p,{N+"[2].threshold":0}),"ni_class_1_employee","ni_class_1_employee_primary","salary_sacrifice_pension_ni_employee")
    add("pt10m",sim(p,{N+"[1].threshold":10000000}),"ni_class_1_employee")
    s={f"p{x}":{"self_employment_income":x} for x in (10000,30000,60000)}
    add("upl0",sim(s,{"gov.hmrc.national_insurance.class_4.contribution_scale[2].threshold":0}),"ni_class_4_main","ni_class_4")
    raise SystemError("\n".join(o))
