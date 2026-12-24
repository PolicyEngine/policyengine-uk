"""Throwaway check of hospital premiums for made-up households."""

from itertools import product

import numpy as np

from policyengine_uk import Simulation

INPUT_A = "would_receive_aa_or_dla_care_but_for_hospital_stay"
INPUT_P = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
INPUT_C = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
PAID = {
    "none": {},
    "pip": {"pip_dl_category": "STANDARD"},
    "adp": {"adp_daily_living": 3_900.0},
    "afip": {"armed_forces_independence_payment": 9_000.0},
}
SCHEMES = {
    "scotland": ("SCOTLAND", "SCOTLAND", "GLASGOW_CITY"),
    "wales": ("WALES", "WALES", "CARDIFF"),
    "merton": ("ENGLAND", "LONDON", "MERTON"),
    "kingston": ("ENGLAND", "LONDON", "KINGSTON_UPON_THAMES"),
    "newham": ("ENGLAND", "LONDON", "NEWHAM"),
    "westminster": ("ENGLAND", "LONDON", "WESTMINSTER"),
    "barnet": ("ENGLAND", "LONDON", "BARNET"),
    "belfast": ("NORTHERN_IRELAND", "NORTHERN_IRELAND", "BELFAST"),
}
COVERED = {"scotland", "wales", "merton", "kingston", "newham", "westminster"}


def home(scheme, y, members, **extra):
    country, region, area = SCHEMES[scheme]
    return {
        "members": members,
        "country": {y: country},
        "region": {y: region},
        "local_authority": {y: area},
        "tenure_type": {y: "OWNED_OUTRIGHT"},
        "council_tax": {y: 2_000.0},
        "savings": {y: 0.0},
        **{k: {y: v} for k, v in extra.items()},
    }


def listed(scheme, benefit, resident=False):
    if benefit == "none":
        return False
    if benefit == "adp":
        return scheme == "scotland"
    if benefit == "afip" and resident:
        return scheme in ("scotland", "wales", "newham")
    return True


def expected(case, single):
    scheme, a, b, sa, sb, ca, cb, blind, res = case
    if scheme not in COVERED:
        return None
    la, lb = listed(scheme, a), listed(scheme, b)
    if not ((la or sa) and (lb or sb)):
        return None
    if not ((sa and not la) or (sb and not lb) or ca or cb):
        return None
    if res:
        paid, kind = res
        if not listed(scheme, paid, True):
            return 0.0
        carer = (
            kind == "ca"
            or (kind == "csp" and scheme == "scotland")
            or (kind == "uc" and scheme not in ("newham", "westminster"))
        )
        if carer:
            free = [p != "none" and not c for p, c in ((a, ca), (b, cb))]
            if free[0]:
                ca = True
            elif free[1]:
                cb = True
    return 0.0 if (ca and cb) else single


def matrix(year, scottish_adp=True):
    y = str(year)
    residents = [
        None,
        ("none", ""),
        ("pip", ""),
        ("adp", ""),
        ("afip", ""),
        ("none", "stopped"),
        ("pip", "ca"),
        ("pip", "csp"),
        ("pip", "uc"),
    ]
    flags = (False, True)
    cases = list(
        product(
            SCHEMES,
            ("none", "pip", "adp"),
            ("none", "pip", "afip"),
            flags,
            flags,
            flags,
            flags,
            flags,
            residents,
        )
    )
    cases = [
        c
        for c in cases
        if scottish_adp or "adp" not in (c[1], c[2], (c[8] or ("",))[0])
    ]
    people, benunits, households = {}, {}, {}
    for i, (scheme, a, b, sa, sb, ca, cb, blind, res) in enumerate(cases):
        members = []
        for tag, age, paid, st, cs in (("a", 60, a, sa, ca), ("b", 58, b, sb, cb)):
            n = f"{tag}{i}"
            members.append(n)
            people[n] = {
                "age": {y: age},
                **{k: {y: v} for k, v in PAID[paid].items()},
                INPUT_P: {y: st},
                INPUT_C: {y: cs},
                "is_blind": {y: blind and tag == "b"},
            }
        benunits[f"u{i}"] = {"members": members[:], "would_claim_uc": {y: False}}
        if res:
            paid, kind = res
            n = f"r{i}"
            members.append(n)
            people[n] = {
                "age": {y: 40},
                **{k: {y: v} for k, v in PAID[paid].items()},
            }
            extra = {
                "ca": "receives_carers_allowance",
                "csp": "receives_carer_support_payment",
                "uc": "has_uc_award_with_carer_element",
                "stopped": INPUT_P,
            }.get(kind)
            if extra:
                people[n][extra] = {y: True}
            benunits[f"v{i}"] = {"members": [n], "would_claim_uc": {y: False}}
        households[f"h{i}"] = home(scheme, y, members)
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    first = np.cumsum([0] + [2 if c[-1] else 1 for c in cases])[:-1]

    def get(name):
        return np.array(sim.calculate(name, year)).astype(float)[first]

    p = sim.tax_benefit_system.parameters(f"{year}-01-01").gov.dwp.disability_premia
    new = get("council_tax_reduction_severe_disability_premium")
    old = get("severe_disability_premium_before_non_dependant_test") * (
        1
        - get("has_non_dependant_for_council_tax_reduction_severe_disability_premium")
    )
    total = get("council_tax_reduction_premiums")
    rest = (
        get("working_age_benefits_premiums")
        + new
        - get("severe_disability_premium")
        + get("council_tax_reduction_enhanced_disability_premium")
        - get("enhanced_disability_premium")
        + get("council_tax_reduction_carer_premium")
        - get("carer_premium")
    )
    shared = get("disability_premium")
    bad, bad_disability, reached, lost_no_carer = [], [], 0, 0
    for i, c in enumerate(cases):
        e = expected(c, p.severe_single * 52)
        reached += e is not None
        want = old[i] if e is None else e
        if abs(new[i] - want) > 0.05:
            bad.append((c, new[i], old[i], want))
        due = c[0] in COVERED and (c[3] or c[4]) and shared[i] == 0
        want = p.disability_couple * 52 if due else 0
        if abs(total[i] - rest[i] - want) > 0.05:
            bad_disability.append((c, total[i] - rest[i], want))
        lost_no_carer += new[i] < old[i] - 0.05 and not (c[5] or c[6])
    lost = {}
    for i, c in enumerate(cases):
        both = (c[3] and c[1] != "none") or (c[4] and c[2] != "none")
        if new[i] < old[i] - 0.05 and not (c[5] or c[6]) and not both:
            k = (c[0], c[1], c[2], c[3], c[4], "blind" if c[7] else "", c[8])
            lost[k] = (round(old[i]), round(new[i]))
    detail = "\n".join(f"{k} {v}" for k, v in lost.items())
    return f"{year}: wrong {len(bad)}\n{detail}\n" + (
        f"{year}: cases {len(cases)} reached {reached} wrong {len(bad)} "
        f"{bad[:2]} disability wrong {len(bad_disability)} {bad_disability[:2]} "
        f"severe lost with no stopped carer {lost_no_carer}"
    )




def test_2026():
    raise AssertionError(matrix(2026, False))


def test_2024():
    raise AssertionError(matrix(2024))


def test_2019():
    raise AssertionError(matrix(2019, False))
