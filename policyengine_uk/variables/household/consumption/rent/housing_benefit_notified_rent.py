from policyengine_uk.model_api import *


class housing_benefit_notified_rent(Variable):
    value_type = float
    entity = BenUnit
    label = "Applicable notified annual rent for Housing Benefit"
    documentation = (
        "For a substantial board and attendance determination, supply the "
        "annual claim-related rent or local reference rent that the authority "
        "uses to set the maximum rent, before the statutory meals deduction. "
        "In Northern Ireland, supply the applicable Housing Executive "
        "determination. A negative value means no determination is available."
    )
    default_value = -1
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14",
    )
