import pytest
from policyengine_uk import Simulation
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
I="gov.hmrc.income_tax.rates."
RF={"law":{},"uk0 22":{"uk[0].rate":.22},"uklim 30k":{"uk[1].threshold":30000},"scot1 21":{"scotland.rates[1].rate":.21},"scotlim 20k":{"scotland.rates[3].threshold":20000},"sav 22":{"savings.basic":.22},"div":{"dividends[0].rate":.1}}
def test_t():
    out=[]
    for y in (2015,2016):
        for r,ch in RF.items():
            cs=("SCOTLAND","ENGLAND")
            s=Simulation(situation={"people":{f"p{i}":{"age":{y:40},"employment_income":{y:42000},"employer_pension_contributions":{y:42000}} for i in (0,1)},"benunits":{f"b{i}":{"members":[f"p{i}"]} for i in (0,1)},"households":{f"h{i}":{"members":[f"p{i}"],"country":{y:c}} for i,c in enumerate(cs)}})
            for k,v in ch.items(): s.tax_benefit_system.parameters.get_child(I+k).update(period=str(y),value=v)
            s.tax_benefit_system.reset_parameter_caches(); s.reset_calculations()
            out.append(f"T {y} {r}: {s.calculate('personal_pension_contributions_tax',y)}")
    pytest.fail("\n".join(out),pytrace=False)
