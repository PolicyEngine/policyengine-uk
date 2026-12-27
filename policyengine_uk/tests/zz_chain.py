"""How deep the calls go for one home, and through which variables. Throwaway."""
import json
import sys
import time

import numpy as np

from policyengine_uk import Simulation
from policyengine_core.simulations import Simulation as Core
from chk_draw import situation
from chk_wcarers import carer_homes

home = carer_homes(12, 1)[4]
year = int(sys.argv[1])
target = sys.argv[2] if len(sys.argv) > 2 else "household_net_income"


def base():
    n, f = 0, sys._getframe()
    while f:
        n += 1
        f = f.f_back
    return n


def works(limit):
    sim = Simulation(situation=situation([home], year))
    sys.setrecursionlimit(limit + base())
    try:
        return float(np.asarray(sim.calculate(target, year))[0])
    except RecursionError:
        return None
    except Exception as e:
        return None if "recursion" in repr(e).lower() else repr(e)
    finally:
        sys.setrecursionlimit(4000)


sys.setrecursionlimit(4000)
low, high = 300, 1400
while high - low > 2:
    mid = (low + high) // 2
    if works(mid) is None:
        low = mid
    else:
        high = mid
print("LOWEST", year, target, high)

best = [0, None]
start = base()
original = Simulation.calculate


def calculate(self, name, *a, **k):
    f, n, names, files = sys._getframe(), 0, [], []
    while f:
        n += 1
        if f.f_code.co_name == "calculate" and "variable_name" in f.f_locals:
            v = f.f_locals["variable_name"]
            if not names or names[-1] != v:
                names.append(v)
        f = f.f_back
    if n > best[0]:
        best[:] = [n, [str(name), *names]]
    return original(self, name, *a, **k)


Simulation.calculate = calculate
sim = Simulation(situation=situation([home], year))
begin = time.time()
sim.calculate(target, year)
names = best[1]
print("DEEPEST", year, best[0] - start, "variables", len(names), "seconds", round(time.time() - begin, 1))
print("CHAIN", " < ".join(names))
