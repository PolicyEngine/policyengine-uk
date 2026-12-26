"""Throwaway reader's table: made-up people only. Ends with a deliberate failure."""
import hashlib
import numpy as np
import pytest
from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.utils import income_tax as M1
from policyengine_uk.utils import income_tax_allocation as M2

F = "starting_rate_limit_used_by_relief_at_source"
HAS = hasattr(M1, F)
REG = {"E": "LONDON", "S": "SCOTLAND", "W": "WALES", "N": "NORTHERN_IRELAND"}
YEARS = range(2015, 2031)
W, PE, I, D, P, N, R, G = ("employment_income", "private_pension_income", "savings_interest_income",
    "dividend_income", "personal_pension_contributions", "employee_pension_contributions", "property_income", "gift_aid")
PAR = CountryTaxBenefitSystem().parameters


class as_main:
    def __enter__(s):
        s.o = getattr(M1, F, None)
        if s.o:
            for m in (M1, M2):
                setattr(m, F, lambda person, period: np.zeros(person.count))
    def __exit__(s, *a):
        if s.o:
            for m in (M1, M2):
                setattr(m, F, s.o)


def sim(year, homes, reform=None):
    pe, bu, hh = {}, {}, {}
    for h, (reg, fams, house) in enumerate(homes):
        names = []
        for f, fam in enumerate(fams):
            mem = [f"p{h}_{f}_{i}" for i in range(len(fam))]
            for n, x in zip(mem, fam):
                pe[n] = {k: {year: v} for k, v in {"age": 45, **x}.items()}
            bu[f"b{h}_{f}"] = {"members": mem}
            names += mem
        hh[f"h{h}"] = {"members": names, "region": {year: REG[reg]}, **{k: {year: v} for k, v in house.items()}}
    return Simulation(situation=dict(people=pe, benunits=bu, households=hh), reform=reform)


def get(year, homes, names=("income_tax",), reform=None):
    s = sim(year, homes, reform)
    return [np.asarray(s.calculate(n, year), float) for n in names]


def both(year, homes, names=("income_tax",), reform=None):
    new = get(year, homes, names, reform)
    with as_main():
        old = get(year, homes, names, reform)
    return old, new


# ---- the law, by hand: ITA 2007 ss. 10-16A, 23, 25, 35, 55A-55C; FA 2004 s. 192
PA = {2015: 10600, 2016: 11000, 2017: 11500, 2018: 11850, 2019: 12500, 2020: 12500}
BL = {2015: 31785, 2016: 32000, 2017: 33500, 2018: 34500, 2019: 37500, 2020: 37500}
DA = {2016: 5000, 2017: 5000, 2018: 2000, 2019: 2000, 2020: 2000, 2021: 2000, 2022: 2000, 2023: 1000}
MA = {2015: 1060, 2016: 1100, 2017: 1150, 2018: 1190, 2019: 1250, 2020: 1250}


def bands(lo, hi, lims, rates):
    t = 0.0
    edges = [0.0] + list(lims) + [1e12]
    for r, a, b in zip(rates, edges[:-1], edges[1:]):
        t = t + r * np.maximum(0, np.minimum(hi, b) - np.maximum(lo, a))
    return t


