from policyengine_uk.model_api import *


class receives_armed_forces_serious_injury_payment(Variable):
    value_type = bool
    entity = Person
    label = "Receives a qualifying Armed Forces serious injury payment"
    documentation = (
        "Whether this parent receives an Armed Forces payment for seriously "
        "injured veterans, such as a qualifying Guaranteed Income Payment, "
        "under the Childcare Offer for Wales."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.gov.wales/sites/default/files/publications/2026-04/childcare-offer-for-wales-guidance-for-local-authorities-april-2026-english_0.pdf"
