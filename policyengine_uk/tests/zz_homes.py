"""Made-up homes with students, and the truth about each: who the parents are,
where the student lives and who depends on whom."""
import json, random, sys
OUT = ["maintenance_loan_household_income", "maintenance_loan", "travel_grant", "parents_learning_allowance", "childcare_grant", "adult_dependants_grant"]
ORDINARY = dict(one_family_both=22, one_family_one=10, apart_both=13, apart_one=8, two_students=5, over55_one_family=4, over55_apart=5, s25_with_parents=6, s25_alone=8, s25_partner=9, partner_children=6, lone_parent=6, students_couple=3, at_grandparents=3)
RARE = ["self_support_not_entered", "entered_as_head", "grandparent_too", "landlord", "parents_in_two_families", "own_baby_not_entered", "young_couple_own_parents", "young_couple_partners_parents", "lone_parent_19_older", "older_sibling_own_money", "sibling_16_older_apart", "stepparent_12_older", "parent_over_50_older", "student_living_away_alone", "wide_couple", "losses_and_pay"]

def draw(r, kind, year, region=None):
    region = region or r.choice(["NORTH_WEST", "LONDON", "SOUTH_EAST", "YORKSHIRE"])
    pay = lambda lo, hi: round(r.uniform(lo, hi), r.choice([0, 0, 2]))
    def adult(age, rich=1):
        p = dict(age=age)
        x = r.random()
        if x < .72: p["employment_income"] = pay(9000, 55000) * rich
        elif x < .84: p["self_employment_income"] = pay(5000, 50000)
        if r.random() < .22: p["savings_interest_income"] = pay(50, 4000)
        if r.random() < .3 and "employment_income" in p: p["personal_pension_contributions"] = pay(300, 6000)
        if r.random() < .05: p["trading_loss"] = pay(500, 12000)
        if r.random() < .04: p["in_HE"] = True
        return p
    s = dict(age=r.randint(18, 24), in_HE=True)
    if r.random() < .6: s["employment_income"] = pay(500, 14000) if r.random() < .93 else pay(14000, 45000)
    if r.random() < .12: s["savings_interest_income"] = pay(20, 3000)
    P, fam = [], []
    t = dict(independent=False, parents=[], partner=[], dependants=0, home=False)
    enter = {}
    def add(f, p): P.append(p); fam.append(f); return len(P) - 1
    def gap(): return min(45, max(20, round(r.gauss(30, 5))))
    def parents(f, n, lo=None):
        g = r.randint(lo, lo + 9) if lo else gap()
        a = s["age"] + g
        out = [add(f, adult(a))]
        if n == 2: out.append(add(f, adult(max(s["age"] + 19, a - r.randint(0, 5)))))
        return out
    def siblings(f, most=2):
        n = 0
        for _ in range(r.choice([0, 0, 1, 1, 2][: most + 3])):
            a = r.randint(3, 24)
            q = dict(age=a); dep = a < 18
            if a >= 18:
                x = r.random()
                if x < .4: q["in_HE"] = True; dep = True
                elif x < .5 : q["is_in_non_advanced_education"] = a < 20; dep = True
                else: q["employment_income"] = pay(9000, 28000)
            elif a >= 16 and r.random() < .3: q["employment_income"] = pay(500, 4000)
            i = add(f if a < 20 or r.random() < .5 else len(set(fam)) + 5, q); n += dep
        return n
    def residence():
        """Where the student lives, and whether it is entered."""
        t["home"] = True
        x = r.random()
        if x < .25: enter["maintenance_loan_living_arrangement"] = "LIVING_WITH_PARENTS"
        elif x < .37:
            t["home"] = False
            enter["maintenance_loan_living_arrangement"] = "AWAY_IN_LONDON" if region == "LONDON" else "AWAY_OUTSIDE_LONDON"
    k = kind
    both = k.endswith("both") or (not k.endswith("one") and r.random() < .7)
    n = 2 if both else 1
    if k in ("one_family_both", "one_family_one", "apart_both", "apart_one", "over55_one_family", "over55_apart", "two_students", "losses_and_pay", "self_support_not_entered", "entered_as_head", "older_sibling_own_money"):
        t["parents"] = parents(0, n, 36 if k.startswith("over55") else None)
        t["dependants"] = siblings(0)
        if k == "two_students": add(0 if r.random() < .5 else 8, dict(age=r.randint(18, 24), in_HE=True, **({"employment_income": pay(500, 9000)} if r.random() < .5 else {}))); t["dependants"] += 1
        if k == "losses_and_pay":
            for i in t["parents"]: P[i]["trading_loss"] = pay(2000, 30000)
            s["employment_income"] = pay(2000, 14000)
        apart = "apart" in k or (not k.startswith(("one_f", "over55_o")) and r.random() < .5)
        h = add(1 if apart else 0, s); residence()
        if k == "self_support_not_entered": t["independent"] = True; t["dependants"] = 0; s["age"] = r.randint(21, 24)
        if k == "entered_as_head": s["is_household_head"] = True
        if k == "older_sibling_own_money": add(0, dict(age=r.randint(18, 24), is_in_non_advanced_education=False, in_HE=True, savings_interest_income=pay(6000, 9000)))
    elif k == "s25_with_parents":
        s["age"] = r.randint(25, 34); t["independent"] = True; t["home"] = True
        parents(0, n); h = add(r.choice([0, 1]), s)
    elif k in ("s25_alone", "student_living_away_alone"):
        if k == "s25_alone": s["age"] = r.randint(25, 58)
        t["independent"] = True; h = add(0, s)
    elif k in ("s25_partner", "partner_children", "students_couple", "wide_couple"):
        s["age"] = r.randint(25, 48) if k != "wide_couple" else r.randint(25, 30)
        t["independent"] = True; h = add(0, s)
        q = adult(s["age"] + (r.randint(-3, 6) if k != "wide_couple" else r.randint(20, 25)))
        if q["age"] < 20: q["age"] = 25
        if k == "students_couple": q = dict(age=q["age"], in_HE=True, employment_income=pay(500, 16000))
        t["partner"] = [add(0, q)]
        if k == "partner_children":
            s["is_parent"] = q["is_parent"] = True
            for _ in range(r.choice([1, 1, 2, 3])): add(0, dict(age=r.randint(0, 13))); t["dependants"] += 1
    elif k == "lone_parent":
        s["age"] = r.randint(20, 44); s["is_parent"] = True; t["independent"] = True; h = add(0, s)
        for _ in range(r.choice([1, 1, 2])): add(0, dict(age=r.randint(0, max(1, min(15, s["age"] - 18))))); t["dependants"] += 1
    elif k == "at_grandparents":
        s["age"] = r.randint(19, 24); s["is_parent"] = True; t["independent"] = True; t["home"] = True
        parents(0, n); f = r.choice([0, 1]); h = add(f, s); add(f, dict(age=r.randint(0, 4))); t["dependants"] = 1
    elif k == "own_baby_not_entered":
        s["age"] = r.randint(19, 24); t["independent"] = True; t["home"] = True
        parents(0, n); h = add(0, s); add(0, dict(age=r.randint(0, 3))); t["dependants"] = 1
    elif k == "grandparent_too":
        t["parents"] = parents(0, n); g = max(P[i]["age"] for i in t["parents"])
        add(3, dict(age=g + r.randint(20, 30), private_pension_income=pay(3000, 15000)))
        h = add(1, s); residence()
    elif k == "landlord":
        t["independent"] = True; add(0, adult(s["age"] + r.randint(18, 45))); h = add(1, s)
    elif k == "parents_in_two_families":
        t["parents"] = [add(0, adult(s["age"] + gap()))]; add(3, adult(s["age"] + gap())); h = add(1, s); t["home"] = True
    elif k in ("young_couple_own_parents", "young_couple_partners_parents"):
        t["independent"] = True; s["age"] = r.randint(20, 24); t["home"] = k.endswith("own_parents"); parents(0, n)
        h = add(1, s); q = adult(s["age"] + r.randint(-1, 3), .6); t["partner"] = [add(1, q)]
    elif k == "lone_parent_19_older":
        s["age"] = r.randint(20, 24); t["home"] = True; t["parents"] = [add(0, adult(s["age"] + r.randint(16, 19)))]; h = add(0, s)
    elif k == "sibling_16_older_apart":
        t["home"] = True; t["parents"] = parents(0, n, 32); add(2, adult(s["age"] + r.randint(15, 18), .6)); h = add(1, s)
    elif k == "stepparent_12_older":
        t["home"] = True; t["parents"] = [add(0, adult(s["age"] + r.randint(20, 26))), add(0, adult(s["age"] + r.randint(10, 14)))]; h = add(1, s)
    elif k == "parent_over_50_older":
        t["home"] = True; t["parents"] = [add(0, dict(age=s["age"] + r.randint(51, 56), private_pension_income=pay(12000, 45000)))]; h = add(1, s)
    s.update(enter)
    if s["age"] < 60 and r.random() < .2: s.update(travel_grant_clinical_placement=True, travel_grant_income_assessed_support=True, travel_grant_eligible_expenses=2500)
    if s.get("is_parent") and r.random() < .5: s["childcare_grant_full_time_student"] = True
    for p in P:
        if p["age"] < 10 and s.get("childcare_grant_full_time_student"): p["childcare_expenses"] = 3000
    x = r.random()
    lone = len([1 for f in fam if f == 0]) == 1
    tenure = None if x < .4 else "OWNED_OUTRIGHT" if x < .7 else "RENT_FROM_COUNCIL" if x < .85 else "RENT_PRIVATELY"
    return dict(kind=kind, year=year, region=region, people=P, families=fam, s=h, truth=t, tenure=tenure, entered=bool(enter))

