"""Throwaway: further made-up households, printed. Not for merging."""

import json

from policyengine_uk.tests import test_m4_measure_3632 as base

p, SC, C, KID = base.p, base.SC, base.C, base.KID
MORE = {}
RENT = dict(council_tax=0, tenure_type="RENT_FROM_COUNCIL")
FLAG = dict(is_disabled_for_benefits=True)
NOT_WRA = dict(uc_limited_capability_for_WRA=False)


def home(key, people, unit, year, place, **house):
    people = [
        dict(q, is_liable_for_household_rent=i == 0) for i, q in enumerate(people)
    ]
    MORE[f"{key}|{year}|{place}"] = (year, place, [(people, unit)], {**RENT, **house})


def employee(age, sc=None, **kw):
    return p(age, 16, sc, 0, employment_income=6_300, **kw)


# the year of a move to Universal Credit: an employee, and a new business
for year, place, esa in ((2025, "E", 2_400), (2026, "E", 1_200), (2026, "S", 1_200),
                         (2026, "N", 2_400)):  # fmt: skip
    unit = dict(esa_income=esa, would_claim_uc=True)
    for tag, pair in {
        "TF": [employee(45, True), p(42, sc=False)],
        "FT": [employee(45, False), p(42, sc=True)],
        "blank": [employee(45), p(42)],
        "mixed": [p(69), p(54)],
        "mixed-F": [p(69, sc=False), p(54, sc=False)],
        "wflag-FF": [employee(45, False, **FLAG), p(42, sc=False)],
        "wflag-FT": [employee(45, False, **FLAG), p(42, sc=True)],
        "wflag-FF-entered": [employee(45, False, **FLAG, **NOT_WRA), p(42, sc=False)],
        "wflag-blank": [employee(45, **FLAG), p(42)],
        "pflag-TF": [employee(45, True), p(42, sc=False, **FLAG)],
        "pflag-FT": [employee(45, False), p(42, sc=True, **FLAG)],
        "bothflag-FF": [employee(45, False, **FLAG), p(42, sc=False, **FLAG)],
        "bothflag-TF": [employee(45, True, **FLAG), p(42, sc=False, **FLAG)],
    }.items():
        for rent in (9_000, 30_000):
            home(f"ucm-{tag}-{rent}", pair, unit, year, place, rent=rent)
    new = dict(uc_is_in_startup_period=True)
    for tag, pair in {
        "TF": [p(45, 20, True, **new), p(42, sc=False)],
        "FT": [p(45, 20, False, **new), p(42, sc=True)],
        "wflag-FF": [p(45, 20, False, **new, **FLAG), p(42, sc=False)],
        "pflag-TF": [p(45, 20, True, **new), p(42, sc=False, **FLAG)],
    }.items():
        for rent in (9_000, 30_000):
            home(f"ucs-{tag}-{rent}", pair, unit, year, place, rent=rent)
# Housing Benefit and council tax reduction worked out by the model
for year in (2018, 2025):
    for place in "EWSN":
        for tag, pair, unit in (
            ("esa", [p(45, 20), p(42)], dict(esa_income=4_800)),
            ("esa-c", [p(45, 20), p(42, **{C: 4_700})], dict(esa_income=2_000)),
            ("esa-c-head", [p(45, **{C: 4_700}), p(42)], dict(esa_income=2_000)),
            ("esa-mixed", [p(69), p(54)], dict(esa_income=4_800)),
            ("jsa", [p(45, 20), p(42)], dict(jsa_income=2_300)),
            ("is", [p(45, 20), p(42)], dict(income_support=2_300, would_claim_IS=True)),
        ):
            unit = dict(unit, would_claim_housing_benefit=True)
            home(f"calc-{tag}", pair, unit, year, place, rent=9_000, council_tax=2_000)
# council tax reduction in the year of the move
for place in "EWS":
    for tag, pair in {
        "blank": [employee(45), p(42)],
        "wflag-FF": [employee(45, False, **FLAG), p(42, sc=False)],
        "c": [employee(45), p(42, **{C: 2_000})],
    }.items():
        unit = dict(esa_income=1_200, would_claim_uc=True)
        home(f"ctm-{tag}", pair, unit, 2026, place, rent=9_000, council_tax=2_000)
# income-based JSA beside work that regulation 53 leaves out, other nations
KIDS = [p(8, is_parent=False), p(6, is_parent=False)]
for year, couple_rate, credit, child in (
    (2016, 114.85, 6_105, 34.40),
    (2019, 114.85, 6_105, 34.40),
    (2022, 121.05, 6_285, 36.25),
    (2025, 144.65, 0, 43.30),
):
    unit = dict(
        jsa_income=round((couple_rate - 55) * 52, 2),
        child_benefit=round(child * 52, 2),
        **(dict(child_tax_credit=credit) if credit else {}),
    )
    for place in "EWSN":
        for ages in ((45, 42), (24, 22)):
            for tag, extra in (
                ("blank", {}),
                ("reg53", dict(jsa_remunerative_work_hours=0)),
            ):
                base.CASES.clear()
                pair = [p(ages[0], 20, profit=3_380, **extra), p(ages[1]), *KIDS]
                base.lodger(f"jsa53-{ages[0]}-{tag}", [(pair, unit)], (year,), place)
                MORE.update(base.CASES)


def test_more():
    base.CASES.clear()
    base.CASES.update(MORE)
    with base.get_context("fork").Pool(4) as pool:
        for rows in pool.imap(base.work, base.groups()):
            for key, row in rows.items():
                keep = {
                    n: v
                    for n, v in row.items()
                    if not n.startswith("#")
                    or n
                    in ("#uc_limited_capability_for_WRA", "#is_on_income_related_esa")
                }
                print("@@ROW", json.dumps([key, keep]))
    raise AssertionError("printed")
