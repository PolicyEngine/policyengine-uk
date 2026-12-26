import pytest
from policyengine_uk.tests.zz_common_y import run
A = "childcare_grant_assessed_dependants_income"
def test_grant_and_gains():
    from policyengine_uk.tests.test_zz_reader_y_draw import person
    par = {"is_claimant_or_partner": True, "is_parent": True, "current_education": "TERTIARY", "childcare_grant_full_time_student": True}
    T = []
    for year in (2025, 2026, 2027):
        cases = []
        for ages in ((30, 30), (31, 30), (30, 31)):
            for x, y in ((-1, -1), (0, -1), (9_727, -1), (19_000, -1), (20_107.23, -1), (20_107.24, -1), (25_000, -1), (60_000, -1), (25_000, 0), (25_000, 9_727), (25_000, 25_000)):
                for wa in (True, False):
                    cases.append((ages, x, y, wa, 1))
            cases += [(ages, 28_914.48, -1, True, 2), (ages, 40_000, -1, True, 2)]
        homes = [("NORTH_WEST", [[person("a", g[0], year, **par, would_claim_childcare_grant=w, **{}), person("b", g[1], year, **par, would_claim_childcare_grant=True)] + [person(f"c{k}", 3 + k, year, childcare_expenses=30_000 / n) for k in range(n)]]) for g, x, y, w, n in cases]
        for h, c in zip(homes, cases):
            h[1][0][0][A] = c[1]; h[1][0][1][A] = c[2]
        r = run(homes, year, ["childcare_grant", "household_net_income"])
        for h, c in enumerate(cases):
            T.append(f"G {year} {c}: a first {r['childcare_grant'][h,0,'a']:.2f}/{r['childcare_grant'][h,0,'b']:.2f} net {r['household_net_income'][h,0,'a']:.2f} | b first {r['childcare_grant'][h,1,'a']:.2f}/{r['childcare_grant'][h,1,'b']:.2f} net {r['household_net_income'][h,1,'a']:.2f}")
    pytest.fail("\n".join(T), pytrace=False)
