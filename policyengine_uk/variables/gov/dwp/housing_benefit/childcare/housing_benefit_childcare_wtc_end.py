from policyengine_uk.model_api import *


class housing_benefit_childcare_wtc_end(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "date"
    label = "End date of Working Tax Credit childcare after parental leave pay"
    documentation = (
        "First day outside the award of the childcare element that was in payment "
        "when qualifying parental leave pay ended, as YYYYMMDD."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )
