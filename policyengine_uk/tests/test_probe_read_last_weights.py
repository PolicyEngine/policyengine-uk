"""Throwaway: made-up people only. Always fails, to print its lines."""
import warnings
import numpy as np
import pandas as pd
import pytest
from policyengine_uk import Microsimulation
from policyengine_uk.tests.test_probe_read_last_draws import data, frame

@pytest.mark.parametrize("seed", [201, 202, 321, 41])
def test_weights(seed):
    warnings.simplefilter("ignore")
    rng = np.random.default_rng(3241_000 + seed)
    year = int(rng.choice([2015, 2016, 2017, 2019, 2021, 2023, 2024, 2025, 2026]))
    ds, _ = data(rng, year)
    out = []
    from policyengine_uk.tests.test_probe_read_last_draws import reforms, P
    rf = reforms(rng, year)
    for years in ([year], [year, year + 1]):
        o = Microsimulation(dataset=ds)
        o.drop_computed_arrays()
        for y in years:
            o.calculate("household_net_income", y)
        F1 = o.to_input_dataframe(include_computed_variables=True)
        D1 = frame(o.to_input_dict(include_computed_variables=True))
        D2 = frame(o.to_input_dict(include_computed_variables=True))
        for nm, f in (("F1", F1), ("D1", D1), ("D2", D2)):
            f.attrs["policyengine_uk.data_year"] = year
            row = []
            for k in ("none", "rate", "abolish", "cpi", "age"):
                try:
                    r = Microsimulation(dataset=f.copy(), reform=rf[k])
                    r.calculate("state_pension", years[-1])
                    row.append(k + " ok")
                except Exception as e:
                    import traceback
                    where = [x.name for x in traceback.extract_tb(e.__traceback__)][-6:]
                    row.append(f"{k} {type(e).__name__} {where}")
            out.append(f"@@ {seed} {[y - year for y in years]} {nm} weights {sorted(c for c in f if c.startswith('person_weight'))[:3]} " + "; ".join(row))
    pytest.fail("\n".join(out), pytrace=False)
