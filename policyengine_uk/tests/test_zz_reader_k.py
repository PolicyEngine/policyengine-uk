import base64, json, zlib
from functools import cache
from unittest.mock import patch
import numpy as np, pytest
from policyengine_uk import CountryTaxBenefitSystem, Simulation


@cache
def system():
    return CountryTaxBenefitSystem()


def sim_of(sit):
    with patch("policyengine_uk.simulation.CountryTaxBenefitSystem", side_effect=system().clone):
        return Simulation(situation=sit)


def out(tag, rows):
    s = base64.b85encode(zlib.compress(json.dumps(rows).encode(), 9)).decode()
    return "\n".join(f"{tag}:{i:03d}:{s[k:k+380]}" for i, k in enumerate(range(0, len(s), 380)))


OUT = ["housing_benefit_non_dep_deductions", "housing_benefit", "housing_benefit_eligible_rent", "universal_credit"]


def draw(year, n, rng):
    P, B, H = {}, {}, {}
    homes = []
    for h in range(n):
        nt = int(rng.choice([2, 2, 2, 3, 4]))
        kind = rng.choice(["full", "full", "full", "short", "personal", "none"])
        ten = str(rng.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY"], p=[.6, .25, .15]))
        reg = str(rng.choice(["NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "LONDON"]))
        bill = int(rng.integers(20, 160)) * 100
        cuts = np.sort(rng.integers(0, bill // 100 + 1, nt - 1)) * 100
        direct = [int(x) for x in np.diff([0, *cuts, bill])]
        if rng.random() < .3:
            z = int(rng.integers(1, nt)); direct[0] += direct[z]; direct[z] = 0
        mem, info = [], []
        for t in range(nt):
            age = int(rng.choice([25, 40, 60, 70, 80]))
            couple = rng.random() < .35
            lod = int(rng.choice([0, 0, 1000, 2000])) if t else 0
            fam = []
            for a in range(1 + couple):
                nm = f"h{h}t{t}{'ab'[a]}"
                p = dict(age=age, is_household_head=t == 0 and a == 0, is_claimant_or_partner=True,
                         is_liable_for_household_rent=bool(a == 0 or rng.random() < .6))
                if rng.random() < .2: p["employment_income"] = int(rng.integers(1, 200)) * 100
                if rng.random() < .1: p["self_employment_income"] = int(rng.integers(-50, 100)) * 100
                if a == 0 and lod: p["rent_paid_as_lodger"] = lod
                if kind == "personal": p["personal_rent"] = direct[t] + lod if a == 0 else 0
                P[nm] = {k: {year: v} for k, v in p.items()}
                fam.append(nm)
            b = {"members": fam}
            if kind == "full": b["benunit_rent"] = {year: direct[t] + lod}
            if kind == "short": b["benunit_rent"] = {year: max(0, direct[t] - 100) + lod}
            B[f"h{h}t{t}"] = b; mem += fam
            info.append([direct[t], lod, 1 + couple, sum(P[x]["is_liable_for_household_rent"][year] for x in fam), age])
        com = bool(rng.random() < .35)
        nds = []
        for d in range(int(rng.choice([1, 1, 2, 3]))):
            nm = f"h{h}n{d}"
            p = dict(age=int(rng.choice([22, 30, 45])), is_liable_for_household_rent=False,
                     employment_income=int(rng.choice([0, 0, 9000, 14000, 20000, 40000])),
                     weekly_hours=int(rng.choice([0, 35])))
            c = com and d == 0
            if c: p.update(rent_paid_as_lodger=int(rng.choice([1000, 2600])), householder_rent_agreement_type="COMMERCIAL")
            P[nm] = {k: {year: v} for k, v in p.items()}
            res = "EVERY_JOINT_OCCUPIER" if rng.random() < .7 else str(rng.choice(["HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"]))
            B[nm] = {"members": [nm], "non_dependant_normally_resides_with": {year: res}}
            mem.append(nm); nds.append([p["employment_income"], int(c), res])
        H[f"h{h}"] = {"members": mem, "rent": {year: bill}, "tenure_type": {year: ten}, "region": {year: reg}}
        homes.append([str(kind), ten, reg, bill, info, nds])
    return P, B, H, homes


@pytest.mark.parametrize("year", [2015, 2019, 2024, 2026, 2029])
def test_table(year):
    rng = np.random.default_rng(777000 + year)
    P, B, H, homes = draw(year, 110, rng)
    s = sim_of({"people": P, "benunits": B, "households": H})
    v = [np.asarray(s.calculate(o, year), float).round(3) for o in OUT]
    names = list(B)
    tenant = [i for i, x in enumerate(names) if "t" in x]
    rows = [[float(q) for q in np.nan_to_num(a[tenant])] for a in v]
    # everything else as one number per household
    extra = [float(x) for x in np.asarray(s.calculate("council_tax_reduction", year), float).round(2)]
    pytest.fail("\n" + out(f"G{year}", [rows, extra]), pytrace=False)
