"""Throwaway reader's tables: drawn Core datasets and frames, exported and reloaded. Made-up people only."""
import random, warnings
import numpy as np, pandas as pd, pytest
from policyengine_core.data import Dataset
from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.scenarios import no_economic_assumptions as FLAT
FLAT = getattr(FLAT, "no_economic_assumptions", FLAT)
warnings.filterwarnings("ignore")
W, HOME, C = "lifetime_isa_withdrawals", "lifetime_isa_withdrawals_towards_first_home", "lifetime_isa_withdrawal_charge"
PREG, FOOD, CONF, BABIES = "best_start_pregnancy_weeks", "best_start_foods_pregnancy_paid_weeks", "uc_is_in_pregnancy_or_post_confinement_period", "best_start_expected_babies"
SIX = [W, HOME, PREG, FOOD, CONF, BABIES]
VAL = {W: [0, 4000, 20000, -100], HOME: [0, 3000], PREG: [0, 23, 24, 26], FOOD: [0, 10, 28], CONF: [False, True], BABIES: [1, 2, 3]}
a = np.array


def fail(title, rows):
    out = []
    for r in rows:
        while len(r) > 380: out.append(r[:380]); r = "  " + r[380:]
        out.append(r)
    pytest.fail("\n".join([title] + out), pytrace=False)


def rate(y): return 0.2 if y == 2020 else 0.25


def want(entries, name, who, y):
    """The year's own entry, else the month that starts last in it, else the default."""
    e = entries.get(name, {}).get(who, {})
    if y in e: return float(e[y])
    m = [k for k in e if isinstance(k, str) and int(k[:4]) == y]
    return float(e[max(m)]) if m else float(system.variables[name].default_value)


def wrongs(sim, entries, people, units, years):
    bad = []
    for n in SIX:
        ids = units if n == BABIES else people
        for y in years:
            x = np.asarray(sim.calculate(n, y), dtype=float)
            for i, who in enumerate(ids):
                if abs(x[i] - want(entries, n, who, y)) > .01: bad.append((n[-10:], who, y, float(x[i]), want(entries, n, who, y)))
    for y in years:
        x = np.asarray(sim.calculate(C, y), dtype=float)
        for i, who in enumerate(people):
            w = max(want(entries, W, who, y), 0) * rate(y)
            if abs(x[i] - w) > .01: bad.append(("charge", who, y, float(x[i]), w))
    return bad


def draw(r, first, late):
    n = r.randint(2, 5); people = r.sample(range(1, 90), n)
    units, of = [], {}
    for p in people:
        if units and r.random() < .4: of[p] = units[-1]
        else: units.append(r.choice([u for u in range(100, 190) if u not in units])); of[p] = units[-1]
    homes = {}; hh = []
    for u in units:
        if hh and r.random() < .3: homes[u] = hh[-1]
        else: hh.append(r.choice([h for h in range(200, 290) if h not in hh])); homes[u] = hh[-1]
    entries = {}
    for name in r.sample(SIX, r.randint(2, 6)):
        ids = units if name == BABIES else people
        for k in r.sample(late, r.randint(1, 3)):
            for who in ids: entries.setdefault(name, {}).setdefault(who, {})[k] = r.choice(VAL[name])
    return people, units, of, homes, hh, entries


