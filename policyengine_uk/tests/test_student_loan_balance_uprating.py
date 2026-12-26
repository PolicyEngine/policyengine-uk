"""Student loan balances grow with GDP per head after their own year (#2946).

``student_loan_balance`` caps the modelled repayment and is taken off net
wealth beside ``mortgage_debt`` and ``consumer_debt``. All three grow by
``obr.per_capita.gdp``: 4.00% into 2026, then 3.10%, 3.44%, 3.60% and 3.43%
into 2030.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.system import system


def household(person, **household_inputs):
    return Simulation(
        situation={
            "people": {"adult": {"age": {2025: 30, 2026: 31}, **person}},
            "benunits": {"benunit": {"members": ["adult"]}},
            "households": {"household": {"members": ["adult"], **household_inputs}},
        }
    )


def test_a_balance_grows_like_the_other_household_debts():
    """1.0400 x 1.0310 x 1.0344 x 1.0360 x 1.0343 = 1.188466 to 2030."""
    simulation = household(
        {"student_loan_balance": {2025: 45_000}},
        mortgage_debt={2025: 45_000},
        consumer_debt={2025: 45_000},
    )
    for name in ("student_loan_balance", "mortgage_debt", "consumer_debt"):
        assert simulation.calculate(name, 2025)[0] == 45_000, name
        # 45,000 x 1.0400.
        assert simulation.calculate(name, 2026)[0] == pytest.approx(46_800, abs=1), name
        # 45,000 x 1.188466.
        assert simulation.calculate(name, 2030)[0] == pytest.approx(53_481, abs=1), name


@pytest.mark.parametrize(
    "balance, repayment_2025, repayment_2026",
    [
        # The cap binds in both years: 900 x 1.0400 = 936.
        (900, 900, 936),
        # It binds in 2025-26 only: 940 x 1.0400 = 977.60 is over 955.35.
        (940, 940, 948),
        # A balance of zero does not cap repayments, in either year.
        (0, 1_032, 948),
        # Nor does leaving the balance out.
        (None, 1_032, 948),
    ],
)
def test_the_repayment_cap_grows_with_the_balance(
    balance, repayment_2025, repayment_2026
):
    """Plan 2 on 40,000 a year, before the cap: 9% x (40,000 - 28,470) =
    1,037.70 in 2025-26 and 9% x (40,000 - 29,385) = 955.35 in 2026-27. Payroll
    takes a twelfth each month, in whole pounds: 12 x 86 = 1,032 and 12 x 79 =
    948."""
    balances = {} if balance is None else {"student_loan_balance": {2025: balance}}
    simulation = household(
        {
            "employment_income": {2025: 40_000, 2026: 40_000},
            "student_loan_plan": {2025: "PLAN_2", 2026: "PLAN_2"},
            **balances,
        }
    )
    for year, expected in ((2025, repayment_2025), (2026, repayment_2026)):
        assert simulation.calculate("student_loan_repayment", year)[0] == pytest.approx(
            expected, abs=0.05
        ), year


def test_a_borrower_who_has_cleared_the_loan_needs_no_plan():
    """A later balance of zero is no cap, so only the plan ends repayments."""
    person = {
        "employment_income": {2025: 40_000, 2026: 40_000},
        "student_loan_balance": {2025: 900, 2026: 0},
    }
    for plan, repayment in (("PLAN_2", 948), ("NONE", 0)):
        simulation = household(
            {**person, "student_loan_plan": {2025: "PLAN_2", 2026: plan}}
        )
        assert simulation.calculate("student_loan_repayment", 2025)[0] == 900
        assert simulation.calculate("student_loan_repayment", 2026)[0] == pytest.approx(
            repayment, abs=0.05
        ), plan


def test_a_balance_given_for_the_later_year_is_kept():
    simulation = household({"student_loan_balance": {2025: 45_000, 2026: 44_000}})
    assert simulation.calculate("student_loan_balance", 2026)[0] == 44_000


def test_dataset_projection_grows_stored_balances():
    """Each stored balance grows by 1.0400 and then 1.0310; none stays none."""
    balances = [0.0, 1_000.0, 45_000.0]
    ids = np.arange(1, len(balances) + 1)
    data = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": 30,
                "student_loan_balance": balances,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "region": "LONDON",
                "tenure_type": "RENT_PRIVATELY",
                "council_tax": 1_500.0,
                "rent": 12_000.0,
                "household_weight": 1_000.0,
            }
        ),
        fiscal_year=2025,
    )
    projected = extend_single_year_dataset(data, system.parameters, end_year=2027)
    for year, expected in (
        (2025, [0, 1_000, 45_000]),
        (2026, [0, 1_040, 46_800]),
        (2027, [0, 1_072.24, 48_250.80]),
    ):
        assert projected[year].person["student_loan_balance"].tolist() == pytest.approx(
            expected, abs=0.01
        ), year