REPAIRED = ["unmarried_couple_at_students_parents", "unmarried_couple_of_25_or_over", "brother_15_to_19_older_both", "brother_15_to_19_older_one", "brother_20_to_24_older_both", "young_step_parent_one_family", "young_lone_parent_not_married", "young_lone_parent_no_entry", "young_mother_with_grandparents"]
def repaired(r, kind, year):
    """Homes of the points of the review."""
    pay = lambda lo, hi: round(r.uniform(lo, hi), r.choice([0, 0, 2]))
    region = r.choice(["NORTH_WEST", "LONDON", "SOUTH_EAST"])
    s = dict(age=r.randint(18, 24), in_HE=True)
    if r.random() < .6: s["employment_income"] = pay(500, 14000)
    P, fam = [], []
    t = dict(independent=False, parents=[], partner=[], dependants=0, home=True); married = None
    def add(f, p): P.append(p); fam.append(f); return len(P) - 1
    work = lambda age, lo=9000, hi=55000: dict(age=age, employment_income=pay(lo, hi))
    if kind.endswith("over"):
        s["age"] = r.randint(25, 40); t["independent"] = True; t["home"] = False
        h = add(0, s); t["partner"] = [add(0, work(s["age"] + r.randint(0, 5)))]; married = {"0": False}
    elif kind.startswith("unmarried"):
        both = r.random() < .7; g = s["age"] + r.randint(22, 40)
        t["parents"] = [add(0, work(g))] + ([add(0, work(g - r.randint(0, 5)))] if both else [])
        h = add(1, s); add(1, work(max(18, s["age"] + r.randint(-1, 4)))); married = {"0": both, "1": False}
    elif kind.startswith("brother"):
        lo, hi = (15, 19) if "19" in kind else (20, 24)
        both = kind.endswith("both"); b = s["age"] + r.randint(lo, hi); g = b + r.randint(18 if both else 20, 28)
        t["parents"] = [add(0, work(g))] + ([add(0, work(g - r.randint(0, 3)))] if both else [])
        add(0, work(b)); h = add(r.choice([0, 1]), s)
    elif kind.startswith("young_step"):
        t["parents"] = [add(0, work(s["age"] + r.randint(19, 25))), add(0, work(s["age"] + r.randint(11, 14)))]; h = add(0, s)
    elif kind.startswith("young_lone"):
        t["parents"] = [add(0, work(s["age"] + r.randint(16, 19)))]; h = add(0, s)
        if r.random() < .5: add(0, dict(age=r.randint(3, 15))); t["dependants"] = 1
        if kind.endswith("married"): married = {"0": False}
    else:
        m = s["age"] + r.randint(15, 19); g = m + r.randint(18, 28)
        add(0, dict(age=g, private_pension_income=pay(4000, 25000))); add(0, dict(age=g - r.randint(0, 3), private_pension_income=pay(1000, 12000)))
        t["parents"] = [add(0, work(m))]; h = add(0, s)
    return dict(kind=kind, year=year, region=region, people=P, families=fam, s=h, truth=t, tenure=r.choice(["OWNED_OUTRIGHT", "RENT_FROM_COUNCIL"]), entered=False, married=married)

