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
                year, sc, nat[j] == "WALES", R_, *[v[j, None].astype(float) for v in (E, P, S, D, A, G, R, X, M, add)]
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
    q, w, dg = (np.concatenate([np.broadcast_to(v, E.shape) for v in t], 1) for t in (q, w, dg))
    nq, nw, nd = q.shape[1], w.shape[1], dg.shape[1]
    Q = np.concatenate([np.repeat(q, nw, 1), np.repeat(q, nd, 1), np.repeat(w, nd, 1) - np.tile(dg, (1, nw))], 1)
    W = np.concatenate([np.tile(w, (1, nq)), np.repeat(q, nd, 1) + np.tile(dg, (1, nq)), np.repeat(w, nd, 1)], 1)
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
    cond = nsok & ((W <= U[0] + 0.004) | (Q + st + nil >= W - 0.004)) & ((d <= 0.004) | (T <= U[0] + 0.004))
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
    P, S, D = v("taxable_property_income"), v("taxable_savings_interest_income"), v("taxable_dividend_income")
    L = v("trade_loss_relief_against_general_income")
    total = v("net_income_before_trade_loss_relief")
    E = total - P - S - D
    N = np.minimum(np.maximum(0, v("employee_pension_contributions")), v("taxable_employment_income") + np.maximum(0, v("self_employment_income")))
    R = np.maximum(0, v("pension_contributions_relief") - N)
    G = v("gift_aid_grossed_up")
    X = v("pension_annual_allowance_chargeable_amount")
    given = v("marriage_allowance_relinquished")
    M = v("marriage_allowance_if_income_conditions_met") * 0.2

    def pa(ani, rel):
        a = np.maximum(0, np.ceil(r["pa"] - np.maximum(0, np.round(ani, 2) - 100_000) / 2 - 1e-9))
        if pa_zero is not None:
            a = np.where(pa_zero, 0, a)
        return np.maximum(0, a - rel)

    z = 0 * E
    go = lambda e, ani, rel, add=None, x=X: least(year, nat, r, e, P, S, D, L + pa(ani, rel), G, R, x, M, add)
    net = total - L
    _, ok = go(E, net - G - R, given)
    rel0 = np.where((given > 0) & ~ok, 0, given)
    with_, _ = go(E - N, net - N - G - R, given)
    without, _ = go(E, net - G - R, rel0)
    three_a, _ = go(E, net - N - G - R, rel0)
    three_b, _ = go(E, net - N - G - R, rel0, N)
    step3 = np.where((nat == "SCOTLAND") | (nat == "WALES"), 0, np.maximum(0, three_a - three_b))
    basic = np.where(nat == "SCOTLAND", r["sc"][1], np.where(nat == "WALES", r["wales"][0], r["uk"][0]))
    pay = np.where(N > 0, np.maximum(0, basic * N + step3 - np.maximum(0, without - with_)), 0)
    pay = np.where(v("age") < 75, pay, 0)
    return np.round(pay, 2), dict(E=E, N=N, R=R, G=G, X=X, P=P, S=S, D=D, L=L, given=given, M=M, saved=without - with_, step3=step3)


def person(g):
    k = g.integers(0, 6)
    wages = [
        g.uniform(500, 17_000), g.uniform(36_000, 62_000), g.uniform(90_000, 145_000),
        g.uniform(0, 180_000), g.uniform(12_000, 16_500), g.uniform(17_000, 55_000),
    ][k]
    wages = float(round(wages, int(g.integers(0, 3))))
    s = g.integers(0, 5)
    share = [g.uniform(0.01, 0.1), g.uniform(0, 1), 1.0, g.uniform(0.5, 1), g.uniform(0.02, 0.3)][s]
    p = {"employment_income": wages, "employee_pension_contributions": min(wages, float(round(wages * share, 2)))}
    if g.random() < 0.45:
        p["personal_pension_contributions"] = float(round(g.choice([g.uniform(50, 3_000), g.uniform(500, 20_000)]), 2))
    if g.random() < 0.4:
        p["savings_interest_income"] = float(round(g.choice([g.uniform(1, 2_000), g.uniform(1_000, 9_000), g.uniform(0, 45_000)]), 2))
    if g.random() < 0.4:
        p["dividend_income"] = float(round(g.choice([g.uniform(1, 1_500), g.uniform(500, 25_000), g.uniform(0, 60_000)]), 2))
    if g.random() < 0.25:
        p["property_income"] = float(round(g.uniform(0, 30_000), 2))
    if g.random() < 0.25:
        p["gift_aid"] = float(round(g.choice([g.uniform(10, 800), g.uniform(500, 8_000)]), 2))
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
                members.append({"employment_income": float(round(g.uniform(0, 13_500), 2))})
            elif t < 0.8:
                members.append({"employment_income": float(round(g.uniform(14_000, 45_000), 2))})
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


