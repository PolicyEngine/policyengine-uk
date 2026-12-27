import numpy as np
import pytest

from policyengine_uk.tests.zz_reader_tools import build, draw, money_of, results

PASS = ["in_receipt_of_guarantee_credit", "in_receipt_of_savings_credit_only", "housing_benefit_on_passporting_benefit"]


def test_complete():
    t = {}
    big = {}
    for year in range(2015, 2031):
        homes = draw(year, 16, seed=3)
        fams = [(h, f) for h in homes for f in h["fams"]]
        truth = [round(sum(money_of(f, year)), 2) for _, f in fams]
        first = np.array([f is h["fams"][0] for h, f in fams])
        prop = np.array([any(g["land"] or g["resi"] or g["abroad"] for g in h["fams"]) for h, _ in fams])
        m = results(build(homes, year), year, True)
        s = build(homes, year, None, truth)
        full = results(s, year)
        covered = np.sum([np.asarray(s.calculate(v, year), bool) for v in PASS], axis=0) > 0
        same = np.abs(full[0] - np.array(truth)) <= 0.011
        one = results(build(homes, year, None, [a if x else -1 for a, x in zip(truth, first)]), year)
        t["families"] = t.get("families", 0) + len(fams)
        t["capital not my sum, no passport"] = t.get("capital not my sum, no passport", 0) + int((~same & ~covered).sum())
        t["passport"] = t.get("passport", 0) + int(covered.sum())
        for name, r, who in (("all", full, first | True), ("tenant only", one, first)):
            for p in (False, True):
                k = f"{name} {'property' if p else 'no property'}"
                x = (prop == p)
                d0, d1 = np.abs(m[1] - full[1]), np.abs(r[1] - full[1])
                t[k + " nearer"] = t.get(k + " nearer", 0) + int((x & (d1 < d0 - 0.02)).sum())
                t[k + " further"] = t.get(k + " further", 0) + int((x & (d1 > d0 + 0.02)).sum())
                mv = (r[1] - m[1])[x]
                a, b = big.get(k, (0, 0))
                big[k] = (max(a, mv.max(initial=0)), min(b, mv.min(initial=0)))
            other = ~np.asarray(who)
            t[name + " others moved"] = t.get(name + " others moved", 0) + int((np.abs(r[0] - m[0])[other] > 0).sum())
    pytest.fail("\n".join([f"{k}: {v}" for k, v in t.items()] + [f"{k}: up {a:.2f} down {b:.2f}" for k, (a, b) in big.items()]))
