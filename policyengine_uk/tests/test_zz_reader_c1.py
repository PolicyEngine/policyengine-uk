"""Throwaway reader tables. Not for merging."""
import hashlib
import numpy as np
import pytest
from policyengine_uk import Simulation

CPS = "gov.contrib.cps.marriage_tax_reforms.marriage_neutral_it"
G = "charitable_investment_gifts"
NEUTRAL = {f"{CPS}.neutralise_income_tax": {"2025-01-01.2026-12-31": True}, f"{CPS}.max_child_age": {"2025-01-01.2026-12-31": 5}}


def run(rows, year, reform=None, child=False):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (a, b, region) in enumerate(rows):
        names = [f"a{i}", f"b{i}"] + ([f"k{i}"] if child else [])
        for n, f in zip(names, (a, b, {"age": 4})):
            s["people"][n] = {k: {year: v} for k, v in {"age": 40, **f}.items()}
        s["benunits"][f"u{i}"] = {"members": names, "is_married": {year: True}, **({"child_benefit": {year: 0}} if child else {})}
        s["households"][f"h{i}"] = {"members": names, "region": {year: region}, **({"household_benefits": {year: 0}} if child else {})}
    return Simulation(situation=s, reform=reform), 3 if child else 2


def show(sim, n, year, names):
    out = []
    for v in names:
        x = np.asarray(sim.calculate(v, year), dtype=float).reshape(-1, n)[:, :2].round(2)
        out.append(x)
    return out


def test_table():
    lines = []
    pay = lambda x, g=0: {"employment_income": x, **({G: g} if g else {})}
    rows = [(pay(200_000), pay(40_000, 20_000), "LONDON"), (pay(150_000), pay(90_000, 10_000), "SCOTLAND"), (pay(170_000), pay(50_000, 5_000), "WALES"), (pay(200_000), pay(20_000), "LONDON")]
    for year in (2025, 2026):
        sim, n = run(rows, year, NEUTRAL, True)
        for i, x in enumerate(zip(*show(sim, n, year, ["adjusted_net_income", "personal_allowance", "income_tax", "cps_elects_to_split_income"]))):
            lines.append(f"CPS {year} {rows[i]}: " + " ".join(str(q.tolist()) for q in x))
    rows = [(pay(50_370, 100), {}, "LONDON"), ({**pay(40_300, 100), "savings_interest_income": 9_000, "dividend_income": 1_570}, {}, "LONDON"), (pay(50_270), {}, "LONDON"), (pay(52_270, 2_000), {}, "NORTHERN_IRELAND"), (pay(50_369, 100), {}, "WALES"), (pay(50_371, 100), {}, "LONDON")]
    sim, n = run(rows, 2026)
    for i, x in enumerate(zip(*show(sim, n, 2026, ["income_tax", "marriage_allowance_tax_reduction"]))):
        lines.append(f"MA 2026 {rows[i]}: " + " ".join(str(q.tolist()) for q in x))
    tot = []
    for year in (2025, 2026):
        rng = np.random.default_rng([8, year])
        rows = []
        for _ in range(200):
            p = []
            for _i in range(2):
                e = int(rng.choice([rng.integers(0, 30_000), rng.integers(20_000, 90_000), rng.integers(60_000, 220_000)]))
                g = int(rng.integers(1, max(2, e // 2))) if rng.random() < 0.5 else 0
                p.append(pay(e, g))
            rows.append((*p, str(rng.choice(["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]))))
        sim, n = run(rows, year, NEUTRAL, True)
        tax, ani, split = show(sim, n, year, ["income_tax", "adjusted_net_income", "cps_elects_to_split_income"])
        gap = np.abs(ani[:, 0] - ani[:, 1]) * split[:, 0]
        flat = [f"{t.sum():.0f}" for t in tax]
        tot += [f"T{year} {k} " + " ".join(flat[k : k + 50]) for k in range(0, len(flat), 50)]
        tot.append(f"{year}: split {int(split[:, 0].sum())} unequal incomes after splitting {int((gap > 0.05).sum())} tax sum {tax.sum():.0f}")
    pytest.fail("READER\n" + "\n".join(lines + tot), pytrace=False)
