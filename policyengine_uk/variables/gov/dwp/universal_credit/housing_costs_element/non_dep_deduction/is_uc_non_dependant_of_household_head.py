from policyengine_uk.model_api import *


class is_uc_non_dependant_of_household_head(Variable):
    value_type = bool
    entity = Person
    label = "Universal Credit non-dependant of the household's renter"
    documentation = (
        "Whether the model counts this person among the household renter’s "
        "Universal Credit non-dependants. It starts with "
        "is_non_dependant_of_household_head, which excludes boarders or lodgers "
        "and partners whom the model treats as liable for their occupation. It "
        "excludes a child or qualifying young person flagged by "
        "is_looked_after_child. For Universal Credit, callers supply the looked-after "
        "flag after applying the applicable respite, parental-responsibility and "
        "adoption exceptions. The model uses benefit-unit roles as a proxy for "
        "other responsibility facts. For another child or qualifying "
        "young person who is neither a claimant nor a partner, the model "
        "checks the claimant and partner in their own benefit "
        "unit. It excludes the young person if that unit has a claimant or "
        "partner and neither is a household non-dependant. With neither role "
        "present, the model keeps the result from the household flag. This "
        "fallback can retain a child with no responsible person in law. It excludes "
        "a non-dependant whose own unit is rent-liable, eligible for and claiming "
        "Universal Credit, if that unit's non-dependant flag applies to them. "
        "The model uses these flags as a proxy for prior treatment in another "
        "liable renter’s claim under Schedule 4."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/8",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4A",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/4",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/5",
        "https://www.legislation.gov.uk/nisr/2024/54/regulation/7/made",
    )

    def formula(person, period, parameters):
        non_dependant = person("is_non_dependant_of_household_head", period)
        claimant_or_partner = person("is_claimant_or_partner", period)
        # UC Regs 2013 Sch 4 para 9(2)(g): "a child or qualifying young
        # person for whom no-one in the renter's extended benefit unit is
        # responsible". The model forms each benefit unit around its
        # claimant and partner, so neither counts as anyone's child.
        child_or_qualifying_young_person = person(
            "is_child_for_universal_credit", period
        ) | person("is_qualifying_young_person_for_universal_credit", period)
        # The model takes the claimant or partner of the child's own benefit
        # unit as responsible for them. They belong to the renter's extended
        # benefit unit only as non-dependants (para 9(1)(c)); a boarder or
        # lodger liable on a commercial basis does not (para 9(2)(d)).
        responsible = person.benunit.any(claimant_or_partner)
        responsible_in_extended_unit = person.benunit.any(
            claimant_or_partner & non_dependant
        )
        no_one_responsible = child_or_qualifying_young_person & (
            person("is_looked_after_child", period)
            | (~claimant_or_partner & responsible & ~responsible_in_extended_unit)
        )
        # Use the person's own family's claim flags as a proxy for prior
        # treatment in another liable renter's claim under paragraph 9(2)(f).
        own_claim = (
            person.benunit("benunit_is_rent_liable", period)
            & person.benunit("is_uc_eligible", period)
            & person.benunit("claims_universal_credit", period)
        )
        in_own_claim = own_claim & person(
            "is_benefit_unit_non_dependant_for_universal_credit", period
        )
        return non_dependant & ~no_one_responsible & ~in_own_claim
