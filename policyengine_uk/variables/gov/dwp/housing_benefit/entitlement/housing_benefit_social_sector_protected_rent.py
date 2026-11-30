from policyengine_uk.model_api import *


class housing_benefit_social_sector_protected_rent(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit protected social rent"
    documentation = "The claimant's protected annual eligible rent rate during qualifying bereavement or 13-week affordability protection."
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12BA",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/13AA",
    )
