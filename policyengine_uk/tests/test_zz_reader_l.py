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
    pytest.fail("\n" + "\n".join(rows))

@pytest.mark.parametrize("year", list(CB))
def test_children(year):
    rng = random.Random(year); P, B, H, homes = {}, {}, {}, []
    for h in range(260):
        old = h % 7 == 0
        nm = [f"a{h}"]; P[nm[0]] = y_({"age": 70 if old else 45, "is_parent": True, "is_claimant_or_partner": True}, year); kids = []
        ages = sorted(rng.sample([1, 3, 5, 7, 8, 10, 11, 12, 14, 15, 16, 17, 18, 19], rng.choice([1, 2, 3, 4, 5])), reverse=True)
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
            if k[:2] == "uc" and old or k[:7] == "child_m" and not old: continue
            if abs(out[k][h] - v) > .05: bad[k].append((round(out[k][h], 2), round(v, 2), kids))
    pytest.fail("\n" + "\n".join([f"ZZ child {year} homes 260 part-year {part} limit {lim} bad {({k: len(v) for k, v in bad.items()})}"] + [f"ZZ {k} {x}"[:380] for k, v in bad.items() for x in v[:3]]))
