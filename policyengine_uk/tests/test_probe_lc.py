"""Throwaway look at #3126's households; not for merging."""

import numpy as np
import pytest
from policyengine_uk import Simulation, Scenario

W = 52
L = {"MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"}
AMT = {2025: (92.05, 144.65, 84.66), 2026: (95.55, 150.15, 87.88)}
PREM = {
    ("MERTON", 2025): 19.48,
    ("MERTON", 2026): 20.22,
    ("NEWHAM", 2025): 17.45,
    ("NEWHAM", 2026): 17.45,
}
RATES = {
    ("NEWHAM", 2025): (0.8, 0.25),
    ("NEWHAM", 2026): (0.7, 0.25),
}


def build(homes, year, scenario=None):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(homes):
        ids = []
        for j, p in enumerate(h["people"]):
            pid = f"p{i:04d}_{j}"
            ids.append(pid)
            s["people"][pid] = {k: {year: v} for k, v in p.items()}
        s["benunits"][f"b{i:04d}"] = {
            "members": ids,
            "would_claim_uc": {year: h.get("uc", False)},
            "would_claim_council_tax_reduction": {year: True},
            **{k: {year: v} for k, v in h.get("benunit", {}).items()},
        }
        s["households"][f"h{i:04d}"] = {
            "members": ids,
            "region": {year: "LONDON"},
            "local_authority": {year: h["la"]},
            "council_tax": {year: h.get("bill", 1500)},
            "savings": {year: 0},
        }
    kw = {"scenario": scenario} if scenario else {}
    return Simulation(situation=s, **kw)


def oracle(h, year, cap1=175, cap2=300):
    la = h["la"]
    adults = [p for p in h["people"] if p["age"] >= 25]
    kids = [p for p in h["people"] if p["age"] < 25]
    single, couple, child = AMT[year]
    n = len(adults)
    earn = sum(p.get("employment_income", 0) for p in adults)
    pens = sum(p.get("private_pension_income", 0) for p in adults)
    work = [p["weekly_hours"] >= 16 for p in adults]
    flag = [p.get("limited_capability_for_work_for_196_days", False) for p in adults]
    okay = any(work) and all(w or f for w, f in zip(work, flag))
    prot = h["benunit"]["council_tax_reduction_family_premium_protected"]
    good = [k for k in kids if int(k["age"]) <= 15]
    paid = [max(0, k["childcare_expenses"]) for k in good]
    cap = W * (cap2 if sum(c > 0 for c in paid) >= 2 else cap1)
    charges = min(sum(paid), cap) if okay else 0
    base = min(earn, W * (25 if n == 1 else 10))
    famprem = la == "NEWHAM" or (la == "MERTON" and prot)
    cond = (
        any(p["weekly_hours"] >= 30 for p in adults)
        or (n == 1 and work[0])
        or (n == 2 and any(work) and famprem)
    )
    need = W * (25 if n == 1 else 10) + W * 17.10 + charges
    dis = base
    if cond and earn > 0 and round(earn, 2) >= round(need, 2):
        dis = base + W * 17.10
    inc = earn - dis - min(charges, earn - dis) + pens
    aa = W * (
        (single if n == 1 else couple)
        + child * len(kids)
        + (PREM.get((la, year), 0) if prot else 0)
    )
    top, taper = RATES.get((la, year), (1.0, 0.2))
    return charges, dis, inc, max(0, 1500 * top - taper * max(0, inc - aa))


def draw(rng, year):
    la = rng.choice(sorted(L)).item()
    n = int(rng.integers(1, 3))
    people = []
    for _ in range(n):
        hours = float(rng.choice([0, 10, 15.9, 16, 20, 30]))
        pay = 0.0 if hours == 0 else float(rng.choice([1000, 1800, 1909.2, 2600, 7000, 12000]))
        p = {
            "age": float(rng.integers(30, 56)),
            "weekly_hours": hours,
            "employment_income": pay,
            "limited_capability_for_work_for_196_days": bool(rng.integers(0, 2)),
        }
        p["private_pension_income"] = float(rng.choice([0, 300, 12500 - pay]))
        people.append(p)
    for _ in range(int(rng.integers(1, 3))):
        age = float(rng.choice([0, 3, 9.25, 14, 15, 15.5, 15.9, 16, 16.5, 17]))
        k = {
            "age": age,
            "childcare_expenses": float(
                rng.choice([-200, 0, 500, 2600, 9100, 9101, 16000])
            ),
            "limited_capability_for_work_for_196_days": bool(rng.integers(0, 2)),
        }
        if age >= 16:
            k["current_education"] = "UPPER_SECONDARY"
        people.append(k)
    return {
        "la": la,
        "people": people,
        "benunit": {
            "council_tax_reduction_family_premium_protected": bool(rng.integers(0, 2))
        },
    }


