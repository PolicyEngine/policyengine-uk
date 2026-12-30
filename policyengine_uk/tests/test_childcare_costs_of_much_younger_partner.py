"""Childcare costs entered on a partner 20 or more years younger.

Without roles the model presumes that such a partner is the claimant's grown
child. A family has no dependant of 20 or over, so the costs still count.
"""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2025
ROLE = "is_claimant_or_partner"


def calculate(variable, ages, roles=None, region="LONDON", costs=6_000, **unit):
    names = ["elder", "younger", "child"]
    people = {name: {"age": {YEAR: age}} for name, age in zip(names, ages)}
    for name in names[:2]:
        people[name]["employment_income"] = {YEAR: 12_000}
        people[name]["hours_worked"] = {YEAR: 30 * 52}
    people["younger"]["childcare_expenses"] = {YEAR: costs}
    for name, role in zip(names, roles or []):
        people[name][ROLE] = {YEAR: role}
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": names,
                    **{key: {YEAR: value} for key, value in unit.items()},
                }
            },
            "households": {"home": {"members": names, "region": {YEAR: region}}},
        }
    )
    return simulation.calculate(variable, YEAR)[0]


@pytest.mark.parametrize(
    "ages, roles, element",
    [
        # 85% x 6,000 = 5,100, as with the roles entered.
        ((55, 30, 3), None, 5_100),
        ((45, 25, 3), None, 5_100),
        ((45, 25, 3), (True, True, False), 5_100),
        # Entered as somebody else than the partner, or young enough to be a
        # dependant: not a parent's costs.
        ((45, 25, 3), (True, False, False), 0),
        ((45, 19, 3), None, 0),
        # No child whose care could be paid for.
        ((45, 25, 18), None, 0),
    ],
)
def test_universal_credit_childcare_element(ages, roles, element):
    result = calculate("uc_childcare_element", ages, roles, would_claim_uc=True)
    assert result == pytest.approx(element, abs=0.01)


@pytest.mark.parametrize("region", ["SCOTLAND", "WALES"])
@pytest.mark.parametrize(
    "roles, deduction", [(None, 2_000), ((True, True, False), 2_000)]
)
def test_council_tax_reduction_without_universal_credit(region, roles, deduction):
    result = calculate(
        "council_tax_reduction_working_age_childcare_deduction",
        (45, 25, 3),
        roles,
        region,
        costs=2_000,
        would_claim_uc=False,
    )
    assert result == pytest.approx(deduction, abs=0.01)