def law(year, scot, n, p, s, d, c, g, extra_pa=0.0):
    """n: pay and pension after net pay; p: property after its £1,000; c: gross relief at source;
    g: gross gift. Arrays. Income Tax at the least-tax share, less 20% of c, not floored."""
    pa0, bl, hl = PA.get(year, 12570), BL.get(year, 37700), 150000 if year < 2023 else 125140
    ani = n + p + s + d - c - g
    pa = np.maximum(0, pa0 - np.maximum(0, ani - 100000) / 2) + extra_pa
    e = c + g
    ukl = (bl + e, hl + e)
    ukr = (0.2, 0.4, 0.45)
    if scot and year >= 2016:
        sc = PAR(f"{year}-06-01").gov.hmrc.income_tax.rates.scotland.rates
        th, ra = [float(x) for x in sc.thresholds], [float(x) for x in sc.rates]
        nb = 1 if len(th) == 3 else 2   # the Scottish basic rate limit and those above rise
        nl = [t + (e if i >= nb else 0) for i, t in enumerate(th) if i > 0]
        t1 = th[1]
    else:
        nl, ra, t1 = list(ukl), ukr, 2000.0
    sr = (0.24, 0.44, 0.49) if year >= 2027 else ukr
    dr = (0.075, 0.325, 0.381) if year < 2022 else (0.0875, 0.3375, 0.3935) if year < 2026 else (0.1075, 0.3575, 0.3935)
    da = 0 if year < 2016 else DA.get(year, 500)
    late = year >= 2027
    if not late:
        n, p = n + p, np.zeros_like(p)
    taxable = np.maximum(0, n + p + s + d - pa)
    psa = np.where(year < 2016, 0, np.where(taxable > hl + e, 0, np.where(taxable > bl + e, 500, 1000)))

    def bill(n, p, s, d):
        t = bands(0, n, nl, ra)
        if late:
            t = t + bands(n, n + p, ukl, sr)
        o = n + p
        start = np.clip(5000 - o, 0, s)
        nil = np.minimum(s - start, psa)
        t = t + bands(o + start + nil, o + s, ukl, sr)
        o = o + s
        return t + bands(o + np.minimum(d, da), o + d, ukl, dr)

    if late:
        off = np.minimum(n, pa); n = n - off; pa = pa - off
        pools, fix = [p, s, d], n
        full = lambda x, y, z: bill(fix, x, y, z)
    else:
        pools = [n, s, d]
        full = lambda x, y, z: bill(x, np.zeros_like(x), y, z)
        fix = 0 * n
    A, B, C = [q[:, None] for q in pools]
    pa_ = pa[:, None]
    u = np.linspace(0, 1, 31)[None, :]
    fx, ps = fix[:, None], np.asarray(psa, float) * np.ones_like(n); ps = ps[:, None]
    left = lambda q, keep: np.concatenate([np.clip(q - k, 0, np.minimum(q, pa_)) for k in keep] + [u * np.minimum(q, pa_)], 1)
    ka = left(A, [0 * A, 0 * A + 5000 - fx, 0 * A + t1, 5000 - np.maximum(0, B - ps)])
    kb = left(B, [0 * B, ps, ps + 5000, ps + np.maximum(0, 5000 - fx - A), ps + np.maximum(0, 5000 - fx - np.maximum(0, A - pa_))])
    kc = left(C, [0 * C, 0 * C + da])
    best = np.full(len(n), np.inf)
    def consider(a, b, c_):
        nonlocal best
        # what is left over goes wherever there is income
        for _ in (0,):
            r = pa3 - a - b - c_
            q = np.minimum(np.maximum(r, 0), A3 - a); a = a + q; r = r - q
            q = np.minimum(np.maximum(r, 0), B3 - b); b = b + q; r = r - q
            q = np.minimum(np.maximum(r, 0), C3 - c_); c_ = c_ + q
        sh = a.shape
        t = full3(A3 - a, B3 - b, C3 - c_)
        best = np.minimum(best, t.reshape(sh[0], -1).min(1))
    A3, B3, C3, pa3 = A[:, :, None], B[:, :, None], C[:, :, None], pa_[:, :, None]
    def full3(x, y, z):
        nonlocal nl, ukl, psa, fix
        k = lambda v: v[:, None, None] if isinstance(v, np.ndarray) and v.ndim == 1 else v
        o = (nl, ukl, psa, fix)
        nl, ukl, psa, fix = [k(v) for v in nl], tuple(k(v) for v in ukl), k(psa), k(fix)
        try:
            return full(x, y, z)
        finally:
            nl, ukl, psa, fix = o
    def pair(k1, k2, o1, o2, order):
        x = k1[:, :, None] * np.ones((1, 1, k2.shape[1]))
        y = np.minimum(k2[:, None, :], np.maximum(0, pa3 - x)) * np.ones_like(x)
        z = np.clip(pa3 - x - y, 0, o2)
        v = {order[0]: x, order[1]: y, order[2]: z}
        consider(v[0], v[1], v[2])
    pair(ka, kb, None, C3, (0, 1, 2)); pair(kb, ka, None, C3, (1, 0, 2))
    pair(kb, kc, None, A3, (1, 2, 0)); pair(kc, kb, None, A3, (2, 1, 0))
    pair(ka, kc, None, B3, (0, 2, 1)); pair(kc, ka, None, B3, (2, 0, 1))
    return best - 0.2 * c


