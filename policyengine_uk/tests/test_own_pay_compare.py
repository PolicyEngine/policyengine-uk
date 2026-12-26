"""Throwaway: made-up homes, main's two formulas against the repair."""
import hashlib, importlib.util, json, pathlib, random
import numpy as np, pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

HERE = pathlib.Path(__file__).parent
def load(name):
    spec = importlib.util.spec_from_file_location("main_" + name, HERE / f"main_{name}.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return getattr(m, name)
class MainRule(Reform):
    def apply(self):
        self.update_variable(load("maintenance_loan_household_income"))
        self.update_variable(load("maintenance_loan_sponsor_income"))

REGIONS = ["NORTH_WEST", "LONDON", "SOUTH_EAST", "ENGLAND_X", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
GRANTS = ["adult_dependants_grant", "parents_learning_allowance", "childcare_grant", "travel_grant"]
PERSON = ["maintenance_loan_household_income", "maintenance_loan"] + GRANTS
HOME = ["household_net_income", "hbai_household_net_income", "household_benefits", "household_tax", "gov_spending", "gov_balance"]
FAMILY = ["universal_credit", "housing_benefit"]

def money(r, hi): return round(r.choice([0, r.uniform(1, hi), r.uniform(1, hi)]), 2)
def adult(r, age, study=False):
    p = {"age": age, "in_HE": study, "employment_income": money(r, 14_000 if study else 60_000)}
    x = r.random()
    if x < .12: p["self_employment_income"] = money(r, 20_000)
    elif x < .22: p["trading_loss"] = money(r, 15_000)
    elif x < .3: p["statutory_sick_pay"] = money(r, 2_000)
    elif x < .36: p["benefits_in_kind"] = money(r, 5_000)
    if r.random() < .4: p["savings_interest_income"] = money(r, 6_000)
    if r.random() < .15: p["dividend_income"] = money(r, 9_000)
    if r.random() < .15: p["property_income"] = money(r, 9_000)
    if r.random() < .25 and p["employment_income"]: p["employee_pension_contributions"] = round(p["employment_income"] * .06, 2)
    if r.random() < .1 and p["employment_income"]: p["employment_expenses"] = round(r.uniform(1, 900), 2)
    if r.random() < .08 and p["employment_income"]: p["gift_aid"] = round(r.uniform(1, 400), 2)
    if age >= 66: p.update(state_pension_reported=8_000, private_pension_income=money(r, 15_000), employment_income=0)
    if study:
        p["childcare_grant_full_time_student"] = r.random() < .8
        if r.random() < .4: p.update(travel_grant_abroad_placement=True, travel_grant_eligible_expenses=round(r.uniform(300, 4_000), 2))
    return p
def child(r): return {"age": r.randint(0, 14), "childcare_expenses": money(r, 9_000), "employment_income": 0}
def kids(r): return [child(r) for _ in range(r.randint(1, 3))]
S = lambda r, lo=18, hi=24: adult(r, r.randint(lo, hi), True)
P = lambda r: adult(r, r.randint(41, 52))
def older(r): return adult(r, r.randint(25, 62), True)
def parent(p): return {**p, "is_parent": True}
KINDS = {
    "alone": lambda r: [[r.choice([S, older])(r)]],
    "partner": lambda r: [[older(r), adult(r, r.randint(25, 60))]],
    "young couple": lambda r: [[S(r), adult(r, r.randint(18, 24))]],
    "with parents, own family": lambda r: [[P(r), P(r)][: r.randint(1, 2)], [S(r)]],
    "in one parent's family": lambda r: [[P(r), S(r, 18, 19)]],
    "in two parents' family": lambda r: [[P(r), P(r), S(r, 18, 19)]],
    "lone parent": lambda r: [[parent(older(r)), *kids(r)]],
    "couple with children": lambda r: [[parent(older(r)), parent(adult(r, r.randint(25, 50))), *kids(r)]],
    "two students": lambda r: [[older(r), older(r)]],
    "two families": lambda r: [[P(r), P(r), child(r)], [older(r), adult(r, 30)]],
    "student and grown child": lambda r: [[P(r)], [S(r)], [adult(r, r.randint(20, 28))]],
    "income entered": lambda r: [[{**older(r), "maintenance_loan_household_income": round(r.uniform(0, 60_000), 2)}, adult(r, r.randint(25, 60))]],
    "no student": lambda r: r.choice([[[adult(r, 70), adult(r, 68)]], [[P(r), P(r), *kids(r)], [adult(r, 22)]], [[adult(r, 30)], [adult(r, 33)]]]),
}
def build(kind, year, count):
    r = random.Random(f"own pay {kind} {year}")
    people, bus, homes, about = {}, {}, {}, []
    for h in range(count):
        region = r.choice(REGIONS); region = "YORKSHIRE" if region == "ENGLAND_X" else region
        members = []
        for f, family in enumerate(KINDS[kind](r)):
            names = []
            for n, p in enumerate(family):
                name = f"p{h}_{f}_{n}"; names.append(name)
                people[name] = {k: {year: v} for k, v in {**p, "is_household_head": f == n == 0}.items()}
                about.append((h, p))
            bus[f"b{h}_{f}"] = {"members": names, "would_claim_uc": {year: r.random() < .5}, "would_claim_tfc": {year: r.random() < .3}}
            members += names
        homes[f"h{h}"] = {"members": members, "region": {year: region}, "rent": {year: r.choice([0, 7_000])}}
    return {"people": people, "benunits": bus, "households": homes}, about

@pytest.mark.parametrize("kind", KINDS)
def test_report(kind):
    out = dict(kind=kind, homes=0, workers=0, bad=[]); lo, hi, n = {}, {}, {}
    old_digest, plain_digest = hashlib.sha256(), hashlib.sha256()
    for year in range(2015, 2031):
        situation, about = build(kind, year, 10)
        new, old = Simulation(situation=situation), Simulation(situation=situation, reform=MainRule)
        get = lambda s, v: np.asarray(s.calculate(v, year), dtype=float)
        A = {v: (get(old, v), get(new, v)) for v in PERSON + HOME + FAMILY}
        for v, (a, b) in A.items():
            old_digest.update(np.round(a, 1).tobytes()); plain_digest.update(np.round(b, 1).tobytes())
            d = np.round(b - a, 2); m = d != 0
            if m.any(): n[v] = n.get(v, 0) + int(m.sum()); lo[v] = min(lo.get(v, 1e9), d[m].min()); hi[v] = max(hi.get(v, -1e9), d[m].max())
        out["homes"] += 10
        pay = get(new, "employment_income"); net = get(new, "net_income")
        inc_old, inc_new = A["maintenance_loan_household_income"]
        for i, (h, p) in enumerate(about):
            works = p["in_HE"] and p["employment_income"] > 0 if "in_HE" in p else False
            out["workers"] += bool(works)
            moved = any(round(A[v][1][i] - A[v][0][i], 2) for v in PERSON)
            if moved and (not works or kind == "income entered"): out["bad"].append(("moved", year, i))
            if any(A[v][1][i] < A[v][0][i] - .005 for v in PERSON[1:]): out["bad"].append(("fell", year, i))
            if works and "maintenance_loan_household_income" not in p:
                loss = p.get("trading_loss", 0)
                own = max(0, pay[i] - p.get("employment_expenses", 0) - loss)
                twice = kind == "in one parent's family"
                if abs((inc_old[i] - inc_new[i]) - own * (2 if twice else 1)) > .03: out["bad"].append(("size", year, i, round(inc_old[i] - inc_new[i] - own, 2)))
        dh = A["household_net_income"][1] - A["household_net_income"][0]
        ids = np.array([h for h, _ in about]); dg = sum(np.bincount(ids, A[g][1] - A[g][0]) for g in GRANTS)
        if np.abs(dh - dg).max() > .05: out["bad"].append(("home", year, round(float(np.abs(dh - dg).max()), 2)))
    short = lambda v: v.replace("maintenance_loan_household_income", "assessed").replace("household_net_income", "hni")
    out["moves"] = {short(v): [n[v], round(float(lo[v]), 2), round(float(hi[v]), 2)] for v in n}
    out["bad"] = [len(out["bad"])] + out["bad"][:2]
    out["old"], out["plain"] = old_digest.hexdigest()[:10], plain_digest.hexdigest()[:10]
    text = json.dumps(out, default=str)
    pytest.fail("\n".join(f"{kind[:9]}|" + text[i : i + 370] for i in range(0, len(text), 370)), pytrace=False)
