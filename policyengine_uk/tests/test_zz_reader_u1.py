"""Throwaway reader's test: made-up homes only."""
import hashlib
from collections import Counter, defaultdict

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.utils import income_tax as it_mod
from policyengine_uk.utils import income_tax_allocation as al_mod

W, I, D, P, N = ("employment_income", "savings_interest_income", "dividend_income",
                 "personal_pension_contributions", "employee_pension_contributions")
HAS = hasattr(it_mod, "starting_rate_limit_used_by_relief_at_source")
REGION = {"E": "LONDON", "S": "SCOTLAND", "W": "WALES", "N": "NORTHERN_IRELAND"}
PARAMS = CountryTaxBenefitSystem().parameters


class as_main:
    """The same code with the adjustment set to nil, which is main."""

    def __enter__(self):
        self.old = getattr(it_mod, "starting_rate_limit_used_by_relief_at_source", None)
        if self.old:
            for m in (it_mod, al_mod):
                m.starting_rate_limit_used_by_relief_at_source = lambda person, period: np.zeros(person.count)

    def __exit__(self, *a):
        if self.old:
            for m in (it_mod, al_mod):
                m.starting_rate_limit_used_by_relief_at_source = self.old


def sim(year, homes, reform=None):
    """homes: list of (region, [family: [person facts]], house facts)"""
    pe, bu, hh = {}, {}, {}
    for h, (region, fams, house) in enumerate(homes):
        names = []
        for f, fam in enumerate(fams):
            mem = []
            for i, facts in enumerate(fam):
                n = f"p{h}_{f}_{i}"
                pe[n] = {k: {year: v} for k, v in {"age": 45, **facts}.items()}
                mem.append(n)
            bu[f"b{h}_{f}"] = {"members": mem}
            names += mem
        hh[f"h{h}"] = {"members": names, "region": {year: REGION[region]}, **{k: {year: v} for k, v in house.items()}}
    return Simulation(situation=dict(people=pe, benunits=bu, households=hh), reform=reform)


def get(s, year, name):
    return np.asarray(s.calculate(name, year), dtype=float)


def law(year, nation, ns, sv, dv, allow, psa, ras, gift, extend=True):
    """Income Tax by ITA 2007 ss. 10-16, 23, 25 with FA 2004 s. 192, least-tax share, less 20% at source."""
    t = PARAMS(f"{year}-06-01").gov.hmrc.income_tax
    uk = [float(x) for x in t.rates.uk.thresholds[1:3]]
    sc = t.rates.scotland.rates if nation == "S" else t.rates.uk
    th, ra = [float(x) for x in sc.thresholds], [float(x) for x in sc.rates]
    first_ext = 1 if nation != "S" or len(th) == 3 else 2
    sr = [float(t.rates.savings.basic), float(t.rates.savings.higher), float(t.rates.savings.additional)]
    dr = [float(x) for x in t.rates.dividends.rates[:3]]
    da = float(t.allowances.dividend_allowance)
    A = allow
    T = np.maximum(0, ns + sv + dv - A)
    e = (ras if extend else 0) + gift
    L1, L2 = uk[0] + e, uk[1] + e
    lo, hi = np.maximum(0, ns - A), np.minimum(ns, T)
    K = lambda v: np.broadcast_to(np.asarray(v, float), ns.shape)
    H = [K(x) for x in (T, T - dv, L1, L2, 5000 + psa, L1 - da, L2 - da, T - da)]
    if year >= 2027:
        X = [lo]
    else:
        X = [lo, hi, K(5000)] + [K(x + (e if i >= first_ext else 0)) for i, x in enumerate(th) if i] + [L1 - psa, L2 - psa]
        X += H + [h - psa for h in H] + [h - sv for h in H]
    best = np.full(ns.shape, np.inf)

    def band(a, b, lims, rates):
        tax = 0
        for i, r in enumerate(rates):
            up = lims[i + 1] if i + 1 < len(rates) else np.inf
            tax = tax + r * np.maximum(0, np.minimum(b, up) - np.maximum(a, lims[i]))
        return tax

    for x in X:
        x = np.clip(x, lo, np.maximum(lo, hi))
        wl, wh = np.maximum(x, T - dv), np.minimum(T, x + sv)
        for w in H + [x + psa, x + sv, x]:
            w = np.clip(w, wl, np.maximum(wl, wh))
            f = band(0, x, [th[0]] + [q + (e if i + 1 >= first_ext else 0) for i, q in enumerate(th[1:])], ra)
            n = np.minimum(w, np.maximum(x, 5000) + psa)
            f = f + band(n, w, [0, L1, L2], sr)
            f = f + band(np.minimum(T, w + da), T, [0, L1, L2], dr)
            ok = (wl <= wh + 1e-6)
            best = np.where(ok & (f < best), f, best)
    return best - 0.2 * ras


