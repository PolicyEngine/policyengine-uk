from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit_LHA_allowed_bedrooms import (
    housing_benefit_other_occupiers,
)
from policyengine_uk.variables.household.demographic.country import Country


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
        "Joint tenants in one household count the same other families for "
        "overnight care as for the size criteria. A child placed with the "
        "claimant or partner can qualify for an overnight care bedroom "
        "through the qualifying parent or carer rule. The qualifying parent "
        "or carer room applies in Northern Ireland from 23 January 2017. "
        "Overnight care for other occupiers applies from 1 April 2017 in "
        "Great Britain and from 20 April 2017 in Northern Ireland. The "
        "model assumes a bedroom is available for the overnight carer "
        "or for fostering. Children and couples "
        "who cannot share a bedroom because of disability are not modelled."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14D",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14D",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        overnight_care = person("meets_lha_overnight_care_condition", period)
        # Regulation 13D(3A)(a)(iii) counts other people who occupy the dwelling
        # as their home. Use the same occupier count as the size criteria.
        others = housing_benefit_other_occupiers(benunit, period, overnight_care)
        # Regulation 13D(3A)(a)(i)–(iv) includes the claimant, partner, other
        # resident family members and children placed with the claimant or
        # partner. The annual model samples both overnight care extensions in 2017.
        p = parameters(period).gov.dwp.LHA
        claimant = person("is_claimant_or_partner", period)
        own = where(
            p.overnight_care_beyond_claimant, overnight_care, overnight_care & claimant
        )
        others = others * p.overnight_care_beyond_claimant
        overnight_room = benunit.any(own) | (others > 0)
        # Regulations 13D(3A)(b) and 14D(3A)(b).
        in_northern_ireland = (
            benunit.household("country", period) == Country.NORTHERN_IRELAND
        )
        carer_room = benunit(
            "is_housing_benefit_qualifying_parent_or_carer", period
        ) & (~in_northern_ireland | p.northern_ireland_qualifying_parent_or_carer_room)
        # Reg 13D(3B): two additional bedrooms where both apply.
        return 1.0 * overnight_room + 1.0 * carer_room
