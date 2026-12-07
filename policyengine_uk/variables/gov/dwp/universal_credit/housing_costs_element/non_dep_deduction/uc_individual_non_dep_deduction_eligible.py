from policyengine_uk.model_api import *
from policyengine_uk.variables.household.income._householder_rent import (
    commercial_payer_to_householder,
)


class uc_individual_non_dep_deduction_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for the Universal Credit non-dependent deduction"
    documentation = (
        "A non-dependant of a renter, aged 21 or over and not otherwise "
        "exempt: either a member of another family who is not liable for rent "
        "(see is_non_dependant_of_household_head) or a member of their own "
        "benefit unit who is not the claimant, partner or a qualifying young "
        "person (see is_benefit_unit_non_dependant_for_universal_credit)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/13",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/16",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.dwp.universal_credit.elements.housing.non_dep_deduction
        non_dependant = person("is_non_dependant_of_household_head", period) | person(
            "is_benefit_unit_non_dependant_for_universal_credit", period
        )
        age_eligible = person("age", period) >= p.age_threshold
        exempt = person("uc_non_dep_deduction_exempt", period)
        # A boarder or lodger is liable to pay on a commercial basis for their
        # occupation, so is not a non-dependant (Sch 4 para 9(2)(d)). The
        # model treats their partner as liable too (pays_rent_to_householder),
        # and neither flag counts them. Anyone else in their family who pays
        # nothing stays a non-dependant.
        return (
            non_dependant
            & age_eligible
            & ~exempt
            & ~commercial_payer_to_householder(person, period)
        )
