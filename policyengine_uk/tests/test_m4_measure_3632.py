"""Throwaway: made-up households, printed for a comparison. Not for merging."""

import base64
from collections import defaultdict
from multiprocessing import get_context
import gzip
import json

import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.variables.household.income.household_benefits import (
    HOUSEHOLD_BENEFIT_VARIABLES,
)

SC = "esa_includes_support_component"
EXEMPT_WORK = "esa_income_claimant_remunerative_work"
CASES = {}
ALL = list(range(2015, 2028))
REGION = dict(
    E="NORTH_EAST", L="LONDON", W="WALES", S="SCOTLAND", N="NORTHERN_IRELAND"
)


def p(age, w=0, sc=None, profit=None, **kw):
    out = dict(age=age, gender="MALE", **kw)
    if w:
        out.update(
            weekly_hours=w, self_employment_income=5_700 if profit is None else profit
        )
    if sc is not None:
        out[SC] = sc
    return out


def tenant(key, people, years=(2025,), places="E", hb=None, home=None, **family):
    """A family with an entered Housing Benefit award before the cap."""
    for year in years:
        for place in places:
            amount = hb or (24_000 if year < 2017 or place == "L" else 19_000)
            unit = dict(
                housing_benefit_pre_benefit_cap=amount,
                would_claim_housing_benefit=True,
                **family,
            )
            CASES[f"{key}|{year}|{place}"] = (
                year,
                place,
                [(people, unit)],
                dict(council_tax=0, **(home or {})),
            )


def lodger(key, others, years=(2025,), places="E", owner=False):
    """A 70-year-old on Pension Credit with other families in the home."""
    host = [p(70, is_liable_for_household_rent=not owner)]
    others = [
        ([dict(q, is_liable_for_household_rent=False) for q in people], family)
        for people, family in others
    ]
    home = (
        dict(council_tax=2_000, tenure_type="OWNED_OUTRIGHT", rent=0)
        if owner
        else dict(council_tax=0, tenure_type="RENT_FROM_COUNCIL", rent=10_400)
    )
    for year in years:
        for place in places:
            CASES[f"{key}|{year}|{place}"] = (
                year,
                place,
                [(host, dict(would_claim_pc=True))] + others,
                home,
            )


