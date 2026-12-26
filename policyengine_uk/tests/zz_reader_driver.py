"""Throwaway driver: runs under whichever tree is first on PYTHONPATH."""
import json, logging, pickle, random, sys
import numpy as np
logging.disable(logging.WARNING)
import policyengine_uk
from policyengine_uk import Simulation

TFC = "tax_free_childcare_"
NINE = ["uc_is_in_startup_period", "uc_is_adopter_in_first_year", "uc_is_responsible_foster_parent_of_child_under_one",
        TFC + "self_employment_start_up_period", TFC + "qualifying_temporary_absence", TFC + "on_adoption_leave",
        TFC + "on_carers_leave", TFC + "on_qualifying_leave", TFC + "on_shared_parental_leave"]
EXEMPT = "uc_is_in_pregnancy_or_post_confinement_period"
SIX = [EXEMPT, "lifetime_isa_withdrawals", "lifetime_isa_withdrawals_towards_first_home", "best_start_pregnancy_weeks", "best_start_foods_pregnancy_paid_weeks"]
BABIES = "best_start_expected_babies"
DEF = {**{n: False for n in NINE}, EXEMPT: False, **{n: 0 for n in SIX[1:]}}
OUT = ["uc_mif_applies", "universal_credit", "tax_free_childcare", "extended_childcare_entitlement", "targeted_childcare_entitlement",
       "universal_childcare_entitlement", "scottish_child_payment", "best_start_grant", "best_start_foods", "cost_of_living_support_payment",
       "warm_home_discount", "lifetime_isa_withdrawal_charge", "housing_benefit", "pension_credit", "child_benefit", "working_tax_credit",
       "child_tax_credit", "council_tax_benefit", "free_school_meals", "income_tax", "national_insurance", "household_tax", "household_benefits",
       "household_net_income"]
REG = ["LONDON", "NORTH_WEST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def homes(year, r, count):
    s = {"people": {}, "benunits": {}, "households": {}}; tags = []
    for h in range(count):
        members, tag = [], set()
        plain = h % 4 == 0
        for f in range(r.choice([1, 1, 2])):
            names = []
            for a in range(r.choice([1, 1, 2])):
                me = {"age": r.choice([17, 18, 21, 24, 25, 35, 50, 64, 66, 70]), "employment_income": r.choice([0, 0, 1, 3_000, 9_000, 25_000, 99_999, 100_000, 100_001])}
                x = r.random()
                if x < 0.6:
                    me.update(self_employment_income=r.choice([-5_000, 0, 1, 1_000, 4_000, 9_000, 15_000, 30_000]), hours_worked=r.choice([0, 800, 1_900]), employment_status="FT_SELF_EMPLOYED", employment_income=r.choice([0, 0, 0, 3_000]))
                elif x < 0.75:
                    me.update(current_education="TERTIARY", is_in_full_time_education=True, employment_income=0)
                if r.random() < 0.15: me["private_pension_income"] = r.choice([2_000, 12_000])
                if r.random() < 0.1: me["uc_is_foster_parent_or_new_friend_or_family_carer"] = True; tag.add("placement")
                if r.random() < 0.08: me["uc_limited_capability_for_WRA"] = True
                if not plain:
                    for n in r.sample(NINE, r.choice([0, 1, 1, 2])): me[n] = True; tag.add(n.replace(TFC, "tfc_"))
                    if r.random() < 0.15:
                        n = r.choice(SIX); me[n] = {EXEMPT: True, SIX[1]: 8_000, SIX[2]: 5_000, SIX[3]: 26, SIX[4]: 20}[n]; tag.add("3291:" + n[:16])
                nm = f"p{h}_{f}_{a}"; s["people"][nm] = me; names.append(nm)
            for c in range(r.choice([0, 0, 1, 1, 2, 3])):
                age = r.choice([0, 1, 2, 2, 3, 4, 9, 12, 16]); nm = f"c{h}_{f}_{c}"
                s["people"][nm] = {"age": age, "childcare_expenses": r.choice([0, 5_000, 10_000]) if age < 11 else 0}; names.append(nm)
            s["benunits"][f"b{h}_{f}"] = {"members": names, "would_claim_uc": r.random() < 0.7, "would_claim_tfc": r.random() < 0.8, "would_claim_extended_childcare": r.random() < 0.8, "benunit_reported_capital": r.choice([0, 0, 0, 6_000, 6_001, 16_000, 16_001])}
            members += names
        s["households"][f"h{h}"] = {"members": members, "region": r.choice(REG), "rent": r.choice([0, 0, 6_000, 12_000]), "council_tax": r.choice([0, 1_500]), "tenure_type": "RENT_PRIVATELY"}
        tags.append("+".join(sorted(tag)) or "none")
    return s, tags


def dated(s, start, mode, n):
    out = {}
    for t, items in s.items():
        out[t] = {}
        for k, v in items.items():
            d = {}
            for q, x in v.items(): d[q] = x if q == "members" else {start: x}
            if t == "people" and mode != "blank":
                for q, z in DEF.items():
                    if any(q in p for p in s["people"].values()):
                        x = v.get(q, z)
                        d[q] = {start: x, **{y: (x if mode == "every" else z) for y in range(start + 1, start + n)}}
            out[t][k] = d
    return out


REFORM = {"gov.dwp.universal_credit.means_test.reduction_rate": {"2015-01-01.2100-12-31": 0.4}, "gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2015-01-01.2100-12-31": 9_000}}


