"""Throwaway table for a review: not for merging."""
import hashlib
import inspect
import random

import numpy as np
import pytest
from policyengine_core.holders import Holder
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

COND = "wales_childcare_offer_parent_condition"
LIMIT = 10_000_000


def sim(year, homes, reform=None):
    people, bens, hhs = {}, {}, {}
    for h, (region, fams) in enumerate(homes):
        hm = []
        for f, (members, claims) in enumerate(fams):
            m = [f"p{h}_{f}_{i}" for i in range(len(members))]
            people.update({n: {k: (v if isinstance(v, dict) else {year: v}) for k, v in p.items()}
                           for n, p in zip(m, members)})
            bens[f"b{h}_{f}"] = {"members": m, **{k: {year: v} for k, v in claims.items()}}
            hm += m
        hhs[f"h{h}"] = {"members": hm, "region": {year: region}}
    return Simulation(situation={"people": people, "benunits": bens, "households": hhs},
                      **({"reform": reform} if reform else {}))


def pence(rng, lo, hi):
    return rng.randint(lo * 100, hi * 100) / 100


PIECES = {
    "pip": lambda r: dict(pip_dl_category=r.choice(["NONE", "STANDARD", "ENHANCED"]),
                          pip_m_category=r.choice(["STANDARD", "ENHANCED"])),
    "dla": lambda r: dict(dla_sc_category=r.choice(["NONE", "LOWER", "MIDDLE", "HIGHER"]),
                          dla_m_category=r.choice(["LOWER", "HIGHER"])),
    "ssp": lambda r: dict(statutory_sick_pay=pence(r, 1, 4000)),
    "smp": lambda r: dict(statutory_maternity_pay=pence(r, 1, 9000), statutory_paternity_pay=pence(r, 1, 900)),
    "wpa": lambda r: dict(widowed_parents_allowance=pence(r, 1, 8000), esa_contrib_reported=pence(r, 1, 7000)),
    "sp": lambda r: dict(age=67, state_pension_reported=pence(r, 3000, 13000)),
    "iidb": lambda r: dict(iidb_reported=pence(r, 1, 10000)),
    "sac": lambda r: dict(pension_contributions_via_salary_sacrifice=pence(r, 1, 30000),
                          pension_contributions_via_bonus_sacrifice=pence(r, 1, 9000)),
    "int": lambda r: dict(savings_interest_income=pence(r, 1, 30000)),
    "pens": lambda r: dict(private_pension_income=pence(r, 1, 30000)),
    "rent": lambda r: dict(property_income=pence(r, 1, 20000)),
    "loss": lambda r: dict(self_employment_income=-pence(r, 1, 60000)),
    "prof": lambda r: dict(self_employment_income=pence(r, 1, 40000)),
    "div": lambda r: dict(dividend_income=pence(r, 1, 20000)),
    "main": lambda r: dict(maintenance_income=pence(r, 1, 9000), sublet_income=pence(r, 1, 6000)),
    "bsp": lambda r: dict(bsp_reported=pence(r, 100, 6000)),
}


def exact(s, year, brk=False):
    p = s.tax_benefit_system.parameters(f"{year}-04-30").gov.welsh_government.childcare_offer.income
    cp = np.asarray(s.calculate("is_claimant_or_partner", year))
    tot, frac, big = 0, 0, 0
    per = s.populations["person"]
    names = [n for n in p.gross_income_sources if n != "employment_benefits"] + [
        "statutory_sick_pay", "statutory_maternity_pay", "statutory_paternity_pay"]
    for n in names:
        a = np.asarray(s.calculate(n, year), dtype=np.float64)
        w = np.rint(a * 100)
        tot = tot + w
        frac = np.maximum(frac, np.abs(a * 100 - w) > np.maximum(100 * 6 * np.spacing(np.abs(a).astype(np.float32)), .01))
        big = np.maximum(big, np.abs(a))
    ben = s.populations["benunit"]
    share, n_par = 0, ben.sum(cp)
    for n in p.benunit_gross_income_sources:
        a = np.asarray(s.calculate(n, year), dtype=np.float64)
        w = np.rint(a * 100)
        share = share + w
        frac = np.maximum(frac, ben.project(np.abs(a * 100 - w) > np.maximum(100 * 6 * np.spacing(np.abs(a).astype(np.float32)), .01)))
    tot = tot + np.where(cp, ben.project(share / np.maximum(n_par, 1)), 0)
    return tot, frac.astype(bool), big


