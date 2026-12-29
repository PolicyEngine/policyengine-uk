import time, warnings, pytest
from policyengine_uk import Simulation
def run(entry, **more):
    s=Simulation(situation={"people":{"p":{"age":{y:70 for y in range(2010,2031)},"state_pension_reported":{entry:7000},**more}},"benunits":{"b":{"members":["p"]}},"households":{"h":{"members":["p"]}}})
    return [round(float(s.calculate(v,y)[0]),2) for v in ("state_pension_reported","state_pension") for y in (2015,2016,2017,2020,2021,2022,2026)]
def test_carry():
    warnings.simplefilter("ignore"); out=[]
    for e in (2010,2015,2019,2021,2025): out.append(f"ZZ entered {e}: {run(e)}")
    t=time.time(); s=Simulation(situation={"people":{f"p{i}":{"age":{2026:70},"employment_income":{2026:1000}} for i in range(200)}}); s.calculate("household_net_income",2026); out.append(f"ZZ time {time.time()-t:.1f}")
    print("\n"+"\n".join(out)); raise AssertionError("printed")
