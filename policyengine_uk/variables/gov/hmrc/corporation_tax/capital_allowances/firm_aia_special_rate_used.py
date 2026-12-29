from policyengine_uk.model_api import *
from policyengine_uk.utils.annual_investment_allowance import (
    allowance_on_spend,
    transition_restriction,
)


class firm_aia_special_rate_used(Variable):
    value_type = float
    entity = Firm
    label = "Firm annual investment allowance on second-hand special-rate plant"
    documentation = (
        "Annual investment allowance claimed on second-hand special-rate plant and machinery. The allowance goes "
        "first to second-hand special-rate spend, then to new special-rate "
        "spend where no special-rate first-year allowance is available, then "
        "to second-hand main-rate spend. It then goes to new special-rate "
        "spend that has the special-rate first-year allowance and to new "
        "main-rate spend not fully expensed (in practice plant for leasing), "
        "taking first whichever has the lower first-year allowance rate; on "
        "a tie the special-rate spend goes first. This order gives the most "
        "relief in the year."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/51A"

    def formula(firm, period, parameters):
        limit = firm("firm_annual_investment_allowance_limit", period)
        return allowance_on_spend(
            firm("firm_capex_special_rate_used", period),
            0,
            limit,
            transition_restriction(firm, period, parameters),
        )