def singles(year, nation, seed, n, divs, high=False):
    r = np.random.default_rng(seed)
    t = PARAMS(f"{year}-06-01").gov.hmrc.income_tax
    pa = float(t.allowances.personal_allowance.amount)
    w = np.where(r.random(n) < 0.6, pa + r.uniform(-3000, 9000, n), r.uniform(0, 70000 if high else 30000, n))
    w = np.where(r.random(n) < 0.1, pa + r.choice([0, 1, 4999, 5000, 5001], n), w)
    pen = np.where(r.random(n) < 0.15, r.uniform(0, 12000, n), 0)
    s = np.where(r.random(n) < 0.8, r.uniform(0, 14000, n), r.choice([0, 1, 1000, 5000, 6000, 6001], n))
    d = np.zeros(n)
    if divs:
        d = np.where(r.random(n) < 0.8, r.uniform(0, 12000, n), r.choice([0, 1, 499, 500, 501, 1000, 2000, 2001, 5000, 5001], n))
    np_ = np.where(r.random(n) < 0.2, np.minimum(w, r.uniform(0, 6000, n)), 0)
    p = np.where(r.random(n) < 0.85, r.uniform(0, 1, n) * np.minimum(30000, np.maximum(3600, w - np_)), 0)
    edge = r.random(n) < 0.12
    p = np.where(edge, np.maximum(0, w + pen - np_ - pa) + r.choice([-1, 0, 1], n), p)
    p = np.clip(p, 0, np.maximum(3600, w) - np_)
    p = np.maximum(p, 0)
    g = np.where(r.random(n) < 0.1, r.uniform(0, 2000, n), 0)
    rd = lambda v: np.round(v, 2)
    return [dict(zip((W, "private_pension_income", I, D, N, P, "gift_aid"), map(float, row))) for row in zip(*map(rd, (w, pen, s, d, np_, p, g)))]


def out(lines, tag):
    return lines


def show(lines, tag):
    pytest.fail("\n".join(["", f"@@{tag}"] + lines), pytrace=False)


CASES = [(y, n, d) for y in (2015, 2016, 2017, 2018, 2019, 2021, 2022, 2024, 2026, 2027) for n in "ES" for d in (0, 1)]
CASES += [(2026, "W", 1), (2023, "N", 1), (2028, "S", 0), (2030, "E", 1), (2030, "S", 1)]


def one_law(year, nation, divs):
    n = 700
    ps = singles(year, nation, year * 7 + ord(nation) + divs, n, divs, high=divs)
    homes = [(nation, [[p]], {}) for p in ps]
    a = sim(year, homes)
    aa = get(a, year, "personal_pension_contributions_tax")
    new = get(a, year, "income_tax") - aa
    with as_main():
        old = get(sim(year, homes), year, "income_tax") - aa
    dig = hashlib.sha256(np.round(old, 1).tobytes()).hexdigest()[:10]
    G = lambda k: np.array([p[k] for p in ps])
    ras = np.minimum(G(P), np.maximum(0, get(a, year, "pension_contributions_relief") - G(N)))
    ns = G(W) + G("private_pension_income") - G(N)
    chk = np.abs(get(a, year, "net_income") - (G(W) + G("private_pension_income") + G(I) + G(D))).max()
    L = law(year, nation, ns, G(I), G(D), get(a, year, "personal_allowance"), get(a, year, "savings_allowance") if year > 2015 else np.zeros(n), ras, get(a, year, "gift_aid_grossed_up"))
    LF = np.maximum(0, L)
    eq = lambda v: np.abs(v - LF) < 0.02
    mv = np.abs(new - old) > 0.02
    worse = mv & (np.abs(new - LF) > np.abs(old - LF) + 0.02)
    over = (new > LF + 0.02) & mv
    fixed = ~eq(old) & eq(new)
    lines = [f"{year} {nation} div{divs} n{n} dig{dig} | right main {eq(old).sum()} new {eq(new).sum()} | moved {mv.sum()} up {(new > old + .02).sum()} down {(new < old - .02).sum()} fixed {fixed.sum()} broke {(eq(old) & ~eq(new)).sum()} further {worse.sum()} overLaw {over.sum()} max over {np.max(np.where(mv, new - LF, 0)):.2f} | still under {(~eq(new) & (new < LF)).sum()} still over {(~eq(new) & (new > LF)).sum()} main over {(~eq(old) & (old > LF)).sum()}"]
    for i in np.flatnonzero(worse | over)[:1]:
        lines.append(f"  X main {old[i]:.2f} new {new[i]:.2f} law {L[i]:.2f} {[v for v in ps[i].values()]}")
    if year >= 2027 and nation == "S" and HAS:
        ok = mv & (G(D) == 0) & (new < LF - 0.02)
        full = ok & (G(P) + G(N) <= np.maximum(0, ns + G(N) - get(a, year, "personal_allowance")))
        lines.append(f"  S{year}: movers under law, no dividends {ok.sum()}, of them contribution within taxable pay {full.sum()}, gap max {np.max(np.where(full, LF - new, 0)):.2f}, new above law {(mv & (new > LF + .02)).sum()}")
        for i in np.flatnonzero(full)[:1]:
            lines.append(f"  U main {old[i]:.2f} new {new[i]:.2f} law {L[i]:.2f} {[v for v in ps[i].values()]}")
    if not HAS:
        lines = [f"{year} {nation} div{divs} dig{dig}"]
    return lines


