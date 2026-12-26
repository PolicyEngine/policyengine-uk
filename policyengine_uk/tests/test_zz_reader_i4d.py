import hashlib, math, time
T0 = time.time()
from collections import defaultdict
import numpy as np, pytest
from policyengine_uk import Simulation, CountryTaxBenefitSystem
S, P = "statutory_maternity_pay", "statutory_paternity_pay"
MA = "maternity_allowance_reported"
TBS = CountryTaxBenefitSystem(); KNOWN = TBS.variables
NEW = S + "_received" in KNOWN
Q, AW, CE, W1, W2, PW = "_qualifying_year", "_average_weekly_earnings", "_continuous_employment", "_earnings_related_weeks", "_later_weeks", "_paid_weeks"
RATE = {2012: 135.45, 2013: 136.78, 2014: 138.18, 2015: 139.58, 2016: 139.58, 2017: 140.98, 2018: 145.18, 2019: 148.68, 2020: 151.20, 2021: 151.97, 2022: 156.66, 2023: 172.48, 2024: 184.03, 2025: 187.18, 2026: 194.32}
LEL = {2011: 102, 2012: 107, 2013: 109, 2014: 111, 2015: 112, 2016: 112, 2017: 113, 2018: 116, 2019: 118, 2020: 120, 2021: 120, 2022: 123, 2023: 123, 2024: 123, 2025: 125, 2026: 129}
for y in range(2027, 2033):
    if NEW:
        h = TBS.parameters(f"{y}-04-30").gov.hmrc
        RATE[y] = float(h.statutory_maternity_pay.flat_rate); LEL[y] = round(float(h.national_insurance.class_1.thresholds.lower_earnings_limit), 2)
    else: RATE[y], LEL[y] = 200.0, 130.0
up = lambda x: math.ceil(round(x * 100, 6)) / 100
def lawpay(aw, w, y, kind):
    if kind == "spp": return w[0] * up(min(.9 * aw, RATE[y]))
    return w[0] * up(.9 * aw) + w[1] * up(min(.9 * aw, RATE[y]))

def person(r, Y):
    """Truth and entries. Returns inputs, {year: law}, tag, note."""
    X = Y - 1; U = lambda a: float(np.round(a, 2))
    role = str(r.choice(["smp", "spp", "ma", "none", "ma then smp", "smp then smp", "smp then ma", "spp then spp"], p=[.3, .15, .1, .05, .1, .15, .05, .1]))
    d = {"age": {X: 32}, "employment_income": {X: U(r.choice([0, 9000, 21000]))}}
    if role == "ma": d["self_employment_income"] = {X: 9000.0}
    law = {X: 0.0, Y: 0.0}; allow = {X: 0.0, Y: 0.0}; note = []; strict = True
    # births: list of (kind, awe, cont, q, {year: weeks})
    births = []
    def aw(q): return U(r.choice([LEL[q], LEL[q] - .01, LEL[q] + 1, LEL.get(q + 1, LEL[q]) - .01, 150, 215.91, 500, 909.16, 1300]))
    def smp(years):
        q = years[0] if r.random() < .5 else years[0] - 1; q = max(q, 2011)
        n = int(r.integers(1, 40)); w = {}
        if len(years) == 2:
            t = int(r.integers(1, 39)); w = {years[0]: (min(t, 6), max(t - 6, 0)), years[1]: (max(6 - t, 0), 33 - max(t - 6, 0))}
        else: w = {years[0]: (min(n, 6), max(n - 6, 0))}
        return ("smp", aw(q), bool(r.random() < .92), q, w)
    def spp(year):
        q = year if r.random() < .5 else max(year - 1, 2011); return ("spp", aw(q), bool(r.random() < .92), q, {year: (float(r.choice([1, 2])),)})
    def ma(year): return ("ma", U(r.choice([60, 150, 400])), True, year, {year: (int(r.integers(1, 40)),)})
    if role == "smp": births = [smp([X, Y] if r.random() < .5 else [int(r.choice([X, Y]))])]
    if role == "spp": births = [spp(int(r.choice([X, Y])))]
    if role == "ma": births = [ma(int(r.choice([X, Y])))]
    if role == "ma then smp": births = [ma(X), smp([Y])]
    if role == "smp then smp": births = [smp([X]), smp([Y])]
    if role == "smp then ma": births = [smp([X]), ma(Y)]
    if role == "spp then spp": births = [spp(X), spp(Y)]
    held = {}
    for kind, a, ce, q, w in births:
        for y, wk in w.items():
            if kind == "ma":
                allow[y] = U(wk[0] * min(.9 * a, RATE[y])); d.setdefault(MA, {})[y] = allow[y]; continue
            v = S if kind == "smp" else P
            ok = ce and a >= LEL[q]; pay = U(lawpay(a, wk, y, kind)) if ok else 0.0; law[y] += pay
            mode = "cash" if (r.random() < .35 and ok) or y < 2015 and r.random() < .5 else "facts"
            note.append(f"{y} {kind} {mode} aw{a} ce{int(ce)} q{q} w{wk}")
            if mode == "cash":
                d.setdefault(v, {})[y] = pay
                if r.random() < .3: d.setdefault(v + AW, {})[y] = a; d.setdefault(v + CE, {})[y] = ce; held[v] = (a, ce)
            else:
                if held.get(v) != (a, ce) or r.random() < .5:
                    d.setdefault(v + AW, {})[y] = a; d.setdefault(v + CE, {})[y] = ce; held[v] = (a, ce)
                d.setdefault(v + Q, {})[y] = q
                if r.random() < .1: del d[v + Q][y]; strict = False; note.append("NO q")
                if kind == "smp":
                    if wk[0] or r.random() < .5: d.setdefault(v + W1, {})[y] = float(wk[0])
                    if wk[1] or r.random() < .5: d.setdefault(v + W2, {})[y] = float(wk[1])
                else: d.setdefault(v + PW, {})[y] = float(wk[0])
                if kind == "smp" and allow[X] and y == Y and not allow[Y]:
                    if r.random() < .8: d[MA][Y] = 0.0
                    else: strict = False; note.append("no MA zero")
    d = {k: v for k, v in d.items() if v != {}}
    return d, {y: law[y] + allow[y] for y in law}, role, " ".join(note) + f" MA{allow}", strict