@pytest.mark.parametrize("seed", range(1, 4))
def test_draw(seed):
    out = [f"SEED {seed}"]
    for year in range(2024, 2031):
        homes = draw(year, SIZE, seed=seed)
        sim = build(year, homes)
        nat = nations(homes)
        got = np.array(sim.calculate(PAY, year), dtype=float)
        want, f = law(sim, year, nat)
        far, over = score(got, want)
        who = flat(homes)
        line = (
            f"Y{year} n {len(got)} np {(f['N'] > 0).sum()} paid {(got > 0).sum()} law {(want > 0.004).sum()} above {(over > 0.03).sum()}/{over.max():.2f}"
            f" below {(over < -0.03).sum()}/{-over.min():.2f} FAR {far.sum()}"
        )
        tax = np.array(sim.calculate("income_tax_pre_charges", year), dtype=float)
        ent = build(year, homes, {"income_tax_pre_charges": [float(x) for x in tax]})
        g1 = np.array(ent.calculate(PAY, year), dtype=float)
        far1, over1 = score(g1, want)
        line += f" | ENT paid {(g1 > 0).sum()} same {(np.abs(g1 - got) <= 0.02).sum()} FAR {far1.sum()} {over1[far1].sum():.2f} lost {((g1 < got - 0.02)).sum()} of them tax nil {((g1 < got - 0.02) & (tax == 0)).sum()}"
        el = "makes_marriage_allowance_election"
        e0, e1 = (np.array(q.calculate(el, year), dtype=float) for q in (sim, ent))
        hh = np.repeat(np.arange(len(homes)), [len(m) for _, m in homes])
        flip = np.isin(hh, hh[e0 != e1])
        line += f" flips among FAR {(far1 & flip).sum()} flipped people {flip.sum()} max {np.where(far1, over1, 0).max():.2f}"
        t0, t1 = (np.array(q.calculate("income_tax", year), dtype=float) for q in (sim, ent))
        out.append(line)
        if seed == 1:
            for k in np.flatnonzero(far1)[:2]:
                m = np.flatnonzero(hh == hh[k])
                out.append(f" F {nat[k][:2]} person {k - m[0]} pays {got[m]}->{g1[m]} elects {e0[m]}->{e1[m]} income tax {np.round(t0[m], 2)}->{np.round(t1[m], 2)} entered {np.round(tax[m], 2)}")
                out.append(f"   {[who[z] for z in m]}")
        worst = np.argsort(-over)[:1] if far.sum() == 0 else np.flatnonzero(far)[:3]
        for i in worst:
            if over[i] > 0.03:
                out.append(f" + {nat[i][:2]} head {got[i]:.2f} law {want[i]:.2f} saved {f['saved'][i]:.2f} s3 {f['step3'][i]:.2f} given {f['given'][i]:.0f} M {f['M'][i]:.0f} X {f['X'][i]:.0f} {who[i]}")
        i = int(np.argmin(over))
        if over[i] < -0.03 and seed == 1:
            out.append(f" - {nat[i][:2]} head {got[i]:.2f} law {want[i]:.2f} saved {f['saved'][i]:.2f} s3 {f['step3'][i]:.2f} X {f['X'][i]:.0f} {who[i]}")
    pytest.fail("\n".join(l[:300] for l in out if l.startswith("Y")), pytrace=False)


