"""Where the time goes for one home. Throwaway."""
import cProfile
import gc
import pstats
import sys
import time

import numpy as np

import zz_speed
from policyengine_uk import Simulation
from chk_draw import homes, situation

sys.setrecursionlimit(4000)
drawn = homes(260, 503, "any")
warm = Simulation(situation=situation([drawn[2]], 2021))
warm.calculate("household_net_income", 2021)
for i in (18, 29, 37):
    sim = Simulation(situation=situation([drawn[i]], 2021))
    gc.collect(), gc.disable()
    t = time.perf_counter()
    sim.calculate("household_net_income", 2021)
    plain = time.perf_counter() - t
    sim = Simulation(situation=situation([drawn[i]], 2021))
    pr = cProfile.Profile()
    pr.enable()
    sim.calculate("household_net_income", 2021)
    pr.disable()
    gc.enable()
    st = pstats.Stats(pr)
    print(f"HOME {i} plain {plain:.2f} profiled {st.total_tt:.2f}")
    rows = []
    for (file, line, fn), (cc, nc, tt, ct, _) in st.stats.items():
        short = file.split("site-packages/")[-1].split("policyengine_uk/")[-1]
        rows.append((ct, tt, nc, f"{short}:{fn}"))
    want = ("get_branch", "set_input", "clone", "household_subset", "_drop", "in_each_part", "award_in_each", "split_year", "awarded_in", "maximum_amount_lost", "assessment_period_values", "award_is_entered", "_run_formula", "deepcopy", "council_tax_benefit.py", "best_start_foods.py", "housing_benefit.py:", "can_apply", "projected", "reduction_on_one", "invalidat", "drop_calculated", "get_parameters", "__call__")
    for ct, tt, nc, name in sorted(rows, reverse=True):
        if any(w in name for w in want) and ct > 0.02:
            print(f"  {ct:.2f} {tt:.2f} n{nc} {name[-70:]}")
    print("OWN", " | ".join(f"{tt:.2f} n{nc} {name[-50:]}" for ct, tt, nc, name in sorted(rows, key=lambda r: -r[1])[:22]))