@pytest.mark.parametrize("year", range(2019, 2031))
def test_cap(year):
    rng = random.Random(3316 + year)
    homes = []
    for _ in range(420):
        kinds = rng.sample(sorted(PIECES), rng.choice([1, 1, 2, 2, 3, 4]))
        first = {"age": 38}
        for k in kinds:
            first.update(PIECES[k](rng))
        first["employment_income"] = 60000.0
        kids = [dict(age=3)] + [dict(age=rng.choice([1, 6, 9]))] * rng.choice([0, 0, 1, 3])
        two = rng.random() < 0.5
        claims = {"would_claim_uc": False, "would_claim_child_benefit": rng.random() < 0.5}
        homes.append(("WALES", [([first] + ([dict(age=36, employment_income=20000.0)] if two else []) + kids, claims)]))
    a = sim(year, homes)
    tot, _, _ = exact(a, year)
    idx, i = [], 0
    for _, [(m, _)] in homes:
        idx.append(i)
        i += len(m)
    copies, off = [], []
    for (reg, [(m, c)]), j in zip(homes, idx):
        room = round(LIMIT - np.floor(tot[j])) + 6_000_000
        for d in (-1, 0, 1):
            x = dict(m[0], employment_income=(room + d) / 100)
            copies.append((reg, [([x] + m[1:], c)]))
            off.append(d)
    s = sim(year, copies)
    got = np.asarray(s.calculate(COND, year))
    offer = np.asarray(s.calculate("wales_childcare_offer", year))
    tot, frac, big = exact(s, year)
    i = n = wrong = skip = 0
    lines = []
    for h, ((_, [(m, c)]), d) in enumerate(zip(copies, off)):
        want = tot[i] <= LIMIT + 1e-6
        if frac[i] or m[0]["employment_income"] < 11000 or big[i] >= 131072:
            skip += 1
        else:
            n += 1
            if want != got[i]:
                wrong += 1
                if len(lines) < 3:
                    lines.append(f"C{year} total {tot[i] / 100:.4f} got {got[i]} offer {offer[h]:.2f} adults {int(len(m) > 1 and m[1].get('age', 0) > 20) + 1} {m[0]} {c}")
        i += len(m)
    pytest.fail("\n".join([f"C{year} n {n} skip {skip} wrong {wrong} within-a-penny {sum(1 for _ in off)}"] + lines))


def test_probe():
    o = ["X " + " ".join(inspect.getsource(Holder.get_input_periods).split())[:900]]
    kid = dict(age=3)
    cl = {"child_benefit": 0, "would_claim_uc": False}

    def one(year, first, reform=None, claims=cl):
        s = sim(year, [("WALES", [([dict(age=40, **first), kid], claims)])], reform)
        return s, float(s.calculate("wales_childcare_offer", year)[0])

    # A total of statutory pay supplied for an earlier year.
    for src in ("employment_benefits", "statutory_sick_pay"):
        for pay in (90000, 96000, 99990):
            s, v = one(2026, {"employment_income": pay, src: {2025: 8000}})
            o.append(f"X {src} 2025 only pay {pay} offer26 {v} read {float(s.calculate('employment_benefits', 2026)[0]):.2f}")
    # A child branch reads its parent's inputs.
    s, v = one(2026, {"employment_income": 96000, "employment_benefits": 5000})
    b = s.get_branch("zz")
    b.delete_arrays(COND)
    b.delete_arrays("wales_childcare_offer")
    o.append(f"X supplied total, child branch: parent {v} read {float(b.calculate('employment_benefits', 2026)[0])} branch {bool(b.calculate(COND, 2026)[0])}")
    c = s.clone()
    c.delete_arrays(COND)
    o.append(f"X clone {bool(c.calculate(COND, 2026)[0])}")
    s, v = one(2026, {"employment_income": 96000})
    s.set_input("employment_benefits", 2026, np.array([5000.0, 0.0]))
    s.delete_arrays(COND)
    o.append(f"X set after build {bool(s.calculate(COND, 2026)[0])}")
    # Minimum wages with part of a penny.
    for w in (12.345, 12.505, 12.875, 13.013):
        ref = {f"gov.hmrc.minimum_wage.{x}": {"2026-01-01.2100-12-31": w} for x in ()}
        least = round(w * 832, 2)
        for d in (-1, 0, 1):
            class Wage(Reform):
                def apply(self):
                    pass
            s = sim(2026, [("WALES", [([dict(age=40, employment_income=least + d / 100, minimum_wage=w), kid], cl)])])
            o.append(f"X wage {w} least {w * 832:.4f} pay {least + d / 100:.2f} {bool(s.calculate(COND, 2026)[0])}")
    pytest.fail("\n".join(o))


