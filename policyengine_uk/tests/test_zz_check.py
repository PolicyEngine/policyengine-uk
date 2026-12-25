"""Throwaway: Winter Heating Payment against a rule written from the description."""

from collections import Counter

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

FROZEN = {"gov.contrib.policyengine.disable_simulated_benefits": True}
W = "winter_heating_payment"
A = "claimant_or_partner_esa_income"
AMOUNT = {2022: 50, 2023: 55.05, 2024: 58.75, 2025: 59.75, 2026: 62}
HB = "is_housing_benefit_benefit_cap_exempt_specified_benefit"
UC = "is_uc_benefit_cap_exempt_specified_benefit"
ON = "is_on_income_related_esa"


def data(families, years, common=None):
    """families: [(region, [person, ...])]; a value may be a list, one a year."""
    frames = []
    for i, year in enumerate(years):
        people = []
        for n, (_, members) in enumerate(families, start=1):
            for j, m in enumerate(members):
                row = {k: (v[i] if isinstance(v, list) else v) for k, v in m.items()}
                people.append(
                    {
                        "person_id": 10 * n + j,
                        "person_benunit_id": n,
                        "person_household_id": n,
                        "current_education": "NOT_IN_EDUCATION",
                        **row,
                    }
                )
        ids = range(1, len(families) + 1)
        frames.append(
            UKSingleYearDataset(
                person=pd.DataFrame(people),
                benunit=pd.DataFrame({"benunit_id": ids, **(common or {})}),
                household=pd.DataFrame(
                    {
                        "household_id": ids,
                        "region": [f[0] for f in families],
                        "cold_weather_payment_periods": 1.0,
                    }
                ),
                fiscal_year=year,
            )
        )
    return UKMultiYearDataset(datasets=frames)


def val(sim, name, year):
    return np.asarray(sim.calculate(name, year)).astype(float).round(2).tolist()


def person(age, report, comp=False, hours=0.0, **more):
    pay = [468.0 * h for h in hours] if isinstance(hours, list) else 468.0 * hours
    return {
        "age": age,
        "is_claimant_or_partner": True,
        "esa_income_reported": report,
        "esa_includes_support_component": comp,
        "weekly_hours": hours,
        "employment_income": pay,
        "esa_income_appointee_saving": False,
        **more,
    }


def check(got, want):
    assert got == want, f"GOT {got}"


def test_report_household_2015():
    fam = [
        (
            "SCOTLAND",
            [person(42, [4000.0, 0.0], True), person(45, [0.0, 0.0])],
        )
    ]
    sim = Simulation(
        dataset=data(fam, (2015, 2016), {"would_claim_uc": False}), reform=FROZEN
    )
    got = {
        y: (val(sim, "esa_income", y), val(sim, W, y)) for y in (2015, 2024, 2025, 2033)
    }
    check(
        got,
        {
            2015: ([4000], [0]),
            2024: ([4000], [58.75]),
            2025: ([0], [0]),
            2033: ([0], [0]),
        },
    )


def test_report_household_both_reported():
    h = [0.0, 20.0, 20.0]
    fams = [
        (
            "SCOTLAND",
            [
                person(42, [4000.0, 0.0, 0.0], c, h, **s),
                person(45, [4000.0] * 3, not c),
            ],
        )
        for c, s in ((True, {}), (False, {"esa_income_appointee_saving": True}))
    ]
    sim = Simulation(
        dataset=data(fams, (2024, 2025, 2026), {"would_claim_uc": False}),
        reform=FROZEN,
    )
    got = [val(sim, n, 2025) for n in (ON, HB, UC, W)] + [val(sim, W, 2026)]
    check(got, [[0, 1, 0, 1], [0, 1], [0, 1], [0, 59.75], [0, 0]])


def test_report_household_cold_weather():
    fams = [
        (
            r,
            [person(42, [4000.0, 0.0], c), person(45, [0.0, 4000.0], not c)],
        )
        for r in ("NORTH_EAST", "SCOTLAND")
        for c in (True, False)
    ]
    for reform in (None, FROZEN):
        sim = Simulation(
            dataset=data(fams, (2023, 2024), {"would_claim_uc": False}), reform=reform
        )
        got = (
            val(sim, "cold_weather_payment", 2024),
            val(sim, W, 2023),
            val(sim, W, 2024),
        )
        check(got, ([0, 25, 0, 0], [0, 0, 55.05, 0], [0, 0, 0, 58.75]))


def single(people, unit, region="SCOTLAND", year=2023, reform=None):
    names = list(people)
    situation = {
        "people": {n: {k: {year: v} for k, v in people[n].items()} for n in names},
        "benunits": {
            "b": {"members": names, **{k: {year: v} for k, v in unit.items()}}
        },
        "households": {"h": {"members": names, "region": {year: region}}},
    }
    return Simulation(situation=situation, reform=reform)


