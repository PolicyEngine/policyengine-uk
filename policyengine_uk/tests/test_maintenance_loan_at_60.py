"""The maintenance loan at 60 or over follows regulation 80C.

Education (Student Support) Regulations 2011 reg. 80C: £4,582 in 2026/27 less
£1 for every complete £4.16 of household income over £25,000, and nothing where
that leaves less than £50. In 2025/26 it is £4,461 and £4.27. The regulation
has no upper income figure.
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


def splits(pence, count=40):
    """An amount in pence split over three inputs, in ``count`` fixed ways."""
    for step in range(1, count + 1):
        first = pence * (step * 37 % 101) // 101
        second = (pence - first) * (step * 53 % 97) // 97
        yield first, second, pence - first - second


# A student's own pay doesn't count (Sch. 4 para. 4(1)(a)).
INCOMES = ("private_pension_income", "savings_interest_income")
STUDENT = {"age": 65, "maintenance_loan_in_higher_education": True}


def loans(families, year=2026, reform=None):
    simulation = simulate(year, families, reform)
    return of_first_members(simulation, "maintenance_loan", year, families)


@pytest.mark.parametrize(
    "year, cases",
    [
        (
            2025,
            {
                0: 4_461,
                25_000: 4_461,
                # Student Finance England's table for the year.
                30_000: 3_291,
                35_000: 2_120,
                40_000: 949,
                43_835: 50,
                # 4,412 complete steps of £4.27 are £18,839.24.
                43_839.23: 50,
                43_839.24: 0,
            },
        ),
        (
            2026,
            {
                25_004.15: 4_582,
                25_004.16: 4_581,
                25_416.00: 4_482,
                30_000: 3_381,
                35_000: 2_179,
                40_000: 977,
                # £18,835 is 4,527 complete steps of £4.16.
                43_835: 55,
                43_835.01: 55,
                43_854: 50,
                # 4,533 steps are £18,857.28.
                43_857.27: 50,
                43_857.28: 0,
                90_000: 0,
            },
        ),
    ],
)
def test_the_loan_by_income(year, cases):
    families = [
        ([{**STUDENT, "private_pension_income": income}], {}, {}) for income in cases
    ]
    np.testing.assert_array_equal(loans(families, year), list(cases.values()))


def test_incomes_that_add_up_to_a_step():
    # £43,857.27 leaves £50 and a penny more leaves nothing, whether the income
    # is the student's or shared with a partner. A second family has none.
    families, expected = [], []
    for pence, loan in ((4_385_727, 50), (4_385_728, 0)):
        for first, second, third in splits(pence):
            amounts = [first / 100, second / 100, third / 100]
            student = {**STUDENT, **dict(zip(INCOMES, amounts))}
            partner = {"age": 62, "private_pension_income": amounts[2]}
            families.append(([student, partner], {}, {}))
            expected.append(loan)
    families.append(([STUDENT], {}, {}))
    expected.append(4_582)
    np.testing.assert_array_equal(loans(families), expected)


def test_a_loss_the_nations_and_age():
    pension = {"private_pension_income": 40_000}
    families = [
        # A pension of £45,000 less a £5,000 loss is £40,000.
        (
            [{**STUDENT, "private_pension_income": 45_000, "trading_loss": 5_000}],
            {},
            {},
        ),
        ([{**STUDENT, **pension}], {}, {"region": "WALES"}),
        ([{**STUDENT, **pension}], {}, {"region": "SCOTLAND"}),
        ([{**STUDENT, **pension}], {}, {"region": "NORTHERN_IRELAND"}),
        ([{**STUDENT, **pension, "age": 60}], {}, {}),
    ]
    np.testing.assert_array_equal(loans(families), [977, 0, 0, 0, 977])


def test_a_reform_of_the_step():
    # £15,000 is 3,574 complete steps of £4.196: £4,582 - £3,574 = £1,008.
    reform = Reform.from_dict(
        {
            "gov.dfe.maintenance_loans.over_60.reduction_per_pound": {
                "2026-01-01.2027-12-31": 4.196
            }
        },
        country_id="uk",
    )
    families = [([{**STUDENT, "private_pension_income": 40_000}], {}, {})]
    np.testing.assert_array_equal(loans(families, reform=reform), [1_008])


def test_a_reform_of_the_maximum():
    # £6,000 - 4,807 steps in £20,000 = £1,193.
    reform = Reform.from_dict(
        {
            "gov.dfe.maintenance_loans.over_60.max_amount": {
                "2026-01-01.2027-12-31": 6_000
            }
        },
        country_id="uk",
    )
    families = [([{**STUDENT, "private_pension_income": 45_000}], {}, {})]
    np.testing.assert_array_equal(loans(families, reform=reform), [1_193])