REG = ["WALES", "WALES", "WALES", "LONDON", "SCOTLAND", "NORTHERN_IRELAND"]


@pytest.mark.parametrize("year", [2015, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2029])
def test_general(year):
    rng = random.Random(99 + year)
    homes = []
    for _ in range(200):
        fams = []
        for _ in range(rng.choice([1, 1, 2])):
            ads = []
            for _ in range(rng.choice([1, 2])):
                a = dict(age=rng.choice([17, 19, 22, 30, 40, 68]), is_parent=True,
                         employment_income=float(rng.choice([0, 0, 5000, 9000, 12000, 30000, 99000, 100000, 100001, 140000])))
                for k in rng.sample(sorted(PIECES), rng.choice([0, 1, 2])):
                    age = a["age"]
                    a.update(PIECES[k](rng))
                    a["age"] = age
                if rng.random() < .15:
                    a["current_education"] = "TERTIARY"
                if rng.random() < .1:
                    a["receives_carers_allowance"] = True
                ads.append(a)
            fams.append((ads + [dict(age=x) for x in rng.sample([1, 3, 4, 8], rng.choice([1, 2]))], {}))
        homes.append((rng.choice(REG), fams))
    s = sim(year, homes)
    o = []
    for v in (COND, "wales_childcare_offer_eligible", "wales_childcare_offer", "household_net_income", "gov_spending"):
        x = np.round(np.asarray(s.calculate(v, year), float), 2)
        o.append(f"{v[:24]}={x.sum():.2f}:{hashlib.sha256(x.tobytes()).hexdigest()[:8]}")
    pytest.fail(f"G{year} " + " ".join(o))


@pytest.mark.parametrize("year", range(2019, 2031))
def test_minimum(year):
    rng = random.Random(16 + year)
    base = [(rng.choice([18, 20, 21, 22, 23, 24, 25, 30, 50, 67]), rng.choice([0, 0, 1, 2, 2])) for _ in range(300)]
    s0 = sim(year, [("WALES", [([dict(age=a, employment_income=1.0), dict(age=3)], {})]) for a, _ in base])
    wage = np.asarray(s0.calculate("minimum_wage", year), float)[::2]
    homes, want = [], []
    for (a, mode), w in zip(base, wage):
        whole = abs(w * 100 - round(w * 100)) < 1e-3
        least = round(w * 100) * 832 if whole else w * 83200
        for d in (-1, 0, 1):
            t = int(np.ceil(least - 1e-6)) + d
            se = 0 if mode == 0 else rng.randint(1, t - 1) if mode == 1 else -rng.randint(100, 12_000_000)
            homes.append(("WALES", [([dict(age=a, employment_income=(t - se) / 100, self_employment_income=se / 100,
                                            current_education="NOT_IN_EDUCATION"), dict(age=3)], {})]))
            want.append(t >= least - 1e-6)
    s = sim(year, homes)
    got = np.asarray(s.calculate(COND, year))[::2]
    bad = [(h[1][0][0][0], g) for h, g, x in zip(homes, got, want) if g != x]
    pytest.fail(f"M{year} n {len(want)} wrong {len(bad)} wages {sorted(set(np.round(wage, 5)))} {bad[:2]}")
