from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dependant_claim import (
    sum_by_claim,
)


class LHA_additional_bedrooms(Variable):
    value_type = float
    entity = BenUnit
    label = "Additional bedrooms in the Universal Credit size criteria"
    documentation = (
        "One additional bedroom if anyone in the renter's extended benefit "
        "unit, or a foster child of the renter, meets the overnight care "
        "condition (see meets_lha_overnight_care_condition), however many "
        "people do; and one if the renter or a joint renter meets the foster "
        "parent condition (see lha_renter_meets_foster_parent_condition), "
        "however many children are placed. The extended benefit unit "
        "includes each non-dependant in the claim that counts them "
        "(uc_non_dependant_claim). "
        "Before 1 April 2017 only the renter could meet the overnight care "
        "condition. Plus the bedrooms for children and couples who cannot "
        "share a bedroom because of disability (see LHA_cannot_share_bedrooms)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/10",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        overnight_care = person("meets_lha_overnight_care_condition", period)
        responsible = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        )
        renter = person("is_uc_assessed_claimant", period)
        non_dependant = person(
            "is_benefit_unit_non_dependant_for_universal_credit", period
        )
        # UC Regs 2013 Sch 4 para 12(A1)(a)-(b): the renter and the members of
        # their extended benefit unit, which excludes a child or qualifying
        # young person no one is responsible for (paras 9(1) and 9(2)(g));
        # (c): a child for whom the renter meets the foster parent condition.
        foster_child = person("is_lha_foster_child", period)
        # Para 12(A1)(c) includes a foster placement independently of
        # whether another renter can count the young person.
        care = sum_by_claim(
            benunit, period, overnight_care, responsible | non_dependant
        )
        beyond = parameters(period).gov.dwp.LHA.overnight_care_beyond_claimant
        overnight_room = benunit.any(overnight_care & renter) | (
            beyond & ((care > 0) | benunit.any(overnight_care & foster_child))
        )
        foster_room = benunit("lha_renter_meets_foster_parent_condition", period)
        # Para 12(8) and (9)(c)-(d): the disabled child and disabled person
        # conditions.
        cannot_share = benunit("LHA_cannot_share_bedrooms", period)
        return 1.0 * overnight_room + 1.0 * foster_room + cannot_share
