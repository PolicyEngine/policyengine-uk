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
    for years in ([year], [year, year + 1], [year + 1]):
        for nm in ("F", "D"):
            o = Microsimulation(dataset=ds)
            o.drop_computed_arrays()
            for y in years:
                o.calculate("household_net_income", y)
            f = o.to_input_dataframe(include_computed_variables=True) if nm == "F" else frame(o.to_input_dict(include_computed_variables=True))
            f.attrs["policyengine_uk.data_year"] = year
            try:
                r = Microsimulation(dataset=f)
                g = np.abs(np.asarray(r.calculate("state_pension", years[-1])) - np.asarray(o.calculate("state_pension", years[-1]))).max()
                out.append(f"@@ {seed} {year} {[y - year for y in years]} {nm} ok gap {g:.2f}")
            except Exception as e:
                out.append(f"@@ {seed} {year} {[y - year for y in years]} {nm} {type(e).__name__} {str(e)[:70]}")
    pytest.fail("\n".join(out), pytrace=False)
