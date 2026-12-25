"""Throwaway reader table: not for merging."""
import base64
import random
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation

PA = {2015: 10600, 2016: 11000}
LIMIT = {2015: 31785, 2016: 32000}
TAXES = ["income_tax", "earned_income_tax", "property_income_tax", "savings_income_tax", "dividend_income_tax", "personal_pension_contributions_tax", "uc_income_tax_on_earnings", "uc_minimum_income_floor_income_tax", "carers_allowance_earnings", "esa_exempt_work_earnings", "pension_credit_self_employment_deductions", "council_tax_reduction_working_age_person_earned_income", "marriage_allowance_appropriate_percentage"]
NATIONS = ["SCOTLAND", "ENGLAND", "WALES", "NORTHERN_IRELAND"]


def calc(sim, v, y):
    return np.asarray(sim.calculate(v, y), dtype=float)


def draw(r, y, kind):
    lim, pa = LIMIT[y], PA[y]
    top = [pa, pa + 31500, pa + 31501, pa + lim, pa + lim + 1, pa + lim - 1, pa + 31750]
    pay = r.choice([0, r.randrange(0, 60000), r.randrange(41000, 44000), r.randrange(41000, 44000), r.choice(top), r.randrange(60000, 180000)])
    p = dict(employment_income=pay, self_employment_income=0, property_income=0, savings_interest_income=0, dividend_income=0, gift_aid=0, personal_pension_contributions=0, employer_pension_contributions=0)
    if r.random() < 0.3:
        p["property_income"] = r.choice([-3000, r.randrange(0, 30000), 13000])
    if r.random() < 0.15:
        p["self_employment_income"] = r.choice([-4000, r.randrange(0, 45000)])
    if r.random() < 0.4:
        p["savings_interest_income"] = r.choice([500, 1000, 1500, r.randrange(0, 20000)])
    if r.random() < 0.25:
        p["dividend_income"] = r.choice([5000, r.randrange(0, 20000)])
    if r.random() < 0.2:
        p["gift_aid"] = 4 * r.randrange(0, 1500)
    if kind in ("ras", "both"):
        p["personal_pension_contributions"] = r.choice([2880, r.randrange(0, max(3601, pay + 1)), min(20000, pay)])
        if kind == "ras":
            p["personal_pension_contributions"] = min(p["personal_pension_contributions"], 39000)
    if kind in ("charge", "both"):
        p["employer_pension_contributions"] = r.choice([40000, 42000, r.randrange(40001, 90000)])
    return p


def situation(people, y, nations):
    s = {"people": {}, "benunits": {}, "households": {}}
    for n in nations:
        for i, p in enumerate(people):
            k = f"{n[:2]}{i}"
            s["people"][k] = {"age": {y: 45}, **{a: {y: v} for a, v in p.items()}}
            s["benunits"]["b" + k] = {"members": [k]}
            s["households"]["h" + k] = {"members": [k], "country": {y: n}}
    return s


def main_tax(ns, sav, div, y, g):
    """Tax with no s. 192 increase, and whether any is at a higher main rate."""
    b, a = LIMIT[y] + g, 150000 + g
    band = lambda lo, hi: (max(0, min(hi, b) - lo) if lo < b else 0, max(0, min(hi, a) - max(lo, b)), max(0, hi - max(lo, a)))
    t = band(0, ns)
    tax = 0.2 * t[0] + 0.4 * t[1] + 0.45 * t[2]
    high = t[1] + t[2] > 0.005
    total = ns + sav + div
    psa = 0 if y == 2015 else 0 if total > a else 500 if total > b else 1000
    nil = min(sav, max(0, 5000 - ns) + psa)
    t = band(ns + nil, ns + sav)
    tax += 0.2 * t[0] + 0.4 * t[1] + 0.45 * t[2]
    high |= t[1] + t[2] > 0.005
    dn = min(div, 5000 if y == 2016 else 0)
    t = band(ns + sav + dn, ns + sav + div)
    w = (0.075, 0.325, 0.381) if y == 2016 else (0.0, 0.25, 0.3056)
    return tax + sum(x * z for x, z in zip(t, w)), high


