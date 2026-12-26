import datetime, random, zlib
import pytest
from policyengine_uk.tests.zz_common_y import OLD, Old, OldPA, PA, run
A = "childcare_grant_assessed_dependants_income"
REG = ["NORTH_WEST", "LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
BASE = {"is_claimant_or_partner": False, "is_parent": False, "employment_income": 0, "private_pension_income": 0, "dividend_income": 0, "self_employment_income": 0, "pension_credit_reported": 0,
 "capital_gains_before_response": 0, "current_education": "NOT_IN_EDUCATION", "childcare_grant_full_time_student": False, "childcare_expenses": 0, A: -1,
 "receives_carer_benefit": False, "is_severely_disabled_for_carers_allowance": False, "attendance_allowance_reported": 0, "savings": 0}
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
        a = r.choice([60, 70, 80]); dis = {**ad, "is_severely_disabled_for_carers_allowance": True, "attendance_allowance_reported": 4_000}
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
    r = random.Random(7700 + year); H = [make(r, year) for _ in range(240)]; homes = [h for _, h in H]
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
    old = run(homes, year, V, (OldPA if reform else Old)) if OLD else new
    moved, flags, ordn, ordo = {}, [], {}, {}
    for v in V:
        ids = {}
        for (h, o, i) in new[v]: ids.setdefault(h, set()).add(i)
        for h, s in ids.items():
            s = sorted(s); N = [[new[v][h, o, i] for i in s] for o in (0, 1)]; O = [[old[v][h, o, i] for i in s] for o in (0, 1)]
            ordn[v] = ordn.get(v, 0) + (N[0] != N[1]); ordo[v] = ordo.get(v, 0) + (O[0] != O[1])
            for o in (0, 1):
                if max(abs(x - y) for x, y in zip(N[o], O[o])) > .01:
                    k = (v[:22], H[h][0]); moved[k] = moved.get(k, 0) + 1
                    near = lambda P, Q: max(abs(x - y) for x, y in zip(P, Q)) <= .011
                    if v != "adult_index_cg" and (not near(N[o], O[1 - o])): flags.append((v[:20], H[h][0], h, o, O, N[o]))
    dig = zlib.crc32(repr(sorted((v, k, x) for v in V for k, x in old[v].items())).encode())
    nz = {v[:12]: sum(1 for x in new[v].values() if x) for v in V[:12]}
    fl = {}
    for x in flags: fl.setdefault(x[:2], []).append(x)
    detail = ""
    for k, xs in fl.items():
        h = xs[0][2]; detail += f"\nFLAG {k} x{len(xs)} O={xs[0][4]} N={xs[0][5]} " + (repr([(p['_id'], p['age'], p[A], p['childcare_grant_full_time_student'], p['childcare_expenses'], p['employment_income']) for f in homes[h][1] for p in f]) if k[1] == "s" else "")
    pytest.fail(f"{year} heads={style} reform={reform} olddigest={dig:08x} moved={ {'/'.join(k): c for k, c in moved.items()} }\nnz={nz}\norder: " + str({v[:12]: (ordo[v], ordn[v]) for v in V if ordo[v] or ordn[v]}) + detail[:1500], pytrace=False)
