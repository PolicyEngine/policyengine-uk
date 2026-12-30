"""The first 2023-24 Cost of Living Payment goes by an award in February 2023.

Section 1 of the Social Security (Additional Payments) Act 2023 pays £301,
£300 and £299 for three qualifying days. The first is 25 February 2023 (SI
2023/361), before the tax year starts, and an award counts if it falls in the
month ending with the day (sections 2 and 3). The benefit unit input
cost_of_living_payment_february_2023_award says whether there was one:

    Award in 2023-24    Not entered    HAD_NO_AWARD    HAD_AWARD
    yes                 £900           £599            £900
    no                  £0             £0              £301

Without an entry nothing is worked out for February 2023: the award for
2023-24 decides all three payments, whatever is entered for another year.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

ANSWER = "cost_of_living_payment_february_2023_award"
PAYMENT = "cost_of_living_means_tested_payment"
AMOUNT = "gov.treasury.cost_of_living_support.means_tested_households.amount"
FIRST = 301
LATER = 300 + 299
# Section 1(3) and section 1(2) of the Act.
AWARDS = [
    "universal_credit",
    "pension_credit",
    "jsa_income",
    "esa_income",
    "income_support",
    "child_tax_credit",
    "working_tax_credit",
]
# (award in 2023-24, answer, payment)
CASES = [
    (True, None, FIRST + LATER),
    (True, "HAD_NO_AWARD", LATER),
    (True, "HAD_AWARD", FIRST + LATER),
    (False, None, 0),
    (False, "HAD_NO_AWARD", 0),
    (False, "HAD_AWARD", FIRST),
]


def unit(award=None, answer=None, award_years=(2023,), answer_year=2023):
    """A benefit unit's inputs: £1,000 of ``award`` in ``award_years`` and no
    other award in 2022 to 2024, and ``answer`` entered for ``answer_year``, or
    left out altogether if it is None."""
    inputs = {
        name: {
            year: 1_000 if name == award and year in award_years else 0
            for year in (2022, 2023, 2024)
        }
        for name in AWARDS
    }
    if answer is not None:
        inputs[ANSWER] = {answer_year: answer}
    return inputs


def simulate(*homes, **options):
    """Homes given as lists of units, with one adult in each unit."""
    people, benunits, households = {}, {}, {}
    for h, units in enumerate(homes):
        members = []
        for u, inputs in enumerate(units):
            name = f"h{h}_u{u}"
            people[name] = {"age": {2023: 40}}
            benunits[name] = {"members": [name], **inputs}
            members.append(name)
        households[f"h{h}"] = {"members": members}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        **options,
    )


def payment(simulation, year=2023):
    return np.asarray(simulation.calculate(PAYMENT, year), dtype=float).tolist()


@pytest.mark.parametrize("award", AWARDS)
def test_each_payment_goes_by_its_own_award(award):
    homes = [[unit(award if has else None, answer)] for has, answer, _ in CASES]
    assert payment(simulate(*homes)) == [expected for _, _, expected in CASES]


@pytest.mark.parametrize("has_award, answer, expected", CASES)
def test_a_unit_on_its_own(has_award, answer, expected):
    award = "universal_credit" if has_award else None
    assert payment(simulate([unit(award, answer)])) == [expected]


@pytest.mark.parametrize("has_award, answer, expected", CASES)
@pytest.mark.parametrize(
    "other_award, other_expected",
    [("child_tax_credit", FIRST + LATER), (None, 0)],
)
def test_one_unit_s_answer_leaves_the_other_unit_alone(
    has_award, answer, expected, other_award, other_expected
):
    answered = unit("universal_credit" if has_award else None, answer)
    other = unit(other_award)
    assert payment(simulate([answered, other])) == [expected, other_expected]
    assert payment(simulate([other, answered])) == [other_expected, expected]


@pytest.mark.parametrize("answer", ["HAD_AWARD", "HAD_NO_AWARD"])
@pytest.mark.parametrize("answer_year", [2022, 2024])
def test_an_answer_for_another_year_changes_nothing(answer, answer_year):
    years = (2022, 2023, 2024)
    simulation = simulate(
        [unit("universal_credit", answer, years, answer_year)],
        [unit(None, answer, years, answer_year)],
    )
    assert payment(simulation, 2022) == [326 + 324, 0]
    assert payment(simulation, 2023) == [FIRST + LATER, 0]
    assert payment(simulation, 2024) == [0, 0]


@pytest.mark.parametrize("answer", ["HAD_AWARD", "HAD_NO_AWARD"])
def test_an_answer_counts_for_2023_24_only(answer):
    years = (2022, 2023, 2024)
    simulation = simulate(
        [unit("universal_credit", answer, years)], [unit(None, answer, years)]
    )
    assert payment(simulation, 2022) == [326 + 324, 0]
    assert payment(simulation, 2024) == [0, 0]


def test_awards_entered_for_the_year_before_do_not_answer():
    simulation = simulate(
        [unit("universal_credit", award_years=(2022,))],
        [unit("universal_credit", award_years=(2023,))],
    )
    assert payment(simulation) == [0, FIRST + LATER]


@pytest.mark.parametrize("amount", [0, 200, 301, 600, 1_000])
def test_a_reform_never_pays_more_than_the_whole_amount(amount):
    homes = [
        [unit("universal_credit" if has else None, answer)] for has, answer, _ in CASES
    ]
    first = min(FIRST, amount)
    expected = [amount, amount - first, amount, 0, 0, first]
    simulation = simulate(*homes, reform={AMOUNT: {"2023": amount}})
    assert payment(simulation) == expected


def both(value):
    return {2022: value, 2023: value}


def lone_parent(pay_2022, pay_2023):
    """A lone parent of 35 with a child of 8, on Child Tax Credit."""
    return {
        "people": {
            "parent": {
                "age": both(35),
                "employment_income": {2022: pay_2022, 2023: pay_2023},
                "child_tax_credit_reported": both(1),
            },
            "child": {"age": both(8)},
        },
        "benunits": {
            "unit": {"members": ["parent", "child"], "would_claim_uc": both(False)}
        },
        "households": {"home": {"members": ["parent", "child"]}},
    }


def single(person, benunit, household=None):
    return {
        "people": {"adult": person},
        "benunits": {"unit": {"members": ["adult"], **benunit}},
        "households": {"home": {"members": ["adult"], **(household or {})}},
    }


# Households that working out the 2022-23 award from their entries got wrong
# (#3746 and the reading of #3747). Each has entries for 2022 or a date of
# birth, and no answer.
UNANSWERED = {
    "capital in 2022, high pay in 2023": (
        single(
            {"age": {2023: 35}, "employment_income": {2023: 50_000}},
            {"uc_reported_capital": {2023: 0}},
            {"savings": {2022: 20_000, 2023: 0}},
        ),
        0,
    ),
    "capital in 2022, high pension in 2023": (
        single(
            {"age": {2023: 75}, "private_pension_income": {2023: 50_000}},
            {"pension_credit_reported_capital": {2023: 0}},
            {"savings": {2022: 500_000}},
        ),
        0,
    ),
    "the same pay in both years": (lone_parent(25_435, 25_435), FIRST + LATER),
    "a pay rise": (lone_parent(24_000, 25_600), FIRST + LATER),
    "66 in the winter of 2022-23": (
        single(
            {
                "age": {2023: 66},
                "date_of_birth": {2023: 19561201},
                "private_pension_income": {2023: 5_000},
            },
            {"would_claim_pc": {2023: True}},
        ),
        FIRST + LATER,
    ),
}


@pytest.mark.parametrize("name", UNANSWERED)
def test_a_household_with_no_answer_keeps_its_result(name):
    situation, expected = UNANSWERED[name]
    simulation = Simulation(situation=situation)
    assert simulation.calculate(ANSWER, 2023).tolist() == ["NOT_ENTERED"]
    assert payment(simulation) == [expected]
