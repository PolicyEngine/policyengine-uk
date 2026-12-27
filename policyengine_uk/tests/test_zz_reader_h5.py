import hashlib
import time
from contextlib import contextmanager

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.zz_main_hb_capital import (
    housing_benefit_assessable_capital as MainCapital,
)

NAME = "housing_benefit_assessable_capital"
COMPLETE = "housing_benefit_reported_capital"
MONEY = [0, 0, 250, 3000, 5999.99, 6000, 6000.01, 9000, 10000, 10000.01, 12001]
MONEY += [15999.99, 16000, 16000.01, 20000, 24000, 40000]
COUNTRIES = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


@contextmanager
def rule(sim, old):
    v = sim.tax_benefit_system.get_variable(NAME)
    keep = v.formulas
    if old:
        v.formulas = type(keep)({k: MainCapital.formula for k in keep})
    try:
        yield
    finally:
        v.formulas = keep


def draw(year, n, seed=5):
    r = np.random.RandomState(year * 10 + seed)
    out = []
    for h in range(n):
        k = r.choice([1, 2, 2, 2, 3])
        fams = []
        for f in range(k):
            old = r.rand() < 0.6 if f == 0 else r.rand() < 0.2
            ages = [int(r.choice([76, 82, 90]) if old else r.choice([22, 30, 45, 58]))]
            if r.rand() < 0.5:
                ages.append(int(r.choice([75, 81]) if old else r.choice([24, 41])))
            m = lambda p: float(r.choice(MONEY)) if r.rand() < p else 0.0
            fams.append(
                dict(
                    ages=ages, old=old, savings=m(0.8), shares=m(0.15), funds=m(0.1),
                    cash=[m(0.25) for _ in ages],
                    lisa=[float(r.choice([1000.03, 4000, 12000])) if year > 2017 and a < 60 and r.rand() < 0.2 else 0.0 for a in ages],
                    child=0 if old else int(r.choice([0, 0, 1, 2])),
                    childsav=float(r.choice([0, 0, 2000])),
                    earn=float(r.choice([0, 9000, 30000])) if not old else 0.0,
                    pen=float(r.choice([0, 3000, 9500, 14000])) if old else 0.0,
                    loss=bool(r.rand() < 0.1), student=bool(r.rand() < 0.08),
                    uc=bool(r.rand() < 0.15), pc=bool(r.rand() < 0.4),
                    land=0.0, resi=0.0, debt=0.0, abroad=0.0,
                )
            )
        if r.rand() < 0.3:
            o = fams[r.randint(k)]
            kind = r.choice(["land", "resi", "abroad"])
            o[kind] = float(r.choice([5000, 10000, 30000, 150000]))
            if kind == "resi":
                o["debt"] = float(r.choice([0, 3000, 200000]))
        out.append(
            dict(fams=fams, country=COUNTRIES[h % 4], rent=float(r.choice([5000, 7200, 10000])),
                 tenure=str(r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY"], p=[0.6, 0.25, 0.15])))
        )
    return out


def lisa_value(age, b, year):
    return round(b * (1 if age >= 60 else 0.8 if year == 2020 else 0.75) + 1e-9, 2)


def money_of(f, year):
    fin = f["savings"] + round(f["shares"] * 0.9 + 1e-9, 2) + f["funds"] + sum(f["cash"])
    fin += sum(lisa_value(a, b, year) for a, b in zip(f["ages"], f["lisa"]))
    prop = 0.9 * f["land"] + max(0, 0.9 * f["resi"] - f["debt"]) + 0.9 * f["abroad"]
    return round(fin, 2), round(prop, 2)


def build(homes, year, entries=None, complete=None):
    P, B, H = {}, {}, {}
    i = 0
    for h, home in enumerate(homes):
        mem = []
        kids = 0
        for f, fam in enumerate(home["fams"]):
            names = []
            for j, a in enumerate(fam["ages"]):
                n = f"p{h}_{f}_{j}"
                names.append(n)
                P[n] = {
                    "age": {year: a}, "employment_income": {year: fam["earn"] if j == 0 else 0},
                    "private_pension_income": {year: fam["pen"] if j == 0 else 0},
                    "state_pension": {year: 9000 if a >= 70 else 0},
                    "self_employment_income": {year: -1000 if fam["loss"] and j == 0 else 0},
                    "current_education": {year: "TERTIARY" if fam["student"] and j == 0 else "NOT_IN_EDUCATION"},
                    "cash_isa_balance": {year: fam["cash"][j]},
                    "lifetime_isa_balance": {year: fam["lisa"][j]},
                    "housing_benefit_reported": {year: 1 if f == 0 and j == 0 else 0},
                }
            for c in range(fam["child"]):
                n = f"c{h}_{f}_{c}"
                names.append(n)
                P[n] = {"age": {year: 5 + c}}
            if fam["child"]:
                kids += fam["childsav"]
            b = {"members": names, "would_claim_uc": {year: fam["uc"]}, "would_claim_pc": {year: fam["pc"]},
                 "would_claim_housing_benefit": {year: True}}
            if entries is not None:
                b["benunit_reported_capital"] = {year: entries[i]}
            if complete is not None:
                b[COMPLETE] = {year: complete[i]}
            B[f"b{h}_{f}"] = b
            mem += names
            i += 1
        s = lambda k: sum(f[k] for f in home["fams"])
        H[f"h{h}"] = {
            "members": mem, "country": {year: home["country"]}, "tenure_type": {year: home["tenure"]},
            "rent": {year: home["rent"]}, "savings": {year: s("savings") + kids},
            "directly_held_shares": {year: s("shares")}, "unit_and_investment_trusts": {year: s("funds")},
            "owned_land": {year: s("land")}, "other_residential_property_value": {year: s("resi")},
            "other_residential_property_secured_debt": {year: s("debt")},
            "overseas_property_value": {year: s("abroad")},
        }
    return Simulation(situation={"people": P, "benunits": B, "households": H})


OUT = [NAME, "housing_benefit", "household_net_income"]


def results(sim, year, old=False):
    with rule(sim, old):
        return [np.asarray(sim.calculate(v, year), dtype=float) for v in OUT]


IS_NEW = COMPLETE in Simulation(situation={"people": {"a": {"age": {2026: 30}}}}).tax_benefit_system.variables


def compare(years, n=32):
    start = time.time()
    rows, worst, digest = {}, [], hashlib.sha256()
    lines, homes_n, fams_n, notes = [], 0, 0, []
    for year in years:
        if time.time() - start > 850:
            notes.append(f"stopped before {year}")
            break
        homes = draw(year, n)
        fams = [(h, f) for h in homes for f in h["fams"]]
        homes_n += n
        fams_n += len(fams)
        fin = [money_of(f, year)[0] for _, f in fams]
        truth = [round(sum(money_of(f, year)), 2) for _, f in fams]
        first = [f is h["fams"][0] for h, f in fams]
        last = [f is h["fams"][-1] for h, f in fams]
        options = {
            "none": None,
            "all": fin,
            "tenant": [a if x else -1 for a, x in zip(fin, first)],
            "last": [a if x else -5 for a, x in zip(fin, last)],
        }
        for o, e in options.items():
            m = results(build(homes, year, e), year, True)
            for a in m:
                digest.update(np.round(a, 2).astype(np.float32).tobytes())
            if not IS_NEW:
                a = results(build(homes, year, e), year)
                assert all(np.array_equal(x, y) for x, y in zip(a, m))
                continue
            b = results(build(homes, year, e), year)
            t = results(build(homes, year, e, truth), year)
            hid = 0
            pos = 0
            for h_i, h in enumerate(homes):
                k = len(h["fams"])
                prop = any(f["land"] or f["resi"] or f["abroad"] for f in h["fams"])
                for f_i in range(k):
                    j = pos + f_i
                    ent = "none" if e is None else ("own" if e[j] >= 0 else "noentry")
                    key = (o, "prop" if prop else "noprop", "1fam" if k == 1 else "multi", ent)
                    c = rows.setdefault(key, dict(n=0, cn=0, cf=0, cs=0, an=0, af=0, asame=0, up=0.0, dn=0.0, moved=0, wrong=0))
                    c["n"] += 1
                    d0, d1 = abs(m[0][j] - t[0][j]), abs(b[0][j] - t[0][j])
                    c["cn"] += d1 < d0 - 0.02
                    c["cf"] += d1 > d0 + 0.02
                    d0, d1 = abs(m[1][j] - t[1][j]), abs(b[1][j] - t[1][j])
                    c["an"] += d1 < d0 - 0.02
                    c["af"] += d1 > d0 + 0.02
                    mv = b[1][j] - m[1][j]
                    c["moved"] += abs(mv) > 0.02
                    c["wrong"] += d1 > 0.02
                    c["up"], c["dn"] = max(c["up"], mv), min(c["dn"], mv)
                    if d1 > d0 + 0.02 or abs(b[0][j] - t[0][j]) > abs(m[0][j] - t[0][j]) + 0.02:
                        worst.append(f"FURTHER {year} {o} h{h_i} f{f_i} cap {m[0][j]:.2f}->{b[0][j]:.2f} law {t[0][j]:.2f} hb {m[1][j]:.2f}->{b[1][j]:.2f} law {t[1][j]:.2f} {h['fams'][f_i]}"[:380])
                pos += k
                d0, d1 = abs(m[2][h_i] - t[2][h_i]), abs(b[2][h_i] - t[2][h_i])
                c = rows.setdefault((o, "HOME net income"), dict(near=0, further=0, moved=0))
                c["near"] += d1 < d0 - 0.02
                c["further"] += d1 > d0 + 0.02
                c["moved"] += abs(b[2][h_i] - m[2][h_i]) > 0.02
                if d1 > d0 + 0.02:
                    worst.append(f"FURTHER-NI {year} {o} h{h_i} {m[2][h_i]:.2f}->{b[2][h_i]:.2f} law {t[2][h_i]:.2f}")
    lines.append(f"new={IS_NEW} years={years} homes={homes_n} fams={fams_n} digest={digest.hexdigest()[:20]} t={time.time()-start:.0f} {notes}")
    for k, c in rows.items():
        lines.append(" ".join(k) + ": " + " ".join(f"{a}={v:.2f}" if isinstance(v, float) else f"{a}={int(v)}" for a, v in c.items() if v))
    return lines + worst[:6]


@pytest.mark.parametrize("years", [(2015, 2019, 2023, 2027), (2016, 2020, 2024, 2028), (2017, 2021, 2025, 2029), (2018, 2022, 2026, 2030)])
def test_table(years):
    pytest.fail("\n".join(compare(years)))
