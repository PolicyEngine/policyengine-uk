import time
import pytest
from policyengine_core.reforms import Reform, set_parameter
from policyengine_uk import Simulation
from policyengine_uk.tests.test_removed_unread_benefit_disregard_parameters import (
    DIRECTIONS, LONE_PARENT, SITUATION, STANDARD, TOTAL, VALID,
    assert_refused_without_change,
)
from policyengine_uk.utils.scenario import Scenario

REMOVED = "gov.dwp.ESA.income.earn_disregard"

@pytest.fixture(scope="module")
def baseline():
    return Simulation(situation=SITUATION)

def test_dated_reads(baseline):
    at = baseline.tax_benefit_system.parameters("2025")
    for path in DIRECTIONS:
        node = at
        for part in path.split("."):
            node = getattr(node, part)
        assert type(node).__name__ == "ParameterNodeAtInstant" and not node._children, path
    male = at.gov.dwp.state_pension.age.male
    assert set(male._children) == {"age", "born_before"}

def test_core_apply_is_unchecked(baseline):
    s = baseline.clone()
    with pytest.raises(ValueError, match="has been removed"):
        Reform.from_dict({**VALID, REMOVED: {"2025": 40}}).apply(s.tax_benefit_system)
    assert s.tax_benefit_system.parameters.get_child(LONE_PARENT)("2025") == 40

def test_core_constructor_leaves_the_system(baseline):
    s = baseline.clone()
    with pytest.raises(ValueError, match="has been removed"):
        Reform.from_dict({**VALID, REMOVED: {"2025": 40}})(s.tax_benefit_system)
    assert s.tax_benefit_system.parameters.get_child(LONE_PARENT)("2025") == 25

def test_subclass_and_replaced_attribute(baseline):
    def subclass(s, removed):
        class Named(Reform.from_dict({**VALID, **removed})):
            name = "x"
        s.apply_reform(Named)
    assert_refused_without_change(baseline, subclass)
    def replaced(s, removed):
        r = Reform.from_dict(VALID)
        r.parameter_values = dict(removed)
        Scenario.from_reform((VALID, r)).apply(s)
    assert_refused_without_change(baseline, replaced)

def test_scenario_sum_and_parameter_object(baseline):
    def summed(s, removed):
        (Scenario(parameter_changes={LONE_PARENT: 40}) + Scenario(parameter_changes=removed)).apply(s)
    assert_refused_without_change(baseline, summed)
    s = baseline.clone()
    p = s.tax_benefit_system.parameters.get_child(LONE_PARENT)
    s.apply_reform((set_parameter(p, 40, period="2025"),))
    assert s.calculate(STANDARD, 2025)[0] == 2080

def test_yields(baseline):
    for v in ["housing_benefit", "universal_credit", "income_tax", "national_insurance", "housing_benefit_applicable_amount", "housing_benefit_applicable_income", STANDARD, TOTAL]:
        x = baseline.calculate(v, 2025)
        print("PROBE", v, x)
    r = Simulation(situation=SITUATION, reform={LONE_PARENT: {"2025": 40}})
    print("PROBE reform", r.calculate("housing_benefit", 2025), r.calculate(STANDARD, 2025), r.calculate(TOTAL, 2025))
    t = time.time(); s = baseline.clone(); print("PROBE clone", time.time() - t)
    assert False, "show the prints"
