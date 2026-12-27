from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import (
    bill_left_before,
    characteristics,
    months_share,
)


class firm_ni_back_in_business_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Northern Ireland Back in Business discount of the firm"
    documentation = (
        "Back in Business in Northern Ireland: a 50% rates discount for 24 "
        "months from the day a business occupies a property last used for "
        "retail and empty for 12 months or more. The firm gives the months "
        "of the year in its 24 months (firm_ni_back_in_business_months). It "
        "is a share of the bill left after the other Northern Ireland "
        "reliefs, small business rate relief included; the order is an "
        "assumption. Only for occupied property, and only where Northern "
        "Ireland rates are modelled (firm_northern_ireland_district set)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.finance-ni.gov.uk/news/back-business-scheme-opens-applications",
        "https://www.finance-ni.gov.uk/news/back-business-rate-relief-scheme-extended-applications",
        "https://www.finance-ni.gov.uk/news/finance-minister-backs-local-businesses-extending-rate-support-schemes",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.business_rates.northern_ireland.back_in_business
        facts = characteristics(firm, period)
        share = p.rate * months_share(firm("firm_ni_back_in_business_months", period))
        bill = bill_left_before(firm, period, "firm_ni_back_in_business_rates_relief")
        return where(facts.northern_ireland & facts.occupied, bill * share, 0)
