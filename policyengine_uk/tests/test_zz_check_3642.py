"""Throwaway: prints a table by failing on purpose."""
from policyengine_uk import Simulation

Y = 2026
TOP = dict(employment_income=40_000, hours_worked=1_900)
NEXT = dict(employment_income=30_000, hours_worked=1_900)


def T(**k):
    return dict(dict(age=75, is_claimant_or_partner=True, is_liable_for_household_rent=True, is_household_head=False), **k)


def S(**k):
    return dict(dict(age=30, is_claimant_or_partner=True, is_liable_for_household_rent=False, is_household_head=False), **k)


def home(rent, fams):
    d = lambda v: {k: {Y: x} for k, x in v.items()}
    P, B = {}, {}
    for f, (ms, inp) in enumerate(fams):
        names = [f"p{f}_{i}" for i in range(len(ms))]
        P.update({n: d(m) for n, m in zip(names, ms)})
        B[f"b{f}"] = {"members": names, **d(inp)}
    P["p0_0"]["is_household_head"] = {Y: True}
    return Simulation(situation={"people": P, "benunits": B, "households": {"h": {"members": list(P), "rent": {Y: rent}, "tenure_type": {Y: "RENT_FROM_COUNCIL"}}}})


def unit(a, c, own, n, kw):
    x, y, z = T(), T(age=30, is_claimant_or_partner=False), T()
    if own:
        x["personal_rent"], y["personal_rent"], z["personal_rent"] = a, c, 100
    return home(a + c + 100, [([x, y], dict(benunit_rent=a + c)), ([z], dict(benunit_rent=100))] + [([S(**kw)], {}) for _ in range(n)])


def resid(rents, who, n, kw):
    r = {"non_dependant_normally_resides_with": who} if who else {}
    return home(sum(rents), [([T()], dict(benunit_rent=x)) for x in rents] + [([S(**kw)], dict(r)) for _ in range(n)])


def test_table():
    out = []
    small = "OTHER_JOINT_OCCUPIERS"
    head = "HOUSEHOLD_HEAD_FAMILY"
    cases = {}
    for lab, kw in (("low", {}), ("mid", NEXT), ("top", TOP)):
        for a, c in ((11800, 100), (7900, 4000), (5950, 5950), (8900, 3000)):
            for n in (1, 2):
                for own in (False, True):
                    cases[f"unit {a}/{c} {lab} x{n} own={own}"] = (unit, a, c, own, n, kw)
    cases["unit big 23800/100 top x1 own=False"] = (unit, 23800, 100, False, 1, TOP)
    cases["unit big 23800/100 top x1 own=True"] = (unit, 23800, 100, True, 1, TOP)
    for rents in ((11900, 100), (8000, 4000), (23900, 100), (6000, 6000), (11800, 100, 100), (11700, 100, 100, 100)):
        for n in (1, 2):
            for who in (None, small, head):
                cases[f"res {rents} top x{n} {who}"] = (resid, rents, who, n, TOP)
    for name, (f, *a) in cases.items():
        s = f(*a)
        r = lambda v: [round(float(x), 2) for x in s.calculate(v, Y)]
        out.append(f"R|{name}|{r('housing_benefit_non_dep_deductions')}|{r('housing_benefit')}")
    import base64, zlib
    code = base64.b64encode(zlib.compress("\n".join(out).encode(), 9)).decode()
    for k in range(0, len(code), 380):
        print("Z:" + code[k:k + 380])
    raise AssertionError("table")