def test_worked_household():
    people = {
        "claimant": {
            "age": 45,
            "is_claimant_or_partner": True,
            "esa_income_reported": 4000,
            "esa_income_report_closed": False,
            "esa_includes_support_component": False,
        },
        "partner": {
            "age": 42,
            "is_claimant_or_partner": True,
            "esa_income_reported": 1200,
            "esa_income_report_closed": True,
            "esa_includes_support_component": True,
        },
    }
    sim = single(people, {"universal_credit": 0})
    check(
        (val(sim, "esa_income", 2023), val(sim, A, 2023), val(sim, W, 2023)),
        ([4000], [4000], [0]),
    )


def test_entered_award_with_the_component_on_one_member():
    """Entered for the couple; the component is the younger's, the second person."""
    got = []
    for more in ({}, {"is_benunit_head": True}, {"esa_income_reported": 4000}):
        for uc in ({"universal_credit": 0}, {}):
            people = {
                "elder": {"age": 45, "esa_includes_support_component": False},
                "younger": {
                    "age": 42,
                    "esa_includes_support_component": True,
                    **more,
                },
            }
            if "is_benunit_head" in more:
                people["elder"]["is_benunit_head"] = False
            sim = single(people, {"esa_income": 4000, **uc})
            got.append(val(sim, W, 2023)[0])
    # and with nothing said about the component
    people = {"elder": {"age": 45}, "younger": {"age": 42}}
    got.append(val(single(people, {"esa_income": 4000}), W, 2023)[0])
    check(got, [0, 0, 55.05, 55.05, 55.05, 55.05, 55.05])


HOURS = [0.0, 0.0, 0.0, 10.0, 15.99, 16.0, 23.99, 24.0, 30.0]
AGES = [18, 30, 42, 45, 59, 64, 65, 66, 67, 70, 80]
REGIONS = ["SCOTLAND"] * 4 + ["NORTH_EAST", "WALES", "NORTHERN_IRELAND", "LONDON"]


def drawn(n, seed):
    r = np.random.default_rng(seed)
    families = []
    for _ in range(n):
        couple = 2 if r.random() < 0.85 else 1
        members = []
        for j in range(couple + int(r.random() < 0.3)):
            members.append(
                person(
                    int(r.choice(AGES)),
                    float(
                        r.choice(
                            [0, 0, 0, 0.01, 1200, 4000, -500],
                            p=[0.15, 0.15, 0.13, 0.05, 0.25, 0.25, 0.02],
                        )
                    ),
                    bool(r.random() < 0.5),
                    float(r.choice(HOURS)),
                    is_claimant_or_partner=j < couple,
                    is_benunit_head=False,
                    is_carer_for_benefits=bool(r.random() < 0.2),
                    esa_income_appointee_saving=bool(r.random() < 0.3),
                )
            )
        if r.random() < 0.8:
            members[int(r.integers(couple))]["is_benunit_head"] = True
        families.append((str(r.choice(REGIONS)), members))
    return families


NOTHING_ELSE = {
    "universal_credit": 0.0,
    "pension_credit": 0.0,
    "severe_disability_premium": 0.0,
    "enhanced_disability_premium": 0.0,
}


def expected(members, closed, pensioner, partner_hours):
    """Whose group counts, from the text of the description."""
    two = [i for i, m in enumerate(members) if m["is_claimant_or_partner"]]

    def able(i):
        m = members[i]
        others = [members[k] for k in two if k != i]
        return not (
            pensioner[i]
            or m["weekly_hours"] >= 16
            or any(
                o["weekly_hours"] >= partner_hours and not o["is_carer_for_benefits"]
                for o in others
            )
        )

    def narrow(group, test):
        return [i for i in group if test(i)] or group

    current = narrow(two, lambda i: not closed[i])
    reporters = [i for i in current if members[i]["esa_income_reported"] > 0]
    if reporters:
        return narrow(reporters, able)
    group = narrow(current, able)
    heads = [i for i in group if members[i]["is_benunit_head"]]
    return heads or [
        i for i in group if members[i]["age"] == max(members[k]["age"] for k in group)
    ]


