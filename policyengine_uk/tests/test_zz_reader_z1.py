from policyengine_uk import Simulation
import numpy as np, pytest
def test_nan():
    L = []
    B = "gov.dwp.state_pension.basic_state_pension.amount"
    for cap in (None, 1e-45, 1e-40, 1e-30, 1e-5, 0.01, 0):
        for sda in (0, 1):
            for f in ("reported", "old"):
                p = {"age": {2026: 90}, "state_pension_reported": {2026: 9000}}
                if sda: p["sda_reported"] = {2026: 1}
                s = Simulation(situation={"people": {"p": p}}, reform={B: {"2000-01-01.2100-12-31": cap}} if cap is not None else None)
                if f == "old": continue
                L.append(f"ZZN basic={cap} sda_report={sda}: " + str({v: float(s.calculate(v, 2026)[0]) for v in ("state_pension", "sda", "pension_credit", "household_net_income")}))
    for y in (2008, 2012, 2014):
        s = Simulation(situation={"people": {"p": {"age": {y: 50}, "sda_reported": {y: 1}, "incapacity_benefit": {y: 1000}}}})
        try: L.append(f"ZZN {y} {s.calculate('sda', y)[0]}")
        except Exception as e: L.append(f"ZZN {y} {type(e).__name__} {str(e)[:150]}")
    pytest.fail("\n".join(L))
