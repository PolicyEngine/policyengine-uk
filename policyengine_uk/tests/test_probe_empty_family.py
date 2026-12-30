"""Every family variable for an empty family beside an occupied one: finite?"""
import warnings
import numpy as np
import pytest
from policyengine_uk import Simulation
warnings.filterwarnings("ignore")

@pytest.mark.parametrize("year,region,extra", [
    (2016, "NORTHERN_IRELAND", {}), (2018, "LONDON", {"statutory_maternity_pay": 3000, "statutory_maternity_pay_weeks": 20}),
    (2025, "SCOTLAND", {"maternity_allowance": 3000, "maternity_allowance_weeks": 20, "carers_allowance": 1000}), (2026, "WALES", {"esa_income_reported": 500})])
def test_probe(year, region, extra):
    people = {"a": {"age": {year: 31}, **{k: {year: v} for k, v in extra.items()}}, "c": {"age": {year: 3}}}
    s = Simulation(situation={"people": people, "benunits": {"none": {}, "f": {"members": ["a", "c"]}}, "household": {"members": ["a", "c"], "region": {year: region}}})
    bad, stopped = [], []
    for name, v in s.tax_benefit_system.variables.items():
        if v.value_type is not float: continue
        try: x = np.asarray(s.calculate(name, year), dtype=float)
        except Exception as e: stopped.append((name, type(e).__name__)); continue
        if not np.isfinite(x).all(): bad.append(name)
    print("NOTFINITE", year, sorted(bad)); print("STOPPED", year, len(stopped), stopped[:12])
    assert not bad
