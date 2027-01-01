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
    # Reporting HB alongside CTC leaves the same £114.85 x 52 JSA.
    assert jsa[5] == pytest.approx(5972.2000, abs=0.001)
    assert sim.calculate("income_support", 2016)[6] == pytest.approx(
        3801.2000, abs=0.001
    )
    assert sim.calculate("esa_income", 2016)[7] == pytest.approx(5311.8000, abs=0.001)
    hb = sim.calculate("housing_benefit", 2016)
    np.testing.assert_array_equal(hb[:3], 4160)
    # The same earnings and tax credits must give the same rent rebate.
    assert hb[3] == hb[4] > 0


def test_a_family_that_declines_universal_credit_gets_what_it_reports():
    couple = dict(adults=[35, 36], children=[2, 8], tenure="RENT_FROM_COUNCIL", hb=1)
    homes = situation(2016, [couple, dict(couple, would_claim_uc=False)])
    for home in homes["households"].values():
        home["rent"] = {2016: 4160}
    sim = Simulation(situation=homes)
    # Main pays the second couple its Housing Benefit alone. The first would
    # have had Universal Credit there: now £114.85 x 52 and £16.74 x 365.
    for name, paid in {
        "housing_benefit": [4160, 4160],
        "jsa_income": [5972.2000, 0],
        "child_tax_credit": [6110.1000, 0],
    }.items():
        np.testing.assert_allclose(
            sim.calculate(name, 2016), paid, atol=0.001, rtol=0, err_msg=name
        )


def test_new_work_related_claim_after_april_2017():
    homes = situation(
        2017,
        [
            dict(adults=[35], children=[2]),
            dict(adults=[35], tenure="RENT_FROM_COUNCIL"),
            dict(adults=[35]),
            dict(adults=[35]),
        ],
    )
    for i in range(4):
        adult = homes["people"][f"a{i}_0"]
        adult["uc_limited_capability_for_work"] = {2017: True}
        adult["uc_limited_capability_for_WRA"] = {2017: False}
    homes["households"]["h1"]["rent"] = {2017: 4160}
    homes["benunits"]["b1"]["benunit_reported_capital"] = {2017: 16000}
    homes["people"]["a2_0"]["esa_income_reported"] = {2017: 5311.80}
    homes["people"]["a3_0"]["is_in_full_time_education"] = {2017: True}
    sim = Simulation(situation=homes)
    # SR 2017/51 removes the component on new claims. At £16,000,
    # (£73.10 - £40 tariff) × 52. A protected award can still be reported.
    esa = sim.calculate("esa_income", 2017)
    support = sim.calculate("income_support", 2017)
    np.testing.assert_allclose(
        esa + support,
        [3801.2000, 1721.2000, 5311.8000, 3801.2000],
        atol=0.001,
        rtol=0,
    )
    assert sim.calculate("housing_benefit", 2017)[1] == 4160


def test_jobseeker_reports_and_missing_cap_history():
    parent = dict(adults=[35], children=[2, 4, 6, 8, 10], tenure="RENT_FROM_COUNCIL")
    homes = situation(2016, [dict(adults=[35])] * 4 + [parent])
    homes["people"]["a0_0"]["jsa_contrib_reported"] = {2016: 1800}
    for i, award in enumerate((0.99, 1, 1.01), 1):
        homes["people"][f"a{i}_0"]["jsa_income_reported"] = {2016: award}
    homes["households"]["h4"]["rent"] = {2016: 14560}
    sim = Simulation(situation=homes)
    # The contributory payment leaves £73.10 × 52 less £1,800.
    # An income-based report instead identifies the award itself.
    np.testing.assert_allclose(
        sim.calculate("jsa_income", 2016)[:4],
        [2001.2000, 0.9900, 1.0000, 1.0100],
        atol=0.001,
        rtol=0,
    )
    # No qualifying history entered for SR 2016/178 regs 4 and 4A.
    assert sim.calculate("benefit_cap_reduction", 2016)[4] > 0


def test_annual_pay_and_unspecified_relationship():
    homes = situation(
        2017,
        [
            dict(adults=[35], earnings=6 * (500 + 150), hours=8),
            dict(adults=[35], earnings=2 * (500 + 400 + 300 + 150 + 100 + 50), hours=8),
            dict(adults=[52, 26], earnings=1560, hours=5, tenure="RENT_FROM_COUNCIL"),
        ],
    )
    homes["households"]["h2"]["rent"] = {2017: 4888}
    sim = Simulation(situation=homes)
    # Under the annual convention, £73.10 plus £5 disregard each week,
    # less annual wages. Age alone does not establish a partnership.
    assert not sim.calculate("is_couple", 2017)[2]
    np.testing.assert_allclose(
        sim.calculate("jsa_income", 2017),
        [161.2000, 1061.2000, 2501.2000],
        atol=0.001,
        rtol=0,
    )


def test_reporting_one_tax_credit_does_not_add_the_other():
    """Declining UC leaves one credit alone unless all claims are explicit."""
    units = [dict(LONE_PARENT, wtc=100, ctc=0), dict(LONE_PARENT, wtc=0, ctc=100)]
    # £4,781.50 less £2,287.80 WTC taper, plus £16.74 x 365 CTC.
    both = [[2_493.7000, 6_110.1000]] * 2
    reported = [[2_493.7000, 0], [0, 6_110.1000]]
    for willing, entered, expected in (
        (False, None, reported),
        (True, None, both),
        (False, True, both),
        (True, True, both),
        (True, False, reported),
    ):
        homes = situation(2016, units)
        for unit in homes["benunits"].values():
            unit["would_claim_uc"] = {2016: willing}
            if entered is not None:
                unit["claims_all_entitled_benefits"] = {2016: entered}
        sim = Simulation(situation=homes)
        paid = [
            sim.calculate(n, 2016) for n in ("working_tax_credit", "child_tax_credit")
        ]
        np.testing.assert_allclose(np.transpose(paid), expected, atol=0.001, rtol=0)