def draw(rng, year, k):
    pa, nat = PA.get(year, 12570), rng.choice(list("ESSWN"), k)
    da = DA.get(year, 500) if year > 2015 else 5000
    out = []
    for j in range(k):
        u = rng.uniform()
        ns = (rng.uniform(pa - 3000, pa + 9000) if u < 0.6 else
              pa + rng.choice([0, 1, 500, 2000, 3967, 4999, 5000, 5001, 9000, -1]) if u < 0.75 else rng.uniform(0, 60000))
        ns = max(0, round(float(ns), 2)); v = rng.uniform()
        w = ns if v < 0.5 else 0.0 if v < 0.7 else round(ns * rng.uniform(), 2)
        u = rng.uniform()
        i = 0 if u < .1 else rng.uniform(0, 9000) if u < .75 else rng.choice([1000, 1001, 5000, 5500, 6000, 6001]) if u < .9 else rng.uniform(0, 60000)
        u = rng.uniform()
        d = 0 if u < .5 else rng.uniform(0, 3000) if u < .7 else rng.choice([da, da + 1, da - 1, 1]) if u < .8 else rng.uniform(0, 12000)
        cap = min(35000, max(3600, w)); u = rng.uniform()
        c = 0 if u < .1 else rng.uniform(0, cap) if u < .6 else rng.uniform(0, 1500) if u < .75 else min(cap, max(0, ns - pa) + rng.choice([-1, 0, 1])) if u < .9 else cap
        c = max(0, c)
        x = {W: w, PE: round(ns - w, 2), I: round(float(i), 2), D: round(float(d), 2), P: round(float(c), 2)}
        if rng.uniform() < .15 and w > c:
            x[N] = round(float(rng.uniform(0, min(w - c, 30000))), 2)
        if rng.uniform() < .1:
            x[R] = round(float(rng.uniform(0, 14000)), 2)
        if rng.uniform() < .1:
            x[G] = round(float(rng.uniform(0, 1500)), 2)
        out.append((str(nat[j]), x))
    return out


def lawbill(year, people, extra=0.0):
    out = np.zeros(len(people))
    for scot in (True, False):
        ix = [i for i, (n, _) in enumerate(people) if (n == "S") == scot]
        if ix:
            col = lambda k: np.array([float(people[i][1].get(k, 0)) for i in ix])
            p = np.where((year >= 2017) & (col(R) <= 1000), 0, col(R))  # profit
            ex = extra if np.isscalar(extra) else np.asarray(extra)[ix]
            out[ix] = law(year, scot, col(W) + col(PE) - col(N), p, col(I), col(D), col(P), col(G) / 0.8, ex)
    return out


L = []
SUMS = []
say = lambda *a: L.append(" ".join(str(x) for x in a))


