"""Times the income split for couples, with roles entered and left out. Stops on purpose."""
import time
import pytest
from policyengine_uk import Simulation

N = "gov.contrib.cps.marriage_tax_reforms.marriage_neutral_it.neutralise_income_tax"
ROLES = {
    "none": ({}, {}),
    "couple flag": ({"is_claimant_or_partner": True}, {"is_claimant_or_partner": True}),
    "head and flag": (
        {"is_claimant_or_partner": True, "is_household_head": True, "is_benunit_head": True},
        {"is_claimant_or_partner": True, "is_household_head": False, "is_benunit_head": False},
    ),
}


def situation(n, roles, year, married):
    p, b, h = {}, {}, {}
    first, second = ROLES[roles]
    for i in range(n):
        a, c, k = f"a{i}", f"c{i}", f"k{i}"
        p[a] = {"age": {year: 40 + i}, "employment_income": {year: 80_000 - 4_000 * i}, **{x: {year: v} for x, v in first.items()}}
        p[c] = {"age": {year: 38}, "employment_income": {year: 2_000 * i}, **{x: {year: v} for x, v in second.items()}}
        p[k] = {"age": {year: 4}, **({"is_claimant_or_partner": {year: False}} if first else {})}
        b[f"b{i}"] = {"members": [a, c, k], **({"is_married": {year: True}} if married else {})}
        h[f"h{i}"] = {"members": [a, c, k], "region": {year: "LONDON"}}
    return {"people": p, "benunits": b, "households": h}


def test_zz():
    out = []
    for year in (2025, 2026):
        for n in (1, 5):
            for roles in ROLES:
                for married in (False, True):
                    t = time.time()
                    try:
                        s = Simulation(situation=situation(n, roles, year, married), reform={N: {"2025-01-01.2030-12-31": True}})
                        t1 = time.time()
                        v = s.calculate("income_tax", year)
                        net = s.calculate("household_net_income", year)
                        r = f"tax {v.sum():.0f} net {net.sum():.0f} build {t1 - t:.1f}s run {time.time() - t1:.1f}s"
                    except RecursionError:
                        r = f"RecursionError after {time.time() - t:.1f}s"
                    out.append(f"ZZ {year} homes={n} roles={roles} married={married}: {r}")
    assert False, "\n" + "\n".join(out)
