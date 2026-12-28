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
    return [round(float(q), 2) for q in x], sim.calculate(L, y).tolist()


def test_print():
    out = []
    two = [([42], {}, {}), ([74], {}, {})]
    ways = {
        "none": None,
        "str year True": {0: {L: {"2026": True}}},
        "bare False": {0: {L: False}},
        "null second": {0: {L: {Y: False}}, 1: {L: {Y: None}}},
        "three years": {0: {L: {"year:2025:3": False}}},
        "three years and one": {0: {L: {"year:2025:3": False}}, 1: {L: {"2025": False}}},
        "month": {0: {L: {"2026-03": False}}},
        "rent for three years": {0: {"benunit_rent": {"year:2025:3": 1000}}},
    }
    for name, raw in ways.items():
        for y in (2025, 2026, 2027):
            for t in ("RENT_FROM_COUNCIL",):
                try:
                    s = Simulation(situation=home(t, 2600, two, raw=raw, separate=True))
                    got = pay(s, y)
                except Exception as e:
                    got = f"STOPS {type(e).__name__}: {str(e)[:120]}"
                out.append(f"QQ {name} {y}: {got}")
    # A family whose own child holds the tenancy, entered as not liable.
    for y in (2026,):
        for t in ("RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"):
            s = home(t, 5200, [([42, 17], {L: False, SITE: t[0] == "O"}, {})])
            s["people"]["p0_1"]["is_liable_for_household_rent"] = {Y: True}
            s["people"]["p0_1"]["current_education"] = {Y: "UPPER_SECONDARY"}
            out.append(f"QQ child holds it {t}: {pay(Simulation(situation=s))}")
    pytest.fail("\n".join(out), pytrace=False)
