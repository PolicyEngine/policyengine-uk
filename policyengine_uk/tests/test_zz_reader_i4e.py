import numpy as np, pytest
from policyengine_uk.tests.test_zz_reader_i4 import sim, got, m, f, S, P, MA, AW, CE, Q, W1, W2, PW
def test_more():
    L = []
    def c(name, people, y, law, start):
        z = sim(people, start); r = got(z, y); mn = float(z.calculate(S, y)[0]), float(z.calculate(P, y)[0]); L.append(f"{name}|{y}|main {mn[0]:.2f} {mn[1]:.2f}|" + "|".join(f"{v:.2f}" if isinstance(v, float) else str(v) for v in r) + f"|law {law:.2f}")
    for y, rate in ((2012, 135.45), (2013, 136.78), (2014, 138.18), (2015, 139.58), (2026, 194.32)):
        for nb in (0, 1):
            e = {S: {y - 1: 5000.0}, S + AW: {y - 1: 500.0}, S + CE: {y - 1: True}, S + Q: {y: y - 1}, S + W2: {y: 23.0}}
            g = {P: {y - 1: 187.18}, P + AW: {y - 1: 500.0}, P + CE: {y - 1: True}, P + Q: {y: y - 1}, P + PW: {y: 1.0}}
            c(f"SMP nb{nb}", [e] + [{S + AW: {y: 400.0}}] * nb, y, 23 * rate, y - 1); c(f"SPP nb{nb}", [g] + [{P + AW: {y: 400.0}}] * nb, y, rate, y - 1)
            c(f"SMP own leave nb{nb}", [e] + [{S + AW: {y: 400.0}, S + CE: {y: True}, S + Q: {y: y}, S + W1: {y: 6.0}}] * nb, y, 23 * rate, y - 1)
    e = {S: {2025: 5000.0}, S + AW: {2025: 500.0}, S + CE: {2025: True}, S + Q: {2026: 2025}, S + W2: {2026: 23.0}}
    c("nb enters employment", [e, {S + CE: {2026: False}}], 2026, 4469.36, 2025)
    c("facts26 all entered in 26, nb too", [{**e, S + AW: {2026: 500.0}, S + CE: {2026: True}}, {S + AW: {2026: 400.0}}], 2026, 4469.36, 2025)
    c("nb MA26 nonzero, hers carried 187.18", [{**e, MA: {2025: 187.18}}, {MA: {2026: 900.0}}], 2026, 4469.36, 2025)
    c("facts only both years, nb enters earnings", [m({2025: 500.0}, {2025: 6.0}, {2025: 10.0, 2026: 23.0}, {2025: 2025, 2026: 2025}), {S + AW: {2026: 400.0}}], 2026, 4469.36, 2025)
    c("under limit 26 after cash25", [{**e, S + AW: {2026: 120.0}, S + CE: {2026: True}, S + Q: {2026: 2026}}], 2026, 0, 2025)
    c("not employed 26 after cash25", [{**e, S + CE: {2026: False}}], 2026, 0, 2025)
    c("zero weeks", [{**e, S + W2: {2026: 0.0}}], 2026, 0, 2025)
    c("first weeks 0, later 23", [{**e, S + W1: {2026: 0.0}}], 2026, 4469.36, 2025)
    pytest.fail("\n" + "\n".join(L), pytrace=False)