ESA = dict(esa_income=4_800)
GB4 = "EWSN"
# --- the couple's own Housing Benefit and the cap
tenant("mixed", [p(69), p(54)], ALL, GB4, **ESA)
tenant("mixed-second", [p(54), p(69)], (2017, 2025), GB4, **ESA)
tenant("mixed-sc-yes", [p(69), p(54, sc=True)], (2016, 2019, 2023, 2025), GB4, **ESA)
tenant("mixed-sc-no", [p(69), p(54, sc=False)], ALL, GB4, **ESA)
tenant("mixed-sc-elder-only", [p(69, sc=True), p(54)], **ESA)
tenant("idle", [p(45), p(42)], (2015, 2020, 2025), GB4, **ESA)
tenant("idle-TF", [p(45, sc=True), p(42, sc=False)], **ESA)
tenant("idle-FT", [p(45, sc=False), p(42, sc=True)], **ESA)
tenant("twins-TF", [p(45, sc=True), p(45, sc=False)], **ESA)
tenant("twins-FT", [p(45, sc=False), p(45, sc=True)], **ESA)
tenant("twins-1w-FT", [p(45, 20, False), p(45, sc=True)], (2018, 2025), GB4, **ESA)
tenant("twins-1w-TF", [p(45, 20, True), p(45, sc=False)], (2018, 2025), GB4, **ESA)
tenant("twins-2w-FT", [p(45, sc=False), p(45, 20, True)], **ESA)
tenant("twins-2w-TF", [p(45, sc=True), p(45, 20, False)], **ESA)
tenant("elderw", [p(45, 20), p(42)], (2015, 2020, 2025), GB4, **ESA)
tenant("elderw-FT", [p(45, 20, False), p(42, sc=True)], ALL, GB4 + "L", **ESA)
tenant("elderw-TF", [p(45, 20, True), p(42, sc=False)], ALL, GB4 + "L", **ESA)
tenant("youngerw-TF", [p(45, sc=True), p(42, 20, False)], **ESA)
tenant("youngerw-FT", [p(45, sc=False), p(42, 20, True)], **ESA)
tenant("youngerw-FT-flip", [p(42, 20, True), p(45, sc=False)], **ESA)
tenant("elderw-FT-flip", [p(42, sc=True), p(45, 20, False)], **ESA)
tenant("bothw", [p(45, 20), p(42, 20)], (2016, 2021, 2025), GB4, **ESA)
tenant("bothw-TF", [p(45, 20, True), p(42, 20, False)], (2021, 2025), GB4, **ESA)
tenant("bothw-FT", [p(45, 20, False), p(42, 20, True)], (2021, 2025), GB4, **ESA)
tenant("twins-bothw-FT", [p(45, 20, False), p(45, 20, True)], **ESA)
tenant("pens-youngw", [p(69), p(60, 20)], (2016, 2021, 2025), GB4, **ESA)
tenant("pens-youngw-T", [p(69), p(60, 20, True)], **ESA)
tenant("pensw-young", [p(69, 20), p(60)], (2021, 2025), GB4, **ESA)
tenant("both-pension-age", [p(69), p(68)], **ESA)
tenant("permitted", [p(69), p(54, 10, profit=5_000)], (2016, 2025), GB4, **ESA)
tenant("permitted-FT", [p(45, 10, False, 5_000), p(42, sc=True)], **ESA)
tenant("elder24-FT", [p(45, 24, False), p(42, sc=True)], **ESA)
tenant("elder23-FT", [p(45, 23, False), p(42, sc=True)], **ESA)
tenant("elder16-FT", [p(45, 16, False), p(42, sc=True)], **ESA)
tenant("elder15-FT", [p(45, 15, False), p(42, sc=True)], **ESA)
tenant("elder20-low-FT", [p(45, 20, False, 1_040), p(42, sc=True)], **ESA)
tenant("elder20-low1-FT", [p(45, 20, False, 1_041), p(42, sc=True)], **ESA)
CARER = dict(care_hours=36, cares_for_severely_disabled_person=True)
tenant(
    "carer30w-FT",
    [p(45, 30, False, 12_000, would_claim_carers_allowance=False, **CARER)]
    + [p(42, sc=True)],
    **ESA,
)
tenant(
    "carer30w-TF",
    [p(45, 30, True, 12_000, would_claim_carers_allowance=False, **CARER)]
    + [p(42, sc=False)],
    **ESA,
)
tenant("carer-paid", [p(69), p(54, sc=False, **CARER)], (2015, 2025), GB4, **ESA)
tenant("exempt-TF", [p(45, 20, True, **{EXEMPT_WORK: False}), p(42, sc=False)], **ESA)
tenant("exempt-FT", [p(45, 20, False, **{EXEMPT_WORK: False}), p(42, sc=True)], **ESA)
# --- reports
R = "esa_income_reported"
tenant(
    "both-report-elderw-TF",
    [p(45, 20, True, **{R: 2_400}), p(42, sc=False, **{R: 2_400})],
    (2018, 2025),
    GB4,
)
tenant(
    "both-report-elderw-FT",
    [p(45, 20, False, **{R: 2_400}), p(42, sc=True, **{R: 2_400})],
    (2018, 2025),
    GB4,
)
tenant(
    "both-report-idle-FT",
    [p(45, sc=False, **{R: 2_400}), p(42, sc=True, **{R: 2_400})],
)
tenant("both-report-mixed", [p(69, **{R: 2_400}), p(54, **{R: 2_400})])
tenant("elderw-reports-alone", [p(45, 20, True, **{R: 4_800}), p(42)])
tenant("younger-reports", [p(45, 20), p(42, **{R: 4_800})])
tenant("younger-reports-idle-FT", [p(45, sc=False), p(42, sc=True, **{R: 4_800})])
tenant("elder-reports-idle-FT", [p(45, sc=False, **{R: 4_800}), p(42, sc=True)])
tenant("elderw-reports-family-TF", [p(45, 20, True, **{R: 4_800}), p(42)], **ESA)
tenant("mixed-elder-reports", [p(69, **{R: 4_800}), p(54)], **ESA)
tenant("mixed-younger-reports", [p(69), p(54, **{R: 4_800})])
# --- a grown child in the family, or beside it
GROWN = dict(is_parent=False)
tenant(
    "grown-child-reports", [p(69), p(54), p(22, **{R: 4_000}, **GROWN)], esa_income=8_800
)
tenant("grown-child-reports-only", [p(69), p(54), p(22, **{R: 4_000}, **GROWN)])
tenant("grown-child-quiet", [p(69), p(54), p(22, **GROWN)], **ESA)
tenant(
    "grown-child-elderw-FT",
    [p(47, 20, False), p(45, sc=True), p(20, **GROWN)],
    **ESA,
)
# --- contributory ESA beside it
C = "esa_contrib"
tenant("contrib-elder-FT", [p(45, sc=False, **{C: 4_700}), p(42, sc=True)], **ESA)
tenant("contrib-elder-TF", [p(45, sc=True, **{C: 4_700}), p(42, sc=False)], **ESA)
tenant("contrib-younger-TF", [p(45, sc=True), p(42, sc=False, **{C: 4_700})], **ESA)
tenant("contrib-younger-FT", [p(45, sc=False), p(42, sc=True, **{C: 4_700})], **ESA)
tenant("contrib-elderw-F", [p(45, 20, True), p(42, sc=False, **{C: 4_700})], **ESA)
tenant("contrib-elderw-T", [p(45, 20, False), p(42, sc=True, **{C: 4_700})], **ESA)
tenant("contrib-mixed-F", [p(69), p(54, sc=False, **{C: 4_700})], **ESA)
tenant("contrib-mixed", [p(69), p(54, **{C: 4_700})], **ESA)
tenant("contrib-alone-F", [p(45), p(42, sc=False, **{C: 4_700})])
# --- other awards, alone and together
JSA = dict(jsa_income=2_300)
IS = dict(income_support=2_300, would_claim_IS=True)
tenant("jsa-elderw", [p(45, 20), p(42)], (2018, 2025), GB4, **JSA)
tenant("jsa-mixed", [p(69), p(60)], (2018, 2025), "E", **JSA)
tenant("jsa-contrib-esa", [p(45, 20), p(42, sc=True, **{C: 4_700})], **JSA)
tenant("jsa-contrib-esa-F", [p(45), p(42, sc=False, **{C: 4_700})], **JSA)
tenant("is-elderw", [p(45, 20), p(42)], (2018, 2025), GB4, **IS)
tenant("is-contrib-esa", [p(45), p(42, sc=True, **{C: 4_700})], **IS)
KID = p(8, is_parent=False)
CREDITS = dict(child_tax_credit=3_800, child_benefit=1_331, would_claim_CTC=True)
tenant(
    "credits-elderw-FT", [p(45, 20, False), p(42, sc=True), KID], (2018, 2024), GB4,
    **ESA, **CREDITS,
)
tenant(
    "credits-elderw-TF", [p(45, 20, True), p(42, sc=False), KID], (2018, 2024), GB4,
    **ESA, **CREDITS,
)
tenant("credits-mixed", [p(69), p(54), KID], (2018, 2024), GB4, **ESA, **CREDITS)
tenant("credits-jsa", [p(45, 20), p(42), KID], (2018, 2024), "E", **JSA, **CREDITS)
tenant(
    "wtc-elderw-TF",
    [p(45, 20, True), p(42, sc=False), KID],
    (2024,),
    "E",
    working_tax_credit=2_000,
    would_claim_WTC=True,
    **ESA,
    **CREDITS,
)
# --- students and under-18s
STUDENT = dict(current_education="TERTIARY", in_HE=True)
tenant("student-elder-idle-TF", [p(45, sc=True, **STUDENT), p(42, 20, False)], **ESA)
tenant("student-younger-FT", [p(45, 20, False), p(42, sc=True, **STUDENT)], **ESA)
tenant("student-younger-idle", [p(45), p(42, **STUDENT)], **ESA)
tenant("student-elder-idle", [p(45, **STUDENT), p(42)], **ESA)
tenant("studentw-elder", [p(45, 20, False, **STUDENT), p(42, sc=True)], **ESA)
tenant("teens-idle", [p(17), p(17)], (2018, 2025), "E", **ESA)
tenant("teens-1w-FT", [p(17, 20, False), p(17, sc=True)], (2018, 2025), "E", **ESA)
tenant("teen-19w-FT", [p(19, 20, False), p(17, sc=True)], (2018, 2025), GB4, **ESA)
tenant("teen-19w-TF", [p(19, 20, True), p(17, sc=False)], **ESA)
SCHOOL = dict(
    current_education="POST_SECONDARY",
    bursary_fund_16_to_19_participation_costs=1_000,
    bursary_fund_16_to_19_self_supporting=True,
)
tenant("sixthform-17", [p(19, 20), p(17, **SCHOOL)], **ESA)
tenant("sixthform-18w", [p(18, 20, **SCHOOL), p(18)], **ESA)
# --- pension age in earlier years
tenant("woman-64-man-50", [dict(p(64), gender="FEMALE"), p(50)], (2015,), GB4, **ESA)
tenant("man-65", [p(65), p(50)], (2017, 2019), "EN", **ESA)
tenant("man-66", [p(66), p(50)], (2020, 2025, 2026, 2027), "EN", **ESA)
# --- the end of the awards, temporary accommodation
TEMP = dict(in_specified_or_temporary_accommodation=True)
STAY = dict(would_claim_uc_at_legacy_closure=False)
for hb in (24_000, 30_000):
    for tag, esa, place in (("gb", 1_200, "EWS"), ("ni", 2_400, "N")):
        kw = dict(years=(2026,), places=place, hb=hb, esa_income=esa, **TEMP)
        tenant(f"temp{hb}-FT-{tag}", [p(45, 20, False), p(42, sc=True)], **kw, **STAY)
        tenant(f"temp{hb}-TF-{tag}", [p(45, 20, True), p(42, sc=False)], **kw, **STAY)
        tenant(f"temp{hb}-idle-{tag}", [p(45), p(42)], **kw, **STAY)
        tenant(f"temp{hb}-mixed-{tag}", [p(69), p(54)], **kw, **STAY)
        tenant(f"temp{hb}-FT-uc-{tag}", [p(45, 20, False), p(42, sc=True)], **kw)
        tenant(f"temp{hb}-mixed-uc-{tag}", [p(69), p(54)], **kw)
