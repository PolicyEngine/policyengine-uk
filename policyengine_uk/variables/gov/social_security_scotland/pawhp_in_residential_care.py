from policyengine_uk.model_api import *


class pawhp_in_residential_care(Variable):
    value_type = bool
    entity = Person
    label = "In residential care for Pension Age Winter Heating Payment"
    documentation = (
        "Whether the person lived in a care home or independent hospital "
        "throughout the qualifying week and the preceding 12 weeks, "
        "disregarding temporary absences."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2024/351/regulation/9/made",
        "https://www.legislation.gov.uk/ssi/2025/282/regulation/3/made",
    )
