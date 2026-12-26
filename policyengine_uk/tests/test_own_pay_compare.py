"""Throwaway: made-up homes, main's formulas against the repair and against the law."""
import hashlib, importlib.util, json, pathlib, random
from collections import Counter
import numpy as np, pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

HERE = pathlib.Path(__file__).parent
G3 = ["adult_dependants_grant", "parents_learning_allowance", "childcare_grant"]
LOAN = ["maintenance_loan_household_income", "maintenance_loan_sponsor_income"]
def load(which, name):
    spec = importlib.util.spec_from_file_location(f"{which}_{name}", HERE / f"{which}_{name}.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return getattr(m, name)
class MainRule(Reform):
    def apply(self):
        for n in LOAN + [f"{g}_household_income" for g in G3]: self.update_variable(load("main", n))
class FirstRule(Reform):
    """The version that the checker read: the loan and the travel grant must stay as they were there."""
    def apply(self):
        for n in LOAN: self.update_variable(load("first", n))
        for n in [f"{g}_household_income" for g in G3]: self.update_variable(load("main", n))

REGIONS = ["NORTH_WEST", "LONDON", "SOUTH_EAST", "YORKSHIRE", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
SAME = [f"{g}_household_income" for g in G3] + [f"{g}_eligible" for g in G3] + G3
LIMITS = [15_835.98, 18_957.98, 20_107.23, 28_914.47]
def money(r, hi): return round(r.choice([0, r.uniform(1, hi), r.uniform(1, hi)]), 2)
def adult(r, age, study=False, top=60_000):
    p = {"age": age, "in_HE": study, "employment_income": money(r, 15_000 if study else top)}
    x = r.random()
    if x < .12: p["self_employment_income"] = money(r, 20_000)
    elif x < .2: p["trading_loss"] = money(r, 15_000)
    elif x < .27: p["statutory_sick_pay"] = money(r, 2_000)
    elif x < .33: p["benefits_in_kind"] = money(r, 5_000)
    if r.random() < .35: p["savings_interest_income"] = money(r, 6_000)
    if r.random() < .12: p["dividend_income"] = money(r, 9_000)
    if r.random() < .12: p["property_income"] = money(r, 9_000)
    if r.random() < .25 and p["employment_income"]: p["employee_pension_contributions"] = round(p["employment_income"] * .06, 2)
    if r.random() < .1 and p["employment_income"]: p["employment_expenses"] = round(r.uniform(1, 900), 2)
    if r.random() < .08 and p["employment_income"]: p["gift_aid"] = round(r.uniform(1, 400), 2)
    if age >= 66: p.update(state_pension_reported=8_000, private_pension_income=money(r, 15_000), employment_income=0)
    if study:
        p["childcare_grant_full_time_student"] = r.random() < .9
        if r.random() < .4: p.update(travel_grant_abroad_placement=True, travel_grant_eligible_expenses=round(r.uniform(300, 4_000), 2))
    return p
def child(r): return {"age": r.randint(0, 14), "childcare_expenses": money(r, 9_000), "employment_income": 0}
def kids(r): return [child(r) for _ in range(r.randint(1, 3))]
S = lambda r, lo=18, hi=24: adult(r, r.randint(lo, hi), True)
P = lambda r: adult(r, r.randint(41, 52))
def older(r): return adult(r, r.randint(25, 62), True)
def mate(r, lo=25, hi=60): return adult(r, r.randint(lo, hi), top=r.choice([15_000, 22_000, 60_000]))
def parent(p): return {**p, "is_parent": True}
def edge(r):
    """The couple's income lands on one of the three grants' limits, or a penny either side."""
    pay = round(r.uniform(1_000, 14_000), 2); total = r.choice(LIMITS) + r.choice([-.01, 0, .01])
    s = {"age": r.randint(25, 50), "in_HE": True, "employment_income": pay, "childcare_grant_full_time_student": True}
    return [[parent(s), parent({"age": 40, "in_HE": False, "private_pension_income": round(total - pay, 2)}), *kids(r)]]
def pensioner(r): return [[older(r), adult(r, r.randint(66, 75))]]
def loss(r):
    p = mate(r); p["trading_loss"] = money(r, 20_000); p.pop("self_employment_income", 0)
    return [[older(r), p]]
COUPLES = {
    "student 25+ and partner": (14, lambda r: [[older(r), mate(r)]]),
    "student under 25 and partner": (8, lambda r: [[S(r), mate(r, 18, 24)]]),
    "couple with children": (20, lambda r: [[parent(older(r)), parent(mate(r)), *kids(r)]]),
    "two students in a couple": (7, lambda r: [[older(r), older(r)]]),
    "partner is a pensioner": (5, pensioner),
    "partner with a trading loss": (4, loss),
    "at a grant's limit": (7, edge),
}
OTHERS = {
    "student alone": (6, lambda r: [[r.choice([S, older])(r)]]),
    "parents, own family": (12, lambda r: [[P(r), P(r)][: r.randint(1, 2)], [S(r)]]),
    "in one parent's family": (10, lambda r: [[P(r), S(r, 18, 19)]]),
    "in two parents' family": (10, lambda r: [[P(r), P(r), S(r, 18, 19)]]),
    "lone parent": (9, lambda r: [[parent(older(r)), *kids(r)]]),
    "couple and second family": (7, lambda r: [[P(r), P(r), child(r)], [older(r), mate(r)]]),
    "parent and grown child": (6, lambda r: [[P(r)], [S(r)], [adult(r, r.randint(20, 28))]]),
    "no student": (5, lambda r: r.choice([[[adult(r, 70), adult(r, 68)]], [[P(r), P(r), *kids(r)], [adult(r, 22)]], [[adult(r, 30)], [adult(r, 33)]]])),
}
KINDS = {**COUPLES, **OTHERS}
ENTERED = {"assessed income entered": (5, lambda r: [[older(r), mate(r)]])}
def build(kinds, year):
    r = random.Random(f"own pay again {sorted(kinds)} {year}")
    people, bus, homes, about, h = {}, {}, {}, [], 0
    for kind, (count, make) in kinds.items():
        for _ in range(count):
            region = r.choice(REGIONS); members = []
            for f, family in enumerate(make(r)):
                names = []
                for n, p in enumerate(family):
                    name = f"p{h}_{f}_{n}"; names.append(name)
                    people[name] = {k: {year: v} for k, v in {**p, "is_household_head": f == n == 0}.items()}
                    if kinds is ENTERED: people[name][LOAN[0]] = {year: round(r.uniform(0, 45_000), 2)}
                    about.append((h, f, kind, region, p))
                bus[f"b{h}_{f}"] = {"members": names, "would_claim_uc": {year: r.random() < .3}, "would_claim_tfc": {year: r.random() < .3}}
                members += names
            homes[f"h{h}"] = {"members": members, "region": {year: region}, "rent": {year: r.choice([0, 7_000])}}
            h += 1
    return {"people": people, "benunits": bus, "households": homes}, about, h

def lawful(sim, year, about):
    """Each student's household income under Sch 4 paras 3 to 6, from the model's total
    income before losses, less pension contributions, and £1,130 for each child."""
    get = lambda v: np.asarray(sim.calculate(v, year), dtype=float)
    total, pay = get("net_income_before_trade_loss_relief"), get("taxable_employment_income") - get("employment_benefits") - get("benefits_in_kind")
    pension = get("employee_pension_contributions")
    whole, own = np.maximum(0, total - pension), np.maximum(0, total - pay - pension)
    out = np.zeros(len(about))
    for i, (h, f, kind, _, p) in enumerate(about):
        if not p.get("in_HE"): continue
        home = [(j, a) for j, a in enumerate(about) if a[0] == h]
        young = p["age"] < 25 and not p.get("is_parent") and "couple" not in kind and "partner" not in kind
        if kind in ("parents, own family", "in one parent's family", "in two parents' family", "parent and grown child"): others = [j for j, a in home if a[1] == 0 and j != i]; assert young
        else: others = [j for j, a in home if a[1] == f and j != i]
        children = sum(about[j][4]["age"] < 15 for j in others)
        out[i] = max(0, own[i] + whole[others].sum() - 1_130 * children)
    return out

EXTRA = {2016: 0, 2021: 0, 2025: 0, 2029: 0}
def run(kinds, year, out):
    situation, about, homes = build(kinds, year)
    new = Simulation(situation=situation); old = Simulation(situation=situation, reform=MainRule); first = Simulation(situation=situation, reform=FirstRule)
    get = lambda s, v: np.asarray(s.calculate(v, year))
    out["homes"] += homes; out["couples"] += sum(c for k, (c, _) in kinds.items() if k in COUPLES)
    for v in SAME:
        a, b = get(old, v), get(new, v)
        if not np.array_equal(a, b): out["GRANT MOVED"].append((year, v, int((a != b).sum())))
        if v in G3: out["paid"][v[:5]] += int((a > 0).sum())
    for v in ["maintenance_loan", "travel_grant"] + LOAN:
        if not np.array_equal(get(first, v), get(new, v)): out["NOT AS CHECKED"].append((year, v))
    works = np.array([bool(p.get("in_HE")) and get(new, "employment_income")[i] > 0 for i, (*_, p) in enumerate(about)])
    # what the first version would have moved, to show that these homes would catch it
    for g in G3:
        limit_income, limit = get(new, LOAN[0]), {"a": 15_835.98, "p": 18_957.98, "c": 20_107.23}[g[0]]
        out["would move"][g[:5]] += int(((get(old, g + "_household_income") >= limit) & (limit_income < limit) & works).sum())
    if kinds is not ENTERED:
        s = {k: v for k, v in situation.items()}; law_income = lawful(new, year, about)
        s["people"] = {n: {**v, LOAN[0]: {year: float(x)}} for (n, v), x in zip(situation["people"].items(), law_income)}
        law = Simulation(situation=s)
    for v in ["maintenance_loan", "travel_grant"]:
        a, b = get(old, v).astype(float), get(new, v).astype(float); d = np.round(b - a, 2); moved = d != 0
        if (moved & ~works).any() or (d < 0).any() or (kinds is ENTERED and moved.any()): out["bad"].append((year, v))
        for i in np.flatnonzero(moved):
            out[v][about[i][2]] += 1; out[v + " range"] = [min(out[v + " range"][0], d[i]), max(out[v + " range"][1], d[i])]; out["years " + v[0]][year] += 1; out["nation"][about[i][3]] += 1
        if kinds is not ENTERED:
            c = get(law, v).astype(float); further = np.abs(b - c) > np.abs(a - c) + 1.01
            hit = np.flatnonzero(further & moved)
            loss_in = [any(q[0] == about[i][0] and q[4].get("trading_loss", 0) and q[4] is not about[i][4] for q in about) for i in hit]
            out["further"][f"{v[0]} loss"] += sum(loss_in); out["further"][f"{v[0]} other"] += len(hit) - sum(loss_in)
            out["closer"][v[0]] += int((moved & (np.abs(b - c) < np.abs(a - c))).sum()); out["at law"][v[0]] += int((moved & (np.abs(b - c) < 1.01)).sum())
            for i, l in zip(hit, loss_in):
                if len(out["eg"]) < 3 and not l or len(out["eg"]) < 1: out["eg"].append((year, v, about[i][2], a[i], b[i], c[i], round(float(law_income[i])), round(float(get(old, LOAN[0])[i])), round(float(get(new, LOAN[0])[i]))))
    inc = get(new, LOAN[0]) != get(old, LOAN[0]); out["assessed"] += int(inc.sum())
    if (inc & ~works).any(): out["bad"].append((year, "assessed"))
    dh = get(new, "household_net_income").astype(float) - get(old, "household_net_income")
    dt = np.bincount([a[0] for a in about], get(new, "travel_grant").astype(float) - get(old, "travel_grant"))
    out["net income homes"] += int((np.round(dh, 2) != 0).sum())
    if np.abs(dh - dt).max() > .05: out["bad"].append((year, "net income"))
    if year in EXTRA and kinds is not ENTERED:
        names = set()
        for name, variable in new.tax_benefit_system.variables.items():
            if str(variable.definition_period) != "year": continue
            try: a, b = get(old, name), get(new, name)
            except Exception: continue
            out["swept"] += 1
            if a.dtype.kind in "fiub":
                if not np.array_equal(a, b, equal_nan=a.dtype.kind == "f"): names.add(name)
            elif (a.astype(str) != b.astype(str)).any(): names.add(name)
        out["names"] |= names

@pytest.mark.parametrize("start", range(4))
def test_report(start):
    out = {k: 0 for k in ("homes", "couples", "assessed", "net income homes", "swept")}
    out.update({k: [] for k in ("GRANT MOVED", "NOT AS CHECKED", "bad", "eg")})
    out.update({k: Counter() for k in ("paid", "would move", "maintenance_loan", "travel_grant", "years m", "years t", "nation", "further", "closer", "at law")})
    out.update({"maintenance_loan range": [1e9, -1e9], "travel_grant range": [1e9, -1e9], "names": set()})
    for year in range(2015 + start, 2031, 4):
        run(KINDS, year, out); run(ENTERED, year, out)
    out["names"] = sorted(out["names"])
    text = json.dumps(out, default=lambda x: round(float(x), 2), separators=(",", ":"))
    pytest.fail("\n".join(f"@{start}|" + text[i : i + 370] for i in range(0, len(text), 370)), pytrace=False)

def test_probe():
    """Single households, for the description."""
    out = []
    def one(label, year, student, partner, names):
        s = {"people": {"s": {"age": {year: 30}, "in_HE": {year: True}, **{k: {year: v} for k, v in student.items()}}, "p": {"age": {year: 32}, "in_HE": {year: False}, **{k: {year: v} for k, v in partner.items()}}},
             "benunits": {"b": {"members": ["s", "p"], "would_claim_uc": {year: False}}}, "households": {"h": {"members": ["s", "p"], "region": {year: "NORTH_WEST"}}}}
        for rule, sim in (("main", Simulation(situation=s, reform=MainRule)), ("now", Simulation(situation=s))):
            out.append(f"{label} {rule} " + " ".join(f"{n[:22]}={float(np.asarray(sim.calculate(n, year))[0]):.2f}" for n in names))
    L = [LOAN[0], "maintenance_loan", "household_net_income"]
    one("issue", 2024, {"employment_income": 2_105}, {"employment_income": 25_000}, L)
    one("issue15", 2024, {"employment_income": 15_000}, {"employment_income": 25_000}, L)
    one("loss", 2024, {"employment_income": 8_000}, {"employment_income": 45_000, "trading_loss": 10_000}, L)
    one("noloss", 2024, {"employment_income": 0}, {"employment_income": 45_000}, L)
    one("adg", 2025, {"employment_income": 8_000}, {"employment_income": 10_000}, [LOAN[0], G3[0] + "_household_income", G3[0], "maintenance_loan", "household_net_income"])
    one("adg0", 2025, {}, {"employment_income": 15_000}, [LOAN[0], G3[0]])
    travel = {"employment_income": 9_000, "travel_grant_abroad_placement": True, "travel_grant_eligible_expenses": 1_000}
    one("travel", 2025, travel, {"employment_income": 39_796}, [LOAN[0], "travel_grant", "maintenance_loan", "household_net_income"])
    pytest.fail("\n".join("@p|" + x for x in out), pytrace=False)
