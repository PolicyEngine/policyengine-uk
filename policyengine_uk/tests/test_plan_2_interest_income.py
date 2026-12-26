"""The income behind Plan 2 interest: SI 2009/470 reg. 21A(11) and (13).

Interest income is the income that repayments are worked out on. Through payroll
that is pay alone; through a tax return it is total income, after Payroll Giving.
"""

import pytest

from policyengine_uk import Simulation

SAVER = dict(employment_income=35_000, savings_interest_income=3_000)
GIVER = dict(employment_income=40_000, payroll_giving=2_000, files_tax_return=True)


def rate(year, answer=None, **inputs):
    person = dict(age=30, student_loan_plan="PLAN_2", **inputs)
    if answer is not None:
        person["in_plan_2_course_period"] = answer
    simulation = Simulation(
        situation={
            "people": {"p": {name: {year: value} for name, value in person.items()}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
        }
    )
    return float(simulation.calculate("plan_2_interest_rate", year)[0])


@pytest.mark.parametrize(
    "year, inputs, rpi, income, lower, upper",
    [
        # RPI: 3.1% for five months and 3.3% for seven.
        (2018, SAVER, (5 * 3.1 + 7 * 3.3) / 12, 35_000, 25_000, 45_000),
        (2018, GIVER, (5 * 3.1 + 7 * 3.3) / 12, 38_000, 25_000, 45_000),
        # 4.3% for five months and 3.2% for seven.
        (2025, SAVER, (5 * 4.3 + 7 * 3.2) / 12, 35_000, 28_470, 51_245),
        (2025, GIVER, (5 * 4.3 + 7 * 3.2) / 12, 38_000, 28_470, 51_245),
    ],
)
def test_the_income_that_counts_after_the_course(
    year, inputs, rpi, income, lower, upper
):
    law = rpi + 3 * (income - lower) / (upper - lower)
    assert rate(year, answer=False, **inputs) * 100 == pytest.approx(law, abs=1e-4)


@pytest.mark.parametrize(
    "year, inputs, before",
    [
        (2018, SAVER, 4.832912),
        (2018, GIVER, 5.081565),
        (2025, SAVER, 5.042167),
        (2025, GIVER, 5.332583),
    ],
)
def test_without_an_answer_the_earlier_estimate_stays(year, inputs, before):
    assert rate(year, **inputs) * 100 == pytest.approx(before, abs=1e-4)
