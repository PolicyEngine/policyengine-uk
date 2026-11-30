from policyengine_uk.model_api import *


class housing_benefit_childcare_leave_pay_end(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "date"
    label = "End date of the childcare parental leave pay entitlement"
    documentation = (
        "First day outside the qualifying pay entitlement during parental leave, as "
        "YYYYMMDD. Zero means the person remains entitled at assessment."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )
