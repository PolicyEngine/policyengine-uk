from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dependant_claim import (
    sum_by_uc_non_dependant_claim,
    uc_other_family_non_dependants,
)


class uc_non_dep_deductions(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit non-dependent deductions"
    documentation = (
        "Housing cost contributions for the renter's non-dependants. The "
        "uc_non_dependant_claim assignment sends each ordinary adult to one "
        "Universal Credit claim among the household's rent sharers. The "
        "default claim counts any remaining non-dependants of those sharers. "
        "A boarder or lodger's own claim can count members of their family. "
        "The formula charges no contribution if the renter or a joint renter "
        "qualifies for an exemption."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/13",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/15",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        deductions = person("uc_individual_non_dep_deduction", period)
        claim = person("uc_non_dependant_claim", period)
        # Paragraphs 13 and 16: charge each assigned adult's contribution
        # in their claim. Paragraph 16(2)(a) exempts everyone under 21,
        # which includes every foster child: the model treats only people
        # under 18 as foster children.
        assigned = sum_by_uc_non_dependant_claim(
            benunit, claim, deductions * ~person("is_lha_foster_child", period)
        )
        # A boarder's or lodger's own claim can count their adult family
        # members. The default household claim counts remaining non-dependants.
        other_family = uc_other_family_non_dependants(person, period)
        in_unit = (
            person("is_benefit_unit_non_dependant_for_universal_credit", period)
            & ~other_family
            & (claim == 0)
        )
        own_claim = (
            benunit("benunit_is_rent_liable", period)
            & benunit("is_uc_eligible", period)
            & benunit("claims_universal_credit", period)
        )
        to_own_claim = in_unit & benunit.project(own_claim)
        counted = benunit("uc_non_dependants_counted", period)
        pooled = (other_family | in_unit) & ~to_own_claim & (claim == 0)
        from_household = counted * benunit.max(
            person.household.sum(deductions * pooled)
        )
        from_own_family = benunit.sum(deductions * to_own_claim)
        # Sch 4 para 15: no contribution for any non-dependant where the
        # renter, or either joint renter, is blind or receives a qualifying
        # disability benefit.
        renter_exempt = benunit("uc_non_dep_deductions_renter_exempt", period)
        return where(renter_exempt, 0, assigned + from_household + from_own_family)
