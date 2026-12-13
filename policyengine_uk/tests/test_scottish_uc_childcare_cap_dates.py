"""Synthetic checks for the Scottish UC childcare deduction (SSI 2021/249)."""

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation
from policyengine_uk.system import system

CHILDCARE = "gov.local_authorities.scotland.council_tax_reduction.working_age.childcare"
ONE = f"{CHILDCARE}.universal_credit_maximum_one_child"
TWO = f"{CHILDCARE}.universal_credit_maximum_two_or_more_children"
DEDUCTION = "council_tax_reduction_working_age_childcare_deduction"


def deduction(weekly, reform=None):
    members = ["parent", "child"]
    situation = {
        "people": {
            "parent": {"age": {2023: 35}},
            "child": {"age": {2023: 5}, "childcare_expenses": {2023: weekly * 52}},
        },
        "benunits": {
            "family": {
                "members": members,
                "council_tax_reduction_working_age_has_universal_credit": {2023: True},
                "uc_childcare_element": {2023: weekly * 52 * 0.85},
            }
        },
        "households": {
            "home": {
                "members": members,
                "country": {2023: "SCOTLAND"},
                "region": {2023: "SCOTLAND"},
            }
        },
    }
    sim = Simulation(situation=situation, reform=reform)
    return sim.calculate(DEDUCTION, 2023)[0]


@settings(max_examples=8, deadline=None, derandomize=True)
@given(weekly=st.integers(0, 500))
@example(weekly=0)
@example(weekly=100)
@example(weekly=175)
@example(weekly=258)
def test_uniform_charges_cannot_exceed_cost_or_either_period_limit(weekly):
    # Reg 42(4)(a) and SSI 2023/197 reg 2(2)(a). A single average cap
    # would allow too much for a weekly cost between £175 and £258.
    expected = (88 * min(weekly, 175) + 278 * min(weekly, 258)) * 52 / 366
    actual = deduction(weekly)
    assert 0 <= actual <= weekly * 52 + 0.01
    assert actual == pytest.approx(expected, abs=0.01)


def test_bounded_reform_changes_only_july():
    # July has 31 days. The June rate resumes on 1 August.
    actual = deduction(400, reform={ONE: {"2023-07-01.2023-07-31": 200}})
    expected = (88 * 175 + 31 * 200 + 247 * 258) * 52 / 366
    assert actual == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "path, old, june, april, last",
    [(ONE, 175, 258, 275, 290), (TWO, 300, 442, 471, 497)],
)
def test_weekly_rates_keep_their_dates_through_projection(path, old, june, april, last):
    cap = system.parameters.get_child(path)
    assert cap("2023-06-27") == old
    assert cap("2023-06-28") == cap("2024-03-31") == june
    assert cap("2024-04-01") == april
    assert cap("2027-03-31") == last
    index = system.parameters.gov.benefit_uprating_cpi
    growth = index("2027-04-01") / index("2026-04-01")
    assert cap("2027-04-01") == pytest.approx(last * growth)
