from policyengine_uk.model_api import *


class housing_benefit_LHA_allowed_bedrooms(Variable):
    value_type = float
    entity = BenUnit
    label = "Bedrooms in the Housing Benefit size criteria"
    documentation = (
        "Housing Benefit size criteria over the claim's occupiers: one "
        "bedroom for each couple, one for each other occupier aged 16 or "
        "over, the children's bedrooms, pairing children across all the "
        "occupiers, and the additional bedrooms for overnight care and "
        "qualifying parents or carers (see "
        "housing_benefit_LHA_additional_bedrooms). Occupiers are everyone "
        "who lives in the dwelling as their home except a joint tenant "
        "outside the claimant's household. For the household head's family "
        "or a sharer's, that is its own family, the household's "
        "non-dependants and anyone paying the householder rent, with their "
        "children (but not the other families liable for the rent). A "
        "boarder's or lodger's own claim counts only their own family. A "
        "child or young person placed with the claimant or partner as a "
        "foster child or for adoption does not occupy the claimant's "
        "dwelling, so the claimant's own claim leaves them out; a child "
        "placed with a non-dependant, boarder or lodger occupies the "
        "claimant's dwelling and counts in the claimant's size criteria. "
        "Couples and children who cannot share a bedroom are not modelled."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/21",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/21",
    )

    def formula(benunit, period, parameters):
        occupier_rooms = benunit("housing_benefit_LHA_occupier_bedrooms", period)
        additional_rooms = benunit("housing_benefit_LHA_additional_bedrooms", period)
        return occupier_rooms + additional_rooms
