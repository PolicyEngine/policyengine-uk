from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import IncomeTaxPrecision


class gift_aid_grossed_up(IncomeTaxPrecision):
    value_type = float
    entity = Person
    label = "Gift Aid grossed up by basic rate"
    definition_period = YEAR
    unit = GBP
    reference = dict(
        title="Income Tax Act 2007, ss. 414(2)(a) and 415",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/415",
    )

    def formula(person, period, parameters):
        gift_aid = person("gift_aid", period)
        basic_rate = parameters(period).gov.hmrc.income_tax.rates.uk.rates[0]
        # Grossed up amount = gift_aid / (1 - basic_rate)
        # With basic_rate = 0.2: gift_aid / 0.8 = gift_aid * 1.25
        return gift_aid / (1 - basic_rate)
