import pytest


def test_small():
    from policyengine_uk import Simulation

    out = []
    for entered in (2004, 2005):
        for age, weekly in ((72, 100), (72, 199), (82, 100.25)):
            for weeks in (4, 5, 6, 7, 8):
                sim = Simulation(
                    situation={
                        "people": {"p": {"age": {entered: age}, "state_pension_reported": {entered: weekly * 52}, "state_pension_weeks_deferred": {entered: weeks}}},
                        "benunits": {"b": {"members": ["p"]}},
                        "households": {"h": {"members": ["p"]}},
                    }
                )
                out.append(f"ZY {entered} {weekly} {weeks}: " + " ".join(f"{y}={float(sim.calculate('state_pension', y)[0]):.2f}" for y in (2004, 2005, 2006) if y >= entered))
    pytest.fail("\n".join(out), pytrace=False)