@pytest.mark.parametrize("g", range(4))
def test_law(g):
    show([x for c in CASES[g::4] for x in one_law(*c)], "L")


KINDS = ["single", "couple", "ma", "two", "pensioner", "ucfam", "losses", "rent", "student"]


def draw(r, kind):
    m = lambda a, b: float(np.round(r.uniform(a, b), 2))
    saver = lambda: {W: m(9000, 24000), I: float(r.choice([0, m(0, 12000), 6000])), P: float(r.choice([0, m(0, 9000), 3600])), D: float(r.choice([0, 0, m(0, 4000)]))}
    house = {}
    if kind == "single":
        f = [[saver()]]
    elif kind == "couple":
        f = [[saver(), saver()]]
    elif kind == "ma":
        f = [[saver(), {W: m(0, 13000)}]]
    elif kind == "two":
        f = [[saver()], [saver(), {W: m(0, 20000)}]]
    elif kind == "pensioner":
        f = [[{"age": 72, "state_pension": m(5000, 12000), "private_pension_income": m(0, 9000), I: m(0, 9000), P: float(r.choice([0, 3600, 2000]))}]]
        house = {"rent": m(0, 9000), "tenure_type": "RENT_FROM_COUNCIL"}
    elif kind == "ucfam":
        f = [[saver() | {I: m(0, 7000)}, {"age": 6}, {"age": 9}]]
        house = {"rent": m(0, 12000), "tenure_type": "RENT_PRIVATELY"}
    elif kind == "losses":
        f = [[saver() | {"self_employment_income": m(-9000, 5000)}, {W: m(-10, 9000), I: m(-500, 500), P: m(-100, 100)}]]
    elif kind == "rent":
        f = [[saver() | {"property_income": m(-1000, 9000), "gift_aid": m(0, 800), N: m(0, 3000)}]]
    else:
        f = [[saver() | {"age": 27, "student_loan_plan": "PLAN_2"}]]
    return str(r.choice(list("ESWN"))), f, house


