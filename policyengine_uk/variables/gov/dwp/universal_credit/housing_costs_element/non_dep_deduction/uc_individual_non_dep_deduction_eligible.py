from policyengine_uk.model_api import *


class uc_individual_non_dep_deduction_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Non-dependant potentially subject to a Universal Credit housing cost contribution"
    documentation = (
        "The model flags a person aged 21 or over when "
        "uc_non_dep_deduction_exempt is false and at least one of "
        "is_non_dependant_of_household_head and "
        "is_benefit_unit_non_dependant_for_universal_credit is true. "
        "The benefit unit calculation "
        "uses the Universal Credit-specific household flag to assign "
        "contributions to claims and applies the renter exemption."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/13",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/16",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/8",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/15",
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
        return non_dependant & age_eligible & ~exempt
