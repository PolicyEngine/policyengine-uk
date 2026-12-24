import random
CAT = "council_tax_liability_disregard_category"
REL = "is_relevant_person_for_council_tax_exemption"
OTH = "has_other_council_tax_discount_disregard"
REGIONS = ["SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_WEST"]


def person(d):
    age = d.choice([0, 9, 15, 16, 17, 18, 18, 18, 19, 19, 20, 22, 24, 25, 30, 45, 45, 45, 66, 80])
    p = {"age": age}
    if age < 16:
        p["current_education"] = "LOWER_SECONDARY" if age > 11 else "PRIMARY" if age > 4 else "NOT_IN_EDUCATION"
    elif age < 20:
        p["current_education"] = d.choice(["UPPER_SECONDARY", "UPPER_SECONDARY", "TERTIARY", "NOT_IN_EDUCATION"])
    else:
        p["current_education"] = d.choice(["NOT_IN_EDUCATION"] * 4 + ["TERTIARY"])
    p[CAT] = d.choice(["UNKNOWN"] * 6 + ["NOT_DISREGARDED", "SEVERELY_MENTALLY_IMPAIRED", "SEVERELY_MENTALLY_IMPAIRED", "STUDENTS_ETC"])
    p[REL] = d.random() < 0.25
    p[OTH] = d.random() < 0.08
    p["employment_income"] = d.choice([0, 0, 0, 8_000, 30_000, 70_000, 130_000]) if age >= 16 else 0
    p["self_employment_income"] = d.choice([0, 0, 0, -5_000, 4_000]) if age >= 18 else 0
    return p


def homes(seed, n):
    d = random.Random(seed)
    out = []
    for _ in range(n):
        units = []
        for _ in range(d.choice([1, 1, 2])):
            units.append(([person(d) for _ in range(d.choice([1, 1, 2, 2, 3, 4]))],
                          {"would_claim_child_benefit": d.random() < 0.8, "child_benefit_opts_out": d.random() < 0.3}))
        out.append((d.choice(REGIONS), d.choice("ABCDEFGH"), d.choice([0, 1200, 1800, 1800]), units))
    return out


def P(age, edu="NOT_IN_EDUCATION", cat="UNKNOWN", rel=False, oth=False, inc=0, **k):
    return {"age": age, "current_education": edu, CAT: cat, REL: rel, OTH: oth, "employment_income": inc, "self_employment_income": 0, **k}


U, S, M = "UPPER_SECONDARY", "STUDENTS_ETC", "SEVERELY_MENTALLY_IMPAIRED"
HAND = {
    "lone parent+18 pupil": [[P(45), P(18, U)]],
    "lone parent+19 pupil": [[P(45), P(19, U)]],
    "lone parent+20 pupil": [[P(45), P(20, U)]],
    "lone parent+18 at uni unflagged": [[P(45), P(18, "TERTIARY")]],
    "lone parent+18 out of school": [[P(45), P(18)]],
    "couple+18 pupil": [[P(45), P(44), P(18, U)]],
    "couple+two 18 pupils": [[P(45), P(44), P(18, U), P(18, U)]],
    "gran, lone parent+18 pupil": [[P(70)], [P(45), P(18, U)]],
    "gran, 18 pupil own unit": [[P(70)], [P(18, U)]],
    "18 pupil alone": [[P(18, U)]],
    "18 pupil+17 pupil sibs": [[P(18, U), P(17, U)]],
    "18 pupil+18 pupil one unit": [[P(18, U), P(18, U)]],
    "19 pupil+18 pupil one unit": [[P(19, U), P(18, U)]],
    "19 partner of 45, pupil, parent flag": [[P(45, is_parent=True), P(19, U, is_parent=True), P(1)]],
    "lone parent+18 pupil on own UC": [[P(45), P(18, U, universal_credit_reported=3000)]],
    "adult+student cat": [[P(40)], [P(20, "TERTIARY", S)]],
    "couple one SMI": [[P(60), P(62, cat=M)]],
    "couple both SMI": [[P(60, cat=M), P(62, cat=M)]],
    "SMI alone": [[P(60, cat=M)]],
    "SMI+child": [[P(40, cat=M), P(9)]],
    "SMI+SMI child": [[P(40, cat=M), P(9, cat=M)]],
    "SMI+student rel": [[P(60, cat=M)], [P(20, "TERTIARY", S, True)]],
    "SMI+student cat only": [[P(60, cat=M)], [P(20, "TERTIARY", S)]],
    "SMI+student rel+child": [[P(60, cat=M)], [P(20, "TERTIARY", S, True), P(1)]],
    "3 students rel+cat": [[P(20, "TERTIARY", S, True)], [P(20, "TERTIARY", S, True)], [P(21, "TERTIARY", S, True)]],
    "students rel only": [[P(20, "TERTIARY", rel=True)], [P(20, "TERTIARY", rel=True)]],
    "students cat only": [[P(20, "TERTIARY", S)], [P(20, "TERTIARY", S)]],
    "student rel+cat+adult": [[P(40)], [P(20, "TERTIARY", S, True)]],
    "student rel only+adult": [[P(40)], [P(20, "TERTIARY", rel=True)]],
    "student parent rel+child": [[P(30, "TERTIARY", S, True), P(3)]],
    "17 alone": [[P(17)]],
    "17+17": [[P(17)], [P(17)]],
    "17+student rel": [[P(17)], [P(20, "TERTIARY", rel=True)]],
    "18 alone": [[P(18)]],
    "17+18": [[P(18)], [P(17)]],
    "carer other+80": [[P(80)], [P(50, oth=True)]],
    "carer other+80 SMI": [[P(80, cat=M)], [P(50, oth=True)]],
    "two carers other": [[P(50, oth=True)], [P(50, oth=True)]],
    "two adults": [[P(40), P(40)]],
    "one adult": [[P(40)]],
}


