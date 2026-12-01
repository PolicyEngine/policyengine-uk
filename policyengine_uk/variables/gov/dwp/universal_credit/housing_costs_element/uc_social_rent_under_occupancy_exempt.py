from policyengine_uk.model_api import *


class uc_social_rent_under_occupancy_exempt(Variable):
    value_type = bool
    entity = BenUnit
    label = "Exempt from the Universal Credit social rent under-occupancy deduction"
    documentation = (
        "Set this input when the benefit unit qualifies for the statutory "
        "exemption for shared ownership, an equity-sharing lease in Northern "
        "Ireland, or a qualifying sanctuary scheme. The model uses this input "
        "to keep the full social rent basis before non-dependant contributions."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/36",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/35",
    )
