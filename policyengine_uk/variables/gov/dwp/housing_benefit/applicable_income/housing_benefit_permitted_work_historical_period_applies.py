from policyengine_uk.model_api import *


class housing_benefit_permitted_work_historical_period_applies(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Housing Benefit historical higher-rate exempt work qualification"
    documentation = (
        "Before 3 April 2017, whether the person meets the historical period "
        "or exemption condition for higher-rate unsupervised exempt work. "
        "Supply the applicable decision for the current spell, including any "
        "restart or any exemption from the duration limit."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/45/2016-04-01",
        "https://www.legislation.gov.uk/uksi/2013/379/regulation/39/2016-04-01",
        "https://www.legislation.gov.uk/nisr/2008/280/regulation/45/2016-04-01",
        "https://www.legislation.gov.uk/uksi/2017/205",
        "https://www.legislation.gov.uk/nisr/2017/50",
    )
