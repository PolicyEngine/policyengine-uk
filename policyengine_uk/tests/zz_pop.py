"""Many homes in one simulation: seconds and depth. Throwaway."""
import gc
import json
import sys
import time

import numpy as np

import zz_speed
from policyengine_uk import Simulation
from chk_draw import homes, situation
from chk_wcarers import carer_homes

sys.setrecursionlimit(4000)
out = [zz_speed.policyengine_uk.__file__]
sets = {
    "carers 60 + any 120 + ctr 60": carer_homes(60, 1) + homes(120, 601, "any") + homes(60, 602, "ctr"),
    "any 1500": homes(1500, 603, "any"),
}
sets["carers 60 + any 120 + ctr 60"] = [({f"{n}{k}": v for k, v in p.items()}, {f"{n}{k}": {**v, "members": [f"{n}{m}" for m in v["members"]]} for k, v in u.items()}, {**h, "members": [f"{n}{m}" for m in h["members"]]}) for n, (p, u, h) in enumerate(sets["carers 60 + any 120 + ctr 60"])]
for name, drawn in sets.items():
    for year in (2020, 2021):
        sim = Simulation(situation=situation(drawn, year))
        gc.collect(), gc.disable()
        begin = time.perf_counter()
        net = np.asarray(sim.calculate("household_net_income", year))
        seconds = time.perf_counter() - begin
        gc.enable()
        depth = 0
        if year == 2021:
            sim = Simulation(situation=situation(drawn, year))
            zz_speed.MOST[0] = 0
            Simulation.calculate = zz_speed.deep_calculate
            sim.calculate("household_net_income", year)
            Simulation.calculate = zz_speed.original
            depth = zz_speed.MOST[0]
        out.append(f"{name} {year}: {seconds:.1f} s, depth {depth}, net {net.sum():.2f}")
print(json.dumps(out))
