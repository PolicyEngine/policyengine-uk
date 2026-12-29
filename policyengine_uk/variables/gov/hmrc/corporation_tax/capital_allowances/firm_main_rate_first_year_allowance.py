from policyengine_uk.model_api import *
from policyengine_uk.utils.main_rate_first_year_allowance import (
    main_rate_first_year_allowance_rates,
    main_rate_spend_after_aia,
)


class firm_main_rate_first_year_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm main-rate first-year allowance"
    documentation = (
        "First-year allowance under section 45U of the Capital Allowances Act "
        "2001 on new main-rate plant and machinery that neither full expensing "
        "nor the annual investment allowance covers. Companies and "
        "unincorporated businesses can claim it. Spend incurred from 1 "
        "January in the year gets the rate on that day, and the rest the "
        "rate on 30 April."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45U",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/52",
    )

    def formula(firm, period, parameters):
        rates = main_rate_first_year_allowance_rates(parameters, period)
        spend_after_aia = main_rate_spend_after_aia(firm, period)
        return sum(rate * spend for rate, spend in zip(rates, spend_after_aia))
