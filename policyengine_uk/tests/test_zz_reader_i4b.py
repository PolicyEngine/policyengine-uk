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
        RATE[y] = float(h.statutory_maternity_pay.flat_rate); LEL[y] = float(h.national_insurance.class_1.thresholds.lower_earnings_limit)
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
    r = np.random.default_rng(260 + part); T = defaultdict(lambda: [0, 0, 0, 0, 0.0, ""]); dig = hashlib.md5(); N = 0; exact = 0
    while N < 400:
        if time.time() - T0 > 840: break
        Y = int(r.integers(2013, 2032)); k = int(r.choice([1, 2, 3], p=[.5, .25, .25])); ppl = [person(r, Y) for _ in range(k)]; N += k; X = Y - 1
        pp = {f"p{i}": {a: b for a, b in p[0].items() if a in KNOWN} for i, p in enumerate(ppl)}
        couple = k == 2 and r.random() < .6; reg = str(r.choice(["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]))
        groups = [["p0", "p1"]] if couple else [[f"p{i}"] for i in range(k)]
        s = Simulation(situation=dict(people=pp, benunits={f"b{i}": {"members": g} for i, g in enumerate(groups)}, households={f"h{i}": {"members": g, "region": {X: reg}} for i, g in enumerate(groups)}))
        for y in (X, Y):
            m, b = calc(s, y); dig.update(np.asarray(m, dtype=np.float32).tobytes())
            for i, (d, law, role, note, strict) in enumerate(ppl):
                t = T["alone" if k == 1 else "group", "texts" if strict else "omits", "<2015" if y < 2015 else ">=2015"]
                L = law[y]; em, eb = abs(m[i] - L), abs(b[i] - L); t[0] += 1
                t[1] += abs(m[i] - b[i]) > .005; t[2] += eb < em - .011; f = eb - em
                if f > .011:
                    t[3] += 1
                    if f > t[4]: t[4] = f; t[5] = f"{y} main {m[i]:.2f} here {b[i]:.2f} law {L:.2f} {role}: {note}"
                exact += eb < .011
    pytest.fail("\n" + f"DIG {dig.hexdigest()[:12]} people {N} exact {exact}\n" + "\n".join(f"{k}: n{v[0]} moved{v[1]} nearer{v[2]} further{v[3]} max{v[4]:.2f} {v[5]}"[:390] for k, v in sorted(T.items())), pytrace=False)

def test_early():
    L = []
    def one(name, people, y, start, law):
        pp = {f"p{i}": {k: v for k, v in {"age": {start: 32}, **d}.items() if k in KNOWN} for i, d in enumerate(people)}
        s = Simulation(situation=dict(people=pp, benunits={f"b{i}": {"members": [f"p{i}"]} for i in range(len(pp))}, households={f"h{i}": {"members": [f"p{i}"], "region": {start: "LONDON"}} for i in range(len(pp))}))
        m, b = calc(s, y); L.append(f"{name} {y}: main {m[0]:.2f} here {b[0]:.2f} law {law:.2f}")
    for y in (2008, 2010, 2012, 2013, 2014, 2015, 2016, 2019, 2026):
        r = RATE.get(y, 120.0); pr = RATE.get(y - 1, 117.0)
        F = lambda v, w, q=y - 1: {v + AW: {y: 500.0}, v + CE: {y: True}, v + Q: {y: q}, **w}
        one("SMP cash last year, 23 later weeks", [{S: {y - 1: 6 * 450 + 10 * pr}, **F(S, {S + W2: {y: 23.0}})}], y, y - 1, 23 * r)
        one("SPP cash last year, 1 week", [{P: {y - 1: pr}, **F(P, {P + PW: {y: 1.0}})}], y, y - 1, r)
    one("cash 0 now", [{S: {2025: 5000.0, 2026: 0.0}, S + AW: {2026: 500.0}, S + CE: {2026: True}, S + Q: {2026: 2026}, S + W1: {2026: 6.0}, S + W2: {2026: 33.0}}], 2026, 2025, 9112.56)
    e = {S: {2025: 5000.0}, S + AW: {2025: 500.0}, S + CE: {2025: True}, S + Q: {2026: 2025}, S + W2: {2026: 23.0}}
    one("full MA 25 carried + cash25 + facts26", [{**e, MA: {2025: 971.6}}], 2026, 2025, 4469.36)
    if NEW:
        s = Simulation(situation=dict(people={"a": {"age": {2026: 32}, "employment_income": {2026: 1000.0}, S + AW: {2026: 500.0}, S + CE: {2026: True}, S + Q: {2026: 2026}, S + W1: {2026: 6.0}, S + W2: {2026: 33.0}}, "b": {"age": {2026: 32}, "employment_income": {2026: 1000.0}, S: {2026: 9112.56}}},
            benunits={"x": {"members": ["a"], "would_claim_uc": {2026: True}}, "y": {"members": ["b"], "would_claim_uc": {2026: True}}}, households={"h": {"members": ["a"], "region": {2026: "LONDON"}}, "i": {"members": ["b"], "region": {2026: "LONDON"}}}))
        for v in ("uc_gross_employed_earnings", "uc_meets_administrative_earnings_threshold", "uc_work_related_group", "universal_credit", "household_net_income"):
            if v in s.tax_benefit_system.variables:
                z = s.calculate(v, 2026); z = z.decode_to_str() if hasattr(z, "decode_to_str") else z; L.append(f"GROUP {v} facts/cash: " + " ".join(map(str, z)))
    pytest.fail("\n" + "\n".join(L), pytrace=False)

REG = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST"]
OUT = ["household_net_income", "hbai_household_net_income", "gov_balance", "gov_spending", "household_benefits", "income_tax", "national_insurance", "ni_employer", "employment_benefits", "employer_cost", "maternity_allowance",
       "universal_credit", "pension_credit", "housing_benefit", "income_support", "esa_income", "council_tax_reduction", "child_benefit", "working_tax_credit", "child_tax_credit", "tax_credits_current_year_income", "scottish_child_payment",
       "best_start_grant", "best_start_foods", "tax_free_childcare", "extended_childcare_entitlement", "targeted_childcare_entitlement", "universal_childcare_entitlement", "cost_of_living_support_payment", "student_loan_repayments", "adjusted_employer_cost",
       "baseline_employer_cost", "tax_credits_statutory_parental_pay", "uc_childcare_treated_as_in_paid_work", "uc_gross_employed_earnings", "pre_budget_change_household_benefits", "gov_tax", "sure_start_maternity_grant", "free_school_meals"]
def build(year, seed, mode, cash=None, n=30):
    r = np.random.default_rng(seed); PP, B, H = {}, {}, {}; U = lambda a: float(np.round(a, 2)); j = 0
    for h in range(n):
        home = []
        for b in range(1 + (h % 4 == 0)):
            fam = []
            for a in range(1 + int(r.random() < .55)):
                age = int(r.choice([19, 24, 32, 38, 45, 67, 74], p=[.05, .2, .3, .2, .1, .08, .07]))
                d = {"age": {year: age}, "employment_income": {year: U(r.choice([0, 6000, 9500, 12570, 14000, 25000, 51000, 98000, 130000]) + r.integers(0, 900) * (r.random() < .7))}}
                if r.random() < .15: d["self_employment_income"] = {year: U(r.choice([-4000, -1, 0, 3000, 20000]))}
                if r.random() < .15: d["savings_interest_income"] = {year: U(r.integers(0, 4000))}
                if age > 60: d["state_pension_reported"] = {year: U(r.integers(3000, 11000))}
                for v, p, hi in ((S, .35, 9000), (P, .3, 500), (MA, .25, 7000)):
                    x = r.random(4); z = int(r.choice([year, year - 1])); w = float(r.choice([-1, 0, 2, 13, 39]))
                    if mode == "control" and x[0] < p:
                        d[v] = {z: U([0, -5, .01, hi * x[1], hi * x[1], hi][int(x[2] * 6)])}
                        if v != MA and x[3] < .4: d[v + "_weeks"] = {z: w}
                    if mode == "facts" and v != MA and x[0] < p:
                        e = [130.0, 215.91, 333.33, 909.16][int(x[1] * 4)]; q = year - int(x[2] < .5)
                        if v == S: a1, a2 = int(x[3] * 7), int(x[2] * 34); wk = a1 + a2; f = {S + W1: a1, S + W2: a2}
                        else: wk = 1 + int(x[3] < .5); f = {P + PW: wk}
                        if cash is None: d.update({k: {year: float(t)} for k, t in f.items()}); d[v + AW] = {year: e}; d[v + CE] = {year: True}; d[v + Q] = {year: q}
                        elif cash[v][j] > 0: d[v] = {year: float(cash[v][j])}; d[v + "_weeks"] = {year: float(wk)}
                q = f"p{h}_{b}_{a}"; PP[q] = d; fam.append(q); j += 1
            for k in range(int(r.integers(0, 4))):
                q = f"k{h}_{b}_{k}"; PP[q] = {"age": {year: int(r.integers(0, 17))}}; fam.append(q); j += 1
            B[f"b{h}_{b}"] = {"members": fam, "would_claim_uc": {year: bool(r.random() < .6)}}; home += fam
        H[f"h{h}"] = {"members": home, "region": {year: REG[h % 5]}, "rent": {year: U(r.choice([0, 5200, 9000]))}, "council_tax": {year: 1400.0}, "tenure_type": {year: str(r.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"]))}}
    return Simulation(situation=dict(people=PP, benunits=B, households=H))
def read(s, y):
    o = {}
    for v in OUT:
        if v not in KNOWN: continue
        try: o[v] = np.asarray(s.calculate(v, y), dtype=float) + 0.0
        except Exception as e: o[v] = np.array([float(len(type(e).__name__))]); 
    return o

@pytest.mark.parametrize("part", range(11))
def test_controls(part):
    L = []
    for y in (2010 + part, 2021 + part):
        if time.time() - T0 > 900: L.append(f"{y} out of time"); continue
        o = read(build(y, 5000 + y, "control"), y); g = hashlib.md5()
        for v in o: g.update(o[v].tobytes())
        t = f"{y} control {g.hexdigest()[:12]} vars{len(o)} short{sum(len(x) == 1 for x in o.values())} eb{o['employment_benefits'].sum():.2f}"
        if NEW and y >= 2015:
            s = build(y, 9000 + y, "facts"); f = read(s, y); c = {v: np.asarray(s.calculate(v + "_received", y)) for v in (S, P)}
            x = read(build(y, 9000 + y, "facts", c), y); bad = {v: (int((f[v] != x[v]).sum()), float(np.abs(f[v] - x[v]).max())) for v in f if not np.array_equal(f[v], x[v])}
            t += f" | facts v cash paid{int((c[S] > 0).sum())}+{int((c[P] > 0).sum())} differ {bad}"
        L.append(f"{t[:370]} {time.time() - T0:.0f}s")
    pytest.fail("\n" + "\n".join(L), pytrace=False)
