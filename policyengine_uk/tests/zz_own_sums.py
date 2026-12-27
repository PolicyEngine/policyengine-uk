"""Throwaway: own sums for the low earner's pension payment against the model."""

import numpy as np
import pytest

from policyengine_uk import Simulation

DETAIL = False
SIZE = 2_000
PAY = "low_earners_pension_payment"
SIX = [
    "income_tax_pre_charges",
    "earned_income_tax",
    "earned_taxable_income",
    "non_savings_income_after_allowances",
    "allowances",
    "received_allowances_earned_income",
]
NATIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def build(year, homes, entries=None, **options):
    """homes: list of (region, [person dicts], couple)"""
    people, benunits, households = {}, {}, {}
    i = 0
    for h, (region, members) in enumerate(homes):
        names = []
        for m in members:
            n = f"p{i}"
            extra = {k: v[i] for k, v in (entries or {}).items() if v[i] is not None}
            people[n] = {k: {year: v} for k, v in {"age": 40, **m, **extra}.items()}
            names.append(n)
            i += 1
        benunits[f"b{h}"] = {"members": names}
        households[f"h{h}"] = {"members": names, "region": {year: region}}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        **options,
    )


# ---------- own sums ----------
def rates(sim, year):
    p = sim.tax_benefit_system.parameters(str(year)).gov.hmrc.income_tax
    r = p.rates
    f = lambda a: np.array(a, dtype=float)
    uk = (f(r.uk.thresholds)[1:3], f(r.uk.rates)[:3])
    sc = (f(r.scotland.rates.thresholds)[1:], f(r.scotland.rates.rates))
    w = r.wales
    wa = uk[1] + np.array([w.basic, w.higher, w.additional]) - w.uk_rate_reduction
    return dict(
        L=uk[0],
        uk=uk[1],
        wales=wa,
        scL=sc[0],
        sc=sc[1],
        sav=f([r.savings.basic, r.savings.higher, r.savings.additional]),
        div=f(r.dividends.rates)[:3],
        prop=f([r.property.basic, r.property.higher, r.property.additional]),
        pa=float(p.allowances.personal_allowance.amount),
        da=float(p.allowances.dividend_allowance),
        start=float(r.savings_starter_rate.allowance),
    )


def scale(x, limits, rs):
    """tax on x; limits is a list of arrays"""
    tax = rs[0] * x
    for k, lim in enumerate(limits):
        tax = tax + (rs[k + 1] - rs[k]) * np.maximum(0, x - lim)
    return tax


def least(year, nat, R_, E, P, S, D, A, G, R, X, M, add=None):
    """Least tax over every way to set the deductions A (ITA 2007 s. 25).
    G extends all limits; R (relief at source) extends them where main rates above
    basic apply apart from it. Returns tax and whether the Marriage
    Allowance rate test is met."""
    n = len(E)
    out, ok = np.zeros(n), np.zeros(n, bool)
    add = np.zeros(n) if add is None else add
    order = np.arange(n)
    for sc in (False, True):
        idx = order[(nat == "SCOTLAND") == sc]
        step = 60 if sc else 250
        for a in range(0, len(idx), step):
            j = idx[a : a + step]
            o, c = _least(
                year,
                sc,
                nat[j] == "WALES",
                R_,
                *[v[j, None].astype(float) for v in (E, P, S, D, A, G, R, X, M, add)],
            )
            out[j], ok[j] = o, c
    return out, ok