def entered(year, homes, base, kind, names, g):
    n = len(base["n"])
    keep = np.ones(n, bool)
    if kind.startswith("half"):
        keep = g.random(n) < 0.5
    out = {}
    for name in names:
        v = base[name].copy()
        if kind.endswith("wrong"):
            v = np.round(v * g.uniform(0.3, 1.9, n) + g.choice([0, 500], n), 2)
        if kind.endswith("zero"):
            v = v * 0
        out[name] = [float(x) if k else None for x, k in zip(v, keep)]
    return out, keep


@pytest.mark.parametrize("year", [2025, 2027])
@pytest.mark.parametrize("kind", ["right", "wrong", "zero", "half right", "half wrong", "half zero"])
def test_entries(year, kind):
    homes = draw(year, 330, seed=77)
    nat = nations(homes)
    plain = build(year, homes)
    want, f = law(plain, year, nat)
    got0 = np.array(plain.calculate(PAY, year), dtype=float)
    base = {n: np.array(plain.calculate(n, year), dtype=float) for n in SIX}
    base["n"] = nat
    g = np.random.default_rng(5)
    fur0, _ = score(got0, want)
    detail = []
    lines = [f"ENTRIES {year} {kind}: people {len(nat)} without entries paid {(got0 > 0).sum()} further {fur0.sum()}"]
    for names in [[n] for n in SIX] + [SIX]:
        e, keep = entered(year, homes, base, kind, names, g)
        sim = build(year, homes, e)
        got = np.array(sim.calculate(PAY, year), dtype=float)
        far, over = score(got, want)
        up = got - got0
        i = int(np.argmax(over))
        lab = names[0] if len(names) == 1 else "ALL"
        ch = ["makes_marriage_allowance_election", "marriage_allowance_relinquished", "marriage_allowance", "personal_allowance", "allowances", "income_tax", "uses_property_allowance"]
        for k in np.flatnonzero(far | ((over > 0.02) & (up > 0.02)))[:3]:
            hh = np.cumsum([0] + [len(m) for _, m in homes])
            a = hh[np.searchsorted(hh, k, side="right") - 1]
            b = hh[np.searchsorted(hh, k, side="right")]
            detail.append(f" {lab}: person {k - a} {nat[k][:2]} {'FURTHER' if far[k] else 'over'} head {got[k]:.2f} plain {got0[k]:.2f} law {want[k]:.2f} home {flat(homes)[a:b]}")
            for c in ch:
                x0, x1 = np.array(plain.calculate(c, year), dtype=float)[a:b], np.array(sim.calculate(c, year), dtype=float)[a:b]
                if not np.allclose(x0, x1, atol=0.01):
                    detail.append(f"     {c}: plain {x0} entered {x1}")
            detail.append(f"     entries {[(n, e[n][a:b]) for n in names[:1]]}")
        lines.append(
            f" {names[0] if len(names) == 1 else 'ALL SIX':36} paid {(got > 0).sum():3} same {(np.abs(up) <= 0.02).sum():3} more {(up > 0.02).sum():3} less {(up < -0.02).sum():3}"
            f" (own zero {((up < -0.02) & (base[names[0]] == 0) & keep).sum():3}, omitted {((up < -0.02) & ~keep).sum():3}) FURTHER {far.sum()} max over {over[i]:.2f}"
        )
    pytest.fail("\n".join([lines[0]] + [l[:700] for l in (detail if DETAIL else lines[1:])]), pytrace=False)


