import hashlib
import random

import numpy as np
import pytest
from policyengine_uk import Simulation

BOOL = ["uc_is_in_startup_period", "uc_is_adopter_in_first_year",
        "uc_is_responsible_foster_parent_of_child_under_one",
        "uc_is_in_pregnancy_or_post_confinement_period",
        "tax_free_childcare_self_employment_start_up_period",
        "tax_free_childcare_qualifying_temporary_absence",
        "tax_free_childcare_on_carers_leave", "tax_free_childcare_on_adoption_leave",
        "tax_free_childcare_on_qualifying_leave", "tax_free_childcare_on_shared_parental_leave"]
VARS = ["universal_credit", "tax_free_childcare", "extended_childcare_entitlement",
        "targeted_childcare_entitlement", "council_tax_benefit", "scottish_child_payment",
        "cost_of_living_means_tested_payment", "warm_home_discount", "child_benefit",
        "housing_benefit", "pension_credit", "income_tax", "national_insurance",
        "benefit_cap_reduction", "best_start_foods", "household_benefits", "household_tax",
        "household_net_income", "winter_fuel_allowance", "free_school_meals"]
NAT = ["LONDON", "NORTH_WEST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
SIZE = 44


def draw(base, kind):
    rng = random.Random(f"q3321 {base}")
    Y = (base, base + 1, base + 2)
    s = {"people": {}, "benunits": {}, "households": {}}
    has = []
    for h in range(SIZE):
        shape = rng.choice(["single", "single", "couple", "couple", "lone", "lone", "family", "family", "two", "old", "student"])
        members, units, any_fact = [], [], False
        fams = 2 if shape == "two" else 1
        for f in range(fams):
            sh = rng.choice(["single", "lone", "couple"]) if shape == "two" else shape
            adults = 2 if sh in ("couple", "family", "old") else 1
            kids = rng.choice([1, 2, 3]) if sh in ("lone", "family") else 0
            um = []
            for a in range(adults):
                n = f"h{h}f{f}a{a}"
                age = rng.choice([66, 70, 80]) if sh == "old" and a == 0 else rng.choice([19, 22, 24, 25, 35, 45, 60])
                p = {"age": {base: age}}
                job = rng.choice(["trade", "trade", "trade", "wage", "none", "both"])
                if job in ("trade", "both"):
                    p["self_employment_income"] = {base: rng.choice([-2000, 0, 1, 4000, 4000, 9000, 16000, 24000, 50000])}
                    p["hours_worked"] = {base: rng.choice([0, 520, 1040, 1900])}
                    p["employment_status"] = {base: rng.choice(["FT_SELF_EMPLOYED", "PT_SELF_EMPLOYED"])}
                if job in ("wage", "both"):
                    p["employment_income"] = {base: rng.choice([1, 5000, 12570, 25000, 100000, 100001])}
                    p.setdefault("hours_worked", {base: rng.choice([520, 1900])})
                if sh == "student":
                    p["current_education"] = {base: "TERTIARY"}
                    p["is_in_full_time_education"] = {base: True}
                if rng.random() < 0.15:
                    p["private_pension_income"] = {base: rng.choice([1000, 12000])}
                facts = rng.sample(BOOL, rng.choice([0, 1, 1, 2, 3]) if a == 0 else rng.choice([0, 0, 0, 1]))
                for k in BOOL:
                    if kind == "repeat":
                        p[k] = {y: rng.random() < 0.35 for y in Y}
                    else:
                        p[k] = {base: k in facts, **({y: False for y in Y[1:]} if kind == "explicit" else {})}
                any_fact |= bool(facts)
                s["people"][n] = p
                um.append(n)
            for c in range(kids):
                n = f"h{h}f{f}c{c}"
                s["people"][n] = {"age": {base: rng.choice([0, 1, 2, 3, 6, 12])}, "childcare_expenses": {base: rng.choice([0, 0, 3000, 10000])}}
                um.append(n)
            s["benunits"][f"h{h}f{f}"] = {"members": um, "would_claim_uc": {base: rng.random() < 0.8},
                                         "would_claim_tfc": {base: rng.random() < 0.8}, "would_claim_extended_childcare": {base: rng.random() < 0.8},
                                         "benunit_reported_capital": {base: rng.choice([0, 0, 6000, 6001, 16000, 16001])}}
            members += um
        s["households"][f"h{h}"] = {"members": members, "region": {base: rng.choice(NAT)}, "rent": {base: rng.choice([0, 6000, 9600, 18000])},
                                    "council_tax": {base: rng.choice([0, 1500, 2400])}}
        has.append(any_fact)
    return s, Y, np.array(has)


def table(base, kind, reform):
    s, Y, has = draw(base, kind)
    sim = Simulation(situation=s, reform=reform)
    out = np.array([[np.asarray(sim.calculate(v, y, map_to="household"), dtype=float) for v in VARS] for y in Y])
    return np.round(out, 2) + 0.0, has


def dig(a):
    return hashlib.sha256(np.round(a * 10).astype(np.int64).tobytes()).hexdigest()[:7]


CASES = [(b, False) for b in range(2015, 2029)] + [(b, True) for b in (2016, 2021, 2025)]


@pytest.mark.parametrize("base, reformed", CASES)
def test_draw(base, reformed):
    reform = {"gov.dwp.universal_credit.means_test.reduction_rate": 0.4} if reformed else None
    blank, has = table(base, "blank", reform)
    expl, _ = table(base, "explicit", reform)
    rep, _ = table(base, "repeat", reform)
    d = blank - expl
    lines = [f"{base}{'R' if reformed else ''} expl {' '.join(dig(expl[i]) for i in range(3))} rep {' '.join(dig(rep[i]) for i in range(3))} nofact {dig(blank[:, :, ~has])} of {(~has).sum()} moved-nofact {int((abs(d[:, :, ~has]) > .05).any(axis=(0, 1)).sum())} first-year {int((abs(d[0]) > .05).sum())} homes {int((abs(d) > .05).any(axis=(0, 1)).sum())}"]
    for i in (1, 2):
        parts = []
        for j, v in enumerate(VARS):
            m = abs(d[i, j]) > 0.05
            if m.any():
                parts.append(f"{v[:16]} n{int(m.sum())} [{d[i, j].min():.2f},{d[i, j].max():.2f}]")
        lines.append(f" {base + i} blank-explicit: " + "; ".join(parts))
    pytest.fail("\n".join(x[:390] for x in lines), pytrace=False)
