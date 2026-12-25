import numpy as np
from policyengine_uk import Simulation

DLA = "would_receive_aa_or_dla_care_but_for_hospital_stay"
PIP = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CAR = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
FIRST = "disability_benefit_first_awarded_during_hospital_stay"
NAMED = "is_council_tax_reduction_applicant"
HOSPITAL = {DLA, PIP, CAR, FIRST}
PLACES = {
    "SCO": ("SCOTLAND", "SCOTLAND", "GLASGOW_CITY"),
    "WAL": ("WALES", "WALES", "CARDIFF"),
    "MER": ("ENGLAND", "LONDON", "MERTON"),
    "KIN": ("ENGLAND", "LONDON", "KINGSTON_UPON_THAMES"),
    "NEW": ("ENGLAND", "LONDON", "NEWHAM"),
    "WES": ("ENGLAND", "LONDON", "WESTMINSTER"),
    "CAM": ("ENGLAND", "LONDON", "CAMDEN"),
    "NIR": ("NORTHERN_IRELAND", "NORTHERN_IRELAND", "BELFAST"),
}


def build(homes, year, reform=None, drop=()):
    """A home: dict(place, units=[[person, ...], ...], bill, unit={}, home={})."""
    P, B, H = {}, {}, {}
    names = {}
    for home in homes:
        for unit in home["units"]:
            for person in unit:
                for k in person:
                    names[k] = True
    default = dict(is_hbai_adult=None, is_household_head=None)
    for i, home in enumerate(homes):
        everyone = []
        for u, unit in enumerate(home["units"]):
            members = []
            for k, person in enumerate(unit):
                n = f"p{i}_{u}_{k}"
                members.append(n)
                P[n] = {a: {year: b} for a, b in person.items() if a not in drop}
            B[f"b{i}_{u}"] = dict(
                members=members,
                **{
                    a: {year: b}
                    for a, b in {
                        "would_claim_uc": False,
                        "would_claim_council_tax_reduction": True,
                        **home.get("unit", {}),
                    }.items()
                },
            )
            everyone += members
        c, r, a = PLACES[home["place"]]
        H[f"h{i}"] = dict(
            members=everyone,
            country={year: c},
            region={year: r},
            local_authority={year: a},
            council_tax={year: home.get("bill", 2_000)},
            savings={year: 0},
            tenure_type={year: "OWNED_OUTRIGHT"},
        )
    kw = {} if reform is None else dict(reform=reform)
    return Simulation(situation=dict(people=P, benunits=B, households=H), **kw)


def get(s, v, y):
    return np.asarray(s.calculate(v, y))


CARED = "is_cared_for_by_carer_benefit_recipient"
CSTATED = "carer_benefit_for_caring_for_this_person"
CA, UCC, CSP = "CARERS_ALLOWANCE", "UNIVERSAL_CREDIT_CARER_ELEMENT", "CARER_SUPPORT_PAYMENT"
LISTED = {"SCO": {CA, UCC, CSP}, "WAL": {CA, UCC}, "MER": {CA, UCC}, "KIN": {CA, UCC}, "NEW": {CA}, "WES": {CA}}


def outcomes(people, place):
    """What the second partner's unstated carer can be, over every assignment
    that serves the most stated people, and then the most people."""
    targets = [i for i, p in enumerate(people) if p["cared"]]
    best, seen = (-1, -1), set()

    def go(k, used, score, mine):
        nonlocal best, seen
        if k == len(targets):
            if score > best:
                best, seen = score, set()
            if score == best:
                seen.add(mine)
            return
        t = targets[k]
        go(k + 1, used, score, mine)
        for c, q in enumerate(people):
            if q["gets"] is None or c == t or c in used:
                continue
            st = people[t]["stated"]
            if st is not None and st != q["gets"]:
                continue
            go(k + 1, used | {c}, (score[0] + (st is not None), score[1] + 1), q["gets"] if t == 1 else mine)

    go(0, frozenset(), (0, 0), None)
    return seen


def test_carers_in_the_home():
    out, wrong_total = [], 0
    rng = np.random.default_rng(3460)
    for year in (2024, 2026):
        homes, metas = [], []
        for _ in range(1500):
            place = str(rng.choice(list(LISTED)))
            n = int(rng.integers(1, 4))
            people = [dict(cared=False, stated=None, gets=None)]
            for k in range(n + 1):
                people.append(dict(
                    cared=True if k == 0 else bool(rng.random() < 0.5),
                    stated=[None, None, CA, UCC, CSP][rng.integers(0, 5)],
                    gets=[None, CA, UCC, CSP][rng.integers(0, 4)] if k else [None, None, CA, CSP][rng.integers(0, 4)],
                ))
            def person(p, age, head):
                d = {"age": age, "is_household_head": head, "pip_dl_category": "STANDARD", "uses_adp": False, CARED: p["cared"], CSTATED: p["stated"] or "NOT_STATED",
                     "receives_carers_allowance": p["gets"] == CA, "receives_carer_support_payment": p["gets"] == CSP, "has_uc_award_with_carer_element": p["gets"] == UCC, CAR: False}
                return d
            a = person(people[0], 60, True); a[CAR] = True
            b = person(people[1], 58, False)
            units = [[a, b]] + [[person(p, int(rng.integers(36, 50)), False)] for p in people[2:]]
            homes.append(dict(place=place, units=units)); metas.append(people)
        got = {}
        for order in ("as drawn", "reversed"):
            hs = homes if order == "as drawn" else [dict(h, units=[h["units"][0], *h["units"][:0:-1]]) for h in homes]
            s = build(hs, year)
            ix = np.cumsum([0] + [len(h["units"]) for h in hs[:-1]])
            got[order] = get(s, "council_tax_reduction_severe_disability_premium", year)[ix] > 0
        wrong, open_, ones = [], 0, 0
        for i, (h, people) in enumerate(zip(homes, metas)):
            lists = LISTED[h["place"]]
            st = people[1]["stated"]
            if st is not None:
                can = {st in lists}
            else:
                can = {g is None or g in lists for g in outcomes(people, h["place"])}
            want = True in can  # a listed one where the facts leave it open
            open_ += len(can) > 1
            ones += not want
            if got["as drawn"][i] == want:  # a premium is due only if the carer does not count
                wrong.append(i)
        wrong_total += len(wrong)
        out.append(f"carers {year}: homes={len(homes)} premium due={ones} open={open_} WRONG={len(wrong)} order={int((got['as drawn'] != got['reversed']).sum())}")
        for i in wrong[:3]:
            out.append(f"   {homes[i]['place']} got premium={got['as drawn'][i]} {[(p['cared'], p['stated'], p['gets']) for p in metas[i]]}")
    print("\n".join(out))
    raise AssertionError("table above")
