"""Saved policies naming the Universal Credit roll-out rate get directions.

``gov.dwp.universal_credit.rollout_rate`` held quarterly shares that were
interpolated by hand, and nothing read them (#306). A reform that still names
it fails with directions instead of running without any effect.
"""

import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils.parameters import RemovedParameterNode
from policyengine_uk.utils.scenario import Scenario

REMOVED = "gov.dwp.universal_credit.rollout_rate"
SITUATION = {"people": {"person": {"age": {2025: 40}}}}
SAVED = {REMOVED: {"2025": 0.5}}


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


@pytest.mark.parametrize("entry_point", ["core_reform", "scenario_reform"])
def test_removed_rollout_rate_gives_directions(baseline, entry_point):
    simulation = baseline.clone()
    with pytest.raises(ValueError) as error:
        if entry_point == "core_reform":
            Reform.from_dict(SAVED)(simulation.tax_benefit_system)
        else:
            Scenario.from_reform(SAVED).apply(simulation)
    message = str(error.value)
    assert f"{REMOVED} has been removed" in message
    assert "Nothing read it" in message


def test_every_path_and_variable_the_directions_name_exists(baseline):
    tax_benefit_system = baseline.tax_benefit_system
    universal_credit = tax_benefit_system.parameters.gov.dwp.universal_credit
    alias = universal_credit.children["rollout_rate"]
    assert isinstance(alias, RemovedParameterNode)
    for path in (
        "gov.dwp.tax_credits.active",
        "gov.dwp.income_support.active",
        "gov.dwp.JSA.income.active",
    ):
        assert path in alias.description
        assert tax_benefit_system.parameters.get_child(path)("2025") in (True, False)
    assert "legacy_benefits_closed" in alias.description
    assert "legacy_benefits_closed" in tax_benefit_system.variables