def calc(s, y):
    own = sum(np.asarray(s.calculate(v, y), dtype=float) for v in (S, P, "maternity_allowance"))
    if not NEW: return own, own
    return own, sum(np.asarray(s.calculate(v, y), dtype=float) for v in (S + "_received", P + "_received", "maternity_allowance"))

@pytest.mark.parametrize("part", range(4))
def test_truth(part):
    r = np.random.default_rng(860 + part); T = defaultdict(lambda: [0, 0, 0, 0, 0.0, []]); dig = hashlib.md5(); N = 0; exact = 0
    while N < 400:
        if time.time() - T0 > 700: break
        Y = int(r.integers(2013, 2032)); k = int(r.choice([1, 2, 3], p=[.5, .25, .25])); ppl = [person(r, Y) for _ in range(k)]; N += k; X = Y - 1
        pp = {f"p{i}": {a: b for a, b in p[0].items() if a in KNOWN} for i, p in enumerate(ppl)}
        couple = k == 2 and r.random() < .6; reg = str(r.choice(["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]))
        groups = [["p0", "p1"]] if couple else [[f"p{i}"] for i in range(k)]
        s = Simulation(situation=dict(people=pp, benunits={f"b{i}": {"members": g} for i, g in enumerate(groups)}, households={f"h{i}": {"members": g, "region": {X: reg}} for i, g in enumerate(groups)}))
        for y in (X, Y):
            m, b = calc(s, y)
            if Y <= 2025 and N <= 260: dig.update(np.asarray(m, dtype=np.float32).tobytes())
            for i, (d, law, role, note, strict) in enumerate(ppl):
                t = T["alone" if k == 1 else "group", "texts" if strict else "omits", "<2015" if y < 2015 else ">=2015"]
                L = law[y]; em, eb = abs(m[i] - L), abs(b[i] - L); t[0] += 1
                t[1] += abs(m[i] - b[i]) > .005; t[2] += eb < em - .011; f = eb - em
                if f > .011:
                    t[3] += 1
                    t[4] = max(t[4], f); t[5].append((f, f"{y} main {m[i]:.2f} here {b[i]:.2f} law {L:.2f} {role}: {note}"))
                exact += eb < .011
    L = [f"DIG {dig.hexdigest()[:12]} people {N} exact {exact}"]
    for k, v in sorted(T.items()):
        L.append(f"{k}: n{v[0]} moved{v[1]} nearer{v[2]} further{v[3]} max{v[4]:.2f}")
        for f, n in sorted(v[5], reverse=True)[:5]: L.append(f"   {f:.2f} {n}"[:390])
    pytest.fail("\n" + "\n".join(L), pytrace=False)
