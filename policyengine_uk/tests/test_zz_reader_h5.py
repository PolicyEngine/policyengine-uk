import pytest

from policyengine_uk.tests.test_housing_benefit_reported_capital_properties import parents_and_son

Y = 2026


def test_figures():
    L = []
    s = parents_and_son(20000, {"parents": 20000, "son": 0}, pension=9000)
    s.set_input("benunit_reported_capital", Y, [16000, 0])
    for v in ("housing_benefit_applicable_amount", "housing_benefit_applicable_income", "housing_benefit_non_dep_deductions"):
        L.append(f"{v} {s.calculate(v, Y).tolist()}")
    s = parents_and_son(25000, {"son": 9000}, lifetime_isa_balance=12000)
    L.append(f"uc_assessable_capital {s.calculate('uc_assessable_capital', Y).tolist()}")
    s = parents_and_son(20000, {"parents": 20000, "son": 0}, pension=9000, weekly_hours=40, hours_worked=2080)
    L.append(f"nondep 40h {s.calculate('housing_benefit_non_dep_deductions', Y).tolist()}")
    pytest.fail("\n".join(L))
