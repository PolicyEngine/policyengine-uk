from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit_LHA_allowed_bedrooms import (
    housing_benefit_occupiers,
)


class housing_benefit_LHA_additional_bedrooms(Variable):
    value_type = float
    entity = BenUnit
    label = "Additional bedrooms in the Housing Benefit size criteria"
    documentation = (
        "One additional bedroom if the claimant, partner, another occupier "
        "or a child placed with the claimant needs overnight care (see "
        "meets_lha_overnight_care_condition), and one if the claimant or "
        "partner is a qualifying parent or carer (see "
        "is_housing_benefit_qualifying_parent_or_carer): two if both. "
        "Occupiers outside the family count for a family liable for the "
        "rent: non-dependants, boarders and lodgers and their children, "
        "including a child placed with one of them as a foster child or for "
        "adoption. Non-dependants, including adult relatives within a joint "
        "occupier's benefit unit, count for each occupier they normally "
        "reside with, as in housing_benefit_LHA_allowed_bedrooms. A child "
        "placed with the "
        "claimant or partner counts as one for whom they are a qualifying "
        "parent or carer. Before 1 April 2017 only the claimant and partner "
        "counted for overnight care. The definitions require a bedroom in "
        "the dwelling for "
        "the carer or the foster child; the model does not observe the "
        "dwelling's bedrooms and assumes there is one. Children and couples "
        "who cannot share a bedroom because of disability are not modelled."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        overnight_care = person("meets_lha_overnight_care_condition", period)
        # Reg 13D(3A)(a)(i)-(iv): count people occupying the claimant's
        # dwelling and children or young people placed with the claimant.
        # Until the 2017 change only the claimant and partner counted.
        p = parameters(period).gov.dwp.LHA
        claimant = person("is_claimant_or_partner", period)
        overnight_room = where(
            p.overnight_care_beyond_claimant,
            housing_benefit_occupiers(benunit, period, overnight_care, overnight_care)
            > 0,
            benunit.any(overnight_care & claimant),
        )
        # Reg 13D(3A)(b).
        carer_room = benunit("is_housing_benefit_qualifying_parent_or_carer", period)
        # Reg 13D(3B): two additional bedrooms where both apply.
        return 1.0 * overnight_room + 1.0 * carer_room
