"""New Northern Ireland claims before Universal Credit rollout."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_universal_credit_northern_ireland_start_properties import (
    situation,
)


def test_jobseeker_with_rent():
    homes = situation(2016, [dict(adults=[30], tenure="RENT_FROM_COUNCIL")])
    homes["households"]["h0"]["rent"] = {2016: 4_000}
    sim = Simulation(situation=homes)
    assert sim.calculate("jsa_income", 2016)[0] == pytest.approx(73.10 * 52, abs=0.01)
    assert sim.calculate("housing_benefit", 2016)[0] == 4_000


@pytest.mark.parametrize("year", [2015, 2016, 2017])
@pytest.mark.parametrize("ill", [False, True])
@pytest.mark.parametrize("reported", [True, False])
def test_capital_and_passport(year, ill, reported):
    capitals = [
        5999.99,
        6000,
        6000.01,
        6249.99,
        6250,
        6250.01,
        15999.99,
        16000,
        16000.01,
    ]
    homes = situation(
        year, [dict(adults=[30], tenure="RENT_FROM_COUNCIL")] * len(capitals)
    )
    for i, capital in enumerate(capitals):
        home = homes["households"][f"h{i}"]
        home["rent"] = {year: 4000}
        if reported:
            homes["benunits"][f"b{i}"]["benunit_reported_capital"] = {year: capital}
        else:
            home["savings"] = {year: capital}
        homes["people"][f"a{i}_0"]["uc_limited_capability_for_work"] = {year: ill}
    sim = Simulation(situation=homes)
    weekly = 73.10 + (29.05 if ill else 0)
    expected = [(weekly - n) * 52 for n in [0, 0, 1, 1, 1, 2, 40, 40]] + [0]
    np.testing.assert_allclose(
        sim.calculate("esa_income" if ill else "jsa_income", year),
        expected,
        atol=0.01,
        rtol=0,
    )
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit", year), [4000] * 8 + [0]
    )


def test_work_and_priority():
    cases = [(i, hours) for i in (0, 1) for hours in (23.99, 24, 24.01)]
    units = [dict(adults=[30, 31])] * len(cases)
    units += [dict(adults=[30], hours=h, earnings=3000) for h in (15.99, 16, 16.01)]
    units += [dict(adults=[age]) for age in (17, 18, 19, 24, 25, 26)]
    units += [dict(adults=[30], children=[3]), dict(adults=[30]), dict(adults=[30])]
    homes = situation(2016, units)
    for i, (partner, hours) in enumerate(cases):
        homes["people"][f"a{i}_{partner}"]["weekly_hours"] = {2016: hours}
    homes["people"]["a16_0"]["is_in_full_time_education"] = {2016: True}
    homes["people"]["a17_0"]["jsa_income_reported"] = {2016: 0}
    homes["people"]["a17_0"]["uc_limited_capability_for_work"] = {2016: False}
    sim = Simulation(situation=homes)
    expected = [114.85 * 52, 0, 0] * 2 + [73.10 * 52 - 3000 + 5 * 52, 0, 0]
    expected += [0] + [57.90 * 52] * 3 + [73.10 * 52] * 2 + [0, 0, 73.10 * 52]
    np.testing.assert_allclose(
        sim.calculate("jsa_income", 2016), expected, atol=0.01, rtol=0
    )
    assert sim.calculate("income_support", 2016)[15] == pytest.approx(3801.20, abs=0.01)


def test_support_group_and_reported_awards():
    homes = situation(2017, [dict(adults=[22])] * 4 + [dict(adults=[30, 31])] * 2)
    for i, unit in enumerate(homes["benunits"].values()):
        adult = homes["people"][f"a{i}_{int(i == 5)}"]
        adult["uc_limited_capability_for_work"] = {2017: True}
        adult["uc_limited_capability_for_WRA"] = {2017: i != 1}
        unit["claims_all_entitled_benefits"] = {2017: i != 2}
    homes["people"]["a3_0"]["esa_income_reported"] = {2017: 1000}
    homes["benunits"]["b3"]["benunit_reported_capital"] = {2017: 17000}
    sim = Simulation(situation=homes)
    expected = [(73.10 + 36.20) * 52, (73.10 + 29.05) * 52, 0, 1000]
    expected += [(114.85 + 36.20) * 52] * 2
    np.testing.assert_allclose(
        sim.calculate("esa_income", 2017), expected, atol=0.01, rtol=0
    )
    np.testing.assert_array_equal(sim.calculate("jsa_income", 2017), 0)
