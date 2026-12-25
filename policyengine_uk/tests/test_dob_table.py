import pytest

from policyengine_uk import Simulation

CASES = {
    "child 5 in 2026, born 2020-12-01, so 5 on 6 October": (2026, 5, "2020-12-01"),
    "child 6 in 2026, born 2020-12-01": (2026, 6, "2020-12-01"),
    "adult 40 in 2026, born 1987-03-01, 39 on 6 October": (2026, 40, "1987-03-01"),
    "pensioner 67 in 2026, born 1959-01-01": (2026, 67, "1959-01-01"),
    "pensioner 70 in 2026, born 1956-05-01": (2026, 70, "1956-05-01"),
    "no birthday": (2026, 67, None),
}


def test_table():
    rows = []
    for name, (y, age, born) in CASES.items():
        for v in ["attendance_allowance", "state_pension", "child_benefit", "student_loan_repayment", "national_insurance", "household_net_income"]:
            p = {"adult": {"age": {y: 45}}, "x": {"age": {y: age}, **({"date_of_birth": {y: born}} if born else {})}}
            try:
                r = Simulation(situation={"people": p, "benunits": {"b": {"members": list(p)}}, "households": {"h": {"members": list(p)}}}).calculate(v, y).sum()
                rows.append((name, v, round(float(r), 2)))
            except Exception as e:
                rows.append((name, v, type(e).__name__, str(e)[:110]))
    raise AssertionError("\n" + "\n".join(map(str, rows)))
