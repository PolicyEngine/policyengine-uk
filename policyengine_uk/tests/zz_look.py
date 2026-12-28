import json, sys
import numpy as np, pandas as pd
from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
import zz_homes as z

out = []
def data(**c):
    ids = np.arange(4)
    regions = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
    return UKSingleYearDataset(person=pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": 40, **c}), benunit=pd.DataFrame({"benunit_id": ids}), household=pd.DataFrame({"household_id": ids, "household_weight": 1.0, "region": regions, "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0}), fiscal_year=2025)
for c, v in (("pip_dl_points", 8), ("pip_dl_category", "STANDARD")):
    s = Simulation(dataset=data(**{c: [v] * 4}))
    s.set_input("pip_dl_points", 2026, np.zeros(4))
    out.append(c + str({y: sum(np.asarray(s.calculate(n, y)) for n in ("pip_dl", "adp_daily_living")).round(2).tolist() for y in (2025, 2026, 2027)}))
new = sys.argv[1] == "new"
hs = z.homes()
for h in hs:
    if h["new"] and h["car"]:
        a = z.one((h, "on" if new else "base"))[1]["car_vehicle_excise_duty"]
        out.append(f"CAR {h['n']} {h['year']} {h['car']} {[z.law(p, 'm', h['year'])[:3] for p in h['people']]} {a:.2f}")
if new:
    h = hs[193]
    p = h["people"][1]
    p["pip_m_activity_points"] = p.pop("pip_m_points")
    r = z.one((h, "on"))[1]
    out.append(f"193 with activity points: {r['pip']:.2f}")
    h = hs[183]
    out.append("183 answered " + str({a: z.one((h | {'people': [dict(h['people'][0], car_ved_reduction={2024: a}), h['people'][1]]}, "on"))[1]["car_vehicle_excise_duty"] for a in ("YES", "NO")}))
json.dump(out, open(sys.argv[2], "w"))
