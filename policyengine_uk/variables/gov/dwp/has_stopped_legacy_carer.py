from policyengine_uk.model_api import *
from policyengine_uk.utils.hospital_carers import gb_legacy_stopped_carers


class has_stopped_legacy_carer(Variable):
    value_type = bool
    entity = Person
    label = "A hospital stay stopped a carer award counted by Income Support or ESA"
    documentation = (
        "The claimant or partner is the patient. The couple premium tests "
        "apply separately. Read the country and benefit here so both enums "
        "retain their labels on the branch without income-related ESA."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2/paragraph/13",
        "https://www.legislation.gov.uk/uksi/2008/794/schedule/4/paragraph/6",
    )

    def formula(person, period, parameters):
        return gb_legacy_stopped_carers(person, period)
