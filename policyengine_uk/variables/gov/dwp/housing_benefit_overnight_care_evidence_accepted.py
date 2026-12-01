from policyengine_uk.model_api import *


class housing_benefit_overnight_care_evidence_accepted(Variable):
    value_type = bool
    entity = Person
    label = "Authority accepts evidence of the need for overnight care"
    documentation = (
        "Whether the relevant authority has accepted certificates, documents "
        "or other evidence that the person requires overnight care for "
        "Housing Benefit purposes."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/2",
    )
