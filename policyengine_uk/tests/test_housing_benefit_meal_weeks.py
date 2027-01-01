"""Both GB schedules use the same September rule, including in projection years."""

from datetime import date, timedelta

import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system


@pytest.mark.parametrize("year", range(2015, 2031))
@pytest.mark.parametrize("claimant_age", [40, 75])
def test_only_the_family_entering_six_months_gets_child_weeks(year, claimant_age):
    # Six months places the birthday on 6 April. It is also the default
    # stored for the other family's child, whose birthday is unknown.
    people, families, homes = {}, {}, {}
    for index in range(2):
        adult, child = f"adult{index}", f"child{index}"
        people[adult] = {"age": {year: claimant_age}}
        people[child] = {"age": {year: 16}}
        families[f"family{index}"] = {
            "members": [adult, child],
            "meals_included_in_rent": {year: "AT_LEAST_THREE_A_DAY"},
        }
        homes[f"home{index}"] = {"members": [adult, child]}
    people["child0"]["months_since_last_birthday"] = {year: 6}
    simulation = Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )

    # Count April to August Mondays independently of the transition formula.
    start = date(year, 4, 1)
    weeks = sum(
        (start + timedelta(days=day)).weekday() == 0
        for day in range((date(year, 9, 1) - start).days)
    )
    rates = system.parameters(f"{year}-04-15").gov.dwp.housing_benefit
    full = rates.ineligible_charges.meals.at_least_three_a_day
    adult, child = full.aged_16_or_over, full.under_16
    expected = [52 * adult + weeks * child + (52 - weeks) * adult, 104 * adult]
    assert simulation.calculate(
        "housing_benefit_meals_deduction", year
    ) == pytest.approx(expected, abs=0.01)
