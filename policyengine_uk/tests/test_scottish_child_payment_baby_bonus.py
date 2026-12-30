"""Tests for the Scottish Child Payment baby bonus contrib reform.

The £40/week rate for under-1s was announced in the Scottish Budget 2026-27 but
is not in legislation: SSI 2026/170 reg 8 sets a single flat rate with no
under-1 tier. It must therefore stay out of the baseline and only apply when a
reform switches ``gov.contrib.scotland.scottish_child_payment.in_effect`` on.

The comparisons below use the ordinary rate for the year, whatever that is:
only the 2026-27 figure of GBP 28.20 is set by regulation, while later years
are uprated forecasts. The tests with the switch off assert that an under-1 is
paid the same rate as an older child, so they hold whatever those later figures
become. The others assert amounts, some of them forecasts (GBP 29.20 a week in
2027-28), and need a new figure when the forecast changes.

Same class of defect as issue #1852, which covers the Two Child Limit Payment.
"""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

IN_EFFECT = "gov.contrib.scotland.scottish_child_payment.in_effect"
UNDER_ONE = "gov.contrib.scotland.scottish_child_payment.under_one"


def situation(year: int) -> dict:
    return {
        "people": {
            "parent": {"age": {year: 30}},
            "baby": {"age": {year: 0}},
            "child": {"age": {year: 5}},
        },
        "benunits": {
            "benunit": {
                "members": ["parent", "baby", "child"],
                "universal_credit": {year: 5_000},
            }
        },
        "households": {
            "household": {
                "members": ["parent", "baby", "child"],
                "region": {year: "SCOTLAND"},
            }
        },
    }


def scp(year: int, scenario: Scenario = None) -> list:
    simulation = Simulation(situation=situation(year), scenario=scenario)
    return list(simulation.calculate("scottish_child_payment", year))


@pytest.mark.parametrize("year", [2026, 2027, 2028])
def test_baby_bonus_not_in_baseline(year: int):
    """Under-1s get the same ordinary rate as older children in the baseline."""
    _, baby, child = scp(year)

    assert baby == pytest.approx(child, abs=1e-2), (
        f"In {year} an under-1 received {baby:,.2f} against {child:,.2f} for a "
        "5-year-old: the SCP baby bonus is leaking into the baseline."
    )


def test_baby_bonus_applies_when_switched_on():
    """A reform setting `in_effect` still raises the under-1 rate to £40/week."""
    scenario = Scenario(
        applied_before_data_load=True,
        parameter_changes={IN_EFFECT: True},
    )
    _, baby, child = scp(2027, scenario)

    # £40.00/week vs the September-CPI projected ordinary rate £29.20/week.
    assert baby == pytest.approx(2_080, abs=10)
    assert child == pytest.approx(1_518.40, abs=0.01)


@pytest.mark.parametrize(
    "year,changes,baby_weekly,child_weekly",
    [
        # The first announced amount is for 2027-28. Before it, a baby keeps
        # the ordinary payment: £26.70 a week in 2024-25, £28.20 in 2026-27.
        (2024, {}, 26.70, 26.70),
        (2026, {}, 28.20, 28.20),
        (2027, {}, 40.00, 29.20),
        # A reform can set an amount for an earlier year, or none for a later.
        (2026, {UNDER_ONE: {"2026": 40.0}}, 40.00, 28.20),
        (2027, {UNDER_ONE: {"2027": 0}}, 29.20, 29.20),
    ],
)
def test_a_baby_keeps_the_ordinary_payment_where_no_bonus_amount_is_set(
    year, changes, baby_weekly, child_weekly
):
    scenario = Scenario.from_reform({IN_EFFECT: {str(year): True}, **changes})
    assert scp(year, scenario) == pytest.approx(
        [0, 52 * baby_weekly, 52 * child_weekly], abs=0.01
    )
