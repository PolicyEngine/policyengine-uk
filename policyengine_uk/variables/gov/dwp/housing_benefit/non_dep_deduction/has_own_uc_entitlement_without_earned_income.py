from policyengine_uk.model_api import *


class has_own_uc_entitlement_without_earned_income(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Own Universal Credit entitlement based on no earned income"
    documentation = (
        "Whether this person has an independently established Universal Credit "
        "entitlement calculated on no earned income. Use this input for a "
        "separate claim outside the modelled survey benefit unit's Universal "
        "Credit assessment. Housing Benefit uses the input for its "
        "non-dependant deduction exemption."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
    )
