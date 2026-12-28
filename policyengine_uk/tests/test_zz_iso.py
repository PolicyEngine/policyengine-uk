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
    """One rented home with two families, and a second home with an entry."""
    out = []
    T = "is_liable_for_household_rent"
    entries = {
        "nothing": (None, None, None),
        "other home True": (None, None, True),
        "other home False": (None, None, False),
        "head True": (True, None, None),
        "second True": (None, True, None),
        "all True": (True, True, True),
    }
    amounts = {
        "own 700 beside 3333.33": (3333.33, 700, 3333.33),
        "own 700 beside 2633.33": (2633.33, 700, 3333.33),
        "own 700, no bill": (0, 700, 0),
        "no amounts": (None, None, 3333.33),
    }
    for year in (2019, 2026):
        for tenure in ("RENT_PRIVATELY", "RENT_FROM_COUNCIL"):
            for ages in ((42, 74), (74, 42), (74, 75), (42, 43)):
                for name, (a, b, bill) in amounts.items():
                    for person in (None, "second False", "second True"):
                        got = {}
                        for e, liable in entries.items():
                            fams = []
                            for age, amount, l in zip((*ages, 42), (a, b, 1000), liable):
                                f = {} if a is None else {"benunit_rent": amount}
                                if l is not None:
                                    f[L] = l
                                fams.append(([age], f, {}))
                            if person:
                                for i, v in enumerate((True, person == "second True", True)):
                                    fams[i][2][T] = v
                            s = home(tenure, bill, fams, y=year)
                            v = lambda d: {k: {year: x} for k, x in d.items()}
                            s["households"]["h"]["members"] = ["p0_0", "p1_0"]
                            s["people"]["p2_0"]["is_household_head"] = {year: True}
                            s["households"]["g"] = {
                                "members": ["p2_0"],
                                **v({"tenure_type": tenure, "rent": 1000, "region": "LONDON", "brma": "INNER_SOUTH_EAST_LONDON"}),
                            }
                            try:
                                got[e] = pay(Simulation(situation=s), year)
                            except Exception as x:
                                got[e] = f"STOPS {type(x).__name__} {str(x)[:80]}"
                        base = got["nothing"]
                        moved = {e: g for e, g in got.items() if g != base}
                        if moved:
                            out.append(f"QQ {year} {tenure[5:9]} {ages} {name}, person {person}: nothing {base}; {moved}")
    pytest.fail("\n".join(out[-85:]), pytrace=False)