@pytest.mark.parametrize("year", [2025, 2026])
def test_draws(year):
    rng = np.random.default_rng(3126 + year)
    homes = [draw(rng, year) for _ in range(1500)]
    sim = build(homes, year)
    want = np.array([oracle(h, year) for h in homes])
    names = [
        "council_tax_reduction_working_age_childcare_deduction",
        "council_tax_reduction_working_age_earnings_disregard",
        "council_tax_reduction_applicable_income",
        "council_tax_reduction",
    ]
    got = np.array([np.asarray(sim.calculate(v, year)) for v in names]).T
    bad = np.where(np.abs(got - want).max(axis=1) > 0.02)[0]
    msg = [f"{homes[i]} got {got[i]} want {want[i]}" for i in bad[:4]]
    print("counted", (want[:, 0] > 0).sum(), "awards moved", len(bad))
    assert (want[:, 0] > 0).sum() > 200
    assert len(bad) == 0, f"{len(bad)} differ: " + " || ".join(msg)


def couple(la, partner, charge=2600, pay=12000, hours=16, uc=False, prot=False):
    return {
        "la": la,
        "uc": uc,
        "people": [
            {"age": 40, "employment_income": pay, "weekly_hours": hours},
            {"age": 41, **partner},
            {"age": 12, "childcare_expenses": charge},
        ],
        "benunit": {"council_tax_reduction_family_premium_protected": prot},
    }


def show(homes, year=2026, extra=(), scenario=None):
    sim = build(homes, year, scenario)
    out = {}
    for v in [
        "council_tax_reduction_working_age_childcare_deduction",
        "council_tax_reduction_working_age_earnings_disregard",
        "council_tax_reduction_applicable_income",
        "council_tax_reduction_applicable_amount",
        "council_tax_reduction",
        *extra,
    ]:
        out[v] = [round(float(x), 2) for x in np.asarray(sim.calculate(v, year))]
    return out


CRED = {
    "private_pension_income": 6000,
    "receives_limited_capability_for_work_credits": True,
    "uc_limited_capability_for_work": True,
}
DAYS = {"limited_capability_for_work_for_196_days": True}


def test_report():
    """Always fails, so that the log shows the figures."""
    lines = []
    homes = []
    for la in sorted(L):
        homes += [couple(la, CRED), couple(la, {**CRED, **DAYS})]
    lines.append(("P2", show(homes)["council_tax_reduction"]))
    pen = {"private_pension_income": 6000}
    lines.append(
        (
            "P3 leave 16h, 0h",
            show([couple("MERTON", {**pen, "weekly_hours": 16}), couple("MERTON", pen)])[
                "council_tax_reduction"
            ],
        )
    )
    o = show([couple("MERTON", pen, uc=True), couple("MERTON", pen, uc=True, prot=True)])
    lines.append(("P3 UC", o["council_tax_reduction_applicable_amount"], o["council_tax_reduction"]))
    low = {"private_pension_income": 12500}
    o = show(
        [
            couple(la, {**low, **d}, charge=500, pay=1800, hours=30)
            for la in sorted(L)
            for d in ({}, DAYS)
        ]
    )
    lines.append(("196 days, pay 1,800, charge 500", o))
    old = {"age": 70}
    lines.append(
        (
            "partner 70",
            show([couple("MERTON", {**old, **d}) for d in ({}, DAYS)]),
        )
    )
    for y in (2022, 2023, 2024, 2025):
        o = show([couple(la, {**CRED, **DAYS}) for la in sorted(L)], y)
        lines.append((y, "K, M, N", o["council_tax_reduction_working_age_childcare_deduction"], o["council_tax_reduction"]))
    for value in (0, 40):
        change = {
            "gov.local_authorities.merton.council_tax_reduction.working_age.earnings_disregard.childcare_one_child": {
                "2026": value
            }
        }
        o = show([couple("MERTON", {**CRED, **DAYS})], 2026, (), Scenario(parameter_changes=change))
        lines.append(("cap", value, o["council_tax_reduction_working_age_childcare_deduction"], o["council_tax_reduction"]))
    raise AssertionError("\n" + "\n".join(map(str, lines)))


def shared(la, charge, pay=12500):
    y = 2025
    s = {
        "people": {
            "p": {"age": {y: 75}, "is_household_head": {y: True}},
            "s": {"age": {y: 40}, "in_HE": {y: True}, "employment_income": {y: pay}, "weekly_hours": {y: 16}},
            "c": {"age": {y: 6}, "childcare_expenses": {y: charge}},
            "u": {"age": {y: 25}},
        },
        "benunits": {
            "p": {"members": ["p"], "would_claim_uc": {y: False}, "would_claim_council_tax_reduction": {y: True}},
            "s": {"members": ["s", "c"], "liable_for_share_of_household_rent": {y: True}, "would_claim_uc": {y: False}, "would_claim_council_tax_reduction": {y: True}},
            "u": {"members": ["u"], "liable_for_share_of_household_rent": {y: True}, "would_claim_uc": {y: True}, "would_claim_council_tax_reduction": {y: True}},
        },
        "households": {
            "h": {"members": ["p", "s", "c", "u"], "region": {y: "LONDON"}, "local_authority": {y: la}, "tenure_type": {y: "RENT_PRIVATELY"}, "council_tax": {y: 1800}, "savings": {y: 0}}
        },
    }
    sim = Simulation(situation=s)
    return [round(float(x), 2) for x in np.asarray(sim.calculate("simulated_council_tax_reduction_benunit", y))]


def test_report_shared():
    raise AssertionError(
        "\n" + "\n".join(f"{la} {c} {shared(la, c)}" for la in sorted(L) for c in (0, 2600))
    )
