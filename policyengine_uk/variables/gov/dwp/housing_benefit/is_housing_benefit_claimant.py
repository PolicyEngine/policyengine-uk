from policyengine_uk.model_api import *


class is_housing_benefit_claimant(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Named Housing Benefit claimant"
    documentation = (
        "Enter true for the member of a couple who claims Housing Benefit. "
        "Leave both false to use the higher applicable amount available to "
        "the couple. A partner's ESA support component can count without "
        "qualifying the claimant for the enhanced disability premium. A "
        "claimant entitled to the ordinary disability premium gets that "
        "premium and no component. The named member is also charged the adult "
        "rate for meals at any age (housing_benefit_meals_deduction)."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/82",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4",
    )