def plain(r, year, region):
    """A home without a student."""
    P, fam = [], []
    def a(age, f, **k): P.append(dict(age=age, **k)); fam.append(f)
    m = lambda lo, hi: round(r.uniform(lo, hi), 2)
    k = r.choice(["pensioners", "couple", "family", "two_families", "grown_children"])
    if k == "pensioners":
        for _ in range(r.randint(1, 2)): a(r.randint(66, 88), 0, private_pension_income=m(0, 20000), savings_interest_income=m(0, 5000))
    else:
        for _ in range(r.randint(1, 2)): a(r.randint(25, 60), 0, employment_income=m(0, 60000), trading_loss=r.choice([0, 0, 0, 5000]), personal_pension_contributions=r.choice([0, 2000]), dividend_income=r.choice([0, 1000]))
        if k == "family": [a(r.randint(0, 15), 0) for _ in range(r.randint(1, 3))]
        if k == "grown_children": [a(r.randint(18, 24), 1 + i, employment_income=m(0, 20000)) for i in range(r.randint(1, 2))]
        if k == "two_families": a(r.randint(20, 60), 1, self_employment_income=m(0, 40000)); a(r.randint(0, 15), 1)
    return dict(kind="plain " + k, year=year, region=region, people=P, families=fam, s=0, truth={}, tenure=r.choice([None, "OWNED_OUTRIGHT", "RENT_PRIVATELY"]), entered=False)

