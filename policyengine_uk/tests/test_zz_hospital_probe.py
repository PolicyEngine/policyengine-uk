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


def matrix(year):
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
    return (
        f"{year}: cases {len(cases)} reached {reached} wrong {len(bad)} "
        f"{bad[:2]} disability wrong {len(bad_disability)} {bad_disability[:2]} "
        f"severe lost with no stopped carer {lost_no_carer}"
    )


def awards(year):
    """The whole reduction with and without the hospital inputs."""
    y = str(year)
    flags = (False, True)
    cases = list(
        product(
            sorted(COVERED),
            (False, True),  # couple
            (0, 1),  # who is the patient
            (0.0, 9.0, 27.5, 36.0, 37.2, 60.0, 110.0, 230.0),
            (0.0, 9.0),
            (15, 16, 30),
            flags,  # partner gets a carer benefit
            flags,  # disabled on other grounds
            (4_000.0, 14_000.0),
        )
    )
    cases = [c for c in cases if c[1] or (c[2] == 0 and c[4] == 0 and not c[6])]

    def make(with_input):
        people, benunits, households = {}, {}, {}
        for i, (s, couple, who, ea, eb, h, carer, dis, pension) in enumerate(cases):
            people[f"a{i}"] = {
                "age": {y: 60},
                "employment_income": {y: ea * 52},
                "weekly_hours": {y: h},
                "private_pension_income": {y: pension},
                "is_disabled_for_benefits": {y: dis},
                INPUT_P: {y: with_input and who == 0},
            }
            members = [f"a{i}"]
            if couple:
                members.append(f"b{i}")
                people[f"b{i}"] = {
                    "age": {y: 58},
                    "employment_income": {y: eb * 52},
                    "weekly_hours": {y: 5 if eb else 0},
                    "private_pension_income": {y: 3_000.0},
                    "receives_carers_allowance": {y: carer},
                    INPUT_P: {y: with_input and who == 1},
                }
            benunits[f"u{i}"] = {
                "members": members,
                "would_claim_uc": {y: False},
                "would_claim_council_tax_reduction": {y: True},
            }
            households[f"h{i}"] = home(s, y, members)
        sim = Simulation(
            situation={
                "people": people,
                "benunits": benunits,
                "households": households,
            }
        )
        return [
            np.array(sim.calculate(v, year)).astype(float)
            for v in (
                "council_tax_reduction",
                "council_tax_reduction_working_age_earnings_disregard",
            )
        ]

    (on, don), (off, doff) = make(True), make(False)
    lose = [
        (c, round(a, 2), round(b, 2))
        for c, a, b in zip(cases, on, off)
        if a < b - 0.05
    ]
    fall = (don - doff) / 52
    couples = np.array([c[1] for c in cases])
    plain = couples & ~np.array([c[6] for c in cases])
    return (
        f"awards {year}: cases {len(cases)} gain {(on > off + 0.05).sum()} "
        f"lose {len(lose)} {lose[:3]} largest weekly disregard fall: "
        f"single {fall[~couples].min():.2f} couple no carer {fall[plain].min():.2f} "
        f"couple {fall[couples].min():.2f}"
    )


def one(year, people, unit, place, reform=None, names=None):
    y = str(year)
    situation = {
        "people": {
            n: {k: {y: v} for k, v in d.items()} for n, d in people.items()
        },
        "benunits": {
            "u": {"members": list(people), **{k: {y: v} for k, v in unit.items()}}
        },
        "households": {"h": home(place[0], y, list(people), **place[1])},
    }
    sim = Simulation(situation=situation, reform=reform)
    names = names or (
        "council_tax_reduction_premiums",
        "council_tax_reduction_severe_disability_premium",
        "council_tax_reduction_working_age_earnings_disregard",
        "council_tax_reduction",
    )
    return [round(float(np.array(sim.calculate(v, year))[0]), 2) for v in names]


