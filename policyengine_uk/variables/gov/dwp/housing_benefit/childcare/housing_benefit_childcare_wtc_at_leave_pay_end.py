from policyengine_uk.model_api import *


class housing_benefit_childcare_wtc_at_leave_pay_end(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Working Tax Credit childcare at the end of parental leave pay"
    documentation = (
        "Whether a Working Tax Credit childcare element was in payment when the "
        "parental leave pay entitlement ended."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )
