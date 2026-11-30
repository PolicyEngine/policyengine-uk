from policyengine_uk.model_api import *


class housing_benefit_social_sector_rent_protection_share(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit social rent protection share"
    documentation = "The share of the fiscal year with qualifying bereavement or 13-week affordability protection while the size criteria apply."
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12BA",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/13AA",
    )
