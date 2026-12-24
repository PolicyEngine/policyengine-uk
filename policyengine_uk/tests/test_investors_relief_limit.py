"""Investors' Relief has a lifetime limit of its own (TCGA 1992 s. 169VK).

The limit was £10 million until 30 October 2024 and is £1 million since, next
to the limit for Business Asset Disposal Relief (s. 169N(4)). Both reliefs
charge the same rate. The amounts are worked out by hand.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

LIMIT = "gov.hmrc.cgt.investors_relief.lifetime_limit"
RESPONSE = "gov.simulation.capital_gains_responses.elasticity"


def gainer(wages, investors=0, disposal=0, residential=0, other=0):
    return {
        "employment_income": wages,
        "capital_gains_before_response": investors + disposal + residential + other,
        "capital_gains_investors_relief": investors,
        "capital_gains_badr": disposal,
        "capital_gains_residential_property": residential,
    }


def tax(year, people, region="LONDON", benunits=None, reform=None):
    names = [f"person_{i}" for i in range(len(people))]
    simulation = Simulation(
        situation={
            "people": {
                name: {
                    "age": {year: 45},
                    **{key: {year: value} for key, value in person.items()},
                }
                for name, person in zip(names, people)
            },
            "benunits": {
                f"benunit_{i}": {"members": members}
                for i, members in enumerate(benunits or [[name] for name in names])
            },
            "households": {"household": {"members": names, "region": {year: region}}},
        },
        reform=reform,
    )
    return simulation.calculate("capital_gains_tax", year)


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_three_million_of_investors_relief_gains_in_2023_24(region):
    # £2,994,000 x 10%. Held to £1 million, it was £498,800. The partner's
    # and the second family's gains have limits of their own.
    people = [gainer(100_000, 3_000_000)] * 2 + [gainer(100_000), gainer(100_000)]
    names = [f"person_{i}" for i in range(4)]
    result = tax(2023, people, region, benunits=[names[:2], names[2:]])
    np.testing.assert_allclose(result, [299_400, 299_400, 0, 0], atol=0.5)


@pytest.mark.parametrize(
    "year, person, expected",
    [
        # The £10 million limit holds in 2015-16 and, as the model takes the
        # limit at the start of the year, in 2024-25.
        (2015, gainer(60_000, 2_000_000), (2_000_000 - 11_100) * 0.1),
        (2024, gainer(60_000, 2_000_000), (2_000_000 - 3_000) * 0.1),
        # £1 million at 14%, then £500,000 - £3,000 at 24%.
        (2025, gainer(60_000, 1_500_000), 140_000 + 119_280),
        # Exactly at the limit, and £1 million under each relief.
        (2025, gainer(60_000, 1_000_000), 997_000 * 0.14),
        (2025, gainer(60_000, 1_000_000, 1_000_000), 1_997_000 * 0.14),
        (2026, gainer(60_000, 1_000_000, 1_000_000), 1_997_000 * 0.18),
        # Relief gains fill the £20,270 of basic rate band first (s. 1I(4)),
        # so £7,000 of residential gains bears 24%.
        (2025, gainer(30_000, 20_270, 0, 10_000), 2_837.8 + 1_680),
        (2025, gainer(30_000), 0),
    ],
)
def test_the_limit_and_band_by_year(year, person, expected):
    np.testing.assert_allclose(tax(year, [person]), [expected], rtol=1e-6, atol=0.02)


def test_amounts_without_matching_gains_are_ignored():
    people = [
        {**gainer(60_000), "capital_gains_investors_relief": 50_000},
        {**gainer(60_000, other=10_000), "capital_gains_investors_relief": -5_000},
        # More than the total counts up to the total: £7,000 x 14%.
        {**gainer(60_000, other=10_000), "capital_gains_investors_relief": 50_000},
    ]
    np.testing.assert_allclose(tax(2025, people), [0, 1_680, 980], atol=0.02)


def test_a_reform_can_end_the_relief():
    reform = {LIMIT: {"2025": 0}, RESPONSE: {"2025": 0}}
    result = tax(2025, [gainer(60_000, 103_000)], reform=reform)
    np.testing.assert_allclose(result, [24_000], atol=0.05)


def test_a_reform_keeps_the_gains_apart_as_they_respond():
    # All the gains qualify, so every pound left after the response to a
    # higher relief rate bears that rate.
    people = [gainer(60_000, 103_000)]
    names = ["person_0"]
    simulation = Simulation(
        situation={
            "people": {
                "person_0": {
                    "age": {2025: 45},
                    **{key: {2025: value} for key, value in people[0].items()},
                }
            },
            "benunits": {"benunit": {"members": names}},
            "households": {"household": {"members": names}},
        },
        reform={"gov.hmrc.cgt.badr.rate": {"2025": 0.2}},
    )
    gains = simulation.calculate("capital_gains", 2025)[0]
    assert 0 < gains < 103_000
    assert simulation.calculate("capital_gains_tax", 2025)[0] == pytest.approx(
        (gains - 3_000) * 0.2, rel=1e-4
    )
