"""Throwaway table for a reading of #3291. Not for merging."""
import base64, json, lzma, random
import pytest
from policyengine_uk import Simulation

OUT = ["council_tax_benefit", "universal_credit", "uc_maximum_amount", "household_net_income"]
SHARE = {2018: 0, 2019: 24 / 366, 2020: 1, 2021: 117 / 365, 2022: 0}


def test_wales():
    out = {}
    for y in SHARE:
        r = random.Random(41)
        people, units, homes, note = {}, {}, {}, []
        for h in range(80):
            m = []
            for a in range(r.choice([1, 1, 2])):
                kind = "se" if a == 0 else r.choice(["se", "emp", "none"])
                people[f"p{h}_{a}"] = {
                    "age": {y: r.choice([19, 22, 25, 30, 45, 58])},
                    "self_employment_income": {y: r.choice([-1000, 500, 4000, 8000, 12000, 18000]) if kind == "se" else 0},
                    "employment_income": {y: r.choice([5000, 10000]) if kind == "emp" else 0},
                    "hours_worked": {y: 0 if kind == "none" else 1600},
                }
                m.append(f"p{h}_{a}")
            for c in range(r.choice([0, 0, 1, 2])):
                people[f"c{h}_{c}"] = {"age": {y: r.choice([1, 5, 9])}, "self_employment_income": {y: 0}, "employment_income": {y: 0}, "hours_worked": {y: 0}}
                m.append(f"c{h}_{c}")
            units[f"b{h}"] = {"members": m}
            ct = r.choice([900, 1500, 2200])
            homes[f"h{h}"] = {"members": m, "region": {y: "WALES"}, "council_tax": {y: ct}, "rent": {y: r.choice([0, 5000, 7800])}}
            note.append([ct, [[people[p]["age"][y], people[p]["self_employment_income"][y], people[p]["employment_income"][y]] for p in m]])
        sim = Simulation(situation={"people": people, "benunits": units, "households": homes})
        d = {o: [round(float(v), 2) for v in sim.calculate(o, y, map_to="household")] for o in OUT}
        s = SHARE[y]
        counted = (1 - s) * sim.calculate("uc_individual_earned_income", y).values + s * sim.calculate("uc_individual_earned_income_before_mif", y).values
        d["earned"] = [round(float(v), 2) for v in sim.map_result(counted, "person", "household")]
        out[y] = d
        out["note"] = note
    text = base64.b85encode(lzma.compress(json.dumps(out, separators=(",", ":")).encode(), preset=9)).decode()
    pytest.fail("\n".join(f"ZZearly{i:03d}~{text[j:j+370]}" for i, j in enumerate(range(0, len(text), 370))), pytrace=False)
