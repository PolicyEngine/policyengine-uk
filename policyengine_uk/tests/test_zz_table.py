"""Throwaway: the issue's family, each way of entering pay and weeks."""
import numpy as np
import pytest
from policyengine_uk import Simulation

OUT = ["tax_credits_statutory_parental_pay", "tax_credits_current_year_income", "child_tax_credit", "targeted_childcare_entitlement", "household_net_income"]
CASES = {
    "week for 2023 only": ({2023: 180, 2024: 6840}, {2023: 1}, 15000),
    "38 weeks for 2024": ({2023: 180, 2024: 6840}, {2023: 1, 2024: 38}, 15000),
    "week for 2023 only, pay 20k": ({2023: 180, 2024: 6840}, {2023: 1}, 20000),
    "38 weeks for 2024, pay 20k": ({2023: 180, 2024: 6840}, {2023: 1, 2024: 38}, 20000),
    "low pay no weeks": ({2024: 4317.30}, {}, 15000),
    "low pay 39": ({2024: 4317.30}, {2024: 39}, 15000),
    "low pay both years, weeks 2023": ({2023: 4317.30, 2024: 4317.30}, {2023: 39}, 15000),
    "low pay carried": ({2023: 4317.30}, {2023: 39}, 15000),
    "carried, -1 entered": ({2023: 4317.30}, {2023: 39, 2024: -1}, 15000),
    "30 weeks then 2 of new": ({2023: 5400, 2024: 368.06}, {2023: 30}, 15000),
    "39 weeks then 20 flat": ({2023: 6726.72, 2024: 3680.60}, {2023: 39}, 15000),
}


def test_table():
    rows = []
    for name, (pay, weeks, wage) in CASES.items():
        y = 2024
        people = {
            "a": {"age": {y: 35}, "employment_income": {y: wage}, "hours_worked": {y: 0}, "child_tax_credit_reported": {y: 1}},
            "b": {"age": {y: 32}, "hours_worked": {y: 0}, "statutory_maternity_pay": pay, **({"statutory_maternity_pay_weeks": weeks} if weeks else {})},
            "c": {"age": {y: 2}, "date_of_birth": {y: 20220331}},
            "d": {"age": {y: 0}, "date_of_birth": {y: 20240405}},
        }
        m = list(people)
        sim = Simulation(situation={"people": people, "benunits": {"u": {"members": m, "would_claim_uc": {y: False}, "would_claim_CTC": {y: True}, "would_claim_WTC": {y: False}}}, "households": {"h": {"members": m, "region": {y: "LONDON"}, "tenure_type": {y: "OWNED_OUTRIGHT"}}}})
        rows.append(f"TBL {name}: " + " ".join(f"{float(np.asarray(sim.calculate(o, y)).sum()):.2f}" for o in OUT))
    pytest.fail("\n".join(rows), pytrace=False)
