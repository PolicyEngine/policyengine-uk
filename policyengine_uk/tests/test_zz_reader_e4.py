"""Throwaway: the same made-up homes on two commits, and single cases."""

import hashlib

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

SYSTEM = CountryTaxBenefitSystem()
HAS = "carer_additional_people_count" in SYSTEM.variables
PAY = "carer_additional_person_payment"
NAMES = """household_net_income household_benefits gov_spending gov_balance hbai_household_net_income hbai_benefits
pre_budget_change_household_benefits income_tax national_insurance household_tax universal_credit housing_benefit
pension_credit council_tax_benefit child_benefit tax_credits scottish_carer_supplement carer_support_payment
carers_allowance in_poverty_bhc in_deep_poverty_bhc poverty_gap_bhc""".split()
NATIONS = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def homes(rng, n, year, counts, only_unpaid):
    s = {"people": {}, "benunits": {}, "households": {}}
    for h in range(n):
        country = str(rng.choice(NATIONS, p=[0.2, 0.5, 0.15, 0.15]))
        members = []
        for b in range(1 + (rng.random() < 0.25)):
            fam = []
            pensioner = rng.random() < 0.25
            for a in range(1 + (rng.random() < 0.5)):
                k = f"{h}_{b}_{a}"
                p = dict(
                    age=int(rng.integers(66, 90) if pensioner else rng.integers(17, 66)),
                    care_hours=float(rng.choice([0, 10, 35, 50])),
                    would_claim_carers_allowance=bool(rng.random() < 0.8),
                    employment_income=float(rng.choice([0, 0, 3000, 9000, 10608, 10609, 25000, 60000])),
                    self_employment_income=float(rng.choice([0, 0, 0, -5000, 4000])),
                    savings_interest_income=float(rng.choice([0, 0, 50, 4000])),
                    state_pension=float(rng.choice([0, 2600, 4495.40, 9000])) if pensioner else 0.0,
                    esa_contrib=float(rng.choice([0, 0, 0, 3822])),
                    maternity_allowance=float(rng.choice([0, 0, 0, 3000])),
                    carer_support_payment_marker=0,
                )
                p.pop("carer_support_payment_marker")
                if only_unpaid and country == "SCOTLAND":
                    p["care_hours"] = 0.0
                c, w = int(rng.integers(1, 4)), int(rng.integers(-1, 53))
                if counts and HAS:
                    p["carer_additional_people_count"], p["carer_additional_person_weeks"] = c, w
                s["people"][k] = {x: {year: v} for x, v in p.items()}
                fam.append(k)
            for ch in range(int(rng.integers(0, 3)) if not pensioner else 0):
                k = f"{h}_{b}_c{ch}"
                s["people"][k] = {"age": {year: int(rng.integers(0, 16))}}
                fam.append(k)
            s["benunits"][f"{h}_{b}"] = {
                "members": fam,
                "would_claim_uc": {year: True},
                "would_claim_pc": {year: True},
            }
            members += fam
        s["households"][str(h)] = {
            "members": members,
            "country": {year: country},
            "council_tax": {year: float(rng.choice([0, 1500, 2400]))},
            "rent": {year: float(rng.choice([0, 5000, 12000]))},
        }
    return s


def digest(sim, year):
    d, each = hashlib.sha256(), []
    for v in NAMES:
        x = np.asarray(sim.calculate(v, year))
        each.append(hashlib.sha256(x.tobytes()).hexdigest()[:4])
        d.update(x.tobytes())
    return d.hexdigest()[:16], float(sim.calculate("household_net_income", year).astype(float).sum()), "".join(each)


def one(year=2026, out=PAY, homes_=None, nations=None, **person):
    """homes_: list of homes, each a list of people's entries."""
    homes_ = homes_ or [[person]]
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, ps in enumerate(homes_):
        ks = []
        for i, p in enumerate(ps):
            p = dict(p)
            k = f"{h}_{i}"
            base = dict(age=40, care_hours=35, would_claim_carers_allowance=True)
            base.update(p)
            base.pop("country", 0)
            base = {n: v for n, v in base.items() if n in SYSTEM.variables}
            s["people"][k] = {n: (v if isinstance(v, dict) else {year: v}) for n, v in base.items()}
            ks.append(k)
        # Every adult is a family of their own, so each can have an award.
        for k in ks:
            s["benunits"][k] = {"members": [k]}
        s["households"][str(h)] = {"members": ks, "country": {year: ps[0].get("country", "SCOTLAND")}}
    sim = Simulation(situation=s)
    if isinstance(out, str):
        return np.asarray(sim.calculate(out, year)).astype(float).round(2).tolist() if out in SYSTEM.variables else None
    return [np.asarray(sim.calculate(o, y)).astype(float).round(2).tolist() if o in SYSTEM.variables else None for o, y in out]


