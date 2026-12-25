from policyengine_uk import Simulation
import pytest
def test_crash():
    L = []
    for y in (2010, 2012, 2013, 2014, 2015, 2025):
        for name, p in {"none": {}, "DLA": {"dla_sc_category": {y: "MIDDLE"}}, "DLA+PIP": {"dla_sc_category": {y: "MIDDLE"}, "pip_m_category": {y: "STANDARD"}}}.items():
            for v in ("dla", "pip", "dla_sc_middle_plus", "household_net_income"):
                try: x = float(Simulation(situation={"people": {"p": {"age": {y: 40}, **p}}}).calculate(v, y)[0])
                except Exception as e: x = type(e).__name__
                L.append(f"ZZK {y} {name} {v}: {x}")
    pytest.fail("\n".join(L))
