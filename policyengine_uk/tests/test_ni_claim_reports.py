"""Hand-entered Northern Ireland families before UC rollout."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_universal_credit_northern_ireland_start_properties import (
    LONE_PARENT,
    situation,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def test_tax_credit_reports_leave_other_claims_open():
    couple = dict(adults=[35, 36], children=[2, 8])
    homes = situation(
        2016,
        [
            dict(unit, tenure="RENT_FROM_COUNCIL")
            for unit in [
                *(dict(couple, ctc=value) for value in (0.99, 1, 1.01)),
                LONE_PARENT,
                dict(LONE_PARENT, wtc=0, ctc=0),
                dict(couple, ctc=1, hb=1),
                dict(adults=[35], children=[2], ctc=1),
                dict(adults=[35], children=[8], ctc=1),
            ]
        ],
    )
    for i, home in enumerate(homes["households"].values()):
        home["rent"] = {2016: 10400 if i in (3, 4) else 4160}
    homes["people"]["a7_0"]["uc_limited_capability_for_work"] = {2016: True}
    sim = Simulation(situation=homes)
    # SR 2015/124. Couple £114.85 weekly, single £73.10, ESA adds £29.05.
    jsa = sim.calculate("jsa_income", 2016)
    np.testing.assert_allclose(jsa[:3], 5972.2000, atol=0.001, rtol=0)
    assert jsa[5] == 0
    assert sim.calculate("income_support", 2016)[6] == pytest.approx(
        3801.2000, abs=0.001
    )
    assert sim.calculate("esa_income", 2016)[7] == pytest.approx(5311.8000, abs=0.001)
    hb = sim.calculate("housing_benefit", 2016)
    np.testing.assert_array_equal(hb[:3], 4160)
    # The same earnings and tax credits must give the same rent rebate.
    assert hb[3] == hb[4] > 0