def law_charge(p, y, excess):
    """FA 2004 ss. 192(4) and 227(4A)-(5), from the inputs."""
    g = p["gift_aid"] / 0.8
    ns = max(0, p["employment_income"] + max(0, p["self_employment_income"]) + max(0, p["property_income"]))
    sav, div, ras = p["savings_interest_income"], p["dividend_income"], p["personal_pension_contributions"]
    total = ns + sav + div
    pa = max(0, PA[y] - max(0, (total - g - ras - 100000)) / 2)
    pa = np.ceil(pa - 1e-9)
    rni = max(0, total - pa)
    # The allowance is set so as to give the least tax (ITA 2007 s. 25(2)).
    best = None
    for s_part in {0, min(sav, pa), min(sav, 500), min(sav, 1000), max(0, min(sav, pa) - 0)} | {max(0, min(sav, pa, x)) for x in (ns - LIMIT[y] - g, pa - ns, pa - (ns - LIMIT[y] - g), sav - 500, sav - 1000)}:
        for d_part in {0, max(0, min(div, pa - s_part)), max(0, min(div, pa - s_part - ns))}:
            n_part = pa - s_part - d_part
            if n_part < 0 or n_part > ns + 1e-9:
                n_part = min(max(n_part, 0), ns)
                if n_part + s_part + d_part < min(pa, total) - 0.01:
                    continue
            tax, high = main_tax(ns - n_part, sav - s_part, div - d_part, y, g)
            if best is None or tax < best[0] - 0.005:
                best = (tax, {high})
            elif abs(tax - best[0]) <= 0.005:
                best[1].add(high)
    out = set()
    for high in best[1]:
        ext = g + ras * high
        b, a = LIMIT[y] + ext, 150000 + ext
        lo, hi = rni, rni + excess
        out.add(round(0.2 * max(0, min(hi, b) - lo) + 0.4 * max(0, min(hi, a) - max(lo, b)) + 0.45 * max(0, hi - max(lo, a)), 2))
    return out


def compact(v):
    return {k[:3] + k.split("_")[-1][:3]: x for k, x in v.items() if x}


@pytest.mark.parametrize("y", [2015, 2016])
@pytest.mark.parametrize("kind", ["none", "ras", "charge", "both"])
def test_people(y, kind):
    r = random.Random(f"{y}{kind}")
    people = [draw(r, y, kind) for _ in range(500)]
    sim = Simulation(situation=situation(people, y, NATIONS))
    n, out = len(people), []
    val = {v: calc(sim, v, y) for v in TAXES + ["pension_annual_allowance_chargeable_amount", "gift_aid_grossed_up", "taxable_savings_interest_income", "taxable_dividend_income", "net_income", "allowances"]}
    x = val["pension_annual_allowance_chargeable_amount"][:n]
    out.append("T %s %s excess>0: %d; hash rest of UK %08x" % (y, kind, (x > 0).sum(), zlib.crc32(b"".join(np.round(val[v][n:] * 100).astype("<i8").tobytes() for v in TAXES))))
    diff = {v: int((np.abs(val[v][:n] - val[v][n : 2 * n]) > 0.011).sum()) for v in TAXES}
    out.append("T  Scot differs from English twin: " + str({k: c for k, c in diff.items() if c}))
    d = val["income_tax"][n : 2 * n] - val["income_tax"][:n]
    for name, m in (("no excess", x <= 0), ("excess", x > 0)):
        if m.any():
            idx = np.where(m)[0]
            hi, lo = idx[np.argmax(d[idx])], idx[np.argmin(d[idx])]
            out.append("T  England minus Scotland, %s (%d): up %d down %d max %.2f min %.2f" % (name, m.sum(), (d[idx] > 0.011).sum(), (d[idx] < -0.011).sum(), d[hi], d[lo]))
            if abs(d[hi]) > 0.011:
                out.append("T   max: " + str(compact(people[hi])))
            if abs(d[lo]) > 0.011:
                out.append("T   min: " + str(compact(people[lo])))
    # Who falls without an excess: exactly those with other income taxed in the slice?
    for scot, base in (("Scotland", 0), ("England", n)):
        bad = []
        for i, p in enumerate(people):
            if x[i] > 0:
                want = law_charge(p, y, x[i])
                got = val["personal_pension_contributions_tax"][base + i]
                if min(abs(got - w) for w in want) > 0.05:
                    bad.append((compact(p), round(got, 2), want))
        out.append(f"T  charge off the law in {scot}: {len(bad)} {bad[:2]}")
    pytest.fail("\n".join(l[:390] for l in out), pytrace=False)


HOUSES = ["PC", "H"]


