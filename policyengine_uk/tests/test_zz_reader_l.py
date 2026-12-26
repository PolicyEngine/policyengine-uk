"""Throwaway: worked-out ESA awards against separate counts."""
import random
from fractions import Fraction as F
from math import floor
import numpy as np
import pytest
from policyengine_uk import Simulation
A = "esa_contrib_assessed_"
# SI 2013/379 reg 62 at 15 April: main, under 25 in the assessment phase, support, work-related
R = {2015: ("73.10", "57.90", "36.20", "29.05"), 2016: ("73.10", "57.90", "36.20", "29.05"), 2017: ("73.10", "57.90", "36.20", "0"), 2018: ("73.10", "57.90", "37.65", "0"),
     2019: ("73.10", "57.90", "38.55", "0"), 2020: ("74.35", "58.90", "39.20", "0"), 2021: ("74.70", "59.20", "39.40", "0"), 2022: ("77.00", "61.05", "40.60", "0"),
     2023: ("84.80", "67.20", "44.70", "0"), 2024: ("90.50", "71.70", "47.70", "0"), 2025: ("92.05", "72.90", "48.50", "0"), 2026: ("95.55", "75.65", "50.35", "0")}
CB = {2015: (20.70, 13.70), 2018: (20.70, 13.70), 2020: (21.05, 13.95), 2022: (21.80, 14.45), 2024: (25.60, 16.95), 2025: (26.05, 17.25), 2026: (27.05, 17.90)}
REG = ["LONDON", "SCOTLAND", "WALES", "NORTH_EAST"]

def award(year, s, w, a, pension, age):
    m, y, sup, wr = map(F, R[year]); s = max(0, min(s, 52)); w = max(0, min(w, 52 - s)); a = max(0, min(a, 52 - s - w))
    red = F(floor(50 * max(F(0), F(str(pension)) - 85)), 100)
    return float(s * max(F(0), m + sup - red) + w * max(F(0), m + wr - red) + a * max(F(0), (y if age < 25 else m) - red))

def facts(s, w, a, pension=0): return {"esa_contrib_use_assessed_award": True, A + "conditions_met": True, A + "support_group_weeks": s, A + "work_related_group_weeks": w, A + "assessment_phase_weeks": a, A + "weekly_pension": pension}

def y_(d, year): return {k: {year: v} for k, v in d.items()}

def test_awards():
    rows = []
    for year in R:
        rng = random.Random(year); P, B, H, e = {}, {}, {}, []
        for i in range(300):
            s, w, a = rng.choice([0, 0, 1, 26, 52, 60, -3, rng.randrange(53)]), rng.choice([0, 0, 25, 52, rng.randrange(53)]), rng.choice([0, 13, rng.randrange(53)])
            pen = rng.choice([0, 0, -50, 85, 85.01, 85.03, round(rng.uniform(80, 420), 2), 366.1, 269.1]); age = rng.choice([18, 24, 25, 40, 64])
            P[f"p{i}"] = y_({"age": age, **facts(s, w, a, pen), "esa_contrib_reported": 1234}, year); B[f"b{i}"] = {"members": [f"p{i}"]}; H[f"h{i}"] = {"members": [f"p{i}"], **y_({"region": rng.choice(REG)}, year)}
            e.append(award(year, s, w, a, pen, age))
        g = np.asarray(Simulation(situation=dict(people=P, benunits=B, households=H)).calculate("esa_contrib", year), float); d = np.abs(g - e)
        rows.append(f"ZZ award {year} 300 agree {(d < .02).sum()} max gap {d.max():.3f} nil {(np.array(e) == 0).sum()} paid {sum(e):.0f}")
    pytest.fail("\n" + "\n".join(rows[i] + " | " + rows[i + 1][3:] for i in range(0, len(rows), 2)))

