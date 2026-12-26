"""usage: run.py JOB.pkl OUT.pkl : calculates the listed scenarios and stores arrays."""
import pickle, sys, warnings
warnings.filterwarnings("ignore")
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
job = pickle.load(open(sys.argv[1], "rb"))
print(policyengine_uk.__file__)
out = {}
for key, (year, situation, reform, inputs, names) in job.items():
    sim = Simulation(situation=situation, reform=reform) if reform else Simulation(situation=situation)
    for n, v in inputs.items():
        sim.set_input(n, year, np.asarray(v))
    res = {}
    for n in names:
        v = sim.calculate(n, year)
        res[n] = np.asarray(v, dtype=np.float64)
    out[key] = res
pickle.dump(out, open(sys.argv[2], "wb"))
