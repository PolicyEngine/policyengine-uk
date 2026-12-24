"""Saved policies naming the Universal Credit roll-out rate get directions.

``gov.dwp.universal_credit.rollout_rate`` held quarterly shares that were
interpolated by hand, and no benefit formula used them (#306). A reform that still names
it fails with directions instead of running without any effect.
"""

import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils.parameters import RemovedParameterNode
from policyengine_uk.utils.scenario import Scenario

REMOVED = "gov.dwp.universal_credit.rollout_rate"
REPLACEMENTS = (
    "gov.dwp.tax_credits.active",
    "gov.dwp.income_support.active",
    "gov.dwp.JSA.income.active",
    "legacy_benefits_closed",
)
SITUATION = {"people": {"person": {"age": {2025: 40}}}}


def assert_directions(message):
    assert f"{REMOVED} has been removed" in message
    assert "No benefit formula used it" in message
    for replacement in REPLACEMENTS:
        assert replacement in message


@pytest.fixture(scope="module", autouse=True)
def reuse_country_model():
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "policyengine_uk.simulation.CountryTaxBenefitSystem", system.clone
        )
        yield


@pytest.fixture(scope="module")
def baseline():
    return Simulation(situation=SITUATION)


@pytest.mark.parametrize("values", [{"2025": 0.5}, {}], ids=["a value", "empty"])
@pytest.mark.parametrize(
    "entry_point", ["core_reform", "scenario_reform", "core_reform_in_scenario"]
)
def test_removed_rollout_rate_gives_directions(baseline, entry_point, values):
    simulation = baseline.clone()
    saved = {REMOVED: values}
    with pytest.raises(ValueError) as error:
        if entry_point == "core_reform":
            Reform.from_dict(saved)(simulation.tax_benefit_system)
        elif entry_point == "scenario_reform":
            Scenario.from_reform(saved).apply(simulation)
        else:
            Scenario.from_reform(Reform.from_dict(saved)).apply(simulation)
    assert_directions(str(error.value))


def test_directions_survive_a_second_removed_parameter(baseline):
    # Both are named, so correcting one doesn't hide the other.
    other = "gov.simulation.labour_supply_responses.obr_elasticities"
    saved = Reform.from_dict({REMOVED: {}, other: {"2025": 1}})
    with pytest.raises(ValueError) as error:
        Scenario.from_reform(saved).apply(baseline.clone())
    assert_directions(str(error.value))
    assert f"{other} has been removed" in str(error.value)


def test_every_path_and_variable_the_directions_name_exists(baseline):
    tax_benefit_system = baseline.tax_benefit_system
    universal_credit = tax_benefit_system.parameters.gov.dwp.universal_credit
    alias = universal_credit.children["rollout_rate"]
    assert isinstance(alias, RemovedParameterNode)
    assert_directions(alias.description)
    *paths, variable = REPLACEMENTS
    for path in paths:
        assert tax_benefit_system.parameters.get_child(path)("2025") in (True, False)
    assert variable in tax_benefit_system.variables