def singles():
    T, far, odd, h = {}, [], [], hashlib.sha256()
    big = {}
    for y in YEARS:
        ppl = draw(np.random.default_rng(935930 + y), y, 1000)
        (o, ch), (b, _) = both(y, [(n, [[x]], {}) for n, x in ppl], ("income_tax", "personal_pension_contributions_tax"))
        lw = np.maximum(0, lawbill(y, ppl)) + ch; h.update(np.round(o, 2).tobytes())
        for i, (n, x) in enumerate(ppl):
            kind = "property" if R in x else "div2015" if y == 2015 and x[D] else "gift" if G in x else "plain"
            t = T.setdefault((("S" if n == "S" else "rUK"), "27+" if y > 2026 else "-26", kind), [0] * 8)
            mo, mb = abs(o[i] - lw[i]) <= .025, abs(b[i] - lw[i]) <= .025
            mv = abs(b[i] - o[i]) > .01
            t[0] += 1; t[1] += mo; t[2] += mb; t[3] += mv; t[4] += mv and mb
            t[5] += mv and b[i] < lw[i] - .025; t[6] += mv and b[i] > lw[i] + .025
            worse = abs(b[i] - lw[i]) > abs(o[i] - lw[i]) + .01
            t[7] += worse
            if worse:
                far.append((abs(b[i] - lw[i]) - abs(o[i] - lw[i]), y, n, {k[:12]: v for k, v in x.items() if v}, round(o[i], 2), round(b[i], 2), round(lw[i], 2)))
            if mv and not mb:
                odd.append((abs(b[i] - lw[i]), kind, y, n, {k[:12]: v for k, v in x.items() if v}, round(o[i], 2), round(b[i], 2), round(lw[i], 2)))
            if mv:
                big.setdefault(n, []).append((b[i] - o[i], y))
    say("SINGLES main checksum", h.hexdigest()[:16], "has fix", HAS)
    say("group | n mainok branchok moved moved_ok moved_below moved_above further")
    for k in sorted(T): say(*k, T[k])
    say("total", np.sum(list(T.values()), 0).tolist())
    for n in big: say("moves", n, len(big[n]), "min %.2f max %.2f in %d" % (min(big[n])[0], *max(big[n])))
    say("FURTHER", len(far)); [say(f) for f in sorted(far, key=lambda z: -z[0])[:6]]
    for kd in ("plain", "gift", "property"):
        z = sorted([q for q in odd if q[1] == kd], key=lambda z: -z[0]); say("MOVED NOT ON LAW", kd, len(z)); [say(q) for q in z[:4]]


def couples():
    h = hashlib.sha256(); n = mv = okm = okb = ok = 0; far = []; odd = []
    for y in YEARS:
        rng = np.random.default_rng(77000 + y)
        a, b = draw(rng, y, 150), draw(rng, y, 150)
        for q in a + b:
            for k in (R, G): q[1].pop(k, None)
            if y == 2015: q[1][D] = 0
        b = [(a[i][0], x) for i, (_, x) in enumerate(b)]
        for i in range(0, 150, 2):  # half with a low earner
            b[i] = (b[i][0], {W: round(float(rng.uniform(0, PA.get(y, 12570) + 300)), 2), PE: 0, I: b[i][1][I] if i % 4 else 0, D: 0, P: 0})
        (o,), (z,) = both(y, [(a[i][0], [[a[i][1], b[i][1]]], {"council_tax": 0}) for i in range(150)])
        h.update(np.round(o, 2).tobytes()); o, z = o.reshape(-1, 2), z.reshape(-1, 2)
        m = MA.get(y, 1260)
        base = [lawbill(y, a), lawbill(y, b)]
        inc = lambda q: np.array([sum(v for k, v in x.items() if k not in (P, N)) - x.get(N, 0) for _, x in q])
        pa = PA.get(y, 12570); lim = lambda q: inc(q) - pa <= np.where([x[0] == "S" and y >= 2018 for x in q],
            float(PAR(f"{y}-06-01").gov.hmrc.income_tax.rates.scotland.rates.thresholds[3]) if y >= 2018 else 0, BL.get(y, 37700)) + np.array([x[1][P] for x in q])
        both_ok = lim(a) & lim(b)
        opts = [base[0] + base[1]]; ind = [np.stack(base, 1)]
        for t, r, qt in ((0, 1, a), (1, 0, b)):
            less = lawbill(y, qt, -float(m))
            c = np.array([x[P] for _, x in (b if t == 0 else a)])
            red = np.minimum(.2 * m, base[r] + .2 * c)
            v = [None, None]; v[t] = less; v[r] = base[r] - red
            opts.append(np.where(both_ok, v[0] + v[1], np.inf)); ind.append(np.stack(v, 1))
        fl = [np.maximum(0, q).sum(1) + np.where(np.isinf(op), np.inf, 0) for q, op in zip(ind, opts)]
        lw = np.min(fl, 0)
        for i in range(150):
            so, sb = o[i].sum(), z[i].sum(); n += 1
            okm += abs(so - lw[i]) < .05; okb += abs(sb - lw[i]) < .05
            w = abs(sb - lw[i]) - abs(so - lw[i]); q = (round(w, 2), y, a[i], b[i][1], o[i].round(2).tolist(), z[i].round(2).tolist(), round(lw[i], 2))
            if np.abs(z[i] - o[i]).max() > .01:
                mv += 1; ok += abs(sb - lw[i]) < .05
                if w > .01: far.append(q)
                elif abs(sb - lw[i]) >= .05: odd.append(q)
    say("COUPLES checksum", h.hexdigest()[:16], "n", n, "main ok", okm, "branch ok", okb, "moved", mv, "moved ok", ok, "further", len(far), "moved off law", len(odd))
    [say("FAR", q) for q in sorted(far, key=lambda q: -q[0])[:5]]; [say("ODD", q) for q in odd[:3]]