def homes(seed, n, years, rare, regions=None):
    r = random.Random(seed); out = []
    if rare == "repaired": return [repaired(r, REPAIRED[i % len(REPAIRED)], years[i // len(REPAIRED) % len(years)]) for i in range(n)]
    for i in range(n):
        if regions and r.random() < .3: out.append(plain(r, years[i % len(years)], r.choice(regions))); continue
        kind = r.choice(RARE) if rare else r.choices(list(ORDINARY), ORDINARY.values())[0]
        out.append(draw(r, kind, years[i % len(years)], r.choice(regions) if regions else None))
    return out

def run(todo):
    from policyengine_uk import Simulation
    res = [None] * len(todo); groups = {}
    for i, h in enumerate(todo): groups.setdefault((h["year"], h["entered"], bool(h["tenure"]), bool(h["people"][h["s"]].get("is_household_head")), bool(h.get("married"))), []).append(i)
    for (y, *_), idx in groups.items():
        people, units, houses, where = {}, {}, {}, []
        for i in idx:
            h = todo[i]; names = [f"p{i}_{j}" for j in range(len(h["people"]))]
            for nm, p in zip(names, h["people"]): people[nm] = {k: {y: v} for k, v in p.items()}
            for f in sorted(set(h["families"])):
                units[f"b{i}_{f}"] = dict(members=[n for n, g in zip(names, h["families"]) if g == f], would_claim_uc={y: False}, would_claim_tfc={y: False}, **({"is_married": {y: h["married"][str(f)]}} if h.get("married") else {}))
            houses[f"h{i}"] = dict(members=names, region={y: h["region"]}, **({"tenure_type": {y: h["tenure"]}} if h["tenure"] else {}))
        sim = Simulation(situation=dict(people=people, benunits=units, households=houses))
        order = {n: k for k, n in enumerate(people)}
        vals = {v: [float(x) for x in sim.calculate(v, y)] for v in OUT}
        net = [float(x) for x in sim.calculate("household_net_income", y)]
        for q, i in enumerate(idx):
            res[i] = {v: [round(vals[v][order[f"p{i}_{j}"]], 2) for j in range(len(todo[i]["people"]))] for v in OUT}; res[i]["net"] = round(net[q], 2)
    return res

if __name__ == "__main__":
    import policyengine_uk
    todo = json.load(open(sys.argv[1])); json.dump(dict(where=policyengine_uk.__file__, res=run(todo)), open(sys.argv[2], "w"))
