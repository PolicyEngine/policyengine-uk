"""Throwaway table for a review: not for merging."""

import numpy as np
import pytest

from policyengine_uk import Simulation

Y = 2026


def family(loss, net_pay, other=30000, pay=30000):
    people = {
        "ann": {"age": {Y: 48}, "employment_income": {Y: pay}, "employee_pension_contributions": {Y: net_pay}, "trading_loss": {Y: loss}, "student_loan_plan": {Y: "PLAN_1"}},
        "bob": {"age": {Y: 48}, "employment_income": {Y: other}},
        "kid": {"age": {Y: 19}, "current_education": {Y: "TERTIARY"}},
    }
    return {
        "people": people,
        "benunits": {"a": {"members": ["ann", "bob"]}, "b": {"members": ["kid"]}},
        "households": {"h": {"members": list(people), "region": {Y: "NORTH_EAST"}}},
    }


def test_cases():
    rows = []
    for loss, net_pay in ((0, 0), (0, 10000), (30000, 0), (30000, 10000), (15000, 10000), (5000, 1500)):
        sim = Simulation(situation=family(loss, net_pay))
        get = lambda v: [round(float(x), 2) for x in np.asarray(sim.calculate(v, Y), float)]
        rows.append(f"CASE loss {loss} net pay {net_pay}: assessed {get('maintenance_loan_household_income')} loan {get('maintenance_loan')} tax {get('income_tax')} net {get('net_income')} ani {get('adjusted_net_income')} student repay {get('student_loan_repayment')} hh {get('household_net_income')}")
    # The Class 4 election: which choice leaves more for later years.
    for receipts, new in ((10000, 500), (900, 300), (20700, 1500)):
        profit = {10000: 10000, 900: 800, 20700: 20000}[receipts]
        for taken in (None, True):
            person = {"age": {2025: 40}, "trading_loss": {2025: 30000, 2026: new, 2027: 0}, "self_employment_income": {2025: 0, 2026: profit, 2027: 30000}, "self_employment_gross_receipts": {2025: 0, 2026: receipts, 2027: 40000}}
            if taken:
                person["trading_allowance_deduction"] = {2025: 0, 2026: min(profit, 1000 - (receipts - profit)), 2027: 0}
            sim = Simulation(situation={"people": {"p": person}})
            one = lambda v, y: round(float(sim.calculate(v, y)[0]), 2)
            rows.append(f"CASE election receipts {receipts} new loss {new} allowance {'entered' if taken else 'chosen by model'}: deduction {one('trading_allowance_deduction', 2026)} opening 2027 {one('loss_relief', 2027)} class4 bf {one('ni_class_4_losses_brought_forward', 2027)} tax 2027 {one('income_tax', 2027)} class4 2027 {one('ni_class_4', 2027)}")
    pytest.fail("\n".join(row[k : k + 370] for row in rows for k in range(0, len(row), 370)), pytrace=False)
