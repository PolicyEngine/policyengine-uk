import csv, gzip
from pathlib import Path
import numpy as np
import pytest
import policyengine_uk
from policyengine_uk import Simulation

U = "housing_benefit_unused_bedrooms"
X = "has_other_housing_benefit_shared_rate_exemption"
AP = "is_housing_benefit_approved_foster_parent_without_placement"
LA = "is_looked_after_by_local_authority"
AD = "is_placed_for_adoption"
NAT = {"SOUTH_EAST": "MAIDSTONE", "WALES": "CARDIFF", "SCOTLAND": "LOTHIAN", "NORTHERN_IRELAND": "BELFAST"}
R = {}
with gzip.open(Path(policyengine_uk.__file__).parent / "parameters/gov/dwp/LHA/lha_published_rates.csv.gz", "rt") as f:
    for r in csv.DictReader(f):
        if r["brma"] in NAT.values() and r["rate"]:
            R[int(r["year"]), r["brma"], r["lha_category"]] = float(r["rate"])
NIGHT = {"dla_sc_middle_plus": True, "has_non_resident_overnight_carer": True}
# name: (people, rooms by the family's own people, spare rooms add: carer room, extra overnight room, young if not exempt)
HOMES = {
    "appr31": ([{"age": 31, AP: True}], 1, 1, 0, True),
    "appr40": ([{"age": 40, AP: True}], 1, 1, 0, False),
    "couple": ([{"age": 40}, {"age": 41, AP: True}], 1, 1, 0, False),
    "fost40": ([{"age": 40}, {"age": 5, LA: True}], 1, 1, 0, False),
    "fost28": ([{"age": 28}, {"age": 5, LA: True}], 1, 1, 0, True),
    "adopt": ([{"age": 40}, {"age": 5, AD: True}], 1, 1, 0, False),
    "night": ([{"age": 40}, {"age": 5, LA: True, **NIGHT}], 1, 1, 1, False),
    "own7+f": ([{"age": 40}, {"age": 7}, {"age": 5, LA: True}], 2, 1, 0, False),
    "ownNight": ([{"age": 40}, {"age": 7, **NIGHT}, {"age": 5, LA: True}], 2, 1, 9, False),
    "nocarer": ([{"age": 31}], 1, 0, 0, True),
}


