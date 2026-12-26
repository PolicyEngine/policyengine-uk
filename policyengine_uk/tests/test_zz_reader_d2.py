import numpy as np
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

class PA(Reform):
    def apply(self):
        self.parameters.gov.hmrc.income_tax.allowances.personal_allowance.amount.update(period="year:2010:40", value=15000)

def order_of(home, o):
    """home = (region, [family, ...]); family = [person dict, ...]. o=1 reverses everything."""
    region, fams = home
    return region, ([list(f) for f in fams] if o == 0 else [list(f)[::-1] for f in fams][::-1])

def build(homes, year, orders=(0, 1)):
    sit = {"people": {}, "benunits": {}, "households": {}}
    index = []
    for h, home in enumerate(homes):
        for o in orders:
            region, fams = order_of(home, o)
            names = []
            for f, fam in enumerate(fams):
                ns = []
                for i, p in enumerate(fam):
                    n = f"p{h}_{o}_{f}_{i}"
                    sit["people"][n] = {k: {year: v} for k, v in p.items() if not k.startswith("_")}
                    index.append((h, o, p["_id"])); ns.append(n)
                sit["benunits"][f"b{h}_{o}_{f}"] = {"members": ns}
                names += ns
            sit["households"][f"h{h}_{o}"] = {"members": names, "region": {year: region}}
    return sit, index

def run(homes, year, variables, reform=None, orders=(0, 1)):
    """{variable: array homes x orders x persons id (person) or total (else)}"""
    sit, index = build(homes, year, orders)
    sim = Simulation(situation=sit, **({"reform": reform} if reform else {}))
    out = {}
    for v in variables:
        ent = sim.tax_benefit_system.variables[v].entity.key
        a = np.asarray(sim.calculate(v, year), dtype=float)
        if ent != "person":
            a = a[sim.populations[ent].members_entity_id]
        d = {}
        for (h, o, i), x in zip(index, a.tolist()):
            d[(h, o, i)] = round(x, 2)
        out[v] = d
    return out

