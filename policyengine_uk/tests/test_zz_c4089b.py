import json

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.zz_c4089_homes import draw, situation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
SIZE, YEARS = 24, [2015, 2018, 2021, 2022, 2023, 2024, 2025, 2027]
NAMES = ["working_tax_credit", "child_tax_credit", "universal_credit", "housing_benefit"]


@pytest.mark.parametrize("group", range(16))
def test_drawn(group):
    families = [draw(group * SIZE + i) for i in range(SIZE)]
    sim = Simulation(situation=situation(families))
    out = {}
    for year in YEARS:
        out[year] = {n: [round(float(x), 4) for x in sim.calculate(n, year)] for n in NAMES}
        out[year]["net"] = [round(float(x), 2) for x in sim.calculate("household_net_income", year)]
    raise AssertionError(f"DIAG {group} " + json.dumps(out, separators=(",", ":")))