NAMES = ("income_tax", "household_net_income", "household_benefits", "household_tax", "universal_credit", "pension_credit",
         "housing_benefit", "council_tax_benefit", "national_insurance", "capital_gains_tax", "tax_credits", "child_benefit",
         "child_benefit_less_tax_charge", "hbai_household_net_income", "marriage_allowance", "savings_allowance", "adjusted_net_income", "winter_fuel_payment_charge")


def cshow(years, k=400):
    m3 = lambda q: "/".join(f"{v:.2f}" for v in q)
    cnt = {}; shown = 0; el = "makes_marriage_allowance_election"; ch = "personal_pension_contributions_tax"
    for y in years:
        rng = np.random.default_rng(88000 + y); pa = PA.get(y, 12570); hs = []
        a, b = draw(rng, y, k), draw(rng, y, k)
        for i in range(k):
            p, q = a[i][1], b[i][1]
            for z in (p, q):
                for g in (R, G): z.pop(g, None)
                if y == 2015: z[D] = 0
            t = i % 4
            if t == 1:   # partner a low earner with no contribution
                q = {W: round(float(rng.uniform(0, pa + 300)), 2), I: q[I] if i % 8 == 1 else 0}
            if t == 2:   # partner with wages only and a contribution
                q = {W: round(float(rng.uniform(pa - 2000, pa + 8000)), 2)}; q[P] = round(float(rng.uniform(0, q[W])), 2)
            if t == 3 and y > 2015:   # partner whose contribution can fall on dividends
                q = {W: round(float(rng.uniform(pa - 6000, pa + 3000)), 2), D: round(float(rng.uniform(500, 12000)), 2), P: round(float(rng.uniform(0, 6000)), 2)}
            hs.append((a[i][0], [[{P: 0, **p}, {P: 0, **q}]], {"council_tax": 0}))
        (o, eo, c1), (z, ez, c2) = both(y, hs, ("income_tax", el, ch))
        o, eo, z, ez, c1 = [q.reshape(-1, 2) for q in (o, eo, z, ez, c1)]
        cc = np.array([[x[P] for x in fm[0]] for _, fm, _ in hs]); forced = []
        for f in ((False, False), (True, False), (False, True)):
            h2 = [(r, [[{**x, P: 0, el: f[j]} for j, x in enumerate(fm[0])]], h) for r, fm, h in hs]
            (t0, mc) = get(y, h2, ("income_tax", "marriage_allowance_tax_reduction")); t0 = t0.reshape(-1, 2); mc = mc.reshape(-1, 2)
            v = np.maximum(0, t0 - .2 * cc) + c1
            if any(f): v = np.where((mc.max(1) > 0)[:, None], v, np.inf)
            forced.append(v)
        F3 = np.stack(forced, 1); tot = F3.sum(2) + np.array([0, .004, .004]); arg = tot.argmin(1)
        inc = np.array([[sum(v for q, v in x.items() if q not in (P, N)) - x.get(N, 0) for x in fm[0]] for _, fm, _ in hs])
        lowinc = (inc < min(pa + BL.get(y, 37700), 43000)).all(1)
        for i in range(k):
            if np.abs(z[i] - o[i]).max() <= .01 or not lowinc[i]: continue
            l = F3[i, arg[i]]; key = f"t{i % 4}{'S' if hs[i][0] == 'S' else 'r'}{'27+' if y > 2026 else '-26'}"
            ws = abs(z[i].sum() - l.sum()) - abs(o[i].sum() - l.sum()); per = (np.abs(z[i] - l) - np.abs(o[i] - l)).max()
            # does the law's bill for each at the election the model picks on each side
            c = cnt.setdefault(key, [0] * 6); c[0] += 1; c[1] += int(np.abs(z[i] - l).max() < .05); c[2] += int(ws > .02); c[3] += int(per > .02)
            c[4] += int(abs(o[i].sum() - l.sum()) < .03 and ws > .03); c[5] = max(c[5], round(float(ws), 2))
            if (per > .02 or (ws > .02 and abs(o[i].sum() - l.sum()) < .03)) and shown < 7:
                shown += 1
                say("C", y, hs[i][0], "sum+", round(float(ws), 2), "per+", round(float(per), 2), *["[" + " ".join(f"{q[:6]}={v}" for q, v in x.items() if v) + "]" for x in hs[i][1][0]])
                say("   main", m3(o[i]), eo[i].astype(int).tolist(), "br", m3(z[i]), ez[i].astype(int).tolist(), "law n/A/B", *[m3(q) for q in F3[i]])
    say("moved | on law | sum further | person further | main right, branch wrong | max sum")
    say({q: [float(w) if isinstance(w, float) else int(w) for w in v] for q, v in sorted(cnt.items())})


