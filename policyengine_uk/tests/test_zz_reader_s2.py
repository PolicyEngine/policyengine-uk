"""Throwaway: made-up weekly histories against the law, week by week."""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

SYSTEM = CountryTaxBenefitSystem()
HAS = "carer_additional_people_count" in SYSTEM.variables
OTHER = ["ENGLAND", "WALES", "NORTHERN_IRELAND"]
P5 = lambda rng, lo, hi: round(int(rng.integers(round(lo * 20), round(hi * 20) + 1)) / 20, 2)


def run(rows, year, weeks=False, names=("carer_additional_person_payment",)):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, r in enumerate(rows):
        k = str(i)
        p = dict(
            age=r.get("age", 40),
            care_hours=r["care"],
            would_claim_carers_allowance=True,
            state_pension=r.get("sp", 0),
            maternity_allowance=r.get("ma", 0),
            esa_contrib=r.get("esa", 0),
            jsa_contrib=r.get("jsa", 0),
        )
        if r["paid"] is not None:
            p["carer_support_payment"] = r["paid"]
        if HAS:
            p["carer_additional_people_count"] = 1
            p["carer_additional_person_weeks"] = r["law"] if weeks else -1
        s["people"][k] = {n: {year: v} for n, v in p.items()}
        s["benunits"][k] = {"members": [k]}
        s["households"][k] = {"members": [k], "country": {year: r["country"]}}
    sim = Simulation(situation=s)
    return [sim.calculate(n, year) if n in SYSTEM.variables else np.zeros(len(rows)) for n in names]


def split(rows, year, weeks=False):
    """Homes with an entered payment and homes without go in two simulations."""
    got = np.zeros(len(rows))
    entered = np.array([x["paid"] is not None for x in rows])
    for part in (entered, ~entered):
        i = np.where(part)[0]
        if len(i):
            got[i] = run([rows[j] for j in i], year, weeks)[0]
    return got


def draw(kind, rng, r):
    """One history: weeks of the award, weekly overlap, entries and the law."""
    csp, over = np.zeros(52, bool), np.zeros(52)
    ben, country, model = "sp", "SCOTLAND", False
    n = int(rng.integers(1, 52))
    if kind == "01 whole year, nothing overlaps":
        csp[:] = True
        model = rng.random() < 0.5
    elif kind == "02 part year in Scotland, nothing overlaps":
        a = int(rng.integers(0, 53 - n))
        csp[a : a + n] = True
    elif kind == "03 leaves Scotland, nothing overlaps":
        csp[:n] = True
        country = str(rng.choice(OTHER))
    elif kind == "04 whole year, same pension all year":
        csp[:] = True
        over[:] = P5(rng, 5, 86.40)
        model = rng.random() < 0.5
    elif kind == "05 part year in Scotland, same pension all year":
        csp[:n] = True
        over[:] = P5(rng, 5, 86.40)
    elif kind == "06 leaves Scotland, same pension all year":
        csp[:n] = True
        over[:] = P5(rng, 5, 86.40)
        country = str(rng.choice(OTHER))
    elif kind.startswith(("07", "08", "09", "10")):
        lo, hi = (5, r - 0.05) if "below" in kind else (r, 241.30)
        csp[:] = True
        over[n:] = P5(rng, lo, hi)
        model = "worked out" in kind
    elif kind.startswith(("11", "12")):
        lo, hi = (5, r - 0.05) if "below" in kind else (r, 241.30)
        csp[:n] = True
        over[n:] = P5(rng, lo, hi)
        country = str(rng.choice(OTHER))
    elif kind.startswith(("13", "14")):
        m = int(rng.integers(1, 40))
        a = int(rng.integers(0, 53 - m))
        over[a : a + m] = P5(rng, 27, 194.30)
        csp[:] = True
        ben = "ma"
        model = "worked out" in kind
    elif kind.startswith("15"):
        m = int(rng.integers(1, 40))
        a = int(rng.integers(0, 53 - m))
        over[a : a + m] = P5(rng, 27, 194.30)
        csp[:n] = True
        ben, country = "ma", str(rng.choice(OTHER))
    elif kind.startswith(("16", "17")):
        ben = str(rng.choice(["esa", "jsa"]))
        m = int(rng.integers(1, 53 if ben == "esa" else 27))
        a = int(rng.integers(0, 53 - m))
        over[a : a + m] = 95.55
        csp[:] = True
        model = "worked out" in kind
    elif kind.startswith("18"):
        ben = str(rng.choice(["esa", "jsa"]))
        m = int(rng.integers(1, 53 if ben == "esa" else 27))
        a = int(rng.integers(0, 53 - m))
        over[a : a + m] = 95.55
        csp[:n] = True
        country = str(rng.choice(OTHER))
    paid = float(np.where(csp, np.maximum(r - over, 0), 0).sum())
    law = int((csp & (over < r - 1e-9)).sum())
    row = dict(kind=kind, country=country, law=law, paid=None if model else round(paid, 2), true=round(paid, 2))
    row["care"] = 35 if model or (country == "SCOTLAND" and rng.random() < 0.5) else 0
    row[ben] = round(float(over.sum()), 2)
    if ben == "sp" and over.any():
        row["age"] = 72
    row["n"], row["p"] = int(csp.sum()), float(over.max())
    row["m"] = int((over > 0).sum())
    return row


