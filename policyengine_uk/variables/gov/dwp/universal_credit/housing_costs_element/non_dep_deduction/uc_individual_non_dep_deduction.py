from policyengine_uk.model_api import *


class uc_individual_non_dep_deduction(Variable):
    value_type = float
    entity = Person
    label = "Housing cost contribution for a Universal Credit non-dependant"
    documentation = (
        "The model annualises the statutory monthly rate by multiplying it by "
        "12 for a person flagged by uc_individual_non_dep_deduction_eligible. "
        "The amount is zero for other people. The benefit unit calculation "
        "assigns the contribution to a claim and applies the renter exemption."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "uc_individual_non_dep_deduction_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/14",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/13",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.dwp.universal_credit.elements.housing.non_dep_deduction
        return p.amount * MONTHS_IN_YEAR