REFORMS = {
    "band 7000": {"gov.hmrc.income_tax.rates.savings_starter_rate.allowance": {"2026-01-01.2027-12-31": 7000}},
    "band 0": {"gov.hmrc.income_tax.rates.savings_starter_rate.allowance": {"2026-01-01.2027-12-31": 0}},
    "phase-out 0.5": {"gov.hmrc.income_tax.rates.savings_starter_rate.phase_out": {"2026-01-01.2027-12-31": 0.5}},
    "phase-out 0": {"gov.hmrc.income_tax.rates.savings_starter_rate.phase_out": {"2026-01-01.2027-12-31": 0}},
    "basic 25%": {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2027-12-31": 0.25}},
    "Scots starter 10%": {"gov.hmrc.income_tax.rates.scotland.rates[0].rate": {"2026-01-01.2027-12-31": 0.10}},
}


HOMES = [(y, None) for y in range(2015, 2032)] + [(2026, k) for k in REFORMS]


def one_homes(year, reform):
    r = np.random.default_rng(year * 13 + 5)
    ks = [KINDS[i % len(KINDS)] for i in range(270)]
    homes = [draw(r, k) for k in ks]
    vs = ["household_net_income", "income_tax", "household_benefits", "marriage_allowance", "savings_starter_rate_income", "pension_credit", "universal_credit"]

    def run():
        s = sim(year, homes, REFORMS.get(reform))
        return {v: get(s, year, v) for v in vs}
    new = run()
    with as_main():
        old = run()
    dig = hashlib.sha256(np.round(old["household_net_income"], 0).tobytes()).hexdigest()[:10]
    if not HAS:
        return out([f"{year} {reform} dig{dig}"], "H")
    dh = new["household_net_income"] - old["household_net_income"]
    cnt = Counter(f"{k}{'+' if x > 0 else '-'}" for k, x in zip(ks, dh) if abs(x) > 0.05)
    nat = Counter(h[0] for h, x in zip(homes, dh) if abs(x) > 0.05)
    no = [i for i, (h, x) in enumerate(zip(homes, dh)) if abs(x) > 0.05 and not any(p.get(P, 0) > 0 and p.get(I, 0) > 0 for f in h[1] for p in f)]
    di = new["income_tax"] - old["income_tax"]
    lines = [f"{year} {reform} dig{dig} moved {(abs(dh) > .05).sum()}/270 {dict(cnt)} {dict(nat)} net {dh.min():.2f}..{dh.max():.2f} tax {di.min():.2f}..{di.max():.2f} nosaver {no[:3]} nan {np.isnan(new['income_tax']).sum()}" + " ".join(f" {v[:9]}:{(new[v] - old[v]).min():.0f}..{(new[v] - old[v]).max():.0f}" for v in vs[2:])]
    for i in np.flatnonzero(dh > 0.05)[:1]:
        lines.append(f"  GAIN {dh[i]:.2f} {homes[i]}")
    return lines


@pytest.mark.parametrize("g", range(4))
def test_homes(g):
    show([x for c in HOMES[g::4] for x in one_homes(*c)], "H")


@pytest.mark.skipif(not HAS, reason="named")
def test_named():
    base = {W: 17570.0, I: 6000.0}
    c = {
        "LDN 5000": (2026, "E", base | {P: 5000}), "SCO 5000": (2026, "S", base | {P: 5000}),
        "SCO 21570/5033": (2026, "S", {W: 21570, I: 6000, P: 5033}), "SCO 21570/5034": (2026, "S", {W: 21570, I: 6000, P: 5034}),
        "SCO 21570/9000": (2026, "S", {W: 21570, I: 6000, P: 9000}), "SCO int 1100": (2026, "S", {W: 21570, I: 1100, P: 9000}),
        "SCO div1500": (2026, "S", {W: 21570, I: 6000, D: 1500, P: 9000}),
        "LDN div cliff 10000": (2026, "E", base | {D: 6000, P: 10000}), "LDN div cliff 10001": (2026, "E", base | {D: 6000, P: 10001}),
        "SCO div cliff 9801": (2026, "S", base | {D: 6000, P: 9801}), "SCO div cliff 9802": (2026, "S", base | {D: 6000, P: 9802}),
        "LDN 20000/15000": (2026, "E", {W: 20000, I: 6000, D: 6000, P: 15000}),
        "SCO 2027 5000": (2027, "S", base | {P: 5000}), "SCO 2027 0": (2027, "S", base),
        "SCO 2028 5000": (2028, "S", base | {P: 5000}),
        "2015 div": (2015, "E", {W: 15600, I: 6000, D: 9000, P: 500}),
        "SCO 10%": (2026, "S", base | {P: 5000}, "Scots starter 10%"),
        "SCO 10% p/o .5": (2026, "S", base | {P: 5000}, "phase-out 0.5"),
        "LDN p/o .5": (2026, "E", base | {P: 5000}, "phase-out 0.5"), "LDN p/o .5 no pension": (2026, "E", base, "phase-out 0.5"),
    }
    lines = []
    for k, (y, n, p, *rf) in c.items():
        s = sim(y, [(n, [[p]], {})], REFORMS[rf[0]] if rf else None)
        a = [get(s, y, v)[0] for v in ("income_tax", "savings_starter_rate_income")]
        with as_main():
            b = get(sim(y, [(n, [[p]], {})], REFORMS[rf[0]] if rf else None), y, "income_tax")[0]
        lines.append(f"{k}: main {b:.2f} new {a[0]:.2f} starting band {a[1]:.2f}")
    show(lines, "N")