def forced_i(F3, i):
    return [F3[i, j] for j in range(3)]


X = dict(trade="self_employment_income", loss="trading_loss", blind="blind_persons_allowance", fin="property_finance_costs", sp="state_pension",
         misc="miscellaneous_income", gift=G, cov="covenanted_payments", net=N, mca="married_couples_allowance")


def extras():
    """Bill without the contribution less 20% of it, floored at nil: the law wherever income stays in the basic band."""
    T = {}; far = []
    for y in range(2016, 2031):
        rng = np.random.default_rng(424200 + y); pa = PA.get(y, 12570); ppl = []
        for j in range(1000):
            kind = list(X)[j % 10]; reg = str(rng.choice(list("ESWN")))
            ns = float(rng.uniform(pa - 3000, pa + 9500)); x = {W: round(ns, 2), "age": 45}
            u = rng.uniform(); x[I] = round(float(rng.uniform(0, 9000) if u < .8 else rng.choice([1000, 5000, 6000, 6001])), 2)
            x[D] = 0 if rng.uniform() < .55 else round(float(rng.uniform(0, 5000)), 2)
            if kind == "trade": x["self_employment_income"] = round(ns * .6, 2); x[W] = round(ns * .4, 2)
            if kind == "loss": x["trading_loss"] = round(float(rng.uniform(100, 9000)), 2); x[W] += 4000
            if kind == "blind": x[X[kind]] = 2500.0; x[W] += 2000
            if kind == "fin":
                r = round(float(rng.uniform(1500, 12000)), 2); x[R] = r; x[W] = round(max(0, ns - r + (3000 if j % 20 < 10 else 0)), 2); x[X[kind]] = round(float(rng.uniform(200, 8000)), 2)
            if kind == "sp": x["age"] = 70; x["state_pension"] = 9000.0; x[W] = 0.0; x[PE] = round(max(0, ns - 9000), 2)
            if kind == "misc": x[X[kind]] = round(ns * .3, 2); x[W] = round(ns * .7, 2)
            if kind == "gift": x[G] = round(float(rng.uniform(0, 1500)), 2)
            if kind == "cov": x[X[kind]] = round(float(rng.uniform(0, 2500)), 2)
            if kind == "net": x[N] = round(float(rng.uniform(0, 4000)), 2); x[W] += 2000
            if kind == "mca": x[X[kind]] = 3000.0; x["age"] = 92; x[PE] = x.pop(W)
            earn = x.get(W, 0) + x.get("self_employment_income", 0)
            cap = max(3600, earn - x.get(N, 0) - x.get("trading_loss", 0)) if x["age"] < 75 else 0
            u = rng.uniform(); x[P] = round(float(rng.uniform(0, cap) if u < .7 else min(cap, 3600) if u < .85 else cap), 2)
            if kind == "mca": x["age"] = 74
            ppl.append((kind, reg, x))
        (o,), (b,) = both(y, [(r, [[x]], {}) for _, r, x in ppl])
        z, = get(y, [(r, [[{**x, P: 0}]], {}) for _, r, x in ppl]); c = np.array([x[P] for _, _, x in ppl])
        lw = np.maximum(0, z - .2 * c)
        for i, (k, r, x) in enumerate(ppl):
            t = T.setdefault((k, "27+" if y > 2026 else "-26"), [0] * 6); mv = abs(b[i] - o[i]) > .01
            t[0] += 1; t[1] += abs(o[i] - lw[i]) < .03; t[2] += abs(b[i] - lw[i]) < .03; t[3] += mv; t[4] += mv and abs(b[i] - lw[i]) < .03
            w = abs(b[i] - lw[i]) - abs(o[i] - lw[i])
            if w > .01: t[5] += 1; far.append((round(w, 2), k, y, r, " ".join(f"{q[:9]}={v}" for q, v in x.items() if v), f"none {z[i]:.2f} main {o[i]:.2f} branch {b[i]:.2f} law {lw[i]:.2f}"))
    say("EXTRAS kind | n mainok branchok moved movedok further")
    for k in sorted(T): say(*k, [int(v) for v in T[k]])
    say("far", len(far))
    seen = {}
    for q in sorted(far, key=lambda q: -q[0]):
        if seen.setdefault(q[1], 0) < 3: seen[q[1]] += 1; say(*q)


