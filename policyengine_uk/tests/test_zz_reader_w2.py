"""Throwaway table: the payment against an independent sum of the law."""
import numpy as np, pytest
from policyengine_uk import Simulation
PAY = "low_earners_pension_payment"
L, H = 37_700, 125_140
SCOT = {2024: ([0, 2306, 13991, 31092, 62430, 125140], [.19, .20, .21, .42, .45, .48]),
        2025: ([0, 2827, 14921, 31092, 62430, 125140], [.19, .20, .21, .42, .45, .48])}

def band(lo, hi, cuts, rates):
    t = 0
    for i, r in enumerate(rates):
        a = cuts[i]; b = cuts[i + 1] if i + 1 < len(cuts) else 1e12
        t = t + r * np.maximum(0, np.minimum(hi, b) - np.maximum(lo, a))
    return t

def tax(W, S, D, A, P, year, nation, wide=False):
    """Least tax over every way to set A against wages (W), interest and dividends."""
    T = max(0, W + S + D - A)
    lo = max(0, W - A)
    if year >= 2027:
        ws = np.array([lo])
    else:
        ws = np.concatenate([[W, lo, 0, L, L + .01, 5000, L + P, H, T], np.linspace(lo, W, 30)])
        ws = ws[(ws >= lo - 1e-9) & (ws <= W + 1e-9) & (ws <= T + 1e-9)]
        if not len(ws): ws = np.array([lo])
    best = 1e12
    for w in ws:
        r = T - w
        ss = np.concatenate([[0, S, 500, 1000, 5000 - w, 5500 - w, 6000 - w, L - w, L + 500 - w, L + P - w, L + P + 500 - w, r - D, r, r - 500], np.linspace(0, S, 12)])
        s = ss[(ss >= max(0, r - D) - 1e-9) & (ss <= min(S, r) + 1e-9)]
        d = r - s
        e = P if (T if wide else w) > L + 1e-9 else 0
        b, h = L + e, H + e
        if nation == "SCOTLAND":
            t = band(0, w, *SCOT[year])
        else:
            t = band(0, w, [0, b, h], [.2, .4, .45])
        psa = 0 if T > h else 500 if T > b else 1000
        nil = np.minimum(s, max(0, 5000 - w) + psa)
        sr = [.22, .42, .47] if year >= 2027 else [.2, .4, .45]
        dr = [.1075, .3575, .3935] if year >= 2026 else [.0875, .3375, .3935]
        t = t + band(w + nil, w + s, [0, b, h], sr)
        t = t + band(np.minimum(w + s + 500, w + s + d), w + s + d, [0, b, h], dr)
        best = min(best, float(np.min(t)))
    return best

def pa(ani):
    return max(0, float(np.ceil(12570 - max(0, ani - 100_000) / 2)))

def law(p, year, nation, wide=False):
    W, c, P, S, D = p["w"], p["c"], p["p"], p["s"], p["d"]
    R, lo = p.get("r", 0), p.get("loss", 0)
    t = lambda w, a, e: tax(w + R, S, D, a + lo, e, year, nation, wide)
    inc = W + R + S + D - lo
    before = t(W, pa(inc - P), P)
    after = t(W - c, pa(inc - P - c), P)
    ras = .2 * c
    if nation in ("LONDON", "NORTHERN_IRELAND"):
        a = pa(inc - P - c)
        # who is eligible "apart from this section" is tested inside tax()
        ras += max(0, t(W, a, P) - t(W, a, P + c))
    return max(0, ras - max(0, before - after)), before, after, ras

def payments(people, year, nation):
    names = [f"p{i}" for i in range(len(people))]
    def one(p):
        q = dict(age=40, employment_income=p["w"], employee_pension_contributions=p["c"])
        for k, v in dict(p="personal_pension_contributions", s="savings_interest_income", d="dividend_income", r="property_income", loss="trading_loss").items():
            if p.get(k): q[v] = p[k]
        if p.get("r"): q["uses_property_allowance"] = False
        return {k: {year: v} for k, v in q.items()}
    sim = Simulation(situation=dict(people={n: one(p) for n, p in zip(names, people)},
        benunits={"b" + n: dict(members=[n]) for n in names},
        households={"h" + n: dict(members=[n], region={year: nation}) for n in names}))
    return sim.calculate(PAY, year), sim.calculate("income_tax", year)

