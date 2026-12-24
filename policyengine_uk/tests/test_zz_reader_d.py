"""Throwaway reader table: not for merging."""
import datetime as dt
import random
import numpy as np
import pytest
from policyengine_uk import Simulation

D = dt.date
C = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
ST = {2015: 8112, 2016: 8112, 2017: 8164, 2018: 8424, 2019: 8632, 2020: 8788, 2021: 8840, 2022: 9100, 2023: 9100, 2024: 9100, 2025: 5000, 2026: 5000, 2029: 5000}
UST = {2015: 815, 2016: 827, 2017: 866, 2018: 892, 2019: 962, 2020: 962}
N1 = "gov.hmrc.national_insurance.class_1."
PEN = "gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions"


def age_on(b, d):
    return d.year - b.year - ((d.month, d.day) < (b.month, b.day))


def paydays(y):
    f = [D(y, m, 1) for m in range(5, 13)] + [D(y + 1, m, 1) for m in range(1, 5)]
    return [x - dt.timedelta(1) for x in f]


def law(y, b, pay, app, rate=None, st=None, young=21, extra=0):
    st = ST[y] if st is None else st
    rate = (0.15 if y >= 2025 else 0.138) if rate is None else rate
    u = UST.get(y, 0) * 52 or 966.73 * 52
    t = 0
    for p in paydays(y):
        a = age_on(b, p)
        if a < 16:
            continue
        s = st
        if a < young or (app and a < 25 and y >= 2016):
            s = max(s, u)
        t += rate * max(pay + extra - s, 0) / 12
    return t


def draw(y):
    r = random.Random(y)
    out = []
    kinds = [15, 16, 20, 21, 24, 25]
    for i in range(54):
        a = kinds[i % 6] if i < 42 else r.choice([13, 18, 22, 30, 66, 80])
        b = D(y - a, 10, 6) - dt.timedelta(r.randrange(0, 365))
        if i in (3, 9):
            b = D(y - a, 10, 6)
        if i in (2, 8):
            b = D(y - a - 1, 10, 7)
        if (b.month, b.day) == (2, 29):
            b = D(b.year, 2, 27)
        pay = [r.randrange(8000, 50000), r.randrange(50300, 130000), 0, -700, ST[y], 50270, r.randrange(1, 30000)][r.choice([0, 0, 0, 1, 1, 2, 3, 4, 5, 6])]
        out.append((b, pay, a in (24, 25) or (i % 5 == 0), r.choice([0, 0, 1500])))
    return out


def sit(y, ppl):
    s = {"people": {}, "benunits": {}, "households": {}}
    i = h = 0
    while i < len(ppl):
        k = h % 3
        m = [f"p{j}" for j in range(i, min(i + (1 if k == 2 else 2), len(ppl)))]
        for j, n in enumerate(m, i):
            b, pay, app, pen = ppl[j]
            s["people"][n] = {"age": {y: age_on(b, D(y, 10, 6))}, "date_of_birth": {y: int(b.strftime("%Y%m%d"))}, "employment_income": {y: pay}, "is_apprentice": {y: app}, "employer_pension_contributions": {y: pen}}
        if k == 0:
            s["benunits"][f"b{h}"] = {"members": m}
        else:
            for n in m:
                s["benunits"][f"b{h}{n}"] = {"members": [n]}
        s["households"][f"h{h}"] = {"members": m, "country": {y: C[h % 4]}}
        i += len(m)
        h += 1
    return s


def get(sim, v, y):
    return np.asarray(sim.calculate(v, y), dtype=float)


def test_table():
    L = []
    bad = []

    def put(name, y, x, f=100):
        t = " ".join(str(int(round(v * f))) for v in x)
        while t:
            L.append(f"T|{name}|{y}|{t[:360]}|")
            t = t[360:]

    stats = {}
    for y in ST:
        ppl = draw(y)
        sim = Simulation(situation=sit(y, ppl))
        ni = get(sim, "ni_class_1_employer", y)
        put("ni", y, ni)
        put("hh", y, [get(sim, "household_net_income", y).sum(), get(sim, "gov_balance", y).sum() if "gov_balance" in sim.tax_benefit_system.variables else 0])
        if y != 2022:
            o = np.array([law(y, b, p, a) for b, p, a, _ in ppl])
            w = np.abs(o - ni) > 0.05
            stats[y] = int(w.sum())
            bad += [f"{y} {ppl[i][0]} pay{ppl[i][1]} app{int(ppl[i][2])} got{ni[i]:.2f} law{o[i]:.2f}" for i in np.where(w)[0][:1]]
    for name, y, ref, kw in [
        ("rate17", 2025, {N1 + "employer_scale[1].rate": {"2025": 0.17}}, dict(rate=0.17)),
        ("st9100", 2026, {N1 + "employer_scale[1].threshold": {"2026": 175}}, dict(st=9100)),
        ("young23", 2024, {N1 + "secondary_zero_rate_age_limits.under_21_group": {"2024": 23}}, dict(young=23)),
        ("pen", 2025, {PEN: {"2025": False}}, dict()),
        ("rate0", 2023, {N1 + "employer_scale[1].rate": {"2023": 0}}, dict(rate=0)),
    ]:
        ppl = draw(y)
        sim = Simulation(situation=sit(y, ppl), reform=ref)
        pay = get(sim, "employment_income", y)
        ni = get(sim, "ni_class_1_employer", y)
        put(name, y, get(sim, "employer_ni_fixed_employer_cost_change", y))
        o = np.array([law(y, b, float(q), a, extra=(e if name == "pen" else 0), **kw) for (b, p, a, e), q in zip(ppl, pay)])
        base = np.array([law(y, b, p, a) for b, p, a, e in ppl])
        old = np.array([p for _, p, _, _ in ppl], float)
        c0, c1 = old + base, pay + o
        w = np.abs(o - ni) > 0.05
        c = np.abs(c0 - c1) > 0.06
        stats[name] = (int(w.sum()), int(c.sum()))
        bad += [f"{name} {ppl[i][0]} pay{ppl[i][1]} app{int(ppl[i][2])} pen{ppl[i][3]} newpay{pay[i]:.2f} ni{ni[i]:.2f}/{o[i]:.2f} cost{c0[i]:.2f}->{c1[i]:.2f}" for i in np.where(w | c)[0][:2]]
    pytest.fail("TABLE people differing from the hand rule by year: " + str(stats) + "\n" + "\n".join(bad[:22]) + "\n" + "\n".join(L), pytrace=False)