SAVED = {R: 4_800, "esa_income_appointee_saving": True}
tenant(
    "saved-elderw-FT",
    [p(45, 20, False), p(42, sc=True, **SAVED)],
    (2026, 2027),
    GB4,
    **STAY,
)
tenant(
    "saved-both-report-TF",
    [p(45, 20, True, **{R: 2_400}), p(42, sc=False, **dict(SAVED, **{R: 2_400}))],
    (2026, 2027),
    GB4,
    **STAY,
)
tenant("saved-mixed", [p(69), p(54, **SAVED)], (2026, 2027), GB4, **STAY)
tenant("saved-mixed-elder", [p(69, **SAVED), p(54)], (2026, 2027), "EN", **STAY)
tenant(
    "ended-both-report-TF",
    [p(45, 20, True, **{R: 600}), p(42, sc=False, **{R: 600})],
    (2026,),
    "EN",
    hb=30_000,
    **TEMP,
    **STAY,
)
# --- the year of a move to Universal Credit, a private tenant
for tag, pair in {
    "mixed": [p(69), p(54)],
    "elderw-FT": [p(45, 20, False), p(42, sc=True)],
    "elderw-TF": [p(45, 20, True), p(42, sc=False)],
    "idle": [p(45), p(42)],
    "elderw-disabled-FT": [
        p(45, 20, False),
        p(42, sc=True, is_disabled_for_benefits=True),
    ],
    "elderw-disabled-TF": [
        p(45, 20, True, is_disabled_for_benefits=True),
        p(42, sc=False, is_disabled_for_benefits=True),
    ],
}.items():
    for year, place, esa in ((2026, "E", 1_200), (2026, "N", 2_400), (2025, "E", 2_400)):
        CASES[f"uc-{tag}|{year}|{place}"] = (
            year,
            place,
            [
                (
                    [dict(q, is_liable_for_household_rent=i == 0) for i, q in enumerate(pair)],
                    dict(esa_income=esa, would_claim_uc=True),
                )
            ],
            dict(council_tax=0, tenure_type="RENT_FROM_COUNCIL", rent=30_000),
        )
