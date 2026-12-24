import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.tests.test_helpers_b import (
    JSA_FACTS, JSA_WEEKS, _core_file, _observation, _two_people, _with_person_facts,
)


def test_core_10_then_26_on_main(tmp_path):
    base = _with_person_facts(_observation(2025, JSA_WEEKS, 10), JSA_FACTS)
    s = Simulation(dataset=_core_file(tmp_path / "a.h5", base, {(JSA_WEEKS, 2026): [26]}))
    assert s.calculate("jsa_contrib", 2026).item() == pytest.approx(955.50, abs=0.01)


def test_reset_10_then_26_on_main():
    d = UKMultiYearDataset(datasets=[
        _with_person_facts(_observation(y, JSA_WEEKS, w), JSA_FACTS) for y, w in ((2025, 10), (2026, 26))])
    d.reset_uprating()
    assert Simulation(dataset=d).calculate("jsa_contrib", 2026).item() == pytest.approx(955.50, abs=0.01)


def test_bsp_export_on_main():
    base = _two_people(bsp_add_calculated_award=True, bsp_higher_instalments=0,
        bsp_standard_instalments=[3, 0], bsp_instalments_received_before_year=0)
    s = Simulation(dataset=base)
    e = UKSingleYearDataset.from_simulation(s, 2026)
    assert Simulation(dataset=e).calculate("bsp_calculated", 2026).tolist() == [300, 0]


def test_2010_on_main():
    with pytest.raises(Exception, match="labour_supply_responses"):
        Simulation(situation={"people": {"a": {"age": {2010: 30}, "employment_income": {2010: 20_000}}},
            "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}}).calculate("plan_2_interest_rate", 2010)
