from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.LHA_allowed_bedrooms import (
    other_family_non_dependants,
)


class LHA_additional_bedrooms(Variable):
    value_type = float
    entity = BenUnit
    label = "Additional bedrooms in the Universal Credit size criteria"
    documentation = (
        "The model gives one bedroom if anyone who counts meets the "
        "overnight care condition (see meets_lha_overnight_care_condition). "
        "It checks members of the renter's benefit unit, including foster "
        "children. Other children and qualifying young people count if "
        "someone is responsible for them under Universal Credit. It also "
        "checks the members of other families whom the size criteria count "
        "as non-dependants, in the claim that counts them (see "
        "uc_non_dependants_counted). The model counts other occupiers "
        "from its April 2017 annual snapshot. For existing awards in "
        "Great Britain, the amendment applies from the first assessment "
        "period beginning on or after 1 April 2017. In Northern Ireland "
        "the amendment follows commencement of Article 6 of the Welfare "
        "Reform (Northern Ireland) Order 2015 in the relevant area. The "
        "model gives one more bedroom if lha_renter_meets_foster_parent_condition is true. "
        "The disabled child and disabled person conditions, for children or "
        "couples who cannot share a bedroom, are not modelled."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/10",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/11",
        "https://www.legislation.gov.uk/uksi/2017/213/made",
        "https://www.legislation.gov.uk/nisr/2017/70/made",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        overnight_care = person("meets_lha_overnight_care_condition", period)
        responsible = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        )
        no_one_responsible = (
            person("is_child_for_universal_credit", period)
            | person("is_qualifying_young_person_for_universal_credit", period)
        ) & ~responsible
        # UC Regs 2013 Sch 4 para 12(A1)(a)-(b): the renter and the members of
        # their extended benefit unit, which excludes a child or qualifying
        # young person no one is responsible for (paras 9(1) and 9(2)(g));
        # (c): a child for whom the renter meets the foster parent condition.
        foster_child = person("is_lha_foster_child", period)
        own = overnight_care & (~no_one_responsible | foster_child)
        # Para 9(1)(c): non-dependants from other families, and their
        # children, as the size criteria count them.
        other = overnight_care & other_family_non_dependants(benunit, period)
        # Universal Credit counts the household's non-dependants in one claim
        # only (para 9(2)(f); see uc_non_dependants_counted).
        counted = benunit("uc_non_dependants_counted", period)
        others = counted * benunit.max(person.household.sum(other))
        # The model checks only the claimant and partner through its
        # April 2016 snapshot.
        p = parameters(period).gov.dwp.LHA
        renter = person("is_claimant_or_partner", period)
        own = where(p.overnight_care_beyond_claimant, own, overnight_care & renter)
        others = others * p.overnight_care_beyond_claimant
        # Para 12(9)(a)-(b): one bedroom for each condition met.
        overnight_room = benunit.any(own) | (others > 0)
        foster_room = benunit("lha_renter_meets_foster_parent_condition", period)
        return 1.0 * overnight_room + 1.0 * foster_room