import base64, json, lzma, random
import pytest
A = "childcare_grant_assessed_dependants_income"
REG = ["NORTH_WEST", "LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
BASE = {"is_claimant_or_partner": False, "is_parent": False, "employment_income": 0, "private_pension_income": 0, "dividend_income": 0, "self_employment_income": 0, "pension_credit_reported": 0,
 "capital_gains_before_response": 0, "current_education": "NOT_IN_EDUCATION", "childcare_grant_full_time_student": False, "childcare_expenses": 0, A: -1,
 "receives_carer_benefit": False, "is_severely_disabled_for_carers_allowance": False, "aa_category": "NONE"}
def person(i, age, year, **k):
    return {"_id": i, "age": age, "date_of_birth": (year - age) * 10000 + 501, **BASE, **k}
def make(r, year):
    kind = r.choice("wscmgkugk"); region = r.choice(REG); ad = {"is_claimant_or_partner": True}
    par = {**ad, "is_parent": True}
    if kind == "w":
        a = r.choice([68, 73, 79, 80, 84]); b = r.choice([a, a, 66, 80]); rep = r.choice([(500, 500), (500, 0), (0, 0), (500, 500)])
        f = [[person("a", a, year, **ad, pension_credit_reported=rep[0]), person("b", b, year, **ad, pension_credit_reported=rep[1])]]
        for p in f[0]:
            if p["age"] == 80 and r.random() < .7: p["date_of_birth"] = (year - 80) * 10000 + r.choice([915, 920, 925, 927, 928, 1001])
            p["private_pension_income"] = r.choice([0, 0, 25_000, 40_000, -100]) if not rep[0] else 0
        if r.random() < .7: f.append([person("t", r.choice([50, 70, 80, 85]), year, **ad, private_pension_income=r.choice([0, 25_000, 50_000]))])
    elif kind == "s":
        region = r.choice(REG[:2] + REG); a = r.choice([22, 30]); b = r.choice([a, a, a, a + 1])
        st = {**par, "current_education": "TERTIARY"}
        f = [[person("a", a, year, **st, childcare_grant_full_time_student=r.random() < .9, employment_income=r.choice([0, 0, 9_000])), person("b", b, year, **st, childcare_grant_full_time_student=r.random() < .9, employment_income=r.choice([0, 0, 9_000, -500]))]]
        for p in f[0]: p[A] = r.choice([-1, -1, 0, 9_727, 19_000, 20_107.23, 20_107.24, 25_000, 28_914.48, 40_000])
        f[0] += [person(f"c{k}", r.choice([1, 3, 8]), year, childcare_expenses=r.choice([0, 5_000, 15_000, 30_000])) for k in range(r.choice([1, 2]))]
        if r.random() < .3: f.append([person("t", 40, year, **ad, employment_income=20_000)])
    elif kind == "c":
        region = r.choice(REG[:2] + REG); a = r.choice([17, 18, 19]); st = {**par, "current_education": "UPPER_SECONDARY"}
        f = [[person("a", a, year, **st), person("b", r.choice([a, a, 19, 20]), year, **st, employment_income=r.choice([0, 6_000])), person("c0", 1, year, childcare_expenses=r.choice([-50, 5_000, 12_000]))]]
        if r.random() < .3: f.append([person("t", 45, year, **par, employment_income=30_000)])
    elif kind == "m":
        x = r.choice([dict(private_pension_income=8_000, dividend_income=12_000), dict(employment_income=20_000), dict(employment_income=0), dict(private_pension_income=11_000, dividend_income=3_000), dict(self_employment_income=-2_000, dividend_income=14_000)])
        a = r.choice([40, 73]); f = [[person("a", a, year, **ad, **x), person("b", r.choice([a, a, a - 3]), year, **ad, **{**x, **({} if r.random() < .7 else {"employment_income": 30_000})})]]
    elif kind == "g":
        g = r.choice([0, 5_000, 10_000, -100, 60_000]); a = r.choice([40, 70])
        f = [[person("a", a, year, **ad, capital_gains_before_response=g), person("b", r.choice([a, a - 1]), year, **ad, capital_gains_before_response=r.choice([g, g, 0]))]]
        if r.random() < .7: f.append([person("t", r.choice([a, 18, 30]), year, **ad, capital_gains_before_response=r.choice([g, 20_000]), employment_income=r.choice([0, 60_000]))])
    elif kind == "k":
        a = r.choice([60, 70, 80]); dis = {**ad, "is_severely_disabled_for_carers_allowance": True, "aa_category": "HIGHER"}
        f = [[person("a", a, year, **dis, pension_credit_reported=r.choice([0, 500])), person("b", r.choice([a, a - 5, a + 2]), year, **(dis if r.random() < .7 else ad), pension_credit_reported=r.choice([0, 500]), receives_carer_benefit=r.random() < .4)]]
        if r.random() < .7: f.append([person("t", r.choice([30, a]), year, **ad, receives_carer_benefit=r.random() < .8)])
    else:
        a = r.choice([28, 45]); f = [[person("a", a, year, **par, employment_income=r.choice([0, 12_000, 35_000, 90_000])), person("b", r.choice([a, a + 4]), year, **par, self_employment_income=r.choice([-3_000, 0, 15_000]))] + [person(f"c{k}", r.choice([0, 4, 11, 16]), year, childcare_expenses=r.choice([0, 6_000])) for k in range(r.choice([0, 1, 3]))]]
        if r.random() < .3: f.append([person("t", 75, year, **ad, private_pension_income=r.choice([0, 15_000]))])
    heads = None
    return kind, (region, f)
V = ["winter_fuel_payment", "pension_age_winter_heating_payment", "childcare_grant", "care_to_learn", "makes_marriage_allowance_election", "income_tax", "adult_index_cg", "capital_gains_tax",
 "is_cared_for_by_carer_benefit_recipient", "pension_credit", "severe_disability_minimum_guarantee_addition", "severe_disability_premium", "pension_age_severe_disability_premium", "housing_benefit_severe_disability_premium", "council_tax_reduction_severe_disability_premium",
 "universal_credit", "housing_benefit", "child_benefit", "winter_fuel_payment_charge", "household_tax", "household_benefits", "household_net_income"]
TOTAL = {"household_tax", "household_benefits", "household_net_income", "pension_credit", "universal_credit", "housing_benefit"}
@pytest.mark.parametrize("year", range(2015, 2031))
def test_draw(year):
    r = random.Random(338400 + 7 * year); H = [make(r, year) for _ in range(160)]; homes = [h for _, h in H]
    style = ("none", "family", "household")[year % 3]
    for region, fams in homes:
        allp = [p for f in fams for p in f]
        for f in fams:
            hd = r.choice([p for p in f if p["_id"][0] != "c"])
            for p in f:
                if style == "family": p["is_benunit_head"] = p is hd
        if style == "household":
            hd = r.choice([p for p in allp if p["_id"][0] != "c"])
            for p in allp: p["is_household_head"] = p is hd
    reform = year % 4 == 2
    new = run(homes, year, V, PA if reform else None)
    out = {v: {f"{h}/{o}/{i}": x for (h, o, i), x in new[v].items() if x} for v in V}
    b = base64.b64encode(lzma.compress(json.dumps(out).encode())).decode()
    pytest.fail(f"DUMP {year} " + b, pytrace=False)

def grant_cases(year):
    par = {"is_claimant_or_partner": True, "is_parent": True, "current_education": "TERTIARY", "childcare_grant_full_time_student": True}
    S = [-1, -5, 0, 9_727, 9_727.01, 19_000, 20_107.23, 20_107.24, 25_000, 28_914.47, 28_914.48, 40_000]
    r = random.Random(year); homes = []; keys = []
    for n in (1, 2):
        for x in S:
            for y in S:
                if y != -1 and x != -1 and r.random() < .6: continue
                ages = r.choice([(30, 30), (30, 30), (30, 30), (31, 30), (19, 19), (30.0, 30.0)]); ch = r.choice([5_000, 15_000, 30_000, 40_000]); hd = r.choice(["", "fa", "fb", "ha", "hb"]); w = r.choice([(1, 1), (1, 1), (1, 1), (1, 0), (0, 1)]); pay = r.choice([0, 0, 9_000, 25_000])
                f = [person("a", ages[0], year, **par, would_claim_childcare_grant=bool(w[0])), person("b", ages[1], year, **par, would_claim_childcare_grant=bool(w[1]))]
                f[0][A] = x; f[1][A] = y; f[1]["employment_income"] = pay
                f += [person(f"c{k}", 3 + k, year, childcare_expenses=ch / n) for k in range(n)]
                # all heads stated in every home, so that no entry is left to a default by issue 3350
                for i, p in enumerate(f): p["is_benunit_head"] = p["_id"] == ("b" if hd == "fb" else "a"); p["is_household_head"] = p["_id"] == ("b" if hd == "hb" else "a")
                homes.append(("NORTH_WEST", [f])); keys.append((n, x, y, ages, ch, hd, w, pay))
    return homes, keys
GV = ["childcare_grant", "childcare_grant_eligible", "household_net_income", "household_benefits", "universal_credit"]
@pytest.mark.parametrize("heads", [0, 1])
@pytest.mark.parametrize("year", [2021, 2025, 2026, 2027, 2029])
def test_grant(year, heads):
    homes, keys = grant_cases(year)
    if not heads:
        for _, fs in homes:
            for p in fs[0]: del p["is_benunit_head"], p["is_household_head"]
    new = run(homes, year, GV)
    out = {v: {f"{h}/{o}/{i}": x for (h, o, i), x in new[v].items() if x} for v in GV}
    b = base64.b64encode(lzma.compress(json.dumps(out).encode())).decode()
    pytest.fail(f"GRANT {year}.{heads} " + b, pytrace=False)
def test_charge():
    T = []
    for region in ("SCOTLAND", "NORTH_WEST"):
        for year in (2025, 2028):
            ad = {"is_claimant_or_partner": True}
            h = (region, [[person("a", 80, year, **ad, pension_credit_reported=500), person("b", 80, year, **ad, pension_credit_reported=500)], [person("t", 85, year, **ad, private_pension_income=50_000)]])
            h[1][0][0]["date_of_birth"] = (year - 80) * 10000 + 925; h[1][0][1]["date_of_birth"] = (year - 80) * 10000 + 501
            r = run([h], year, ["winter_fuel_payment", "pension_age_winter_heating_payment", "winter_fuel_payment_charge", "household_tax", "household_net_income"])
            T.append(f"CHARGE {region} {year} " + json.dumps({v: [[r[v][0, o, i] for i in "abt"] for o in (0, 1)] for v in r}))
    pytest.fail("\n".join(T), pytrace=False)
