"""Class 1 deductions at the first excluded weekly penny (reg. 10(4))."""

import random
from fractions import Fraction

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

# Weekly earnings limit in pounds, primary threshold in pence and main
# rate in basis points. Use the model's annual convention for in-year changes.
RULES = {
    2015: (110, 15500, 1200),
    2016: (110, 15500, 1200),
    2017: (116, 15700, 1200),
    2018: (120, 16200, 1200),
    2019: (123, 16600, 1200),
    2020: (128, 18300, 1200),
    2021: (128, 18400, 1200),
    2022: (132, 19000, 1325),
    2023: (139, 24173, 1200),
    2024: (151, 24173, 800),
    2025: (196, 24173, 800),
    2026: (204, 24173, 800),
}


def situation(people):
    return {
        "people": people,
        "benunits": {f"b{k}": {"members": [k]} for k in people},
        "households": {
            f"h{k}": {"members": [k], "region": {y: "LONDON" for y in RULES}}
            for k in people
        },
    }


@pytest.mark.parametrize("entered", [True, False])
def test_class_1_at_first_excluded_penny(entered):
    rng = random.Random(3127)
    people = {
        f"p{i}": {"ni_class_1_employee": {}} if entered else {} for i in range(250)
    }
    expected = {}
    for year, (limit, threshold, rate) in RULES.items():
        expected[year] = []
        for i, person in enumerate(people.values()):
            # Work in pence. Occupational contributions leave no taxable pay.
            pay = rng.randrange(threshold * 52, limit * 100 * 104)
            ni = Fraction((pay - threshold * 52) * rate, 10000)
            if entered:
                ni = round(ni)
            pension = round(2 * (pay - ni - (limit * 100 + 1) * 52)) + i % 3 - 1
            weekly = (pay - ni - Fraction(pension, 2)) / 52
            expected[year].append(max(0, int(weekly) - limit * 100))
            for name, value in {
                "age": 45,
                "care_hours": 40,
                "employment_income": pay / 100,
                "employee_pension_contributions": pension / 100,
            }.items():
                person.setdefault(name, {})[year] = value
            if entered:
                person["ni_class_1_employee"][year] = ni / 100

    sim = Simulation(situation=situation(people))
    for year, pennies in expected.items():
        actual = sim.calculate("carers_allowance_weekly_earnings_above_limit", year)
        assert set(pennies) == {0, 1}
        np.testing.assert_array_equal(np.rint(actual * 100), pennies, err_msg=str(year))


@pytest.mark.parametrize("reformed", [False, True])
@pytest.mark.parametrize(
    "pay, pension, contribution",
    [(19001.34, 15756.62, 514.51), (19001.65, 15757.18, 514.54)],
)
def test_contribution_at_first_excluded_penny(reformed, pay, pension, contribution):
    class FixedContribution(Reform):
        def apply(self):
            from policyengine_uk.model_api import MONTH, Person, Variable

            class ni_class_1_employee(Variable):
                label = "Fixed Class 1 contribution"
                entity = Person
                value_type = float
                definition_period = MONTH

                def formula(person, period, parameters):
                    return person("age", period.this_year) * 0 + contribution / 12

            self.replace_variable(ni_class_1_employee)

    person = {
        "age": {2026: 45},
        "care_hours": {2026: 40},
        "employment_income": {2026: pay},
        "employee_pension_contributions": {2026: pension},
    }
    if not reformed:
        person["ni_class_1_employee"] = {2026: contribution}
    sim = Simulation(
        situation=situation({"p": person}),
        reform=FixedContribution if reformed else None,
    )
    # Both leave £10608.52. (19001.34 - 514.51 - 7878.31) / 52 = 204.01.
    assert sim.calculate("carers_allowance", 2026)[0] == 0
    assert sim.calculate("carers_allowance_weekly_earnings_above_limit", 2026)[
        0
    ] == pytest.approx(0.01)


def carer(**inputs):
    person = {"age": 35, "care_hours": 40, **inputs}
    return {name: {2026: value} for name, value in person.items()}


MATERNITY = {
    "statutory_maternity_pay_average_weekly_earnings": 200,
    "statutory_maternity_pay_continuous_employment": True,
    "statutory_maternity_pay_qualifying_year": 2026,
    "statutory_maternity_pay_earnings_related_weeks": 6,
    "statutory_maternity_pay_later_weeks": 0,
}
PATERNITY = {
    "statutory_paternity_pay_average_weekly_earnings": 200,
    "statutory_paternity_pay_continuous_employment": True,
    "statutory_paternity_pay_qualifying_year": 2026,
    "statutory_paternity_pay_paid_weeks": 2,
}


@pytest.mark.parametrize(
    "facts, entered, received",
    [
        # 90% of 200 for six weeks and for two.
        (MATERNITY, "statutory_maternity_pay", 1_080),
        (PATERNITY, "statutory_paternity_pay", 360),
    ],
    ids=["maternity", "paternity"],
)
def test_calculated_parental_pay_bears_the_same_contribution_as_entered(
    facts, entered, received
):
    pay = {"employment_income": 13_000, "employee_pension_contributions": 4_680}
    sim = Simulation(
        situation=situation(
            {
                "facts": carer(**pay, **facts),
                "amount": carer(**pay, **{entered: received}),
            }
        )
    )
    assert sim.calculate(f"{entered}_received", 2026) == pytest.approx([received] * 2)
    # With maternity pay, (13,000 + 1,080 - 12,569.96) x 8% = 120.80 comes off
    # with half the pension: (13,000 - 120.80 - 2,340) / 52 = 202.67.
    assert sim.calculate("carers_allowance_weekly_earnings_above_limit", 2026) == (
        pytest.approx([0, 0])
    )
    # 52 weeks at 86.45.
    assert sim.calculate("carers_allowance", 2026) == pytest.approx(
        [4_495.40] * 2, abs=0.01
    )


def test_an_upper_limit_below_the_threshold_leaves_no_negative_contribution():
    scale = "gov.hmrc.national_insurance.class_1.employee_scale[2].threshold"
    sim = Simulation(
        situation=situation(
            {
                # Below the primary threshold nothing is due: 10,500 / 52 = 201.92.
                "below": carer(employment_income=10_500),
                # Only 2% of all pay is due: (14,400 - 288 - 3,600) / 52 = 202.15.
                "above": carer(
                    employment_income=14_400, employee_pension_contributions=7_200
                ),
                # 30,000 - 3,486 of tax - 600 = 25,914, so 498.34 a week.
                "over": carer(employment_income=30_000),
            }
        ),
        reform={scale: {"2026": 0}},
    )
    assert sim.calculate(
        "carers_allowance_weekly_earnings_above_limit", 2026
    ) == pytest.approx([0, 0, 294.34], abs=0.001)
    assert sim.calculate("carers_allowance", 2026) == pytest.approx(
        [4_495.40, 4_495.40, 0], abs=0.01
    )