# --- families living with a pensioner who rents, or owns
J = dict(jsa_income=2_300)
E4 = dict(esa_income=4_800)
I4 = dict(income_support=2_300, would_claim_IS=True)
Y = range(2015, 2026)
PAIRS = {
    "jsa-24w-22": ([p(24, 20), p(22)], J),
    "jsa-24-22w": ([p(24), p(22, 20)], J),
    "jsa-45w-42": ([p(45, 20), p(42)], J),
    "jsa-45w-22": ([p(45, 20), p(22)], J),
    "jsa-idle": ([p(45), p(42)], J),
    "jsa-45w24-42": ([p(45, 24), p(42)], J),
    "jsa-bothw": ([p(45, 20), p(42, 20)], J),
    "jsa-twins-1w": ([p(23, 20), p(23)], J),
    "jsa-69w-60": ([p(69, 20), p(60)], J),
    "jsa-reported-both": (
        [p(45, 20, jsa_income_reported=1_150), p(42, jsa_income_reported=1_150)],
        {},
    ),
    "esa-45w-42": ([p(45, 20), p(42)], E4),
    "esa-idle": ([p(45), p(42)], E4),
    "esa-24w-22": ([p(24, 20), p(22)], E4),
    "esa-69w-54": ([p(69, 20), p(54)], E4),
    "esa-69-54": ([p(69), p(54)], E4),
    "esa-both-report-45w": ([p(45, 20, **{R: 2_400}), p(42, **{R: 2_400})], {}),
    "esa-bothw": ([p(45, 20), p(42, 20)], E4),
    "esa-45w-42-large": ([p(45, 20), p(42)], dict(esa_income=9_000)),
    "is-45w-42": ([p(45, 20), p(42)], I4),
    "is-jsa-esa-none": ([p(45, 20), p(42)], {}),
}
for tag, (pair, family) in PAIRS.items():
    main_ones = tag in ("jsa-24w-22", "jsa-45w-42", "esa-45w-42", "esa-both-report-45w")
    lodger(f"nd-{tag}", [(pair, family)], Y if main_ones else (2019, 2025), "E")
    if main_ones:
        lodger(f"nd-{tag}-uk", [(pair, family)], (2025,), "WSN")
    lodger(f"ct-{tag}", [(pair, family)], (2025,), "EWS", owner=True)