HAND = [
    (2025, "LONDON", dict(w=51270, c=1000, p=2000, s=4000, d=0)),
    (2025, "LONDON", dict(w=51270, c=1000, p=2000, s=0, d=4000)),
    (2025, "LONDON", dict(w=52000, c=2600, p=2400, s=3000, d=0)),
    (2025, "LONDON", dict(w=97378, c=57836, p=18375, s=17501, d=0)),
    (2025, "LONDON", dict(w=51270, c=1000, p=2000, s=0, d=0)),
    (2025, "LONDON", dict(w=52000, c=2600, p=2400, s=0, d=0)),
    (2027, "LONDON", dict(w=51270, c=1000, p=2000, s=4000, d=0)),
    (2025, "LONDON", dict(w=50270, c=49275, p=0, s=8000, d=0)),
    (2025, "LONDON", dict(w=38500, c=1000, p=5000, s=0, d=20000)),
    (2025, "LONDON", dict(w=38500, c=1000, p=8000, s=0, d=20000)),
    (2025, "LONDON", dict(w=40000, c=6000, p=8000, s=0, d=20000)),
    (2025, "WALES", dict(w=40000, c=6000, p=8000, s=0, d=20000)),
    (2025, "LONDON", dict(w=38500, c=1000, p=8000, s=20000, d=0)),
    (2025, "LONDON", dict(w=45000, c=8000, p=10000, s=0, d=12000)),
    (2025, "LONDON", dict(w=40000, c=1500, p=2000, s=20000, d=0, loss=1500)),
    (2025, "WALES", dict(w=40000, c=1500, p=2000, s=20000, d=0, loss=1500)),
    (2025, "LONDON", dict(w=42000, c=1500, p=6000, s=20000, d=0, loss=4000)),
    (2026, "LONDON", dict(w=50652, c=10645, p=7130, s=0, d=13753)),
]

def show(p): return " ".join(f"{k}={v:.0f}" for k, v in p.items() if v)

def test_hand():
    out = []
    for y, n, p in HAND:
        a, t = payments([p], y, n); l, b, af, r = law(p, y, n); wl = law(p, y, n, True)[0]
        out.append(f"{y} {n[:5]} {show(p)} | law {l:.2f} wide {wl:.2f} head {a[0]:.2f} | before {b:.2f} after {af:.2f} ras {r:.2f}")
    pytest.fail("\n".join(["HAND"] + out))

def draw(rng, kind, n):
    ps = []
    while len(ps) < n:
        if kind == "near":
            w = rng.integers(37_000, 62_000); c = rng.integers(100, 15_000)
        elif kind == "window":
            w = rng.integers(37_800, 46_000); c = rng.integers(w - 37_700, w - 37_700 + 6_000)
        else:
            w = rng.integers(5_000, 140_000); c = rng.integers(100, min(w, 40_000))
        pp = int(rng.choice([0, rng.integers(100, 20_000), rng.integers(100, 5_000)]))
        s = int(rng.choice([0, rng.integers(100, 6_000), rng.integers(100, 40_000)]))
        d = int(rng.choice([0, rng.integers(100, 6_000), rng.integers(100, 40_000)]))
        p = dict(w=int(w), c=int(c), p=pp, s=s, d=d)
        if kind == "loss":
            p["loss"] = int(rng.integers(100, 12_000))
        if c + pp > w - p.get("loss", 0) or c + pp > 59_000: continue
        ps.append(p)
    return ps

@pytest.mark.parametrize("kind", ["near", "loss", "window", "any"])
def test_draw(kind):
    out = []
    for y, n in [(2024, "LONDON"), (2025, "LONDON"), (2025, "WALES"), (2026, "NORTHERN_IRELAND"), (2027, "LONDON")] + ([(2025, "SCOTLAND")] if kind == "plain" else []):
        rng = np.random.default_rng(y + len(n))
        ps = draw(rng, "any" if kind == "plain" else kind, 500)
        if kind == "plain":
            for p in ps: p["p"] = 0
            if n == "SCOTLAND":
                for p in ps: p["s"] = p["d"] = 0
        a, _ = payments(ps, y, n)
        l = np.array([law(p, y, n)[0] for p in ps])
        far = np.abs(a - l) > np.abs(l) + .05
        over = a > l + .05; under = a < l - .05
        big = float((a - l)[far].max()) if far.any() else 0
        out.append(f"{kind} {y} {n[:6]}: paid {int((a > 0).sum())} over {int(over.sum())} under {int(under.sum())} FURTHER {int(far.sum())} most {big:.2f}")
        for i in np.argsort(-((a - l) if y == 2027 else np.abs(a - l) - np.abs(l)))[:2]:
            if far[i] or (y == 2027 and a[i] > l[i] + .05):
                l_, b, af, r = law(ps[i], y, n)
                out.append(f"  {show(ps[i])} law {l[i]:.2f} wide {law(ps[i], y, n, True)[0]:.2f} head {a[i]:.2f} | {b:.0f} {af:.0f} {r:.0f}")
    pytest.fail("\n".join(out))
