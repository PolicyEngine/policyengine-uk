from policyengine_uk.model_api import *


class housing_benefit_notified_rent_includes_meals(Variable):
    value_type = bool
    entity = BenUnit
    label = "Notified Housing Benefit rent includes an ineligible meals charge"
    documentation = (
        "Set this when the Great Britain notice or Northern Ireland "
        "determination includes an ineligible meals charge in the applicable "
        "notified rent. Record the type of meals separately in "
        "meals_included_in_rent."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14",
    )
