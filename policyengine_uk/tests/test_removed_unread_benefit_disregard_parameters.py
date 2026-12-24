"""Saved policies naming unread benefit disregards get directions (#3270).

Nothing read these eight parameters, and the law does not give their figures.
A reform that still names one fails with directions instead of running without
any effect.
"""

import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils.parameters import RemovedParameterNode
from policyengine_uk.utils.scenario import Scenario

LONE_PARENT = "gov.dwp.housing_benefit.means_test.income_disregard.lone_parent"
JSA_PENSION = "gov.dwp.JSA.contrib.pension_disregard"
ESA_WORK = (
    "gov.dwp.ESA.exempt_work.lower_earnings_limit",
    "gov.dwp.ESA.exempt_work.higher_earnings_limit_minimum_wage_hours",
    "gov.dwp.ESA.income.income_disregard_couple",
)
DIRECTIONS = {
    "gov.dwp.ESA.income.earn_disregard": ESA_WORK,
    "gov.dwp.ESA.income.income_disregard_lone_parent": ESA_WORK,
    "gov.dwp.ESA.income.income_disregard_single": ESA_WORK,
    "gov.dwp.ESA.income.pension_disregard": (JSA_PENSION,),
    "gov.dwp.LHA.means_test.income_disregard_lone": (LONE_PARENT,),
    "gov.dwp.LHA.means_test.income_disregard_lone_parent": (LONE_PARENT,),
    "gov.dwp.LHA.means_test.pension_disregard": (JSA_PENSION,),
    "gov.dwp.income_support.means_test.pension_disregard": (JSA_PENSION,),
}
SITUATION = {
    "people": {"parent": {"age": {2025: 40}}, "child": {"age": {2025: 5}}},
    "benunits": {
        "benunit": {
            "members": ["parent", "child"],
            "housing_benefit_net_earnings": {2025: 10_400},
        }
    },
    "households": {"household": {"members": ["parent", "child"]}},
}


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
@pytest.mark.parametrize("path", DIRECTIONS)
def test_removed_disregards_give_directions(baseline, path, entry_point):
    simulation = baseline.clone()
    saved = {path: {"2025": 40}}
    with pytest.raises(ValueError) as error:
        if entry_point == "core_reform":
            Reform.from_dict(saved)(simulation.tax_benefit_system)
        else:
            Scenario.from_reform(saved).apply(simulation)
    message = str(error.value)
    assert f"{path} has been removed" in message
    assert "Nothing read it" in message
    for replacement in DIRECTIONS[path]:
        assert replacement in message


@pytest.mark.parametrize("path", DIRECTIONS)
def test_removed_disregards_stay_discoverable(baseline, path):
    parent_path, name = path.rsplit(".", 1)
    parent = baseline.tax_benefit_system.parameters.get_child(parent_path)
    alias = parent.children[name]
    assert isinstance(alias, RemovedParameterNode)
    assert alias.metadata["removed"] is True


@pytest.mark.parametrize(
    "path,amount",
    [
        (LONE_PARENT, 25),  # SI 2006/213 Sch 4 para 4
        (JSA_PENSION, 50),  # SI 2013/378 reg 51(1)
        (ESA_WORK[0], 20),  # SI 2008/794 reg 45(2)
        (ESA_WORK[1], 16),  # SI 2008/794 reg 45(4)
        (ESA_WORK[2], 20),  # SI 2008/794 Sch 7 para 6
    ],
)
def test_the_directions_name_parameters_with_the_legal_figures(baseline, path, amount):
    assert baseline.tax_benefit_system.parameters.get_child(path)("2025") == amount


def test_the_housing_benefit_directions_name_the_figure_that_is_read(baseline):
    # Net earnings are £200 a week. The disregard is £25 a week, 25 x 52 =
    # £1,300 a year. A reform to £40 a week makes it 40 x 52 = £2,080.
    simulation = baseline.clone()
    variable = "housing_benefit_special_earnings_disregard"
    assert baseline.calculate(variable, 2025)[0] == 1_300
    Scenario(parameter_changes={LONE_PARENT: 40}).apply(simulation)
    assert simulation.calculate(variable, 2025)[0] == 2_080
