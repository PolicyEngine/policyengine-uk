"""September branches reuse only amounts they would calculate identically."""

import numpy as np
import pytest
from policyengine_core.periods import period

from policyengine_uk.tests.test_uc_september_repair import families
from policyengine_uk.utils import uc_september


@pytest.mark.parametrize("year", [2016, 2021, 2023, 2026])
def test_annual_results_in_each_part(year):
    regions = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
    cases = [
        (pay, [(age, pupil, 2400)], 0, region)
        for region in regions
        for age in (15, 16)
        for pay, pupil in ((18000, False), (None, True))
    ]
    sim = families(year, cases)
    names = uc_september.ANNUAL_RESULTS
    for name in names:
        sim.calculate(name, year)
    seen = []

    def check(group):
        part = group.simulation
        if part is not sim:
            months = part.get_array(uc_september.PERIODS, year)
            seen.append(months[1])
            independent = families(year, [c for c in cases if c[1][0][0] == 16])
            independent.set_input(uc_september.PERIODS, year, months.copy())
            for name in names:
                actual = part.get_array(name, year)
                assert actual is not None, name
                expected = independent.calculate(name, year)
                whole = sim.get_array(name, year)
                selected = np.tile([False, False, True, True], 4)
                if len(whole) != len(cases):
                    selected = selected[sim.populations["benunit"].members_entity_id]
                assert whole[selected].tobytes() == expected.tobytes(), name
                assert actual.dtype == expected.dtype, name
                assert actual.tobytes() == expected.tobytes(), name
        return np.zeros(group.count)

    uc_september.september_parts(sim.populations["benunit"], period(year), check)
    assert seen == [12, 0]
