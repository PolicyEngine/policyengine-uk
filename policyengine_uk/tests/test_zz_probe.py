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


def test_probe():
    out = []

    def show(title, homes, year=2026, reform=None, together=True):
        got = []
        for h in homes:
            s = build([h], year, reform)
            got.append(
                (
                    round(float(get(s, "council_tax_reduction_working_age_adult_premiums", year)[0]), 2),
                    round(float(get(s, "council_tax_reduction_working_age_earnings_disregard", year)[0]), 2),
                    round(float(get(s, "council_tax_reduction", year)[0]), 2),
                )
            )
        s = build(homes, year, reform)
        same = np.allclose(get(s, "council_tax_reduction", year)[:: len(homes[0]["units"])], [g[2] for g in got], atol=0.01)
        out.append(f"{title}: {got} together={same}")

    old = {"age": 21, "is_hbai_adult": True, "is_household_head": True, "esa_contrib": 6_000, DLA: True}
    young = {"age": 17, "is_hbai_adult": True, "is_household_head": False, "employment_income": 12_000, "weekly_hours": 15}
    for pl in ("SCO", "WAL"):
        show(f"P1 {pl} none/worker/patient named", [
            dict(place=pl, units=[[{**young, NAMED: a}, {**old, NAMED: b}]]) for a, b in ((0, 0), (1, 0), (0, 1))
        ])
        show(f"P1 {pl} stay on the 17-year-old", [
            dict(place=pl, units=[[{**young, DLA: True}, {**old, DLA: False}]])
        ])
    worker = {"age": 60, "employment_income": 12_000, "weekly_hours": 15}
    pat = {"age": 58, "private_pension_income": 6_000, PIP: True}
    for esa in (True, False):
        for pl in ("WAL", "SCO"):
            show(f"P2 {pl} esa={esa} none/patient/worker/both", [
                dict(place=pl, units=[[{**worker, NAMED: a}, {**pat, "has_own_esa_award": esa, NAMED: b}]])
                for a, b in ((0, 0), (0, 1), (1, 0), (1, 1))
            ])
    lone = {"age": 60, "employment_income": 11_000, "weekly_hours": 10}
    for pl in ("WAL", "SCO"):
        show(f"P3 lone parent {pl} pip/none", [dict(place=pl, units=[[{**lone, PIP: x}, {"age": 8}]]) for x in (True, False)])
    one = {"age": 60, "private_pension_income": 9_000}
    for y in (2015, 2019, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2030):
        for pl in ("SCO", "WAL"):
            show(f"first {y} {pl} DLA,DLA1st,PIP,PIP1st,none", [
                dict(place=pl, units=[[{**one, DLA: d, PIP: p, FIRST: f}]])
                for d, p, f in ((1, 0, 0), (1, 0, 1), (0, 1, 0), (0, 1, 1), (0, 0, 1))
            ], y)
    for pl in ("CAM", "NIR", "MER"):
        show(f"elsewhere {pl} DLA/none", [dict(place=pl, units=[[{**one, DLA: d}]]) for d in (1, 0)])
    # exact limit, zero and a loss
    aa = (95.55 + 44.85) * 52
    show("limits SCO income 0, aa, aa+.01, aa+1, aa+10000", [
        dict(place="SCO", units=[[{"age": 60, "private_pension_income": x, PIP: True}]]) for x in (0, aa, aa + 0.01, aa + 1, aa + 10_000)
    ])
    show("loss, zero bill", [
        dict(place="WAL", units=[[{"age": 60, "self_employment_income": -5_000, PIP: True}]]),
        dict(place="WAL", bill=0, units=[[{**one, PIP: True}]]),
    ])
    show("age 65,66,67,68,16,18 SCO DLA", [dict(place="SCO", units=[[{**one, "age": a, DLA: True}]]) for a in (65, 66, 67, 68, 16, 18)])
    path = "gov.local_authorities.wales.council_tax_reduction.working_age.adult_premiums.disability_premium.single"
    for v in (0, 100):
        show(f"reform {v} WAL PIP, PIP1st", [dict(place="WAL", units=[[{**one, PIP: True, FIRST: f}]]) for f in (0, 1)], reform={path: {"2026-01-01.2026-12-31": v}})

    # Never lower than without the hospital inputs (main ignores them), and a
    # first award never gives more than a paid one.
    rng = np.random.default_rng(1224)
    for year in (2016, 2019, 2022, 2023, 2026):
        homes = []
        for _ in range(700):
            def adult():
                return {
                    "age": int(rng.integers(18, 72)),
                    "employment_income": float(rng.choice([0, 0, 5_000, 9_000, 15_000, 24_000])),
                    "weekly_hours": int(rng.choice([0, 10, 15, 16, 24, 30, 37])),
                    "private_pension_income": float(rng.choice([0, 0, 4_000, 11_000])),
                    "self_employment_income": float(rng.choice([0, 0, 0, -3_000, 6_000])),
                    DLA: bool(rng.random() < 0.3),
                    PIP: bool(rng.random() < 0.3),
                    FIRST: bool(rng.random() < 0.3),
                    "has_own_esa_award": bool(rng.random() < 0.2),
                    NAMED: bool(rng.random() < 0.2),
                    "is_disabled_for_benefits": bool(rng.random() < 0.15),
                    "uc_is_ineligible_partner": False,
                }
            first = adult()
            unit = [first]
            if rng.random() < 0.6:
                p = adult(); p["age"] = int(np.clip(first["age"] + rng.integers(-10, 11), 18, 72)); unit.append(p)
                p["uc_is_ineligible_partner"] = bool(rng.random() < 0.3)
            n = len(unit)
            for _k in range(int(rng.choice([0, 0, 1, 2]))):
                if min(m["age"] for m in unit[:n]) > 30:
                    unit.append({"age": int(rng.integers(0, 15)), DLA: bool(rng.random() < 0.1)})
            units = [unit]
            if rng.random() < 0.25:
                units.append([adult()])
            homes.append(dict(place=str(rng.choice(["SCO", "WAL"])), units=units, unit={"would_claim_uc": bool(rng.random() < 0.3)}, bill=int(rng.choice([900, 1_500, 2_500]))))
        a = build(homes, year)
        b = build(homes, year, drop=HOSPITAL)
        c = build(homes, year, drop={FIRST})
        x, m, paid = (get(s, "council_tax_reduction", year) for s in (a, b, c))
        out.append(f"drawn {year}: units={len(x)} gain={int((x > m + .01).sum())} fall={int((x < m - .01).sum())} first>paid={int((x > paid + .01).sum())} first<paid={int((x < paid - .01).sum())}")
        # order of partners and homes
        rev = [dict(h, units=[u[:2][::-1] + u[2:] if len(u) > 1 and u[1]["age"] > 17 else u for u in h["units"]]) for h in homes[::-1]]
        r = build(rev, year)
        ids_a = [i for i, h in enumerate(homes) for _ in h["units"]]
        tot = lambda v, hs: np.bincount([i for i, h in enumerate(hs) for _ in h["units"]], v, len(hs))
        d = np.abs(tot(x, homes) - tot(get(r, "council_tax_reduction", year), rev)[::-1])
        out.append(f"   order: differ={int((d > .01).sum())}" + str([homes[i] for i in np.where(d > .01)[0][:1]])[:330])
    print("\n".join(out))
    raise AssertionError("table above")
