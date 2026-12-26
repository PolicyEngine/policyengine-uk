"""Throwaway: made-up homes, main against the branch."""
import base64, json, math, random, zlib
import numpy as np, pytest
from policyengine_uk import Simulation, CountryTaxBenefitSystem

V = CountryTaxBenefitSystem().variables
BRANCH = "esa_contrib_use_assessed_award" in V
OUT = """esa_contrib income_tax national_insurance universal_credit uc_LCWRA_element uc_LCW_element uc_unearned_income uc_carer_element
uc_work_allowance housing_benefit housing_benefit_applicable_amount housing_benefit_applicable_income
housing_benefit_hospital_disability_premium council_tax_benefit council_tax_reduction_working_age_adult_premiums income_support
working_tax_credit child_tax_credit tax_credits tax_credits_applicable_income tax_credits_current_year_income child_benefit pension_credit carers_allowance
carer_support_payment scottish_carer_supplement tax_free_childcare extended_childcare_entitlement targeted_childcare_entitlement
wales_childcare_offer winter_heating_payment winter_fuel_allowance scottish_child_payment best_start_grant best_start_foods
free_school_meals healthy_start_vouchers cost_of_living_support_payment northern_ireland_benefit_cap_payment benefit_cap_reduction
bursary_fund_16_to_19 education_maintenance_allowance maternity_allowance widowed_parents_allowance disability_premium enhanced_disability_premium
severe_disability_premium carer_premium social_security_income household_tax household_benefits household_net_income hbai_household_net_income""".split()
OUT = [o for o in OUT if o in V]
RATES = {2015: (73.10, 57.90, 36.20, 29.05), 2016: (73.10, 57.90, 36.20, 29.05), 2017: (73.10, 57.90, 36.20, 0),
    2018: (73.10, 57.90, 37.65, 0), 2019: (73.10, 57.90, 38.55, 0), 2020: (74.35, 58.90, 39.20, 0), 2021: (74.70, 59.20, 39.40, 0),
    2022: (77.00, 61.05, 40.60, 0), 2023: (84.80, 67.20, 44.70, 0), 2024: (90.50, 71.70, 47.70, 0), 2025: (92.05, 72.90, 48.50, 0),
    2026: (95.55, 75.65, 50.35, 0)}
F = ("use", "met", "S", "W", "A", "P")
NAMES = dict(use="esa_contrib_use_assessed_award", met="esa_contrib_assessed_conditions_met", S="esa_contrib_assessed_support_group_weeks",
    W="esa_contrib_assessed_work_related_group_weeks", A="esa_contrib_assessed_assessment_phase_weeks", P="esa_contrib_assessed_weekly_pension")


def law(year, age, s, w, a, p):
    main, young, sup, wrac = [round(100 * x) for x in RATES[year]]
    cut = max(0, round(100 * p) - 8500) // 2
    return sum(n * max(r - cut, 0) for n, r in ((s, main + sup), (w, main + wrac), (a, young if age < 25 else main))) / 100


def full(f):
    """Weeks that describe a full year in one group, else None."""
    s, w, a = f.get("S", 0), f.get("W", 0), f.get("A", 0)
    if not (f.get("use") and f.get("met")):
        return None
    if s == 0 and w == 0 and a >= 52:
        return 0, 0, 52
    if s > 0 and w == 0 and ((a == 0 and s >= 52) or (a == 13 and s >= 39)):
        return 52 - a, 0, a
    if w > 0 and s == 0 and ((a == 0 and w >= 52) or (a == 13 and w >= 39)):
        return 0, 52 - a, a
    return None


def build(year, homes, variant):
    sit = {"people": {}, "benunits": {}, "households": {}}
    facts = {}
    for h, (nation, families, hin) in enumerate(homes):
        members = []
        for f, (people, fin) in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(people))]
            for n, p in zip(names, people):
                p = dict(p)
                fact = p.pop("facts", None)
                d = {k: {year: v} for k, v in p.items()}
                if fact and variant == "on":
                    for k, v in fact.items():
                        d[NAMES[k]] = {year: v}
                if fact and variant == "rep":
                    weeks = full(fact)
                    if weeks:
                        facts[n] = weeks
                        d["esa_contrib_reported"] = {year: law(year, p["age"], *weeks, fact.get("P", 0))}
                sit["people"][n] = d
            sit["benunits"][f"b{h}_{f}"] = {"members": names, **{k: {year: v} for k, v in fin.items()}}
            members += names
        sit["households"][f"h{h}"] = {"members": members, "country": {year: nation}, **{k: {year: v} for k, v in hin.items()}}
    ids = list(sit["people"])
    sim = Simulation(situation=sit)
    if variant == "rep":
        base = build(year, homes, "off")
        wra, lcw = (np.array(base.calculate(x, year)) for x in ("uc_limited_capability_for_WRA", "uc_limited_capability_for_work"))
        for n, (s, w, a) in facts.items():
            i = ids.index(n)
            wra[i] = s > 0
            lcw[i] = (s + w) > 0
        sim.set_input("uc_limited_capability_for_WRA", year, wra)
        sim.set_input("uc_limited_capability_for_work", year, lcw)
    return sim


