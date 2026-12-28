"""Throwaway: 2021-22, a couple whose adopter's year was 2020-21."""

import pytest

from policyengine_uk import Simulation

Y = (2020, 2021)


def home(pay, profit, ages, region="LONDON"):
    every = lambda v: dict.fromkeys(Y, v)
    people = {
        "a": {"age": every(35), "self_employment_income": every(profit), "hours_worked": every(1820), "uc_is_adopter_in_first_year": {2020: True}},
        "b": {"age": every(33), "employment_income": every(pay), "hours_worked": every(1000)},
    }
    people |= {f"c{k}": {"age": {2020: a - 1, 2021: a}} for k, a in enumerate(ages)}
    s = Simulation(situation={
        "people": people,
        "benunits": {"u": {"members": list(people), "would_claim_uc": every(True)}},
        "households": {"h": {"members": list(people), "region": every(region)}},
    })
    return round(float(s.calculate("universal_credit", 2021).sum()), 2)


def test_taper():
    lines = [f"P {pay} {profit} {ages}: {home(pay, profit, ages)}" for pay, profit, ages in ((8000, 6000, [3]), (18000, 6000, [3]), (20000, 6000, [3, 3]), (18000, 7000, [3, 3]), (12000, 7000, [3]))]
    pytest.fail("\n".join(["taper", *lines]), pytrace=False)