@pytest.mark.parametrize("seed", range(4))
def test_core(seed):
    r = random.Random(seed); tally = {}; first_bad = {}; errors = {}; checks = 0
    def note(kind, bad):
        t = tally.setdefault(kind, [0, 0]); t[0] += 1; t[1] += bool(bad)
        if bad: first_bad.setdefault(kind, str(bad[:3]))
    for g in range(22):
        first = r.choice([2020, 2023, 2026]); yrs = [first, first + 1, first + 2, first + 3, 2034]
        late = yrs + [f"{first+2}-05", f"{first+2}-09", f"{first}-03", f"{first+3}-01", "2035-04"]
        people, units, of, homes, hh, entries = draw(r, first, late); key = (lambda k: k) if r.random() < .5 else str
        f_units, f_hh = r.sample(units, len(units)), r.sample(hh, len(hh))
        d = {"person_id": {key(first): a(people)}, "person_benunit_id": {key(first): a([of[p] for p in people])}, "person_household_id": {key(first): a([homes[of[p]] for p in people])},
             "benunit_id": {key(first): a(f_units)}, "household_id": {key(first): a(f_hh)}, "household_weight": {key(first): np.ones(len(hh))}, "region": {key(first): a(["SCOTLAND"] * len(hh))},
             "council_tax": {key(first): np.zeros(len(hh))}, "rent": {key(first): np.zeros(len(hh))}, "tenure_type": {key(first): a(["OWNED_OUTRIGHT"] * len(hh))}, "age": {key(first): a([25] * len(people))}}
        order = {first: (people, f_units)}
        for y in yrs[1:]:
            if r.random() < .6:
                order[y] = (r.sample(people, len(people)), r.sample(units, len(units)))
                d["person_id"][key(y)] = a(order[y][0]); d["benunit_id"][key(y)] = a(order[y][1])
                if r.random() < .5: d["person_benunit_id"][key(y)] = a([of[p] for p in order[y][0]]); d["person_household_id"][key(y)] = a([homes[of[p]] for p in order[y][0]])
        for name, by in entries.items():
            ks = {k for e in by.values() for k in e}; ks = sorted(ks, key=str); r.shuffle(ks); d[name] = {}
            for k in ks:
                rows = order.get(int(str(k)[:4]), order[first])[1 if name == BABIES else 0]
                d[name][key(k)] = a([by[w][k] for w in rows])
        class D(Dataset):
            def __init__(self): pass
            def load_dataset(self): return d
        years = sorted(set(range(first, first + 5)) | {2034, 2035, 2036}); su = sorted(units)
        try:
            opts = r.choice([{}, {}, {"scenario": FLAT}, {"reform": {"gov.hmrc.income_tax.allowances.personal_allowance.amount": 10000}}])
            s = Simulation(dataset=D(), **opts); note("core " + ("flat" if "scenario" in opts else "reform" if opts else "plain"), wrongs(s, entries, people, su, years)); checks += 1
            if "reform" in opts: note("its baseline", wrongs(s.baseline, entries, people, su, years))
            fr = s.to_input_dataframe(); t = Simulation(dataset=fr); note("exported, reloaded", wrongs(t, entries, people, su, years))
            fr2 = t.to_input_dataframe(); same = set(fr.columns) == set(fr2.columns) and all(np.array_equal(fr[c].to_numpy(), fr2[c].to_numpy()) for c in fr.columns)
            note("second export the same", [] if same else [sorted(set(fr.columns) ^ set(fr2.columns))[:4]])
            t = Simulation(dataset=s.to_input_dataframe(include_computed_variables=True)); note("exported with results, reloaded", wrongs(t, entries, people, su, years))
            c = s.clone(); y = first + 1; new = [r.choice(VAL[W]) for _ in people]; c.set_input(W, y, a(new, dtype=float))
            e2 = {**entries, W: {p: {**entries.get(W, {}).get(p, {}), y: v} for p, v in zip(people, new)}}
            note("clone given a second withdrawal", wrongs(c, e2, people, su, years)); note("original after that", wrongs(s, entries, people, su, years))
            note("clone exported, reloaded", wrongs(Simulation(dataset=c.to_input_dataframe()), e2, people, su, years))
        except Exception as e: errors[f"{type(e).__name__} {str(e)[:120]}"] = errors.get(f"{type(e).__name__} {str(e)[:120]}", 0) + 1
    fail(f"TABLE core {seed}", [f"{k}: {v[1]} wrong of {v[0]} {first_bad.get(k, '')[:300]}" for k, v in tally.items()] + [f"errors {errors}"])


