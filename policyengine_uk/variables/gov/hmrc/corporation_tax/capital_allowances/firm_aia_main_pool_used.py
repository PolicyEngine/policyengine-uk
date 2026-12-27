from policyengine_uk.model_api import *
from policyengine_uk.utils.annual_investment_allowance import (
    allowance_on_spend,
    transition_restriction,
)


class firm_aia_main_pool_used(Variable):
    value_type = float
    entity = Firm
    label = "Firm annual investment allowance on second-hand main-rate plant"
    documentation = (
        "Annual investment allowance claimed on second-hand main-rate plant and machinery. The allowance goes "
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
        after_special_used = max_(limit - firm("firm_aia_special_rate_used", period), 0)
        restriction = transition_restriction(firm, period, parameters)
        special_used_spend = firm("firm_capex_special_rate_used", period)
        special_new_spend = where(
            firm("firm_special_rate_first_year_allowance_available", period),
            0,
            firm("firm_special_rate_new_expenditure_outside_special_tax_site", period),
        )
        special_new_first = allowance_on_spend(
            special_new_spend, special_used_spend, after_special_used, restriction
        )
        remaining = max_(after_special_used - special_new_first, 0)
        return allowance_on_spend(
            firm("firm_capex_main_pool_used", period),
            special_used_spend + special_new_spend,
            remaining,
            restriction,
        )