def homes():
    h = hashlib.sha256(); nmv = 0; ch = {}; up = []; n = 0; nomove = 0
    sysv = CountryTaxBenefitSystem().variables
    names = [v for v in NAMES if v in sysv]
    for y in YEARS:
        rng = np.random.default_rng(5500 + y); hs = []; saver = []
        for j in range(140):
            q = [x for _, x in draw(rng, y, 4)]; k = j % 7
            for x in q: x.pop(G, None)
            old = lambda x: {**x, "age": int(rng.integers(68, 90)), "state_pension": float(rng.uniform(3000, 10000)), W: 0, P: min(x[P], 3600), N: 0}
            kid = {"age": 6}
            fams = [[[q[0]]], [[q[0], q[1]]], [[q[0]], [q[1]]], [[old(q[0])]], [[old(q[0]), old(q[1])]],
                    [[q[0], q[1], kid, kid]], [[q[0], kid], [old(q[1])]]][k]
            house = {"council_tax": 1500.0}
            if j % 3 == 0: house["rent"] = 9000.0
            hs.append((str(rng.choice(list("ESWN"))), fams, house))
            saver.append(any(x.get(I) and x.get(P) for f in fams for x in f))
        o, b = both(y, hs, names); n += len(hs)
        SUMS.append(f"{y}:{o[0].sum():.1f},{o[1].sum():.1f},{o[2].sum():.1f}")
        for q in o[:3]: h.update(np.round(q, 1).tobytes())
        d = {v: b[i] - o[i] for i, v in enumerate(names)}
        for v in names:
            c = ch.setdefault(v, [0, 0., 0.]); m = np.abs(d[v]) > .02
            c[0] += int(m.sum()); c[1] = min(c[1], float(d[v].min())); c[2] = max(c[2], float(d[v].max()))
        m = np.abs(d["household_net_income"]) > .02; nmv += int(m.sum()); nomove += int((m & ~np.array(saver)).sum())
        for i in np.where(d["household_net_income"] > .02)[0]: up.append((y, round(float(d["household_net_income"][i]), 2), hs[i]))
    say("sums", *SUMS)
    say("HOMES checksum", h.hexdigest()[:16], "n", n, "moved", nmv, "moved with no saver-contributor", nomove, "gained", len(up)); [say(u) for u in up[:3]]
    say({k: (v[0], round(v[1], 2), round(v[2], 2)) for k, v in ch.items()})


