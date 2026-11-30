from policyengine_uk.model_api import *


class housing_benefit_social_sector_pension_age_deemed_under(Variable):
    value_type = bool
    entity = BenUnit
    label = "Housing Benefit treats the older partner as under pension age"
    documentation = (
        "Whether the statutory mixed-age saving treats the older member "
        "of the couple as below the State Pension Credit qualifying age "
        "for a continuing working-age Housing Benefit award."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2019/37/article/8/2019-06-10",
        "https://www.legislation.gov.uk/nisr/2019/107/article/2/made",
    )