@pytest.mark.parametrize("entered", [False, True])
@pytest.mark.parametrize("year", [2022, 2023, 2024, 2025, 2026, 2027])
@pytest.mark.parametrize("hours", [None, 16])
def test_drawn(entered, year, hours):
    n = 1500
    families = drawn(n, year * 10 + entered)
    r = np.random.default_rng(year)
    common = {"would_claim_uc": r.random(n) < 0.3, **NOTHING_ELSE}
    if entered:
        common[A] = np.where(r.random(n) < 0.9, 4000.0, 0.0)
    reform = (
        {
            "gov.dwp.ESA.income.remunerative_work.partner_hours": {
                "2022-01-01.2100-12-31": hours
            }
        }
        if hours
        else None
    )
    sim = Simulation(dataset=data(families, (year,), common), reform=reform)
    got = np.asarray(sim.calculate(W, year))
    award = np.asarray(sim.calculate(A, year))
    closed = np.asarray(sim.calculate("esa_income_report_closed", year))
    old = np.asarray(sim.calculate("is_SP_age", year))
    share = np.asarray(sim.calculate("esa_income_payable_share", year))
    count, bad, at = Counter(), [], 0
    for i, (region, members) in enumerate(families):
        at_end = at + len(members)
        cl, sp, sh = closed[at:at_end], old[at:at_end], share[at:at_end]
        at = at_end
        couple = [k for k, m in enumerate(members) if m["is_claimant_or_partner"]]
        ages = [members[k]["age"] for k in couple]
        who = expected(members, cl, sp, hours or 24)
        saved = any(
            members[k]["esa_income_appointee_saving"]
            and members[k]["esa_income_reported"] > 0
            for k in couple
        )
        base = region == "SCOTLAND" and award[i] > 0 and (year < 2026 or saved)
        assert (year < 2026 or saved) == (sh[couple[0]] == 1)
        want = base and (
            any(sp[k] for k in couple)
            or any(members[k]["esa_includes_support_component"] for k in who)
        )
        count["paid"] += got[i] > 0
        count["due"] += want
        if (
            len(who) > 1
            and len(set(ages)) == 1
            and not any(members[k]["is_benunit_head"] for k in who)
        ):
            count["tie"] += 1
            continue
        if want and got[i] > 0:
            assert abs(got[i] - AMOUNT.get(year, got[i])) < 0.005, got[i]
        if bool(want) != bool(got[i] > 0):
            count["due, not paid" if want else "paid, not due"] += 1
            if want or len(bad) < 2:
                bad.append((i, members, who, cl.tolist(), sp.tolist()))
    assert not count["due, not paid"] and not count["paid, not due"], (
        f"{year} entered={entered} hours={hours} {dict(count)} {str(bad[:1])[:300]}"
    )


def test_order_and_company_change_nothing():
    families = drawn(400, 7)
    common = {**NOTHING_ELSE, "would_claim_uc": False}
    forward = val(Simulation(dataset=data(families, (2025,), common)), W, 2025)
    back = [(region, m[::-1]) for region, m in families[::-1]]
    reverse = val(Simulation(dataset=data(back, (2025,), common)), W, 2025)[::-1]
    same_age = [
        len({p["age"] for p in m if p["is_claimant_or_partner"]}) == 1
        for _, m in families
    ]
    assert not [
        i
        for i, (a, b) in enumerate(zip(forward, reverse))
        if a != b and not same_age[i]
    ]
    for i in range(0, 400, 40):
        alone = Simulation(dataset=data(families[i : i + 1], (2025,), common))
        assert val(alone, W, 2025) == [forward[i]]


def test_reforms_that_end_or_change_the_award():
    fams = [("SCOTLAND", [person(45, 4000.0, True), person(42, 0.0)])]
    common = {**NOTHING_ELSE, "would_claim_uc": False}
    got = [val(Simulation(dataset=data(fams, (2025,), common)), W, 2025)]
    p = "gov.social_security_scotland.winter_heating_payment.amount"
    for reform in ({p: 100}, {p: 0}):
        got.append(
            val(Simulation(dataset=data(fams, (2025,), common), reform=reform), W, 2025)
        )
    sim = Simulation(dataset=data(fams, (2025,), common))
    sim.calculate(W, 2025)
    sim.set_input("esa_income_reported", 2025, np.array([0.0, 4000.0]))
    got.append(val(sim, W, 2025))
    check(got, [[59.75], [100], [0], [0]])


def test_worse_couples_under_the_reform():
    fams = [
        (
            "SCOTLAND",
            [
                person(42, [4000.0, 0.0], True, is_benunit_head=False),
                person(45, [0.0, 4000.0], is_benunit_head=True),
            ],
        ),
        (
            "SCOTLAND",
            [
                person(42, [0.0, 0.0], False, is_benunit_head=True),
                person(45, [4000.0, 0.0], True, is_benunit_head=False),
            ],
        ),
        (
            "SCOTLAND",
            [
                person(42, [4000.0, 0.0], True, is_benunit_head=False),
                person(45, [4000.0, 4000.0], is_benunit_head=True),
            ],
        ),
        (
            "SCOTLAND",
            [
                person(42, [4000.0, 4000.0], True, is_benunit_head=False),
                person(45, [0.0, 0.0], is_benunit_head=True),
            ],
        ),
    ]
    sim = Simulation(
        dataset=data(fams, (2023, 2024), {"would_claim_uc": False}), reform=FROZEN
    )
    check(
        (val(sim, W, 2023), val(sim, W, 2024)),
        ([55.05] * 4, [0, 0, 0, 58.75]),
    )
