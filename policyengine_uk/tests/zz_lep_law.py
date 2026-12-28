"""Throwaway: the payment by FA 2004 s. 193A, written from the Acts for arrays of people."""

import itertools

import numpy as np

EPS = 0.004


def pa_of(ani, p):
    cut = np.maximum(0, np.round(ani, 2) - 100_000) / 2
    return np.maximum(0, np.ceil(np.round(p["pa"] - cut, 6)))


def scale(x, limits, rates):
    """Tax on x: rates[k] applies between limits[k-1] and limits[k]."""
    tax, low = 0.0, 0.0
    for k, r in enumerate(rates):
        top = limits[k] if k < len(limits) else np.inf
        tax = tax + r * np.clip(x - low, 0, top - low)
        low = top
    return tax


def least(f, p, C, pa, extra=0.0, plain=False, need_basic=False, S_uk=True, s424=False):
    """The least liability over the ways to set allowances (ITA s. 25(2), (3A)).

    f: facts. C: net pay relief. extra: a further contribution in s. 192(4).
    plain: married couple's allowance and community investment relief nil."""
    y = p["year"]
    scot = f["nation"] == "S"
    o0 = np.maximum(0, f["O"] - C)
    P, V, D = f["P"], f["V"], f["D"]
    total = o0 + P + V + D
    A = np.minimum(pa + f["blind"] + f["loss"], total)
    X = total - A
    G, R = f["gift"], f["R"]
    L1, L2 = p["L1"], p["L2"]
    sl, sr = p["sl"], p["sr"]
    sb = p["sb"]  # index of the Scottish basic rate
    low = np.where(scot, sl[sb], L1)
    citr = np.zeros_like(o0) if plain else f["citr"]
    mca = np.zeros_like(o0) if plain else f["mca"]
    ati = np.maximum(0, f["O"] - C - f["loss"] + P - pa - f["blind"])
    # The Pension Tax Allowance of Budget 2026: a Step 6 reduction the section does not name
    pta = np.maximum(0, f["pta"] - (f["O"] - C + P + V + D - p["pt0"]) / 3 * (f["O"] - C + P + V + D > p["pt0"]))
    fin = p["fin"] * np.minimum(np.minimum(f["fin"], P), ati)

    def liability(o, q, v, d):
        ns = o + q
        base = np.where(scot | (y < 2027), ns, o)
        ext = np.where(base > low + G + EPS, R + extra, 0)
        g = G + ext
        gu = np.where(scot & (not S_uk), G, g)
        l1, l2 = L1 + gu, L2 + gu
        # Step 4
        lims = [sl[k] + (g if k >= sb else 0) for k in range(len(sl))]
        s_tax = scale(ns, lims, sr)
        if y >= 2027:
            u_tax = scale(o, [l1, l2], p["uk"]) + scale(o + q, [l1, l2], p["prop"]) - scale(o, [l1, l2], p["prop"])
            lo = scale(o, lims, sr)
            s_tax = lo + scale(ns, lims, p["sprop"]) - scale(o, lims, p["sprop"])
        else:
            u_tax = scale(ns, [l1, l2], p["uk"])
        tax = np.where(scot, s_tax, u_tax)
        zero = np.clip(5_000 - ns, 0, v)
        sa = np.where(X > l2 + EPS, 0, np.where(X > l1 + EPS, 500, 1_000))
        nil = np.minimum(v - zero, sa)
        a = ns + zero + nil
        b = ns + v
        tax = tax + scale(b, [l1, l2], p["sav"]) - scale(a, [l1, l2], p["sav"])
        c = b + np.minimum(d, p["da"])
        tax = tax + scale(b + d, [l1, l2], p["div"]) - scale(c, [l1, l2], p["div"])
        # Steps 5, 6
        only_basic = (
            np.where(scot, ns <= lims[p["si"]] + EPS, ns <= l1 + EPS)
            & ((d <= EPS) | (X <= l1 + EPS))
            & (np.maximum(a, l1) >= b - EPS)
        )
        ma = np.where(only_basic, f["ma"], 0)
        gt = 0.2 * G
        inv = np.minimum(citr, np.maximum(0, tax - gt)) if s424 else citr
        left = np.maximum(0, tax - ma - mca - inv - fin - f["other"] - pta)
        # Step 7
        if s424:
            left = left + np.maximum(0, gt - left)
        ax = f["excess"]
        su = [lims[k] for k in range(sb, len(lims))]
        u_ch = scale(X + ax, [l1, l2], p["uk"]) - scale(X, [l1, l2], p["uk"])
        s_ch = scale(X + ax, su, sr[sb:]) - scale(X, su, sr[sb:])
        return left + np.where(scot, s_ch, u_ch), only_basic

    z = np.zeros_like(X)
    lg = low + G
    vs = [z, V, z + 500, z + 1_000, z + 5_500, z + 6_000, X - 5_000, X - lg, X - lg - 0.01, X - lg - R - extra, "o0"]
    ds = [z, D, z + p["da"], X - L1 - G, X - L1 - G - R - extra, X - 5_500, X - 6_000, "fill", "fillp", "limit"]
    ps = [P, z, "lim"]
    if scot.any():
        for k in range(len(sl)):
            vs += [X - sl[k] - (G if k >= sb else 0)]
    best = np.full_like(X, np.inf)
    need = np.maximum(0, o0 - A) if y >= 2027 else None
    for v_, d_, q_ in itertools.product(vs, ds, ps):
        if isinstance(d_, str):
            v0 = np.maximum(0, X - o0 - P) if isinstance(v_, str) else v_
            room = X - np.clip(v0, 0, np.minimum(V, X)) - (P if d_ == "fillp" else lg if d_ == "limit" else 0)
            d = np.clip(room, 0, np.minimum(D, X))
        else:
            d = np.clip(d_, 0, np.minimum(D, X))
        if isinstance(v_, str):
            v = X - d - o0 - P if v_ == "o0" else v_
        else:
            v = v_
        for shift in (0, 1):
            vv = np.clip(v - (d if shift else 0), 0, np.minimum(V, X - d))
            rest = X - d - vv
            q = np.clip(rest - lg, 0, P) if isinstance(q_, str) else np.minimum(q_, rest)
            o = rest - q
            if need is not None:
                q = rest - np.minimum(need, rest)
                o = np.minimum(need, rest)
            over = np.maximum(0, o - o0)
            o = o - over
            t = np.minimum(over, P - np.minimum(q, P)); q2 = q + t; over = over - t
            back = np.maximum(0, q2 - P); q2 = q2 - back; over = over + back
            t = np.minimum(over, V - vv); v2 = vv + t; over = over - t
            t = np.minimum(over, D - d); d2 = d + t; over = over - t
            ok = over < 1e-6
            if need is not None:
                ok &= np.abs(o - np.minimum(need, X)) < 1e-6
            if not ok.any():
                continue
            l, basic = liability(o, q2, v2, d2)
            if need_basic:
                ok &= basic
            best = np.where(ok & (l < best), l, best)
    return best


