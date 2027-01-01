"""Universal Credit's start in Northern Ireland.

SR 2017/190 art. 4 brought claims into operation on 27 September 2017, in the
first postcode districts only; the last districts opened on 5 December 2018
(SR 2018/138 art. 3). The annual model opens claims there from 2018-19.

Amounts by hand for a lone parent of two (born before April 2017) with
£12,000 earned over 30 hours a week in 2016-17, each daily element rounded up
to a penny over 365 days:

- Working Tax Credit elements: (5.37 basic + 5.51 lone parent + 2.22 for 30
  hours) x 365 = 4,781.50.
- Child Tax Credit elements: (1.50 family + 2 x 7.62) x 365 = 6,110.10.
- Income reduction: 41% x (12,000 - 6,420) = 2,287.80, taken from Working Tax
  Credit first, leaving 2,493.70 and the whole 6,110.10.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

PARAMETER = "gov.dwp.universal_credit.in_operation_in_northern_ireland"
REGIONS = ["NORTHERN_IRELAND", "LONDON", "WALES", "SCOTLAND"]


def situation(year, units, region="NORTHERN_IRELAND", separate_homes=True):
    """Made-up families, each a dict with adults, children and amounts."""
    people, benunits, households = {}, {}, {}
    for i, unit in enumerate(units):
        members = []
        for j, age in enumerate(unit["adults"]):
            name = f"a{i}_{j}"
            people[name] = {"age": {year: age}}
            if j == 0:
                people[name].update(
                    {
                        "employment_income": {year: unit.get("earnings", 0)},
                        "weekly_hours": {year: unit.get("hours", 0)},
                        "working_tax_credit_reported": {year: unit.get("wtc", 0)},
                        "child_tax_credit_reported": {year: unit.get("ctc", 0)},
                        "housing_benefit_reported": {year: unit.get("hb", 0)},
                    }
                )
            members.append(name)
        for j, age in enumerate(unit.get("children", [])):
            people[f"c{i}_{j}"] = {"age": {year: age}}
            members.append(f"c{i}_{j}")
        benunits[f"b{i}"] = {
            "members": members,
            "would_claim_uc": {year: unit.get("would_claim_uc", True)},
        }
        home = f"h{i}" if separate_homes else "h0"
        households.setdefault(
            home,
            {
                "members": [],
                "region": {year: unit.get("region", region)},
                "tenure_type": {year: unit.get("tenure", "OWNED_OUTRIGHT")},
            },
        )["members"] += members
    return {"people": people, "benunits": benunits, "households": households}


LONE_PARENT = dict(
    adults=[35], children=[3, 4], earnings=12_000, hours=30, wtc=1, ctc=1
)


@pytest.mark.parametrize("reported", [0, 1])
def test_lone_parent_in_2016_17_gets_tax_credits_not_universal_credit(reported):
    """With the credits reported, and with nothing entered about claims."""
    unit = dict(LONE_PARENT, wtc=reported, ctc=reported)
    simulation = Simulation(situation=situation(2016, [unit]))
    assert simulation.calculate("universal_credit", 2016)[0] == 0
    assert simulation.calculate("working_tax_credit", 2016)[0] == pytest.approx(
        2_493.70, abs=0.01
    )
    assert simulation.calculate("child_tax_credit", 2016)[0] == pytest.approx(
        6_110.10, abs=0.01
    )


@pytest.mark.parametrize("year", range(2015, 2028))
def test_claims_open_in_2018_19_in_northern_ireland_only(year):
    units = [dict(LONE_PARENT, region=region) for region in REGIONS]
    simulation = Simulation(situation=situation(year, units))
    expected = [year >= 2018, True, True, True]
    claims = simulation.calculate("claims_universal_credit", year)
    np.testing.assert_array_equal(claims, expected)
    np.testing.assert_array_equal(
        simulation.calculate("wtc_terminated_by_universal_credit_claim", year),
        expected,
    )


def test_two_families_in_one_home_and_a_workless_family():
    """The second family is also kept out of Universal Credit. It reports
    nothing and gets Child Tax Credit: (7.62 + 1.50) x 365 = 3,328.80."""
    units = [LONE_PARENT, dict(adults=[40, 41], children=[10])]
    simulation = Simulation(situation=situation(2016, units, separate_homes=False))
    np.testing.assert_array_equal(
        simulation.calculate("universal_credit", 2016), [0, 0]
    )
    np.testing.assert_allclose(
        simulation.calculate("tax_credits", 2016), [8_603.80, 3_328.80], atol=0.01
    )


def test_reform_moves_the_start_for_both_the_claim_and_working_tax_credit():
    reform = Reform.from_dict({PARAMETER: {"2016": True}}, country_id="uk")
    simulation = Simulation(situation=situation(2016, [LONE_PARENT]), reform=reform)
    assert simulation.calculate("claims_universal_credit", 2016)[0]
    assert simulation.calculate("universal_credit", 2016)[0] > 0
    assert simulation.calculate("tax_credits", 2016)[0] == 0


@pytest.mark.parametrize("year,last_open", [(2016, True), (2018, False)])
def test_reform_that_delays_the_start_keeps_tax_credits_open(year, last_open):
    reform = Reform.from_dict({PARAMETER: {"2018": False}}, country_id="uk")
    unit = dict(LONE_PARENT, wtc=0, ctc=0)
    inputs = situation(year, [unit])
    simulation = Simulation(situation=inputs, reform=reform)
    assert simulation.calculate("universal_credit", year)[0] == 0
    assert simulation.calculate("tax_credits", year)[0] > 0
    unreformed = Simulation(situation=inputs)
    assert (unreformed.calculate("tax_credits", year)[0] > 0) == last_open


@pytest.mark.parametrize("report", [1, 8_000])
def test_a_universal_credit_report_from_before_the_start_blocks_nothing(report):
    """Neither early UC nor reported HB closes tax credits.
    Both families get £2,493.70 WTC plus £6,110.10 CTC."""
    unit = dict(LONE_PARENT, wtc=0, ctc=0)
    inputs = situation(2016, [unit, dict(unit, hb=3_000)])
    for name in ["a0_0", "a1_0"]:
        inputs["people"][name]["universal_credit_reported"] = {2016: report}
    simulation = Simulation(situation=inputs)
    np.testing.assert_allclose(
        simulation.calculate("tax_credits", 2016), [8_603.8000, 8_603.8000], atol=0.01
    )


def test_an_entered_universal_credit_award_takes_the_place_of_tax_credits():
    unit = dict(LONE_PARENT, wtc=0, ctc=0)
    inputs = situation(2016, [unit, unit])
    inputs["benunits"]["b0"]["universal_credit"] = {2016: 5_000}
    inputs["benunits"]["b1"]["universal_credit"] = {2016: 0}
    simulation = Simulation(situation=inputs)
    np.testing.assert_allclose(
        simulation.calculate("tax_credits", 2016), [0, 8_603.80], atol=0.01
    )


def test_an_entered_claim_does_not_end_working_tax_credit_before_the_start():
    inputs = situation(2016, [dict(LONE_PARENT, region=r) for r in REGIONS[:2]])
    for unit in inputs["benunits"].values():
        unit["claims_universal_credit"] = {2016: True}
    simulation = Simulation(situation=inputs)
    np.testing.assert_array_equal(
        simulation.calculate("wtc_terminated_by_universal_credit_claim", 2016),
        [False, True],
    )


def test_mixed_age_couple_reporting_universal_credit_too_early():
    """The report can't take them off Pension Credit where Universal Credit
    had not started; it still does in Great Britain."""
    couple = dict(adults=[70, 55])
    inputs = situation(
        2016, [couple, dict(couple, region="WALES")], region="NORTHERN_IRELAND"
    )
    for name in ["a0_0", "a1_0"]:
        inputs["people"][name]["universal_credit_reported"] = {2016: 8_000}
        inputs["people"][name]["pension_credit_reported"] = {2016: 2_000}
    simulation = Simulation(situation=inputs)
    np.testing.assert_array_equal(
        simulation.calculate("meets_pension_credit_age_conditions", 2016),
        [True, False],
    )
    np.testing.assert_array_equal(
        simulation.calculate("pension_credit", 2016) > 0, [True, False]
    )
    np.testing.assert_array_equal(
        simulation.calculate("universal_credit", 2016) > 0, [False, True]
    )


UNITS = st.fixed_dictionaries(
    {
        "adults": st.lists(st.integers(18, 90), min_size=1, max_size=2),
        "children": st.lists(st.integers(0, 15), max_size=4),
        "earnings": st.sampled_from([-1_000, 0, 1, 6_420, 12_000, 60_000]),
        "hours": st.sampled_from([0, 15, 16, 24, 30, 40]),
        "wtc": st.sampled_from([0, 1_000]),
        "ctc": st.sampled_from([0, 1_000]),
        "hb": st.sampled_from([0, 3_000]),
        "tenure": st.sampled_from(["OWNED_OUTRIGHT", "RENT_FROM_COUNCIL"]),
        "would_claim_uc": st.booleans(),
    }
)
OUTPUTS = [
    "claims_universal_credit",
    "universal_credit",
    "child_tax_credit",
    "working_tax_credit",
    "housing_benefit",
    "benefit_cap_reduction",
]


@settings(
    max_examples=15,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    units=st.lists(UNITS, min_size=4, max_size=8),
    year=st.integers(2015, 2017),
)
def test_before_the_start_the_claim_flag_changes_nothing(units, year):
    """No UC before rollout. A working-age family willing to claim UC
    that reports one credit gets the same treatment as reporting both."""
    drawn = Simulation(situation=situation(year, units))
    pension = drawn.calculate("meets_pension_credit_age_conditions", year)
    controls = []
    for unit, older in zip(units, pension):
        control = dict(unit, would_claim_uc=False)
        reports = unit["ctc"] or unit["wtc"] or unit["hb"]
        if not older and unit["would_claim_uc"] and reports:
            control.update(ctc=1000, wtc=1000)
        controls.append(control)
    never = Simulation(situation=situation(year, controls))
    assert not drawn.calculate("claims_universal_credit", year).any()
    assert not drawn.calculate("universal_credit", year).any()
    for name in OUTPUTS:
        np.testing.assert_array_equal(
            drawn.calculate(name, year), never.calculate(name, year), err_msg=name
        )
