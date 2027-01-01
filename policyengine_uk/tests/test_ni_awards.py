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
    assert sim.calculate("jsa_income", 2016)[0] == pytest.approx(73.10 * 52, abs=0.001)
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
    # SR 2017/51 reg 2(4)(c)(ii) removes the component on new claims.
    weekly = 73.10 + (29.05 if ill and year < 2017 else 0)
    expected = [(weekly - n) * 52 for n in [0, 0, 1, 1, 1, 2, 40, 40]] + [0]
    np.testing.assert_allclose(
        sim.calculate("esa_income" if ill else "jsa_income", year),
        expected,
        atol=0.001,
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
        sim.calculate("jsa_income", 2016), expected, atol=0.001, rtol=0
    )
    assert sim.calculate("income_support", 2016)[15] == pytest.approx(
        3801.20, abs=0.001
    )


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
    # The support component brings the enhanced disability premium: 15.90 for a
    # single person and 22.85 for a couple in 2017-18 (Sch 4 para 7(1)(a)).
    # The second claimant keeps the main-phase rate but has no work-related
    # component on a new claim from 3 April 2017 (SR 2017/51).
    # SR 2017/56 uprates Sch 4 para 13 from 10 April 2017.
    expected = [(73.10 + 36.55 + 15.90) * 52, 73.10 * 52, 0, 1000]
    expected += [(114.85 + 36.55 + 22.85) * 52] * 2
    np.testing.assert_allclose(
        sim.calculate("esa_income", 2017), expected, atol=0.001, rtol=0
    )
    np.testing.assert_array_equal(sim.calculate("jsa_income", 2017), 0)


ILL = {"uc_limited_capability_for_work": True, "uc_limited_capability_for_WRA": False}
SUPPORT = {**ILL, "uc_limited_capability_for_WRA": True}
WELL = {"uc_limited_capability_for_work": False, "uc_limited_capability_for_WRA": False}
LOSS = {"self_employment_income": -3_000}
CASES = {
    # Contributory ESA counts in full: 102.15 x 52 = 5,311.80 leaves nothing.
    "contributory ESA": ([{**ILL, "esa_contrib": 5_311.80}], [], 0, 0),
    # Couple's allowance 114.85 x 52 = 5,972.20 less 5,311.80.
    "partner's contributory ESA": ([{}, {"esa_contrib": 5_311.80}], [], 0, 660.40),
    # Reg 42: a partner on 24 hours bars ESA, and JSA too.
    "partner at 24 hours": ([ILL, {"weekly_hours": 24}], [], 0, 0),
    "partner under 24 hours": ([ILL, {"weekly_hours": 23.99}], [], 7_482.80, 0),
    # Reg 45(4): 3,000 a year for 10 hours is permitted work, ignored in full.
    "permitted work": (
        [{**ILL, "weekly_hours": 10, "employment_income": 3_000}],
        [],
        5_311.80,
        0,
    ),
    "16 hours isn't permitted": (
        [{**ILL, "weekly_hours": 16, "employment_income": 3_000}],
        [],
        0,
        0,
    ),
    # Working Tax Credit of 3,971.20 and earnings of 2,480 exceed JSA of 5,972.20.
    "Working Tax Credit": (
        [
            {"weekly_hours": 8, "employment_income": 1_000},
            {"weekly_hours": 16, "employment_income": 2_000},
        ],
        [8],
        0,
        0,
    ),
    # Support group beats Income Support of 3,801.20: (73.10 + 36.20 + 15.75) x 52.
    "lone parent in the support group": ([SUPPORT], [3], 6_502.60, 0),
    # The loss doesn't reduce the partner's 4,000: 5,972.20 - (4,000 - 520).
    "loss": ([LOSS, {"weekly_hours": 10, "employment_income": 4_000}], [], 0, 2_492.20),
    "larger loss": (
        [
            {"self_employment_income": -30_000},
            {"weekly_hours": 10, "employment_income": 4_000},
        ],
        [],
        0,
        2_492.20,
    ),
    # ESA has no disability premium.
    "disabled": ([{**ILL, "is_disabled_for_benefits": True}], [], 5_311.80, 0),
}


@pytest.mark.parametrize("case", CASES)
def test_income_and_work_by_hand(case):
    adults, children, esa, jsa = CASES[case]
    homes = situation(2016, [dict(adults=[45] * len(adults), children=children)])
    for i, inputs in enumerate(adults):
        for name, value in {**WELL, **inputs}.items():
            homes["people"][f"a0_{i}"][name] = {2016: value}
    sim = Simulation(situation=homes)
    awards = [sim.calculate(n, 2016)[0] for n in ("esa_income", "jsa_income")]
    np.testing.assert_allclose(awards, [esa, jsa], atol=0.001, rtol=0)
    if esa or jsa:
        assert sim.calculate("income_support", 2016)[0] == 0


@pytest.mark.parametrize(
    "entered,ill", [("esa_income", 0), ("jsa_income", 1), ("income_support", 1)]
)
def test_an_entered_award_stands_alone(entered, ill):
    homes = situation(2016, [dict(adults=[45])])
    homes["people"]["a0_0"]["uc_limited_capability_for_work"] = {2016: bool(ill)}
    homes["benunits"]["b0"][entered] = {2016: 3_000}
    sim = Simulation(situation=homes)
    names = ("esa_income", "jsa_income", "income_support")
    assert [float(sim.calculate(n, 2016)[0]) for n in names] == [
        3_000 * (n == entered) for n in names
    ]


def test_a_reform_that_delays_the_start_keeps_these_benefits_open():
    reform = {
        "gov.dwp.universal_credit.in_operation_in_northern_ireland": {"2018": False}
    }
    homes = situation(2018, [dict(adults=[30])])
    delayed = Simulation(situation=homes, reform=reform)
    assert delayed.calculate("jsa_income", 2018)[0] == pytest.approx(
        3_801.20, abs=0.001
    )
    assert Simulation(situation=homes).calculate("jsa_income", 2018)[0] == 0