@pytest.mark.parametrize("year", list(CB))
def test_children(year):
    rng = random.Random(year); P, B, H, homes = {}, {}, {}, []
    for h in range(260):
        old = h % 7 == 0
        nm = [f"a{h}"]; P[nm[0]] = y_({"age": 70 if old else 45, "is_parent": True, "is_claimant_or_partner": True}, year); kids = []
        ages = sorted(rng.sample([1, 3, 5, 7, 8, 10, 11, 12, 14, 15, 16, 17, 18], rng.choice([1, 2, 3, 4, 5])), reverse=True)
        for c in ages:
            n = f"c{h}_{c}"; x = {"age": c, "is_claimant_or_partner": False}; wk = 0
            if c >= 16:
                x["current_education"] = "POST_SECONDARY"
                if rng.random() < .75:
                    wk = rng.choice([0, 1, 13, 26, 51, 52, rng.randrange(53)]); s = rng.randrange(wk + 1); pen = rng.choice([0, 0, 0, 1000]); x |= facts(s, wk - s, 0, pen)
                    if pen: wk = 0
            dis = rng.choice([0, 0, 0, 1, 2]) if c < 16 else 0
            if dis: x["dla_sc_category"] = ["", "MIDDLE", "HIGHER"][dis]
            P[n] = y_(x, year); nm.append(n); kids.append((c, wk, dis))
        B[f"b{h}"] = {"members": nm, **y_({"would_claim_uc": not old, "would_claim_pc": old, "would_claim_child_benefit": True}, year)}
        H[f"h{h}"] = {"members": nm, **y_({"region": rng.choice(REG)}, year)}; homes.append((old, kids))
    sim = Simulation(situation=dict(people=P, benunits=B, households=H)); par = sim.tax_benefit_system.parameters(f"{year}-06-01").gov.dwp
    uc, gc = par.universal_credit.elements.child, par.pension_credit.guarantee_credit.child
    lim = uc.limit.child_count
    out = {k: np.asarray(sim.calculate(k, year), float) for k in ("child_benefit", "uc_child_element", "child_minimum_guarantee_addition")}
    dd = np.asarray(sim.calculate("uc_individual_disabled_child_element", year, map_to="benunit"), float) + np.asarray(sim.calculate("uc_individual_severely_disabled_child_element", year, map_to="benunit"), float)
    pre = np.asarray(sim.calculate("uc_is_child_born_before_child_limit", year), bool); i = 0; bad = {k: [] for k in out}; part = 0
    for h, (old, kids) in enumerate(homes):
        i += 1; b = dict(zip([k[0] for k in kids], pre[i:i + len(kids)])); i += len(kids); part += any(0 < k[1] < 52 for k in kids)
        cb = u = p = 0
        for w in range(52):
            pr = [k for k in kids if w >= k[1]]
            for r, (c, _, dis) in enumerate(pr):
                cb += CB[year][r > 0]
                if r < lim or b[c]: u += (uc.first.higher_amount if r == 0 and b[c] else uc.amount) * 12 / 52
                p += (gc.first.addition if r == 0 and b[c] else gc.addition) + [0, gc.disability.addition, gc.disability.severe.addition][dis]
        for k, v in (("child_benefit", cb), ("uc_child_element", u), ("child_minimum_guarantee_addition", p)):
            if k[:2] == "uc" and old or k[:7] == "child_m" and (not old or year < 2019): continue
            if abs(out[k][h] - v) > .05: bad[k].append((round(out[k][h], 2), round(v, 2), kids))
    pytest.fail("\n" + "\n".join([f"ZZ child {year} homes 260 part-year {part} limit {lim} bad {({k: len(v) for k, v in bad.items()})}"] + [f"ZZ {k} {x}"[:380] for k, v in bad.items() for x in v[:2]]))


