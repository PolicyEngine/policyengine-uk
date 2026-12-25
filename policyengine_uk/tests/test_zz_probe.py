import traceback, collections
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_state_pension_computed_export import (
    native_simulation, COMPONENTS, OVERLAPS, BASIC, ADDON)
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

def situation(kind, year):
    return Simulation(situation={"people": {"p": {"age": {year: 75},
        "state_pension_reported": {year: 5200},
        **({"state_pension_type": {year: kind}} if kind else {})}}})

def look(make, years):
    out = collections.OrderedDict()
    for year in years:
        for name in (*COMPONENTS, *OVERLAPS):
            sim = make(year)
            try:
                key = "ok"; sim.calculate(name, year)
            except Exception as e:
                fr = [f"{f.filename.split('/')[-1]}:{f.name}" for f in traceback.extract_tb(e.__traceback__)]
                uk = [f"{f.filename.split('/')[-1]}:{f.name}" for f in traceback.extract_tb(e.__traceback__) if "/policyengine_uk/" in f.filename]
                key = f"{type(e).__name__} | {str(e)[:110]} | uk={uk[-3:]} | last={fr[-1]}"
            out.setdefault((name, key), []).append(year)
    return out

YEARS = [1930, 1947, 1948, 1960, 1975, 1988, 1990, 1995, 1999, 2002, 2003, 2005, 2008, 2009, 2010, 2011, 2015, 2016]

@pytest.mark.parametrize("split", [True, False])
def test_dataset(split):
    base = native_simulation(split=split, weighted=False)
    lines = [f"{n}: {k}: {y}" for (n, k), y in look(lambda y: base.clone(), YEARS).items()]
    pytest.fail("\n" + "\n".join(lines))

@pytest.mark.parametrize("supplied", ["BASIC", "NEW", "NONE"])
def test_dataset_type(supplied):
    def make(year):
        sim = native_simulation(split=False, weighted=False)
        sim.set_input("state_pension_type", year, np.array([supplied]))
        return sim
    lines = [f"{n}: {k}: {y}" for (n, k), y in look(make, [1960, 1990, 2002, 2005, 2009]).items()]
    pytest.fail("\n" + "\n".join(lines))

@pytest.mark.parametrize("kind", [None, "BASIC"])
def test_situation(kind):
    lines = [f"{n}: {k}: {y}" for (n, k), y in look(lambda y: situation(kind, y), [1960, 1990, 2002, 2005, 2009, 2010]).items()]
    pytest.fail("\n" + "\n".join(lines))
