from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_uk_ets_cost(Variable):
    value_type = float
    entity = Firm
    label = "UK ETS allowance cost borne by the firm"
    documentation = (
        "The cost of the UK Emissions Trading Scheme allowances the firm must "
        "surrender beyond its free allocation: its emissions "
        "(firm_uk_ets_emissions) less its free allowances "
        "(firm_uk_ets_free_allocation), floored at 0, times "
        "gov.desnz.uk_ets.carbon_price. That price is the UK ETS Authority's "
        "carbon price for the scheme year (Greenhouse Gas Emissions Trading "
        "Scheme Order 2020 art. 46), a lagged average of December futures "
        "settlement prices set for civil penalties, not the price the firm "
        "paid. Surrendering allowances is not a tax, so this is not in "
        "firm_tax or firm_only_tax: it is a term of firm_borne_tax. Not "
        "modelled: allowances banked from earlier years and the price the "
        "firm actually paid. Negative inputs count as 0. A dataset may "
        "supply firm_uk_ets_cost itself, which replaces the formula for "
        "every firm in that column, zeros included; a reform to "
        "carbon_price then does not move it."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2020/1265/article/27",
        "https://www.legislation.gov.uk/uksi/2020/1265/article/34",
        "https://www.legislation.gov.uk/uksi/2020/1265/article/46",
    )

    def formula(firm, period, parameters):
        price = parameters(period).gov.desnz.uk_ets.carbon_price
        emissions = max_(firm("firm_uk_ets_emissions", period), 0)
        free = max_(firm("firm_uk_ets_free_allocation", period), 0)
        return max_(emissions - free, 0) * price
