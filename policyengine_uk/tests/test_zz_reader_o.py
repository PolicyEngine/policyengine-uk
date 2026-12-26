import hashlib, random
import numpy as np
import pytest
from policyengine_uk import Simulation

U = "housing_benefit_unused_bedrooms"
Q = "is_housing_benefit_qualifying_parent_or_carer"
AP = "is_housing_benefit_approved_foster_parent_without_placement"
LA = "is_looked_after_by_local_authority"
AD = "is_placed_for_adoption"
NAT = [("SOUTH_EAST", "MAIDSTONE"), ("WALES", "CARDIFF"), ("SCOTLAND", "LOTHIAN"), ("NORTHERN_IRELAND", "BELFAST")]
VS = ["housing_benefit", Q, "is_housing_benefit_young_individual", "housing_benefit_LHA_rate", "housing_benefit_LHA_allowed_bedrooms", "housing_benefit_LHA_additional_bedrooms", "universal_credit", "pension_credit", "benefit_cap_reduction", "best_start_grant", "best_start_foods", "northern_ireland_benefit_cap_payment", "council_tax_reduction", "household_benefits", "household_tax", "household_net_income"]
N = 24


def draw(y):
    r = random.Random(9100 + y)
    out = []
    for h in range(N):
        reg, brma = NAT[h % 4]
        a = r.choice([20, 27, 31, 33, 34, 35, 40, 52, 63, 70])
        fam = [{"age": a, "is_household_head": True, "housing_benefit_reported": 1, "employment_income": r.choice([0, 0, 4000, 14500, 23000]), "self_employment_income": r.choice([0, 0, 0, -2500, 1500]), "weekly_hours": r.choice([0, 0, 16, 35])}]
        if r.random() < 0.35:
            fam.append({"age": max(18, a + r.choice([-4, 0, 3])), "employment_income": r.choice([0, 0, 9000])})
        kind = r.choice(["ap", "ap", "la", "la", "ad", "none"])
        if kind == "ap":
            fam[-1][AP] = True
        elif kind != "none":
            c = {"age": r.choice([0, 5, 9, 14, 16]), "is_male": r.random() < 0.5, {"la": LA, "ad": AD}[kind]: True}
            if r.random() < 0.35:
                c.update({"dla_sc_middle_plus": True, "has_non_resident_overnight_carer": True})
            fam.append(c)
        for _ in range(r.choice([0, 0, 0, 1, 2, 3])):
            c = {"age": r.choice([1, 6, 9, 10, 13, 17]), "is_male": r.random() < 0.5, "current_education": "UPPER_SECONDARY"}
            if r.random() < 0.1:
                c.update({"dla_sc_middle_plus": True, "has_non_resident_overnight_carer": True})
            fam.append(c)
        fams = [fam]
        if r.random() < 0.3:
            f2 = [{"age": r.choice([19, 32, 45]), "employment_income": r.choice([0, 12000])}]
            if r.random() < 0.3:
                f2.append({"age": 4, LA: True})
            fams.append(f2)
        if reg == "SCOTLAND" and r.random() < 0.3:
            fam[0].update({"best_start_pregnancy_weeks": 26, "best_start_foods_pregnancy_paid_weeks": 20})
        hh = {"rent": r.choice([5000, 9000, 14000, 21000, 32000]), "tenure_type": r.choice(["RENT_PRIVATELY"] * 5 + ["RENT_FROM_COUNCIL"]), "brma": brma, "region": reg, "council_tax": 1700}
        nb = r.choice([None, 0, 1, 2, 3, 4])
        if nb is not None:
            hh["num_bedrooms"] = nb
        uc = r.random() < 0.15
        out.append((fams, hh, r.choice([None, 0, 0, 0, 1, 2]), uc))
    return out


def sim(homes, y, mode, has):
    P, B, H = {}, {}, {}
    for h, (fams, hh, u, uc) in enumerate(homes):
        mem = []
        for b, f in enumerate(fams):
            m = [f"p{h}_{b}_{i}" for i in range(len(f))]
            for n, g in zip(m, f):
                g = dict(g)
                if mode == "twin" and (LA in g or AD in g):
                    g.pop("has_non_resident_overnight_carer", None)
                P[n] = {k: {y: v} for k, v in g.items()}
            B[f"b{h}_{b}"] = {"members": m, "claims_universal_credit": {y: uc}, "would_claim_uc": {y: uc}}
            if mode == "twin":
                B[f"b{h}_{b}"][Q] = {y: False}
            mem += m
        H[f"h{h}"] = {"members": mem, **{k: {y: v} for k, v in hh.items()}}
        if mode == "entry" and has and u is not None:
            H[f"h{h}"][U] = {y: u}
    ref = {"gov.dwp.LHA.shared_accommodation_age_threshold": {"2015-01-01.2100-12-31": 40}} if y in (2018, 2029) else None
    return Simulation(situation={"people": P, "benunits": B, "households": H}, reform=ref)


def read(s, y):
    rows = [[] for _ in range(N)]
    hb = np.zeros(N)
    bu = np.asarray(s.populations["household"].members_entity_id)
    for v in VS:
        x = np.asarray(s.calculate(v, y))
        e = s.tax_benefit_system.get_variable(v).entity.key
        if e == "person":
            o = bu
        elif e == "benunit":
            o = np.zeros(len(x), int)
            o[np.asarray(s.populations["benunit"].members_entity_id)] = bu
        else:
            o = np.arange(N)
        for i, k in enumerate(o):
            val = float(x[i])
            rows[k].append("0" if val == 0 else repr(val))
            if v == "housing_benefit":
                hb[k] += val
    return [hashlib.md5("|".join(r).encode()).hexdigest()[:6] for r in rows], hb


def test_drawn():
    t = []
    for y in range(2015, 2031):
        homes = draw(y)
        s = sim(homes, y, "plain", False)
        has = U in s.tax_benefit_system.variables
        ph, phb = read(s, y)
        if has:
            eh, ehb = read(sim(homes, y, "entry", True), y)
        else:
            th, thb = read(sim(homes, y, "twin", False), y)
            pick = [homes[h][2] == 0 for h in range(N)]
            eh = [th[h] if pick[h] else ph[h] for h in range(N)]
            ehb = np.where(pick, thb, phb)
        t.append(f"P{y} " + " ".join(ph))
        t.append(f"E{y} " + " ".join(eh))
        t.append(f"A{y} " + " ".join(f"{h}:{'n' if homes[h][2] is None else homes[h][2]}:{phb[h]:.0f}>{ehb[h]:.0f}" for h in range(N) if abs(phb[h] - ehb[h]) > 0.004) + f" | sum {phb.sum():.2f} {ehb.sum():.2f}")
    pytest.fail("TABLE\n" + "\n".join(t))
