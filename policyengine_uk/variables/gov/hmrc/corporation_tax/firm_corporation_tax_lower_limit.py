from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_corporation_tax_lower_limit(Variable):
    value_type = float
    entity = Firm
    label = "Firm corporation tax lower limit"
    documentation = (
        "The lower limit divided by one plus the number of associated "
        "companies. Short accounting periods are not modelled. From 2015 to "
        "2022 there was no small profits rate and no limit in law "
        "(gov.hmrc.corporation_tax.small_profits_rate_applies is false): the "
        "figure is then the financial year 2014 limit, which still stands in "
        "the parameter, and no tax formula reads it."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = "https://www.legislation.gov.uk/ukpga/2010/4/section/18D"

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.marginal_relief
        associates = firm("firm_n_associated_companies", period)
        return p.lower_limit / (1 + associates)
