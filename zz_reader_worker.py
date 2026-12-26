"""usage: worker.py ROOT YEAR OUT MODE"""
import sys, random, json
root, year, out, mode = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
sys.path.insert(0, root)
import numpy as np
import policyengine_uk
assert policyengine_uk.__file__.startswith(root + "/"), policyengine_uk.__file__
from policyengine_uk import Simulation
from policyengine_uk.system import system
NEW = "carers_allowance_supplement"
HAS = NEW in system.variables
LIMIT = {2015: 110, 2016: 110, 2017: 116, 2018: 120, 2019: 123, 2020: 128, 2021: 128, 2022: 132, 2023: 139, 2024: 151, 2025: 196}
REG = {"SCOTLAND": "SCOTLAND", "WALES": "WALES", "NORTHERN_IRELAND": "NORTHERN_IRELAND", "ENGLAND": "NORTH_WEST"}

def homes(n, seed):
    r = random.Random(seed); hs = []
    lim = LIMIT.get(year, 204) * 52
    for i in range(n):
        country = r.choices(list(REG), [6, 1, 1, 2])[0]
        def adult(old, carer):
            a = {"age": r.choice([66, 67, 68, 70, 76, 80, 88]) if old else r.choice([18, 24, 31, 40, 52, 61])}
            a["care_hours"] = r.choice([35, 40, 60]) if carer else r.choice([0, 0, 0, 20, 34, 35])
            a["employment_income"] = r.choices([0, 900, 3000, 6500, lim, lim + 1, 12570, 20000, 43000, 100500, 130000], [8, 1, 1, 2, 2, 1, 1, 1, 1, .4, .3])[0]
            a["self_employment_income"] = r.choices([0, -5000, 500, 4000, 15000], [10, 1, 1, 1, 1])[0]
            a["private_pension_income"] = r.choices([0, 3000, 7651, 8200, 12000, 15000, 26000, 60000], [5, 2, 2, 2, 2, 2, 1, 1] if old else [12, 1, 1, 1, 1, 1, .5, .3])[0]
            a["state_pension"] = r.choice([0, 0, 1000, 3000, 6000, 9500]) if old else 0
            a["savings_interest_income"] = r.choices([0, 300, 4000, 6000], [10, 2, 1, 1])[0]
            a["property_income"] = r.choices([0, 700, 6000, 12000], [12, 1, 1, 1])[0]
            a["dividend_income"] = r.choices([0, 400, 5000], [12, 1, 1])[0]
            a["miscellaneous_income"] = r.choices([0, 1500], [14, 1])[0]
            a["weekly_hours"] = 0 if a["employment_income"] + a["self_employment_income"] <= 0 else r.choice([10, 16, 30, 37])
            a["employee_pension_contributions"] = r.choices([0, 600], [8, 1])[0] if a["employment_income"] > 3000 else 0
            a["gift_aid"] = r.choices([0, 200], [14, 1])[0]
            a["esa_contrib_reported"] = 0 if old else r.choices([0, 3000], [12, 1])[0]
            a["esa_income_reported"] = 0 if old else r.choices([0, 2000], [10, 1])[0]
            a["jsa_income_reported"] = 0 if old else r.choices([0, 1500], [14, 1])[0]
            a["blind_persons_allowance"] = 0
            del a["blind_persons_allowance"]
            return a
        fams = []
        for k in range(r.choices([1, 2], [3, 1])[0]):
            old = r.random() < .45; people = [adult(old, r.random() < .65)]
            if r.random() < .5: people.append(adult(old if r.random() < .8 else not old, r.random() < .4))
            for a in people: a["is_claimant_or_partner"] = True
            for c in range(r.choices([0, 1, 2], [6, 2, 1])[0]):
                people.append({"age": r.choice([1, 6, 12]), "care_hours": 0, "is_claimant_or_partner": False})
            b = {"would_claim_uc": r.random() < .35, "claims_all_entitled_benefits": True}
            wtc = r.random() < .3
            people[0]["working_tax_credit_reported"] = 1 if wtc else 0
            people[0]["child_tax_credit_reported"] = 1 if wtc else 0
            fams.append((people, b))
        h = {"country": country, "region": REG[country], "tenure_type": r.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"]), "council_tax": r.choice([900, 1500, 2600]), "savings": r.choices([0, 5000, 9000, 14000], [6, 1, 1, 1])[0]}
        h["rent"] = 0 if h["tenure_type"] == "OWNED_OUTRIGHT" else r.choice([5000, 9000, 14000])
        hs.append((fams, h))
    return hs

def situation(hs, extra=None):
    at = lambda d: {k: {year: v} for k, v in d.items()}
    P, B, H = {}, {}, {}
    for i, (fams, h) in enumerate(hs):
        names = []
        for k, (people, b) in enumerate(fams):
            mem = []
            for j, a in enumerate(people):
                n = f"p{i}_{k}_{j}"; P[n] = at({**a, **(extra or {})}); mem.append(n)
            B[f"b{i}_{k}"] = {"members": mem, **at(b)}; names += mem
        H[f"h{i}"] = {"members": names, **at(h)}
    return {"people": P, "benunits": B, "households": H}

OUT = """carers_allowance carer_support_payment scottish_carer_supplement social_security_income income_tax national_insurance income_support jsa_income esa_income pension_credit housing_benefit working_tax_credit child_tax_credit tax_credits universal_credit council_tax_benefit household_benefits hbai_benefits household_net_income hbai_household_net_income gov_spending household_tax marriage_allowance uc_earned_income uc_unearned_income income_support_applicable_income housing_benefit_applicable_income pension_credit_income council_tax_reduction_applicable_income council_tax_reduction_net_earnings housing_benefit_net_earnings income_support_net_earnings tax_credits_current_year_income housing_benefit_non_dep_deductions child_benefit CB_HITC winter_fuel_allowance pre_budget_change_household_net_income""".split()
WF = "winter_fuel_allowance"
def run(sit, names, reform=None):
    sim = Simulation(situation=sit, reform=reform); d = {}
    for v in names:
        if v not in system.variables: continue
        d[v] = np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
    return d

zero = {"scottish_carer_supplement": 0, **({NEW: 0} if HAS else {})}
if mode == "draw":
    hs = homes(240, 77_000 + year); res = {}
    names = OUT + [NEW]
    for tag, extra, reform in (("asis", None, None), ("zero", zero, None),
        ("ref", None, {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {f"{year}-01-01.2100-12-31": 9000}, "gov.hmrc.income_tax.rates.scotland.pre_starter_rate" if False else "gov.social_security_scotland.carer_support_payment.supplement": {f"{year}-01-01.2100-12-31": 0}})):
        for v, x in run(situation(hs, extra), names, reform).items(): res[f"{tag}|{v}"] = x
    np.savez(out, **res)
elif mode == "supplied":
    r = random.Random(year); hs = homes(170, 55_000 + year); res = {}; names = OUT + [NEW]
    PRE = "income_tax_before_winter_fuel_payment_charge"
    for (fams, h) in hs:
        for people, b in fams:
            for a in people:
                pay = a.get("employment_income", 0)
                a["_paye"] = r.choice([-1, 0, round(.2 * max(0, pay - 12570), 2), round(.1 * pay, 2)]) if pay > 0 else -1
                a["_pre"] = r.choice([0, 0, 600, 2500, -300, 9000]); a["_leg"] = r.choice([0, 400, 2000])
    def put(m, extra):
        out_ = []
        for fams, h in hs:
            nf = []
            for people, b in fams:
                np_ = []
                for a in people:
                    c = {k: v for k, v in a.items() if not k.startswith("_")}
                    for src_, dst in m.items(): c[dst] = a[src_]
                    c.update(extra or {}); np_.append(c)
                nf.append((np_, b))
            out_.append((nf, h))
        return out_
    for tag, m in (("paye", {"_paye": "employment_income_tax_paid"}), ("pre", {"_pre": PRE}), ("leg", {"_leg": "legacy_means_test_income_tax"}), ("both", {"_paye": "employment_income_tax_paid", "_pre": PRE})):
        for z, extra in (("asis", None), ("zero", zero)):
            for v, x in run(situation(put(m, extra)), names).items(): res[f"{tag}|{z}|{v}"] = x
    np.savez(out, **res)
elif mode == "detail":
    r = random.Random(year); hs = homes(170, 55_000 + year)
    for (fams, h) in hs:
        for people, b in fams:
            for a in people:
                pay = a.get("employment_income", 0)
                a["_paye"] = r.choice([-1, 0, round(.2 * max(0, pay - 12570), 2), round(.1 * pay, 2)]) if pay > 0 else -1
                a["_pre"] = r.choice([0, 0, 600, 2500, -300, 9000]); a["_leg"] = r.choice([0, 400, 2000])
    f = []; k = {2025: 92, 2022: 150}[year]; fams, h = hs[k]
    f.append(str(h)); f += [str([{x: y for x, y in a.items() if y} for a in people])[:390] + str(b) for people, b in fams]
    P_ = ["carers_allowance", "carer_support_payment", NEW, "income_tax", "makes_marriage_allowance_election", "marriage_allowance", "legacy_means_test_uncounted_benefit_income_tax", "legacy_means_test_deducted_income_tax", "legacy_means_test_uncounted_income_tax_without_earnings", "legacy_means_test_income_tax", "employment_income_tax_paid", "housing_benefit_net_earnings"]
    B_ = ["housing_benefit", "housing_benefit_applicable_income", "pension_credit", "pension_credit_income", "council_tax_benefit"]
    for tag, src_, dst in (("paye", "_paye", "employment_income_tax_paid"), ("none", "_paye", None), ("leg", "_leg", "legacy_means_test_income_tax")):
        for z in ("asis", "zero"):
            hh = [([{**{q: w for q, w in a.items() if not q.startswith("_")}, **({dst: a[src_]} if dst else {}), **(zero if z == "zero" else {})} for a in people], b) for people, b in fams]
            s_ = Simulation(situation=situation([(hh, h)]))
            f.append(f"{tag} {z} " + " ".join(f"{v[-34:]}={np.round(np.asarray(s_.calculate(v, year), dtype=float), 2).tolist()}" for v in P_ + B_ if v in system.variables))
    np.savez(out, d=np.array(f))
elif mode == "pens":
    hs = homes(240, 77_000 + year)
    sim = Simulation(situation=situation(hs)); cas = np.asarray(sim.calculate(NEW, year)); t0 = np.asarray(sim.calculate("income_tax", year, map_to="household"), dtype=float)
    i = 0
    for fams, h in hs:
        for people, b in fams:
            for a in people:
                a["private_pension_income"] = a.get("private_pension_income", 0) + float(cas[i]); i += 1
    t1 = np.asarray(Simulation(situation=situation(hs, zero)).calculate("income_tax", year, map_to="household"), dtype=float)
    np.savez(out, a=t0, b=t1, cas=cas)
elif mode == "alone":
    hs = homes(45, 12_000 + year); names = OUT + [NEW]; al = run(situation(hs), names); d = []
    for k in range(45):
        o = run(situation(hs[k:k + 1]), names)
        d += [f"{k}:{v}:{al[v][k]:.2f}/{o[v][0]:.2f}" for v in o if abs(al[v][k] - o[v][0]) > .02]
    np.savez(out, d=np.array(d or [""]))
elif mode == "time":
    import time, resource
    hs = homes(1500, 3_000 + year); sit = situation(hs); Simulation(situation=situation(hs[:5])).calculate("household_net_income", year)
    sim = Simulation(situation=sit); t = time.time(); sim.calculate("household_net_income", year); t = time.time() - t
    np.savez(out, t=t, m=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6)
elif mode == "facts":
    def one(y, people, home=None, uc=True, reform=None, benunit=None):
        at = lambda d: {k: {y: v} for k, v in d.items()}
        ns_ = [f"p{i}" for i in range(len(people))]
        s = Simulation(situation={"people": {n: at(p) for n, p in zip(ns_, people)}, "benunits": {"b": {"members": ns_, **at({"would_claim_uc": uc})}}, "households": {"h": {"members": ns_, **at({"country": "SCOTLAND", **(home or {})})}}}, reform=reform)
        return lambda v: round(float(np.asarray(s.calculate(v, y, map_to="household"))[0]), 2) if v in system.variables else None
    C = {"age": 40, "care_hours": 40}; f = []
    def add_(n, g, vs): f.append(n + " " + " ".join(f"{v}={g(v)}" for v in vs))
    N = "household_net_income"; SC = "scottish_carer_supplement"
    add_("2018 carer", one(2018, [C]), ["carers_allowance", NEW, N])
    add_("2025 w10000", one(2025, [{**C, "employment_income": 10000}]), [NEW, "income_tax", N])
    ten = {"age": 70, "care_hours": 40, "private_pension_income": 15000, "state_pension": 0}; H9 = {"tenure_type": "RENT_FROM_COUNCIL", "rent": 9000}
    for y in (2025, 2026): add_(f"{y} tenant70 (UC off)", one(y, [ten], H9, False), ["housing_benefit", "income_tax", N]); add_(f"{y} same, supplements 0", one(y, [{**ten, **zero}], H9, False), ["housing_benefit", "income_tax", N])
    pt = {"age": 70, "care_hours": 35, "employment_income": 12570, "self_employment_income": 500, "private_pension_income": 8200, "savings_interest_income": 6000, "state_pension": 0}
    add_("2027 tenant", one(2027, [pt], {**H9, "council_tax": 1500}, False), ["housing_benefit", "council_tax_benefit", N, "income_tax"])
    ma = [{**C, "private_pension_income": 9500}, {"age": 40, "employment_income": 12000, "care_hours": 0}]
    add_("2022 couple", one(2022, ma), ["uc_earned_income", "income_tax", "marriage_allowance", N]); add_("2022 couple, 0", one(2022, [{**ma[0], **zero}, ma[1]]), ["uc_earned_income", "income_tax", "marriage_allowance", N])
    add_("run-on 345.80 no override", one(2026, [{"age": 40, "care_hours": 0, "carer_support_payment": 345.8, **({NEW: 304.65} if HAS else {})}]), [NEW, SC])
    rf = {"gov.social_security_scotland.carer_support_payment.supplement": {"2026-01-01.2100-12-31": 0}}
    add_("2026 carer", one(2026, [C]), ["carer_support_payment", NEW, SC, "household_benefits"]); add_("2026 carer, weekly ended", one(2026, [C], reform=rf), ["carer_support_payment", NEW, SC, "household_benefits"])
    nd = one(2022, [C]); add_("2027 CA entered", one(2027, [{**C, "care_hours": 0, "carers_allowance": 4600}]), [NEW, SC])
    np.savez(out, d=np.array(f))
elif mode == "all":
    hs = homes(70, 991_000 + year); sim = Simulation(situation=situation(hs)); res = {}; bad = []
    for v, x in system.variables.items():
        if x.value_type not in (float, int, bool) or str(x.definition_period) not in ("year", "YEAR", "DateUnit.YEAR"): continue
        try: res[v] = np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
        except Exception as e: bad.append(v)
    res["__bad"] = np.array(bad); np.savez(out, **res)
