import numpy as np
from policyengine_uk import Simulation


def test_probe():
    years = range(2015, 2028)
    out = []
    for y in years:
        s = Simulation(
            situation={
                "people": {
                    "a": {"age": {y: 30}, "employment_income": {y: 20_000}},
                    "b": {"age": {y: 30}, "employment_income": {y: 100_000}},
                },
                "benunits": {"b1": {"members": ["a"]}, "b2": {"members": ["b"]}},
                "households": {"h1": {"members": ["a"]}, "h2": {"members": ["b"]}},
            }
        )
        r = s.calculate("plan_2_interest_rate", y)
        out.append(
            f"{y} p2 {100*r[0]:.4f} {100*r[1]:.4f} p1 "
            f"{100*s.calculate('plan_1_interest_rate', y)[0]:.4f} p4 "
            f"{100*s.calculate('plan_4_interest_rate', y)[0]:.4f} pg "
            f"{100*s.calculate('postgraduate_interest_rate', y)[0]:.4f} p5 "
            f"{100*s.calculate('plan_5_interest_rate', y)[0]:.4f}"
        )
    raise SystemError("\n" + "\n".join(out))
