"""Throwaway: a comparison of main, a change and the law on made-up homes. Prints and fails."""
import hashlib, importlib.util, json, pathlib, random
from collections import Counter
import numpy as np, pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

HERE = pathlib.Path(__file__).parent
G3 = ["adult_dependants_grant", "parents_learning_allowance", "childcare_grant"]
L0, L1 = "maintenance_loan_household_income", "maintenance_loan_sponsor_income"
def load(which, name):
    spec = importlib.util.spec_from_file_location(f"{which}_{name}", HERE / f"{which}_{name}.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return getattr(m, name)
class MainRule(Reform):
    def apply(self):
        for n in [L0, L1] + [f"{g}_household_income" for g in G3]: self.update_variable(load("main", n))
ON_MAIN = not (HERE / "test_maintenance_loan_own_pay.py").exists()
GRANTS = [f"{g}_household_income" for g in G3] + [f"{g}_eligible" for g in G3] + G3
AWARDS = ["maintenance_loan", "travel_grant"]
REGIONS = ["NORTH_WEST", "LONDON", "SOUTH_EAST", "EAST_MIDLANDS", "NORTH_WEST", "LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
LIMITS = [15_835.98, 18_957.98, 20_107.23, 28_914.47, 25_000.00, 39_796.00, 42_875.00]

def m(r, lo, hi): return round(r.uniform(lo, hi), 2)
def extras(r, p):
    x = r.random()
    if x < .3: p["savings_interest_income"] = m(r, 1, 7_000)
    if .2 < x < .4: p["dividend_income"] = m(r, 1, 9_000)
    if .4 < x < .5: p["property_income"] = m(r, 1_001, 12_000)
    if .5 < x < .55: p["statutory_sick_pay"] = m(r, 1, 3_000)
    if .55 < x < .6: p["benefits_in_kind"] = m(r, 1, 5_000)
    if .6 < x < .65: p["self_employment_income"] = m(r, 1, 20_000)
    if .65 < x < .75: p["employee_pension_contributions"] = m(r, 100, 3_000)
    if .75 < x < .8: p["employment_expenses"] = m(r, 1, 900)
    if .8 < x < .85: p["payroll_giving"] = m(r, 1, 300)
    return p
def stu(r, lo, hi, **k):
    pay = r.choice([0, m(r, 1, 6_000), m(r, 6_000, 16_000), m(r, 6_000, 16_000), m(r, 16_000, 40_000)])
    p = extras(r, {"age": r.randint(lo, hi), "in_HE": True, "employment_income": pay, "childcare_grant_full_time_student": True, **k})
    if r.random() < .5: p.update(travel_grant_abroad_placement=True, travel_grant_eligible_expenses=m(r, 304, 4_000))
    return p
def grown(r, lo, hi, top=60_000, **k): return extras(r, {"age": r.randint(lo, hi), "in_HE": False, "employment_income": r.choice([0, m(r, 1, 20_000), m(r, 1, top), m(r, 20_000, top)]), **k})
def kids(r, n): return [{"age": r.randint(0, 14), "childcare_expenses": m(r, 0, 9_000), "employment_income": 0} for _ in range(n)]
def par(p): return {**p, "is_parent": True}
# every kind returns (families, index of the student (family, place), people whose income the law adds)
def couple(r): return [[stu(r, 25, 60), grown(r, 20, 64)]], (0, 0), [(0, 1)]
def couple_kids(r): return [[par(stu(r, 21, 50)), par(grown(r, 22, 55)), *kids(r, r.randint(1, 3))]], (0, 0), [(0, 1)]
def partner_first(r): return [[grown(r, 26, 64), stu(r, 25, 60)]], (0, 1), [(0, 0)]
def pensioner(r): return [[stu(r, 40, 70), {"age": r.randint(67, 80), "in_HE": False, "state_pension_reported": 9_000, "private_pension_income": m(r, 0, 30_000), "employment_income": 0}]], (0, 0), [(0, 1)]
def edge(r):
    pay = m(r, 500, 15_000); total = round(r.choice(LIMITS) + r.choice([-.01, 0, .01]), 2); alone = r.random() < .5
    s = {"age": 33, "in_HE": True, "employment_income": pay, "childcare_grant_full_time_student": True, "travel_grant_abroad_placement": True, "travel_grant_eligible_expenses": 2_000}
    return [[par(s), par({"age": 40, "in_HE": False, "employment_income": 0, "private_pension_income": round(total if alone else max(0, total - pay), 2)}), *kids(r, r.randint(1, 2))]], (0, 0), [(0, 1)]
def two_students(r): return [[stu(r, 25, 45), stu(r, 25, 45)]], (0, 0), [(0, 1)]
def second_family(r): return [[grown(r, 30, 60), grown(r, 30, 60), *kids(r, 1)], [stu(r, 25, 60), grown(r, 25, 60)]], (1, 0), [(1, 1)]
def loss(r): return [[stu(r, 25, 60), {"age": 45, "in_HE": False, "employment_income": m(r, 15_000, 60_000), "trading_loss": m(r, 500, 25_000)}]], (0, 0), [(0, 1)]
def old_loss(r): return [[stu(r, 25, 60), {"age": 45, "in_HE": False, "self_employment_income": m(r, 20_000, 60_000), "loss_relief": m(r, 500, 15_000), "employment_income": 0}]], (0, 0), [(0, 1)]
def own_loss(r): return [[{**stu(r, 25, 60), "trading_loss": m(r, 500, 25_000)}, grown(r, 25, 60)]], (0, 0), [(0, 1)]
def alone(r): return [[stu(r, 25, 60)]], (0, 0), []
def lone(r): return [[par(stu(r, 20, 50)), *kids(r, r.randint(1, 2))]], (0, 0), []
def home(lo, hi, own, n):
    def make(r):
        s = stu(r, 18, 22 if own else 19); ps = [grown(r, s["age"] + lo, s["age"] + hi) for _ in range(n)]
        return ([ps, [s]], (1, 0), [(0, i) for i in range(n)]) if own else ([[*ps, s]], (0, n), [(0, i) for i in range(n)])
    return make
def parent_loss(r):
    s = stu(r, 18, 22); a = {"age": s["age"] + 28, "in_HE": False, "employment_income": m(r, 15_000, 60_000), "trading_loss": m(r, 500, 25_000)}
    return [[a, grown(r, s["age"] + 20, s["age"] + 30)], [s]], (1, 0), [(0, 0), (0, 1)]
def sibling(r):
    s = stu(r, 18, 22); return [[grown(r, 41, 52)], [s], [grown(r, 23, 28)]], (1, 0), [(0, 0)]
def student_parent(r):
    s = stu(r, 18, 22); return [[{**grown(r, 41, 52), "in_HE": True}, grown(r, 41, 52)], [s]], (1, 0), [(0, 0), (0, 1)]
def nobody(r): return [[grown(r, 25, 60), grown(r, 25, 60), *kids(r, 1)], [grown(r, 25, 60)]], None, []
COUPLES = {"couple": (18, couple), "couple with children": (16, couple_kids), "partner listed first": (6, partner_first), "partner is a pensioner": (6, pensioner), "on a limit": (10, edge), "two students": (4, two_students), "second family": (5, second_family), "partner's loss": (5, loss), "partner's earlier loss": (4, old_loss), "own loss": (4, own_loss)}
OTHERS = {"alone": (8, alone), "lone parent": (8, lone), "parents 17-35 older": (12, home(17, 35, True, 2)), "one parent 17-35 older": (8, home(17, 35, True, 1)), "parents 36-45 older": (8, home(36, 45, True, 2)), "in family 17-35": (10, home(17, 35, False, 1)), "in family of two": (6, home(17, 35, False, 2)), "parent's loss": (5, parent_loss), "sibling": (5, sibling), "a parent studies": (4, student_parent), "no student": (4, nobody)}
KINDS = {**COUPLES, **OTHERS}

def build(year):
    r = random.Random(f"second check {year}"); people, bus, homes, about, cases, h = {}, {}, {}, [], [], 0
    for kind, (count, make) in KINDS.items():
        for _ in range(count):
            fams, who, others = make(r); names = {}
            for f, fam in enumerate(fams):
                for n, p in enumerate(fam):
                    names[f, n] = len(about); about.append((h, f, kind, p))
                    people[f"p{h}_{f}_{n}"] = {k: {year: v} for k, v in {**p, "is_household_head": f == n == 0}.items()}
                bus[f"b{h}_{f}"] = {"members": [f"p{h}_{f}_{n}" for n in range(len(fam))], "would_claim_uc": {year: r.random() < .25}, "would_claim_tfc": {year: r.random() < .25}}
            homes[f"h{h}"] = {"members": [f"p{h}_{f}_{n}" for f, fam in enumerate(fams) for n in range(len(fam))], "region": {year: r.choice(REGIONS)}}
            if r.random() < .3: homes[f"h{h}"]["tenure_type"] = {year: r.choice(["RENT_PRIVATELY", "OWNED_OUTRIGHT", "RENT_FROM_COUNCIL"])}
            if who:
                children = sum(q["age"] < 15 for q in fams[who[0]])
                cases.append((names[who], [names[o] for o in others], children, kind))
                if kind == "two students": cases.append((names[0, 1], [names[0, 0]], 0, kind))
            h += 1
    return {"people": people, "benunits": bus, "households": homes}, about, cases, h

def sha(a): return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()[:10]

def one_year(year, out):
    situation, about, cases, h = build(year)
    get = lambda s, v: np.asarray(s.calculate(v, year))
    old = Simulation(situation=situation) if ON_MAIN else Simulation(situation=situation, reform=MainRule)
    join = lambda s, names: np.concatenate([get(s, v).astype(np.float64) for v in names])
    out["d3m"] += sha(join(old, GRANTS)); out["dLm"] += sha(join(old, AWARDS + [L0])); out["homes"] += h
    if ON_MAIN: return
    new = Simulation(situation=situation)
    out["d3n"] += sha(join(new, GRANTS)); out["dLn"] += sha(join(new, AWARDS + [L0]))
    out["GRANTS MOVED"] += [(year, v) for v in GRANTS if not np.array_equal(get(old, v), get(new, v))]
    out["paid"].update({g[:5]: int((get(new, g) > 0).sum()) for g in G3})
    t = lambda v: get(new, v).astype(float)
    step1 = t("net_income_before_trade_loss_relief") + np.minimum(t("loss_relief"), t("self_employment_income"))
    pension = t("employee_pension_contributions")
    pay = np.maximum(0, t("taxable_employment_income") - t("employment_benefits") - t("benefits_in_kind"))
    law_income = np.zeros(len(about)); others_of = {}
    for i, others, children, kind in cases:
        others_of[i] = others
        law_income[i] = max(0, max(0, step1[i] - pay[i] - pension[i]) + sum(max(0, step1[j] - pension[j]) for j in others) - 1_130 * children)
    law = Simulation(situation={**situation, "people": {n: {**v, L0: {year: float(x)}} for (n, v), x in zip(situation["people"].items(), law_income)}})
    o0, n0 = get(old, L0).astype(float), get(new, L0).astype(float); net = t("net_income")
    for v in AWARDS:
        a, b, c = (get(x, v).astype(float) for x in (old, new, law)); z = v[0]
        for i in np.flatnonzero(np.round(b - a, 2) != 0):
            p, kind = about[i][3], about[i][2]; out["moved " + z][kind] += 1
            if b[i] < a[i] or not p.get("in_HE") or not p["employment_income"]: out["BAD"].append((year, v, kind))
            if i not in others_of: out["not cases"] += 1; continue
            out["at law"][z] += int(abs(b[i] - c[i]) < 1.01)
            if abs(b[i] - c[i]) > abs(a[i] - c[i]) + 1.01:
                qs = [about[j][3] for j in others_of[i]]
                if qs and n0[i] + 1 < sum(net[j] for j in others_of[i]): cause = "parents left out"
                elif any(q.get("trading_loss") or q.get("loss_relief") for q in qs): cause = "loss"
                else: cause = "other"
                out["further " + z][cause] += 1
                if cause == "other" and len(out["eg"]) < 3: out["eg"].append((year, v, kind, p["employment_income"], a[i], b[i], c[i], round(o0[i]), round(n0[i]), round(law_income[i])))
                if cause == "parents left out": out["least pay"] = min(out["least pay"], p["employment_income"])

@pytest.mark.parametrize("start", range(4))
def test_homes(start):
    out = {"homes": 0, "d3m": "", "dLm": "", "d3n": "", "dLn": "", "not cases": 0, "least pay": 1e9, "GRANTS MOVED": [], "BAD": [], "eg": []}
    out.update({k: Counter() for k in ("paid", "at law", "moved m", "moved t", "further m", "further t")})
    for year in range(2015 + start, 2031, 4): one_year(year, out)
    for k in ("d3m", "dLm", "d3n", "dLn"): out[k] = hashlib.sha256(out[k].encode()).hexdigest()[:10]
    text = json.dumps({k: (sum(v.values()) if k.startswith("moved") else v) for k, v in out.items()}, default=float, separators=(",", ":"))
    pytest.fail("\n".join(f"@{start}|" + text[i:i + 340] for i in range(0, len(text), 340)), pytrace=False)

def home2(year, families, region="NORTH_WEST", sim=None, uc=False):
    people, bus = {}, {}
    for f, fam in enumerate(families):
        for n, p in enumerate(fam): people[f"p{f}{n}"] = {k: {year: v} for k, v in {**p, "is_household_head": f == n == 0}.items()}
        bus[f"b{f}"] = {"members": [f"p{f}{n}" for n in range(len(fam))], "would_claim_uc": {year: uc}, "would_claim_tfc": {year: False}}
    return {"people": people, "benunits": bus, "households": {"h": {"members": list(people), "region": {year: region}}}}

def test_single():
    out = []
    s30, p32 = {"age": 30, "in_HE": True}, {"age": 32, "in_HE": False}
    E = "employment_income"
    cases = {
        "issue": (2024, [[{**s30, E: 2_105}, {**p32, E: 25_000}]], 0), "issue15": (2024, [[{**s30, E: 15_000}, {**p32, E: 25_000}]], 0),
        "pension": (2024, [[{**s30, E: 8_000, "employee_pension_contributions": 1_000}]], 0),
        "travel": (2025, [[{**s30, E: 9_000, "travel_grant_abroad_placement": True, "travel_grant_eligible_expenses": 1_000}, {**p32, E: 39_796}]], 0),
        "loss": (2024, [[{**s30, E: 8_000}, {**p32, E: 45_000, "trading_loss": 10_000}]], 0),
        "loss, no pay": (2024, [[s30, {**p32, E: 45_000, "trading_loss": 10_000}]], 0),
        "loss, pay 12000": (2024, [[{**s30, E: 12_000}, {**p32, E: 45_000, "trading_loss": 10_000}]], 0),
        "adg": (2025, [[{**s30, E: 8_000}, {**p32, E: 10_000}]], 0), "adg no pay": (2025, [[s30, {**p32, E: 15_000}]], 0),
        "profits": (2024, [[{**s30, "self_employment_income": 6_000}, {**p32, E: 25_000}]], 0),
        "partner pension": (2024, [[s30, {**p32, E: 30_000, "employee_pension_contributions": 2_000}]], 0),
        "twice": (2024, [[{"age": 48, "in_HE": False, E: 30_000}, {"age": 19, "in_HE": True}]], 1), "once": (2024, [[{"age": 48, "in_HE": False, E: 30_000}], [{"age": 19, "in_HE": True}]], 1),
        "older parent": (2024, [[{"age": 60, "in_HE": False, E: 45_000}], [{"age": 20, "in_HE": True, E: 30_000}]], 1),
        "older parent 8000": (2024, [[{"age": 60, "in_HE": False, E: 45_000}], [{"age": 20, "in_HE": True, E: 8_000}]], 1),
        "renting home": (2024, [[{"age": 48, "in_HE": False, E: 45_000}], [{"age": 20, "in_HE": True, E: 8_000}]], 1),
    }
    rules = [("here", None)] if ON_MAIN else [("main", MainRule), ("new", None)]
    for label, (year, fam, i) in cases.items():
        for rule, ref in rules:
            sit = home2(year, fam)
            sim = Simulation(situation=sit, reform=ref) if ref else Simulation(situation=sit)
            out.append(f"{label} {rule} " + " ".join(f"{float(np.asarray(sim.calculate(n, year))[i]):.2f}" for n in [L0, "maintenance_loan", "travel_grant", *G3]) + f" net {float(np.asarray(sim.calculate('household_net_income', year))[0]):.2f}")
    # entered incomes in several ways, and two years
    for rule, ref in rules:
        sit = home2(2025, [[{**s30, E: 8_000, "is_parent": True, "childcare_grant_full_time_student": True}, {**p32, E: 9_000, "is_parent": True}, {"age": 4, "childcare_expenses": 5_000}]])
        def new_sim(): return Simulation(situation=sit, reform=ref) if ref else Simulation(situation=sit)
        inc = lambda sim, y=2025: [float(np.asarray(sim.calculate(f"{g}_household_income", y))[0]) for g in G3] + [float(np.asarray(sim.calculate(g, y))[0]) for g in G3]
        a = new_sim(); a.set_input(L0, 2025, np.array([15_000., 0, 0])); r1 = inc(a)
        b = new_sim(); b.calculate(L0, 2025); r2 = inc(b)
        c = new_sim(); c.calculate(L0, 2025); c.set_input(L0, 2025, np.array([1_000., 0, 0])); r3 = inc(c)
        d = new_sim(); d.set_input(L0, 2024, np.array([1_000., 0, 0])); r4 = inc(d)
        e = new_sim(); e.calculate("maintenance_loan", 2025); r5 = inc(e.clone())
        f = new_sim(); r6 = inc(f, 2026)
        g = new_sim(); g.set_input("net_income", 2025, np.array([5_000., 6_000, 0])); r7 = inc(g) + [float(np.asarray(g.calculate(L0, 2025))[0])]
        out.append(f"entered {rule} {r1} {r2} {r3} {r4} {r5} {r6} {r7}")
    pytest.fail("\n".join("@s|" + l[i:i + 380] for l in out for i in range(0, len(l), 380)), pytrace=False)
