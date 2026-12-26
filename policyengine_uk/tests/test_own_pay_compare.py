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


NATION = {"SCOTLAND": "S", "WALES": "W", "NORTHERN_IRELAND": "N"}
@pytest.mark.parametrize("year", range(2015, 2031))
def test_sweep(year):
    """The homes of the first comparison (all kinds but the entered income), every yearly variable."""
    people, bus, homes, kinds, nation = {}, {}, {}, [], []
    for k, kind in enumerate(x for x in KINDS if x != "income entered"):
        s, about = build(kind, year, 10)
        ren = lambda n: f"k{k}{n}"
        people.update({ren(n): v for n, v in s["people"].items()})
        bus.update({ren(n): {**v, "members": [ren(m) for m in v["members"]]} for n, v in s["benunits"].items()})
        homes.update({ren(n): {**v, "members": [ren(m) for m in v["members"]]} for n, v in s["households"].items()})
        names = list(s["households"])
        for h, p in about:
            nation.append(NATION.get(s["households"][f"h{h}"]["region"][year], "E"))
    situation = {"people": people, "benunits": bus, "households": homes}
    new, old = Simulation(situation=situation), Simulation(situation=situation, reform=MainRule)
    moves, count, skipped = {}, 0, []
    for name, variable in new.tax_benefit_system.variables.items():
        if str(variable.definition_period) != "year": continue
        try: a, b = np.asarray(old.calculate(name, year)), np.asarray(new.calculate(name, year))
        except Exception as e: skipped.append(name); continue
        count += 1
        if a.dtype.kind in "fiub" and b.dtype.kind in "fiub":
            a, b = a.astype(float), b.astype(float); d = np.round(b - a, 2); m = ~((a == b) | (np.isnan(a) & np.isnan(b)))
            if m.any(): moves[name] = [int(m.sum()), round(float(d[m].min()), 2), round(float(d[m].max()), 2)]
            if name in ["maintenance_loan_household_income"] + PERSON[1:] and m.any():
                w = np.array(nation)[m]; moves[name].append("".join(f"{x}{(w == x).sum()}" for x in "ESWN" if (w == x).any()))
        elif (a.astype(str) != b.astype(str)).any(): moves[name] = [int((a.astype(str) != b.astype(str)).sum()), "text"]
    text = json.dumps({"homes": len(homes), "people": len(people), "vars": count, "skipped": skipped[:8], "nskip": len(skipped), "moves": moves}, separators=(",", ":"))
    pytest.fail("\n".join(f"@{year}|" + text[i : i + 370] for i in range(0, len(text), 370)), pytrace=False)
