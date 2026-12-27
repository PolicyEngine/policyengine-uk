"""Throwaway: a random draw of made-up households. Not for merging."""

import base64
import gzip
import json
import random
from multiprocessing import get_context

from policyengine_uk.tests import test_m4_measure_3632 as base

p, SC, R, C, HEAD = base.p, base.SC, base.R, base.C, base.HEAD
PAIRS = [
    (45, 42), (42, 45), (45, 45), (30, 24), (23, 23), (22, 24), (35, 33), (60, 58),
    (69, 60), (60, 69), (69, 54), (75, 60), (82, 64), (68, 57), (64, 61),
]  # fmt: skip
DRAWN = {}


def drawn_person(rng, age, stated, stay_at_home):
    hours = 0 if rng.random() < stay_at_home else rng.choice([8, 15, 16, 20, 23, 24, 30])
    profit = rng.choice([1_040, 2_600, 5_000, 5_700, 9_000])
    sc = rng.random() < 0.5 if stated else None
    out = p(age, hours, sc, profit)
    out.setdefault("weekly_hours", 0)
    out.setdefault("self_employment_income", 0)
    return out


def draw():
    rng = random.Random(36320)
    for year in range(2015, 2028):
        for stated in (True, False):
            for n in range(75):
                pair = rng.choice(PAIRS)
                people = [drawn_person(rng, a, stated, 0.55) for a in pair]
                amount = rng.choice([1_500, 3_000, 4_800, 6_500, 9_000])
                kind = rng.choice(["family", "family", "family", "both", "one"])
                if year > 2025:
                    kind = "family"
                for q in people:
                    q[R] = 0
                    q[C] = 0
                if kind == "both":
                    for q in people:
                        q[R] = amount / 2
                elif kind == "one":
                    rng.choice(people)[R] = amount
                if rng.random() < 0.15:
                    q = rng.choice(people)
                    if q["age"] < 65 and not q["weekly_hours"]:
                        q[C] = 4_000
                unit = dict(
                    housing_benefit_pre_benefit_cap=rng.randrange(12_000, 30_000, 10),
                    would_claim_housing_benefit=True,
                )
                if kind == "family":
                    unit["esa_income"] = amount
                place = rng.choice("EEWSNL")
                key = f"draw-{'stated' if stated else 'blank'}-{kind}-{n}|{year}|{place}"
                DRAWN[key] = (year, place, [(people, unit)], dict(council_tax=0))
        if year > 2025:
            continue
        for n in range(60):
            others = []
            kinds = []
            for _ in range(rng.choice([1, 1, 2])):
                pair = rng.choice(PAIRS)
                people = [
                    dict(drawn_person(rng, a, False, 0.4), is_liable_for_household_rent=False)
                    for a in pair
                ]
                kind = rng.choice(["jsa_income", "jsa_income", "esa_income", "none"])
                kinds.append(kind[:4])
                amount = rng.choice([1_500, 3_000, 5_200, 7_500])
                others.append(
                    (
                        people,
                        dict(
                            jsa_income=amount if kind == "jsa_income" else 0,
                            esa_income=amount if kind == "esa_income" else 0,
                        ),
                    )
                )
            host = [
                dict(p(70, is_liable_for_household_rent=True), weekly_hours=0, self_employment_income=0)
            ]
            place = rng.choice("EWN")
            key = f"nd-draw-{'+'.join(kinds)}-{n}|{year}|{place}"
            DRAWN[key] = (
                year,
                place,
                [(host, dict(would_claim_pc=True))] + others,
                dict(council_tax=0, tenure_type="RENT_FROM_COUNCIL", rent=10_400),
            )


draw()


def test_draw():
    base.CASES.clear()
    base.CASES.update(DRAWN)
    found = {}
    with get_context("fork").Pool(4) as pool:
        for rows in pool.imap(base.work, base.groups()):
            found.update(rows)
    keep = ("net_income", "housing_benefit", "winter_fuel_allowance", "tax")
    rows = [
        [round(100 * found[key].get(name, 0)) for key in DRAWN] for name in keep
    ]
    text = base64.b64encode(
        gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), 9)
    ).decode()
    lines = [text[i : i + 390] for i in range(0, len(text), 390)]
    print(f"@@LINES {len(lines)} households {len(found)} of {len(DRAWN)}")
    for i, line in enumerate(lines):
        print(f"@{i:03d}{line}")
    raise AssertionError("printed")