for tag, pair in {"45w-42": [p(45, 20), p(42)], "24w-22": [p(24, 20), p(22)]}.items():
    lodger(f"nd-jsa-{tag}-child", [([*pair, KID], {**J, **CREDITS})], range(2015, 2025))
REG53 = [p(45, 20, jsa_remunerative_work_hours=0), p(42, jsa_remunerative_work_hours=0)]
lodger("nd-jsa-45w-42-reg53", [(REG53, J)], (2015, 2019, 2025))
lodger("nd-jsa-85w-60", [([p(85, 20), p(60)], J)], (2019, 2025))
lodger("nd-jsa-69-60", [([p(69), p(60)], J)], (2019, 2025))
lodger("nd-jsa-69-60w", [([p(69), p(60, 20)], J)], (2019, 2025))
HEAD = dict(is_benunit_head=True)
TAIL = dict(is_benunit_head=False)
lodger(
    "nd-jsa-69-60whead", [([p(69, **TAIL), p(60, 20, **HEAD)], J)], (2019, 2025)
)
lodger("nd-jsa-45-42whead", [([p(45, **TAIL), p(42, 20, **HEAD)], J)], (2019, 2025))
lodger("nd-esa-45-42whead", [([p(45, **TAIL), p(42, 20, **HEAD)], E4)], (2019, 2025))
for a, b in (("T", "F"), ("F", "T")):
    x, y = a == "T", b == "T"
    tenant(
        f"younghead-idle-{a}{b}",
        [p(45, sc=x, **TAIL), p(42, sc=y, **HEAD)],
        (2018, 2025),
        **ESA,
    )
    tenant(
        f"younghead-w-{a}{b}",
        [p(45, sc=x, **TAIL), p(42, 20, y, **HEAD)],
        (2018, 2025),
        GB4,
        **ESA,
    )
    tenant(
        f"younghead-mixed-{a}{b}",
        [p(69, sc=x, **TAIL), p(54, sc=y, **HEAD)],
        (2018, 2025),
        **ESA,
    )
