"""Throwaway: the same made-up homes on two commits, and single cases."""

import hashlib

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.utils.scenario import Scenario

REFORM = {"gov.social_security_scotland.carer_support_payment.rate": 100.0, "gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": 260.0}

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
        ("no count", tuple(range(2015, 2031))), ("no count, reform", (2024, 2026, 2028)),
        ("counts, year without the payment", tuple(range(2015, 2026))),
        ("counts, nobody paid", (2026, 2027, 2028, 2030)),
    ):
        for y in years:
            s = homes(np.random.default_rng(y + 77000), 200, y, not mode.startswith("no count"), mode == "counts, nobody paid")
            sim = Simulation(situation=s, **({"scenario": Scenario(parameter_changes=REFORM)} if "reform" in mode else {}))
            d, t, e = digest(sim, y)
            o.append(f"{mode} {y}: {d} net {t:.2f} CSP {(sim.calculate('carer_support_payment', y) > 0).sum()}")
    o[:] = [" ; ".join(o[z : z + 3]) for z in range(0, len(o), 3)]
    if HAS:
        for y in (2026, 2027, 2030):
            a, b = (Simulation(situation=homes(np.random.default_rng(y + 77000), 200, y, c, False)) for c in (False, True))
            pay = b.calculate(PAY, y, map_to="household").astype(float)
            for v in ("household_net_income", "hbai_household_net_income", "gov_spending", "pre_budget_change_household_benefits"):
                dv = b.calculate(v, y).astype(float) - a.calculate(v, y).astype(float)
                o.append(f"counts {y} {v}: homes up {(dv > 0.01).sum()} down {(dv < -0.01).sum()} largest {dv.max():.2f} off from the payment by at most {abs(dv - pay).max():.3f}")
            same = [v for v in NAMES if v in "income_tax national_insurance household_tax universal_credit housing_benefit pension_credit council_tax_benefit child_benefit tax_credits scottish_carer_supplement carer_support_payment carers_allowance".split() and a.calculate(v, y).tobytes() != b.calculate(v, y).tobytes()]
            o.append(f"counts {y}: other results that move: {same}")
    pytest.fail("\n".join(o), pytrace=False)


