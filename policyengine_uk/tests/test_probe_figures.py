from policyengine_uk import Simulation
def sim(people,reform,Y=2026,ben=None):
    g={k:{"members":[k]} for k in people}
    b={k:dict(g[k],**{a:{Y:c} for a,c in (ben or {}).items()}) for k in g}
    return Simulation(situation={"people":{k:{"age":{Y:35},**{a:{Y:c} for a,c in v.items()}} for k,v in people.items()},"benunits":b,"households":g},reform={p:{"2015-01-01.2030-12-31":x} for p,x in reform.items()})
def go(l,f,Y,*v):
    o=[]
    for x in v:
        try: o.append(f"@F {l} {x} {[round(float(z),2) for z in f().calculate(x,Y)]}")
        except Exception as e: o.append(f"@F {l} {x} {type(e).__name__}")
    return o
def test_figures():
    o=[]
    R={"gov.hmrc.income_tax.rates.uk[0].rate":1}
    o+=go("gift120",lambda:sim({"a":{"employment_income":120000,"gift_aid":800},"b":{"employment_income":120000}},R),2026,"income_tax","adjusted_net_income","personal_allowance")
    o+=go("ucneg",lambda:sim({"a":{}},{"gov.dwp.universal_credit.means_test.capital.tariff_income.step":-250},2026,{"uc_assessable_capital":7000,"would_claim_uc":True}),2026,"uc_tariff_income","universal_credit")
    o+=go("pcneg",lambda:sim({"a":{"age":70}},{"gov.dwp.pension_credit.income.capital.tariff_income.step":-500},2026,{"pension_credit_assessable_capital":11000,"would_claim_pc":True}),2026,"pension_credit_deemed_income","pension_credit")
    D={"d":{"employment_income":30000,"is_full_year_category_a_director":True}}
    for u in (0,10000): o+=go(f"dir{u}",lambda:sim(D,{"gov.hmrc.national_insurance.class_1.directors.full_year_category_a_2022_23.employee_scale[2].threshold":u},2022),2022,"ni_class_1_employee_primary","ni_class_1_employee_additional")
    raise SystemError("\n".join(o))
