"""Throwaway, not for merging: two loans in one family, entered totals, a protected floor."""
import sys
from pathlib import Path
import numpy as np
import pytest
from policyengine_uk import Simulation
sys.path.insert(0, str(Path(__file__).parent))
import test_zz_last_3511 as T
import test_zz_named_3511 as M

SI = "gov.local_authorities.council_tax_reduction.income_disregards.student_income."
WS = "council_tax_reduction_working_age_student_income"


def couple(place, loans, reform=None, **more):
    y = lambda d: {k: {"2026": v} for k, v in d.items()}
    P = {f"a{i}": y({"age": 35, T.L: x, T.N: 12, **(more if i == 0 else {})}) for i, x in enumerate(loans)} | {"k": y({"age": 5})}
    c, _, la = place.partition(":")
    s = {"people": P, "benunits": {"b": {"members": list(P), **y({"would_claim_uc": False, "claims_all_entitled_benefits": True, "is_married": True})}},
         "households": {"h": {"members": list(P), **y({"country": c, "region": "LONDON" if la else c, "council_tax": 1800, "savings": 0, **({"local_authority": la} if la else {})})}}}
    return Simulation(situation=s, **({"reform": reform} if reform else {}))


def test_two_loans():
    out = []
    for place in ("WALES", "ENGLAND:MERTON"):
        for name, reform, more in (("law", None, {}), ("wpa 1040", None, {"widowed_parents_allowance": 1040}), ("loan 15", {SI + "loan": {"2026": 15}}, {}), ("limit 15", {SI + "combined_limit": {"2026": 15}}, {}), ("limit 10", {SI + "combined_limit": {"2026": 10}}, {}), ("limit 0", {SI + "combined_limit": {"2026": 0}}, {})):
            for loans in ((9000, 9000), (18000, 0)):
                s = couple(place, loans, reform, **more)
                counted = float(np.array(s.calculate(WS, 2026)).sum())
                gross = sum(max(0, x - 693) for x in loans)
                out.append(f"{place} {name} loans {loans}: counted {counted:.2f} disregarded a week {(gross - counted) / 52:.2f} reduction {float(np.array(s.calculate(T.CTR, 2026)).sum()):.2f}")
    pytest.fail("\n".join(out))


def test_entered():
    out = []
    for place in ("WALES", "SCOTLAND", "ENGLAND:MERTON"):
        for kids, loan in (([5], 9090), ([5, 8], 13500)):
            free = M.home([{T.L: loan}], kids, place)
            uc = float(np.array(free.calculate("universal_credit", 2026)).sum())
            row = [f"{place} kids {kids} loan {loan} uc {uc:.2f} modelled {float(np.array(free.calculate(T.CTR, 2026)).sum()):.2f}"]
            for total in ("universal_credit", "universal_credit_pre_benefit_cap", "uc_income_reduction", "uc_unearned_income"):
                value = float(np.array(free.calculate(total, 2026)).sum())
                a, b = M.home([{T.L: loan}], kids, place, **{total: value}), M.home([{}], kids, place, **{total: value})
                row.append(f"{total[:22]} new {float(np.array(a.calculate(T.CTR, 2026)).sum()):.2f} main {float(np.array(b.calculate(T.CTR, 2026)).sum()):.2f}")
            out.append("; ".join(row))
    pytest.fail("\n".join(out))


def test_floor():
    homes = T.draw(2026, 132, 3)
    ref = {"gov.dwp.universal_credit.deductions.protected_floor": {"2026": .85}}
    s1, s0 = T.build(homes, 2026, "all", reform=ref), T.build(homes, 2026, "none", reform=ref)
    g = lambda s, v: np.array(s.calculate(v, 2026), float)
    pre, ded, cap, sa, uc = (g(s1, v) for v in ("universal_credit_pre_benefit_cap", "uc_deductions", "uc_benefit_cap_reduction_after_floor", "uc_standard_allowance", "universal_credit"))
    over = ded + cap - .15 * sa
    more = uc - g(s0, "universal_credit")
    pytest.fail(f"floor: largest over allowance {over.max():.2f}; pays more than without students {more.max():.2f}; identity {np.abs(pre - ded - cap - uc).max():.3f}")