tenant("younghead-mixed", [p(69, **TAIL), p(54, **HEAD)], (2018, 2025), GB4, **ESA)
tenant("elderhead-mixed", [p(69, **HEAD), p(54, **TAIL)], (2018, 2025), GB4, **ESA)
lodger("nd-two-couples", [([p(45, 20), p(42)], J), ([p(24, 20), p(22)], J)], (2019, 2025))
lodger("nd-couple-and-son", [([p(45, 20), p(42)], E4), ([p(22)], J)], (2019, 2025))
lodger("nd-single-22-jsa", [([p(22)], J)], (2019, 2025))
lodger("nd-single-45-esa", [([p(45)], E4)], (2019, 2025))
# a tenant couple under the cap with a second couple on ESA in the home
for tag, pair in {"mixed": [p(69), p(54)], "FT": [p(45, 20, False), p(42, sc=True)]}.items():
    for place in GB4:
        CASES[f"two-families-{tag}|2025|{place}"] = (
            2025,
            place,
            [
                (pair, dict(housing_benefit_pre_benefit_cap=19_000, **ESA)),
                (
                    [p(40, 20), p(38)]
                    if tag == "mixed"
                    else [p(40, 20, False), p(38, sc=True)],
                    dict(**ESA),
                ),
                ([p(22, **{R: 3_000})], {}),
            ],
            dict(council_tax=0),
        )

# income-based JSA beside 20 hours of work, the amounts worked out from the rates
KIDS = [p(8, is_parent=False), p(6, is_parent=False)]
for year, couple_rate, credit, child in (
    (2015, 114.85, 6_105, 34.40),
    (2019, 114.85, 6_105, 34.40),
    (2024, 142.25, 7_455, 42.55),
    (2025, 144.65, 0, 43.30),
):
    unit = dict(
        jsa_income=round((couple_rate - 55) * 52, 2),
        child_benefit=round(child * 52, 2),
        **(dict(child_tax_credit=credit) if credit else {}),
    )
    for tag, head in (
        ("blank", p(45, 20, profit=3_380)),
        ("reg53", p(45, 20, profit=3_380, jsa_remunerative_work_hours=0)),
    ):
        lodger(f"nd-jsa53-{tag}", [([head, p(42), *KIDS], unit)], (year,))
# a disabled worker, his partner's ESA, and Universal Credit in the same year
for tag, pair in {
    "FF": [p(45, 20, False, is_disabled_for_benefits=True), p(42, sc=False)],
    "FT": [p(45, 20, False, is_disabled_for_benefits=True), p(42, sc=True)],
    "TF-partner": [p(45, 20, True), p(42, sc=False, is_disabled_for_benefits=True)],
}.items():
    for year, esa in ((2025, 2_400), (2026, 1_200)):
        CASES[f"uc-disabled-{tag}|{year}|E"] = (
            year,
            "E",
            [
                (
                    [
                        dict(q, is_liable_for_household_rent=i == 0)
                        for i, q in enumerate(pair)
                    ],
                    dict(esa_income=esa, would_claim_uc=True),
                )
            ],
            dict(council_tax=0, tenure_type="RENT_FROM_COUNCIL", rent=9_000),
        )

