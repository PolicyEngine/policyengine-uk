from policyengine_uk.model_api import *


class housing_benefit_individual_non_dep_deduction_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for a Housing Benefit non-dependant deduction"
    documentation = (
        "A non-dependant aged 18 or over: either a member of another family "
        "who is not liable for rent (see is_non_dependant_of_household_head) "
        "or a member of their own benefit unit who is not the claimant, "
        "partner or a child or young person (see "
        "is_benefit_unit_non_dependant_for_legacy_benefits), who is not "
        "exempt (housing_benefit_non_dep_deduction_exempt)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/72",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/53",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.non_dep_deduction
        non_dependant = person("is_non_dependant_of_household_head", period) | person(
            "is_benefit_unit_non_dependant_for_legacy_benefits", period
        )
        age_eligible = person("age", period) >= p.age_threshold
        # A boarder or lodger, and their partner (reg 8(1)(b)), is liable to
        # pay the claimant on a commercial basis for their occupation, so is
        # not a non-dependant (reg 3(2)(e)(i)), and neither flag counts them.
        # A member of their family who is not liable stays a non-dependant.
        # An exempt non-dependant attracts no deduction (reg 74(7), (8) and (10)).
        exempt = person("housing_benefit_non_dep_deduction_exempt", period)
        return non_dependant & age_eligible & ~exempt
