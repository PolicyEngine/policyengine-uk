import warnings
import numpy as np, pandas as pd, pytest
from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
A = "statutory_maternity_pay"
M = "maternity_allowance_reported"
NEW = A + "_received" in Simulation(situation=dict(people={"a": {"age": {2025: 30}}}, benunits={"b": {"members": ["a"]}}, households={"h": {"members": ["a"]}})).tax_benefit_system.variables
S = [A + "_received" if NEW else A, "maternity_allowance", "household_net_income"]

def frame(d, start=2025):
    c = {"person_id": 1, "person_benunit_id": 1, "person_household_id": 1, "benunit_id": 1, "household_id": 1, "age": 32, "region": "LONDON", "household_weight": 1.0, "tenure_type": "RENT_PRIVATELY", "rent": 0.0, "council_tax": 0.0}
    c = {f"{k}__{start}": [v] for k, v in c.items()}
    for k, v in d.items():
        for y, x in v.items(): c[f"{k}__{y}"] = [x]
    return Simulation(dataset=pd.DataFrame(c))

def show(s, ys):
    return " ".join(f"{str(y)[2:]}:" + "/".join(f"{float(np.asarray(s.calculate(n, y), float)[0]):.2f}" for n in S) for y in ys)

def F(awe, w1, w2, **x): return {A + "_average_weekly_earnings": {2025: awe}, A + "_continuous_employment": {2025: True}, A + "_earnings_related_weeks": w1, A + "_later_weeks": w2, **x}
CASES = {"MA25 only": {M: {2025: 7300.02}}, "cash25 only": {A: {2025: 5000.}}, "cash25+26": {A: {2025: 5000., 2026: 3000.}}, "cash26,MA25": {A: {2026: 9112.56}, M: {2025: 7300.02}}, "cash25,cash26=0": {A: {2025: 5000., 2026: 0.}}}
if NEW: CASES |= {"full26,MA25": F(500., {2026: 6.}, {2026: 33.}, **{M: {2025: 7300.02}}), "full26,cash25": F(500., {2026: 6.}, {2026: 33.}, **{A: {2025: 5000.}}), "125: 6+1|32": F(125., {2025: 6.}, {2025: 1., 2026: 32.}),
    "500: 6+10|23": F(500., {2025: 6.}, {2025: 10., 2026: 23.}), "cash25,weeks26=0": {A: {2025: 5000.}, A + "_later_weeks": {2026: 0.}}, "full25,MA25": F(500., {2025: 6.}, {2025: 33.}, **{M: {2025: 7300.02}})}

def test_reload():
    L = []
    for k, d in CASES.items():
        try: s = frame(d); o = [f"{k}: now " + show(s, (2025, 2026, 2027))]
        except Exception as e: L.append(f"{k}: {type(e).__name__} {str(e)[:200]}"); continue
        for how in (2025, 2026, "frame"):
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter("always")
                try:
                    x = s.to_input_dataframe() if how == "frame" else UKSingleYearDataset.from_simulation(s, how)
                    o.append(f"   {how}: " + show(Simulation(dataset=x), (2026, 2027) if how == 2026 else (2025, 2026, 2027)))
                except Exception as e: o.append(f"   {how}: {type(e).__name__} {str(e)[:150]}")
                l = [str(q.message)[:200] for q in w if "LeftOut" in q.category.__name__]
                if l: o[-1] += f" WARN {l}"
        L += o
    pytest.fail("\n" + "\n".join(L), pytrace=False)
