import numpy as np, pytest
from policyengine_core.reforms import set_parameter
from policyengine_uk import Simulation
from policyengine_uk.model_api import Reform
from policyengine_uk.utils.scenario import Scenario
DSB = "gov.contrib.policyengine.disable_simulated_benefits"
NHS = "gov.dhsc.spending"
class own(Reform):
    def apply(self):
        self.parameters.get_child(DSB).update(value=True, period="year:2025:1")
WAYS = {"year": {DSB: {"2025": True}}, "jan": {DSB: {"2025-01-01": True}}, "month": {DSB: {"2025-01": True}}, "set": set_parameter(DSB, True, period="year:2025:1"), "class": own, "from_dict": Reform.from_dict({DSB: {"2025-01-01": True}})}
@pytest.mark.parametrize("before", [True, False])
@pytest.mark.parametrize("way", WAYS)
def test_dsb(way, before):
    sc = Scenario.from_reform(WAYS[way]); sc.applied_before_data_load = before
    s = {"people": {"a": {"age": {2025: 40}, "esa_income_reported": {2025: 3000}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}}
    n = len(Simulation(situation=s, scenario=sc).get_holder("esa_income").get_known_periods())
    assert n == (10 if before or way in ("year", "from_dict") else 0), n
@pytest.mark.parametrize("before", [True, False])
def test_nhs(before):
    s = {"people": {"a": {"age": {2025: 40}, "nhs_spending": {y: 1000 for y in (2025, 2026, 2027)}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}}
    b = Simulation(situation=s); v = b.tax_benefit_system.parameters.get_child(NHS)("2027-01-01")
    sc = Scenario.from_reform({NHS: {"2027-01-01": v + 10}}); sc.applied_before_data_load = before
    a = Simulation(situation=s, scenario=sc)
    assert (a.calculate("nhs_spending", 2027)[0] > 1000) == before
