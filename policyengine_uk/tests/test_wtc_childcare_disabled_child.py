"""Childcare for a disabled child of 16 in Working Tax Credit.

SI 2002/2005 reg. 14(3) and (4): a person is a child until the week of the 1
September after their 15th birthday, or their 16th if a disability living
allowance or another listed benefit is payable for them.
"""

import pytest

from policyengine_uk import Simulation

REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
ELEMENT = "WTC_childcare_element"


def simulate(homes, year=2024, reform=None):
    """homes: lists of families, each a list of children, with one parent
    who works 16 hours."""
    people, units, households = {}, {}, {}
    for h, families in enumerate(homes):
        everyone = []
        for f, children in enumerate(families):
            parent = f"parent{h}_{f}"
            people[parent] = {
                "age": {year: 40},
                "hours_worked": {year: 16 * 52},
                "employment_income": {year: 7_000},
                "is_claimant_or_partner": {year: True},
                "working_tax_credit_reported": {year: 1},
            }
            members = [parent]
            for c, child in enumerate(children):
                name = f"child{h}_{f}_{c}"
                facts = {
                    "current_education": "UPPER_SECONDARY",
                    "is_claimant_or_partner": False,
                    **child,
                }
                people[name] = {key: {year: value} for key, value in facts.items()}
                members.append(name)
            units[f"family{h}_{f}"] = {
                "members": members,
                "would_claim_uc": {year: False},
            }
            everyone += members
        households[f"home{h}"] = {
            "members": everyone,
            "region": {year: REGIONS[h % len(REGIONS)]},
        }
    return Simulation(
        situation={"people": people, "benunits": units, "households": households},
        reform=reform,
    )


def child(age=16, cost=4_000, **facts):
    return {"age": age, "childcare_expenses": cost, **facts}


def test_household_in_the_issue():
    # £4,000 is £77 a week, rounded up, so 70% of £4,004. The award is
    # £2,438.20 + £2,500.25 + £2,802.80: £7,000 of pay is under the threshold of
    # £7,955.
    simulation = simulate([[[child(dla_sc_category="LOWER")]]])
    assert simulation.calculate(ELEMENT, 2024)[0] == pytest.approx(2_802.80)
    award = simulation.calculate("working_tax_credit", 2024)[0]
    assert award == pytest.approx(7_741.25)


@pytest.mark.parametrize("year", range(2015, 2025))
def test_every_year_and_nation(year):
    homes = [[[child(dla_m_category="LOWER")]]] * 4 + [[[child()]]] * 4
    element = simulate(homes, year).calculate(ELEMENT, year)
    assert element.tolist() == pytest.approx([2_802.80] * 4 + [0] * 4)


@pytest.mark.parametrize(
    "facts, counted",
    [
        ({"dla": 100}, True),
        ({"pip": 100}, True),
        ({"armed_forces_independence_payment": 100}, True),
        ({"child_disability_payment": 100}, True),
        ({"is_blind": True}, True),
        ({"is_disabled_for_benefits": True}, True),
        # Reg. 14(4)(d) names personal independence payment alone.
        ({"adult_disability_payment": 100}, False),
        ({"dla": 0}, False),
        ({"dla": -100}, False),
        # A negative input for one benefit doesn't cancel another.
        ({"dla": 100, "pip": -500}, True),
        ({}, False),
    ],
)
def test_each_benefit_by_itself(facts, counted):
    facts = {
        "dla": 0,
        "pip": 0,
        "child_disability_payment": 0,
        "adult_disability_payment": 0,
        **facts,
    }
    element = simulate([[[child(**facts)]]]).calculate(ELEMENT, 2024)
    assert element[0] == pytest.approx(2_802.80 * counted)


def test_child_disability_payment_joined_in_april_2020():
    benefits = {"child_disability_payment": 100}
    for year, counted in [(2019, 0), (2020, 2_802.80)]:
        element = simulate([[[child(**benefits)]]], year).calculate(ELEMENT, year)
        assert element[0] == pytest.approx(counted)


def test_ages_at_the_limits():
    award = {"dla": 100}
    ages = [15, 16, 17]
    homes = [[[child(age, **award)]] for age in ages] + [[[child(age)]] for age in ages]
    element = simulate(homes).calculate(ELEMENT, 2024)
    assert element.tolist() == pytest.approx([2_802.80, 2_802.80, 0, 2_802.80, 0, 0])


def test_the_award_counts_for_that_child_and_that_family_only():
    home = [
        # Two children with charges, so up to £300 / 7 = £42.86 a day: 70%
        # of £15,643.90.
        [child(16, 10_000, dla=100), child(10, 10_000)],
        # The brother's award does not make this child of 16 disabled.
        [child(16, 10_000), child(10, 0, dla=100)],
        [child(16, 10_000)],
    ]
    element = simulate([home]).calculate(ELEMENT, 2024)
    assert element.tolist() == pytest.approx([10_950.73, 0, 0])


def test_a_reform_to_the_age_limit():
    path = "gov.dwp.tax_credits.working_tax_credit.childcare_child_age_limit.disabled"
    homes = [[[child(16, dla=100)]], [[child(15)]]]
    element = simulate(homes, reform={path: {"2024": 16}}).calculate(ELEMENT, 2024)
    assert element.tolist() == pytest.approx([0, 2_802.80])
