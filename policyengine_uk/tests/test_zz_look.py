import itertools
from collections import Counter

import numpy as np
import pytest
from policyengine_uk import Simulation

PLACES = [("SOUTH_EAST", "MAIDSTONE", "MAIDSTONE"), ("LONDON", "MERTON", "OUTER_SOUTH_WEST_LONDON"),
          ("LONDON", "KINGSTON_UPON_THAMES", "OUTER_SOUTH_WEST_LONDON"), ("LONDON", "NEWHAM", "OUTER_EAST_LONDON"),
          ("SOUTH_EAST", "OXFORD", "OXFORD"), ("LONDON", "WESTMINSTER", "CENTRAL_LONDON"),
          ("SCOTLAND", "GLASGOW_CITY", "GREATER_GLASGOW"), ("WALES", "CARDIFF", "CARDIFF"),
          ("NORTHERN_IRELAND", None, "BELFAST")]
OUT = ["housing_benefit", "housing_benefit_LHA_allowed_bedrooms", "housing_benefit_LHA_category", "housing_benefit_non_dep_deductions",
       "LHA_allowed_bedrooms", "LHA_category", "uc_non_dep_deductions", "uc_housing_costs_element", "universal_credit",
       "council_tax_reduction_non_dep_deductions", "council_tax_reduction"]
NED = dict(current_education="NOT_IN_EDUCATION")
WORK = dict(employment_income=30_000, weekly_hours=40, **NED)
IDLE = dict(weekly_hours=0, **NED)
C, N = dict(is_claimant_or_partner=True), dict(is_claimant_or_partner=False)
OFF = dict(would_claim_uc=False, would_claim_housing_benefit=False)

# name -> (extra members of the renter's unit, [other units]); a member marked X is flagged
SHAPES = {
    "worker": ([], [[("X", dict(age=40, **WORK, **C))]]),
    "idle": ([], [[("X", dict(age=40, **IDLE, **C))]]),
    "in renter's unit": ([("X", dict(age=40, **WORK, **N))], []),
    "partner stays": ([], [[("X", dict(age=40, **WORK, **C)), ("p", dict(age=39, **IDLE, **C))]]),
    "renter's child stays": ([("k", dict(age=8, **N))], [[("X", dict(age=40, **WORK, **C))]]),
    "brother stays": ([], [[("X", dict(age=40, **WORK, **C))], [("b", dict(age=30, **WORK, **C))]]),
    "overnight care": ([], [[("X", dict(age=40, meets_lha_overnight_care_condition=True, **IDLE, **C))]]),
    "overnight in unit": ([("X", dict(age=40, meets_lha_overnight_care_condition=True, **IDLE, **N))], []),
    "both go": ([], [[("X", dict(age=40, **WORK, **C)), ("X", dict(age=12, **N))]]),
    "couple both go": ([], [[("X", dict(age=40, **WORK, **C)), ("X", dict(age=39, **IDLE, **C))]]),
    "aged 17 own unit": ([], [[("X", dict(age=17, **IDLE, **C))]]),
    "cannot share": ([], [[("X", dict(age=40, **IDLE, **C)), ("p", dict(age=39, meets_lha_overnight_care_condition=True, **IDLE, **C))]]),
    "two sons go": ([], [[("X", dict(age=40, **WORK, **C))], [("X", dict(age=38, **IDLE, **C))]]),
    "foster 17": ([], [[("f", dict(age=40, **IDLE, **C)), ("X", dict(age=17, is_child_or_young_person_placed_with_family=True, **IDLE, **N))]]),
}
FLAGS = {"patient": "is_hospital_patient_for_over_52_weeks", "visitor": "has_normal_home_elsewhere"}


def build(cases, year, flagged):
    """Universal Credit and Housing Benefit renters in simulations of their own: an
    input given for one family is nil for the others."""
    parts = [np.array([i for i, c in enumerate(cases) if bool(c[2]) == uc]) for uc in (False, True)]
    done = [build_one([cases[i] for i in part], year, flagged) for part in parts]
    order = np.argsort(np.concatenate(parts))
    return {v: np.concatenate([d[v] for d in done])[order] for v in OUT}


