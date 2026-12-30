"""Northern Ireland, before the annual Universal Credit start."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_universal_credit_northern_ireland_start_properties import (
    LONE_PARENT,
    situation,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize("reported", [True, False])
def test_property_and_financial_capital(reported):
    homes = situation(2016, [dict(adults=[30])] * 6)
    # SR 2008/280 regs 113 and 118. £1,000 less 10% adds £900.
    for i, balance in enumerate([16000.01, 16000.01, 15000, 15099.99, 15100, 15100.01]):
        home = homes["households"][f"h{i}"]
        home["owned_land"] = {2016: 1000}
        if reported:
            homes["benunits"][f"b{i}"]["benunit_reported_capital"] = {2016: balance}
        else:
            home["savings"] = {2016: balance}
        adult = homes["people"][f"a{i}_0"]
        adult["uc_limited_capability_for_work"] = {2016: i in (1, 2)}
        adult["uc_limited_capability_for_WRA"] = {2016: False}
    homes["people"]["a2_0"]["esa_contrib"] = {2016: 3801.20}
    sim = Simulation(situation=homes)
    # At £15,900 the £40 weekly tariff exceeds £29.05 left after ESA.
    np.testing.assert_array_equal(sim.calculate("esa_income", 2016), 0)
    np.testing.assert_allclose(
        sim.calculate("jsa_income", 2016),
        [0, 0, 0, 1721.2000, 1721.2000, 0],
        atol=0.001,
        rtol=0,
    )


@pytest.mark.parametrize("reported", [True, False])
def test_parent_capital(reported):
    balances = [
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
    homes = situation(2016, [dict(adults=[30], children=[3])] * len(balances))
    for i, balance in enumerate(balances):
        if reported:
            homes["benunits"][f"b{i}"]["benunit_reported_capital"] = {2016: balance}
        else:
            homes["households"][f"h{i}"]["savings"] = {2016: balance}
    sim = Simulation(situation=homes)
    # SR 1987/459 regs 45 and 53. £73.10 less £1 per £250 or part above £6,000.
    np.testing.assert_allclose(
        sim.calculate("income_support", 2016),
        [(73.10 - step) * 52 for step in (0, 0, 1, 1, 1, 2, 40, 40)] + [0],
        atol=0.001,
        rtol=0,
    )
    np.testing.assert_allclose(
        sim.calculate("child_tax_credit", 2016), 3328.8000, atol=0.001, rtol=0
    )


def test_parent_above_limit_has_no_housing_passport():
    family = dict(
        adults=[25], children=[3], earnings=260, hours=15.9, tenure="RENT_FROM_COUNCIL"
    )
    homes = situation(2017, [family])
    homes["households"]["h0"]["rent"] = {2017: 4000}
    homes["benunits"]["b0"]["benunit_reported_capital"] = {2017: 16000.01}
    sim = Simulation(situation=homes)
    assert sim.calculate("income_support", 2017)[0] == 0
    assert sim.calculate("housing_benefit", 2017)[0] == 0
    # (£1.50 + £7.62) × 365.
    assert sim.calculate("child_tax_credit", 2017)[0] == pytest.approx(
        3328.8000, abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_contributory_income_counted_once(reverse):
    entries = ["esa_contrib", "esa_contrib_reported", "jsa_contrib_reported", None]
    if reverse:
        entries.reverse()
    homes = situation(2016, [dict(adults=[30, 31])] * len(entries))
    for i, name in enumerate(entries):
        person = homes["people"][f"a{i}_0"]
        if name and name.startswith("esa"):
            person["uc_limited_capability_for_work"] = {2016: True}
            person["uc_limited_capability_for_WRA"] = {2016: False}
            person[name] = {2016: 5311.80}
        elif name:
            person[name] = {2016: 1000}
    sim = Simulation(situation=homes)
    # (£114.85 + £29.05) × 52 less £5,311.80. JSA has no component.
    for name, expected in (
        ("esa_income", [2171.0000, 2171.0000, 0, 0]),
        ("jsa_income", [0, 0, 4972.2000, 5972.2000]),
    ):
        np.testing.assert_allclose(
            sim.calculate(name, 2016),
            expected[::-1] if reverse else expected,
            atol=0.001,
            rtol=0,
        )


def test_entered_uc_preserves_reported_credits():
    homes = situation(2016, [LONE_PARENT])
    homes["benunits"]["b0"]["universal_credit"] = {2016: 5000}
    sim = Simulation(situation=homes)
    # £13.10 × 365 less 41% of £5,580 and £16.74 × 365 respectively.
    assert sim.calculate("universal_credit", 2016)[0] == 5000
    assert sim.calculate("working_tax_credit", 2016)[0] == pytest.approx(
        2493.7000, abs=0.001
    )
    assert sim.calculate("child_tax_credit", 2016)[0] == pytest.approx(
        6110.1000, abs=0.001
    )


def test_pensioner_tax_credits_and_rent():
    family = dict(
        adults=[70, 69],
        children=[12],
        earnings=12000,
        hours=30,
        tenure="RENT_FROM_COUNCIL",
    )
    homes = situation(2016, [family])
    homes["benunits"]["b0"]["benunit_reported_capital"] = {2016: 6000.01}
    homes["households"]["h0"]["rent"] = {2016: 4000}
    sim = Simulation(situation=homes)
    # One child (£1.50 + £7.62) × 365. Pension-age HB treatment is separate.
    assert sim.calculate("child_tax_credit", 2016)[0] == pytest.approx(
        3328.8000, abs=0.001
    )
    assert sim.calculate("working_tax_credit", 2016)[0] == pytest.approx(
        2493.7000, abs=0.001
    )
    assert sim.calculate("pension_credit", 2016)[0] == 0


def test_assessment_weeks_do_not_date_the_ni_component():
    homes = situation(2016, [dict(adults=[30], would_claim_uc=False)])
    homes["people"]["a0_0"].update(
        esa_contrib_use_assessed_award={2016: True},
        esa_contrib_assessed_conditions_met={2016: True},
        esa_contrib_assessed_assessment_phase_weeks={2016: 13},
        esa_contrib_assessed_work_related_group_weeks={2016: 39},
    )
    sim = Simulation(situation=homes)
    # Assessed mode is outside NI guidance. The annual component convention
    # leaves 13 × £29.05 after subtracting £73.10 × 52 + £29.05 × 39.
    assert sim.calculate("esa_contrib", 2016)[0] == pytest.approx(4934.1500, abs=0.001)
    assert sim.calculate("esa_income", 2016)[0] == pytest.approx(377.6500, abs=0.001)


def test_healthy_jobseeker_avoids_exempt_work_and_report_screens():
    import sys

    sim = Simulation(situation=situation(2015, [dict(adults=[30])]))
    calls = []

    def record(frame, event, arg):
        if event == "call":
            code = frame.f_code
            if code.co_name == "income_related_jsa_award" or (
                code.co_name == "formula"
                and code.co_filename.endswith("/esa_exempt_work_earnings.py")
            ):
                calls.append(code.co_name)

    previous = sys.getprofile()
    try:
        sys.setprofile(record)
        award = sim.calculate("jsa_income", 2015)
    finally:
        sys.setprofile(previous)
    assert award[0] == pytest.approx(3801.2000, abs=0.001)
    assert not calls


def test_parent_with_land_uses_one_balance_for_both_claims():
    homes = situation(2016, [dict(adults=[30], children=[3])] * 3)
    for i, total in enumerate((15100, 15100, 15100.01)):
        homes["households"][f"h{i}"].update(
            owned_land={2016: 1000}, savings={2016: 5000}
        )
        homes["benunits"][f"b{i}"]["benunit_reported_capital"] = {2016: total}
        homes["people"][f"a{i}_0"].update(
            uc_limited_capability_for_work={2016: i > 0},
            uc_limited_capability_for_WRA={2016: False},
        )
    sim = Simulation(situation=homes)
    # £15,100 replaces savings. £900 land brings the tariff to £40 a week.
    # ESA of (£73.10 + £29.05 - £40) × 52 beats IS of (£73.10 - £40) × 52.
    for name, expected in (
        ("income_support", [1721.2000, 0, 0]),
        ("esa_income", [0, 3231.8000, 0]),
    ):
        np.testing.assert_allclose(
            sim.calculate(name, 2016), expected, atol=0.001, rtol=0
        )


def test_rent_after_loss_of_passport_with_land():
    family = dict(
        adults=[21, 20],
        children=[7],
        tenure="RENT_FROM_COUNCIL",
        earnings=4134,
        hours=15.9,
    )
    homes = situation(2017, [family] * 4)
    for i, balance in enumerate((15099.99, 15100, 15100.01, 16000.01)):
        homes["households"][f"h{i}"].update(
            rent={2017: 4000}, savings={2017: 6000}, owned_land={2017: 1000}
        )
        homes["people"][f"a{i}_0"]["trading_loss"] = {2017: 1200}
        homes["benunits"][f"b{i}"]["benunit_reported_capital"] = {2017: balance}
    sim = Simulation(situation=homes)
    # SR 2006/405 reg 40. £900 land after sale expenses leaves room for
    # £15,100 financial capital. The £6,000 savings are already in the total.
    np.testing.assert_array_equal(
        sim.calculate("housing_benefit_eligible", 2017), [True, True, False, False]
    )
    np.testing.assert_array_equal(sim.calculate("housing_benefit", 2017)[2:], 0)
