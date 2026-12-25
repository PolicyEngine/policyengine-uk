from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    without_student_income,
)


class student_income_ends_uc_award(Variable):
    value_type = bool
    entity = BenUnit
    label = "Student income alone ends the Universal Credit award"
    documentation = (
        "Whether a family that claims Universal Credit would have an award "
        "but for its student income, which uses it up in every assessment "
        "period of the year (uc_student_income_reduction). It describes the "
        "family; no benefit reads it. Council Tax Reduction assesses such a "
        "family as one without an award, and counts its student income under "
        "the rules for one (council_tax_reduction_working_age_student_income). "
        "A couple with one partner over Pension Credit age are then "
        "pensioners for Council Tax Reduction (SI 2012/2885 reg. 3). False "
        "where a caller supplies a payment of Universal Credit: that is an "
        "award."
    )
    definition_period = YEAR
    defined_for = "claims_universal_credit"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/57",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/3",
    )

    def formula(benunit, period, parameters):
        ended = (
            (benunit("uc_student_income_reduction", period) > 0)
            & ~benunit("is_uc_entitled", period)
            & ~(benunit("universal_credit", period) > 0)
            & ~benunit("forgoes_universal_credit_for_tax_free_childcare", period)
        )
        if not ended.any():
            return ended
        return ended & without_student_income(benunit, period, "is_uc_entitled")
