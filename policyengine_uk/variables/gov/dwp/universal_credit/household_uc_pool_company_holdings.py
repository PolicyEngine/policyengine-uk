from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.household_uc_company_holding_pool_scale import (
    valued_company_holding_deductions,
)


class household_uc_pool_company_holdings(Variable):
    value_type = float
    entity = Household
    label = (
        "Company holdings taken out of the household's Universal Credit capital pool"
    )
    documentation = (
        "Disregarded company holdings that claimants' and partners' financial "
        "reports or complete overrides do not already cover. Includes holdings "
        "of dependants. The formula values all holdings together against their "
        "share source and assigns the balance of that valuation to uncovered "
        "holdings after allowing for those covered by reports. The shared "
        "budget prevents holdings from removing ordinary savings or property."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/77"

    def formula(household, period, parameters):
        capital = parameters(period).gov.dwp.universal_credit.means_test.capital
        _, uncovered = valued_company_holding_deductions(
            household, period, parameters, capital
        )
        return uncovered
