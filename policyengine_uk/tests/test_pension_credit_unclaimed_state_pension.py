"""Pension Credit counts State Pension that a person has not claimed.

State Pension Credit Regulations 2002 (SI 2002/1792) reg. 18(1): a claimant
over the qualifying age is treated as having any retirement pension income
"for which no claim has been made". Under reg. 18(1CA) a benefit in payment
that the pension would reduce comes off it. Weekly rates are times 52.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

NATIONS = ("ENGLAND", "WALES", "SCOTLAND")
# Year: standard minimum guarantee for a single person and a couple (reg. 6).
GUARANTEE = {
    2015: (151.20, 230.85),
    2017: (159.35, 243.25),
    2019: (167.25, 255.25),
    2021: (177.10, 270.30),
    2023: (201.05, 306.85),
    2025: (227.10, 346.60),
    2026: (238.00, 363.25),
}


def simulate(year, homes, **options):
    """Each home is (nation, [families])."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for h, (nation, families) in enumerate(homes):
        members = []
        for f, family in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(family))]
            for name, person in zip(names, family):
                situation["people"][name] = {
                    variable: {year: value} for variable, value in person.items()
                }
            situation["benunits"][f"b{h}_{f}"] = {"members": names}
            members += names
        situation["households"][f"h{h}"] = {
            "members": members,
            "country": {year: nation},
        }
    return Simulation(situation=situation, **options)


def person(weekly_unclaimed=0, age=70, **inputs):
    return {"age": age, "unclaimed_state_pension": weekly_unclaimed * 52, **inputs}


def pension_credit(simulation, year):
    return simulation.calculate("pension_credit", year).tolist()


def test_full_new_state_pension_not_claimed():
    # £241.30 a week is above the guarantee of £238.00.
    simulation = simulate(2026, [(nation, [[person(241.30)]]) for nation in NATIONS])
    assert pension_credit(simulation, 2026) == [0, 0, 0]
    # The person does not receive the pension.
    assert simulation.calculate("state_pension", 2026).tolist() == [0, 0, 0]
    assert simulation.calculate("income_tax", 2026).tolist() == [0, 0, 0]


def test_northern_ireland_is_unchanged():
    # SI 2002/1792 covers Great Britain; SR 2003/28 has not been read.
    simulation = simulate(2026, [("NORTHERN_IRELAND", [[person(241.30)]])])
    assert pension_credit(simulation, 2026) == pytest.approx([238 * 52], abs=0.01)


@pytest.mark.parametrize("year", list(GUARANTEE))
def test_singles_couples_and_exact_limits(year):
    single, couple = GUARANTEE[year]
    homes = [
        ("ENGLAND", [family])
        for family in (
            [person(100)],
            [person(0)],
            [person(single - 1)],
            [person(single)],
            [person(single + 1)],
            [person(60), person(80)],
            [person(0), person(80)],
        )
    ]
    guarantee = simulate(year, homes).calculate("guarantee_credit", year)
    assert guarantee.tolist() == pytest.approx(
        [
            52 * amount
            for amount in (
                single - 100,
                single,
                1,
                0,
                0,
                couple - 140,
                couple - 80,
            )
        ],
        abs=0.05,
    )


def test_same_credit_as_when_the_pension_is_claimed():
    # At these amounts nobody pays tax, so claiming changes only who holds it.
    amounts = [20, 90, 150, 200]
    unclaimed = simulate(2025, [("WALES", [[person(a, age=80)]]) for a in amounts])
    claimed = simulate(
        2025,
        [
            ("WALES", [[person(0, age=80, state_pension_reported=a * 52)]])
            for a in amounts
        ],
    )
    # The claimed pension of a person over 80 already holds the 25p addition.
    np.testing.assert_allclose(
        pension_credit(unclaimed, 2025), pension_credit(claimed, 2025), atol=0.05
    )


def test_carers_allowance_comes_off_the_pension():
    homes = [
        # Carer's Allowance of £83.30 is paid as no pension is.
        ("ENGLAND", [[person(100, care_hours=40)]]),
        ("ENGLAND", [[person(50, care_hours=40)]]),
        ("SCOTLAND", [[person(100, care_hours=40)]]),
    ]
    simulation = simulate(2025, homes)
    # £227.10 + £46.40 less £83.30 of allowance and £16.70 of pension; then
    # less the allowance alone, as £50 is below it.
    assert simulation.calculate("guarantee_credit", 2025).tolist() == pytest.approx(
        [52 * 173.50, 52 * 190.20, 52 * 173.50], abs=0.05
    )


def test_people_it_does_not_reach():
    homes = [
        # Nobody under the qualifying age is treated as having it.
        ("ENGLAND", [[person(200, age=60)]]),
        # A negative amount counts as nil.
        ("ENGLAND", [[person(-50)]]),
        # Another family's unclaimed pension is not the claimant's.
        ("ENGLAND", [[person(0)], [person(200, age=68)]]),
    ]
    simulation = simulate(2025, homes)
    counted = simulation.calculate(
        "pension_credit_unclaimed_state_pension_income", 2025
    )
    assert counted.tolist() == pytest.approx([0, 0, 0, 200 * 52], abs=0.01)
    assert simulation.calculate("guarantee_credit", 2025).tolist() == pytest.approx(
        [0, 227.10 * 52, 227.10 * 52, 27.10 * 52], abs=0.05
    )


def test_a_neighbours_input_changes_nothing_else():
    home = ("ENGLAND", [[{"age": 72, "state_pension_reported": 7_000}]])
    alone = simulate(2025, [home])
    together = simulate(2025, [home, ("ENGLAND", [[person(150)]])])
    for variable in (
        "pension_credit",
        "household_net_income",
        "winter_fuel_allowance",
        "council_tax_reduction",
    ):
        assert (
            together.calculate(variable, 2025)[0] == alone.calculate(variable, 2025)[0]
        )


def test_a_higher_guarantee_still_counts_it():
    reform = {
        "gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": {
            "2026": 250
        }
    }
    simulation = simulate(2026, [("ENGLAND", [[person(241.30)]])], reform=reform)
    # £250.00 less £241.30 a week.
    assert pension_credit(simulation, 2026) == pytest.approx([8.70 * 52], abs=0.05)
