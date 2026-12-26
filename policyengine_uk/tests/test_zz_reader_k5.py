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
    size = max(3000, math.ceil(len(s) / 10))
    return "\n".join(["ZZDUMP"] + ["ZZ" + s[i : i + size] for i in range(0, len(s), size)])


def compare(year, homes, rep=True):
    off = outputs(build(year, homes, "off"), year)
    on = outputs(build(year, homes, "on"), year) if BRANCH else None
    r = outputs(build(year, homes, "rep"), year) if rep and year <= 2026 else None

    def less(x, y):
        return [{k: b[k] for k in range(len(b)) if a[k] != b[k]} for a, b in zip(x, y)] if y else None

    return dict(off=off, on=less(off, on), rep=less(off, r))



HOSP = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CT = {"rent": 12000, "tenure_type": "RENT_FROM_COUNCIL"}


def fam(people, **fin):
    return (people, fin)


def per(age=50, facts=None, **kw):
    d = {"age": age, **kw}
    if facts is not None:
        d["facts"] = {"use": True, "met": True, **facts}
    return d


def pens(p, age=50, **kw):
    f = kw.pop("facts")
    return per(age, {**f, "P": p}, private_pension_income=round(52 * p, 2), **kw)


def homes():
    H = {}
    # A: tax credits with a carer who has ESA.
    for y in (2015, 2019, 2022, 2024):
        for g in ({"S": 52}, {"W": 52}):
            for ca in (0, 1):
                for pay in (9000, 14200, 22000):
                    c = per(40, g, is_parent=True, **({"care_hours": 35, "carers_allowance_reported": 3000} if ca else {}), working_tax_credit_reported=1000, child_tax_credit_reported=1000)
                    q = per(40, employment_income=pay, weekly_hours=35, is_parent=True)
                    H[f"A|{y}|{list(g)[0]}|ca{ca}|{pay}"] = (y, ("ENGLAND", [fam([c, q, {"age": 6}], would_claim_uc=False)], {"tenure_type": "OWNED_OUTRIGHT"}))
    c = per(40, {"W": 52}, is_parent=True, care_hours=35, carers_allowance_reported=3000, working_tax_credit_reported=1000, child_tax_credit_reported=1000, employment_income=5000, weekly_hours=17)
    for n in ("ENGLAND", "SCOTLAND", "NORTHERN_IRELAND"):
        H[f"A2|2019|lone17h|{n}"] = (2019, (n, [fam([c, {"age": 6}], would_claim_uc=False)], {"tenure_type": "OWNED_OUTRIGHT"}))
    # B: hospital patient on Housing Benefit.
    for y in (2015, 2019, 2025, 2026):
        for n in ("ENGLAND", "WALES", "SCOTLAND"):
            for g in ("S", "W"):
                for p in (0, 200, 260, 360, 400):
                    H[f"B|{y}|{n}|{g}|{p}"] = (y, (n, [fam([pens(p, 55, facts={g: 52}, housing_benefit_reported=1, **{HOSP: True})], would_claim_uc=False)], {**CT, "council_tax": 1500}))
    # B2: the same tenants at home, no hospital, with and without PIP.
    for g in ("S", "W"):
        for pip in ("NONE", "ENHANCED"):
            for p in (0, 200, 400):
                H[f"B2|2025|{g}|{pip}|{p}"] = (2025, ("SCOTLAND", [fam([pens(p, 55, facts={g: 52}, housing_benefit_reported=1, pip_dl_category=pip)], would_claim_uc=False)], {**CT, "council_tax": 1500}))
    # C: annual pension entered, weekly pension left out.
    for y in (2015, 2025):
        for pp in (3000, 5460, 12000, 20000, 40000):
            H[f"C|{y}|{pp}"] = (y, ("ENGLAND", [fam([per(55, {"S": 52}, private_pension_income=pp)])], CT))
    # D: another overlapping benefit.
    for k, v in (("maternity_allowance_reported", 7300), ("widowed_parents_allowance_reported", 6000), ("jsa_contrib_reported", 4000), ("incapacity_benefit_reported", 5000), ("sda_reported", 4000), ("statutory_sick_pay", 3000)):
        if k in V:
            H[f"D|2025|{k}"] = (2025, ("ENGLAND", [fam([per(35, {"S": 52}, is_parent=True, **{k: v}), {"age": 8}])], CT))
    # E: odd weeks beside a report of 100.
    odd = [dict(S=52.5), dict(S=51.9), dict(S=51.5), dict(A=13, S=38.9), dict(A=13, S=39.5), dict(A=13.5, S=39), dict(A=12.9, S=39.9), dict(S=26, W=26), dict(S=52, W=52),
           dict(S=52, W=1), dict(S=52, W=-1), dict(S=52, A=-1), dict(S=60), dict(A=60), dict(A=13, S=60), dict(A=13, W=60), dict(A=52, S=52), dict(A=39, S=13), dict(A=14, S=52),
           dict(A=12, S=52), dict(S=-52), dict(S=-52, W=104), dict(A=65, W=-13), dict(S=0.5, A=52), dict(A=52, W=0.5), dict(S=1e6), dict(A=13, S=20, W=19), dict(A=0.4, S=52)]
    for i, w in enumerate(odd):
        H[f"E|2025|{json.dumps(w)}"] = (2025, ("ENGLAND", [fam([per(40, w, esa_contrib_reported=100)])], CT))
        H[f"E0|2025|{json.dumps(w)}"] = (2025, ("ENGLAND", [fam([per(40, w)])], CT))
    # F: amount entered straight into esa_contrib with the facts (a year of its own).
    # G: later years, new claimant or protected.
    for y in range(2026, 2031):
        for g in ("S", "W"):
            H[f"G|{y}|{g}"] = (y, ("ENGLAND", [fam([per(50, {g: 52})])], CT))
            H[f"G2|{y}|{g}|new"] = (y, ("ENGLAND", [fam([per(50, {g: 52})], uc_receives_new_claimant_health_element=True)], CT))
            H[f"G3|{y}|{g}|pip"] = (y, ("ENGLAND", [fam([per(50, {g: 52}, pip_dl_category="STANDARD")])], CT))
    # H: nil award and Universal Credit.
    for y in (2016, 2025):
        for g in ("S", "W", "A"):
            for pay in (0, 6000):
                H[f"H|{y}|{g}|{pay}"] = (y, ("ENGLAND", [fam([pens(400, 50, facts={g: 52}, employment_income=pay), per(45), {"age": 5}])], CT))
    # I: Income Support carers.
    for g in ("S", "W"):
        for y in (2016, 2025):
            for p in (0, 60):
                H[f"I|{y}|{g}|{p}"] = (y, ("ENGLAND", [fam([pens(p, 45, facts={g: 52}, care_hours=35, carers_allowance_reported=3000, income_support_reported=1000, housing_benefit_reported=1)], would_claim_uc=False)], CT))
    # J: benefit cap in London.
    for g in ("S", "W", "A"):
        H[f"J|2025|{g}"] = (2025, ("ENGLAND", [fam([per(40, {g: 52})])], {**CT, "rent": 26400, "region": "LONDON"}))
        H[f"J2|2025|{g}|carer"] = (2025, ("ENGLAND", [fam([per(40, {g: 52}, care_hours=35, carers_allowance_reported=3000)])], {**CT, "rent": 26400, "region": "LONDON"}))
        H[f"J3|2025|{g}|HB"] = (2025, ("ENGLAND", [fam([per(40, {g: 52}, housing_benefit_reported=1)], would_claim_uc=False)], {**CT, "rent": 26400, "region": "LONDON"}))
    # K: facts for one of two families, and for one of a couple.
    H["K|2025|couple one"] = (2025, ("WALES", [fam([per(40, {"S": 52}), per(41)]), fam([per(30, employment_income=15000)])], CT))
    H["K|2025|two families both"] = (2025, ("WALES", [fam([per(40, {"S": 52})]), fam([per(30, {"W": 52, "P": 105}, private_pension_income=5460)])], CT))
    # L: pension-age partner.
    for g in ("S", "W"):
        H[f"L|2017|{g}"] = (2017, ("ENGLAND", [fam([per(60, {g: 52}), per(70, state_pension_reported=5000)])], CT))
        H[f"L|2025|{g}|legacyPC"] = (2025, ("ENGLAND", [fam([per(60, {g: 52}), per(75, state_pension_reported=5000, pension_credit_reported=2000)])], CT))
    # M: reported award beside the facts.
    for g in ("S", "W"):
        for p in (0, 105):
            for y in (2016, 2025):
                H[f"M|{y}|{g}|{p}"] = (y, ("ENGLAND", [fam([pens(p, 50, facts={g: 52}, esa_contrib_reported=2000)])], CT))
    # N: a full-year young person.
    for y in (2018, 2025):
        for g in ("S", "W", "A"):
            for p in (0, 400):
                H[f"N|{y}|{g}|{p}"] = (y, ("ENGLAND", [fam([per(45, employment_income=12000, weekly_hours=30, is_parent=True), per(18, {g: 52, "P": p}, private_pension_income=52 * p, current_education="POST_SECONDARY")])], CT))
    return H


@pytest.mark.parametrize("odd", [False, True])
def test_probe(odd):
    H = {k: v for k, v in homes().items() if (k[0] == "E") == odd}
    data = {}
    for year in sorted({y for y, _ in H.values()}):
        names = [k for k, (y, _) in H.items() if y == year]
        data[year] = dict(names=names, **compare(year, [H[k][1] for k in names]))
    pytest.fail(dump(dict(branch=BRANCH, out=OUT, data=data)), pytrace=False)


@pytest.mark.skipif(not BRANCH, reason="branch only")
def test_direct_entry():
    rows = []
    for direct in (None, 2000.0, 7308.60):
        homes = [("ENGLAND", [fam([per(50, {"S": 52}, employment_income=20000.0, **({} if direct is None else {"esa_contrib": direct}))])], CT)]
        o = dict(zip(OUT, outputs(build(2025, homes, "on"), 2025)[0]))
        rows.append((direct, {k: round(o[k], 2) for k in ("esa_contrib", "income_tax", "universal_credit", "social_security_income")}))
    pytest.fail("DIRECT " + json.dumps(rows), pytrace=False)
