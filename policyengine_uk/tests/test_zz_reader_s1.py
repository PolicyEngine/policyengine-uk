"""Throwaway comparison by a reviewer. Made-up households only."""
import numpy as np
import pytest
from policyengine_uk import Simulation

Y = 2026
G, L, N = "student_grant_counted_for_benefits", "student_loan_counted_for_benefits", "uc_student_income_assessment_periods"
OUT = ["universal_credit", "council_tax_reduction_working_age_applicable_income", "simulated_council_tax_reduction_benunit", "council_tax_reduction_pensioner"]


def sim(people, units, home, year=Y, reform=None):
    f = lambda d: {k: {year: v} for k, v in d.items()}
    P = {k: f(v) for k, v in people.items()}
    B = {k: {"members": m, **f({"would_claim_uc": True, "claims_all_entitled_benefits": True, "uc_deduction_rate": 0, "uc_housing_costs_element": 0, **d})} for k, (m, d) in units.items()}
    H = {"h": {"members": list(people), **f({"savings": 0, "council_tax": 1800, **home})}}
    kw = {"reform": reform} if reform else {}
    return Simulation(situation={"people": P, "benunits": B, "households": H}, **kw)


def row(s, names=OUT, year=Y):
    return " ".join(f"{n[:22]}={np.round(np.array(s.calculate(n, year)).astype(float), 2).tolist()}" for n in names)


SC = {"country": "SCOTLAND", "region": "SCOTLAND"}
WA = {"country": "WALES", "region": "WALES"}


def lone(kids, home, year=Y, reform=None, unit=None, **a):
    ppl = {"a": {"age": 35, **a}, **{f"k{i}": {"age": k} for i, k in enumerate(kids)}}
    return sim(ppl, {"b": (list(ppl), unit or {})}, home, year, reform)


def test_one():
    o = []
    for y in (2021, 2022, 2026):
        for g in (0, 8746.08 + 1320 - .6, 13320):
            o.append(f"A SCOT {y} grant{g:.0f} " + row(lone([5], SC, y, **{G: g, N: 12}), year=y))
    o.append("A SCOT 2026 13320 noclaim " + row(lone([5], SC, unit={"would_claim_uc": False}, **{G: 13320, N: 12})))
    pytest.fail("\n".join(o))


def test_two():
    o = []
    for la in ("MERTON", "KINGSTON_UPON_THAMES", "NEWHAM", "WESTMINSTER"):
        for l in (0, 12990, 15000):
            o.append(f"B {la[:5]} loan{l} " + row(lone([5, 8], {"country": "ENGLAND", "region": "LONDON", "local_authority": la}, **{L: l}), ["universal_credit", "simulated_council_tax_reduction_benunit", "council_tax_reduction_applicable_income"]))
    pytest.fail("\n".join(o))


def nd(grant, claims=True, pay=13000, home=WA, **x):
    p = {"o": {"age": 58, "council_tax_benefit_reported": 100}, "w": {"age": 30, "employment_income": pay, "weekly_hours": 20, G: grant, N: 12, **x}, "c": {"age": 5}}
    return sim(p, {"b": (["o"], {}), "z": (["w", "c"], {"would_claim_uc": claims, "child_benefit": 1406.60})}, home)


def test_three():
    o = []
    for claims in (True, False):
        for g in (0, 1320, 1321, 8400):
            o.append(f"C WALES nondep claims{claims} grant{g} " + row(nd(g, claims), ["universal_credit", "council_tax_reduction_non_dep_deductions", "simulated_council_tax_reduction_benunit"]))
    o.append("C full-time " + row(nd(8400, True, is_in_full_time_education=True, current_education="TERTIARY"), ["universal_credit", "council_tax_reduction_non_dep_deductions"]))
    pytest.fail("\n".join(o))


def test_four():
    o = []
    m = "gov.dwp.universal_credit.means_test."
    for nm, r in (("base", None), ("disregard200", {m + "student_income_disregard": {"2026-01-01.2030-12-31": 200}}), ("taper40", {m + "reduction_rate": {"2026-01-01.2030-12-31": 0.4}})):
        o.append(f"D {nm} " + row(lone([5, 8], {"country": "ENGLAND"}, reform=r, employment_income=19500, **{G: 2600}), ["universal_credit", "uc_student_income", "uc_income_reduction"]))
    for l in (0, 14000):
        s = lone([3, 5], SC, employment_income=14000, would_claim_scp=True, **{L: l, N: 12})
        o.append(f"E SCP loan{l} " + row(s, ["universal_credit", "scottish_child_payment", "household_net_income"]))
    for l in (0, 20000):
        p = {"a": {"age": 70, "state_pension": 5000, "employment_income": 6000}, "b": {"age": 60, L: l, N: 12}}
        for la in ("MERTON", "OXFORD"):
            s = sim(p, {"b": (["a", "b"], {"is_married": True})}, {"country": "ENGLAND", "region": "LONDON" if la == "MERTON" else "SOUTH_EAST", "local_authority": la})
            o.append(f"F {la} loan{l} " + row(s, ["universal_credit", "council_tax_reduction_pensioner", "council_tax_reduction"]))
    pytest.fail("\n".join(o))
