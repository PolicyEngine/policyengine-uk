"""The assessed Category D route rejects years before model coverage.

YAML covers financial and eligibility outputs. The YAML runner cannot express
an expected exception, so these cases exercise the explicit capability limit
through the public Simulation API. Future rates remain projections.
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


@pytest.mark.parametrize("year", [2025])
def test_assessed_category_d_rejects_unsupported_model_year(year):
    """Do not backdate the first supported 2026-27 award."""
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


def test_assessed_category_d_accepts_the_projected_2027_model_year():
    """DWP's proposed 2027-28 table gives £115.05 weekly, not enacted law."""
    # Proposed benefit and pension rates 2027 to 2028, State Pension:
    # https://www.gov.uk/government/publications/benefit-and-pension-rates-2027-to-2028/proposed-benefit-and-pension-rates-2027-to-2028#state-pension
    # 52 * £115.05 = £5,982.60. The unselected neighbour stays reported.
    simulation = Simulation(situation=pension_situation(2027, assessed=True))
    assert list(
        simulation.calculate("category_d_state_pension", 2027)
    ) == pytest.approx([5_982.60, 0], abs=0.01)