def test_same_as_main():
    o = []
    for mode, years in (
        ("no count", (2015, 2018, 2022, 2025, 2026, 2027, 2030)),
        ("counts, year without the payment", (2015, 2018, 2022, 2025)),
        ("counts, nobody paid", (2026, 2027, 2030)),
    ):
        for y in years:
            s = homes(np.random.default_rng(y + 41), 250, y, mode != "no count", mode == "counts, nobody paid")
            sim = Simulation(situation=s)
            d, t, e = digest(sim, y)
            o.append(f"{mode} {y}: {d} net {t:.2f} people {len(s['people'])} paid CSP {(sim.calculate('carer_support_payment', y) > 0).sum()} {e}")
    if HAS:
        for y in (2026, 2027, 2030):
            a, b = (Simulation(situation=homes(np.random.default_rng(y + 41), 250, y, c, False)) for c in (False, True))
            pay = b.calculate(PAY, y, map_to="household").astype(float)
            for v in ("household_net_income", "hbai_household_net_income", "gov_spending", "pre_budget_change_household_benefits"):
                dv = b.calculate(v, y).astype(float) - a.calculate(v, y).astype(float)
                o.append(f"counts {y} {v}: homes up {(dv > 0.01).sum()} down {(dv < -0.01).sum()} largest {dv.max():.2f} off from the payment by at most {abs(dv - pay).max():.3f}")
            same = [v for v in NAMES if v in "income_tax national_insurance household_tax universal_credit housing_benefit pension_credit council_tax_benefit child_benefit tax_credits scottish_carer_supplement carer_support_payment carers_allowance".split() and a.calculate(v, y).tobytes() != b.calculate(v, y).tobytes()]
            o.append(f"counts {y}: other results that move: {same}")
    pytest.fail("\n".join(o), pytrace=False)


