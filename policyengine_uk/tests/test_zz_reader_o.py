import pytest
from policyengine_uk import Simulation, Scenario
PV="tax_credits_previous_year_income"
def sim(fams,y=2024,country="ENGLAND",has=True,scenario=None,extra=None):
    pe,bu={}, {}
    for j,(ads,kids,unit) in enumerate(fams):
        m=[]
        for k,a in enumerate(ads):
            n=f"f{j}a{k}"; m.append(n); pe[n]={"age":{y:35},"child_tax_credit_reported":{y:1},"working_tax_credit_reported":{y:1},**{q:{y:v} for q,v in a.items()}}
        for k,g in enumerate(kids):
            n=f"f{j}k{k}"; m.append(n); pe[n]={"months_since_last_birthday":{y:7},**{q:{y:v} for q,v in (g if isinstance(g,dict) else {"age":g}).items()}}
        u={q:{y:v} for q,v in unit.items() if has or q!=PV}
        for q in("would_claim_CTC","would_claim_WTC","would_claim_targeted_childcare","would_claim_extended_childcare"): u[q]={y:True}
        u["would_claim_uc"]={y:False}
        bu[f"f{j}"]={"members":m,**u}
    return Simulation(situation=dict(people=pe,benunits=bu,households={"h":{"members":list(pe),"country":{y:country}}}),scenario=scenario)
def test_table():
    L=[]; V=Simulation(situation={"people":{"a":{"age":{2024:30}}}}).tax_benefit_system.variables; has=PV in V
    def show(name,s,y=2024):
        r=[]
        for v in ["tax_credits_current_year_income","tax_credits_relevant_income","tax_credits_applicable_income","tax_credits","extended_childcare_entitlement"]:
            if v in V: r.append(f"{v.replace('tax_credits_','')}={[round(float(x),2) for x in s.calculate(v,y)]}")
        r.append(f"targeted={[round(float(x),2) for x in s.calculate('targeted_childcare_entitlement',y,map_to='benunit')]}")
        L.append("ZZ "+name+": "+" ".join(r))
    W=dict(hours_worked=1040)
    E=lambda p,**k:dict(employment_income=p,**W,**k)
    def go(name,*f,**k): show(name,sim(f,has=has,**k),k.get("y",2024))
    go("earlier finding: 13,750, gift 160, prev 17,500",([E(13750,gift_aid=160)],[2],{PV:17500}))
    go("same, no gift",([E(13750)],[2],{PV:17500}))
    go("same, no entry, gift",([E(13750,gift_aid=160)],[2],{}))
    go("16,300 pay, gift 160, no entry (WTC route)",([E(16300,gift_aid=160)],[2],{}))
    go("16,300 pay, gift 160, no hours (CTC route)",([dict(employment_income=16300,gift_aid=160,hours_worked=0)],[2],{}))
    go("15,000 pay, emp pension 700, pers pension 300, prev 17,500",([E(15000,employee_pension_contributions=700,personal_pension_contributions=300)],[2],{PV:17500}))
    go("same, no entry",([E(15000,employee_pension_contributions=700,personal_pension_contributions=300)],[2],{}))
    go("couple 20,000 + 6,000; gifts 80, 160; pensions 500, 250; prev 30,000",([E(20000,gift_aid=80,employee_pension_contributions=500),E(6000,gift_aid=160,personal_pension_contributions=250)],[8],{PV:30000}))
    go("child gives and saves",([E(20000)],[dict(age=16,current_education="UPPER_SECONDARY",gift_aid=400,personal_pension_contributions=1000,employment_income=2000)],{PV:26000}))
    go("deductions exceed income",([E(3000,gift_aid=4000,employee_pension_contributions=500)],[8],{PV:1000}))
    go("property loss 3,000, pay 20,000",([E(20000,property_income=-3000)],[8],{}))
    go("property loss 3,000, savings 1,000, pay 20,000, prev 20,000",([E(20000,property_income=-3000,savings_interest_income=1000)],[8],{PV:20000}))
    go("two families, entry for one",([E(24000)],[8],{PV:20000}),([E(24000,gift_aid=80)],[2],{}))
    go("two families, current income entered for one",([E(21000)],[2],{"tax_credits_current_year_income":21000}),([dict(employment_income=21000,hours_worked=0)],[2],{}))
    go("current income entered 15,000 CTC route, gift 160",([dict(employment_income=20000,gift_aid=160,hours_worked=0)],[2],{"tax_credits_current_year_income":15000}))
    go("2015 rise 5,000.01",([E(25000.01)],[8],{PV:20000}),y=2015)
    go("2016 rise 2,500 wales",([E(22500)],[8],{PV:20000}),y=2016,country="WALES")
    go("NI 2021 fall 2,500.01",([E(17499.99)],[8],{PV:20000}),y=2021,country="NORTHERN_IRELAND")
    go("2025",([E(20000,gift_aid=160)],[8],{PV:30000}),y=2025)
    ch={"gov.hmrc.income_tax.rates.uk[0].rate":{"2024":0.25}}
    if has: ch["gov.dwp.tax_credits.means_test.income_rise_disregard"]={"2024":10000}
    go("reform: rise 10,000 and basic rate 25%, gift 150",([E(29000,gift_aid=150)],[8],{PV:20000}),scenario=Scenario(parameter_changes=ch))
    pytest.fail("\n".join(L))