def test_table():
    s0 = Simulation(situation={"people": {"a": {"age": {2024: 40}}}})
    has = U in s0.tax_benefit_system.variables
    t = [f"new inputs exist: {has}"]
    bad = 0
    for y in (2016, 2017, 2020, 2024):
        for reg, brma in NAT.items():
            P, B, H, want = {}, {}, {}, []
            for hn, (ppl, own, carer, night, young) in HOMES.items():
                for u in (None, 0, 1, 2):
                    for x in (False, True):
                        k = f"{hn}_{u}_{x}".replace("+", "")
                        m = [f"p{k}{i}" for i in range(len(ppl))]
                        for n, f in zip(m, ppl):
                            P[n] = {q: {y: v} for q, v in f.items()}
                        P[m[0]].update({"is_household_head": {y: True}, "housing_benefit_reported": {y: 1}})
                        B[f"b{k}"] = {"members": m, "claims_universal_credit": {y: False}, "housing_benefit_shares_accommodation": {y: False}}
                        H[f"h{k}"] = {"members": m, "rent": {y: 40_000}, "tenure_type": {y: "RENT_PRIVATELY"}, "brma": {y: brma}, "region": {y: reg}, "num_bedrooms": {y: 3}}
                        if has and u is not None:
                            H[f"h{k}"][U] = {y: u}
                        if has and x:
                            B[f"b{k}"][X] = {y: True}
                        ok = (u != 0) or not has
                        ni_early = reg == "NORTHERN_IRELAND" and y < 2017
                        rooms = own
                        c = carer and ok
                        if c and not ni_early:
                            rooms += 1
                        if night == 1 and ok and y >= 2017:
                            rooms += 1
                        if night == 9 and y >= 2017:
                            rooms += 1
                        ex = (c and not ni_early) or (x and has)
                        cat = "A" if young and not ex else "ABCDEEE"[rooms]
                        want.append(cat)
            s = Simulation(situation={"people": P, "benunits": B, "households": H})
            cat = [str(v) for v in s.calculate("housing_benefit_LHA_category", y)]
            rate = np.asarray(s.calculate("housing_benefit_LHA_rate", y), float)
            hb = np.asarray(s.calculate("housing_benefit", y), float)
            wr = np.array([round(R.get((y, brma, w), float("nan")) * 52, 2) for w in want])
            wrong = [(list(B)[i], cat[i], want[i], round(rate[i], 2), wr[i]) for i in range(len(want)) if cat[i] != want[i] or not abs(rate[i] - wr[i]) < 0.02]
            bad += len(wrong)
            t.append(f"{y} {reg[:5]}: {len(want)} homes, {len(wrong)} differ from the hand rate {wrong[:3]}")
            if y == 2024:
                names = list(B)
                for hn in HOMES:
                    q = hn.replace("+", "")
                    t.append(f"  {reg[:5]} {hn} HB None/0/1/2 " + "/".join(f"{hb[names.index(f'b{q}_{u}_False')]:.2f}" for u in (None, 0, 1, 2)) + "  exempt " + "/".join(f"{hb[names.index(f'b{q}_{u}_True')]:.2f}" for u in (None, 0)))
    # description figures
    def one(y, ppl, h, b=None, vs=("housing_benefit",), reg="SOUTH_EAST"):
        m = [f"p{i}" for i in range(len(ppl))]
        h = {q: v for q, v in h.items() if has or q != U}
        b = {q: v for q, v in (b or {}).items() if has or q != X}
        ppl = [dict(p) for p in ppl]; ppl[0]["is_household_head"] = True; ppl[0]["housing_benefit_reported"] = 1
        s = Simulation(situation={"people": {n: {q: {y: v} for q, v in f.items()} for n, f in zip(m, ppl)}, "benunits": {"b": {"members": m, **{q: {y: v} for q, v in {"claims_universal_credit": False, "housing_benefit_shares_accommodation": False, **b}.items()}}}, "households": {"h": {"members": m, **{q: {y: v} for q, v in {"rent": 21000, "tenure_type": "RENT_PRIVATELY", "brma": NAT[reg], "region": reg, **h}.items()}}}})
        return tuple(round(float(np.asarray(s.calculate(v, y)).sum()), 2) for v in vs)
    sons = [{"age": 40, AP: True}, {"age": 17, "is_male": True, "current_education": "UPPER_SECONDARY"}, {"age": 16, "is_male": True, "current_education": "UPPER_SECONDARY"}]
    for u in (None, 0, 1, 2):
        e = {} if u is None else {U: u}
        t.append(f"u={u}: 31yo rent 8500 {one(2024, [{'age': 31, AP: True}], {'rent': 8500, 'num_bedrooms': 1, **e})} +exempt {one(2024, [{'age': 31, AP: True}], {'rent': 8500, 'num_bedrooms': 1, **e}, {X: True})}"
                 f" sons {one(2024, sons, {'num_bedrooms': 3, **e})} Lothian sons 2023 {one(2023, sons, {'num_bedrooms': 3, **e}, reg='SCOTLAND')}"
                 f" DV30 {one(2024, [{'age': 30, AP: True}], {'num_bedrooms': 1, **e}, {X: True})}")
        t.append(f"  u={u} Lothian pregnancy HB/BSG/BSF {one(2024, [{'age': 30, AP: True, 'employment_income': 14500, 'best_start_pregnancy_weeks': 26, 'best_start_foods_pregnancy_paid_weeks': 20}], {'num_bedrooms': 1, **e}, None, ('housing_benefit', 'best_start_grant', 'best_start_foods'), 'SCOTLAND')} 2020 single LHA {one(2020, [{'age': 40, AP: True}], {'num_bedrooms': 1, **e}, None, ('housing_benefit_LHA_rate',))}")
    # two families: a parent between placements and a daughter with a foster child
    for u in (None, 0, 1):
        y = 2024
        h = {"members": ["r", "d", "c"], "rent": {y: 21000}, "tenure_type": {y: "RENT_PRIVATELY"}, "brma": {y: "MAIDSTONE"}, "region": {y: "SOUTH_EAST"}, "num_bedrooms": {y: 3}}
        if has and u is not None:
            h[U] = {y: u}
        s = Simulation(situation={"people": {"r": {"age": {y: 60}, "is_household_head": {y: True}, AP: {y: True}, "housing_benefit_reported": {y: 1}}, "d": {"age": {y: 32}}, "c": {"age": {y: 5}, LA: {y: True}}}, "benunits": {"x": {"members": ["r"], "claims_universal_credit": {y: False}}, "z": {"members": ["d", "c"], "claims_universal_credit": {y: False}}}, "households": {"h": h}})
        t.append(f"two families u={u}: HB {np.round(s.calculate('housing_benefit', y), 2)} qual {s.calculate('is_housing_benefit_qualifying_parent_or_carer', y)} rooms {s.calculate('housing_benefit_LHA_allowed_bedrooms', y)}")
    for lab, y, reg, ppl in (("2027/12", 2027, "SOUTH_EAST", [{"age": 35, "employment_income": 23000, "self_employment_income": 1500, "weekly_hours": 16}, {"age": 35, "employment_income": 9000}, {"age": 0, LA: True, **NIGHT}]), ("2029/2", 2029, "SCOTLAND", [{"age": 27, "employment_income": 14500, "weekly_hours": 16}, {"age": 9, LA: True, **NIGHT}])):
        for u in (None, 0):
            w = ("housing_benefit", "universal_credit", "council_tax_reduction", "household_net_income", "is_housing_benefit_qualifying_parent_or_carer", "housing_benefit_LHA_additional_bedrooms")
            t.append(f"UC claimer {lab} u={u}: {one(y, ppl, {'rent': 32000 if y == 2027 else 21000, 'council_tax': 1700, **({} if u is None else {U: u})}, {'claims_universal_credit': True, 'would_claim_uc': True}, w, reg)}")
    t.append(f"TOTAL differ from hand: {bad}")
    pytest.fail("TABLE\n" + "\n".join(t))