def _least(year, sc, wales, r, E, P, S, D, A, G, R, X, M, add):
    pre = year < 2027
    A = np.minimum(A, E + P + S + D)
    if pre:
        base, F, A2 = 0 * E, E + P, A
    else:
        k = np.minimum(A, E)
        base, F, A2 = E - k, P, A - k
    T = base + F + S + D - A2
    lims = list(r["L"]) + (list(r["scL"]) if sc else [])
    Rt = R + add
    offs = [G, G + Rt]
    L = [l + o for l in lims for o in offs]
    lo, hi = base + np.maximum(0, F - A2), np.minimum(base + F, T)
    q = L + [l - 1000 for l in L] + [l - 500 for l in L] + [l + 0.01 for l in L]
    q += [lo, hi, base, 0 * E + r["start"], 0 * E]
    w = L + [l - r["da"] for l in L] + [T, T - D, T - r["da"], base + F + S]
    w += [0 * E + v for v in (r["start"], r["start"] + 500, r["start"] + 1000)]
    dg = [0 * E, S, 0 * E + 500, 0 * E + 1000]
    q, w, dg = (
        np.concatenate([np.broadcast_to(v, E.shape) for v in t], 1) for t in (q, w, dg)
    )
    nq, nw, nd = q.shape[1], w.shape[1], dg.shape[1]
    Q = np.concatenate(
        [
            np.repeat(q, nw, 1),
            np.repeat(q, nd, 1),
            np.repeat(w, nd, 1) - np.tile(dg, (1, nw)),
        ],
        1,
    )
    W = np.concatenate(
        [
            np.tile(w, (1, nq)),
            np.repeat(q, nd, 1) + np.tile(dg, (1, nq)),
            np.repeat(w, nd, 1),
        ],
        1,
    )
    Q = np.clip(Q, lo, hi)
    W = np.clip(W, np.maximum(Q, T - D), np.minimum(Q + S, T))
    # tax at each corner
    named = Q if pre else np.broadcast_to(base, Q.shape)
    top = r["scL"][1] if sc else r["L"][0]
    ext = G + Rt * (named > top + G + 0.004)
    U = [l + ext for l in r["L"]]
    if sc:
        SL = [r["scL"][0]] + [l + ext for l in r["scL"][1:]]
        ns = scale(Q, SL, r["sc"])
        # FA 2004 s. 227(4AA)(b)(i): the basic rate from the first pound
        chr_ = np.concatenate([[r["sc"][1]], r["sc"][1:]])
        ch = scale(T + X, SL, chr_) - scale(T, SL, chr_)
        nsok = Q <= r["scL"][2] + ext + 0.004
    else:
        rr = [np.where(wales[:, None], r["wales"][i], r["uk"][i]) for i in range(3)]
        if pre:
            ns = scale(Q, U, rr)
        else:
            ns = scale(base, U, rr) + scale(Q, U, r["prop"]) - scale(base, U, r["prop"])
        ch = scale(T + X, U, rr) - scale(T, U, rr)
        nsok = Q <= U[0] + 0.004
    s, d = W - Q, T - W
    psa = np.where(T > U[1] + 0.004, 0, np.where(T > U[0] + 0.004, 500, 1000))
    st = np.minimum(s, np.maximum(0, r["start"] - Q))
    nil = np.minimum(s - st, psa)
    sv = scale(W, U, r["sav"]) - scale(Q + st + nil, U, r["sav"])
    dn = np.minimum(d, r["da"])
    dv = scale(T + 0 * W, U, r["div"]) - scale(W + dn, U, r["div"])
    cond = (
        nsok
        & ((W <= U[0] + 0.004) | (Q + st + nil >= W - 0.004))
        & ((d <= 0.004) | (T <= U[0] + 0.004))
    )
    five = ns + sv + dv
    f = five - np.minimum(M * cond, five) + ch
    b = np.argmin(np.round(f, 6), 1)
    ii = np.arange(len(b))
    # condition: is there an equally good share that meets the test
    good = (cond & (f <= f[ii, b][:, None] + 1e-6)).any(1)
    return f[ii, b], good


