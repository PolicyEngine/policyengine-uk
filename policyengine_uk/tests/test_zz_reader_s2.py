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


def one(year=2026, **p):
    c = p.pop("country", "SCOTLAND")
    p = {**dict(age=40, care_hours=35, would_claim_carers_allowance=True, carer_additional_people_count=1), **p}
    s = Simulation(situation={"people": {"p": {k: {year: v} for k, v in p.items()}}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"], "country": {year: c}}}})
    return tuple(round(float(s.calculate(n, year)[0]), 2) for n in ("carer_support_payment", "carer_additional_person_payment"))


W, R = "carer_additional_person_weeks", 86.45


@pytest.mark.skipif(not HAS, reason="main")
def test_cases():
    o = []

    def row(name, law_weeks, paid, **p):
        q = dict(p, **{W: law_weeks, "carer_support_payment": paid})
        o.append(f"{name}: weeks out {one(**p)} | weeks only {one(**p, **{W: law_weeks})[1]} | weeks and payment {one(**q)[1]} | law {law_weeks * 10.40:.2f}")

    row("ESA 40 weeks", 12, 12 * R, esa_contrib=3822.0)
    row("ESA 47 weeks", 5, 5 * R, esa_contrib=4490.85)
    row("ESA 48 weeks", 4, 4 * R, esa_contrib=48 * 95.55)
    row("MA 39 at 100", 13, 13 * R, maternity_allowance=3900.0)
    row("MA 39 at 80", 52, 52 * R - 3120, maternity_allowance=3120.0)
    row("MA 39 at 57.64", 52, 52 * R - 39 * 57.64, maternity_allowance=39 * 57.64)
    row("MA 39 at 57.63", 52, 52 * R - 39 * 57.63, maternity_allowance=39 * 57.63)
    row("mover 13, then ESA 30", 13, 13 * R, country="ENGLAND", esa_contrib=30 * 95.55, carer_support_payment=13 * R) if False else None
    for lab, w, p in (
        ("mover 13 then ESA 30", 13, dict(country="ENGLAND", esa_contrib=30 * 95.55, carer_support_payment=13 * R)),
        ("mover 13 then 39 pension at 110", 13, dict(country="ENGLAND", age=72, state_pension=4290.0, carer_support_payment=13 * R)),
        ("mover 13 then 39 pension at 120", 13, dict(country="ENGLAND", age=72, state_pension=4680.0, carer_support_payment=13 * R)),
        ("mover 13 then MA 20 at 194.32", 13, dict(country="ENGLAND", maternity_allowance=20 * 194.32, carer_support_payment=13 * R)),
        ("mover 2, pension 4400", 2, dict(country="ENGLAND", age=72, state_pension=4400.0, carer_support_payment=2 * R)),
        ("mover 1, pension 4495.39", 1, dict(country="ENGLAND", age=72, state_pension=4495.39, carer_support_payment=R)),
        ("mover 13 then 39 pension at 80", 13, dict(country="ENGLAND", age=72, state_pension=3120.0, carer_support_payment=13 * R)),
        ("mover 1 then 51 pension at 86.40", 1, dict(country="ENGLAND", age=72, state_pension=51 * 86.40, carer_support_payment=R)),
        ("mover NI 13, pension 50 all year", 13, dict(country="NORTHERN_IRELAND", age=72, state_pension=2600.0, carer_support_payment=13 * 36.45)),
        ("Scotland 13 of 13 underlying, 12 offset", 1, dict(age=72, state_pension=12 * R, carer_support_payment_pre_overlap=13 * R)),
        ("pension offsets 51 weeks", 1, dict(age=72, state_pension=51 * R)),
        ("pension offsets 50 weeks", 2, dict(age=72, state_pension=50 * R)),
        ("pension 50 for 365 days, payment 52 weeks", 52, dict(age=72, state_pension=round(50 * 365 / 7, 2), carer_support_payment=52 * 36.45)),
    ):
        o.append(f"{lab}: weeks out {one(**p)[1]} | weeks in {one(**p, **{W: w})[1]} | law {w * 10.40:.2f}")
    row("pension 40 weeks at 120", 12, 12 * R, age=72, state_pension=4800.0)
    for q in (5, 43.22, 43.23, 86.44, 86.45):
        n = 52 if q < R else 0
        row(f"steady pension {q}", n, round(52 * (R - q), 2), age=72, state_pension=round(52 * q, 2))
    row("ESA under 25, 75.65 all year", 52, 52 * 10.80, age=22, esa_contrib=52 * 75.65)
    row("ESA cut by a private pension to 60 all year", 52, 52 * 26.45, esa_contrib=52 * 60.0)
    row("ESA cut to 40 all year", 52, 52 * 46.45, esa_contrib=52 * 40.0)
    row("ESA support group 145.90, 20 weeks", 32, 32 * R, esa_contrib=20 * 145.90)
    row("SDA 60 all year", 52, 52 * 26.45, sda=52 * 60.0)
    row("widowed parent's allowance 60 all year", 52, 52 * 26.45, widowed_parents_allowance=52 * 60.0)
    row("pension 30 and SDA 30 all year", 52, 52 * 26.45, age=72, state_pension=1560.0, sda=1560.0)
    row("pension 20 all year and ESA 95.55 x 20", 32, 32 * 66.45, age=66, state_pension=1040.0, esa_contrib=20 * 95.55)
    row("JSA 26 weeks", 26, 26 * R, jsa_contrib=26 * 95.55)
    for y in range(2026, 2031):
        g = SYSTEM.parameters(f"{y}-06-01").gov.social_security_scotland
        r = float(g.carer_support_payment.rate)
        half = round(round(52 * r, 2) / 2, 2)
        a, b = one(y)[1], one(y, esa_contrib=3822.0)[1]
        o.append(f"{y} rate {r:.2f}: full {a}; ESA 3822 {b}; three people lose {3 * (a - b):.2f}; MA at half {one(y, maternity_allowance=half)[1]}, a penny over {one(y, maternity_allowance=half + 0.01)[1]}; 13 weeks {one(y, **{W: 13})[1]}")
    pytest.fail("\n".join(o), pytrace=False)


