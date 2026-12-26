"""Throwaway comparison on made-up homes. Not for merging."""
import hashlib
import numpy as np
import pytest
from policyengine_uk import Simulation, CountryTaxBenefitSystem

KNOWN = CountryTaxBenefitSystem().variables


def drop(d):
    return {k: v for k, v in d.items() if k in KNOWN or k == "members"}


def build(homes, year, extra=None, years=None):
    """homes: list of dict(country, council_tax, savings, families=[[person,...],...])"""
    P, B, H = {}, {}, {}
    years = years or [year]
    val = lambda v: v if isinstance(v, dict) else {y: v for y in years}
    for i, h in enumerate(homes):
        mem = []
        for j, fam in enumerate(h["families"]):
            ids = []
            for k, p in enumerate(fam):
                n = f"p{i}_{j}_{k}"
                P[n] = {a: val(v) for a, v in drop(p).items()}
                ids.append(n)
            B[f"b{i}_{j}"] = {"members": ids, "would_claim_uc": val(True)}
            mem += ids
        H[f"h{i}"] = {"members": mem}
        H[f"h{i}"].update(
            {a: val(v) for a, v in drop({k: v for k, v in h.items() if k != "families"}).items()}
        )
    return Simulation(situation={"people": P, "benunits": B, "households": H}, **(extra or {}))


NATIONS = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def draw(n, seed):
    r = np.random.default_rng(seed)
    out = []
    for i in range(n):
        def adult(old=False):
            age = int(r.integers(66, 90) if old else r.integers(18, 66))
            p = dict(
                age=age,
                employment_income=float(r.choice([0, 0, 7800, 10608, 10660, 23000, 60000])),
                self_employment_income=float(r.choice([0, 0, 0, -3000, 9000])),
                savings_interest_income=float(r.choice([0, 0, 40, 2500])),
                care_hours=float(r.choice([0, 20, 34, 35, 50])),
                would_claim_carers_allowance=bool(r.random() < 0.8),
                pip=0.0, state_pension=0.0,
                current_education="TERTIARY" if (age < 25 and r.random() < 0.5) else "NOT_IN_EDUCATION",
            )
            if old:
                p["state_pension"] = float(r.choice([0, 1500, 2600, 4495.40, 4495.0, 9000, 12000]))
                p["employment_income"] = 0.0
            return p
        def fam():
            old = r.random() < 0.3
            f = [adult(old)]
            if r.random() < 0.45:
                f.append(adult(old))
            if not old and r.random() < 0.4:
                f += [dict(age=int(a), employment_income=0.0, self_employment_income=0.0,
                           savings_interest_income=0.0, care_hours=0.0, would_claim_carers_allowance=False,
                           pip=0.0, state_pension=0.0, current_education="NOT_IN_EDUCATION")
                      for a in r.integers(0, 16, int(r.integers(1, 4)))]
            return f
        fams = [fam()] + ([fam()] if r.random() < 0.3 else [])
        out.append(dict(country=NATIONS[i % 4], council_tax=float(r.choice([0, 1200, 2500])),
                        savings=float(r.choice([0, 0, 7000, 20000])), rent=float(r.choice([0, 6000, 9000])),
                        families=fams))
    return out


OUT = ["household_net_income", "household_benefits", "gov_spending", "gov_balance", "household_tax",
       "hbai_household_net_income", "hbai_benefits", "pre_budget_change_household_benefits",
       "income_tax", "national_insurance", "universal_credit", "housing_benefit", "pension_credit",
       "council_tax_benefit", "carer_support_payment", "scottish_carer_supplement", "carers_allowance",
       "pip", "income_support", "poverty_gap_bhc"]


def digest(sim, year, names=OUT):
    h = hashlib.sha256()
    for n in names:
        h.update(np.asarray(sim.calculate(n, year)).astype(np.float64).round(3).tobytes())
    return h.hexdigest()[:10]

from decimal import Decimal, ROUND_FLOOR
PAY = "ni_pip_supplementary_payment"
MAXW = {**{y: 0 for y in range(2015, 2032)}, 2016: 38, 2017: 53, 2018: 53, 2019: 52, 2021: 10,
        2022: 53, 2023: 53, 2024: 53, 2025: 53, 2026: 53, 2027: 52}
