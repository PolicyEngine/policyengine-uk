from policyengine_uk.model_api import *


class housing_benefit_childcare_disability_payment_suspended(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Child’s disability payment suspended during hospital treatment"
    documentation = (
        "Whether hospital treatment suspended the child’s DLA, PIP or Adult Disability "
        "Payment under the specific provisions in paragraph (13)."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )
