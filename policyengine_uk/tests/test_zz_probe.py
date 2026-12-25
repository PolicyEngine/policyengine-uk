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

STATED = "disability_benefit_stopped_by_hospital_stay"
CSTATED = "carer_benefit_for_caring_for_this_person"
CARED = "is_cared_for_by_carer_benefit_recipient"
SCOTTISH = ["ADULT_DISABILITY_PAYMENT", "PENSION_AGE_DISABILITY_PAYMENT", "SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE"]
ALL = HOSPITAL | {STATED, CSTATED}
PAID = {"PIP": {"pip_dl_category": "STANDARD"}, "ADP": {"adp_daily_living": 3_988.4}, "AFIP": {"armed_forces_independence_payment": 9_000}, "BLIND": {"is_blind": True}, None: {}}


def severe_due(home):
    """Paras 13 (Scotland) and 11 (the others). None: the hospital rules don't reach."""
    pl, couple, residents = home["place"], home["meta"], home["residents"]
    lists = lambda b, res=False: b == "PIP" or (b == "ADP" and pl == "SCO") or (b == "AFIP" and (not res or pl in ("SCO", "WAL", "NEW")))
    reach, qualify, carers = False, 0, 0
    for m in couple:
        paid = lists(m["paid"])
        stopped = m["stop"] == DLA or (m["stop"] == PIP and (pl == "SCO" or m["stated"] not in SCOTTISH))
        c, b = m["carer"], m["cstated"]
        ok = b in ("NOT_STATED", "CARERS_ALLOWANCE") or (b == "CARER_SUPPORT_PAYMENT" and pl == "SCO") or (
            b == "UNIVERSAL_CREDIT_CARER_ELEMENT" and (pl in ("SCO", "WAL") or (pl in ("MER", "KIN") and c == "paid")))
        qualify += paid or stopped
        carers += c is not None and ok
        reach |= (stopped and not paid) or (c == "stopped" and ok)
    if not (reach and qualify == 2):
        return None
    for age, b, _ in residents:
        if age >= 18 and b != "BLIND" and not lists(b, True):
            return 0
    return 0 if carers == 2 else 1


