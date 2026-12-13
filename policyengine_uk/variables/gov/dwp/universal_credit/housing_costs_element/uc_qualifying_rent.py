from policyengine_uk.model_api import *
from policyengine_uk.utils.qualifying_rent import qualifying_rent


class uc_qualifying_rent(Variable):
    value_type = float
    entity = BenUnit
    label = "Qualifying claimant rent for Universal Credit"
    documentation = (
        "The annual rent of the claimant and any partner before the LHA cap "
        "or housing cost contributions. By default, each payer has an equal "
        "share of the direct rent in the survey benefit unit and the award "
        "uses the claimant's and partner's qualifying shares and board or "
        "lodging payments. Supply an adjudicated amount for unequal shares, "
        "an alternative apportionment under Schedule 4, or other qualifying "
        "rent the indicators and gross bill do not identify."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/24",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
    )

    def formula(benunit, period, parameters):
        return qualifying_rent(benunit, period, "uc_has_qualifying_rent_liability")
