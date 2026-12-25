from collections import Counter
import random
import numpy as np
import pytest
from policyengine_uk.tests.rs_oracle_tool import *

CASES = [("ENGLAND", y) for y in (2015, 2016, 2022, 2023, 2024, 2025, 2026)] + [("SCOTLAND", y) for y in (2015, 2016, 2022, 2025, 2026)] + [("WALES", y) for y in (2015, 2016, 2017, 2023, 2026)]


def short(home, u):
    return [["*" * (v == u)] + [{k: x for k, x in p.items() if x not in (None, False, set())} for p in unit] for v, unit in enumerate(home)]


@pytest.mark.parametrize("nation, year", CASES)
def test_oracle(nation, year):
    raise AssertionError("\n".join(look(nation, year, named) for named in (False, True)))


def look(nation, year, named):
    rng = random.Random(f"second {nation} {year} {named}")
    homes = [draw(rng, year, named, nation) for _ in range(1300)]
    turned = [[unit[::-1] for unit in home[::-1]] for home in homes]
    out = []
    for batch in (homes, turned):
        sim = simulate(nation, year, batch)
        single = float(sim.tax_benefit_system.parameters(f"{year}-06-01").gov.dwp.disability_premia.severe_single) * 52
        new, old = (np.asarray(sim.calculate(v, year), float) / single for v in (PREM, OLD))
        same = np.asarray(sim.calculate(SAME, year))
        pens = np.asarray(sim.calculate("council_tax_reduction_pensioner", year)) & np.asarray(sim.calculate("is_couple", year))
        rows, b = {}, 0
        for h, home in enumerate(batch):
            for u, unit in enumerate(home):
                if pens[b] and len(unit) == 2 and min(p["age"] for p in unit) >= 67:
                    key = (h, len(home) - 1 - u) if batch is turned else (h, u)
                    rows[key] = (round(new[b], 3), round(old[b], 3), [bool(x) for x in same[b:b + 0]], u, b)
                b += 1
        firsts = np.cumsum([0] + [len(x) for x in batch])
        out.append((batch, rows, same, firsts))
    c, ex = Counter(), {}
    seen = {}
    for k, (batch, rows, same, firsts) in enumerate(out):
        for key, (n, o, _, u, b) in rows.items():
            h = key[0]
            home = batch[h]
            s = [bool(x) for x in same[firsts[h]:firsts[h + 1]]]
            wide, tight = lawful(nation, year, home, u, s, named)
            here = [q["care"] for x in home for q in x]
            if not named and any(p["st"] and not p["cs"] and not any(STATED[p["st"]] in k for k in here if k is not p["care"]) for p in home[u]):
                c["skipped: stated benefit that nobody at home gets"] += 1
                continue
            c["couples"] += 1
            touched = any(p["cs"] or p["as"] or p["ps"] for p in home[u])
            if not touched:
                assert n == o
                continue
            c["touched"] += 1
            if o not in wide:
                c["main outside law"] += 1
            if n not in wide:
                c["new outside law"] += 1
            c["new right (tight)"] += n in tight
            c["main right (tight)"] += o in tight
            seen.setdefault(key, []).append((n, o))
            if n == o:
                continue
            c["differs"] += 1
            c["less"] += n < o
            tags = []
            if n not in wide:
                tags.append("NEW OUTSIDE LAW")
            if n not in tight and o in tight:
                tags.append("main right, new not")
            if min(abs(n - x) for x in tight) > min(abs(o - x) for x in tight):
                tags.append("new further than main")
            if n < o and n < min(tight):
                tags.append("loss below every answer")
            if n > o and n > max(tight):
                tags.append("gain above every answer")
            if n < o and max(tight) > n and o in tight:
                tags.append("loss on a guess")
            for t in tags:
                c[t] += 1
                size = sum(len(x) for x in home) * 10 + sum(sum(1 for v in p.values() if v) for x in home for p in x)
                if t not in ex or size < ex[t][0]:
                    ex[t] = (size, n, o, sorted(tight), sorted(wide), short(home, u), s)
    c["order moves new"] = sum(len(v) == 2 and v[0][0] != v[1][0] for v in seen.values())
    c["order moves main"] = sum(len(v) == 2 and v[0][1] != v[1][1] for v in seen.values())
    c["order moves new only"] = sum(len(v) == 2 and v[0][0] != v[1][0] and v[0][1] == v[1][1] for v in seen.values())
    ex = {t: e for t, e in ex.items() if t in ("NEW OUTSIDE LAW", "gain above every answer", "loss below every answer", "main right, new not")}
    line = lambda e: str([float(e[1]), float(e[2])] + [[int(z) for z in e[3]], [int(z) for z in e[4]]]) + str(e[5]).replace("'", "")[:420] + str(e[6])
    return "\n".join([f"@@ {nation} {year} named={named} { {k: int(v) for k, v in c.items()} }"] + [f"@@   {t}: {line(e)}" for t, e in ex.items()])
