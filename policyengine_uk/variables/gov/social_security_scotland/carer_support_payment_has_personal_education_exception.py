from policyengine_uk.model_api import *


class carer_support_payment_has_personal_education_exception(Variable):
    value_type = bool
    entity = Person
    label = "Has a personal exception to the Carer Support Payment education rule"
    documentation = (
        "Supply whether regulation 13(2)(a), (b) or (d) applies. These "
        "exceptions cover a person without parental support, a person "
        "entitled to a qualifying disability benefit who met the limited "
        "capability for work test before starting education, and a single "
        "foster parent with a child placed with them. The model checks "
        "responsibility for a child and the couple exceptions separately."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/13"
