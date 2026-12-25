"""No report: a digest of the results, to compare two commits bit for bit."""
import hashlib, os
import numpy as np
import pytest
import zz_drawn as t

VARS = ["housing_benefit_applicable_income", "housing_benefit", "income_support_applicable_income", "income_support",
        "council_tax_reduction_applicable_income", "council_tax_reduction", "pension_credit", "income_tax", "universal_credit"]
WANT = {
    2016:'e903d96a95bd067f',
    2021:'b1d3526646506cd1',
    2024:'d07907b8ef8e7773',
    2025:'9858b1286e2a8a24',
    2026:'07382e58574b5841',
    2027:'fa3360b5ded45d36',
}

@pytest.mark.parametrize("year", [2016, 2021, 2024, 2025, 2026, 2027])
def test_same(year):
    rng = np.random.default_rng(10_000 + year)
    homes = [t.drawn_people(rng, year, n % 3 == 0, n % 2) for n in range(500)]
    for home in homes:
        for p in home:
            p["part_2_capital_income"] = 2_000 * (rng.random() < .3)
            p["part_2_capital_value"] = float(rng.choice([9_000, 12_000]))
            p["self_employment_income"] = float(rng.integers(0, 9_000)) * (rng.random() < .3)
        home.append({"age": 5, "employment_income": 0})
    regions = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST"]
    # drawn_simulation marries pairs only, so say who is married here.
    sim = t.drawn_simulation(homes, year, lambda n: regions[n % 5])
    sim.set_input("is_married", year, np.array([len(h) == 3 for h in homes]))
    h = hashlib.sha256(); means = []
    for v in VARS:
        a = np.asarray(sim.calculate(v, year)); means.append(round(float(a.mean()), 3)); h.update(a.tobytes())
    got = h.hexdigest()[:16]
    assert (year, got) == (year, WANT.get(year)), means
