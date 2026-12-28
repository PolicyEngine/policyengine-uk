"""Throwaway: ways of entering benunit_is_rent_liable, and worked figures. Not for merging."""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

Y = 2026
L = "benunit_is_rent_liable"
SITE = "has_qualifying_site_or_mooring_liability"
SOC = "qualifying_site_or_mooring_provider_is_social"
KNOWN = CountryTaxBenefitSystem().variables


def home(tenure, rent, fams, head=0, y=Y, raw=None, axes=None, separate=False, **house):
    """fams: (ages, family facts, facts of the first person)."""
    v = lambda d: {k: {y: x} for k, x in d.items() if k in KNOWN}
    people, units, houses = {}, {}, {}
    for i, (ages, facts, first) in enumerate(fams):
        names = [f"p{i}_{j}" for j in range(len(ages))]
        for j, (n, a) in enumerate(zip(names, ages)):
            people[n] = v(
                {
                    "age": a,
                    "state_pension": 0,
                    "is_household_head": j == 0 and (i == head or separate),
                    **(first if j == 0 else {}),
                }
            )
        old = ages[0] > 70
        units[f"f{i}"] = {
            "members": names,
            **v(
                {
                    "would_claim_pc": False,
                    "would_claim_uc": not old,
                    "would_claim_housing_benefit": old,
                    **facts,
                }
            ),
        }
        if raw and i in raw:
            units[f"f{i}"].update(raw[i])
        place = v(
            {
                "tenure_type": tenure,
                "rent": rent,
                "region": "LONDON",
                "brma": "INNER_SOUTH_EAST_LONDON",
                **house,
            }
        )
        if separate:
            houses[f"h{i}"] = {"members": names, **place}
        elif i == 0:
            houses["h"] = {"members": names, **place}
        else:
            houses["h"]["members"] = houses["h"]["members"] + names
    s = {"people": people, "benunits": units, "households": houses}
    if axes:
        s["axes"] = axes
    return s


def pay(sim, y=Y):
    x = sim.calculate("housing_benefit", y) + sim.calculate(
        "uc_housing_costs_element", y
    ) * (sim.calculate("universal_credit", y) > 0)
    return [round(float(q), 2) for q in x]


