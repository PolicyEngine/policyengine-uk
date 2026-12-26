import pickle, sys, threading, warnings
warnings.filterwarnings("ignore")
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
def go():
    job = pickle.load(open(sys.argv[1], "rb"))
    print(policyengine_uk.__file__)
    out = {}
    for key, (year, situation, reform, inputs, names) in job.items():
        try:
            sim = Simulation(situation=situation, reform=reform) if reform else Simulation(situation=situation)
            for n, v in inputs.items():
                sim.set_input(n, year, np.asarray(v))
            out[key] = {n: np.asarray(sim.calculate(n, year), dtype=np.float64) for n in names}
        except Exception as e:
            out[key] = repr(e)[:300]
    pickle.dump(out, open(sys.argv[2], "wb"))
sys.setrecursionlimit(60000); threading.stack_size(512 * 1024 * 1024)
t = threading.Thread(target=go); t.start(); t.join()