def outputs(sim, year):
    """One row for each home, summed over its members and families."""
    rows = []
    hh = sim.populations["household"]
    for o in OUT:
        a = np.asarray(sim.calculate(o, year), dtype=float)
        e = V[o].entity.key
        if e == "person":
            a = np.bincount(hh.members_entity_id, a, minlength=hh.count)
        elif e == "benunit":
            bu = sim.populations["benunit"]
            first = np.zeros(bu.count, int)
            first[bu.members_entity_id] = hh.members_entity_id
            a = np.bincount(first, a, minlength=hh.count)
        rows.append(a)
    return [[float(x) for x in r] for r in np.array(rows).T]


def draw(rng, year):
    nation = rng.choice(["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])
    region = {"ENGLAND": rng.choice(["LONDON", "NORTH_EAST"])}.get(nation, nation)
    tenure = rng.choice(["RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"])
    hin = {"region": region, "tenure_type": tenure, "rent": rng.choice([5200, 12000, 24000]) if tenure[0] == "R" else 0,
           "council_tax": rng.choice([900, 1600])}
    families = []
    for f in range(rng.choice([1, 1, 1, 2])):
        people = []
        legacy = rng.random() < 0.5
        n = rng.choice([1, 2])
        kids = rng.choice([0, 0, 1, 2, 3])
        for i in range(n):
            p = {"age": rng.choice([19, 23, 24, 25, 30, 40, 50, 60, 64])}
            if kids:
                p["is_parent"] = True
            has = (i == 0 and f == 0) or rng.random() < 0.3
            if has:
                kind = rng.choice(["S", "S", "W", "AS", "AW", "A", "partial", "partial", "partial"])
                w = {"S": dict(S=rng.choice([52, 53, 60])), "W": dict(W=52), "AS": dict(A=13, S=rng.choice([39, 45])),
                     "AW": dict(A=13, W=39), "A": dict(A=52),
                     "partial": rng.choice([dict(S=rng.randint(1, 51)), dict(W=rng.randint(1, 51)), dict(A=13), dict(S=26, W=26), dict(S=52, W=52),
                                            dict(A=12, S=40), dict(A=14, W=39), dict(A=13, S=38), dict(A=13, S=20, W=19), dict(S=52, W=-1),
                                            dict(S=-52), dict(A=-1, S=52), dict(A=26, S=26), dict(A=40, S=40, W=40), dict()])}[kind]
                pen = rng.choice([0, 0, 0, 60, 84.99, 85, 85.01, 85.02, 86.01, 105, 150.55, 269.09, 269.10, 366.1, 400])
                fact = dict(use=True, met=True, P=pen, **w)
                if rng.random() < 0.08:
                    fact.pop("met")
                p["facts"] = fact
                p["private_pension_income"] = round(52 * pen, 2)
                p["esa_contrib_reported"] = rng.choice([0] * 8 + [2500])
                if rng.random() < 0.15:
                    p["employment_income"] = rng.choice([3000, 6000])
                    p["weekly_hours"] = 10
            else:
                p["employment_income"] = rng.choice([0, 9000, 14200, 25000, 55000])
                p["weekly_hours"] = 35 if p["employment_income"] else 0
                p["self_employment_income"] = rng.choice([0, 0, 0, 4000])
                p["trading_loss"] = rng.choice([0, 0, 0, 1000])
            if rng.random() < 0.2:
                p["care_hours"] = 35
                p["carers_allowance_reported"] = 3000
            p["pip_dl_category"] = rng.choice(["NONE", "NONE", "STANDARD", "ENHANCED"])
            p["savings_interest_income"] = rng.choice([0, 0, 200])
            people.append(p)
        for k in range(kids):
            c = {"age": rng.choice([1, 3, 8, 15, 18])}
            if c["age"] == 18:
                c["current_education"] = "POST_SECONDARY"
                if rng.random() < 0.5:
                    c["facts"] = dict(use=True, met=True, P=rng.choice([0, 400]), **rng.choice([dict(S=52), dict(W=52), dict(A=13, S=39), dict(S=10), dict(W=51)]))
            if c["age"] < 5:
                c["childcare_expenses"] = 3000
            people.append(c)
        if legacy:
            a = people[0]
            what = rng.choice(["HB", "TC", "HBTC", "IS"])
            if "HB" in what:
                a["housing_benefit_reported"] = 3000
            if "TC" in what:
                a["working_tax_credit_reported"] = 1500
                a["child_tax_credit_reported"] = 1500
            if what == "IS":
                a["income_support_reported"] = 1000
                a["housing_benefit_reported"] = 3000
        families.append((people, {"would_claim_uc": not legacy}))
    return nation, families, hin


def dump(data):
    s = base64.b64encode(zlib.compress(json.dumps(data, separators=(",", ":")).encode(), 9)).decode()
    size = max(3000, math.ceil(len(s) / 15))
    return "\n".join(["ZZDUMP"] + ["ZZ" + s[i : i + size] for i in range(0, len(s), size)])


def compare(year, homes, rep=True):
    off = outputs(build(year, homes, "off"), year)
    on = outputs(build(year, homes, "on"), year) if BRANCH else None
    r = outputs(build(year, homes, "rep"), year) if rep and year <= 2026 else None

    def less(x, y):
        return [{k: b[k] for k in range(len(b)) if a[k] != b[k]} for a, b in zip(x, y)] if y else None

    return dict(off=off, on=less(off, on), rep=less(off, r))


@pytest.mark.parametrize("part", range(4))
def test_draw(part):
    data = {}
    for year in range(2015 + part, 2031, 4):
        rng = random.Random(1226 * year)
        data[year] = compare(year, [draw(rng, year) for _ in range(55)])
    pytest.fail(dump(dict(part=part, branch=BRANCH, out=OUT, data=data)), pytrace=False)