def law(sim, year, nat, pa_zero=None):
    """The payment by own sums for every person, from the household's facts."""
    v = lambda n: np.array(sim.calculate(n, year), dtype=float)
    r = rates(sim, year)
    P, S, D = (
        v("taxable_property_income"),
        v("taxable_savings_interest_income"),
        v("taxable_dividend_income"),
    )
    L = v("trade_loss_relief_against_general_income")
    total = v("net_income_before_trade_loss_relief")
    E = total - P - S - D
    N = np.minimum(
        np.maximum(0, v("employee_pension_contributions")),
        v("taxable_employment_income") + np.maximum(0, v("self_employment_income")),
    )
    R = np.maximum(0, v("pension_contributions_relief") - N)
    G = v("gift_aid_grossed_up")
    X = v("pension_annual_allowance_chargeable_amount")
    given = v("marriage_allowance_relinquished")
    M = v("marriage_allowance_if_income_conditions_met") * 0.2

    def pa(ani, rel):
        a = np.maximum(
            0, np.ceil(r["pa"] - np.maximum(0, np.round(ani, 2) - 100_000) / 2 - 1e-9)
        )
        if pa_zero is not None:
            a = np.where(pa_zero, 0, a)
        return np.maximum(0, a - rel)

    z = 0 * E
    go = lambda e, ani, rel, add=None, x=X: least(
        year, nat, r, e, P, S, D, L + pa(ani, rel), G, R, x, M, add
    )
    net = total - L
    _, ok = go(E, net - G - R, given)
    rel0 = np.where((given > 0) & ~ok, 0, given)
    with_, _ = go(E - N, net - N - G - R, given)
    without, _ = go(E, net - G - R, rel0)
    three_a, _ = go(E, net - N - G - R, rel0)
    three_b, _ = go(E, net - N - G - R, rel0, N)
    step3 = np.where(
        (nat == "SCOTLAND") | (nat == "WALES"), 0, np.maximum(0, three_a - three_b)
    )
    basic = np.where(
        nat == "SCOTLAND",
        r["sc"][1],
        np.where(nat == "WALES", r["wales"][0], r["uk"][0]),
    )
    pay = np.where(
        N > 0, np.maximum(0, basic * N + step3 - np.maximum(0, without - with_)), 0
    )
    pay = np.where(v("age") < 75, pay, 0)
    return np.round(pay, 2), dict(
        E=E,
        N=N,
        R=R,
        G=G,
        X=X,
        P=P,
        S=S,
        D=D,
        L=L,
        given=given,
        M=M,
        saved=without - with_,
        step3=step3,
    )


def person(g):
    k = g.integers(0, 6)
    wages = [
        g.uniform(500, 17_000),
        g.uniform(36_000, 62_000),
        g.uniform(90_000, 145_000),
        g.uniform(0, 180_000),
        g.uniform(12_000, 16_500),
        g.uniform(17_000, 55_000),
    ][k]
    wages = float(round(wages, int(g.integers(0, 3))))
    s = g.integers(0, 5)
    share = [
        g.uniform(0.01, 0.1),
        g.uniform(0, 1),
        1.0,
        g.uniform(0.5, 1),
        g.uniform(0.02, 0.3),
    ][s]
    p = {
        "employment_income": wages,
        "employee_pension_contributions": min(wages, float(round(wages * share, 2))),
    }
    if g.random() < 0.45:
        p["personal_pension_contributions"] = float(
            round(g.choice([g.uniform(50, 3_000), g.uniform(500, 20_000)]), 2)
        )
    if g.random() < 0.4:
        p["savings_interest_income"] = float(
            round(
                g.choice(
                    [g.uniform(1, 2_000), g.uniform(1_000, 9_000), g.uniform(0, 45_000)]
                ),
                2,
            )
        )
    if g.random() < 0.4:
        p["dividend_income"] = float(
            round(
                g.choice(
                    [g.uniform(1, 1_500), g.uniform(500, 25_000), g.uniform(0, 60_000)]
                ),
                2,
            )
        )
    if g.random() < 0.25:
        p["property_income"] = float(round(g.uniform(0, 30_000), 2))
    if g.random() < 0.25:
        p["gift_aid"] = float(
            round(g.choice([g.uniform(10, 800), g.uniform(500, 8_000)]), 2)
        )
    if g.random() < 0.15:
        p["self_employment_income"] = float(round(g.uniform(-12_000, 20_000), 2))
    if g.random() < 0.08:
        p["private_pension_income"] = float(round(g.uniform(0, 20_000), 2))
    return p


def draw(year, n, seed=1226):
    g = np.random.default_rng([seed, year])
    homes = []
    for _ in range(n):
        region = NATIONS[g.integers(0, 4)]
        members = [person(g)]
        if g.random() < 0.35:
            t = g.random()
            if t < 0.6:
                members.append(
                    {"employment_income": float(round(g.uniform(0, 13_500), 2))}
                )
            elif t < 0.8:
                members.append(
                    {"employment_income": float(round(g.uniform(14_000, 45_000), 2))}
                )
            else:
                members.append(person(g))
        homes.append((region, members))
    return homes


def nations(homes):
    return np.array([r for r, m in homes for _ in m])


def flat(homes):
    return [p for _, m in homes for p in m]


def score(got, want, tol=0.03):
    """head against law; main pays nothing, so further than main means got > 2 x law"""
    over = got - want
    further = (np.abs(over) > want + tol) & (over > 0)
    return further, over
