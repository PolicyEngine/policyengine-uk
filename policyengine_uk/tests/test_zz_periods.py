"""Rents supplied under other ways of writing a period."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.supplied_inputs import is_supplied_input

RENT = "gov.contrib.policyengine.economy.rent"
KEYS = ["2026", "month:2026-01:12", "year:2026", "year:2025:2", "2025", "2026-01"]


@pytest.mark.parametrize("name", ["personal_rent", "benunit_rent"])
@pytest.mark.parametrize("key", KEYS)
def test_period(name, key):
    where = "people" if name == "personal_rent" else "benunits"
    s = {
        "people": {"a": {"age": {"2026": 40}}},
        "benunits": {"f": {"members": ["a"]}},
        "households": {
            "h": {
                "members": ["a"],
                "rent": {"2026": 6000},
                "tenure_type": {"2026": "RENT_FROM_COUNCIL"},
            }
        },
    }
    s[where]["a" if where == "people" else "f"][name] = {key: 3000}
    out = []
    for reform in (None, {RENT: {"2026": 0.1}}):
        sim = Simulation(situation=s, reform=reform)
        v = [
            float(sim.calculate(x, 2026)[0])
            for x in (name, "benunit_rent", "uc_eligible_rent")
        ]
        pop = sim.populations["person" if where == "people" else "benunit"]
        from policyengine_core.periods import period

        value = pop(name, period(2026))
        out.append((v, is_supplied_input(pop, name, period(2026), value)))
    pytest.fail(f"{name} {key} {out}", pytrace=False)
