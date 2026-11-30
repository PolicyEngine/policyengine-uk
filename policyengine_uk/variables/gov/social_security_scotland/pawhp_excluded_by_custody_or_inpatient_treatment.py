from policyengine_uk.model_api import *


class pawhp_excluded_by_custody_or_inpatient_treatment(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from Pension Age Winter Heating Payment by custody or treatment"
    documentation = (
        "Whether the person was in legal custody under a court sentence "
        "throughout the qualifying week, or received free inpatient treatment "
        "throughout that week and the preceding 52 weeks."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/9/made",
        "https://www.legislation.gov.uk/ssi/2025/282/regulation/7/made",
    )
