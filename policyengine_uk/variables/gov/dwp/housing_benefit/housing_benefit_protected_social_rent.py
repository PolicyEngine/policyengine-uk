from policyengine_uk.model_api import *


class housing_benefit_protected_social_rent(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Protected eligible social rent for Housing Benefit"
    documentation = (
        "Supply the family's annualised eligible rent while protection applies. "
        "After a linked person's death in the same dwelling use the previous "
        "eligible rent (or ordinary eligible rent if none) for up to 12 months. "
        "For the initial affordability protection use ordinary eligible rent "
        "for up to 13 weeks. Leave zero outside the protected period. The amount "
        "counts only for the year it is entered for, and for all of that year."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12BA",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/13AA",
    )

    def formula(benunit, period, parameters):
        # Protection lasts 12 months at most, so suppress Core's input carry-over.
        return benunit.empty_array()
