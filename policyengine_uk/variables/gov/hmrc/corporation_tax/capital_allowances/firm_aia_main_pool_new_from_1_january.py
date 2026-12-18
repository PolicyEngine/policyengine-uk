from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.main_rate_first_year_allowance import (
    annual_investment_allowance_on_new_plant,
)


class firm_aia_main_pool_new_from_1_january(Variable):
    value_type = float
    entity = Firm
    label = "Firm annual investment allowance on new main-rate plant from 1 January"
    documentation = (
        "The part of firm_aia_main_pool_new claimed on spend incurred from 1 "
        "January in the year, which can have a different main-rate first-year "
        "allowance from spend before it."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/51A"

    def formula(firm, period, parameters):
        allowance = annual_investment_allowance_on_new_plant(firm, period, parameters)
        return allowance["from_january"]
