from policyengine_uk.model_api import *
from policyengine_uk.utils.qualifying_rent import qualifying_rent


class housing_benefit_qualifying_rent(Variable):
    value_type = float
    entity = BenUnit
    label = "Qualifying claimant rent for Housing Benefit"
    documentation = (
        "The annual rent of the claimant and any partner before the cap, "
        "deductions for meals and non-dependants, or the income taper. The "
        "default assigns equal shares of the direct rent to payers in the "
        "survey benefit unit, then counts the claimant's and partner's own "
        "qualifying shares and board or lodging payments. Supply an "
        "adjudicated amount for another apportionment under regulation 12B "
        "or payments the indicators and gross bill cannot identify. Supply "
        "any treated-liability decision separately for the eligibility test."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12B",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/12",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/12B",
    )

    def formula(benunit, period, parameters):
        return qualifying_rent(
            benunit, period, "housing_benefit_has_qualifying_rent_liability"
        )
