import itertools, sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from zz_side_lib import ROOT, main_tree, run

WORKER = r'''
import json, sys
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
assert policyengine_uk.__file__.startswith(sys.argv[3]), policyengine_uk.__file__
year, homes, person, unit = json.load(open(sys.argv[1]))
sit = {"people": {}, "benunits": {}, "households": {}}
for h, (people, inputs, home) in enumerate(homes):
    names = [f"p{h}_{i}" for i in range(len(people))]
    for n, p in zip(names, people): sit["people"][n] = {k: {year: v} for k, v in p.items()}
    sit["benunits"][f"b{h}"] = {"members": names, **{k: {year: v} for k, v in inputs.items()}}
    sit["households"][f"h{h}"] = {"members": names, **{k: {year: v} for k, v in home.items()}}
sim = Simulation(situation=sit)
out = {}
for v in person: out[v] = np.asarray(sim.calculate(v, year), dtype=float).reshape(len(homes), 2).round(2).tolist()
for v in unit: out[v] = np.asarray(sim.calculate(v, year, map_to="benunit"), dtype=float).round(2).tolist()
json.dump(out, open(sys.argv[2], "w"))
'''
PERSON = ["is_on_income_related_esa", "is_on_income_based_jsa", "has_own_esa_award", "maintenance_loan", "bursary_fund_16_to_19_receives_uc_or_esa_in_own_right"]
UNIT = ["housing_benefit", "esa_income", "jsa_income", "council_tax_reduction", "winter_heating_payment", "winter_fuel_allowance", "universal_credit", "income_support", "pension_credit",
        "housing_benefit_non_dep_deductions", "housing_benefit_claimant_has_limited_capability_for_work", "council_tax_reduction_applicant_has_limited_capability_for_work", "household_net_income"]
CAP = {2017: 20000, 2025: 22020}
WORK = {"none": (None, None), "A20": ("w20", None), "B20": (None, "w20"), "A10": ("w10", None), "B10": (None, "w10"), "A24": ("w24", None), "B24": (None, "w24")}
JOBS = {None: {}, "w20": dict(weekly_hours=20, employment_income=10400), "w10": dict(weekly_hours=10, employment_income=3000), "w24": dict(weekly_hours=24, employment_income=12480)}

def grid(year, award):
    amount = 4800
    for ages, work, contrib, comp, entry, region in itertools.product(
        [(45, 42), (42, 45), (69, 54), (54, 69)], WORK, (None, 0, 1) if award == "esa" else (None,),
        itertools.product((None, True, False), repeat=2) if award == "esa" else [(None, None)],
        ("couple", "A", "B", "both"), ("NORTH_EAST", "SCOTLAND")):
        if contrib is not None and ages[contrib] > 66: continue
        people = [dict(age=a, is_claimant_or_partner=True, is_benunit_head=i == 0, **JOBS[WORK[work][i]]) for i, a in enumerate(ages)]
        if contrib is not None: people[contrib]["esa_contrib"] = 2600
        for i in (0, 1):
            if comp[i] is not None: people[i]["esa_includes_support_component"] = comp[i]
        inputs = dict(would_claim_uc=False, housing_benefit_pre_benefit_cap=19000, would_claim_housing_benefit=True)
        name = f"{award}_income"
        if entry == "couple": inputs[name] = amount
        if entry in ("A", "both"): people[0][name + "_reported"] = amount * (.75 if entry == "both" else 1)
        if entry in ("B", "both"): people[1][name + "_reported"] = amount * (.25 if entry == "both" else 1)
        yield (ages, work, contrib, comp, entry, region), (people, inputs, dict(region=region, council_tax=1500, rent=19000))

def compute(year, award):
    keys, homes = zip(*grid(year, award))
    with ThreadPoolExecutor(2) as pool:
        new, old = pool.map(lambda t: run(t, WORKER, [year, homes, PERSON, UNIT]), (ROOT, main_tree()))
    return keys, new, old

def holders(ages, work):
    """Members who could be the claimant by law: under pension age, no barred work, other member under 24 hours."""
    j = WORK[work]
    return [i for i in (0, 1) if ages[i] < 66 and j[i] not in ("w20", "w24") and j[1 - i] != "w24"]

def report(lines):
    raise AssertionError("\n" + "\n".join(lines))

