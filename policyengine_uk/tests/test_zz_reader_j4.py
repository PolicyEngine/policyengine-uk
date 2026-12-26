"""Throwaway table of drawn made-up families. Not for merging."""
import datetime as dt
import hashlib
import random
from collections import Counter

import numpy as np
import pytest

from policyengine_uk import Simulation

P = "cost_of_living_means_tested_payment"
AW = ["universal_credit", "pension_credit", "jsa_income", "esa_income", "income_support", "child_tax_credit", "working_tax_credit"]
N = 125
NATION = [("ENGLAND", "LONDON"), ("ENGLAND", "NORTH_EAST"), ("SCOTLAND", "SCOTLAND"), ("WALES", "WALES"), ("NORTHERN_IRELAND", "NORTHERN_IRELAND")]
MEANS = {"employment_income", "self_employment_income", "private_pension_income", "benunit_reported_capital", "iidb_reported"}


def age_on(dob, day):
    return day.year - dob.year - ((day.month, day.day) < (dob.month, dob.day))


def draw(r, i):
    """One family: person, unit and household inputs as (2022, 2023) pairs."""
    kind = r.choice(["tc"] * 7 + ["uc"] * 5 + ["pc"] * 4 + ["esa"] * 2 + ["rich"])
    couple = r.random() < 0.45
    change = lambda x: (x if r.random() < 0.3 else r.choice([0, round(x * r.uniform(0.6, 1.0)), round(x * r.uniform(0.9, 1.3)), x + 2500]), x)
    dob = lambda lo, hi: dt.date(r.randint(2023 - hi, 2023 - lo), r.randint(1, 12), r.randint(1, 28))
    people = []
    if kind == "pc":
        first = dob(67, 82) if r.random() < 0.6 else dob(65, 67)
    else:
        first = dob(24, 58)
    ds = [first] + [first + dt.timedelta(days=r.randint(-1200, 1200)) for _ in range(couple)]
    for d in ds:
        pay = {"tc": r.randint(0, 30000), "uc": r.choice([0, r.randint(0, 45000)]), "pc": 0, "esa": 0, "rich": r.randint(40000, 90000)}[kind]
        if people and kind in ("tc", "uc"):
            pay = r.choice([0, pay // 2])
        se = r.random() < 0.2
        q = {
            "employment_income": change(0 if se else pay),
            "self_employment_income": change(pay if se else 0),
            "private_pension_income": change(r.randint(0, 13000)) if kind == "pc" else (0, 0),
            "iidb_reported": (r.choice([0, 0, 0, 0, r.randint(1500, 5000)]),) * 2,
            "hours_worked": (1664 if pay and r.random() < 0.7 else 0,) * 2,
            "child_tax_credit_reported": (1 if kind == "tc" and not people else 0,) * 2,
            "working_tax_credit_reported": (1 if kind == "tc" and not people and r.random() < 0.7 else 0,) * 2,
            "esa_income_reported": (r.choice([3000, 6000]) if kind == "esa" and not people else 0,) * 2,
            "is_disabled_for_benefits": (r.random() < 0.1,) * 2,
            "childcare_expenses": (0, 0),
        }
        q["iidb_reported"] = (round(q["iidb_reported"][0] / 1.101), q["iidb_reported"][0])
        people.append((d, q, True))
    kids = 0 if kind == "pc" else r.choice([0, 1, 1, 2, 3]) if kind != "tc" else r.choice([1, 1, 2, 3, 0])
    for _ in range(kids):
        d = dt.date(r.randint(max(2005, max(x.year for x in ds) + 21), 2023), r.randint(1, 12), r.randint(1, 28)) if max(x.year for x in ds) + 21 < 2023 else dt.date(2023, 5, 1)
        d = min(d, dt.date(2023, 9, 1))
        q = {k: (0, 0) for k in people[0][1]}
        q["is_disabled_for_benefits"] = (r.random() < 0.07,) * 2
        if d.year > 2011 and r.random() < 0.4:
            c = r.randint(500, 9000)
            q["childcare_expenses"] = (c, c) if r.random() < 0.7 else (0, c)
        people.append((d, q, False))
    claim = lambda y: (y if r.random() < 0.9 else not y, y)
    cap = r.choice([0, 0, 1000, 7000, 12000, 15500, 17000, 25000])
    unit = {
        "would_claim_uc": claim(kind in ("uc", "rich")) if kind != "tc" else (False, False),
        "would_claim_pc": claim(kind == "pc"),
        "benunit_reported_capital": change(cap),
    }
    n1 = r.choice(NATION)
    n0 = n1 if r.random() < 0.9 else r.choice(NATION)
    rent = r.choice([0, r.randint(3000, 14000)])
    home = {"country": (n0[0], n1[0]), "region": (n0[1], n1[1]), "rent": change(rent), "tenure_type": ("RENT_FROM_COUNCIL",) * 2}
    return kind, people, unit, home


def build(fams, keep, law=False):
    """keep(family number, input name) says whether the 2022 entry is made."""
    pp, uu, hh = {}, {}, {}
    for i, (kind, people, unit, home) in enumerate(fams):
        names = []
        for j, (d, q, adult) in enumerate(people):
            n = f"p{i}_{j}"
            names.append(n)
            e = {k: ({2022: v[0], 2023: v[1]} if keep(i, k) else {2023: v[1]}) for k, v in q.items()}
            a22, a23 = age_on(d, dt.date(2022, 10, 6)), age_on(d, dt.date(2023, 10, 6))
            b = int(d.strftime("%Y%m%d"))
            e["age"] = {2023: a23}
            e["date_of_birth"] = {2023: b}
            if law and adult:
                # Age on the qualifying day, 25 February 2023.
                s = d - dt.timedelta(days=142)
                e["age"][2022] = age_on(s, dt.date(2022, 10, 6))
                e["date_of_birth"][2022] = int(s.strftime("%Y%m%d"))
            elif keep(i, "age"):
                e["age"][2022] = max(a22, 0)
                e["date_of_birth"][2022] = b if a22 >= 0 else 0
            pp[n] = e
        ent = lambda x: {k: ({2022: v[0], 2023: v[1]} if keep(i, k) else {2023: v[1]}) for k, v in x.items()}
        uu[f"u{i}"] = {"members": names, **ent(unit)}
        hh[f"h{i}"] = {"members": names, **ent(home)}
    return Simulation(situation={"people": pp, "benunits": uu, "households": hh})


def has(s, y):
    v = np.array([np.asarray(s.calculate(a, y), float) for a in AW])
    return (v > 0).any(0), v


PATTERNS = {
    "2023 only": lambda i, k: False,
    "both": lambda i, k: True,
    "means both, facts 2023": lambda i, k: k in MEANS,
    "facts both, means 2023": lambda i, k: k not in MEANS,
    "pay+selfemp 2022": lambda i, k: k in ("employment_income", "self_employment_income"),
    "pay 2022 alone": lambda i, k: k == "employment_income",
    "pension 2022": lambda i, k: k == "private_pension_income",
    "pay+pension+capital, iidb 2023": lambda i, k: k in MEANS and k != "iidb_reported",
    "capital 2022": lambda i, k: k == "benunit_reported_capital",
    "age 2022": lambda i, k: k == "age",
    "claim 2022": lambda i, k: k in ("would_claim_uc", "would_claim_pc", "child_tax_credit_reported"),
    "rent 2022": lambda i, k: k == "rent",
    "disability 2022": lambda i, k: k == "is_disabled_for_benefits",
    "esa report 2022": lambda i, k: k == "esa_income_reported",
}


@pytest.mark.parametrize("seed", list(range(11, 23)))
def test_draw(seed):
    r = random.Random(seed)
    fams = [draw(r, i) for i in range(N)]
    full = build(fams, lambda i, k: True, law=True)
    o22, v22 = has(full, 2022)
    out, stay = [], {}
    lo, hi = dt.date(2022, 10, 7), dt.date(2023, 2, 25)
    reach = np.array([any(a and lo <= dt.date(d.year + 66, d.month, min(d.day, 28)) <= hi for d, _, a in f[1]) for f in fams])
    for name, keep in PATTERNS.items():
        s = build(fams, keep)
        pay = np.asarray(s.calculate(P, 2023), float)
        h23, v23 = has(s, 2023)
        main, law = 900.0 * h23, 301.0 * o22 + 599.0 * h23
        stay[name] = pay
        near = abs(pay - law) < abs(main - law) - 0.01
        far = abs(pay - law) > abs(main - law) + 0.01
        c = Counter((int(a), int(m), int(l)) for a, m, l, f in zip(pay.round(), main, law, far) if f)
        out.append(f"s{seed} {name[:14]}: {int((abs(pay - main) > .01).sum())}/{int(near.sum())}/{int(far.sum())} (66: {int((far & reach).sum())}) off {int((abs(pay - law) > .01).sum())} main {int((abs(main - law) > .01).sum())} {dict(Counter((int(x), int(m), int(l)) for x, m, l, f in zip(pay.round(), main, law, far & ~reach) if f))}")
        if name == "both":
            for i in np.flatnonzero(far & ~reach)[:3]:
                kind, ps, u, h = fams[i]
                d = " ".join(f"[{x.isoformat()} " + ",".join(f"{k[:9]}{v[0]}/{v[1]}" for k, v in q.items() if any(v)) + "]" for x, q, _ in ps)
                out.append(f"   #{i} {kind} {d} {list(u.values())} {h['region']} rent{h['rent']} true22 {v22[:, i].round().tolist()} 23 {v23[:, i].round().tolist()} got {pay[i]:.0f}")
    # Families with different entries side by side: each as on its own.
    names = list(PATTERNS)
    mix = [r.choice(names) for _ in fams]
    s = build(fams, lambda i, k: PATTERNS[mix[i]](i, k))
    got = np.asarray(s.calculate(P, 2023), float)
    bad = [(i, mix[i], float(got[i]), float(stay[mix[i]][i])) for i in range(N) if abs(got[i] - stay[mix[i]][i]) > .01]
    net = np.asarray(s.calculate("household_net_income", 2023), np.float64) - got
    out.append(f"s{seed} mixed: {len(bad)} differ {bad[:4]}; net income less payment {hashlib.sha256(net.round(2).tobytes()).hexdigest()[:12]}; main payment sum {900 * has(s, 2023)[0].sum()} payment sum {got.sum()}")
    ex = [x for x in out if x.startswith("   #")]
    out = [x.replace(f"s{seed} ", "") for x in out if not x.startswith("   #")]
    out = [f"s{seed} " + " @ ".join(out[i : i + 4]) for i in range(0, len(out), 4)]
    pytest.fail("\n".join(out + ex), pytrace=False)