def test_print():
    out = []

    def show(name, make, then=pay):
        try:
            got = then(make())
        except Exception as e:
            got = f"STOPS {type(e).__name__}: {str(e)[:140]}"
        out.append(f"QQ {name}: {got}")

    S = lambda *a, reform=None, **k: Simulation(situation=home(*a, **k), reform=reform)
    C, P, O = "RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"
    two = [([42], {}, {}), ([74], {}, {})]
    # Two homes of their own; the second left out, in each way of writing it.
    ways = {
        "none": None,
        "str year True": {0: {L: {"2026": True}}},
        "bare False": {0: {L: False}},
        "null second": {0: {L: {Y: False}}, 1: {L: {Y: None}}},
        "two years": {0: {L: {"year:2025:3": False}}},
        "each its own years": {
            0: {L: {"year:2025:3": False}},
            1: {L: {"2025": False}},
        },
        "other year": {0: {L: {"2025": False}}},
        "both False": {0: {L: {Y: False}}, 1: {L: {Y: False}}},
    }
    for t in (C, P):
        for name, raw in ways.items():
            show(f"{t} apart, {name}", lambda: S(t, 2600, two, raw=raw, separate=True))
            show(
                f"{t} apart, {name}, 2027",
                lambda: S(t, 2600, two, raw=raw, separate=True),
                lambda s: pay(s, 2027),
            )
    f = {0: {L: {Y: False}}}
    ax = [[{"name": "rent", "count": 3, "min": 0, "max": 5200, "period": Y}]]
    show("axes on rent", lambda: S(C, 2600, two, raw=f, separate=True, axes=ax))
    ax = [[{"name": "benunit_rent", "count": 3, "min": 0, "max": 5200, "period": Y}]]
    show(
        "axes on family rent",
        lambda: S(C, 2600, two, raw={0: {L: {Y: False}, "benunit_rent": {Y: 0}}}, separate=True, axes=ax),
    )
    ax = [[{"name": L, "count": 2, "min": 0, "max": 1, "period": Y}]]
    show("axes on the input", lambda: S(C, 2600, two, raw=f, separate=True, axes=ax))
    for reform in (
        {"gov.contrib.policyengine.economy.rent": {str(Y): 0.1}},
        {"gov.contrib.policyengine.economy.rent": {str(Y): -1}},
        {"gov.dwp.universal_credit.means_test.reduction_rate": {str(Y): 0.5}},
        {"gov.abolitions.housing_benefit": {str(Y): True}},
    ):
        mk = lambda: S(C, 2600, two, raw=f, separate=True, reform=reform)
        show(f"reform {list(reform)[0][-25:]}", mk)
        show("   its baseline", mk, lambda s: pay(s.baseline) if s.baseline else None)
    show("clone of clone", lambda: S(C, 2600, two, raw=f, separate=True).clone().clone())

    def later(s):
        a = pay(s)
        s.set_input(L, Y, np.array([True, False]))
        return a, pay(s)

    show("whole column after a calculation", lambda: S(C, 2600, two, raw=f, separate=True), later)

    def cleared(s):
        s.get_holder(L).delete_arrays()
        return pay(s)

    show("entries deleted", lambda: S(C, 2600, two, raw=f, separate=True), cleared)

    def mtr(s):
        x = s.calculate("marginal_tax_rate", Y)
        return [round(float(q), 3) for q in x] + pay(s)

    earn = [([42], {}, {"employment_income": 14000}), ([74], {}, {"private_pension_income": 9000}), ([30], {}, {"employment_income": 14000})]
    for t in (C, O):
        for raw in (None, {0: {L: {Y: True}}}, {1: {L: {Y: True}}}):
            show(f"{t} marginal tax rate {raw}", lambda: S(t, 5200, earn, raw=raw), mtr)

    # The issue's home, at working and pension age.
    beds = lambda s: (pay(s), [int(x) for x in s.calculate("LHA_allowed_bedrooms", Y)])
    for ages in ((42, 45), (74, 75)):
        for a in (None, True):
            for b in (None, True):
                for place in ({}, {"region": "NORTHERN_IRELAND", "country": "NORTHERN_IRELAND", "brma": "BELFAST"}):
                    fams = [
                        ([ages[0]], {} if a is None else {L: a}, {}),
                        ([ages[1], 25], {} if b is None else {L: b}, {"rent_paid_as_lodger": 3900}),
                    ]
                    show(f"ISSUE {ages} tenant {a} lodger {b} {'NI' if place else ''}", lambda: S(C, 5200, fams, **place), beds)
    # The description's figures.
    s = {SITE: True}
    row = lambda name, *a, **k: show("BODY " + name, lambda: S(*a, **k))
    m = {"accommodation_type": "MOBILE"}
    show("BODY one of 42", lambda: S(O, 5200, [([42], s, {})], **m), lambda q: (pay(q), float(q.calculate("universal_credit", Y)[0])))
    for age in (72, 42):
        row(f"one of {age} without", O, 5200, [([age], {}, {})], **m)
        row(f"one of {age}", O, 5200, [([age], s, {})], **m)
        row(f"head pays nothing, owner {age}", O, 5200, [([50], {"would_claim_uc": False}, {}), ([age], s, {})], **m)
        row(f"5200+2600 of 7800, {age}", O, 7800, [([age], {**s, "benunit_rent": 5200}, {}), ([age], {**s, "benunit_rent": 2600}, {})], **m)
        row(f"5200+2600 no rent, {age}", O, 0, [([age], {**s, "benunit_rent": 5200}, {}), ([age], {**s, "benunit_rent": 2600}, {})], **m)
        row(f"5200+left out {age}", O, 7800, [([age], {**s, "benunit_rent": 5200}, {}), ([age], s, {})], **m)
        row(f"declared False beside True person {age}", C, 5200, [([age], {L: False}, {"is_liable_for_household_rent": True})])
        row(f"owner declared False {age}", O, 5200, [([age], {**s, L: False}, {})])
        row(f"owner person False {age}", O, 5200, [([age], s, {"is_liable_for_household_rent": False})])
    row("5400 couple UC + single HB", O, 5400, [([42, 42], {**s, "is_married": True, "benunit_rent": 5400}, {}), ([72], {**s, "benunit_rent": 5400}, {})], **m)
    row("two of 72 and an adult", O, 7800, [([72], {**s, "benunit_rent": 5200}, {}), ([72], {**s, "benunit_rent": 2600}, {}), ([40], {"would_claim_uc": False, "benunit_rent": 0}, {})], **m)
    row("one lodges with the head, another owner, an adult", O, 7800, [([72], {**s, "benunit_rent": 5200}, {}), ([72], {**s, "benunit_rent": 3600}, {"rent_paid_as_lodger": 1000}), ([40], {"would_claim_uc": False, "benunit_rent": 0}, {})], **m)
    for b in (1, 2, 3, 4):
        row(f"social provider {b} beds", O, 5200, [([42], {**s, SOC: True}, {})], num_bedrooms=b)
        row(f"social provider {b} beds HB", O, 5200, [([72], {**s, SOC: True}, {})], num_bedrooms=b)
    row("two owners social 4 beds", O, 5200, [([42], {**s, SOC: True}, {}), ([42], {**s, SOC: True}, {})], num_bedrooms=4)
    row("NI social 4 beds", O, 5200, [([42], {**s, SOC: True}, {})], num_bedrooms=4, region="NORTHERN_IRELAND", country="NORTHERN_IRELAND", brma="BELFAST")
    row("head owes, pays nothing", O, 5200, [([42], {**s, "benunit_rent": 0}, {}), ([43], {**s, "benunit_rent": 5200}, {}), ([40], {"would_claim_uc": False, "benunit_rent": 0}, {})])
    row("adult with own rent entry, no site", O, 5200, [([42], s, {}), ([40], {"would_claim_uc": False, L: True}, {})])
    row("tenant False, lodger True", C, 5200, [([42], {L: False}, {}), ([43], {L: True}, {"rent_paid_as_lodger": 1500})])
    row("child liable, family False", C, 5200, [([42, 17], {L: False}, {}),])
    for y in (2024, 2025, 2026):
        for place in ({}, {"region": "SCOTLAND", "country": "SCOTLAND", "brma": "LOTHIAN"}, {"region": "WALES", "country": "WALES", "brma": "CARDIFF"}):
            if "warm_home_discount" in KNOWN:
                show(f"WHD {y} {place.get('country')}", lambda: S(O, 5200, [([72], s, {})], y=y, **place), lambda q: [float(x) for x in q.calculate("warm_home_discount", y)])
    pytest.fail("\n".join(out), pytrace=False)
