"""Throwaway check of hospital premiums for made-up households."""

from itertools import product

import numpy as np

from policyengine_uk import Simulation

INPUT_A = "would_receive_aa_or_dla_care_but_for_hospital_stay"
INPUT_P = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
INPUT_C = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
PAID = {
    "none": {},
    "aa": {"aa_category": "HIGHER"},
    "pip": {"pip_dl_category": "STANDARD"},
    "adp": {"adp_daily_living": 3_900.0},
    "afip": {"armed_forces_independence_payment": 9_000.0},
}
AREAS = {
    "ENGLAND": ("SOUTH_EAST", "MAIDSTONE"),
    "WALES": ("WALES", "CARDIFF"),
    "SCOTLAND": ("SCOTLAND", "GLASGOW_CITY"),
    "NORTHERN_IRELAND": ("NORTHERN_IRELAND", "BELFAST"),
}


def listed(country, year, benefit):
    if benefit == "none":
        return False
    if benefit == "adp":
        return country == "SCOTLAND" or (country == "ENGLAND" and year >= 2023)
    return True


def build(cases, year):
    people, benunits, households = {}, {}, {}
    y = str(year)
    for i, (country, a, b, sa, sb, ca, cb, blind, res) in enumerate(cases):
        members = []
        for tag, age, paid, st, cs in (("a", 80, a, sa, ca), ("b", 78, b, sb, cb)):
            n = f"{tag}{i}"
            members.append(n)
            people[n] = {
                "age": {y: age},
                "state_pension": {y: 14_000.0},
                **{k: {y: v} for k, v in PAID[paid].items()},
                INPUT_A: {y: st},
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
            if kind == "ca":
                people[n]["receives_carers_allowance"] = {y: True}
            if kind == "csp":
                people[n]["receives_carer_support_payment"] = {y: True}
            if kind == "stopped":
                people[n][INPUT_P] = {y: True}
            benunits[f"v{i}"] = {"members": [n], "would_claim_uc": {y: False}}
        region, area = AREAS[country]
        households[f"h{i}"] = {
            "members": members,
            "country": {y: country},
            "region": {y: region},
            "local_authority": {y: area},
            "tenure_type": {y: "OWNED_OUTRIGHT"},
            "council_tax": {y: 2_000.0},
            "savings": {y: 0.0},
        }
    return {"people": people, "benunits": benunits, "households": households}


def expected(case, year, single, double):
    """None where the hospital rules do not reach the couple."""
    country, a, b, sa, sb, ca, cb, blind, res = case
    if country == "NORTHERN_IRELAND":
        return None
    la, lb = listed(country, year, a), listed(country, year, b)
    if not ((la or sa) and (lb or sb)):
        return None
    if not ((sa and not la) or (sb and not lb) or ca or cb):
        return None
    if res:
        paid, kind = res
        if not listed(country, year, paid):
            return 0.0
        carer = kind == "ca" or (
            kind == "csp"
            and (country == "SCOTLAND" or (country == "ENGLAND" and year >= 2025))
        )
        if carer:
            # A carer looks after someone still paid a benefit who has no
            # carer whose award stopped.
            free = [p != "none" and not c for p, c in ((a, ca), (b, cb))]
            if free[0]:
                ca = True
            elif free[1]:
                cb = True
    return 0.0 if (ca and cb) else single


def run(year, scottish_adp=True):
    residents = [
        None,
        ("none", ""),
        ("pip", ""),
        ("adp", ""),
        ("afip", ""),
        ("none", "stopped"),
        ("pip", "ca"),
        ("pip", "csp"),
    ]
    cases = [
        c
        for c in product(
            AREAS,
            PAID,
            PAID,
            (False, True),
            (False, True),
            (False, True),
            (False, True),
            (False, True),
            residents,
        )
        if (scottish_adp or c[0] != "SCOTLAND" or True) and (c[1] in ("aa", "none", "adp")) and (c[2] in ("aa", "none", "adp")) and (scottish_adp or "adp" not in (c[1], c[2], (c[8] or ("",))[0]))
    ]
    sim = Simulation(situation=build(cases, year))
    p = sim.tax_benefit_system.parameters(f"{year}-01-01").gov.dwp.disability_premia
    single, double = p.severe_single * 52, p.severe_couple * 52
    first = np.cumsum([0] + [2 if c[-1] else 1 for c in cases])[:-1]
    v = "council_tax_reduction_pensioner_severe_disability_premium"
    new = np.array(sim.calculate(v, year))[first]
    base = np.array(sim.calculate("pension_age_severe_disability_premium", year))[first]
    total = np.array(sim.calculate("council_tax_reduction_premiums", year))[first]
    shared = np.array(sim.calculate("pension_age_benefits_premiums", year))[first]
    pens = np.array(sim.calculate("council_tax_reduction_pensioner", year))[first]
    bad, ups, downs, reached, unlisted = [], 0, 0, 0, 0
    downs_without_carer = 0
    for c, n, m, t, s, q in zip(cases, new, base, total, shared, pens):
        e = expected(c, year, single, double)
        reached += e is not None
        want = m if e is None else e
        if abs(n - want) > 0.05 or abs(t - (s + n - m)) > 0.05 or not q:
            bad.append((c, float(n), float(m), float(want)))
        ups += n > m + 0.05
        downs += n < m - 0.05
        downs_without_carer += (n < m - 0.05) and not (c[5] or c[6])
        # Shared list says both qualify, the scheme's does not.
        if e is None and m > single + 1 and (c[3] or c[4] or c[5] or c[6]):
            unlisted += 1
    lost = {}
    for c, n, m in zip(cases, new, base):
        paid_and_stopped = (c[3] and c[1] != "none") or (c[4] and c[2] != "none")
        if n < m - 0.05 and not (c[5] or c[6]):
            k = (c[0], c[1], c[2], "blind" if c[7] else "", c[8], paid_and_stopped)
            lost[k] = (round(float(m)), round(float(n)))
    detail = "\n".join(f"{k} {v}" for k, v in lost.items() if not k[-1])
    detail += "\nalso paid the stopped benefit:\n" + "\n".join(
        f"{k} {v}" for k, v in list(lost.items())[:14] if k[-1]
    )
    return f"{year}: wrong {len(bad)} {bad[:2]}\n{detail}\n" + (
        f"{year}: cases {len(cases)} reached {reached} up {ups} down {downs} "
        f"down with no stopped carer {downs_without_carer} "
        f"double kept with an input {unlisted} wrong {len(bad)} "
        f"first {bad[:3]}"
    )




def mixed():
    y = "2026"
    out = []
    for age in (60, 65, 67, 70):
        for uc in (False, None):
            people = {
                "a": {"age": {y: 80}, "state_pension": {y: 14_000.0}, "aa_category": {y: "HIGHER"}},
                "b": {"age": {y: age}, INPUT_A: {y: True}},
            }
            unit = {"members": ["a", "b"]}
            if uc is False:
                unit["would_claim_uc"] = {y: False}
            home = {
                "members": ["a", "b"], "country": {y: "ENGLAND"}, "region": {y: "SOUTH_EAST"},
                "local_authority": {y: "MAIDSTONE"}, "tenure_type": {y: "OWNED_OUTRIGHT"},
                "council_tax": {y: 2_000.0}, "savings": {y: 0.0},
            }
            sim = Simulation(situation={"people": people, "benunits": {"u": unit}, "households": {"h": home}})
            row = [float(np.array(sim.calculate(v, 2026))[0]) for v in (
                "council_tax_reduction_pensioner", "is_couple", "is_uc_entitled",
                "council_tax_reduction_relevant_income_based_benefit",
                "has_non_dependant_for_severe_disability_premium",
                "council_tax_reduction_pensioner_severe_disability_premium", "pension_credit", "council_tax_reduction")]
            out.append(f"partner {age} would_claim_uc {uc} {row}")
    return out


def test_2022():
    raise AssertionError(run(2022))


def test_2024():
    raise AssertionError(run(2024))


def test_2026():
    raise AssertionError(run(2026, False))


def test_early():
    raise AssertionError(run(2014, False)[:900] + run(2013, False)[:900])


def test_mixed():
    raise AssertionError("\n".join(mixed()))