def named():
    S = {W: 17570, I: 6000}; T = {W: 21570, I: 6000}
    c = [("lon5000", 2026, "E", S, 5000), ("scot5000", 2026, "S", S, 5000), ("scot27", 2027, "S", S, 5000), ("scot27none", 2027, "S", S, 0),
         ("lon27", 2027, "E", S, 5000), ("t5033", 2026, "S", T, 5033), ("t5034", 2026, "S", T, 5034), ("t9000", 2026, "S", T, 9000)]
    c += [(f"d{x}", 2026, "E", {**S, D: x}, 5001) for x in (0, 1, 500, 501)]
    c += [("sd1500", 2026, "S", {**T, D: 1500}, 9000), ("2015", 2015, "E", {W: 15600, I: 6000, D: 9000}, 500),
          ("e20k", 2026, "E", {W: 20000, I: 6000, D: 6000}, 15000), ("s800", 2026, "S", {**S, D: 800}, 10000)]
    c += [(f"{r}{p}", 2026, r, {**S, D: 6000}, p) for r, p in (("E", 10000), ("E", 10001), ("S", 9801), ("S", 9802))]
    for y in (2026, 2027):
        c += [(f"rent{y}{r}{p}", y, r, {R: 18570, I: 6000}, p) for r in "ES" for p in (0, 3600)]
        c += [(f"mix{y}{r}{p}", y, r, {W: 14570, R: 4000, I: 6000}, p) for r in "ES" for p in (0, 5000)]
    out = []
    for nm, y, r, x, p in c:
        (o,), (b,) = both(y, [(r, [[{**x, P: p}]], {})])
        out.append(f"{nm}: {o[0]:.2f}>{b[0]:.2f} law {lawbill(y, [(r, {**x, P: p})])[0]:.2f}")
    for i in range(0, len(out), 5): say(" ; ".join(out[i:i + 5]))
    (o,), (b,) = both(2026, [("E", [[{**S, P: 5000}, {W: 12000}]], {})]); say("couple", o.round(2), b.round(2))
    q = {**S, P: 5000}
    for nm, ref in (("sr0", {"gov.hmrc.income_tax.rates.savings.basic": {"2015-01-01.2035-12-31": 0.0}}),
                    ("lim0", {"gov.hmrc.income_tax.rates.savings_starter_rate.allowance": {"2015-01-01.2035-12-31": 0}}),
                    ("lim7000", {"gov.hmrc.income_tax.rates.savings_starter_rate.allowance": {"2015-01-01.2035-12-31": 7000}})):
        (o,), (b,) = both(2027, [("E", [[q]], {}), ("S", [[q]], {})], reform=ref); say(nm, o.round(2), b.round(2))



def test_round():
    L.clear(); el = "makes_marriage_allowance_election"; m3 = lambda q: "/".join(f"{v:.2f}" for v in q)
    hs = [("E", {W: 17600, I: 4000, P: 7000}, {W: 11300, D: 9600, P: 4800}), ("E", {W: 17000, I: 4000, P: 5000}, {W: 11000, D: 9600, P: 4500}),
          ("E", {W: 17000, I: 5000, P: 5000}, {W: 11000, D: 8000, P: 3600}), ("E", {W: 18000, I: 5000, P: 7000}, {W: 11000, D: 9000, P: 5000}),
          ("W", {W: 16000, I: 4000, P: 4000}, {W: 10000, D: 10000, P: 4000}), ("S", {W: 17600, I: 4000, P: 7000}, {W: 11300, D: 9600, P: 4800}),
          ("E", {W: 16000, I: 3000, P: 3600}, {W: 9000, D: 9000, P: 3600}), ("E", {W: 17600, I: 4000, P: 7000}, {W: 11300, D: 9600, P: 0})]
    for y in (2023, 2024, 2025, 2026, 2027):
        fam = [(r, [[a, b]], {"council_tax": 0}) for r, a, b in hs]
        (o, eo, no), (z, ez, nz) = both(y, fam, ("income_tax", el, "household_net_income"))
        F = []
        for f in ((False, False), (True, False), (False, True)):
            t0, = get(y, [(r, [[{**a, P: 0, el: f[0]}, {**b, P: 0, el: f[1]}]], h) for (r, a, b), (_, _, h) in zip(hs, fam)])
            F.append(np.maximum(0, t0.reshape(-1, 2) - .2 * np.array([[a[P], b[P]] for _, a, b in hs])))
        for i in range(len(hs)):
            j = 2 * i; say(y, i, hs[i][0], "main", m3(o[j:j+2]), "branch", m3(z[j:j+2]), ez[j:j+2].astype(int).tolist(), "law none/A/B", *[m3(q[i]) for q in F], "net", round(float(nz[i] - no[i]), 2))
    pytest.fail("\n".join(L), pytrace=False)
