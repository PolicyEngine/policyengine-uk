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


def run(year):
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
        if (c[1] in ("aa", "none", "adp")) and (c[2] in ("aa", "none", "adp"))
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
    return (
        f"{year}: cases {len(cases)} reached {reached} up {ups} down {downs} "
        f"down with no stopped carer {downs_without_carer} "
        f"double kept with an input {unlisted} wrong {len(bad)} "
        f"first {bad[:3]}"
    )


def one(year, people, units, home, reform=None):
    y = str(year)
    situation = {
        "people": {
            n: {k: {y: v} for k, v in d.items()} for n, d in people.items()
        },
        "benunits": {
            f"u{i}": {"members": u, "would_claim_uc": {y: False}}
            for i, u in enumerate(units)
        },
        "households": {
            "h": {
                "members": list(people),
                **{k: {y: v} for k, v in home.items()},
            }
        },
    }
    sim = Simulation(situation=situation, reform=reform)
    out = [
        round(float(np.array(sim.calculate(v, year))[0]), 2)
        for v in (
            "council_tax_reduction_pensioner_severe_disability_premium",
            "council_tax_reduction",
            "housing_benefit_severe_disability_premium",
        )
    ]
    return out


def test_probe():
    lines = [run(y) for y in (2016, 2022, 2024, 2026)]
    home = {
        "country": "ENGLAND",
        "region": "SOUTH_EAST",
        "local_authority": "MAIDSTONE",
        "tenure_type": "OWNED_OUTRIGHT",
        "council_tax": 2_000.0,
        "savings": 0.0,
    }
    wales = {**home, "country": "WALES", "region": "WALES", "local_authority": "CARDIFF"}
    aa = {"state_pension": 14_000.0, "aa_category": "HIGHER"}
    patient = {"age": 80, **aa, INPUT_C: True}
    partner = {"age": 78, **aa}
    carer = {"age": 40, "pip_dl_category": "STANDARD", "receives_carers_allowance": True}
    units = [["a", "b"], ["r"]]
    lines.append(f"P1 patient first {one(2026, dict(a=patient, b=partner, r=carer), units, home)}")
    lines.append(f"P1 partner first {one(2026, dict(a=partner, b=patient, r=carer), units, home)}")
    stopped = {"age": 78, "state_pension": 14_000.0, INPUT_A: True}
    adp = {"age": 40, "adp_daily_living": 3_988.40}
    pip = {"age": 40, "pip_dl_category": "STANDARD"}
    head = {"age": 80, **aa}
    lines.append(f"P2 Wales ADP {one(2026, dict(a=head, b=stopped, r=adp), units, wales)}")
    lines.append(f"P2 Wales PIP {one(2026, dict(a=head, b=stopped, r=pip), units, wales)}")
    lines.append(f"P2 England ADP {one(2026, dict(a=head, b=stopped, r=adp), units, home)}")
    lines.append(f"body couple {one(2026, dict(a=head, b=stopped), units[:1], home)}")
    reform = {"gov.dwp.disability_premia.severe_single": {"2026-01-01.2026-12-31": 100}}
    lines.append(f"reform 100 a week {one(2026, dict(a=head, b=stopped), units[:1], home, reform)}")
    for bad_value in (0.0, -5.0):
        zero = {**pip, "adp_daily_living": bad_value}
        lines.append(f"resident PIP, ADP {bad_value} {one(2026, dict(a=head, b=stopped, r=zero), units, wales)}")
    # Mixed ages: the other working-age partner is the patient.
    mixed = {"age": 60, INPUT_A: True}
    lines.append(f"mixed age {one(2026, dict(a=head, b=mixed), units[:1], home)}")
    # The partner at home cares for the patient, and that award stopped.
    lines.append(f"partner is the carer {one(2026, dict(a=patient, b={**partner, 'receives_carers_allowance': True}), units[:1], home)}")
    raise AssertionError("\n".join(lines))
