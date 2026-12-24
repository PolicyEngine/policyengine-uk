import importlib.util, random, sys, time
from dataclasses import replace
from pathlib import Path
import pytest
from policyengine_uk import Simulation

spec = importlib.util.spec_from_file_location("elh", Path(__file__).with_name("test_exact_limits_hold.py"))
T = importlib.util.module_from_spec(spec); sys.modules["elh"] = T; spec.loader.exec_module(T)
N = 200

def random_splits(limit, total, rng):
    out = []
    for _ in range(N):
        first = total * limit.first_share // 100 + rng.randrange(total * 22 // 100 + 1)
        first = min(first, total)
        rest = total - first
        if len(limit.inputs) == 2:
            out.append((first, rest))
        else:
            second = rng.randrange(rest + 1)
            out.append((first, second, rest - second))
    return out

def run(limits, year, splitter):
    """like the PR's wrong_sides, but counts, with splits of my own"""
    people, bens, homes, cases = {}, {}, {}, []
    d = lambda x: {k: {year: v} for k, v in x.items()}
    for limit in limits:
        for side, off, exp in (("below", -1, limit.sides[0]), ("exact", 0, limit.sides[1]), ("above", limit.above, limit.sides[2])):
            for split in splitter(limit, limit.limit + off):
                n = len(cases)
                adults = [{"age": 40, **limit.person}]
                home = {"region": "LONDON", **limit.household}
                if any(i.startswith("partner:") for i in limit.inputs): adults.append({"age": 40})
                for name, part in zip(limit.inputs, split):
                    place, _, var = name.rpartition(":")
                    {"": adults[0], "partner": adults[-1], "household": home}[place][var] = part / limit.scale
                m = []
                for x in adults + [{"age": 3}] * limit.child:
                    m.append(f"p{len(people)}"); people[m[-1]] = d(x)
                bens[f"b{n}"] = {"members": m, **d(limit.benunit)}
                homes[f"h{n}"] = {"members": m, **d(home)}
                cases.append((limit, side, split, exp, m[0]))
    sim = Simulation(situation={"people": people, "benunits": bens, "households": homes})
    row = {p: i for i, p in enumerate(people)}
    out = {}
    for n, (limit, side, split, exp, first) in enumerate(cases):
        v = sim.tax_benefit_system.variables[limit.variable]
        val = sim.calculate(limit.variable, year)[row[first] if v.entity.is_person else n]
        c = out.setdefault((limit.name, year), {}).setdefault(side, [0, 0, None])
        c[1] += 1
        if bool(limit.outcome(val)) != exp:
            c[0] += 1; c[2] = c[2] or (split, float(val))
    return out

def show(out):
    return ["%-58s %d  " % k + "  ".join(f"{s} {c[0]}/{c[1]}{' e.g. ' + str(c[2]) if c[2] else ''}" for s, c in v.items()) for k, v in out.items()]

YEARS = sorted({l.year for l in T.LIMITS})

@pytest.mark.parametrize("year", YEARS)
def test_random(year):
    lines = [f"RANDOM {year}"]
    limits = [l for l in T.LIMITS if l.year == year and len(l.inputs) > 1]
    rng = random.Random(3299 + year)
    lines += show(run(limits, year, lambda l, t: random_splits(l, t, rng)))
    pytest.fail("\n".join("@@ " + x for x in lines))

@pytest.mark.parametrize("year", YEARS)
def test_fixed(year):
    t = time.time()
    limits = [l for l in T.LIMITS if l.year == year]
    out = T.wrong_sides(limits, year); dt = time.time() - t
    lines = [f"FIXED {year}: {dt:.1f}s, {len(limits)} limits"]
    for n, cs in out.items():
        c = {}
        for s, *_ in cs: c[s] = c.get(s, 0) + 1
        lines.append(f"{n}: {c}")
    pytest.fail("\n".join("@@ " + x for x in lines))

WAGE = {2017: 7_50, 2018: 7_83, 2019: 8_21, 2020: 8_72, 2021: 8_91, 2022: 9_50, 2023: 10_42, 2024: 11_44, 2025: 12_21, 2026: 12_71}

@pytest.mark.parametrize("year", [2018, 2019, 2020, 2022, 2024, 2025])
def test_other_years(year):
    rng = random.Random(year)
    ls = []
    for l in T.LIMITS:
        if l.name in ("adjusted net income, Tax-Free Childcare", "adjusted net income, 30 hours", "gross income, Childcare Offer for Wales"):
            ls.append(replace(l, year=year, known=()))
        if l.name.startswith("minimum "):
            ls.append(replace(l, year=year, limit=WAGE[year] * 16 * 52, known=()))
    pytest.fail("\n".join("@@ " + x for x in [f"OTHER {year}"] + show(run(ls, year, lambda l, t: [(t,)] * 1 + random_splits(l, t, rng)[:60]))))

def test_uc_penny():
    lines = ["UC award, one person of 40, by yearly pension in pence short of 5,098.80"]
    for short in (0, 1, 2, 5, 6, 7, 12, 24):
        v = (5_098_80 - short) / 100
        s = Simulation(situation={"people": {"a": {"age": {2026: 40}, "private_pension_income": {2026: v}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"], "region": {2026: "LONDON"}}}})
        lines.append(f"{short}p: award {float(s.calculate('universal_credit', 2026)[0]):.6f} max {float(s.calculate('uc_maximum_amount', 2026)[0]):.4f}; law month: 424.90 - {round(v / 12 + 1e-9, 2):.2f}")
    pytest.fail("\n".join("@@ " + x for x in lines))
