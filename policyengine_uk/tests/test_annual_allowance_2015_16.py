"""The pension annual allowance for 2015-16 (FA 2004 s. 228C).

That year is two: £80,000 for input from 6 April to 8 July 2015 (94 of the
year's 366 days), then nil plus up to £40,000 of what was left. The amounts
are worked out by hand.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

YEAR = 2015
CHARGEABLE = "pension_annual_allowance_chargeable_amount"
CHARGE = "personal_pension_contributions_tax"
SHARE = "pension_input_share_before_9_july_2015"
UNUSED = "unused_pension_annual_allowance"


def simulate(people, region="LONDON", benunits=None, reform=None, year=YEAR):
    names = [f"person_{i}" for i in range(len(people))]
    return Simulation(
        situation={
            "people": {
                name: {
                    "age": {year: 50},
                    "employment_income": {year: 200_000},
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


def saver(employer, **others):
    return {"employer_pension_contributions": employer, **others}


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_an_even_spread_through_the_year(region):
    people = [
        # £70,000 x 272/366 = £52,021.86 falls after 8 July, £12,021.86 over
        # £40,000, at 45%: £5,409.84. The old £40,000 limit gave £13,500.
        saver(70_000),
        # The partner's £50,000 puts £37,158.47 after 8 July: no charge.
        saver(50_000),
        # A second family.
        saver(0),
        saver(-1_000),
    ]
    simulation = simulate(
        people, region, benunits=[["person_0", "person_1"], ["person_2", "person_3"]]
    )
    np.testing.assert_allclose(
        simulation.calculate(CHARGEABLE, YEAR), [12_021.86, 0, 0, 0], atol=0.02
    )
    np.testing.assert_allclose(
        simulation.calculate(CHARGE, YEAR), [5_409.84, 0, 0, 0], atol=0.02
    )


@pytest.mark.parametrize(
    "first, second, unused, chargeable",
    [
        (80_000, 0, 0, 0),
        (80_001, 0, 0, 1),
        # All £80,000 used by 8 July leaves nothing for the rest.
        (80_000, 10_000, 0, 10_000),
        # £20,000 left, then exactly the £40,000 most that carries over.
        (60_000, 20_000, 0, 0),
        (60_000, 20_001, 0, 1),
        (40_000, 40_000, 0, 0),
        (40_000, 40_001, 0, 1),
        (0, 40_000, 0, 0),
        (0, 80_000, 0, 40_000),
        # Earlier years' allowance covers the first part, then the second.
        (90_000, 10_000, 15_000, 5_000),
        (0, 80_000, 100_000, 0),
    ],
)
def test_the_two_parts_at_their_limits(first, second, unused, chargeable):
    total = first + second
    person = saver(total, **{SHARE: first / total, UNUSED: unused})
    result = simulate([person]).calculate(CHARGEABLE, YEAR)
    np.testing.assert_allclose(result, [chargeable], atol=0.05)


@pytest.mark.parametrize(
    "standard, chargeable",
    [
        # £50,000 carries over: £52,021.86 - £50,000.
        (50_000, 2_021.86),
        (1_000_000, 0),
        # £17,978.14 of the £40,000 is used, and £20,000 carries over.
        (20_000, 32_021.86),
        (0, 70_000),
    ],
)
def test_a_reform_to_the_standard_allowance_moves_both_parts(standard, chargeable):
    path = "gov.hmrc.income_tax.allowances.annual_allowance.default"
    simulation = simulate([saver(70_000)], reform={path: {"2015": standard}})
    np.testing.assert_allclose(
        simulation.calculate(CHARGEABLE, YEAR), [chargeable], atol=0.02
    )


def test_later_years_do_not_use_the_split():
    person = saver(70_000, **{SHARE: 1, UNUSED: 0})
    result = simulate([person], year=2016).calculate(CHARGEABLE, 2016)
    # Adjusted income of £270,000 tapers the 2016-17 allowance to £10,000.
    np.testing.assert_allclose(result, [60_000], atol=0.01)


def test_drawn_savers_match_the_section_written_out():
    rng = np.random.default_rng(228)
    people = [
        saver(
            int(rng.integers(0, 260_000)),
            **{
                SHARE: float(rng.choice([0, 0.25, 0.5, rng.random(), 1])),
                UNUSED: int(rng.choice([0, 5_000, 60_000])),
            },
        )
        for _ in range(300)
    ]
    expected = []
    for person in people:
        first = person["employer_pension_contributions"] * person[SHARE]
        second = person["employer_pension_contributions"] - first
        unused = person[UNUSED]
        over = max(0, first - 80_000)
        used = min(over, unused)
        left = min(40_000, max(0, 80_000 - first))
        expected.append(over - used + max(0, second - left - (unused - used)))
    result = simulate(people).calculate(CHARGEABLE, YEAR)
    np.testing.assert_allclose(result, expected, atol=0.1)
