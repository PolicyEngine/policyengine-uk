import pytest
from policyengine_uk import Simulation

A = "gov.dwp.universal_credit.standard_allowance.amount."


def run(b, reform=None, people=None, household=None, year=2025):
    people = people or {"a": {"age": {year: 30}}}
    kw = {"reform": reform} if reform else {}
    s = Simulation(situation={"people": people, "benunits": {"b": {"members": list(people), "uc_has_deduction": {year: True}, "uc_deduction_combination": {year: "ADVANCE_ONLY"}, **{k: {year: v} for k, v in b.items()}}}, "households": {"h": {"members": list(people), **{k: {year: v} for k, v in (household or {}).items()}}}}, **kw)
    return [round(float(s.calculate(v, year)[0]), 3) for v in ("uc_deductions", "universal_credit")]


def test_show():
    out = []
    y = 2025
    family = {f"c{i}": {"age": {y: a}} for i, a in enumerate((13, 11, 9, 7))}
    couple = {"p": {"age": {y: 35}, "is_claimant_or_partner": {y: True}, "child_tax_credit_reported": {y: 3000}}, "q": {"age": {y: 33}, "is_claimant_or_partner": {y: True}}, **family}
    home = {"rent": 30_000, "tenure_type": "RENT_FROM_COUNCIL", "region": "LONDON"}
    base = {"would_claim_uc": False, "would_claim_uc_at_legacy_closure": True}
    up = lambda x: {A + "COUPLE_OLD": {"2025": x}}
    for adv, rate in ((1200, 0.15), (600, 0.30), (3000, 0.15), (600, 0.08)):
        b = {**base, "uc_advance_repayment_amount": adv, "uc_latent_deduction_rate": rate}
        out.append(f"advance {adv} rate {rate}: before {run(b, None, couple, home)} 688.10 {run(b, up(688.10), couple, home)} 690.91 {run(b, up(690.91), couple, home)}")
    b = {"would_claim_uc": True, "universal_credit_pre_benefit_cap": 100, "uc_advance_repayment_amount": 600, "uc_latent_deduction_rate": 0.30}
    out.append(f"award of 100: {run(b)} {run(b, {A + 'SINGLE_OLD': {'2025': 440}})}")
    pytest.fail("\n".join(out))