def build_one(cases, year, flagged):
    people, units, homes, first = {}, {}, {}, []
    y = lambda d: {k: {year: v} for k, v in d.items()}
    count = 0
    for n, (flag, age, uc, place, shape, tenure) in enumerate(cases):
        own, others = SHAPES[shape]
        members = []

        def add(prefix, items):
            nonlocal count
            ids = []
            for j, (mark, facts) in enumerate(items):
                facts = dict(facts)
                if mark == "X":
                    if flagged == "deleted":
                        continue
                    if flagged == "on":
                        facts[FLAGS[flag]] = True
                i = f"{prefix}{n}_{j}"
                people[i] = y(facts); ids.append(i)
            count += len(ids)
            return ids

        r = f"r{n}"; people[r] = y(dict(age=age, is_household_head=True, weekly_hours=0, **NED, **C)); count += 1
        ids = [r] + add("o", own)
        first.append(n + sum(1 for u in units if u.startswith("v")))
        renter = dict(would_claim_uc=bool(uc), claims_all_entitled_benefits=False, would_claim_council_tax_reduction=True)
        if not uc:
            renter |= dict(universal_credit_pre_benefit_cap=0, housing_benefit_eligible=True, would_claim_housing_benefit=True,
                           housing_benefit_applicable_amount=0, housing_benefit_applicable_income=0)
        units[f"u{n}"] = dict(members=ids, **y(renter)); members += ids
        for j, other in enumerate(others):
            ids = add(f"q{j}", other)
            if ids:
                units[f"v{n}_{j}"] = dict(members=ids, **y(OFF if uc else OFF | dict(universal_credit_pre_benefit_cap=0))); members += ids
        region, la, brma = PLACES[place]
        home = dict(region=region, brma=brma, tenure_type=tenure, rent=15_000, council_tax=2_000, savings=0)
        if la:
            home["local_authority"] = la
        homes[f"h{n}"] = dict(members=members, **y(home))
    s = Simulation(situation=dict(people=people, benunits=units, households=homes))
    out = {}
    for v in OUT:
        x = np.asarray(s.calculate(v, year))
        out[v] = x if s.tax_benefit_system.get_variable(v).entity.key == "household" else x[first]
    return out


@pytest.mark.parametrize("year, tenure", [(2018, "RENT_PRIVATELY"), (2023, "RENT_PRIVATELY"), (2026, "RENT_PRIVATELY"), (2026, "RENT_FROM_COUNCIL")])
def test_flagged_person_counts_like_nobody(year, tenure):
    cases = [c + (tenure,) for c in itertools.product(FLAGS, [30, 45, 70], [0, 1], range(9), SHAPES) if not (c[1] == 70 and c[2])]
    on, gone = build(cases, year, "on"), build(cases, year, "deleted")
    off = build(cases, year, "off")
    bad, moved = Counter(), Counter(); sample = {}
    for v in OUT:
        a, b, c = on[v].astype(str), gone[v].astype(str), off[v].astype(str)
        num = on[v].dtype.kind in "fiu"
        diff = np.abs(on[v] - gone[v]) > 0.02 if num else a != b
        chg = np.abs(on[v] - off[v]) > 0.02 if num else a != c
        moved[v] = int(chg.sum())
        for i in np.flatnonzero(diff):
            # A visitor still resides with a claimant under 35: reg 13D(2)(a)(i).
            if cases[i][0] == "visitor" and cases[i][1] == 30 and v in ("housing_benefit", "housing_benefit_LHA_category"):
                continue
            k = (v, cases[i][0], cases[i][1], cases[i][4]); bad[k] += 1
            sample.setdefault(k, (cases[i][2:4], a[i], b[i], c[i]))
    assert all(moved.values()), dict(moved)
    assert not bad, " | ".join(f"{k} {m} {sample[k]}" for k, m in sorted(bad.items(), key=str)[:6]).replace("np.str_", "")


@pytest.mark.parametrize("year", [2018, 2026])
def test_operations(year):
    FLAGS["operations"] = "is_away_on_armed_forces_operations"
    shapes = ["worker", "idle", "in renter's unit", "renter's child stays", "brother stays"]
    cases = [("operations",) + c + ("RENT_PRIVATELY",) for c in itertools.product([30, 45, 70], [0, 1], range(9), shapes) if not (c[0] == 70 and c[1])]
    on, gone, off = (build(cases, year, f) for f in ("on", "deleted", "off"))
    bad = Counter(); sample = {}
    for v, ref in [("housing_benefit_LHA_allowed_bedrooms", off), ("LHA_allowed_bedrooms", off), ("housing_benefit_LHA_category", off), ("LHA_category", off),
                   ("housing_benefit_non_dep_deductions", gone), ("uc_non_dep_deductions", gone), ("council_tax_reduction_non_dep_deductions", gone)]:
        for i in range(len(cases)):
            a, b = on[v][i], ref[v][i]
            if (abs(a - b) > 0.02) if on[v].dtype.kind in "fiu" else str(a) != str(b):
                if v.startswith("council_tax") and cases[i][3] == 7:
                    continue  # Wales still deducts
                k = (v, cases[i][1], cases[i][3], cases[i][4]); bad[k] += 1; sample.setdefault(k, (str(a), str(b)))
    assert not bad, " | ".join(f"{k} {m} {sample[k]}" for k, m in sorted(bad.items(), key=str)[:6])
