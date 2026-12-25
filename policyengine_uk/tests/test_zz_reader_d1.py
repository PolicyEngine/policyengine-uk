"""A reader's throwaway comparison. Not for merging."""

import hashlib
import importlib
import random
from collections import Counter

import numpy as np
import pytest

from policyengine_core.reforms import Reform
from policyengine_uk import CountryTaxBenefitSystem, Simulation

NAMES = [
    "council_tax_reduction_applicable_amount",
    "council_tax_reduction_premiums",
    "council_tax_reduction_enhanced_disability_premium",
    "council_tax_reduction_working_age_earnings_disregard",
]


class main_rules(Reform):
    def apply(self):
        for name in NAMES:
            module = importlib.import_module("policyengine_uk.tests.zz_main_d1." + name)
            self.update_variable(getattr(module, name))


REGION = dict(CARDIFF="WALES", POWYS="WALES", GLASGOW_CITY="SCOTLAND", FIFE="SCOTLAND", BELFAST="NORTHERN_IRELAND", OXFORD="SOUTH_EAST")
PLACES = ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"] * 5 + ["CARDIFF", "GLASGOW_CITY", "WANDSWORTH", "OXFORD", "BELFAST"]
N = 230
KNOWN = set(CountryTaxBenefitSystem().variables)
L3 = ("MERTON", "NEWHAM", "KINGSTON_UPON_THAMES")


FLAGS = ("esa_includes_support_component", "uc_limited_capability_for_work", "uc_limited_capability_for_WRA", "had_main_phase_esa_claim", "has_converted_esa_award", "receives_limited_capability_for_work_credits")


def draw(year, flags):
    r = random.Random(f"d1-3612-{year}-{flags}")
    homes = []
    for _ in range(N):
        def adult(ages):
            a = dict(age=r.choice(ages))
            if r.random() < 0.6:
                a["employment_income"] = r.choice([0, 1000, 5200, 9500, 11000, 14000, 21000])
                a["weekly_hours"] = r.choice([0, 12, 16, 16, 30, 37])
            if r.random() < 0.12:
                a["self_employment_income"] = r.choice([-3000, 0, 4000])
            if r.random() < 0.4:
                a["private_pension_income"] = r.choice([0, 2500, 6000, 9000])
            if r.random() < 0.45:
                a["esa_contrib"] = r.choice([0, 500, 4000, 7000])
            if r.random() < 0.12:
                a["is_disabled_for_benefits"] = True
            if r.random() < 0.12:
                a["pip_dl_category"] = r.choice(["STANDARD", "ENHANCED"])
            if r.random() < 0.05:
                a["carers_allowance"] = 3500
            if flags:
                for n in FLAGS:
                    if n in KNOWN:
                        a[n] = r.random() < 0.3
                    else:
                        r.random()
            return a

        fam = [("a", adult([18, 21, 24, 25, 34, 47, 58, 65, 67, 80]))]
        if r.random() < 0.5:
            b = adult([20])
            b["age"] = max(18, fam[0][1]["age"] + r.choice([-6, 0, 4]))
            fam.append(("b", b))
            if r.random() < 0.6:
                r.choice(fam)[1]["is_council_tax_reduction_applicant"] = True
        for j in range(r.choice([0, 0, 1, 2, 3])):
            c = dict(age=r.choice([0, 4, 9, 13, 17]))
            if r.random() < 0.6:
                c["childcare_expenses"] = r.choice([0, 1500, 6000, 9000, 15000])
            fam.append((f"c{j}", c))
        bens = [(fam, dict(would_claim_uc=r.random() < 0.1))]
        if r.random() < 0.2:
            bens.append(([("n", adult([19, 26, 44, 70]))], dict(would_claim_uc=False)))
        homes.append((r.choice(PLACES), bens, dict(council_tax=r.choice([0, 700, 1500, 2400]), savings=r.choice([0, 0, 0, 7000, 15999]))))
    return homes


def situation(year, homes, known):
    people, benunits, households = {}, {}, {}
    for i, (place, bens, home) in enumerate(homes):
        members = []
        for j, (fam, facts) in enumerate(bens):
            names = [f"{n}{j}_{i}" for n, _ in fam]
            for (n, f), key in zip(fam, names):
                assert set(f) <= known, set(f) - known
                people[key] = {k: {year: v} for k, v in f.items()}
            members += names
            assert set(facts) <= known, set(facts) - known
            benunits[f"f{j}_{i}"] = {"members": names, "would_claim_council_tax_reduction": {year: True}, **{k: {year: v} for k, v in facts.items()}}
        households[f"h{i}"] = {"members": members, "region": {year: REGION.get(place, "LONDON")}, "local_authority": {year: place}, **{k: {year: v} for k, v in home.items()}}
    return dict(people=people, benunits=benunits, households=households)