for key, case in CASES.items():
    if key.startswith("credits-") and case[1] == "N":
        case[2][0][1][
            "meets_northern_ireland_benefit_cap_payment_continuing_claimant_condition"
        ] = True

PERSON = [
    "is_on_income_related_esa",
    "is_on_income_based_jsa",
    "has_own_esa_award",
    SC,
    "is_SP_age",
    "uc_limited_capability_for_WRA",
    "maintenance_loan",
    "bursary_fund_16_to_19",
]
FAMILY = ["housing_benefit_benefit_cap_reduction", "housing_benefit_non_dep_deductions"]
HOME = ["household_net_income", "household_market_income", "household_tax"]


def run(year, keys):
    people, benunits, households = {}, {}, {}
    for k, key in enumerate(keys):
        _, place, families, home = CASES[key]
        everyone = []
        for f, (members, unit) in enumerate(families):
            names = [f"h{k}f{f}p{i}" for i in range(len(members))]
            for name, inputs in zip(names, members):
                people[name] = {a: {year: b} for a, b in inputs.items()}
            defaults = dict(would_claim_uc=False, would_claim_pc=False)
            benunits[f"h{k}f{f}"] = {
                "members": names,
                **{a: {year: b} for a, b in {**defaults, **unit}.items()},
            }
            everyone += names
        households[f"h{k}"] = {
            "members": everyone,
            "region": {year: REGION[place]},
            **{a: {year: b} for a, b in home.items()},
        }
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    out = {key: {} for key in keys}
    for name in HOME:
        for key, value in zip(keys, sim.calculate(name, year)):
            out[key][name[10:]] = round(float(value), 2)
    for name in [*HOUSEHOLD_BENEFIT_VARIABLES, "council_tax_less_benefit"]:
        for key, value in zip(keys, sim.calculate(name, year, map_to="household")):
            if abs(value) > 0.004:
                out[key][name] = round(float(value), 2)
    owner = [int(name[1:].split("f")[0]) for name in people]
    unit_owner = [int(name[1:].split("f")[0]) for name in benunits]
    for names, owners in ((PERSON, owner), (FAMILY, unit_owner)):
        for name in names:
            values = np.asarray(sim.calculate(name, year))
            for k in range(len(keys)):
                mine = [round(float(v), 2) for v, o in zip(values, owners) if o == k]
                if any(mine):
                    out[keys[k]]["#" + name] = mine
    return out


def groups():
    """Households that enter the same inputs, so that a blank stays blank."""
    found = defaultdict(list)
    for key, (year, _, families, home) in CASES.items():
        people = {name for members, _ in families for q in members for name in q}
        units = {name for _, unit in families for name in unit}
        found[year, *map(tuple, map(sorted, (people, units, home)))].append(key)
    return [(signature[0], keys) for signature, keys in found.items()]


def work(group):
    return run(*group)


def test_measure():
    found = {}
    todo = groups()
    with get_context("fork").Pool(4) as pool:
        for rows in pool.imap(work, todo):
            found.update(rows)
    names = sorted({name for row in found.values() for name in row})
    rows = [[key, {names.index(n): v for n, v in row.items()}] for key, row in found.items()]
    text = base64.b64encode(
        gzip.compress(json.dumps([names, rows], separators=(",", ":")).encode(), 9)
    ).decode()
    lines = [text[i : i + 380] for i in range(0, len(text), 380)]
    print(f"@@LINES {len(lines)} households {len(found)} groups {len(todo)}")
    for i, line in enumerate(lines):
        print(f"@{i:03d}{line}")
    raise AssertionError("printed")
