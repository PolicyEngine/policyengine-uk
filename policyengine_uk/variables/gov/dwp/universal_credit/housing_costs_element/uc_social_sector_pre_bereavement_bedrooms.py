from policyengine_uk.model_api import *


class uc_social_sector_pre_bereavement_bedrooms(Variable):
    value_type = int
    entity = BenUnit
    label = "Universal Credit bedrooms before bereavement"
    documentation = "The number of bedrooms allowed when Universal Credit calculates the award as if the person had not died."
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/37",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/39",
    )