@pytest.mark.skipif(not HAS, reason="main")
def test_tolerance_and_cases():
    o = []
    # Every weekly pension in steps of 5p, 52 reduced weeks, and the payment off by d.
    P = [round(0.05 * i, 2) for i in range(1, 1729)]
    for d in (0, 0.01, -0.01, 0.5, 1.0, -1.0, 1.01, 2.0):
        ps = [(p, round(52 * (86.45 - p) + d, 2)) for p in P]
        ps = [(p, x) for p, x in ps if x > 0]
        x = np.array(one(homes_=[[dict(age=72, state_pension=round(52 * p, 2), carer_support_payment=q, care_hours=0, carer_additional_people_count=1)] for p, q in ps]))
        j = int(np.argmin(x))
        o.append(f"52 reduced weeks {d:+.2f}: n={len(x)} at 540.80 (penny) {(abs(x - 540.8) < 0.01).sum()} lowest {x.min():.2f} at pension {ps[j][0]} a week, highest {x.max():.2f}; below 535: {(x < 535).sum()}")
    rng = np.random.default_rng(5)
    ann = np.round(rng.uniform(100, 4480, 3000), 2)
    for name, pay in (
        ("each week rounded to a penny", np.round(52 * np.round(86.45 - ann / 52, 2), 2)),
        ("each week rounded down to 5p", np.round(52 * np.floor((86.45 - ann / 52) * 20 + 1e-9) / 20, 2)),
        ("year rounded to a pound", np.round(4495.40 - ann)),
    ):
        k = pay > 0
        x = np.array(one(homes_=[[dict(age=72, state_pension=float(a), carer_support_payment=float(q), care_hours=0, carer_additional_people_count=1)] for a, q in zip(ann[k], pay[k])]))
        o.append(f"{name}: at 540.80 {(abs(x - 540.8) < 0.01).sum()} of {len(x)}, lowest {x.min():.2f}, fall under half {(x < 270.4).sum()}")
    for p in (10, 25, 50, 80, 86.40):
        for lab, f in (("365/7", 365 / 7), ("53", 53)):
            o.append(f"pension {p} entered for {lab} weeks, payment for 52: {one(age=72, state_pension=round(p * f, 2), carer_support_payment=round(52 * (86.45 - p), 2), carer_additional_people_count=1)}; for both {one(age=72, state_pension=round(p * f, 2), carer_support_payment=round(f * (86.45 - p), 2), carer_additional_people_count=1)}")
    C = dict(carer_additional_people_count=1)
    o.append(f"ESA 40 weeks (3822), worked out: CSP/pay {one(out=[('carer_support_payment', 2026), (PAY, 2026)], esa_contrib=3822.0, **C)} law 124.80; 12 weeks and 1037.40 entered {one(esa_contrib=3822.0, carer_support_payment=1037.40, carer_additional_person_weeks=12, **C)}; payment only {one(esa_contrib=3822.0, carer_support_payment=1037.40, **C)}; weeks only {one(esa_contrib=3822.0, carer_additional_person_weeks=12, **C)}")
    o.append(f"ESA 47 weeks: {one(esa_contrib=47 * 95.55, **C)} law 52.00; count 3 {one(esa_contrib=47 * 95.55, carer_additional_people_count=3)}")
    o.append(f"MA 39 weeks at 100, worked out {one(maternity_allowance=3900.0, **C)} law 135.20; at 60 {one(maternity_allowance=2340.0, **C)} law 540.80")
    o.append(f"13 weeks, leaves, then 39 weeks of pension at 80 {one(country='ENGLAND', age=72, state_pension=3120.0, carer_support_payment=1123.85, **C)} law 135.20; 1 week then 51 at 86.40 {one(country='ENGLAND', age=72, state_pension=4406.4, carer_support_payment=86.45, **C)} law 10.40")
    o.append(f"two paid carers in one home (all; 13wk entered) {one(homes_=[[dict(**C, carer_additional_person_weeks=-1), dict(carer_additional_people_count=2, carer_additional_person_weeks=13)]])} law 540.80, 270.40")
    o.append(f"two homes, Scotland count 1, England count 2 {one(homes_=[[dict(**C)], [dict(country='ENGLAND', carer_additional_people_count=2)]])}; second home omits the weeks {one(homes_=[[dict(**C, carer_additional_person_weeks=13)], [dict(**C)]])}; second omits the count {one(homes_=[[dict(**C)], [dict()]])}")
    o.append(f"two homes, first enters CSP 1123.85, second omits it {one(out=[('carer_support_payment', 2026), (PAY, 2026)], homes_=[[dict(carer_support_payment=1123.85, **C)], [dict(**C)]])}")
    y = {2026: 1, 2027: 1}
    both = lambda v: {2026: v, 2027: v}
    o.append(f"13 weeks entered for 2026 only {one(out=[(PAY, 2026), (PAY, 2027)], age=both(40), care_hours=both(35), would_claim_carers_allowance=both(True), carer_additional_people_count=y, carer_additional_person_weeks={2026: 13})}")
    o.append(f"rates 2026-30 x52 {[one(year=z, **C)[0] for z in range(2026, 2031)]}; 2025 {one(year=2025, **C)}")
    S = "scottish_carer_supplement"
    o.append(f"supplement: 1 week entered {one(out=S, carer_support_payment=86.45)} 13 weeks {one(out=S, carer_support_payment=1123.85)} mover NI {one(out=S, country='NORTHERN_IRELAND', age=72, state_pension=2600.0, carer_support_payment=13 * 36.45)}")
    o.append(f"-1 count {one(carer_additional_people_count=-1)} weeks 60 {one(carer_additional_person_weeks=60, **C)} CSP -5 {one(carer_support_payment=-5.0, **C)} negative overlap {one(esa_contrib=-100.0, **C)}")
    try:
        from policyengine_uk.tests.test_disable_simulated_benefits_carers import REFORM_ON, dataset

        for would in (True, False):
            r = []
            for c in (0, 1):
                sim = Simulation(dataset=dataset(2025, ["SCOTLAND"], [4000]), scenario=REFORM_ON)
                for z in (2025, 2026):
                    sim.set_input("carer_additional_people_count", z, np.array([c]))
                    sim.set_input("would_claim_carers_allowance", z, np.array([would]))
                r.append((round(float(sim.calculate(PAY, 2026)[0]), 2), round(float(sim.calculate("household_net_income", 2026)[0]), 2)))
            o.append(f"simulated benefits off, 4000 reported, would claim {would}: {r}")
    except Exception as e:
        o.append(f"simulated benefits off: {type(e).__name__} {str(e)[:150]}")
    pytest.fail("\n".join(o), pytrace=False)
