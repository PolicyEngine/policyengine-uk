"""Pension Credit's additional amount for a blind child.

State Pension Credit Regulations 2002 (SI 2002/1792) Sch. IIA para. 9(3)(b): a
child or qualifying young person certified blind gets the higher disability
amount, with or without a disability benefit. The amounts are the weekly rates
in the Schedule, as in force on 15 April of each year, times 52.
"""

import pytest

from policyengine_uk import Simulation

# Year: (child, disabled child, severely disabled child, eldest born before
# 6 April 2017), from Sch. IIA paras. 9 and 10.
RATES = {
    2019: (53.34, 29.02, 90.23, 63.84),
    2020: (54.32, 29.52, 92.12, 64.82),
    2021: (54.60, 29.66, 92.54, 65.10),
    2022: (56.35, 30.58, 95.48, 66.85),
    2023: (61.88, 33.67, 104.86, 72.31),
    2024: (66.29, 35.93, 112.21, 76.79),
    2025: (67.42, 36.54, 114.12, 78.10),
    2026: (69.98, 37.93, 118.46, 81.07),
}

NATIONS = ("ENGLAND", "WALES", "SCOTLAND")


def simulate(year, families, nations=("ENGLAND",), together=False, **options):
    """One home for each family in each nation, or one home for all of them."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for nation in nations:
        everyone = []
        for f, family in enumerate(families):
            names = [f"{nation}_{f}_{i}" for i in range(len(family))]
            for name, person in zip(names, family):
                situation["people"][name] = {
                    variable: {year: value} for variable, value in person.items()
                }
            situation["benunits"][f"{nation}_{f}"] = {"members": names}
            everyone += names
            if not together:
                situation["households"][f"{nation}_{f}"] = {
                    "members": names,
                    "country": {year: nation},
                }
        if together:
            situation["households"][nation] = {
                "members": everyone,
                "country": {year: nation},
            }
    return Simulation(situation=situation, **options)


def pensioner(**inputs):
    return {"age": 70, "state_pension_reported": 5_200, **inputs}


def addition(simulation, year):
    return simulation.calculate("child_minimum_guarantee_addition", year).tolist()


@pytest.mark.parametrize("year", list(RATES))
def test_blind_child_gets_the_higher_amount(year):
    child, _, severe, eldest = RATES[year]
    families = [
        [pensioner(), {"age": 1, "is_blind": True}],
        [pensioner(), {"age": 1}],
        [pensioner(), {"age": 14, "is_blind": True}],
        # A couple, whose second child is the blind one.
        [pensioner(), pensioner(), {"age": 14}, {"age": 1, "is_blind": True}],
    ]
    weekly = [child + severe, child, eldest + severe, eldest + child + severe]
    assert addition(simulate(year, families, NATIONS), year) == pytest.approx(
        [52 * amount for amount in weekly] * 3, abs=0.02
    )


def test_blindness_and_a_disability_benefit_give_one_amount():
    child, disabled, severe, _ = RATES[2025]
    families = [
        [pensioner(), {"age": 1, "is_blind": blind, "dla_sc_category": rate}]
        for blind in (False, True)
        for rate in ("LOWER", "HIGHER")
    ]
    assert addition(simulate(2025, families), 2025) == pytest.approx(
        [
            52 * (child + disabled),
            52 * (child + severe),
            52 * (child + severe),
            52 * (child + severe),
        ],
        abs=0.02,
    )


def test_guarantee_credit_by_hand():
    simulation = simulate(2025, [[pensioner(), {"age": 1, "is_blind": True}]])
    # £227.10 + £67.42 + £114.12 a week, less the State Pension of £100.
    assert simulation.calculate("guarantee_credit", 2025)[0] == pytest.approx(
        (227.10 + 67.42 + 114.12 - 100) * 52, abs=0.02
    )


def test_who_does_not_get_it():
    families = [
        # A blind pensioner is not a child.
        [pensioner(is_blind=True), {"age": 1}],
        # A blind adult of 20 is neither a child nor a young person.
        [pensioner(), {"age": 20, "is_blind": True, "is_claimant_or_partner": False}],
        # The local authority looks after the child.
        [pensioner(), {"age": 1, "is_blind": True, "is_looked_after_child": True}],
    ]
    assert addition(simulate(2025, families), 2025) == pytest.approx(
        [67.42 * 52, 0, 0], abs=0.02
    )


def test_blind_child_of_another_family_in_the_home():
    families = [
        [pensioner(self_employment_income=-1_000), {"age": 1}],
        [{"age": 30}, {"age": 2, "is_blind": True}],
    ]
    simulation = simulate(2025, families, together=True)
    assert addition(simulation, 2025)[0] == pytest.approx(67.42 * 52, abs=0.02)
    assert simulation.calculate("pension_credit", 2025)[1] == 0


def test_northern_ireland_is_unchanged():
    # SI 2002/1792 covers Great Britain; SR 2003/28 has not been read.
    child, _, severe, _ = RATES[2025]
    families = [
        [pensioner(), {"age": 1, "is_blind": True}],
        [pensioner(), {"age": 1, "is_blind": True, "dla_sc_category": "HIGHER"}],
    ]
    simulation = simulate(2025, families, ("NORTHERN_IRELAND",))
    assert addition(simulation, 2025) == pytest.approx(
        [52 * child, 52 * (child + severe)], abs=0.02
    )


def test_no_amount_for_a_child_before_february_2019():
    families = [[pensioner(), {"age": 1, "is_blind": True}]]
    for year in (2015, 2018):
        assert addition(simulate(year, families), year) == [0]


def test_a_reform_of_the_amount_applies():
    reform = {
        "gov.dwp.pension_credit.guarantee_credit.child.disability.severe.addition": {
            "2025": 0
        }
    }
    simulation = simulate(
        2025, [[pensioner(), {"age": 1, "is_blind": True}]], reform=reform
    )
    assert addition(simulation, 2025) == pytest.approx([67.42 * 52], abs=0.02)
