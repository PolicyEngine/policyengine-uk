"""The Business Asset Disposal Relief lifetime limit from 6 April 2027.

Budget 2026 cuts the limit from £1,000,000 to £500,000 for qualifying
disposals from that day. Relief gains up to the limit bear 18% and the rest
the main rates, and the £3,000 exempt amount comes off the gains taxed most
(TCGA 1992 s. 1K(5)). The amounts below are worked out by hand.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
LIMIT = "gov.hmrc.cgt.badr.lifetime_limit"


def tax(year, people, reform=None, region="LONDON", benunits=None):
    """Capital Gains Tax for people given as (wages, gains, relief gains)."""
    names = [f"person_{i}" for i in range(len(people))]
    situation = {
        "people": {
            name: {
                "age": {year: 45},
                "employment_income": {year: wages},
                "capital_gains_before_response": {year: gains},
                "capital_gains_badr": {year: relief},
            }
            for name, (wages, gains, relief) in zip(names, people)
        },
        "benunits": {
            f"benunit_{i}": {"members": members}
            for i, members in enumerate(benunits or [[name] for name in names])
        },
        "households": {"household": {"members": names, "region": {year: region}}},
    }
    simulation = Simulation(situation=situation, reform=reform)
    return simulation.calculate("capital_gains_tax", year)


@pytest.mark.parametrize(
    "year, expected",
    [
        # 10% to 2024-25, 14% in 2025-26, 18% from 2026-27, all on
        # £900,000 less the exempt amount.
        (2020, (900_000 - 12_300) * 0.10),
        (2025, (900_000 - 3_000) * 0.14),
        (2026, 161_460),
        # £500,000 x 18% + (£400,000 - £3,000) x 24% = £90,000 + £95,280.
        (2027, 185_280),
        (2030, 185_280),
    ],
)
def test_nine_hundred_thousand_of_relief_gains(year, expected):
    result = tax(year, [(60_000, 900_000, 900_000)])
    np.testing.assert_allclose(result, [expected], atol=0.1)


@pytest.mark.parametrize("region", REGIONS)
def test_the_limit_is_each_persons_own_in_every_nation(region):
    people = [
        # A couple: £500,000 each is all within the limit,
        # £497,000 x 18% = £89,460 each.
        (60_000, 500_000, 500_000),
        (60_000, 500_000, 500_000),
        # A second family. One pound over: £500,000 x 18%, and the exempt
        # amount takes the pound at 24% and then £2,999 at 18%.
        (60_000, 500_001, 500_001),
        # £100,000 of relief gains and £600,000 of others:
        # £18,000 + £597,000 x 24% = £161,280.
        (60_000, 700_000, 100_000),
        (60_000, 0, 0),
        (60_000, -20_000, 0),
    ]
    names = [f"person_{i}" for i in range(6)]
    result = tax(
        2027, people, region=region, benunits=[names[:2], names[2:4], names[4:]]
    )
    expected = [89_460, 89_460, 497_001 * 0.18, 161_280, 0, 0]
    np.testing.assert_allclose(result, expected, atol=0.1)


def test_a_reform_can_keep_the_old_limit():
    # The realisation response would move gains, so switch it off.
    reform = {
        LIMIT: {"2027": 1_000_000},
        "gov.simulation.capital_gains_responses.elasticity": {"2027": 0},
    }
    result = tax(2027, [(60_000, 900_000, 900_000)], reform=reform)
    np.testing.assert_allclose(result, [161_460], atol=0.1)


def test_investors_relief_keeps_its_own_limit():
    # £897,000 x 18%: the cut is to Business Asset Disposal Relief alone.
    situation = {
        "people": {
            "person": {
                "age": {2027: 45},
                "employment_income": {2027: 60_000},
                "capital_gains_before_response": {2027: 900_000},
                "capital_gains_investors_relief": {2027: 900_000},
            }
        },
        "benunits": {"benunit": {"members": ["person"]}},
        "households": {"household": {"members": ["person"]}},
    }
    result = Simulation(situation=situation).calculate("capital_gains_tax", 2027)
    np.testing.assert_allclose(result, [161_460], atol=0.1)
