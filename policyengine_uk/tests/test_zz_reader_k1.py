from functools import cache
from unittest.mock import patch
import numpy as np, pytest
from policyengine_uk import CountryTaxBenefitSystem, Simulation


@cache
def system():
    return CountryTaxBenefitSystem()


def sim_of(sit):
    with patch("policyengine_uk.simulation.CountryTaxBenefitSystem", side_effect=system().clone):
        return Simulation(situation=sit)


Y = 2026


def home(tenants, nds, bill=12000, year=Y, keys=None, personal=None):
    """tenants: (direct, lodging, adults, liable adults, age)"""
    P, B = {}, {}
    for t, (d, l, n, li, age) in enumerate(tenants):
        fam = []
        for a in range(n):
            p = dict(age=age, is_household_head=t == 0 and a == 0, is_claimant_or_partner=True, is_liable_for_household_rent=a < li)
            if l and a == 0: p["rent_paid_as_lodger"] = l
            P[f"t{t}{a}"] = {k: {year: v} for k, v in p.items()}
            fam.append(f"t{t}{a}")
        B[f"t{t}"] = {"members": fam}
        if d is not None: B[f"t{t}"]["benunit_rent"] = {(keys[t] if keys else year): d + l}
    for i, (kind, res) in enumerate(nds):
        p = dict(age=30, is_liable_for_household_rent=False)
        if kind == "com": p.update(rent_paid_as_lodger=2000, householder_rent_agreement_type="COMMERCIAL")
        P[f"n{i}"] = {k: {year: v} for k, v in p.items()}
        B[f"n{i}"] = {"members": [f"n{i}"]}
        if res: B[f"n{i}"]["non_dependant_normally_resides_with"] = {year: res}
    return {"people": P, "benunits": B, "households": {"h": {"members": list(P), "rent": {year: bill}, "tenure_type": {year: "RENT_FROM_COUNCIL"}}}}


COM = [("com", None)]
PL = [("plain", None)]
M = "month:2026-01:12"
CASES = {
    "com: other single, lodging only": (([(12000, 0, 1, 1, 75), (0, 2000, 1, 1, 75)], COM), {}),
    "com: other couple 1 liable, lodging only": (([(12000, 0, 1, 1, 75), (0, 2000, 2, 1, 75)], COM), {}),
    "com: other couple 2 liable, lodging only": (([(12000, 0, 1, 1, 75), (0, 2000, 2, 2, 75)], COM), {}),
    "com: other couple 2 liable, zero, no lodging": (([(12000, 0, 1, 1, 75), (0, 0, 2, 2, 75)], COM), {}),
    "com: two others, both lodging only": (([(12000, 0, 1, 1, 75), (0, 2000, 1, 1, 75), (0, 2000, 1, 1, 75)], COM), {}),
    "com: two others, one lodging only": (([(10000, 0, 1, 1, 75), (0, 2000, 1, 1, 75), (2000, 0, 1, 1, 75)], COM), {}),
    "com: other couple 2 liable, 100 direct": (([(11900, 0, 1, 1, 75), (100, 2000, 2, 2, 75)], COM), {}),
    "com+plain: other couple 2 liable, lodging only": (([(12000, 0, 1, 1, 75), (0, 2000, 2, 2, 75)], COM + PL), {}),
    "com: working-age couple 2 liable, lodging only": (([(12000, 0, 1, 1, 40), (0, 2000, 2, 2, 40)], COM), {}),
    "plain: other couple 2 liable, only host, zero": (([(12000, 0, 1, 1, 75), (0, 2000, 2, 2, 75)], [("plain", "OTHER_JOINT_OCCUPIERS")]), {}),
    "keys 2026,2026": (([(2300, 0, 1, 1, 75), (9700, 0, 1, 1, 75)], PL), dict(keys=["2026", "2026"])),
    "keys 2026,M": (([(2300, 0, 1, 1, 75), (9700, 0, 1, 1, 75)], PL), dict(keys=["2026", M])),
    "keys M,2026": (([(2300, 0, 1, 1, 75), (9700, 0, 1, 1, 75)], PL), dict(keys=[M, "2026"])),
    "keys M,M": (([(2300, 0, 1, 1, 75), (9700, 0, 1, 1, 75)], PL), dict(keys=[M, M])),
    "keys M,M equal rents": (([(6000, 0, 1, 1, 75), (6000, 0, 1, 1, 75)], PL), dict(keys=[M, M])),
    "keys Y,Y (year:2026)": (([(2300, 0, 1, 1, 75), (9700, 0, 1, 1, 75)], PL), dict(keys=["year:2026", "year:2026"])),
    "keys 3 tenants 2026,M,M": (([(2000, 0, 1, 1, 75), (4000, 0, 1, 1, 75), (6000, 0, 1, 1, 75)], PL), dict(keys=["2026", M, M])),
    "keys M24,M24": (([(2300, 0, 1, 1, 75), (9700, 0, 1, 1, 75)], PL), dict(keys=["month:2026-01:24"] * 2)),
    "keys year:2026:2 x2": (([(2300, 0, 1, 1, 75), (9700, 0, 1, 1, 75)], PL), dict(keys=["year:2026:2"] * 2)),
    "two separate one-tenant homes M,M": (None, {}),
}
OUT = ["housing_benefit_non_dep_deductions", "housing_benefit", "housing_benefit_eligible_rent", "benunit_rent"]


def test_cases():
    L = []
    for name, (args, kw) in CASES.items():
        if args is None:
            a = home([(6000, 0, 1, 1, 75)], PL, bill=6000, keys=[M]); b = home([(6000, 0, 1, 1, 75)], PL, bill=6000, keys=[M])
            sit = {}
            for g in a:
                sit[g] = dict(a[g])
                for k, v in b[g].items():
                    v = dict(v)
                    if "members" in v: v["members"] = [m + "x" for m in v["members"]]
                    sit[g][k + "x"] = v
        else:
            sit = home(*args, **kw)
        try:
            s = sim_of(sit)
            r = " | ".join(",".join(f"{x:.2f}" for x in s.calculate(o, Y)) for o in OUT)
        except Exception as e:
            r = f"STOPS {type(e).__name__}: {str(e)[:120]}"
        L.append(f"C {name}: {r}")
    pytest.fail("\n" + "\n".join(L), pytrace=False)