def drawn(seed, count, n, starts):
    res = {}
    for start in starts:
        s, tags = homes(start, random.Random(f"{seed}-{start}"), count)
        res[start, "homes"] = (s, tags)
        for mode in ("blank", "nothing", "every") + (("reform",) if start % 3 == 1 else ()):
            sim = Simulation(situation=dated(s, start, "blank" if mode == "reform" else mode, n), reform=REFORM if mode == "reform" else None)
            res[start, mode] = {(v, y): np.asarray(sim.calculate(v, y, map_to="household"), dtype=float) for v in OUT for y in range(start, start + n)}
    return res


def ex(fn):
    try: return fn()
    except Exception as e: return f"{type(e).__name__}: {str(e)[:110]}"


def situation(people, units, homes_):
    return dict(people=people, benunits=units, households=homes_)


def fixed():
    L = {}
    def trader(y, p=4_000, **k): return {"age": {y: 35}, "self_employment_income": {y: p}, "hours_worked": {y: 1_900}, "employment_status": {y: "FT_SELF_EMPLOYED"}, **k}
    def singles(y, ps, region="LONDON", **b):
        return situation(ps, {n: {"members": [n], "would_claim_uc": {y: True}, **b} for n in ps}, {n: {"members": [n], "region": {y: region}} for n in ps})
    def rd(sim, names, years, i=None): return {v: [np.round(np.asarray(sim.calculate(v, y), dtype=float), 2).tolist() for y in years] for v in names}
    UP = NINE[0]; FO = NINE[2]; PL = "uc_is_foster_parent_or_new_friend_or_family_carer"; LISA = SIX[1]
    # 1 months: A enters May, B October
    for label, (a, b) in {"AMay BOct": ({"2026-05": True}, {"2026-10": True}), "AMay only": ({"2026-05": True}, {}), "A2026 BOct": ({2026: True}, {"2026-10": True}), "AOct BMay": ({"2026-10": True}, {"2026-05": True}), "AMay B2026": ({"2026-05": True}, {2026: True}), "Aall12 BOct": ({f"2026-{m:02d}": True for m in range(1, 13)}, {"2026-10": True}), "A2026 B2027": ({2026: True}, {2027: True}), "Afy BOct": ({"year:2026:2": True}, {"2027-10": True})}.items():
        def go():
            sim = Simulation(situation=singles(2026, {"a": trader(2026, **{UP: a}), "b": trader(2026, **({UP: b} if b else {}))}))
            return rd(sim, [UP, "universal_credit"], (2026, 2027))
        L["months " + label] = ex(go)
        def go2():
            w = lambda d: {k: 8_000 for k in d}
            sim = Simulation(situation=singles(2026, {"a": {"age": {2026: 25}, LISA: w(a)}, "b": {"age": {2026: 25}, **({LISA: w(b)} if b else {})}}))
            return rd(sim, ["lifetime_isa_withdrawal_charge"], (2026, 2027))
        L["isa months " + label] = ex(go2)
    # 2 covid
    for region in ("LONDON", "NORTHERN_IRELAND"):
        L["covid " + region] = ex(lambda: rd(Simulation(situation=singles(2018, {"never": trader(2018), "s18": trader(2018, **{UP: {2018: True}}), "s19": trader(2018, **{UP: {2019: True}}), "s20": trader(2018, **{UP: {2020: True}}), "loss": trader(2018, -3_000), "big": trader(2018, 14_000)}, region)), ["uc_mif_applies", "universal_credit", "household_net_income"], range(2018, 2024)))
    # 3 foster student and trader
    st = {"age": {2026: 25}, "current_education": {2026: "TERTIARY"}, "is_in_full_time_education": {2026: True}}
    L["foster"] = ex(lambda: rd(Simulation(situation=singles(2026, {"st none": st, "st inf": {**st, FO: {2026: True}}, "st inf+pl27": {**st, FO: {2026: True}, PL: {2027: True}}, "st inf+pl26": {**st, FO: {2026: True}, PL: {2026: True}}, "tr inf": trader(2026, **{FO: {2026: True}}), "tr inf+pl26": trader(2026, **{FO: {2026: True}, PL: {2026: True}}), "tr pl": trader(2026, **{PL: {2026: True}})})), ["universal_credit", "uc_mif_applies", "warm_home_discount"], (2026, 2027, 2028)))
    # 4 cost of living
    def col(reform=None, y0=2021, region="LONDON"):
        ps = {"s21": trader(y0, 4_000, **{UP: {2021: True}}), "s22": trader(y0, 4_000, **{UP: {2022: True}}), "s22 rich22": trader(y0, 4_000, **{UP: {2022: True}}), "s22 unused": {"age": {y0: 35}, UP: {2022: True}}, "s22 unused rich22": {"age": {y0: 35}, UP: {2022: True}, "employment_income": {2021: 0, 2022: 40_000, 2023: 0}}, "none rich22": {"age": {y0: 35}, "employment_income": {2021: 0, 2022: 40_000, 2023: 0}}, "none": {"age": {y0: 35}}, "s23": trader(y0, 4_000, **{UP: {2023: True}}), "false23": trader(y0, 4_000, **{UP: {2022: True, 2023: False}}), "none poor22": {"age": {y0: 35}, "employment_income": {2021: 0, 2022: 0, 2023: 40_000}}}
        ps["s22 rich22"]["self_employment_income"] = {2021: 4_000, 2022: 40_000, 2023: 20_000}
        sim = Simulation(situation=singles(y0, ps, region), reform=reform)
        return rd(sim, ["cost_of_living_means_tested_payment"], (2021, 2022, 2023, 2024))
    L["col"] = ex(col)
    A = "gov.treasury.cost_of_living_support.means_tested_households.amount"
    L["col amount0"] = ex(lambda: col({A: {"2015-01-01.2100-12-31": 0}}))
    L["col amount1200"] = ex(lambda: col({A: {"2023-01-01.2023-12-31": 1_200}}))
    # 5 childcare examples
    def fam(region, facts, kids, uc, y=2026, profit=4_000, partner=None, ctry=None):
        p = {"a": trader(y, profit, **{f: {y: True} for f in facts})}
        if partner is not None: p["z"] = {"age": {y: 35}, "employment_income": {y: partner}}
        for i, ag in enumerate(kids): p[f"c{i}"] = {"age": {y: ag, y + 1: ag}, "childcare_expenses": {k: ctry or 5_000 for k in range(y, y + 3)}}
        m = list(p)
        sim = Simulation(situation=situation(p, {"b": {"members": m, "would_claim_uc": {y: uc}, "would_claim_tfc": {y: True}, "would_claim_extended_childcare": {y: True}}}, {"h": {"members": m, "region": {y: region}}}))
        return {v: [round(float(np.sum(sim.calculate(v, k))), 2) for k in (y, y + 1)] for v in ("tax_free_childcare", "extended_childcare_entitlement", "universal_credit", "household_net_income")}
    SU, AB, CL = NINE[3], NINE[4], NINE[6]
    L["lone startup"] = ex(lambda: fam("LONDON", [SU], [2], False))
    L["lone startup wales"] = ex(lambda: fam("WALES", [SU], [2], False))
    L["lone 2 kids"] = ex(lambda: fam("LONDON", [SU], [2, 2], False, ctry=10_000))
    L["lone startup uc"] = ex(lambda: fam("LONDON", [SU], [2], True))
    L["lone startup+uc startup uc"] = ex(lambda: fam("LONDON", [SU, UP], [2], True))
    L["absence"] = ex(lambda: fam("LONDON", [AB], [2], False, profit=0))
    L["carers NI couple 100000"] = ex(lambda: fam("NORTHERN_IRELAND", [CL], [2], False, profit=0, partner=100_000, ctry=10_000))
    L["carers NI couple 100001"] = ex(lambda: fam("NORTHERN_IRELAND", [CL], [2], False, profit=0, partner=100_001, ctry=10_000))
    L["2019 startup into covid"] = ex(lambda: fam("LONDON", [SU, UP], [2], True, y=2019))
    return L


if __name__ == "__main__":
    out, what, count, n = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    r = dict(path=policyengine_uk.__file__, fixed=fixed()) if what == "fixed" else dict(path=policyengine_uk.__file__, drawn=drawn("d", count, n, [int(what)]))
    pickle.dump(r, open(out + ".tmp", "wb")); import os; os.rename(out + ".tmp", out)