import hashlib

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system


def run(hs, year, reform=None):
    known = system.variables
    people, units, houses = {}, {}, {}
    for h, (region, band, amount, us) in enumerate(hs):
        ids = []
        for u, (members, flags) in enumerate(us):
            mine = []
            for m, p in enumerate(members):
                name = f"p{h}_{u}_{m}"
                mine.append(name)
                people[name] = {k: {year: v} for k, v in p.items() if k in known}
            units[f"b{h}_{u}"] = {"members": mine, **{k: {year: v} for k, v in flags.items()}}
            ids += mine
        houses[f"h{h}"] = {"members": ids, "region": {year: region}, "council_tax_band": {year: band},
                           "council_tax_band_d_amount": {year: amount}, "council_tax": {year: amount}}
    return Simulation(situation={"people": people, "benunits": units, "households": houses}, reform=reform)


CODES = {0: "0", 0.25: "1", 0.5: "2", 0.75: "3", 1: "4"}


def code(values):
    return "".join(CODES.get(round(float(v), 3) + 0.0, "?") for v in values)


def lines(tag, s):
    return [f"@{tag}|{i}|{s[i:i + 300]}" for i in range(0, len(s), 300)]


def results(sim, year, tag, whole=True):
    rate = sim.calculate("council_tax_discount_rate", year)
    gross = np.array(sim.calculate("simulated_council_tax", year), dtype=float)
    net = np.array(sim.calculate("simulated_council_tax_less_discounts", year), dtype=float)
    out = lines(tag + "R", code(rate))
    ratio = np.where(gross > 0, net / np.where(gross > 0, gross, 1), -1)
    out += lines(tag + "N", "".join("n" if r < 0 else code([r]) for r in ratio))
    if whole:
        row = f"@{tag}="
        for v in ["council_tax_reduction", "household_net_income", "gov_balance", "household_benefits", "simulated_council_tax", "child_benefit"]:
            a = np.array(sim.calculate(v, year), dtype=float).round(1) + 0.0
            row += f" {v[:16]} {hashlib.sha256(a.tobytes()).hexdigest()[:8]} {a.sum():.0f}"
        out.append(row)
    return out


def table(kind):
    out = []
    if kind == "hand":
        for year in (2015, 2025, 2026):
            for region in REGIONS[:4]:
                hs = [(region, "D", 1800, [(u, {}) for u in us]) for us in HAND.values()]
                out += results(run(hs, year), year, f"h{year}{region[:2]}", False)
    elif kind == "reform":
        root = "gov.local_authorities.council_tax.discounts."
        for name, r in {"min16": {root + "resident_minimum_age": {"2026": 16}},
                        "min21": {root + "resident_minimum_age": {"2026": 21}},
                        "pct0": {root + "appropriate_percentage.england": {"2026": 0}},
                        "pct50": {root + "appropriate_percentage.wales": {"2026": 0.5}}}.items():
            out += results(run(homes(77, 400), 2026, r), 2026, name, False)
    else:
        out += results(run(homes(int(kind), 600), int(kind)), int(kind), kind)
    return out


@pytest.mark.parametrize("kind", ["hand", "reform", "2015", "2019", "2024", "2026", "2030"])
def test_table(kind):
    pytest.fail("\n".join(table(kind)), pytrace=False)