DLA = [23.70, 63.65, 90.10, 110.40, 123.45, 133.75, 139.75, 187.45, 68.10, 89.995, 89.996, 90.0, 90.01, 92.30]
PIP = [0.0, 29.20, 58.10, 73.90, 80.0, 82.30, 103.10, 139.60, 187.45, 57.99, -1.0]


def law(dla, pip, w, y):
    d, p = Decimal(str(dla)), Decimal(str(pip))
    if p <= 0 or d - p < 10:
        return 0.0
    week = ((d - p) * 75).to_integral_value(ROUND_FLOOR) / 100
    return float(week * min(max(w, 0), MAXW[y]))


def test_table():
    t = []
    head = PAY in KNOWN
    t.append(f"SIDE {'head' if head else 'main'}")
    homes = draw(300, 40417)
    r = np.random.default_rng(12)
    for h in homes:
        for f in h["families"]:
            for p in f:
                p["pip"] = float(r.choice([0, 0, 29.20 * 52, 114.60 * 52, 82.30 * 26]))
    for y in (2015, 2017, 2020, 2022, 2025, 2026, 2027, 2029):
        s = build(homes, y)
        t.append(f"NOENTRY {y} {digest(s, y)} hni {s.calculate('household_net_income', y).sum():.2f}")
    if not head:
        pytest.fail("\n".join(t), pytrace=False)
    from policyengine_core.periods import period as P
    def old(sim, y, a, b, w):
        g = sim.tax_benefit_system.parameters(P(str(y))).gov.dfc.pip_supplementary_payment
        c = np.asarray(sim.calculate("country", y, map_to="person")).astype(str)
        loss = np.rint(np.float32(a).astype(float) * 100) - np.rint(np.float32(b).astype(float) * 100)
        ok = (c == "NORTHERN_IRELAND") & (b > 0) & (loss >= g.minimum_loss * 100)
        return np.where(ok, np.floor(loss * g.rate) * np.clip(w, 0, g.maximum_weeks) / 100, 0)
    for y in (2015, 2016, 2019, 2020, 2021, 2023, 2025, 2027, 2028):
        a, b, w = [], [], []
        for h in homes:
            for f in h["families"]:
                for p in f:
                    if p["age"] >= 16:
                        x = float(r.choice(DLA)) if r.random() < .6 else float(np.round(r.uniform(20, 190), 2))
                        z = float(r.choice(PIP)) if r.random() < .6 else float(np.round(r.uniform(20, 190), 2))
                        q = int(r.choice([-2, 0, 1, 4, 26, 52, 54]))
                    else:
                        x, z, q = 0.0, -1.0, 0
                    p.update(pre_transfer_dla_weekly=x, pip_at_reassessment_weekly=z, ni_pip_supplementary_payment_weeks=q)
                    a.append(x); b.append(z); w.append(q)
        s = build(homes, y)
        new = np.asarray(s.calculate(PAY, y), dtype=float)
        ni = np.asarray(s.calculate("country", y, map_to="person")).astype(str) == "NORTHERN_IRELAND"
        L = np.array([law(*q, y) for q in zip(a, b, w)]) * ni
        o = old(s, y, np.array(a), np.array(b), np.array(w))
        d = np.flatnonzero(np.abs(new - o) > .005)
        for h in homes:
            for f in h["families"]:
                for p in f:
                    p["ni_pip_supplementary_payment_weeks"] = 0
        z = build(homes, y)
        pay = s.map_result(new, "person", "household")
        parts = []
        for n in OUT:
            u, v = np.asarray(s.calculate(n, y), float), np.asarray(z.calculate(n, y), float)
            dd = u - v
            if np.abs(dd).max() > .02:
                q = pay if len(dd) == len(pay) else dd
                sgn = -1 if n in ("gov_balance", "poverty_gap_bhc") else 1
                parts.append(f"{n}[{dd.min():.0f},{dd.max():.0f};off {np.abs(dd - sgn * q).max():.2f}]")
        t.append(f"YEAR {y} people {len(new)} paid {(new > 0).sum()} max {new.max():.2f} off law {(np.abs(new - L) > .01).sum()} moved by repair {len(d)} "
                 + ";".join(f"{a[i]}/{b[i]}x{w[i]}:{o[i]:.2f}->{new[i]:.2f}" for i in d[:4]))
        t.append("   " + " ".join(parts))
    # Every pair of published-size weekly rates, whole pennies: law, before and after.
    r = np.random.default_rng(3)
    prs = [(float(np.round(q + g, 2)), float(q)) for q in np.round(r.uniform(5, 150, 700), 2) for g in (9.99, 10.0, 10.01, 33.33)]
    prs += [(float(np.round(q + g, 3)), float(q)) for q in np.round(r.uniform(5, 150, 200), 2) for g in (9.995, 9.996, 10.004)]
    hs = [dict(country="NORTHERN_IRELAND", families=[[dict(age=45, pre_transfer_dla_weekly=u, pip_at_reassessment_weekly=v, ni_pip_supplementary_payment_weeks=4)]]) for u, v in prs]
    s = build(hs, 2025)
    new = np.asarray(s.calculate(PAY, 2025), float)
    L = np.array([law(u, v, 4, 2025) for u, v in prs]); A, B = np.array(prs).T
    o = old(s, 2025, A, B, np.full(len(prs), 4))
    t.append(f"PAIRS {len(prs)} off law {(np.abs(new - L) > .005).sum()} pennies moved by repair {(np.abs(new - o)[:2800] > .005).sum()} fractions moved {(np.abs(new - o)[2800:] > .005).sum()}")
    from policyengine_core.reforms import Reform
    for path, val in (("rate", .8), ("rate", 1.0), ("minimum_loss", 5)):
        ref = Reform.from_dict({f"gov.dfc.pip_supplementary_payment.{path}": {"2025-01-01.2100-12-31": val}}, country_id="uk")
        s = build(hs[:2800], 2025, extra=dict(reform=ref))
        new = np.asarray(s.calculate(PAY, 2025), float)
        rt, ml = (Decimal(str(val)), 10) if path == "rate" else (Decimal("0.75"), val)
        L = np.array([float(((Decimal(str(u)) - Decimal(str(v))) * 100 * rt).to_integral_value(ROUND_FLOOR) / 100 * 4) if Decimal(str(u)) - Decimal(str(v)) >= ml else 0 for u, v in prs[:2800]])
        t.append(f"REFORM {path} {val}: off {(np.abs(new - L) > .005).sum()} of 2800, largest {np.abs(new - L).max():.2f}")
    rows = [("48 unchanged", 187.45, 29.20, 48, 5696.64), ("4 before the rise", 187.45, 29.20, 4, 474.72), ("44 after it", 187.45, 139.60, 44, 1578.72),
            ("transition loss 9", 187.45, 29.20, 0, 0), ("8 after absences", 140.0, 80.0, 8, 360), ("52 regardless", 140.0, 80.0, 52, None), ("appeal used the year", 140.0, 80.0, 0, 0),
            ("9.995", 89.995, 80.0, 4, 0), ("9.996", 89.996, 80.0, 4, 0), ("10", 90.0, 80.0, 4, 30), ("68.10-58.10", 68.10, 58.10, 4, 30),
            ("example", 139.75, 82.30, 52, 2240.16), ("page example", 150.95, 139.60, 26, 221.26), ("148.40/137.25", 148.40, 137.25, 26, 217.36),
            ("DLA 50 at transition, 45 at its end, PIP 37", 45.0, 37.0, 52, 312.0)]
    s = build([dict(country="NORTHERN_IRELAND", families=[[dict(age=45, pre_transfer_dla_weekly=a, pip_at_reassessment_weekly=b, ni_pip_supplementary_payment_weeks=w)]]) for _, a, b, w, _ in rows], 2025)
    v = s.calculate(PAY, 2025)
    for i, q in enumerate(rows):
        t.append(f"ROW {q[0]} {q[1]}/{q[2]}x{q[3]}: {v[i]:.2f} law {q[4]}")
    pytest.fail("\n".join(t), pytrace=False)
