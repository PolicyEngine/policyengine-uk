"""Universal Credit parents earning exactly £15,400 have a two-year-old's place.

SI 2014/2147 reg. 1 gives free early education where earned income is "not
exceeding" £3,850 over three assessment periods, £15,400 a year, and reads the
limit against a couple's combined income. Earnings that add up to exactly that
could come out a fraction of a penny above it.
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


def of_first_members(simulation, variable, year, families):
    values = np.asarray(simulation.calculate(variable, year))
    return values[np.cumsum([0] + [len(family[0]) for family in families[:-1]])]


MET = "meets_universal_credit_criteria_for_targeted_childcare_entitlement"
RENT = {"rent": 12_000, "tenure_type": "RENT_PRIVATELY"}


# The most each can earn in the year without tax or National Insurance.
UNTAXED = {2018: 8_400_00, 2022: 9_500_00, 2026: 12_500_00}


def couple(pence, step, year=2026):
    """A couple's pay, statutory sick pay and pay, with nothing deducted."""
    first = UNTAXED[year] - step * 7_19
    sick_pay = first * (step * 37 % 101) // 303
    return [
        {
            "employment_income": (first - sick_pay) / 100,
            "statutory_sick_pay": sick_pay / 100,
        },
        {"employment_income": (pence - first) / 100},
        {"age": 2},
    ]


@pytest.mark.parametrize("year", [2018, 2022, 2026])
def test_a_couple_earning_exactly_the_limit(year):
    # The regulation's one-period limit is £1,283.34, which twelve times over is
    # £15,400.08. So a year's earnings 12p over £15,400 exceed every limit.
    families, expected = [], []
    for pence, within in ((1_539_999, True), (1_540_000, True), (1_540_012, False)):
        for step in range(150):
            families.append((couple(pence, step, year), {}, RENT))
            expected.append(within)
    met = simulate(year, families).calculate(MET, year)
    np.testing.assert_array_equal(met, expected)


def test_no_award_no_earnings_and_a_second_family():
    parent = {"employment_income": 12_000.00, "statutory_sick_pay": 0}
    families = [
        # No earnings: within the limit.
        ([{}, {"age": 2}], {}, RENT),
        # Not on Universal Credit.
        ([{}, {"age": 2}], {"would_claim_uc": False}, RENT),
        # One parent under the limit alone, and over it with the partner.
        ([parent, {"age": 2}], {}, RENT),
        ([parent, {"employment_income": 3_400.12}, {"age": 2}], {}, RENT),
        # A loss doesn't come off a partner's pay.
        (
            [
                {"employment_income": 17_000},
                {"self_employment_income": -5_000},
                {"age": 2},
            ],
            {},
            RENT,
        ),
    ]
    met = simulate(2026, families).calculate(MET, 2026)
    np.testing.assert_array_equal(met, [True, False, True, False, False])


def test_a_reformed_limit_holds_at_the_exact_amount():
    reform = Reform.from_dict(
        {
            "gov.dfe.targeted_childcare_entitlement.income_limit.universal_credit": {
                "2026-01-01.2027-12-31": 14_000
            }
        },
        country_id="uk",
    )
    families, expected = [], []
    for pence, within in ((1_400_000, True), (1_400_001, False)):
        for step in range(150):
            families.append((couple(pence, step), {}, RENT))
            expected.append(within)
    met = simulate(2026, families, reform).calculate(MET, 2026)
    np.testing.assert_array_equal(met, expected)
