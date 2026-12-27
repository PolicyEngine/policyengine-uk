"""Throwaway: working-age Housing Benefit worked out by the model. Not for merging."""

import base64
import gzip
import json
import signal
import time
import traceback

from policyengine_uk.tests import test_m4_measure_3632 as base

p, SC, C, KID = base.p, base.SC, base.C, base.KID
MORE = {}
SICK = dict(would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay=True)
ESA2 = dict(esa_income=2_000)


def employee(age, sc=None, **kw):
    return p(age, 16, sc, 0, employment_income=6_300, **kw)


PAIRS = {
    "esa": ([p(45, 20), p(42)], dict(esa_income=4_800)),
    "esa-idle": ([p(45), p(42)], dict(esa_income=4_800)),
    "esa-c-idle": ([p(45), p(42, **{C: 4_700})], ESA2),
    "esa-c-1w": ([employee(45), p(42, **{C: 4_700})], ESA2),
    "esa-c-sick": ([p(45), p(42, **{C: 4_700}, **SICK)], ESA2),
    "esa-c-1w-sick": ([employee(45), p(42, **{C: 4_700}, **SICK)], ESA2),
    "esa-c-1w-wsick": ([employee(45, **SICK), p(42, **{C: 4_700})], ESA2),
    "esa-mixed": ([p(69), p(54)], dict(esa_income=4_800)),
    "jsa": ([p(45, 20), p(42)], dict(jsa_income=2_300)),
    "is": ([p(45, 20), p(42)], dict(income_support=2_300, would_claim_IS=True)),
}
for tag, (pair, unit) in PAIRS.items():
    first = dict(is_liable_for_household_rent=True, housing_benefit_reported=9_000)
    other = dict(is_liable_for_household_rent=False, housing_benefit_reported=0)
    people = [{**pair[0], **first}, {**pair[1], **other}]
    for year in (2018, 2025, 2026):
        for place in "EWSN":
            family = dict(unit, would_claim_housing_benefit=True)
            home = dict(council_tax=2_000, tenure_type="RENT_FROM_COUNCIL", rent=9_000)
            if year == 2026:
                part = 0.5 if place == "N" else 0.25
                for name in ("esa_income", "jsa_income", "income_support"):
                    if name in family:
                        family[name] *= part
                family.update(
                    would_claim_uc_at_legacy_closure=False,
                    in_specified_or_temporary_accommodation=True,
                )
            MORE[f"hb-{tag}|{year}|{place}"] = (year, place, [(people, family)], home)


def test_more():
    base.CASES.clear()
    base.CASES.update(MORE)
    found = {}

    def late(*_):
        raise TimeoutError("over 100 seconds")

    signal.signal(signal.SIGALRM, late)
    start = time.time()
    for group in base.groups():
        if time.time() - start > 900:
            print("PROBLEM not started", group[1])
            continue
        signal.alarm(100)
        try:
            found.update(base.work(group))
        except BaseException as problem:
            last = traceback.format_tb(problem.__traceback__)[-1].strip()[:300]
            print("PROBLEM", type(problem).__name__, str(problem)[:200], group[1], last)
        signal.alarm(0)
    text = base64.b64encode(gzip.compress(json.dumps(found).encode(), 9)).decode()
    lines = [text[i : i + 380] for i in range(0, len(text), 380)]
    print(f"@@LINES {len(lines)} households {len(found)}")
    for i, line in enumerate(lines):
        print(f"@{i:03d}{line}")
    raise AssertionError("printed")