@pytest.mark.parametrize("seed", range(2))
def test_frames(seed):
    r = random.Random(200 + seed); tally = {}; first_bad = {}; errors = {}
    def note(kind, bad):
        t = tally.setdefault(kind, [0, 0]); t[0] += 1; t[1] += bool(bad)
        if bad: first_bad.setdefault(kind, str(bad[:3]))
    for g in range(30):
        first = r.choice([2018, 2023, 2026]); yrs = [first, first + 1, first + 2, first + 4, 2034]
        late = yrs + [f"{first+2}-05", f"{first+2}-09", f"{first}-03", f"{first+3}-01"]
        people, units, of, homes, hh, entries = draw(r, first, late); su = sorted(units)
        cols = {f"age__{first}": [25] * len(people), f"region__{first}": ["SCOTLAND"] * len(people), f"household_weight__{first}": [2.0] * len(people)}
        for name, by in entries.items():
            for k in {k for e in by.values() for k in e}: cols[f"{name}__{k}"] = [by[of[p] if name == BABIES else p][k] for p in people]
        items = list(cols.items()); r.shuffle(items)
        fr = pd.DataFrame({f"person_id__{first}": people, f"benunit_id__{first}": [of[p] for p in people], f"household_id__{first}": [homes[of[p]] for p in people], **dict(items)})
        if r.random() < .5: fr.attrs["policyengine_uk.data_year"] = first
        years = sorted(set(range(first, first + 6)) | {2034, 2036})
        try:
            s = Simulation(dataset=fr); note("frame", wrongs(s, entries, people, su, years))
            f1 = s.to_input_dataframe(); t = Simulation(dataset=f1); note("exported, reloaded", wrongs(t, entries, people, su, years))
            f2 = t.to_input_dataframe(); note("second export the same", [] if set(f1.columns) == set(f2.columns) and all(np.array_equal(f1[c].to_numpy(), f2[c].to_numpy()) for c in f1) else [sorted(set(f1.columns) ^ set(f2.columns))[:4]])
            note("exported with results, reloaded", wrongs(Simulation(dataset=s.to_input_dataframe(include_computed_variables=True)), entries, people, su, years))
            y = first + 3; new = [float(r.choice(VAL[W])) for _ in people]; s.set_input(W, y, a(new))
            e2 = {**entries, W: {p: {**entries.get(W, {}).get(p, {}), y: v} for p, v in zip(people, new)}}
            note("second withdrawal set later, exported, reloaded", wrongs(Simulation(dataset=s.to_input_dataframe()), e2, people, su, years))
            note("loaded from its own dataset", wrongs(Simulation(dataset=s.dataset), {n: {w: {k: v for k, v in e.items() if not isinstance(k, str) and k in s.dataset.years} for w, e in by.items()} for n, by in entries.items()}, people, su, years))
            s.subsample(n=50, seed=1); kept = [int(i) for i in s.calculate("person_id", first)]; ku = sorted({of[p] for p in kept}); note("subsample", wrongs(s, e2, kept, ku, years))
        except Exception as e: errors[f"{type(e).__name__} {str(e)[:120]}"] = errors.get(f"{type(e).__name__} {str(e)[:120]}", 0) + 1
    fail(f"TABLE frames {seed}", [f"{k}: {v[1]} wrong of {v[0]} {first_bad.get(k, '')[:300]}" for k, v in tally.items()] + [f"errors {errors}"])


