from policyengine_uk.model_api import *


class housing_benefit_childcare_disability_certification_end(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "date"
    label = "End date of the child’s sight impairment certification"
    documentation = (
        "Date a consultant ophthalmologist’s severe sight impairment or blindness "
        "certification ceased, as YYYYMMDD. Zero means no cessation is recorded."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )
