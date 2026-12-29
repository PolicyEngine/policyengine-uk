from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.household_uc_company_holding_pool_scale import (
    valued_company_holding_deductions,
)


class household_uc_reported_financial_capital(Variable):
    value_type = float
    entity = Household
    label = "Household UC capital reports consumed from the financial pool"
    documentation = (
        "Amount taken out of the household financial pool by each benefit "
        "unit's nonnegative complete override or, if absent, financial report. "
        "First exclude the claimant's and partner's separately counted capital "
        "outside the pool, such as Lifetime ISAs at surrender value. "
        "Their own ISAs in the pool always leave it. "
        "The formula removes the covered holdings from the gross share "
        "sources before valuation. A financial report consumes any excess "
        "over its holdings backed by counted sources. A complete override "
        "consumes any excess over its proportional share of the resulting "
        "reduction in assessed capital. A report below the holding still "
        "consumes its share of that reduction from the household financial pool."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK

    def formula(household, period, parameters):
        capital = parameters(period).gov.dwp.universal_credit.means_test.capital
        reports, _, _ = valued_company_holding_deductions(
            household, period, parameters, capital
        )
        return reports
