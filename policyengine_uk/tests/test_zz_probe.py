import pytest
from policyengine_core.reforms import Reform
from policyengine_core.periods import instant
from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils.scenario import Scenario
from policyengine_uk.utils.parameters import REMOVED_PARAMETERS

LP="gov.dwp.housing_benefit.means_test.income_disregard.lone_parent"
S="housing_benefit_special_earnings_disregard"
T="housing_benefit_applicable_income_disregard"
SIT={"people":{"p":{"age":{2025:40},"weekly_hours":{2025:16.4}},"c":{"age":{2025:5}}},
 "benunits":{"b":{"members":["p","c"],"housing_benefit_net_earnings":{2025:10400},"housing_benefit_on_passporting_benefit":{2025:False}}},
 "households":{"h":{"members":["p","c"]}}}

@pytest.fixture(scope="module", autouse=True)
def reuse():
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("policyengine_uk.simulation.CountryTaxBenefitSystem", system.clone); yield

class Bad(Reform):
    def apply(self):
        self.modify_parameters(lambda p: (p.get_child(LP).update(start=instant("2025-01-01"), stop=instant("2025-12-31"), value=40), p)[1])

@pytest.mark.parametrize("path", sorted(REMOVED_PARAMETERS))
@pytest.mark.parametrize("form", ["dict","from_dict","tuple","class_tuple","scenario","scenario_core","scalar","empty"])
def test_atomic(path, form):
    s=Simulation(situation=SIT); assert s.calculate(S,2025)[0]==1300
    v={LP:{"2025":40}}; r={path:{"2025":40}}
    def go():
        if form=="dict": s.apply_reform({**v,**r})
        elif form=="from_dict": s.apply_reform(Reform.from_dict({**v,**r}))
        elif form=="tuple": s.apply_reform((v,(Reform.from_dict(r),)))
        elif form=="class_tuple": s.apply_reform((Bad,r))
        elif form=="scenario": Scenario(parameter_changes={LP:40,path:40}).apply(s)
        elif form=="scenario_core": Scenario.from_reform(Reform.from_dict({**v,**r})).apply(s)
        elif form=="scalar": s.apply_reform({**v,path:40})
        elif form=="empty": s.apply_reform({**v,path:{}})
    with pytest.raises(ValueError, match="has been removed"): go()
    assert s.tax_benefit_system.parameters.get_child(LP)("2025")==25
    s.drop_computed_arrays(); assert s.calculate(S,2025)[0]==1300
    assert s.tax_benefit_system.simulation is s

def test_household():
    s=Simulation(situation=SIT); assert round(float(s.calculate(T,2025)[0]),2)==2189.20
    s=Simulation(situation=SIT, reform={LP:{"2025":40}}); assert round(float(s.calculate(T,2025)[0]),2)==2969.20
    s=Simulation(situation=SIT); s.apply_reform({LP:{"2025":40}}); s.drop_computed_arrays(); assert round(float(s.calculate(T,2025)[0]),2)==2969.20
    s=Simulation(situation=SIT); s.apply_reform((Bad,{"gov.dwp.JSA.contrib.pension_disregard":{"2025":60}})); s.drop_computed_arrays(); assert s.calculate(S,2025)[0]==2080
    s.apply_reform({}); s.apply_reform(())

def test_messages():
    p="gov.dwp.universal_credit.rollout_rate"
    out=[]
    for r in ({p:{}}, {p:{"2025":1},"gov.dwp.ESA.income.earn_disregard":{}}):
        for f in (lambda s: s.apply_reform(r), lambda s: Scenario.from_reform(Reform.from_dict(r)).apply(s), lambda s: Scenario.from_reform(r).apply(s)):
            s=Simulation(situation=SIT)
            try: f(s); out.append("NONE")
            except ValueError as e: out.append(str(e))
    raise AssertionError("\nE   SHOW ".join(out))

def test_constructor_and_system():
    from policyengine_uk import CountryTaxBenefitSystem
    p="gov.dwp.ESA.income.earn_disregard"
    for r in ({LP:{"2025":40},p:{"2025":40}}, Reform.from_dict({LP:{"2025":40},p:{"2025":40}}), (Bad,{p:{}})):
        with pytest.raises(ValueError, match="has been removed"): Simulation(situation=SIT, reform=r)
    for ok in ({LP:{"2025":40}}, Reform.from_dict({LP:{"2025-01-01.2025-12-31":40}}), Bad, (Bad,{LP:{"2025":40}})):
        s=Simulation(situation=SIT); s.tax_benefit_system.apply_reform_set(ok)
        assert s.tax_benefit_system.parameters.get_child(LP)("2025")==40
