"""Research MIS budgets have a limited price year and no accounting effect.

The JRF 2026 report's Table 3 publishes four illustrative research households
at April 2026 prices. Selecting one provides a reference budget; it does not
establish a benefit payment or change the HBAI income and poverty definitions.
Financial expectations and original-source cell locators are in the YAML test.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system


RESEARCH_CASES = (
    "SINGLE_WORKING_AGE",
    "PENSIONER_COUPLE",
    "LONE_PARENT_TWO_CHILDREN",
    "COUPLE_TWO_CHILDREN",
)
AMOUNT_VARIABLES = (
    "minimum_income_standard_ahc",
    "minimum_income_standard_bhc",
)
ACCOUNTING_VARIABLES = (
    "hbai_household_net_income",
    "hbai_household_net_income_ahc",
    "in_poverty_bhc",
    "in_poverty_ahc",
    "household_tax",
    "household_benefits",
    "gov_tax",
    "gov_spending",
    "gov_balance",
)


@pytest.fixture(scope="module", autouse=True)
def reuse_country_model():
    # Reuse the loaded rules while each Simulation builds fresh populations
    # and caches. A populated simulation clone could hide a new dependency.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "policyengine_uk.simulation.CountryTaxBenefitSystem", system.clone
        )
        yield


def make_simulation(year, research_case=None):
    household = {"members": ["person1"]}
    if research_case is not None:
        household["minimum_income_standard_research_case"] = {str(year): research_case}
    return Simulation(
        situation={
            "people": {
                "person1": {
                    "age": {str(year): 35},
                    "employment_income": {str(year): 30_000},
                }
            },
            "benunits": {"benunit1": {"members": ["person1"]}},
            "households": {"household1": household},
        }
    )


@pytest.mark.parametrize("year", [2025, 2027])
@pytest.mark.parametrize("variable", AMOUNT_VARIABLES)
def test_selected_research_budget_rejects_unsupported_price_year(year, variable):
    # Put construction inside the error context too: another model route can
    # legitimately request the reference amount while constructing a situation.
    with pytest.raises(ValueError) as error:
        simulation = make_simulation(year, "SINGLE_WORKING_AGE")
        simulation.calculate(variable, year)
    message = str(error.value).lower()
    assert str(year) in message
    assert "2026" in message
    assert any(word in message for word in ("support", "available", "only"))


@pytest.mark.parametrize("year", [2025, 2027])
def test_unselected_research_budget_remains_available_outside_price_year(year):
    simulation = make_simulation(year)
    np.testing.assert_array_equal(
        simulation.calculate("minimum_income_standard_research_case_is_selected", year),
        [False],
    )
    for variable in AMOUNT_VARIABLES:
        np.testing.assert_array_equal(simulation.calculate(variable, year), [0])


@pytest.fixture(scope="module")
def accounting_control():
    simulation = make_simulation(2026)
    values = {
        variable: np.asarray(simulation.calculate(variable, 2026)).copy()
        for variable in ACCOUNTING_VARIABLES
    }
    # The control must carry real income and tax, rather than a zero-only
    # accounting path that would conceal accidental reference-budget payments.
    assert values["hbai_household_net_income"][0] > 0
    assert values["household_tax"][0] > 0
    return values


@pytest.mark.parametrize("research_case", RESEARCH_CASES)
def test_research_case_selection_preserves_income_poverty_and_budget(
    research_case, accounting_control
):
    # Keep the actual household identical. Even selecting a differently
    # composed reference case must leave its accounting outcomes unchanged.
    simulation = make_simulation(2026, research_case)
    for variable in AMOUNT_VARIABLES:
        assert simulation.calculate(variable, 2026)[0] > 0
    for variable in ACCOUNTING_VARIABLES:
        np.testing.assert_array_equal(
            np.asarray(simulation.calculate(variable, 2026)),
            accounting_control[variable],
            err_msg=f"{research_case} changed {variable}",
        )
