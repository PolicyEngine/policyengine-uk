"""Throwaway table for a review: not for merging."""

import warnings

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation

IT, LR, GR = "income_tax", "loss_relief", "trade_loss_relief_against_general_income"
C4, UPA, TAD = "ni_class_4", "unused_personal_allowance", "trading_allowance_deduction"
SE, PAY, TL = "self_employment_income", "employment_income", "trading_loss"
REC, EPC, PPC = "self_employment_gross_receipts", "employee_pension_contributions", "personal_pension_contributions"
CLAIM = "trading_allowance_claim_status"


def ys(*v, start=2025):
    return {start + i: x for i, x in enumerate(v)}


def solo(**person):
    return {"p": {"age": {2015: 40}, **person}}


CASES = [
    ("body1 loss used once", solo(trading_loss={2025: 10000}, employment_income=ys(40000, 40000)), [(IT, 2025), (IT, 2026), (LR, 2026)], None),
    ("body2 loss 5k no pay then pay+profit", solo(trading_loss={2025: 5000}, employment_income=ys(0, 30000), self_employment_income=ys(0, 5000, 0)), [(LR, 2026), (IT, 2026), (LR, 2027)], None),
    ("body3 same, CLAIMANT", solo(trading_loss={2025: 5000}, employment_income=ys(0, 30000), self_employment_income=ys(0, 5000, 0), trading_allowance_claim_status={2026: "CLAIMANT"}), [(IT, 2026), (LR, 2027)], None),
    ("body3 same, allowance 3000", solo(trading_loss={2025: 5000}, employment_income=ys(0, 30000), self_employment_income=ys(0, 5000, 0), trading_allowance_claim_status={2026: "CLAIMANT"}), [(IT, 2026), (LR, 2027)], {"gov.hmrc.income_tax.allowances.trading_allowance": {"2026": 3000}}),
    ("doc class4", solo(trading_loss=ys(10000, 500, 0), self_employment_income=ys(0, 10000, 30000), self_employment_gross_receipts=ys(0, 10000, 33000)), [(TAD, 2026), (IT, 2026), (C4, 2026), ("ni_class_4_losses_carried_forward", 2026), (LR, 2027), (IT, 2027), ("ni_class_4_profits", 2027), (C4, 2027)], None),
    ("doc class4 without new loss", solo(trading_loss=ys(10000, 0, 0), self_employment_income=ys(0, 10000, 30000), self_employment_gross_receipts=ys(0, 10000, 33000)), [(TAD, 2026), ("ni_class_4_losses_carried_forward", 2026), (LR, 2027), (IT, 2027), (C4, 2027)], None),
    ("small profit in allowance keeps old loss", solo(trading_loss={2025: 5000}, self_employment_income=ys(0, 900, 0)), [(TAD, 2026), (LR, 2027)], None),
    ("unused PA: pay 10k net pay 1k", solo(employment_income={2025: 10000}, employee_pension_contributions={2025: 1000}), [(UPA, 2025), (IT, 2025)], None),
    ("unused PA: loss and net pay", solo(employment_income={2025: 50000}, employee_pension_contributions={2025: 15000}, trading_loss={2025: 50000}), [(GR, 2025), ("net_income", 2025), ("adjusted_net_income", 2025), (UPA, 2025), (IT, 2025), (LR, 2026), ("maintenance_loan_household_income", 2025), ("student_loan_repayment", 2025)], None),
    ("unused PA: PPC only", solo(employment_income={2025: 10000}, personal_pension_contributions={2025: 1000}), [(UPA, 2025)], None),
    ("unused PA: gift of shares 500", solo(employment_income={2025: 10000}, charitable_investment_gifts={2025: 500}), [(UPA, 2025), (IT, 2025)], None),
    ("unused PA: self-employed, employee contribution", solo(self_employment_income={2025: 10000}, employee_pension_contributions={2025: 1000}), [(UPA, 2025)], None),
    ("unused PA: age 76", {"p": {"age": {2025: 76}, "employment_income": {2025: 10000}, "employee_pension_contributions": {2025: 1000}}}, [(UPA, 2025)], None),
    ("negative loss -10", solo(employment_income={2026: 40000}, trading_loss={2026: -10}), [(IT, 2026), (GR, 2026)], None),
    ("negative loss -2000, tax", solo(employment_income={2026: 40000}, trading_loss={2026: -2000}), [(IT, 2026), ("market_income", 2026), ("household_net_income", 2026)], None),
    ("negative opening -500", solo(employment_income={2026: 40000}, self_employment_income={2026: 5000}, loss_relief={2026: -500}), [(IT, 2026)], None),
    ("over cap 25%", solo(employment_income=ys(300000, 0), trading_loss={2025: 200000}, self_employment_income=ys(0, 40000)), [(GR, 2025), (LR, 2026), (IT, 2026)], None),
    ("net pay above pay, loss", solo(employment_income={2025: 2000}, employee_pension_contributions={2025: 3000}, trading_loss={2025: 10000}, savings_interest_income={2025: 4000}), [(GR, 2025), (IT, 2025), (LR, 2026)], None),
    ("Scotland loss 2017", solo(employment_income={2017: 20000, 2018: 20000}, trading_loss={2017: 30000}, self_employment_income={2017: 0, 2018: 12000}), [(LR, 2018), (IT, 2018)], None),
    ("two people, one opening", {"p": {"age": {2025: 40}, "loss_relief": {2026: 7000}}, "q": {"age": {2025: 40}, "trading_loss": {2025: 10000}}}, [(LR, 2026)], None),
    ("two people, year:2025 then 2025", {"p": {"age": {2025: 40}, "trading_loss": {"year:2025": 7000}}, "q": {"age": {2025: 40}, "trading_loss": {2025: 3000}}}, [(LR, 2026)], None),
    ("two people, 2025 then year:2025", {"p": {"age": {2025: 40}, "trading_loss": {2025: 7000}}, "q": {"age": {2025: 40}, "trading_loss": {"year:2025": 3000}}}, [(TL, 2025)], None),
    ("month", solo(trading_loss={"2025-01": 7000}), [(TL, 2025)], None),
    ("no period", solo(trading_loss=7000, employment_income=40000), [(IT, 2025), (IT, 2026), (TL, 2026)], None),
]


