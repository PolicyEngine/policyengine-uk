"""Throwaway reader's test: made-up homes only."""
import hashlib
import inspect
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



SAV = "gov.hmrc.income_tax.rates.savings.basic"


class as_fixed:
    """The branch with the missing relief divided by the savings basic rate."""

    def __enter__(self):
        self.old = it_mod.starting_rate_limit_used_by_relief_at_source
        src = inspect.getsource(self.old)
        assert src.count("missing / basic_rate") == 2
        ns = dict(vars(it_mod))
        exec(src.replace("missing / basic_rate", "missing / rates.savings.basic"), ns)
        for m in (it_mod, al_mod):
            m.starting_rate_limit_used_by_relief_at_source = ns["starting_rate_limit_used_by_relief_at_source"]

    def __exit__(self, *a):
        for m in (it_mod, al_mod):
            m.starting_rate_limit_used_by_relief_at_source = self.old


def test_scots_from_2027():
    lines = []
    for year, rate, divs in [(2026, None, 0), (2027, None, 0), (2027, 0.22, 0), (2028, None, 0), (2029, None, 0), (2027, None, 1), (2026, 0.25, 0)]:
        ps = singles(year, "S", 99 + year + divs, 1000, divs)
        # keep the contribution within taxable pay
        pa = float(PARAMS(f"{year}-06-01").gov.hmrc.income_tax.allowances.personal_allowance.amount)
        ps = [p for p in ps if p[P] <= max(0, p[W] + p["private_pension_income"] - p[N] - pa)]
        rf = {SAV: {f"{year}-01-01.{year}-12-31": rate}} if rate else None
        homes = [("S", [[p]], {}) for p in ps]
        a = sim(year, homes, rf)
        new = get(a, year, "income_tax")
        base = get(sim(year, [("S", [[p | {P: 0.0}]], {}) for p in ps], rf), year, "income_tax")
        with as_main():
            old = get(sim(year, homes, rf), year, "income_tax")
        with as_fixed():
            fix = get(sim(year, homes, rf), year, "income_tax")
        # Contribution within taxable pay: the bill without it, less 20%.
        paid = np.array([p[P] for p in ps])
        L = np.maximum(0, base - 0.2 * paid)
        mv = np.abs(new - old) > 0.02
        # no higher Scottish rate in play
        under, over = mv & (new < L - 0.02), mv & (new > L + 0.02)
        gap = np.where(under, L - new, 0)
        fm = np.abs(fix - old) > 0.02
        lines.append(f"{year} savings basic {rate or 'model'} div{divs} n{len(ps)} moved {mv.sum()} | branch on law {(mv & ~under & ~over).sum()} under {under.sum()} over {over.sum()} | gap mean {gap[under].mean() if under.any() else 0:.2f} max {gap.max():.2f} | with fix on law {(fm & (np.abs(fix - L) <= .02)).sum()} under {(fm & (fix < L - .02)).sum()} over {(fm & (fix > L + .02)).sum()} max over {np.max(np.where(fm, fix - L, 0)):.2f}")
        for i in np.argsort(-gap)[:2]:
            if gap[i] > 0:
                lines.append(f"   {[v for v in ps[i].values()]} main {old[i]:.2f} branch {new[i]:.2f} law {L[i]:.2f} fix {fix[i]:.2f}")
    s = {W: 17570.0, I: 6000.0, P: 5000.0}
    for year, rate in ((2026, None), (2027, None), (2027, 0.22), (2028, None), (2029, None), (2030, None)):
        rf = {SAV: {f"{year}-01-01.{year}-12-31": rate}} if rate else None
        v = [get(sim(year, [("S", [[s | {P: q}]], {})], rf), year, "income_tax")[0] for q in (0.0, 5000.0)]
        with as_fixed():
            x = get(sim(year, [("S", [[s]], {})], rf), year, "income_tax")[0]
        lines.append(f"worked saver {year} {rate}: no contribution {v[0]:.2f} with 5000 {v[1]:.2f} saves {v[0] - v[1]:.2f} fix {x:.2f}")
    show(lines, "S")