OUT = """household_net_income hbai_household_net_income household_tax household_benefits gov_balance gov_spending
universal_credit pension_credit housing_benefit income_support esa_income esa_contrib jsa_income child_tax_credit
working_tax_credit child_benefit council_tax_benefit income_tax national_insurance carers_allowance winter_fuel_allowance
uc_child_element uc_individual_child_element uc_disability_elements uc_LCWRA_element child_minimum_guarantee_addition minimum_guarantee
housing_benefit_non_dep_deductions household_benefits_individual_non_dep_deduction tax_free_childcare extended_childcare_entitlement
benefit_cap_reduction has_own_esa_award esa_includes_support_component income_support_eligible scottish_child_payment winter_heating_payment
is_qualifying_young_person_for_child_benefit is_qualifying_young_person_for_pension_credit social_security_income""".split()
REG = ["LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "SOUTH_WEST"]

def draw(rng, year, n=170):
    P, B, H = {}, {}, {}
    def put(d): return {k: {year: v} for k, v in d.items()}
    for h in range(n):
        members = []
        fams = rng.choice([1, 1, 2, 2, 3])
        for f in range(fams):
            names = []
            age = rng.choice([19, 22, 24, 25, 35, 45, 55, 64, 66, 70, 80])
            for a in range(rng.choice([1, 2])):
                n_ = f"p{h}_{f}_a{a}"
                x = {"age": age + a, "employment_income": rng.choice([0, 0, 1, 6000, 9500, 12570, 20000, 45000, 105000]),
                     "weekly_hours": rng.choice([0, 15, 16, 30, 40])}
                if rng.random() < .2: x["self_employment_income"] = rng.choice([-5000, 0, 8000])
                if rng.random() < .35: x["esa_contrib_reported"] = rng.choice([1, 2000, 4786.6, 7308.6, -10])
                if rng.random() < .15: x["esa_income_reported"] = rng.choice([1000, 5000])
                if rng.random() < .2: x["is_disabled_for_benefits"] = True
                if rng.random() < .1: x["is_carer_for_benefits"] = True; x["income_support_reported"] = 100
                if rng.random() < .1: x["pip_dl_category"] = "STANDARD"
                if rng.random() < .3 and age > 54: x["private_pension_income"] = rng.choice([3000, 5460, 19000])
                if age >= 66: x["state_pension_reported"] = rng.choice([0, 6000, 11500])
                if rng.random() < .15: x["savings_interest_income"] = rng.choice([50, 2000])
                P[n_] = put(x); names.append(n_)
            if f == 0 or rng.random() < .3:
                for c in range(rng.choice([0, 0, 1, 2, 3, 4])):
                    n_ = f"p{h}_{f}_c{c}"; ca = rng.choice([0, 2, 3, 6, 8, 9, 12, 15, 16, 17, 18, 19])
                    x = {"age": ca}
                    if ca >= 16:
                        x["current_education"] = rng.choice(["UPPER_SECONDARY", "POST_SECONDARY", "TERTIARY", "NOT_IN_EDUCATION"])
                        if rng.random() < .4: x["esa_contrib_reported"] = rng.choice([100, 3000])
                        if rng.random() < .2: x["employment_income"] = 4000
                    if rng.random() < .15: x["dla_sc_category"] = rng.choice(["MIDDLE", "HIGHER"])
                    P[n_] = put(x); names.append(n_)
            u = {"would_claim_uc": rng.random() < .6, "would_claim_pc": rng.random() < .8, "would_claim_housing_benefit": rng.random() < .7,
                 "would_claim_child_benefit": True}
            if rng.random() < .15: P[names[0]]["housing_benefit_reported"] = {year: 1}
            if rng.random() < .1: P[names[0]]["child_tax_credit_reported"] = {year: 1000}
            B[f"b{h}_{f}"] = {"members": names, **put({k: v for k, v in u.items()})}
            members += names
        H[f"h{h}"] = {"members": members, **put({"region": rng.choice(REG), "rent": rng.choice([0, 5000, 12000, 24000]),
             "tenure_type": rng.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_WITH_MORTGAGE", "OWNED_OUTRIGHT"]),
             "council_tax": rng.choice([0, 1500, 2500]), "mortgage_interest_repayment": rng.choice([0, 4000]), "mortgage_debt": rng.choice([0, 150000])})}
    return dict(people=P, benunits=B, households=H)


@pytest.mark.parametrize("year", [2015, 2016, 2019, 2022, 2024, 2025, 2026])
def test_same_as_reported(year):
    """A worked-out award against the same amount reported, with the group's answers entered."""
    s = draw(random.Random(year), year, 260); rng = random.Random(3 * year)
    for n, x in s["people"].items():
        if "_a" in n and "esa_contrib_reported" in x:
            pen = rng.choice([0, 0, 0, 120, 200, 900]); a = rng.choice([(52, 0, 0), (0, 52, 0), (26, 0, 13), (25, 0, 13), (0, 0, 13), (1, 25, 0), (0, 25, 13), (30, 22, 0)])
            x.update(y_(facts(*a, pen), year))
    X = Simulation(situation=s); keep = ("esa_contrib_reported_or_calculated", "esa_includes_support_component", "uc_limited_capability_for_WRA", "uc_limited_capability_for_work")
    v = {k: np.asarray(X.calculate(k, year)) for k in keep}; nil = np.asarray(X.calculate("has_assessed_esa_contrib_award", year)) & (v[keep[0]] == 0)
    Y = Simulation(situation=s); n = len(nil)
    Y.set_input("esa_contrib_use_assessed_award", year, np.zeros(n, bool)); Y.set_input("esa_contrib_reported", year, v[keep[0]])
    for k in keep[1:]: Y.set_input(k, year, v[k])
    hh = np.asarray(X.populations["person"].household.members_entity_id if hasattr(X.populations["person"].household, "members_entity_id") else X.populations["household"].members_entity_id)
    nilh = np.zeros(hh.max() + 1, bool); nilh[hh[nil]] = True; rows = []
    for k in OUT:
        d = np.asarray(X.calculate(k, year, map_to="household"), float) - np.asarray(Y.calculate(k, year, map_to="household"), float)
        m = np.abs(d) > .05
        if m.any(): rows.append(f"{k}:{(m & ~nilh).sum()}/{(m & nilh).sum()} [{d.min():.0f},{d.max():.0f}]")
    pytest.fail(f"\nZZ same {year} awards {int((v[keep[0]] > 0).sum())} nil {int(nil.sum())} homes {len(nilh)} differ(paid/nil): " + "; ".join(rows))