def payment(f, p, S_uk=True, s424=False, detail=False):
    C = f["C"]
    kw = dict(S_uk=S_uk, s424=s424)
    ani0 = f["O"] - f["loss"] + f["P"] + f["V"] + f["D"] - f["gift"] - f["R"]
    ani1 = ani0 - C
    pa0, pa1 = pa_of(ani0, p), pa_of(ani1, p)
    gives = f["gives"]
    cut0 = np.minimum(gives, pa0)
    # ITA s. 55C(1)(c), (ca): could they elect without the relief?
    can = least(f, p, 0, pa0 - cut0, need_basic=True, **kw) <= least(f, p, 0, pa0 - cut0, **kw) + 0.01
    pa0h = pa0 - np.where(can, cut0, 0)
    pa1h = pa1 - np.minimum(gives, pa1)

    def charges(ani, C):
        pct = np.clip(np.floor(np.round((np.round(ani, 2) - p["cb0"]) / p["cbstep"], 6)), 0, 100)
        cb = np.floor(np.round(pct / 100 * np.floor(f["cb"]), 6)) * (np.round(ani, 2) > np.round(f["partner_ani"], 2) - f["first"] * 0.005)
        ti = f["O"] - C + f["P"] + f["V"] + f["D"]
        return cb + np.where(ti > p["wf0"] + EPS, f["wf"], 0) * p["wf"]

    saved_c = charges(ani0, 0) - charges(ani1, C)
    b = least(f, p, 0, pa0h, **kw)
    a = least(f, p, C, pa1h, **kw)
    saved = b - a
    two = (f["citr"] > 0) | (f["mca"] > 0)
    if two.any():
        bb = least(f, p, 0, pa0h, plain=True, **kw)
        aa = least(f, p, C, pa1h, plain=True, **kw)
        saved = np.where(two, np.maximum(saved, bb - aa), saved)
    step1 = 0.2 * C
    # Step 3: s. 192(4), England and Northern Ireland
    pah = pa1 - np.where(can, np.minimum(gives, pa1), 0)
    t1 = least(f, p, 0, pah, **kw)
    t2 = least(f, p, 0, pah, extra=C, **kw)
    named = (f["nation"] == "E") | (f["nation"] == "N")
    step3 = np.where(named, np.maximum(0, t1 - t2), 0)
    pay = np.where(C > 0, np.maximum(0, step1 + step3 - np.maximum(0, saved + saved_c)), 0)
    if detail:
        return pay, dict(before=b, after=a, charges=saved_c, step3=step3, can=can, pa0=pa0h, pa1=pa1h)
    return pay


def params(year, get=None):
    s = {2024: [2_306, 13_991, 31_092, 62_430, 125_140], 2025: [2_827, 14_921, 31_092, 62_430, 125_140]}.get(year, [3_967, 16_956, 31_092, 62_430, 125_140])
    late = year >= 2027
    div = [0.0875, 0.3375, 0.3935] if year < 2026 else [0.1075, 0.3575, 0.3935]
    sr = [0.19, 0.20, 0.21, 0.42, 0.45, 0.48]
    p = dict(year=year, pa=12_570, L1=37_700, L2=125_140, uk=[0.2, 0.4, 0.45], prop=[0.22, 0.42, 0.47], sav=[0.22, 0.42, 0.47] if late else [0.2, 0.4, 0.45],
             div=div, da=500, sl=s, sr=sr, sprop=[r + 0.02 for r in sr], sb=1, si=2, pt0=1e9, fin=0.22 if late else 0.2,
             cb0=60_000, cbstep=200, wf0=35_000, wf=1 if year >= 2025 else 0)
    if get:
        p.update(get)
    return p


KEYS = ("O P V D fin gift R C citr mca other excess blind loss gives ma cb wf partner_ani first pta").split()


def facts(nation, rows):
    f = {k: np.array([float(r.get(k, 0)) for r in rows]) for k in KEYS}
    f["nation"] = np.array(nation)
    return f
