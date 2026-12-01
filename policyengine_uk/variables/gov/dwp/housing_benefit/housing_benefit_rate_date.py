from policyengine_uk.model_api import *


class housing_benefit_rate_date(Variable):
    value_type = int
    entity = BenUnit
    label = "Housing Benefit rate assessment date"
    definition_period = YEAR
    documentation = "Supply the date as YYYYMMDD within the 2021 to 2026 model year to use dated adult personal, spouse and ESA component allowances and the non-dependant scale. With zero, use the annual 30 April convention."
    reference = (
        "https://www.legislation.gov.uk/uksi/2022/292/article/1/made",
        "https://www.legislation.gov.uk/nisr/2022/143/article/1/made",
    )
