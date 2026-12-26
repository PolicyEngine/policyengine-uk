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

RATE, CSP = 10.40, 86.45


def one(year=2026, country="ENGLAND", age=68, count=1, weeks=None, **kw):
    p = dict(age=age, carer_additional_people_count=count, care_hours=35.0 if country == "SCOTLAND" else 0.0,
             would_claim_carers_allowance=True, **kw)
    if weeks is not None:
        p["carer_additional_person_weeks"] = weeks
    return dict(country=country, families=[[p]])


def test_table():
    t = []
    head = "carer_additional_person_payment" in KNOWN
    t.append(f"SIDE {'head' if head else 'main'}")
    # 1. No new entry, and with it: main against head.
    homes = draw(300, 90210)
    for y in ():
        s = build(homes, y)
        t.append(f"NOENTRY {y} {digest(s, y)} hni {s.calculate('household_net_income', y).sum():.2f}")
    if not head:
        pytest.fail("\n".join(t), pytrace=False)
    # 2. Before the repair against after: the old net rate in the same formula.
    from policyengine_core.periods import period as P
    WK = 52
    def old(sim, y):
        pp, per = sim.populations["person"], P(str(y))
        g = sim.tax_benefit_system.parameters(per).gov.social_security_scotland
        count = np.maximum(pp("carer_additional_people_count", per), 0)
        paid, gross = pp("carer_support_payment", per), pp("carer_support_payment_pre_overlap", per)
        overlap = pp("carer_support_payment_overlapping_benefits", per)
        rate = g.carer_support_payment.rate
        full = np.asarray(rate * WK, dtype=gross.dtype)
        net = rate - np.round(overlap.astype(float), 2) / WK
        safe = np.where(rate > 0, rate, 1)
        est = paid / np.where(net > 0, net, safe)
        fa = (gross == full) & (paid == gross - overlap)
        est = np.where((gross > 0) & (gross < full), gross / safe, np.where(fa, WK, est))
        sup = pp("carer_additional_person_weeks", per)
        w = np.minimum(np.where(sup >= 0, sup, est), WK)
        return np.where((paid > 0) & (rate > 0), count * w * g.carer_additional_person_payment.rate, 0)
    r = np.random.default_rng(5)
    for h in homes:
        for f in h["families"]:
            for p in f:
                p["carer_additional_people_count"] = int(r.integers(-1, 4)) if p["age"] >= 16 else 0
                p["carer_additional_person_weeks"] = int(r.choice([-1, -1, 0, 1, 13, 52]))
                if p["age"] >= 16 and h["country"] != "SCOTLAND":
                    p["carer_support_payment"] = float(r.choice([0, 0, CSP, 13 * CSP, 13 * 36.45, 0.02]))
    for y in (2026,):
        s = build(homes, y)
        new = s.calculate("carer_additional_person_payment", y)
        o = old(s, y)
        d = np.flatnonzero(np.abs(new - o) > 0.005)
        t.append(f"REPAIR {y} people {len(new)} paid {(new > 0).sum()} moved {len(d)}")
        for i in d[:4]:
            t.append("   " + " ".join(f"{k}={s.calculate(k, y)[i]:.2f}" for k in ("carer_support_payment", "carer_support_payment_overlapping_benefits", "carer_additional_person_weeks")) + f" old {o[i]:.2f} new {new[i]:.2f}")
        for h in homes:
            for f in h["families"]:
                for p in f:
                    p["_c"] = p["carer_additional_people_count"]; p["carer_additional_people_count"] = 0
        z = build(homes, y)
        for h in homes:
            for f in h["families"]:
                for p in f:
                    p["carer_additional_people_count"] = p.pop("_c")
        pay = s.map_result(new, "person", "household")
        for n in OUT:
            a, b = s.calculate(n, y), z.calculate(n, y)
            dd = a - b
            if n == "poverty_gap_bhc" or np.abs(dd).max() > 0.02:
                q = pay if len(dd) == len(pay) else new if len(dd) == len(new) else dd
                sgn = -1 if n in ("gov_balance", "poverty_gap_bhc") else 1
                t.append(f"   {n}: up {(dd > .02).sum()} down {(dd < -.02).sum()} min {dd.min():.2f} max {dd.max():.2f} off-from-payment {np.abs(dd - sgn * q).max():.2f}")
    # 3. The rows of the wide run, without and with the weeks.
    rows = [
        ("51 weeks offset", dict(country="SCOTLAND", age=72, state_pension=51 * CSP), 1, 10.40),
        ("50 weeks offset", dict(country="SCOTLAND", age=72, state_pension=50 * CSP), 2, 20.80),
        ("12 of 13 offset", dict(country="SCOTLAND", age=72, state_pension=12 * CSP, carer_support_payment_pre_overlap=13 * CSP), 1, 10.40),
        ("mover 1 week", dict(age=72, state_pension=52 * CSP, carer_support_payment=CSP), 1, 10.40),
        ("mover 2 weeks", dict(age=72, state_pension=52 * CSP, carer_support_payment=2 * CSP), 2, 20.80),
        ("ceased", dict(country="SCOTLAND", age=40), 0, 0),
        ("last week", dict(country="SCOTLAND", age=40), 1, 10.40),
        ("earnings fall", dict(country="SCOTLAND", age=40, employment_income=7800.0), 25, 260.0),
        ("whole year", dict(country="SCOTLAND", age=40), 52, 540.80),
        # 4. The payment itself shows fewer than 52 payable weeks.
        ("mover 13w, then pension 39x110", dict(age=66, state_pension=39 * 110.0, carer_support_payment=13 * CSP), 13, 135.20),
        ("mover 13w, then pension 39x120", dict(age=66, state_pension=39 * 120.0, carer_support_payment=13 * CSP), 13, 135.20),
        ("mover 1w, pension 4400", dict(age=68, state_pension=4400.0, carer_support_payment=CSP), 1, 10.40),
        ("mover 2w, pension 4400", dict(age=68, state_pension=4400.0, carer_support_payment=2 * CSP), 2, 20.80),
        ("mover 1w, pension 4495.39", dict(age=68, state_pension=4495.39, carer_support_payment=CSP), 1, 10.40),
        ("mover 13w, then Mat. Allowance 20x194.32", dict(age=30, maternity_allowance=20 * 194.32, carer_support_payment=13 * CSP), 13, 135.20),
        ("Scot, supplied 13w, pension 39x110", dict(country="SCOTLAND", age=66, state_pension=39 * 110.0, carer_support_payment=13 * CSP), 13, 135.20),
        ("Scot, supplied 25w, MA 20x194.32", dict(country="SCOTLAND", age=30, maternity_allowance=20 * 194.32, carer_support_payment=25 * CSP), 25, 260.0),
    ]
    n = "carer_additional_person_payment"
    for name, kw, w, law in rows:
        a, b = build([one(**kw)], 2026), build([one(weeks=w, **kw)], 2026)
        t.append(f"ROW {name}: csp {a.calculate('carer_support_payment', 2026)[0]:.2f} overlap {a.calculate('carer_support_payment_overlapping_benefits', 2026)[0]:.2f} omitted {a.calculate(n, 2026)[0]:.2f} entered({w}) {b.calculate(n, 2026)[0]:.2f} law {law:.2f}")
    # Sentences of the description.
    from policyengine_core.reforms import Reform
    sc = "scottish_carer_supplement"
    for nm, kw in (("Scot 1 week", dict(country="SCOTLAND", age=40, carer_support_payment=CSP)), ("Scot 13 weeks", dict(country="SCOTLAND", age=40, carer_support_payment=13 * CSP)),
                   ("NI mover 13 weeks, 50 pension", dict(country="NORTHERN_IRELAND", age=72, state_pension=2600.0, carer_support_payment=13 * 36.45))):
        z = build([one(**kw)], 2026)
        t.append(f"SCS {nm}: supplement {z.calculate(sc, 2026)[0]:.2f} payment {z.calculate(n, 2026)[0]:.2f}")
    z = build([one(country="SCOTLAND", age=40, weeks={2026: 13}, count={2026: 1})], 2027, years=[2026, 2027])
    t.append(f"CARRY 13 weeks entered for 2026 only: 2027 {z.calculate(n, 2027)[0]:.2f}")
    ref = Reform.from_dict({"gov.contrib.policyengine.disable_simulated_benefits": {"2015-01-01.2100-12-31": True}}, country_id="uk")
    for ys in ([2025, 2026], [2026]):
        res = []
        for c in (0, 1):
            z = build([one(country="SCOTLAND", age=40, count=c, carers_allowance_reported={y: 4000.0 for y in ys[:1]})], 2026, years=[2025, 2026], extra=dict(reform=ref))
            res.append((float(z.calculate(n, 2026)[0]), float(z.calculate("household_net_income", 2026)[0])))
        t.append(f"DISABLED report for {ys[:1]}: {res}")
    kid = lambda c: dict(country="SCOTLAND", families=[[one(country='SCOTLAND', age=60)["families"][0][0]], [dict(age=30, care_hours=0.0, would_claim_carers_allowance=True, carer_support_payment=0.0, carer_additional_people_count=c)]])
    t.append("LARGEST " + " ".join(f"{y}: {build([one(country='SCOTLAND', age=40, count=3)], y).calculate(n, y)[0]:.2f}" for y in (2025, 2026, 2027, 2028, 2029, 2030)))
    # 5. Drawn weekly histories: law week by week.
    r = np.random.default_rng(77)
    H, laws, imp = [], [], []
    for _ in range(1500):
        k = r.choice(["constant", "starts", "stops"])
        weeks = int(r.integers(1, 53)) if r.random() < .5 else int(r.integers(1, 14))
        rate = float(np.round(r.choice([r.uniform(1, 86), r.uniform(87, 241)]), 2))
        pen = np.zeros(52)
        cut = int(r.integers(0, 52))
        if k == "constant": pen[:] = rate
        elif k == "starts": pen[cut:] = rate
        else: pen[:cut] = rate
        csp = np.zeros(52); csp[:weeks] = np.maximum(CSP - pen[:weeks], 0)
        if csp.sum() <= 0: continue
        H.append(one(age=68, state_pension=float(round(pen.sum(), 2)), carer_support_payment=float(round(csp.sum(), 2))))
        laws.append((csp > 0).sum() * RATE)
        imp.append(round(csp.sum(), 2) > round(52 * CSP - pen.sum(), 2) + .5 and pen.sum() < 52 * CSP)
    s = build(H, 2026)
    v, law, imp = s.calculate(n, 2026), np.array(laws), np.array(imp)
    further = np.abs(v - law) > law + .01
    for lab, m in (("payment above 4,495.40 less overlap", imp), ("others", ~imp)):
        t.append(f"HIST {lab}: {m.sum()} right {(np.abs(v - law)[m] < .02).sum()} further than main {further[m].sum()} at 540.80 {(np.abs(v[m] - 540.8) < .01).sum()}")
    pytest.fail("\n".join(t), pytrace=False)