def test_homes():
    lines, blob = [], b""
    names = ["income_tax", "personal_pension_contributions_tax", "marriage_allowance", "universal_credit", "council_tax_reduction", "household_net_income"]
    for y in range(2015, 2029):
        r = random.Random(77 * y)
        s = {"people": {}, "benunits": {}, "households": {}}
        order = {k: [] for k in NATIONS}
        for i in range(240):
            nation = NATIONS[i % 4] if y > 2016 else ["SCOTLAND", "SCOTLAND", "ENGLAND", "WALES", "NORTHERN_IRELAND"][i % 5]
            home = []
            for u in range(1 + (i % 7 == 0)):
                m = []
                for a in range(1 + (r.random() < 0.5)):
                    k = f"p{i}_{u}_{a}"
                    q = {"age": r.choice([17, 25, 40, 40, 55, 70]), "employment_income": r.choice([0, 0, 9000, r.randrange(41000, 45000), 43000, r.randrange(0, 160000)]), "self_employment_income": r.choice([0, 0, 0, -2000, 15000, 44000]), "property_income": r.choice([0, 0, -500, 12000]), "savings_interest_income": r.choice([0, 0, 1200, 9000]), "dividend_income": r.choice([0, 0, 0, 6000]), "personal_pension_contributions": r.choice([0, 0, 0, 3000, 20000]), "employer_pension_contributions": r.choice([0, 0, 0, 5000, 45000]), "gift_aid": r.choice([0, 0, 800])}
                    s["people"][k] = {a_: {y: v} for a_, v in q.items()}
                    m.append(k)
                for c in range(r.choice([0, 0, 1, 3])):
                    k = f"p{i}_{u}_c{c}"
                    s["people"][k] = {"age": {y: r.randrange(0, 15)}}
                    m.append(k)
                s["benunits"][f"b{i}_{u}"] = {"members": m, "would_claim_uc": {y: r.random() < 0.8}}
                home += m
            s["households"][f"h{i}"] = {"members": home, "country": {y: nation}, "rent": {y: r.choice([0, 9000, 22000])}, "council_tax": {y: 1500}}
            order[nation].append(i)
        sim = Simulation(situation=s)
        hh = np.array([int(k[1:].split("_")[0]) for k in s["people"]])
        bb = np.array([int(k[1:].split("_")[0]) for k in s["benunits"]])
        tot = {}
        for v in names:
            a = calc(sim, v, y)
            tot[v] = np.zeros(240)
            np.add.at(tot[v], hh if len(a) == len(hh) else bb if len(a) == len(bb) else np.arange(240), a)
        h = {}
        for nation in NATIONS:
            ix = order[nation]
            h[nation] = "%08x" % zlib.crc32(b"".join(np.round(tot[v][ix] * 100).astype("<i8").tobytes() for v in names))
        lines.append(f"H {y} " + " ".join(f"{k[:2]}:{v}" for k, v in h.items()))
        if y < 2017:
            for v in names:
                blob += np.round(tot[v][order["SCOTLAND"]] * 100).astype("<i4").tobytes()
    t = base64.b64encode(zlib.compress(blob, 9)).decode()
    lines += ["B64 " + t[i : i + 380] for i in range(0, len(t), 380)]
    pytest.fail("\n".join(lines), pytrace=False)


R = "gov.hmrc.income_tax.rates."


def test_reforms_and_examples():
    lines = []
    ex = [
        dict(employment_income=44000),
        dict(employment_income=30000, property_income=15000),
        dict(employment_income=20000, savings_interest_income=36000),
        dict(employment_income=20000, dividend_income=36000),
        dict(employment_income=42385, employer_pension_contributions=42000),
        dict(employment_income=43000, personal_pension_contributions=20000, employer_pension_contributions=40000),
        dict(employment_income=40000, savings_interest_income=15000, personal_pension_contributions=20000, employer_pension_contributions=40000),
        dict(employment_income=42385, personal_pension_contributions=20000, employer_pension_contributions=40000),
        dict(employment_income=43000),
        dict(employment_income=21000, savings_interest_income=2000),
    ]
    reforms = {
        "law": {},
        "UKrates": {R + "uk[0].rate": 0.22, R + "uk[1].rate": 0.42},
        "UK22": {R + "uk[0].rate": 0.22},
        "UKlimit": {R + "uk[1].threshold": 30000},
        "SCrates": {R + "scotland.rates[1].rate": 0.21, R + "scotland.rates[3].rate": 0.41, R + "scotland.rates[4].rate": 0.46},
        "SClimit": {R + "scotland.rates[3].threshold": 25000},
    }
    for y in (2015, 2016):
        for name, ref in reforms.items():
            sim = Simulation(situation=situation(ex, y, NATIONS[:2]), reform={k: {str(y): v} for k, v in ref.items()} or None)
            t = np.round(calc(sim, "income_tax", y), 2)
            lines.append(f"X {y} {name} S {[float(a) for a in t[:len(ex)]]}")
            if name in ("law", "UK22", "UKlimit"):
                lines.append(f"X {y} {name} E {[float(a) for a in t[len(ex):]]}")
    pytest.fail("\n".join(lines), pytrace=False)
