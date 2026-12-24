import random
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_marriage_allowance_election_reforms import (
    ChargeOnALettingGap, ChargeAnElectionMoves, HigherChargeOnALettingGap,
)

RATE = {ChargeOnALettingGap: 0.15, HigherChargeOnALettingGap: 0.18, None: 0}


def person_tax(pay, rent, exp, fc, uses, cut, receives):
    prop = max(0, rent - 1000) if uses else rent - exp
    A = 12570 - (1260 if cut else 0)
    T = max(0, pay + prop - A)
    tax = 0.2 * min(T, 37700) + 0.4 * max(0, T - 37700)
    if not uses:
        tax -= 0.2 * min(fc, prop, T)
    red = min(252, max(0, tax)) if receives else 0
    return max(0, tax - red), T <= 37700, red


def law(pays, land, other, rate, move=False):
    """land: (rent, expenses, finance costs) of the first spouse."""
    rent, exp, fc = land
    lowers = min(rent, 1000) > exp
    best = 1e9
    for uses in ((True, False) if lowers else (False,)):
        if lowers and fc == 0 and not uses:
            continue  # the model uses the allowance without comparing
        for elect in (None, 0, 1):
            t = []; ok = True
            for i in (0, 1):
                a = land if i == 0 else (0, 0, 0)
                x, basic, red = person_tax(pays[i], *a, uses and i == 0, elect == i, elect == 1 - i)
                if elect is not None and not basic:
                    ok = False
                if elect == 1 - i and red <= 0:
                    ok = False
                t.append(x)
            if not ok:
                continue
            total = sum(t)
            if elect == 0 and rate:
                # no earnings: nothing is taxed, so the default route
                free = lowers and (fc == 0 or rent <= 1000)
                net = max(0, rent - 1000) if free else rent - exp
                total += rate * max(0, rent - net)
            if move:
                for i in (0, 1):
                    total += (300 if elect == 1 - i else 0) if pays[i] > 20000 else (0 if elect == i else 400)
            best = min(best, total)
    return best


def draw(n, seed):
    q = random.Random(seed); out = []
    for _ in range(n):
        rent = q.choice([800, 1000, 1500, 2000, 2500, 5000])
        exp = q.choice([0, 100, 300, 600, 999, 1000, 1200]); exp = min(exp, rent)
        fc = q.choice([0, 50, 100, 400, 900])
        pays = (q.choice([10900, 10850, 10310, 11000, 11570, 12000, 12570, 9000, 0, 49000, q.randrange(8000, 14000)]), q.choice([30000, 14000, 12570, 13000, 50270, 50271, 20000, 60000, q.randrange(12000, 52000)]))
        out.append((pays, (rent, exp, fc)))
    return out


def sim_of(R, reform, year, flip, kids):
    P, B, H = {}, {}, {}
    for i, (pays, (rent, exp, fc)) in enumerate(R):
        l, o = f"l{i}", f"o{i}"
        P[l] = {"age": {year: 40}, "employment_income": {year: pays[0]}, "property_rental_income": {year: rent}, "property_income": {year: rent - exp}, "property_finance_costs": {year: fc}}
        P[o] = {"age": {year: 38}, "employment_income": {year: pays[1]}}
        m = [o, l] if flip and i % 2 else [l, o]
        if kids and i % 3 == 0:
            P[f"k{i}"] = {"age": {year: 4}}; m = [f"k{i}"] + m
        B[f"b{i}"] = {"members": m, "is_married": {year: True}}
        H[f"h{i}"] = {"members": m, "region": {year: "LONDON"}}
    return Simulation(situation=dict(people=P, benunits=B, households=H), reform=reform), P, H


@pytest.mark.parametrize("reform,seed", [(ChargeOnALettingGap, 1), (HigherChargeOnALettingGap, 2), (None, 3), (ChargeAnElectionMoves, 4)])
@pytest.mark.parametrize("first", ["income_tax", "uses_property_allowance"])
def test_law(reform, seed, first):
    year = 2026; R = draw(240, seed + 10)
    sim, P, H = sim_of(R, reform, year, True, True)
    sim.calculate(first, year)
    tax = sim.calculate("income_tax", year).astype(float)
    hh = sim.map_result(tax, "person", "household")
    uses = sim.calculate("uses_property_allowance", year); el = sim.calculate("makes_marriage_allowance_election", year)
    names = [p for h in H.values() for p in h["members"]]
    pos = {p: j for j, p in enumerate(sim.populations["person"].ids)}
    out = []; n = 0
    for i, r in enumerate(R):
        e = law(r[0], r[1], None, RATE.get(reform, 0), reform is ChargeAnElectionMoves)
        got = tax[pos[f"l{i}"]] + tax[pos[f"o{i}"]]
        if abs(got - e) > 0.02:
            n += 1; out.append(f"{r}: model {got:.2f} law {e:.2f} uses {uses[pos[f'l{i}']]} landlord elects {el[pos[f'l{i}']]} other {el[pos[f'o{i}']]}")
    raise AssertionError(f"SUMMARY {reform and reform.__name__} {first}: {n} of {len(R)} differ | " + " | ".join(out[:7]))
