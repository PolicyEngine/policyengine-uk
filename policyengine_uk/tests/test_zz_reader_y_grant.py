import pytest
from policyengine_uk.tests.zz_common_y import OLD, Old, run
A = "childcare_grant_assessed_dependants_income"
def home(aa, ab, xa, xb, ea=0, eb=0, kids=1, heads=None, region="NORTH_WEST", kid=0):
    st = {"is_claimant_or_partner": True, "is_parent": True, "current_education": "TERTIARY", "childcare_grant_full_time_student": True, "childcare_expenses": 0}
    a = {"_id": "a", "age": aa, A: xa, "employment_income": ea, **st}; b = {"_id": "b", "age": ab, A: xb, "employment_income": eb, **st}
    return region, [[a, b] + [{"_id": f"c{k}", "age": 3 + k, A: -1, "employment_income": 0, "is_claimant_or_partner": False, "is_parent": False, "current_education": "NOT_IN_EDUCATION", "childcare_grant_full_time_student": False, "childcare_expenses": 15_000 if kids == 2 else 30_000} for k in range(kids)]]
@pytest.mark.parametrize("year", [2025, 2026, 2027])
def test_grant(year):
    cases = []
    for ages in ((30, 30), (31, 30), (30, 31)):
        for x in (-1, 0, 19_000, 20_107.23, 20_107.24, 25_000, 60_000):
            cases.append((ages, x, -1, 0, 0, 1))
        cases += [(ages, 25_000, 0, 0, 0, 1), (ages, 25_000, -1, 0, 10_000, 1), (ages, 28_914.48, -1, 0, 0, 2), (ages, 25_000, 25_000, 0, 0, 1)]
    homes = [home(a[0], a[1], x, y, e, f, k) for a, x, y, e, f, k in cases]
    V = ["childcare_grant", "household_net_income", "universal_credit"]
    new = run(homes, year, V); old = run(homes, year, V, Old) if OLD else new
    T = []
    for h, c in enumerate(cases):
        g = lambda r, o: "/".join(f"{r['childcare_grant'][h,o,i]:.2f}" for i in "ab")
        T.append(f"{c}: main {g(old,0)} | {g(old,1)}  branch {g(new,0)} | {g(new,1)}  net {new['household_net_income'][h,0,'a']-old['household_net_income'][h,0,'a']:.2f} {new['household_net_income'][h,1,'a']-old['household_net_income'][h,1,'a']:.2f}")
    T = [t for t in T] if year == 2026 else T[:7]
    pytest.fail(f"{year} (ages, assessed a, b, earn a, b, kids): grant a/b, a first | b first\n" + "\n".join(T), pytrace=False)
