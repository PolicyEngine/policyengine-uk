from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.flat_rate_scheme import flat_rate_percentage


class firm_flat_rate_percentage(Variable):
    label = "VAT flat rate percentage"
    documentation = (
        "Flat rate percentage the firm applies: 16.5% if it is a limited "
        "cost trader (from 1 April 2017), otherwise its sector percentage. "
        "In the first year of VAT registration the sector percentage is 1 "
        "point lower and the limited cost trader rate is 15.5% (regs 55JB "
        "and 55KA(3)); the model weights the reduction by "
        "firm_flat_rate_first_year_share, assuming turnover spread evenly "
        "over the year. It is never below 0, a model assumption: a hotel at "
        "0% in 2021-22 with the discount would otherwise have -1%."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55JB",
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55KA",
    )

    def formula(firm, period, parameters):
        return flat_rate_percentage(
            firm,
            period,
            parameters(period),
            firm("firm_flat_rate_limited_cost_trader", period),
        )