def test_probe():
    out = []

    def row(title, homes, year=2026, reform=None):
        got = []
        for h in homes:
            s = build([h], year, reform)
            dev = h["place"] in ("SCO", "WAL")
            got.append((
                round(float(get(s, "council_tax_reduction_severe_disability_premium", year)[0]), 2),
                round(float(get(s, "council_tax_reduction_working_age_adult_premiums" if dev else "council_tax_reduction_premiums", year)[0]), 2),
                round(float(get(s, "council_tax_reduction_working_age_earnings_disregard", year)[0]), 2),
                round(float(get(s, "council_tax_reduction", year)[0]), 2)))
        out.append(f"{title}: {got}")

    a = {"age": 60, "private_pension_income": 11_000, "pip_dl_category": "STANDARD", "is_disabled_for_benefits": True, CAR: True}
    b = {"age": 58, "private_pension_income": 6_000, "pip_dl_category": "STANDARD"}
    c = {"age": 40, "pip_dl_category": "STANDARD", "receives_carers_allowance": False, "has_uc_award_with_carer_element": True}
    for pl in ("WES", "NEW", "MER"):
        row(f"P1 {pl} explicit, inferred", [
            dict(place=pl, units=[[{**a, CARED: False}, {**b, CARED: True}], [{**c, CARED: False}]]),
            dict(place=pl, units=[[a, b], [c]])])
    o = {"age": 60, "private_pension_income": 11_000}
    y = {"age": 58, "private_pension_income": 6_000, PIP: True}
    for pl in ("MER", "KIN", "NEW", "WES"):
        for esa in (True, False):
            row(f"P2 {pl} esa={esa} none/older/patient", [dict(place=pl, units=[[{**o, NAMED: i}, {**y, "has_own_esa_award": esa, NAMED: j}]]) for i, j in ((0, 0), (1, 0), (0, 1))])
    w = {"age": 60, "employment_income": 11_000, DLA: True}
    row("P3 hours 16, 16 disabled, 30", [dict(place="MER", units=[[{**w, "weekly_hours": h, "is_disabled_for_benefits": d}]]) for h, d in ((16, False), (16, True), (30, False))])
    af = {"age": 40, "armed_forces_independence_payment": 9_000}
    for pl in ("MER", "KIN", "WES", "NEW"):
        row(f"P3 loss {pl} with, without", [dict(place=pl, units=[[{**a, CAR: x}, b], [af]]) for x in (True, False)])
    adp = {"age": 60, "private_pension_income": 11_000, "adp_daily_living": 3_988.4}
    row("BODY Scotland before, after", [dict(place="SCO", units=[[adp, {**y, PIP: x}]]) for x in (False, True)])
    row("BODY Merton single before, after", [dict(place="MER", units=[[{"age": 60, "private_pension_income": 9_000, DLA: x}]]) for x in (False, True)])
    row("BODY blind partner in hospital, two carers: before, after, no carers after", [
        dict(place="SCO", units=[[{**adp, CARED: False, CAR: False}, {"age": 58, "is_blind": True, CARED: False}]]),
        dict(place="SCO", units=[[{**adp, CARED: False, CAR: True}, {"age": 58, "is_blind": True, PIP: True, CARED: True}]]),
        dict(place="SCO", units=[[{**adp, CARED: False}, {"age": 58, "is_blind": True, PIP: True, CARED: False}]])])
    one = {"age": 60, "private_pension_income": 9_000}
    for yr in (2015, 2019, 2022, 2023, 2026, 2030):
        for pl in ("SCO", "WAL", "MER", "NEW"):
            row(f"{yr} {pl} PIP, ADP, ADP first, unstated first, PIP first", [
                dict(place=pl, units=[[{**one, PIP: True, STATED: st, FIRST: f}]]) for st, f in
                (("PERSONAL_INDEPENDENCE_PAYMENT", 0), ("ADULT_DISABILITY_PAYMENT", 0), ("ADULT_DISABILITY_PAYMENT", 1), ("NOT_STATED", 1), ("PERSONAL_INDEPENDENCE_PAYMENT", 1))], yr)
    row("Camden, NI couple", [dict(place=pl, units=[[o, y]]) for pl in ("CAM", "NIR")])
    row("reform severe single 0/100 in Merton", [dict(place="MER", units=[[{**a, CAR: False}, y]])], reform={"gov.dwp.disability_premia.severe_single": {"2026-01-01.2026-12-31": 100}})

    rng = np.random.default_rng(3264)
    for year in (2016, 2022, 2023, 2024, 2025, 2026):
        homes = []
        for _ in range(900):
            couple, meta = [], []
            age = int(rng.integers(25, 60))
            for k in range(2):
                m = dict(
                    paid=rng.choice(["PIP", "PIP", "ADP", "AFIP", None]) if rng.random() < 0.7 else None,
                    stop=rng.choice([None, DLA, PIP, PIP]),
                    stated=str(rng.choice(["NOT_STATED", "PERSONAL_INDEPENDENCE_PAYMENT", *SCOTTISH])),
                    carer=rng.choice([None, None, "paid", "stopped"]),
                    cstated=str(rng.choice(["NOT_STATED", "CARERS_ALLOWANCE", "UNIVERSAL_CREDIT_CARER_ELEMENT", "CARER_SUPPORT_PAYMENT"])),
                )
                meta.append(m)
                p = {"age": age + int(rng.integers(-4, 5)), "is_household_head": k == 0, "private_pension_income": float(rng.choice([0, 7_000, 12_000])), **PAID[m["paid"]],
                     STATED: m["stated"], CSTATED: m["cstated"], CARED: m["carer"] == "paid", CAR: m["carer"] == "stopped", FIRST: bool(rng.random() < 0.3),
                     "has_own_esa_award": bool(rng.random() < 0.2)}
                if m["stop"] is not None:
                    p[m["stop"]] = True
                couple.append(p)
            residents, units = [], [couple]
            for _r in range(int(rng.choice([0, 0, 1, 2]))):
                r = (int(rng.integers(18, 60)), rng.choice(["PIP", "ADP", "AFIP", "BLIND", None]), bool(rng.random() < 0.3))
                residents.append(r)
                units.append([{"age": r[0], "is_household_head": False, **PAID[r[1]], PIP: r[2], CARED: False}])
            place = str(rng.choice(list(PLACES)[:6]))
            # ADP starts in 2022; by 2026 Scotland pays it in place of PIP.
            swap = {"ADP": "AFIP"} if year < 2022 else ({"PIP": "ADP"} if place == "SCO" and year >= 2025 else {})
            keys = {k for v in PAID.values() for k in v}
            def moved(p, paid):
                new = swap.get(paid, paid)
                kept = {k: v for k, v in p.items() if k not in keys}
                return {**kept, **PAID[new]}, new
            for k in range(2):
                couple[k], meta[k]["paid"] = moved(couple[k], meta[k]["paid"])
            for k, r in enumerate(residents):
                units[k + 1][0], new = moved(units[k + 1][0], r[1])
                residents[k] = (r[0], new, r[2])
            homes.append(dict(place=place, units=units, meta=meta, residents=residents))
        s, m = build(homes, year), build(homes, year, drop=ALL)
        ix = np.cumsum([0] + [len(h["units"]) for h in homes[:-1]])
        sev, was = (get(q, "council_tax_reduction_severe_disability_premium", year)[ix] for q in (s, m))
        ctr, ctr0 = (get(q, "council_tax_reduction", year) for q in (s, m))
        single = float(s.tax_benefit_system.parameters(f"{year}-04-30").gov.dwp.disability_premia.severe_single) * 52
        due = [severe_due(h) for h in homes]
        want = np.array([w0 if d is None else d * single for d, w0 in zip(due, was)])
        bad = np.where(np.abs(sev - want) > 0.02)[0]
        reached = np.array([d is not None for d in due])
        fall = np.where(ctr[: len(ctr)] < ctr0 - 0.01)[0]
        odd = [i for i in fall if not sev[i] < was[i] - 0.01]
        out.append(f"drawn {year}: couple={int(get(s, 'is_couple', year)[ix].sum())} reached={int(reached.sum())} one={sum(d == 1 for d in due)} none={sum(d == 0 for d in due)} WRONG={len(bad)} falls={len(fall)} without a lower severe premium={len(odd)}")
        for i in bad[:2]:
            out.append(f"   {sev[i]} want {want[i]} was {was[i]}")
            out.append("   " + str((homes[i]["place"], homes[i]["meta"], homes[i]["residents"])).replace("would_receive_", "")[:390])
        for i in odd[:2]:
            out.append(f"   odd fall unit {i} {ctr0[i]}->{ctr[i]}")
    print("\n".join(out))
    raise AssertionError("table above")