def test_named():
    rows = []; Y = range(2025, 2036)
    def core(d, base=None):
        b = {"person_id": {2026: a([1, 2])}, "person_benunit_id": {2026: a([10, 20])}, "person_household_id": {2026: a([100, 200])}, "benunit_id": {2026: a([10, 20])}, "household_id": {2026: a([100, 200])},
             "household_weight": {2026: a([1.0, 1.0])}, "region": {2026: a(["SCOTLAND"] * 2)}, "age": {2026: a([25, 25])}, "council_tax": {2026: a([0.0, 0.0])}, "rent": {2026: a([0.0, 0.0])}, "tenure_type": {2026: a(["OWNED_OUTRIGHT"] * 2)}, **d}
        class D(Dataset):
            def __init__(self): pass
            def load_dataset(self): return b
        return Simulation(dataset=D())
    def go(name, d, v=C):
        try: s = core(d); rows.append(f"{name}: " + " ".join(f"{y}:{[int(round(float(z))) for z in np.asarray(s.calculate(v, y), dtype=float)]}" for y in Y if any(np.asarray(s.calculate(v, y), dtype=float) != float(system.variables[v].default_value))))
        except Exception as e: rows.append(f"{name}: {type(e).__name__} {str(e)[:200]}")
    S = {"person_id": {2026: a([1, 2]), 2028: a([2, 1])}, "benunit_id": {2026: a([10, 20]), 2028: a([20, 10])}}
    go("two years, rows swapped", {**S, W: {2026: a([20000.0, 0]), 2028: a([0.0, 8000])}})
    go("year and a month in it", {**S, W: {2028: a([0.0, 8000]), "2028-05": a([0.0, 4000])}}); go("month, then year", {**S, W: {"2028-05": a([0.0, 4000]), 2028: a([0.0, 8000])}})
    go("two months", {**S, W: {"2028-05": a([0.0, 4000]), "2028-09": a([0.0, 8000])}}); go("two months, January first", {**S, W: {"2028-01": a([0.0, 4000]), "2028-09": a([0.0, 8000])}})
    go("two years as one", {**S, W: {"year:2027:2": a([20000.0, 0])}}); go("scalar 2028", {**S, W: {2028: 8000.0}}); go("day 2028-05-10", {**S, W: {"2028-05-10": a([0.0, 8000])}})
    go("person 2 replaced by 9 in 2028", {"person_id": {2026: a([1, 2]), 2028: a([9, 1])}, W: {2028: a([4000.0, 8000])}}); go("the same, by month", {"person_id": {2026: a([1, 2]), 2028: a([9, 1])}, W: {"2028-05": a([4000.0, 8000])}})
    go("ids for May 2028 only", {"person_id": {2026: a([1, 2]), "2028-05": a([2, 1])}, W: {"2028-05": a([0.0, 8000])}}); go("ids for both, unlike", {"person_id": {2026: a([1, 2]), 2028: a([1, 2]), "2028-05": a([2, 1])}, W: {"2028-05": a([0.0, 8000])}})
    go("payroll tax by month, swapped", {**S, "employment_income": {2026: a([30000.0] * 2)}, "employment_income_tax_paid": {"2028-05": a([0.0, 500])}}, "employment_income_tax_paid")
    go("payroll tax 2026 and 2028", {**S, "employment_income_tax_paid": {2026: a([700.0, 0]), 2028: a([0.0, 500])}}, "employment_income_tax_paid")
    go("babies by month, swapped", {**S, BABIES: {"2028-05": a([1, 3])}}, BABIES); go("first year by month", {**S, W: {"2026-05": a([8000.0, 0])}})
    go("float ids", {"person_id": {2026: a([1.0, 2.0]), 2028: a([2.0, 1.0])}, W: {2028: a([0.0, 8000])}}); go("ids above 2**31", {"person_id": {2026: a([2**32 + 1, 1]), 2028: a([1, 2**32 + 1])}, W: {2028: a([0.0, 8000])}})
    # description's household and figures
    base = lambda p, b=None, **o: {"people": {"x": {"age": {2026: 25}, **p}, **o}, "benunits": {"u": {"members": ["x", *o], "would_claim_uc": {2026: True}, **(b or {})}}, "households": {"h": {"members": ["x", *o], "region": {2026: "SCOTLAND"}, "rent": {2026: 0}, "council_tax": {2026: 0}}}}
    tr = {"self_employment_income": {2026: 4000}, "hours_worked": {2026: 1900}, "employment_status": {2026: "FT_SELF_EMPLOYED"}}
    for name, sit in (("20,000 out", base({W: {2026: 20000}})), ("two of 20,000", base({W: {2026: 20000, 2027: 20000}})), ("pregnant 26", base({PREG: {2026: 26}})), ("food 28", base({FOOD: {2026: 28}})), ("trader pregnant", base({**tr, CONF: {2026: True}})), ("trader entered for 2027 too", base({**tr, CONF: {2026: True, 2027: True}})), ("pregnant 2026 and 2027", base({PREG: {2026: 26, 2027: 26}, FOOD: {2026: 28, 2027: 28}})), ("Jan 0, Dec 26", base({PREG: {"2026-01": 0, "2026-12": 26}}))):
        s = Simulation(situation=sit); rows.append(f"{name}: " + " ".join(f"{v[-12:]} {[round(float(s.calculate(v, y)[0]), 2) for y in (2026, 2027, 2028)]}" for v in (C, "best_start_pregnancy_and_baby_payment", "best_start_foods", "universal_credit", "household_net_income")))
    s = Simulation(situation={**base({}), "people": {"x": {"age": 25, W: 20000}}}); rows.append(f"no year given: {[float(s.calculate(C, y)[0]) for y in (2025, 2026)]}")
    from policyengine_uk.data.economic_assumptions import YEAR_SPECIFIC_INPUTS as YS
    plain = [n for n, v in system.variables.items() if v.is_input_variable()]; rows.append(f"plain inputs {len(plain)}; year-specific {len(YS)}, of them with a formula {len([n for n in YS if not system.variables[n].is_input_variable()])}")
    fail("TABLE named", rows)