KINDS = [
    "01 whole year, nothing overlaps",
    "02 part year in Scotland, nothing overlaps",
    "03 leaves Scotland, nothing overlaps",
    "04 whole year, same pension all year",
    "05 part year in Scotland, same pension all year",
    "06 leaves Scotland, same pension all year",
    "07 pension starts, below rate, paid entered",
    "08 pension starts, at/above rate, paid entered",
    "09 pension starts, below rate, worked out",
    "10 pension starts, at/above rate, worked out",
    "11 leaves, then pension below rate",
    "12 leaves, then pension at/above rate",
    "13 Maternity Allowance, paid entered",
    "14 Maternity Allowance, worked out",
    "15 Maternity Allowance, leaves Scotland",
    "16 ESA or JSA for weeks, paid entered",
    "17 ESA or JSA for weeks, worked out",
    "18 ESA or JSA for weeks, leaves Scotland",
]


def test_histories():
    out = []
    par = SYSTEM.parameters
    for year in (2026, 2027):
        g = par(f"{year}-06-01").gov.social_security_scotland
        r = round(float(g.carer_support_payment.rate), 2)
        cap = round(float(g.carer_additional_person_payment.rate), 2) if HAS else {2026: 10.40, 2027: 10.75}[year]
        for each, seed in ((300, 2),):
            rng = np.random.default_rng(360600 + year + seed)
            rows = [draw(k, rng, r) for k in KINDS for _ in range(each)]
            law = np.array([x["law"] for x in rows]) * cap
            est = split(rows, year)
            ent = split(rows, year, weeks=True)
            kinds = np.array([x["kind"] for x in rows])
            right = abs(est - law) < 0.05
            far = abs(est - law) > law + 0.01
            same = ~right & ~far & (abs(abs(est - law) - law) <= 0.01)
            exact = abs(ent - law) < 0.01
            entered = np.array([x["paid"] is not None for x in rows])
            bad = ~exact
            out.append(
                f"{year} rates {r}/{cap} n={len(rows)} right {right.sum()} nearer {(~right & ~far & ~same).sum()} same {same.sum()} further {far.sum()}"
                f" | with weeks: right {exact.sum()} wrong {bad.sum()} (of them paid entered {(bad & entered).sum()}, further than main {(abs(ent - law) > law + 0.01).sum()})"
            )
            for k in KINDS:
                m = kinds == k
                w = np.where(m & far, abs(est - law) - law, -1e9)
                j = int(np.argmax(w))
                x = rows[j]
                ex = (
                    f" worst: {x['n']}wk award, {x['m']}wk at {x['p']:.2f}, {x['country'][:4]}: now {est[j]:.2f} law {law[j]:.2f}"
                    if (m & far).any()
                    else ""
                )
                out.append(
                    f"  {k:<47} right {(right & m).sum():>3} nearer {(~right & ~far & ~same & m).sum():>3} same {(same & m).sum():>3} further {(far & m).sum():>3}"
                    f" | weeks {(exact & m).sum():>3}{ex}"
                    if each == 300
                    else f"  {k[:2]}: {(right & m).sum()}/{(~right & ~far & m).sum()}/{(far & m).sum()}"
                )
            if each == 23:
                out[-len(KINDS) :] = [" ".join(s.strip() for s in out[-len(KINDS) :])]
    pytest.fail("\n".join(out), pytrace=False)


