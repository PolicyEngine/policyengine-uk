import hashlib
import numpy as np
from policyengine_uk import Simulation
def test_table():
    lines = []
    for y in range(2015, 2041):
        pays = list(range(20000, 60001, 500)) + [100000]
        n = len(pays)
        s = Simulation(situation={"people": {f"p{i}": {"age": {y: 30}, "employment_income": {y: v}} for i, v in enumerate(pays)},
          "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(n)},
          "households": {f"h{i}": {"members": [f"p{i}"]} for i in range(n)}})
        r = [np.asarray(s.calculate(f"{pl}_interest_rate", y)) for pl in ["plan_1", "plan_2", "plan_4", "plan_5", "postgraduate"]]
        lines.append(f"T{y} {hashlib.sha256(b''.join(x.tobytes() for x in r)).hexdigest()[:8]} {r[0][0]*100:.2f} {r[1].min()*100:.2f} {r[1][40]*100:.4f} {r[1].max()*100:.2f} {r[3][0]*100:.2f} {r[4][0]*100:.2f}")
    raise AssertionError("\n".join(lines))