def cases_from_the_reports():
    legacy = {"would_claim_uc": False, "would_claim_council_tax_reduction": True}
    uc = {"would_claim_uc": True, "would_claim_council_tax_reduction": True}
    lines = []

    def add(label, *args, **kwargs):
        lines.append(f"{label} {one(*args, **kwargs)}")

    single = {"age": 60, "private_pension_income": 9_000.0, INPUT_P: True}
    add("3257 P1 single", 2026, {"a": single}, legacy, ("scotland", {}))
    worker = {
        "age": 60,
        "employment_income": 11_500.0,
        "weekly_hours": 15,
        "is_council_tax_reduction_applicant": True,
    }
    patient = {"age": 58, "uc_is_ineligible_partner": True, INPUT_A: True}
    rent = {"tenure_type": "RENT_FROM_COUNCIL", "rent": 7_200.0}
    for year in (2021, 2022, 2023, 2026):
        add(
            f"3257 P1 UC {year}",
            year,
            {"a": worker, "b": patient},
            uc,
            ("scotland", rent),
        )
    old = {**patient, "age": 70}
    for year in (2022, 2026):
        add(
            f"UC, patient aged 70, {year}",
            year,
            {"a": worker, "b": old},
            uc,
            ("scotland", rent),
        )
    add(
        "UC, both in hospital",
        2026,
        {"a": {**worker, INPUT_A: True}, "b": patient},
        uc,
        ("scotland", rent),
    )
    add("UC Wales", 2026, {"a": worker, "b": patient}, uc, ("wales", rent))
    add("UC Merton", 2026, {"a": worker, "b": patient}, uc, ("merton", rent))
    carer = [
        {
            "age": 60,
            "self_employment_income": 1_430.0,
            "weekly_hours": 30,
            INPUT_P: True,
        },
        {
            "age": 58,
            "self_employment_income": 468.0,
            "weekly_hours": 5,
            "private_pension_income": 17_000.0,
            "receives_carers_allowance": True,
        },
    ]
    add("3257 P2 carer couple", 2026, dict(zip("ab", carer)), legacy, ("wales", {}))
    sixteen = {"age": 60, "employment_income": 11_000.0, "weekly_hours": 16}
    for s in ("wales", "scotland", "merton", "kingston", "newham"):
        for dis in (False, True):
            add(
                f"16 hours {s} other disability {dis}",
                2026,
                {
                    "a": {
                        **sixteen,
                        INPUT_P: True,
                        "is_disabled_for_benefits": dis,
                    }
                },
                legacy,
                (s, {}),
            )
    dla = [
        {
            "age": 60,
            "private_pension_income": 11_000.0,
            "pip_dl_category": "STANDARD",
        },
        {"age": 58, "private_pension_income": 6_000.0, INPUT_A: True},
    ]
    for year in (2015, 2020, 2021, 2022):
        add(
            f"3264 P1 DLA {year}", year, dict(zip("ab", dla)), legacy, ("scotland", {})
        )
    pair = {
        "a": {"age": 60, "employment_income": 12_000.0, "weekly_hours": 15},
        "b": {"age": 58, "private_pension_income": 6_000.0, INPUT_P: True},
    }
    for named in (None, "a", "b"):
        who = {
            k: {**d, "is_council_tax_reduction_applicant": k == named}
            for k, d in pair.items()
        }
        add(f"3264 P2 PIP, applicant {named}", 2026, who, legacy, ("merton", {}))
    add(
        "3264 P2 LCW",
        2026,
        {
            "a": {
                "age": 60,
                "private_pension_income": 9_000.0,
                INPUT_A: True,
                "is_disabled_for_benefits": True,
                "has_own_esa_award": True,
            }
        },
        legacy,
        ("merton", {}),
    )
    add(
        "3264 P3 lower care",
        2026,
        {
            "a": {
                "age": 60,
                "private_pension_income": 9_000.0,
                "dla_sc_category": "LOWER",
                "dla_sc": 0.0,
            }
        },
        legacy,
        ("merton", {}),
    )
    couple = {
        "a": dla[0],
        "b": {"age": 58, "private_pension_income": 6_000.0, INPUT_P: True},
    }
    add("3264 body couple", 2026, couple, legacy, ("scotland", {}))
    add("3264 couple Merton", 2026, couple, legacy, ("merton", {}))
    reform = {
        "gov.dwp.disability_premia.severe_single": {"2026-01-01.2026-12-31": 100},
        "gov.dwp.disability_premia.disability_couple": {"2026-01-01.2026-12-31": 80},
    }
    add("reform", 2026, couple, legacy, ("scotland", {}), reform=reform)
    return lines


def test_matrix_2026():
    raise AssertionError(matrix(2026))


def test_matrix_2019():
    raise AssertionError(matrix(2019))


def test_awards():
    raise AssertionError(awards(2026) + "\n" + awards(2018))


def test_reports():
    raise AssertionError("\n".join(cases_from_the_reports()))