@pytest.mark.skipif(not HAS, reason="main")
def test_ordinary_mix():
    """10,000 carers in the shares of an ordinary year. Every weekly history is drawn, none is weighted afterwards."""
    MIX = [
        ("whole year, nothing overlaps, care all year", 0.66),
        ("award for part of the year, nothing overlaps", 0.08),
        ("care for the additional person starts or ends in the year", 0.08),
        ("steady pension below the rate", 0.05),
        ("pension starts in the year, 86.45 to 241.30", 0.04),
        ("ESA 95.55, 1 to 52 weeks", 0.04),
        ("JSA 95.55, 1 to 26 weeks", 0.01),
        ("Maternity Allowance 30 to 194.32, 39 weeks", 0.02),
        ("ESA 75.65 under 25, 1 to 52 weeks", 0.005),
        ("leaves Scotland, 1 to 13 weeks, nothing after", 0.007),
        ("leaves Scotland, 1 to 13 weeks, then a pension", 0.004),
        ("leaves Scotland, 1 to 13 weeks, then ESA or Maternity Allowance", 0.004),
    ]
    out = []
    for year in (2026, 2027):
        g = SYSTEM.parameters(f"{year}-06-01").gov.social_security_scotland
        r, cap = round(float(g.carer_support_payment.rate), 2), round(float(g.carer_additional_person_payment.rate), 2)
        rng = np.random.default_rng(3606 + year)
        kinds = rng.choice(len(MIX), 10000, p=[x[1] for x in MIX])
        rows = []
        for k in kinds:
            csp, over, care = np.ones(52, bool), np.zeros(52), np.ones(52, bool)
            x = dict(country="SCOTLAND", paid=None, care=35)
            n = int(rng.integers(1, 52))
            ben = None
            if k == 1:
                csp[n:] = False
                x["paid"] = 0
            elif k == 2:
                care[:n] = False
                if rng.random() < 0.5:
                    care = ~care
            elif k == 3:
                ben, x["age"] = "sp", 72
                over[:] = P5(rng, 5, r - 0.05)
            elif k == 4:
                ben, x["age"] = "sp", 66
                over[n:] = P5(rng, r, 241.30)
            elif k in (5, 6, 7, 8):
                ben = {5: "esa", 6: "jsa", 7: "ma", 8: "esa"}[k]
                m = {5: n, 6: int(rng.integers(1, 27)), 7: 39, 8: n}[k]
                over[:m] = 95.55 if k in (5, 6) else P5(rng, 30, 194.30) if k == 7 else 75.65
                if k == 8:
                    x["age"] = 22
            elif k >= 9:
                n = int(rng.integers(1, 14))
                csp[n:] = False
                x["country"], x["paid"], x["care"] = str(rng.choice(OTHER)), 0, 0
                if k == 10:
                    ben, x["age"] = "sp", 72
                    over[n:] = P5(rng, 5, 241.30)
                elif k == 11:
                    ben = str(rng.choice(["esa", "ma"]))
                    m = int(rng.integers(1, 40))
                    over[n : n + m] = 95.55 if ben == "esa" else P5(rng, 30, 194.30)
            true = round(float(np.where(csp, np.maximum(r - over, 0), 0).sum()), 2)
            if x["paid"] is not None:
                x["paid"] = true
            x["true"], x["law"] = true, int((csp & care & (over < r - 1e-9)).sum())
            if ben:
                x[ben] = round(float(over.sum()), 2)
            rows.append(x)
        law = np.array([x["law"] for x in rows]) * cap
        est = split(rows, year)
        ent = split([dict(x, paid=x["true"]) for x in rows], year, weeks=True)
        right = abs(est - law) < 0.05
        far = abs(est - law) > law + 0.01
        same = ~right & ~far & (abs(abs(est - law) - law) <= 0.01)
        out.append(f"MIX {year} n={len(rows)} right {right.sum()} nearer {(~right & ~far & ~same).sum()} same {same.sum()} further {far.sum()} | weeks and payment entered: right {(abs(ent - law) < 0.01).sum()}")
        for j, (name, _) in enumerate(MIX):
            m = kinds == j
            out.append(f"  {name:<62} n {m.sum():>4} right {(right & m).sum():>4} nearer {(~right & ~far & ~same & m).sum():>3} same {(same & m).sum():>3} further {(far & m).sum():>3}")
    pytest.fail("\n".join(out), pytrace=False)
