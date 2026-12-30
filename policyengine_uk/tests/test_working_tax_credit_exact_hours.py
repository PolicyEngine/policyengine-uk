"""A couple's hours that add up to exactly 24 or 30 a week are enough.

Working Tax Credit needs a couple with a child to work "not less than 24 hours"
between them (SI 2002/2005 reg. 4(1)), and "at least 30 hours" for the 30 hour
element (reg. 20(1)(c)(iii)), with one of them working at least 16. Stored
32-bit hours of 16.3 and 7.7 add up to a little under 24.
"""

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation


def simulate(year, families, reform=None):
    """Separate households in one simulation. A family is its members' inputs,
    its benefit unit's and its household's."""
    people, benunits, households = {}, {}, {}

    def dated(inputs):
        return {key: {year: value} for key, value in inputs.items()}

    for number, (members, benunit, household) in enumerate(families):
        names = [f"person_{number}_{place}" for place in range(len(members))]
        for name, member in zip(names, members):
            people[name] = dated({"age": 40, **member})
        benunits[f"benunit_{number}"] = {"members": names, **dated(benunit)}
        households[f"household_{number}"] = {
            "members": names,
            **dated({"region": "LONDON", **household}),
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


CLAIM = {"working_tax_credit_reported": 3_000}
NO_UC = {"would_claim_uc": False, "would_claim_pc": False}
# A year's basic and couple elements, and the 30 hour element (SI 2002/2005
# Sch. 2): £1,960 + £2,010 and £810, then £2,435 + £2,500 and £1,015. Each is
# paid by the day, rounded up to the penny (SI 2002/2008 reg. 7(3)): 366 days at
# £5.36 + £5.50 and £2.22, 365 at £5.37 + £5.51 and £2.22, and 365 at
# £6.68 + £6.85 and £2.79.
AMOUNTS = {
    2015: (3_974.76, 812.52),
    2018: (3_971.20, 810.30),
    2024: (4_938.45, 1_018.35),
}
NATIONS = ("LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND")


def couple(first, second, region="LONDON", child=True):
    adults = [{"weekly_hours": first, **CLAIM}, {"weekly_hours": second}]
    return adults + [{"age": 3}] * child, NO_UC, {"region": region}


def pairs(tenths):
    """Hours that add up to ``tenths``, one of the couple working 16 or more."""
    return [(first / 10, (tenths - first) / 10) for first in range(160, tenths + 1, 3)]


@pytest.mark.parametrize("year", sorted(AMOUNTS))
def test_hours_of_exactly_24_and_30(year):
    # With no income the award is the elements in full.
    basic, thirty_hours = AMOUNTS[year]
    families, expected = [], []
    for tenths, award in (
        (239, 0),
        (240, basic),
        (241, basic),
        (299, basic),
        (300, basic + thirty_hours),
        (301, basic + thirty_hours),
    ):
        for number, hours in enumerate(pairs(tenths)):
            families.append(couple(*hours, NATIONS[number % 4]))
            expected.append(award)
    award = simulate(year, families).calculate("working_tax_credit", year)
    np.testing.assert_allclose(award, expected, atol=0.01)


def test_thirds_of_an_hour_and_annual_hours():
    # 16 hours 20 minutes and 7 hours 40 minutes are 24 hours. A minute less is
    # not.
    families = [
        couple(16 + 1 / 3, 7 + 2 / 3),
        couple(16 + 1 / 3, 7 + 39 / 60),
    ]
    eligible = simulate(2024, families).calculate("is_WTC_eligible", 2024)
    np.testing.assert_array_equal(eligible, [True, False])
    # 847.6 and 400.4 hours a year are 1,248, 24 a week over 52 weeks.
    adults = [{"hours_worked": 847.6, **CLAIM}, {"hours_worked": 400.4}]
    families = [(adults + [{"age": 3}], NO_UC, {})]
    assert simulate(2024, families).calculate("is_WTC_eligible", 2024)[0]


def test_the_other_conditions_still_decide():
    families = [
        # Nobody works 16 hours.
        couple(15.9, 8.1),
        # Without a child, 24 joint hours are not enough.
        couple(16.3, 7.7, child=False),
        # No hours.
        couple(0, 0),
        # A child's hours are not the couple's.
        (
            [
                {"weekly_hours": 16.3, **CLAIM},
                {"weekly_hours": 7.6},
                {"age": 15, "weekly_hours": 0.1},
            ],
            NO_UC,
            {},
        ),
        couple(16.3, 7.7),
    ]
    eligible = simulate(2024, families).calculate("is_WTC_eligible", 2024)
    np.testing.assert_array_equal(eligible, [False, False, False, False, True])


def test_a_reformed_hours_limit_holds_at_the_exact_hours():
    path = "gov.dwp.tax_credits.working_tax_credit.min_hours.couple_with_children"
    reform = Reform.from_dict(
        {path: {"2024-01-01.2025-12-31": 28}},
        country_id="uk",
    )
    families = [couple(*hours) for tenths in (279, 280) for hours in pairs(tenths)]
    expected = [False] * len(pairs(279)) + [True] * len(pairs(280))
    eligible = simulate(2024, families, reform).calculate("is_WTC_eligible", 2024)
    np.testing.assert_array_equal(eligible, expected)


def test_a_reformed_limit_in_thirds_of_an_hour():
    # 20 hours and 4 hours 20 minutes are exactly 24 hours 20 minutes.
    path = "gov.dwp.tax_credits.working_tax_credit.min_hours.couple_with_children"
    reform = Reform.from_dict(
        {path: {"2024-01-01.2025-12-31": 24 + 1 / 3}}, country_id="uk"
    )
    families = [couple(20, 4 + 1 / 3), couple(20, 4 + 19 / 60)]
    eligible = simulate(2024, families, reform).calculate("is_WTC_eligible", 2024)
    np.testing.assert_array_equal(eligible, [True, False])
