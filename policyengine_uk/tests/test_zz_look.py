import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_pip_activity_descriptors import NATIONS, _adults_dataset, _daily_living


def test_look():
    out = []
    for column, value in (("pip_dl_points", 8), ("pip_dl_category", "STANDARD"), ("pip_dl_preparing_food", "F")):
        s = Simulation(dataset=_adults_dataset(2025, NATIONS, **{column: [value] * 4}))
        s.set_input("pip_dl_points", 2026, np.zeros(4))
        out.append(f"{column}: " + str({y: _daily_living(s, y).round(2).tolist() for y in (2025, 2026, 2027)}))
    pytest.fail("\n".join(out), pytrace=False)