def test_by_hand():
    lines = ["BY HAND"]
    W = [20_000, 30_000, 40_000, 50_000]
    ppl = [
        dict(employment_income=w, employee_pension_contributions=600, personal_pension_contributions=1_000,
             savings_interest_income=500, income_tax_pre_charges=(w - 13_170) * 0.2) for w in W
    ]
    homes = [("LONDON", [p]) for p in ppl]
    s = build(2025, homes)
    lines.append(f" four, tax entered: {np.array(s.calculate(PAY, 2025))} hnet {np.round(s.calculate('household_net_income', 2025), 2)} tax {s.calculate('income_tax', 2025)}")
    off = build(2025, homes, reform={"gov.hmrc.pensions.low_earners_pension_payment.in_effect": {"2024-01-01.2040-01-01": False}})
    lines.append(f"   payment switched off hnet {np.round(off.calculate('household_net_income', 2025), 2)}")
    # entered facts: no Personal Allowance (ITA 2007 s. 56, s. 809G), as an input
    w = lambda pay, n, **k: dict(employment_income=pay, employee_pension_contributions=n, **k)
    cases = [
        ("PA 0 entered, 12000/600", "LONDON", w(12_000, 600, personal_allowance=0), 0),
        ("PA 0 entered, 12000/600 +100 personal", "LONDON", w(12_000, 600, personal_pension_contributions=100, personal_allowance=0), 0),
        ("PA 0 entered, 12000/12000", "LONDON", w(12_000, 12_000, personal_allowance=0), 0),
        ("PA 0 entered, 12000/600, 20000 other pension", "LONDON", w(12_000, 600, private_pension_income=20_000, personal_pension_contributions=100, personal_allowance=0), 0),
        ("PA 0 entered, 3000/600 Scot", "SCOTLAND", w(3_000, 600, personal_allowance=0), 6),
        ("PA 0 entered, 13000/600 +100", "LONDON", w(13_000, 600, personal_pension_contributions=100, personal_allowance=0), 0),
        ("allowances = relief only 700, 12000/600 +100", "LONDON", w(12_000, 600, personal_pension_contributions=100, allowances=700), 0),
        ("allowances = relief only 12000, 12000/12000", "LONDON", w(12_000, 12_000, allowances=12_000), 0),
        ("received_allowances_earned 700, 12000/600 +100", "LONDON", w(12_000, 600, personal_pension_contributions=100, received_allowances_earned_income=700), 0),
        ("PA 6000 entered, 12000/600 +100", "LONDON", w(12_000, 600, personal_pension_contributions=100, personal_allowance=6_000), 0),
        ("PA right, 12000/600", "LONDON", w(12_000, 600, personal_allowance=12_570), 120),
        ("tax 0 entered 12000/600", "LONDON", w(12_000, 600, income_tax_pre_charges=0), 120),
        ("tax 0.01 entered 12000/600", "LONDON", w(12_000, 600, income_tax_pre_charges=0.01), 120),
        ("income_tax 0 entered 12000/600", "LONDON", w(12_000, 600, income_tax=0), 120),
        ("tax 0 entered 13000/600 (tax 0? no 0)", "LONDON", w(13_000, 600, income_tax_pre_charges=0), 34),
        ("MA 1260 entered alone 13800/600", "LONDON", w(13_800, 600, marriage_allowance=1_260), 120),
        ("other credits 246 13800/600", "LONDON", w(13_800, 600, other_tax_credits=246), 120),
    ]
    for label, region, p, want in cases:
        s = build(2025, [(region, [p])])
        lines.append(f" {label}: head {float(s.calculate(PAY, 2025)[0]):.2f} law {want}")
    # couples: entered allowance nil for both while the model makes the election
    for label, extra in [("MA 0 entered", {"marriage_allowance": 0}), ("MA reduction 0 entered", {"marriage_allowance_tax_reduction": 0}), ("no entry", {}), ("would not claim", {"would_claim_marriage_allowance": False})]:
        s = build(2025, [("LONDON", [w(9_000, 0, **extra), w(13_800, 600, personal_pension_contributions=100, **extra)])])
        lines.append(f" couple 9000 & 13800/600+100, {label}: head {np.array(s.calculate(PAY, 2025))} tax {np.array(s.calculate('income_tax', 2025))}")
    pytest.fail("\n".join(lines), pytrace=False)
