"""Throwaway look at a few made-up homes."""
import pytest
from policyengine_uk import Simulation
L, G, N = "student_loan_counted_for_benefits", "student_grant_counted_for_benefits", "uc_student_income_assessment_periods"
def home(year, place, adults, kids=(5,), housing=0, claim=True, tax=1800):
    P = {f"a{i}": dict(a) for i, a in enumerate(adults)}
    P.update({f"k{i}": {"age": k} for i, k in enumerate(kids)})
    c, la = place
    hh = {"country": c, "region": "LONDON" if la else c, "council_tax": tax, "savings": 0}
    if la: hh["local_authority"] = la
    y = lambda d: {k: {year: v} for k, v in d.items()}
    return Simulation(situation={"people": {k: y(v) for k, v in P.items()},
        "benunits": {"b": {"members": list(P), **y({"would_claim_uc": claim, "claims_all_entitled_benefits": True, "uc_housing_costs_element": housing, "uc_deduction_rate": 0, "is_married": len(adults) == 2})}},
        "households": {"h": {"members": list(P), **y(hh)}}})
W, S = ("WALES", None), ("SCOTLAND", None)
la = lambda n: ("ENGLAND", n)
one = lambda **k: [{"age": 35, "council_tax_benefit_reported": 100, **k}]
CASES = {
 "scot grant ended": (2026, S, one(**{G: 13320, N: 12})),
 "wales grant ended": (2026, W, one(**{G: 13320, N: 12})),
 "wales loan ended": (2026, W, one(**{L: 13320, N: 12})),
 "wales loan 9 noclaim": (2026, W, one(**{L: 13320}), (5,), 0, False),
 "wales none noclaim": (2026, W, one(), (5,), 0, False),
 "wales loan wpa": (2026, W, one(**{L: 13320, N: 12, "widowed_parents_allowance": 1040})),
 "scot21 loan ended": (2021, S, one(**{L: 13320, N: 12})),
 "scot21 grant ended": (2021, S, one(**{G: 13320, N: 12})),
 "scot21 award": (2021, S, one(**{G: 2600, N: 12})),
 "scot noclaim": (2026, S, one(**{G: 13320, N: 9}), (5,), 0, False),
 "scot 1430": (2026, S, one(**{G: 1430, N: 12}), (5,), 0, False),
 "scot 1431": (2026, S, one(**{G: 1431, N: 12}), (5,), 0, False),
 "scot loan+rent grant": (2026, S, one(**{L: 12000, G: 1320, N: 12})),
 "scot 16384.61": (2026, S, one(**{G: 16384.61, N: 12}), (5,), 6318.60),
 "scot 16384.62": (2026, S, one(**{G: 16384.62, N: 12}), (5,), 6318.60),
 **{f"{c[:6]} loan ended": (2026, la(c), one(**{L: 13320, N: 12})) for c in ("MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER")},
 "NEWHAM grant ended": (2026, la("NEWHAM"), one(**{G: 13320, N: 12})),
 "NEWHAM none noclaim": (2026, la("NEWHAM"), one(), (5,), 0, False),
 "NEWHAM award": (2026, la("NEWHAM"), one(**{G: 2600})),
 "OXFORD ended": (2026, la("OXFORD"), one(**{L: 13320, N: 12})),
 "LONDON other": (2026, la("CAMDEN"), one(**{L: 13320, N: 12})),
}
@pytest.mark.parametrize("name", CASES)
def test_probe(name):
    c = CASES[name]; s = home(*c); y = c[0]
    g = lambda v: round(float(s.calculate(v, y)[0]), 2)
    out = [g(v) for v in ("universal_credit", "council_tax_reduction_working_age_student_income", "council_tax_reduction_working_age_unearned_income", "council_tax_reduction_working_age_applicable_amount",
      "council_tax_reduction_working_age_applicable_income", "council_tax_reduction_applicable_amount", "council_tax_reduction_applicable_income", "simulated_council_tax_reduction_benunit", "council_tax_reduction_relevant_universal_credit_payments")]
    raise AssertionError(f"{name}: uc {out[0]} si {out[1]} un {out[2]} | wa {out[3]} {out[4]} | leg {out[5]} {out[6]} | ctr {out[7]} ucpay {out[8]}")
