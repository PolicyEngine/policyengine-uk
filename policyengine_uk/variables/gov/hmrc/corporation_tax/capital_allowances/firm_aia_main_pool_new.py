from policyengine_uk.model_api import *
from policyengine_uk.utils.main_rate_first_year_allowance import (
    annual_investment_allowance_on_new_plant,
)


class firm_aia_main_pool_new(Variable):
    value_type = float
    entity = Firm
    label = "Firm annual investment allowance on new main-rate plant"
    documentation = (
        "Annual investment allowance claimed on new main-rate plant and machinery not claimed under full expensing. The allowance goes "
        "first to second-hand special-rate spend, then to new special-rate "
        "spend where no special-rate first-year allowance is available, then "
        "to second-hand main-rate spend. It then goes to new special-rate "
        "spend that has the special-rate first-year allowance and to new "
        "main-rate spend not fully expensed (in practice plant for leasing), "
        "split into spend to 31 December and from 1 January, taking first "
        "whichever has the lowest first-year allowance rate; on a tie the "
        "special-rate spend goes first. This order gives the most relief in "
        "the year."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/51A"

    def formula(firm, period, parameters):
        allowance = annual_investment_allowance_on_new_plant(firm, period, parameters)
        return allowance["to_december"] + allowance["from_january"]
