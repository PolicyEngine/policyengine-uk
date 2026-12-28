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
    """Rented homes with two families. Homes with the same entries share a simulation."""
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
    amounts = [(3333.33, 700, 3333.33), (2633.33, 700, 3333.33), (0, 700, 0), (0, 700, 5200), (None, None, 3333.33)]
    for year in (2019, 2026):
        for given in (True, False):
            for person in (None, False, True):
                drawn = [
                    (t, ages, a)
                    for t in ("RENT_PRIVATELY", "RENT_FROM_COUNCIL")
                    for ages in ((42, 74), (74, 42), (74, 75), (42, 43))
                    for a in amounts
                    if (a[0] is not None) == given
                ]
                got = {}
                for e, liable in entries.items():
                    whole = {"people": {}, "benunits": {}, "households": {}}
                    for n, (tenure, ages, (a, b, bill)) in enumerate([*drawn, ("RENT_PRIVATELY", (42,), (1000, None, 1000))]):
                        last = len(ages) == 1
                        fams = []
                        for i, (age, amount) in enumerate(zip(ages, (a, b))):
                            f = {"benunit_rent": amount} if given else {}
                            l = liable[2] if last else liable[i]
                            if l is not None:
                                f[L] = l
                            fams.append(([age], f, {} if person is None else {T: i == 0 or person}))
                        s = home(tenure, bill, fams, y=year)
                        for kind in ("people", "benunits", "households"):
                            for k, v in s[kind].items():
                                v = dict(v)
                                if "members" in v:
                                    v["members"] = [f"{m}_{n}" for m in v["members"]]
                                whole[kind][f"{k}_{n}"] = v
                    got[e] = pay(Simulation(situation=whole), year)
                for n, d in enumerate(drawn):
                    moved = {e: g[2 * n : 2 * n + 2] for e, g in got.items() if g[2 * n : 2 * n + 2] != got["nothing"][2 * n : 2 * n + 2]}
                    if moved:
                        out.append(f"QQ {year} {d[0][5:12]} {d[1]} {d[2]} second tenant {person}: nothing {got['nothing'][2 * n : 2 * n + 2]}; {moved}")
    pytest.fail("\n".join([f"QQ {len(out)} homes move"] + out[:84]), pytrace=False)
