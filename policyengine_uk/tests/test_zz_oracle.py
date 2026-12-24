"""Throwaway: drawn families against a rule written from regulation 3."""
import random
import numpy as np
import pytest
from policyengine_uk import Simulation


def dob(index):  # grid month index -> the 6th
    return (index // 12) * 10000 + (index % 12 + 1) * 100 + 6


@pytest.mark.parametrize("year,rate", [(2024, 4.25), (2026, 4.65)])
@pytest.mark.parametrize("seed", [1, 2])
def test_rule(year, rate, seed):
    rnd = random.Random(seed * year)
    start = 12 * year + 3
    s = {"people": {}, "benunits": {}, "households": {}}
    expected, info = [], []

    def person(name, born, **kw):
        age = max((start + 6 - born) // 12, 0)
        d = dict(
            age=age, date_of_birth=dob(born), is_parent=False,
            is_claimant_or_partner=False, uc_is_ineligible_partner=False,
            current_education="NOT_IN_EDUCATION",
            is_looked_after_by_local_authority=False,
            healthy_start_mother_location="UNKNOWN",
            healthy_start_estimated_delivery_date=0,
            healthy_start_pregnancy_paid_weeks=0, employment_income=0,
        )
        d.update(kw)
        s["people"][name] = {k: {year: v} for k, v in d.items()}

    for i in range(700):
        benefit = rnd.choice(["UC", "UC", "IS", "ISW", "PC", "PC0", "ESA", "NONE"])
        nation = rnd.choice(["LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND"])
        people = []  # name, birth, flagged, cop, covered
        flag = rnd.random() < 0.5
        young = rnd.random() < 0.15 and benefit != "PC"
        born = start - 16 * 12 + rnd.randint(-8, 6) if young else start - 12 * rnd.randint(20, 44)
        on = benefit in ("UC", "IS", "PC")
        weeks = rnd.choice([0, 0, 10])
        person(f"a{i}", born, is_claimant_or_partner=True, is_parent=flag,
               healthy_start_pregnancy_paid_weeks=weeks)
        people.append((f"a{i}", born, flag, True, on))
        if rnd.random() < 0.4:
            b = start - 12 * rnd.randint(20, 44)
            f2, inel = rnd.random() < 0.5, rnd.random() < 0.4
            person(f"p{i}", b, is_claimant_or_partner=True, is_parent=f2,
                   uc_is_ineligible_partner=inel)
            people.append((f"p{i}", b, f2, True, on and not (benefit == "UC" and inel)))
        if not young and rnd.random() < 0.4:
            grown = rnd.random() < 0.25
            b = start - (12 * 22 if grown else rnd.randint(14 * 12 + 6, 18 * 12))
            f3 = rnd.random() < 0.8
            person(f"d{i}", b, is_parent=f3,
                   current_education="NOT_IN_EDUCATION" if grown else "UPPER_SECONDARY")
            people.append((f"d{i}", b, f3, False, on and not grown))
        babies = []
        for j in range(rnd.randint(1, 3)):
            b = start + rnd.randint(-50, 11)
            la = rnd.random() < 0.4
            loc = rnd.choice(["UNKNOWN", "IN_BENEFIT_UNIT", "ELSEWHERE"])
            due = b + rnd.choice([0, 0, 1, 3])
            has_due = rnd.random() < 0.5
            person(f"b{i}_{j}", b, is_looked_after_by_local_authority=la,
                   healthy_start_mother_location=loc,
                   healthy_start_estimated_delivery_date=dob(due) if has_due else 0)
            babies.append((f"b{i}_{j}", b, la, loc, due if has_due else b))
        s["benunits"][f"u{i}"] = {
            "members": [x[0] for x in people] + [x[0] for x in babies],
            **{k: {year: v} for k, v in dict(
                universal_credit=1000 if benefit == "UC" else 0,
                uc_earned_income_before_work_allowance=0,
                income_support=1000 if benefit.startswith("IS") else 0,
                working_tax_credit=500 if benefit == "ISW" else 0,
                child_tax_credit=0,
                claimant_or_partner_jsa_income=0,
                claimant_or_partner_esa_income=1000 if benefit == "ESA" else 0,
                pension_credit=1000 if benefit.startswith("PC") else 0,
                child_minimum_guarantee_addition=1000 if benefit == "PC" else 0,
                would_claim_healthy_start=True,
            ).items()},
        }
        s["households"][f"h{i}"] = {
            "members": s["benunits"][f"u{i}"]["members"], "region": {year: nation}
        }
        others = [x for x in people if x[2] and not x[3]]
        flagged = [x for x in people if x[2]]
        candidates = others or flagged or [x for x in people if x[3]]
        candidates = [x for x in candidates if x[4]]
        for x in people:
            under18 = max((start + 6 - x[1]) // 12, 0) < 18
            w = weeks if x[0][0] == "a" else 0
            ok = benefit != "NONE" or under18
            expected.append(w * rate * ok * (nation != "SCOTLAND"))
            info.append((x, benefit, nation))
        for name, b, la, loc, due in babies:
            covered = on and not la
            months = 0
            for m in range(start, start + 12):
                if b > m or m >= b + 48:
                    continue
                months += covered
                here = loc == "IN_BENEFIT_UNIT" or (loc == "UNKNOWN" and covered)
                limit = (max(b, due) if benefit == "IS" else b) + 12
                if here and m < limit and candidates:
                    months += m >= max(x[1] for x in candidates) + 192
            expected.append(months * 52 / 12 * rate * (nation != "SCOTLAND"))
            info.append((name, b - start, la, loc, due - b, benefit, nation, people))
    sim = Simulation(situation=s)
    got = np.asarray(sim.calculate("healthy_start_vouchers", year))
    bad = [(round(float(g), 2), round(e, 2), x) for g, e, x in zip(got, expected, info) if abs(g - e) > 0.02]
    print("people", len(got), "paid", int((got > 0).sum()), "bad", len(bad))
    assert not bad, bad[:6]