@pytest.mark.parametrize("year", [2017, 2025])
def test_esa(year):
    keys, new, old = compute(year, "esa")
    lines = [f"ESA {year} homes {len(keys)}"]
    tally = defaultdict(Counter); ex = {}; moved = Counter()
    for h, (ages, work, contrib, comp, entry, region) in enumerate(keys):
        for v in PERSON + UNIT:
            if new[v][h] != old[v][h]: moved[entry, v] += 1
        if contrib is not None and WORK[work][contrib] in ("w20", "w24"): continue  # false entry: barred from their own ESA
        H = holders(ages, work); esa = new["esa_income"][h]
        assert esa == old["esa_income"][h]
        if not H or esa == 0: continue
        reported = [i for i in (0, 1) if entry in ("both", "AB"[i])]
        own = [i for i in H if i in reported] or H
        hb = {}
        for i in own:
            has = lambda k: comp[k] is not False
            exempt = has(i) or (contrib is not None and has(contrib))
            total = 19000 + esa + (2600 if contrib is not None else 0)
            hb[i] = 19000 if exempt else round(19000 - max(0, total - CAP[year]), 2)
        a, b = old["housing_benefit"][h], new["housing_benefit"][h]
        near = lambda x: [i for i in own if abs(hb[i] - x) < 1]
        said = [i for i in own if comp[i] is True and contrib != i and comp[1 - i] is False]
        kind = "one lawful claimant" if len(own) == 1 else ("two lawful, component stated only for one without contributory" if said else "two lawful")
        ok = (lambda x: abs(hb[said[0]] - x) < 1) if said else (lambda x: len(near(x)) == len(own))
        some = lambda x: bool(near(x))
        s = (entry, kind, "stated" if None not in comp else "part stated" if comp != (None, None) else "unstated", contrib is not None, f"main {'right' if ok(a) else 'one reading' if some(a) else 'WRONG'}", f"now {'right' if ok(b) else 'one reading' if some(b) else 'WRONG'}", "same" if abs(a - b) < 1 else "moves")
        tally[s]["n"] += 1; ex.setdefault(s, (ages, work, contrib, comp, region, a, b, hb))
    for s, c in sorted(tally.items(), key=str):
        if s[-1] == "moves" or "WRONG" in s[5] or "one reading" in s[5]: lines.append(f"{c['n']} {s} e.g. {ex[s]}")
    lines.append("still right " + str(sum(c["n"] for s, c in tally.items() if s[5] == "now right" and s[-1] == "same")))
    lines.append("moved " + str(dict(moved)))
    report(lines)

@pytest.mark.parametrize("year", [2017, 2025])
def test_jsa(year):
    keys, new, old = compute(year, "jsa")
    lines = [f"JSA {year} homes {len(keys)}"]; t = Counter(); ex = {}; moved = Counter()
    for h, (ages, work, _, _, entry, region) in enumerate(keys):
        for v in PERSON + UNIT:
            if new[v][h] != old[v][h]: moved[entry, v] += 1
        H = holders(ages, work); v = "is_on_income_based_jsa"
        a, b = old[v][h], new[v][h]
        if not new["jsa_income"][h]: t[entry, "no award", a == b] += 1; continue
        good = lambda x: sum(x) == 1 and x.index(1) in H
        s = (entry, "lawful claimant exists" if H else "none lawful", good(a), good(b), a == b); t[s] += 1; ex.setdefault(s, (ages, work, a, b))
    lines += [f"{n} {s} {ex.get(s)}" for s, n in sorted(t.items(), key=str)] + ["moved " + str(dict(moved))]
    report(lines)

CASES = [  # A 69, B 54
 ("unstated, entered", {}, {}, dict(esa_income=4800)), ("B false", {}, dict(esa_includes_support_component=False), dict(esa_income=4800)),
 ("B true", {}, dict(esa_includes_support_component=True), dict(esa_income=4800)), ("B reports, unstated", {}, dict(esa_income_reported=4800), {}),
 ("B reports, false", {}, dict(esa_income_reported=4800, esa_includes_support_component=False), {}),
]
def test_open_row():
    homes = [([dict(age=69, **a), dict(age=54, **b)], dict(would_claim_uc=False, housing_benefit_pre_benefit_cap=19000, would_claim_housing_benefit=True, **u), dict(region="NORTH_EAST")) for _, a, b, u in CASES]
    # Two under pension age: A 45 has the component and the top-up, B 42 has contributory ESA without it.
    for a, b, u in [({}, {}, dict(esa_income=4800)), (dict(esa_income_reported=4800), {}, {})]:
        homes.append(([dict(age=45, esa_includes_support_component=True, **a), dict(age=42, esa_contrib=2600, esa_includes_support_component=False, **b)], dict(would_claim_uc=False, housing_benefit_pre_benefit_cap=19000, would_claim_housing_benefit=True, **u), dict(region="NORTH_EAST")))
    names = [c[0] for c in CASES] + ["45+42 contributory, entered", "45 reports, 42 contributory"]
    lines = []
    for year in (2016, 2019, 2023, 2024, 2025):
        new, old = (run(t, WORKER, [year, homes, PERSON[:3], ["housing_benefit", "esa_income", "household_net_income"]]) for t in (ROOT, main_tree()))
        for h, n in enumerate(names): lines.append(f"{year} {n}: main {old['housing_benefit'][h]} now {new['housing_benefit'][h]} esa {new['esa_income'][h]} own award {old['has_own_esa_award'][h]} {new['has_own_esa_award'][h]} on {old['is_on_income_related_esa'][h]} {new['is_on_income_related_esa'][h]}")
    report(lines)
