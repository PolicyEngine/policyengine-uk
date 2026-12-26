"""Throwaway draw of families newly brought to the minimum in 2023-24, not for merging."""

from math import ceil

import numpy as np
import pytest

from policyengine_uk import Simulation

Y = 2023


def day(x):
    return ceil(round(x * 100 / 366, 6)) * 3.66


def test_draw():
    rng = np.random.default_rng(77)
    s = {"people": {}, "benunits": {}, "households": {}}
    lab = []
    for i in range(240):
        couple, nk = bool(rng.random() < 0.6), int(rng.integers(1, 3))
        care = 0 if i % 4 == 0 else int(rng.integers(500, 10001))
        el = [2280, 950, 2340]
        old = sum(el) + 0.7 * min(care, 9100)
        new = sum(day(e) for e in el) + ceil(round(0.7 * min(ceil(care / 52) * 5200, 2500 * 366), 6)) / 100
        cut = lambda w, c: max(18725, 7455 + w / 0.41) + (c - 26) / 0.41
        lo, hi = cut(old, 3235 * nk), cut(new, day(3235) * nk)
        pay = round(lo + (hi - lo) * float(rng.uniform(0.05, 0.95)), 2)
        before = pay if i % 3 else round(pay / 1.12, 2)
        names = [f"a{i}"] + ([f"b{i}"] if couple else []) + [f"k{i}_{j}" for j in range(nk)]
        part = 10000 if couple else 0
        s["people"][f"a{i}"] = {"age": {2022: 34, Y: 35}, "weekly_hours": {2022: 30, Y: 30}, "employment_income": {2022: before - part, Y: pay - part},
                                "working_tax_credit_reported": {2022: 1, Y: 1}, "child_tax_credit_reported": {2022: 1, Y: 1}}
        if couple:
            s["people"][f"b{i}"] = {"age": {2022: 34, Y: 35}, "weekly_hours": {2022: 16, Y: 16}, "employment_income": {2022: part, Y: part}}
        for j in range(nk):
            k = s["people"][f"k{i}_{j}"] = {"age": {2022: 2 + j, Y: 3 + j}}
            if care and j == 0:
                k["childcare_expenses"] = {2022: care, Y: care}
        s["benunits"][f"u{i}"] = {"members": names, "would_claim_uc": {2022: False, Y: False}}
        s["households"][f"h{i}"] = {"members": names, "region": {y: ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"][(i // 4) % 4] for y in (2022, Y)}}
        lab.append(f"{int(couple)}{nk}{i % 3 > 0:d}{(i // 4) % 4}/{care}/{hi - lo:.0f}/{pay}")
    sim = Simulation(situation=s)
    get = lambda n, y: np.asarray(sim.calculate(n, y, map_to="household"), float)
    tc, tc22 = get("child_tax_credit", Y) + get("working_tax_credit", Y), get("child_tax_credit", 2022) + get("working_tax_credit", 2022)
    col, tfc, net = get("cost_of_living_means_tested_payment", Y), get("tax_free_childcare", Y), get("household_net_income", Y)
    c = [f"{l}/{a:.2f}/{b:.0f}/{d:.0f}/{e:.0f}/{f:.2f}" for l, a, b, d, e, f in zip(lab, tc, tc22, col, tfc, net)]
    pytest.fail("\n".join(f"DR{i // 6:02d} " + " ".join(c[i:i + 6]) for i in range(0, 240, 6)), pytrace=False)
