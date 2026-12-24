import pytest

from policyengine_uk import Simulation


def test_body_and_mixed_people():
    y = 2025
    person = lambda b, **x: {"age": {y: 40}, "employment_income": {2025: 40_000, 2026: 40_000}, "student_loan_plan": {2025: "PLAN_2", 2026: "PLAN_2"}, "student_loan_balance": {y: b}, **x}
    s = Simulation(
        situation={
            "people": {"a": person(45_000), "b": person(900), "c": person(0), "d": person(-900), "e": person(900, student_loan_plan={2025: "PLAN_2", 2026: "NONE"})},
            "benunits": {n: {"members": [m]} for n, m in zip("vwxyz", "abcde")},
            "households": {"h": {"members": list("abcde"), "mortgage_debt": {y: 150_000}}},
        }
    )
    assert s.calculate("student_loan_balance", 2030)[0] == pytest.approx(53_480.34, abs=0.5)
    assert s.calculate("mortgage_debt", 2030)[0] == pytest.approx(178_267.81, abs=1)
    assert s.calculate("student_loan_repayment", 2025).tolist() == pytest.approx([1037.70, 900, 1037.70, 1037.70, 900], abs=0.05)
    assert s.calculate("student_loan_repayment", 2026).tolist() == pytest.approx([955.35, 936, 955.35, 955.35, 0], abs=0.05)


@pytest.mark.parametrize("region", ["SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_2020_gap_and_nations(region):
    s = Simulation(situation={
        "people": {"a": {"age": {2020: 40}, "student_loan_balance": {2020: 900}}},
        "benunits": {"b": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "region": {2020: region}}}})
    assert s.calculate("student_loan_balance", 2021)[0] == 900
    assert s.calculate("student_loan_balance", 2022)[0] == pytest.approx(900 * 1.10, abs=2)