def test_cases():
    rows = []
    for label, people, wanted, reform in CASES:
        homes = {f"h{n}": {"members": [n], "region": {2015: "SCOTLAND" if "Scotland" in label else "LONDON"}} for n in people}
        try:
            with warnings.catch_warnings(record=True) as told:
                warnings.simplefilter("always")
                sim = Simulation(situation={"people": people, "benunits": {f"b{n}": {"members": [n]} for n in people}, "households": homes}, reform=reform)
                got = [f"{v[:28]} {y}=" + "/".join(f"{x:.2f}" for x in np.asarray(sim.calculate(v, y), float)) for v, y in wanted]
            rows.append(f"CASE {label}: " + "; ".join(got) + "".join(f" WARN {w.message}"[:90] for w in told if "loss_relief" in str(w.message)))
        except Exception as error:
            rows.append(f"CASE {label}: {type(error).__name__} {str(error)[:230]}")
    from policyengine_uk.data import UKSingleYearDataset

    ids = np.arange(1, 4)
    data = UKSingleYearDataset(
        person=pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": 40, "trading_loss": [5000.0, 10000.0, 0.0], "employment_income": [0.0, 2000.0, 10000.0], "employee_pension_contributions": [0.0, 1000.0, 1000.0]}),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame({"household_id": ids, "household_weight": 1.0, "region": "LONDON", "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0}),
        fiscal_year=2024,
    )
    sim = Microsimulation(dataset=data)
    for y in (2024, 2025, 2032, 2033):
        rows.append(f"CASE data {y}: " + "; ".join(f"{v[:12]} {[round(float(x), 2) for x in np.asarray(sim.calculate(v, y))]}" for v in (TL, LR, GR, UPA, IT)))
    pytest.fail("\n".join(row[k : k + 370] for row in rows for k in range(0, len(row), 370)), pytrace=False)