CTR = "simulated_council_tax_reduction_benunit"
P = "council_tax_reduction_working_age_"
OUT = [CTR, "council_tax_reduction_applicable_amount", "council_tax_reduction_applicable_income", P + "earnings_disregard", "council_tax_benefit"]
FACTS = ["council_tax_reduction_pensioner", P + "has_universal_credit", "disability_premium", "council_tax_reduction_head_applies_alone"]


def run(year, homes, known, *reform):
    sim = Simulation(situation=situation(year, homes, known), **(dict(reform=reform[0]) if reform else {}))
    return sim, {n: np.asarray(sim.calculate(n, year, map_to="benunit") if n == "council_tax_benefit" else sim.calculate(n, year), float) for n in OUT}, np.asarray(sim.calculate("household_net_income", year), float)


RATES = {2023: (84.80, 67.20, 33.70, 44.70, 19.55, 27.90), 2024: (90.50, 71.70, 35.95, 47.70, 20.85, 29.75), 2025: (92.05, 72.90, 36.55, 48.50, 21.20, 30.25), 2026: (95.55, 75.65, 37.95, 50.35, 22.00, 31.40)}


def decisions(p):
    """My reading of the inputs: (limited capability, support, component claim)."""
    esa, conv = p.get("esa_contrib", 0) > 0, p.get("has_converted_esa_award", False)
    lcw, wra, inc = (p.get(k) for k in ("uc_limited_capability_for_work", "uc_limited_capability_for_WRA", "esa_includes_support_component"))
    current = esa or conv
    support = bool(wra) or (current and inc is True and not (lcw and wra is False)) or (esa and inc is None and lcw is not True and wra is not False)
    work = bool(lcw) or support or conv
    return work, support, work and (current or p.get("had_main_phase_esa_claim", False))


def test_table():
    known = KNOWN
    lines = []
    esa = dict(esa_contrib=4000)
    app = dict(is_council_tax_reduction_applicant=True)
    pip = dict(pip_dl_category="STANDARD", is_disabled_for_benefits=True)
    kid = dict(age=5, childcare_expenses=9000)
    cases = {
        "ESA applicant, disabled partner 20h 14000": [dict(age=45, **app, **esa), dict(age=45, employment_income=14000, weekly_hours=20, **pip)],
        "same, nobody named, ESA first": [dict(age=45, **esa), dict(age=45, employment_income=14000, weekly_hours=20, **pip)],
        "same, disabled worker applies": [dict(age=45, **esa), dict(age=45, employment_income=14000, weekly_hours=20, **pip, **app)],
        "same, enhanced pip": [dict(age=45, **app, **esa), dict(age=45, employment_income=17000, weekly_hours=20, pip_dl_category="ENHANCED", is_disabled_for_benefits=True)],
        "same, 30h": [dict(age=45, **app, **esa), dict(age=45, employment_income=14000, weekly_hours=30, **pip)],
        "same, work group": [dict(age=45, uc_limited_capability_for_work=True, esa_includes_support_component=False, **app, **esa), dict(age=45, employment_income=14000, weekly_hours=20, **pip)],
        "childcare, disabled worker applies, partner ESA": [dict(age=40, employment_income=9500, weekly_hours=30, private_pension_income=8000, **pip, **app), dict(age=40, **esa), kid],
        "childcare, both ESA": [dict(age=40, employment_income=9500, weekly_hours=16, private_pension_income=8000, **app, **esa), dict(age=40, **esa), kid],
    }
    N4 = OUT[:4] + ["disability_premium", "council_tax_reduction_premiums"]
    for year, places in ((2026, L3), (2023, ("NEWHAM",))):
        for place in places:
            for name, people in cases.items():
                fam = [("abc"[i] if "childcare_expenses" not in p else "c0", p) for i, p in enumerate(people)]
                homes = [(place, [(fam, dict(would_claim_uc=False))], dict(council_tax=1500, savings=0))]
                s0, _, _ = run(year, homes, known, main_rules)
                s1, _, _ = run(year, homes, known)
                a, b = ([round(float(np.asarray(s.calculate(n, year), float)[0]), 2) for n in N4] for s in (s0, s1))
                lines.append(f"CASE {year} {place[:3]} {name}: main {a} branch {b}")
    home = [("MERTON", [([("a", dict(age=40, private_pension_income=8000, **esa))], dict(would_claim_uc=False))], dict(council_tax=1500, savings=0))]
    up = {"gov.local_authorities.merton.council_tax_reduction.working_age.esa_component.support": {"2026-01-01.2026-12-31": 100}}
    _, x, _ = run(2026, home, known)
    _, y, _ = run(2026, home, known, up)
    lines.append(f"REFORM support 100: {[round(float(x[n][0]), 2) for n in OUT[:4]]} {[round(float(y[n][0]), 2) for n in OUT[:4]]}")
    pytest.fail("\n".join(lines), pytrace=False)
