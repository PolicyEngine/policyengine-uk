"""Throwaway: the payment itself entered."""
import pytest

from policyengine_uk import Simulation

P = "low_earners_pension_payment"


@pytest.mark.parametrize("entered, expected", [(None, 0), (142, 142)])
def test_the_payment_entered(entered, expected):
    y = 2025
    a = dict(age=45, employment_income=49_000, employee_pension_contributions=38_800, personal_pension_contributions=13_000, savings_interest_income=1_400)
    if entered is not None:
        a[P] = entered
    b = dict(age=45, employment_income=30_000)
    people = {n: {k: {y: v} for k, v in p.items()} for n, p in (("a", a), ("b", b))}
    s = Simulation(situation={"people": people, "benunits": {"u": {"members": ["a", "b"]}}, "households": {"h": {"members": ["a", "b"], "region": {y: "LONDON"}}}})
    assert s.calculate(P, y).tolist() == [expected, 0]
    base = s.calculate("household_market_income", y)[0]
    assert s.calculate("household_benefits", y)[0] == expected, base
