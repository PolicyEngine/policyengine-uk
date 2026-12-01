"""The bounded assessed Category D route rejects unsupported model years.

YAML covers financial and eligibility outputs. The YAML runner cannot express
an expected exception, so these cases exercise the explicit capability limit
through the public Simulation API. They assert no historical/future entitlement.
"""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system


@pytest.fixture(scope="module", autouse=True)
def reuse_country_model():
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "policyengine_uk.simulation.CountryTaxBenefitSystem", system.clone
        )
        yield


def pension_situation(year, assessed):
    return {
        "people": {
            "person1": {
                "age": {year: 82},
                "gender": {year: "MALE"},
                "state_pension_use_assessed_category_d": {year: assessed},
                "category_d_state_pension_assessed_conditions_met": {year: True},
            },
            # The mode is per person. One selected person must be enough to
            # reject the unsupported year; an unselected neighbour cannot
            # turn an array-wide check into an all-people condition.
            "person2": {"age": {year: 82}, "gender": {year: "MALE"}},
        },
        "benunits": {
            "benunit1": {"members": ["person1"]},
            "benunit2": {"members": ["person2"]},
        },
        "households": {
            "household1": {"members": ["person1"]},
            "household2": {"members": ["person2"]},
        },
    }


@pytest.mark.parametrize("year", [2025, 2027])
def test_assessed_category_d_rejects_unsupported_model_year(year):
    """Do not backdate or extrapolate the sole verified 2026-27 award."""
    # Construction can eagerly calculate benefit dependencies. Cover both
    # public entry stages so an early, correct rejection is also asserted.
    with pytest.raises(ValueError, match="2026"):
        simulation = Simulation(situation=pension_situation(year, assessed=True))
        simulation.calculate("category_d_state_pension", year)


@pytest.mark.parametrize("year", [2025, 2027])
def test_unselected_category_d_route_does_not_restrict_reported_years(year):
    """The capability limit belongs to opt-in assessment, not old SP receipts."""
    simulation = Simulation(situation=pension_situation(year, assessed=False))
    assert list(simulation.calculate("category_d_state_pension", year)) == [0, 0]
    assert list(simulation.calculate("state_pension", year)) == [0, 0]
