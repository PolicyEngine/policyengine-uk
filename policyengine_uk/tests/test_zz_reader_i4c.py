import numpy as np, pytest
from policyengine_uk import Simulation
S = "statutory_maternity_pay"
Q, AW, CE, W1, W2 = "_qualifying_year", "_average_weekly_earnings", "_continuous_employment", "_earnings_related_weeks", "_later_weeks"
CASES = [(2022, "NORTH_EAST"), (2023, "NORTH_EAST"), (2025, "SCOTLAND"), (2026, "SCOTLAND"), (2021, "SCOTLAND"), (2025, "NORTH_EAST"), (2026, "NORTH_EAST"), (2024, "WALES")]
FLAT = {2021: 151.97, 2022: 156.66, 2023: 172.48, 2024: 184.03, 2025: 187.18, 2026: 194.32}
SCPW = {2021: 10.0, 2024: 26.70, 2025: 27.15, 2026: 28.20}
PIECES = ["universal_credit", "scottish_child_payment", "best_start_grant", "best_start_foods", "cost_of_living_means_tested_payment", "targeted_childcare_entitlement"]
mon = np.minimum((np.arange(52) * 12) // 52, 11)

def homes(r, n):
    H = []
    for _ in range(n):
        a = float(r.choice([150, 250, 350, 450, 550, 700], p=[.1, .2, .25, .2, .15, .1])); t0 = int(r.integers(-38, 52)); back = 39 if r.random() < .4 else 52
        wk = np.arange(52) - t0; work = (wk < 0) | (wk >= back); first = (wk >= 0) & (wk < 6); later = (wk >= 6) & (wk < 39)
        H.append(dict(a=a, work=work, first=first, later=later, t0=t0, partner=None if r.random() < .25 else float(r.choice([0, 9000, 15000, 20000, 25000, 31000, 40000, 55000])),
                      kid=None if r.random() < .45 else int(r.choice([2, 2, 4, 7, 10])), rent=float(r.choice([0, 5200, 7800, 10400])), ty=int(r.integers(0, 9))))
    return H

def sim(H, y, reg, facts):
    P, B, HH = {}, {}, {}
    for i, h in enumerate(H):
        d = {"age": {y: 31}, "employment_income": {y: round(h["a"] * h["work"].sum(), 2)}}
        if facts: d.update({S + AW: {y: h["a"]}, S + CE: {y: True}, S + Q: {y: y - (h["t0"] < 12)}, S + W1: {y: float(h["first"].sum())}, S + W2: {y: float(h["later"].sum())}})
        P[f"m{i}"] = d; g = [f"m{i}"]
        if h["partner"] is not None: P[f"q{i}"] = {"age": {y: 33}, "employment_income": {y: h["partner"]}}; g.append(f"q{i}")
        P[f"b{i}"] = {"age": {y: 0}}; g.append(f"b{i}")
        if h["kid"] is not None: P[f"c{i}"] = {"age": {y: h["kid"]}}; g.append(f"c{i}")
        B[f"u{i}"] = {"members": g, "would_claim_uc": {y: True}, "would_claim_targeted_childcare": {y: True}}
        HH[f"h{i}"] = {"members": g, "region": {y: reg}, "rent": {y: h["rent"]}, "tenure_type": {y: "RENT_PRIVATELY" if h["rent"] else "OWNED_OUTRIGHT"}, "council_tax": {y: 0.0}}
    return Simulation(situation=dict(people=P, benunits=B, households=HH))

def g(s, v, y): return np.asarray(s.calculate(v, y, map_to="household"), dtype=float)

@pytest.mark.parametrize("i", range(8))
def test_mix(i):
    y, reg = CASES[i]; H = homes(np.random.default_rng(4000 + i), 500); L = []
    s0, s1 = sim(H, y, reg, False), sim(H, y, reg, True); A = {}
    names = PIECES + ["household_net_income", S + "_received", "uc_maximum_amount", "uc_earned_income_before_work_allowance", "uc_work_allowance", "employment_income", "child_benefit", "extended_childcare_entitlement"]
    for k, s in enumerate((s0, s1)):
        for v in names: A[v, k] = g(s, v, y)
    s55 = .55 if y >= 2022 else .63
    law = np.zeros(len(H)); lost = {v: [0, 0, 0.0, 0.0] for v in PIECES}; pieces = []
    for n, h in enumerate(H):
        smp = np.where(h["first"], .9 * h["a"], np.where(h["later"], min(.9 * h["a"], FLAT[y]), 0))
        gross = np.array([(h["a"] * h["work"] + smp)[mon == m].sum() + (h["partner"] or 0) * (mon == m).sum() / 52 for m in range(12)])
        ratio = A["uc_earned_income_before_work_allowance", 1][n] / max(gross.sum(), 1); net = gross * ratio
        uc = np.maximum(0, A["uc_maximum_amount", 1][n] / 12 - s55 * np.maximum(0, net - A["uc_work_allowance", 1][n] / 12)); on = uc >= .01
        big = lambda v: max(A[v, 0][n], A[v, 1][n]); kids = 1 + (h["kid"] is not None and h["kid"] < (16 if y > 2021 else 6))
        w = {"universal_credit": uc.sum(), "scottish_child_payment": (SCPW.get(y, 0) * 52 * kids * on.mean() if reg == "SCOTLAND" else 0), "best_start_grant": big("best_start_grant") * on.any(), "best_start_foods": big("best_start_foods") * on.mean(), "cost_of_living_means_tested_payment": 0.0, "targeted_childcare_entitlement": 0.0}
        if y == 2022: w["cost_of_living_means_tested_payment"] = 326.0 * on[0] + 324.0 * on[4]
        if y == 2023: w["cost_of_living_means_tested_payment"] = 301.0 * on[0] + 300.0 * on[4] + 299.0 * on[7]
        T = big("targeted_childcare_entitlement")
        if T:
            ok = on & ((net <= 1283.34) | (np.convolve(net, [1, 1])[:12] <= 2566.67) & (np.arange(12) > 0) | (np.convolve(net, [1, 1, 1])[:12] <= 3850) & (np.arange(12) > 1))
            q = np.flatnonzero(ok[h["ty"]:]); w["targeted_childcare_entitlement"] = T if ok[: h["ty"] + 1].any() else (T * (12 - h["ty"] - q[0]) / (12 - h["ty"]) if len(q) else 0)
        law[n] = A["household_net_income", 1][n] + sum(w[v] - A[v, 1][n] for v in PIECES); pieces.append(w)
        for v in PIECES[1:]:
            if abs(A[v, 0][n] - A[v, 1][n]) > .5:
                e0, e1 = abs(A[v, 0][n] - w[v]), abs(A[v, 1][n] - w[v]); lost[v][0 if e1 <= e0 else 1] += 1
                if e1 > e0: lost[v][2] = max(lost[v][2], e1 - e0)
                lost[v][3] += A[v, 0][n] - A[v, 1][n]
    got = A[S + "_received", 1] > 0; e0, e1 = np.abs(A["household_net_income", 0] - law), np.abs(A["household_net_income", 1] - law)
    near, far = got & (e1 < e0 - .01), got & (e1 > e0 + .01); f = np.where(far, e1 - e0, 0); k = int(f.argmax()); h = H[k]; fall = got & (A["household_net_income", 1] < A["household_net_income", 0])
    L.append(f"{y} {reg} paid{got.sum()} nearer{near.sum()} further{far.sum()} same{(got & ~near & ~far).sum()} netfalls{fall.sum()} (right {(fall & near).sum()} wrong {(fall & far).sum()}) mean err main{e0[got].mean():.0f} here{e1[got].mean():.0f}")
    L.append("  benefit moved right/wrong/worst: " + " ".join(f"{v[:14]} {a}/{b}/{c:.0f}" for v, (a, b, c, d) in lost.items() if a + b))
    for k in np.argsort(-f)[:3]:
        h = H[k]
        if f[k] > 0: L.append(f"  worst {f[k]:.2f}: aw{h['a']} work{h['work'].sum()} w{h['first'].sum()}+{h['later'].sum()} partner{h['partner']} kid{h['kid']} rent{h['rent']} smp{A[S + '_received', 1][k]:.2f} net main{A['household_net_income', 0][k]:.2f} here{A['household_net_income', 1][k]:.2f} law{law[k]:.2f} | " + " ".join(f"{v[:6]}{A[v, 0][k]:.0f}>{A[v, 1][k]:.0f}~{pieces[k][v]:.0f}" for v in PIECES if A[v, 0][k] or A[v, 1][k]))
    pytest.fail("\n" + "\n".join(x[:395] for x in L), pytrace=False)
