from policyengine_uk.model_api import *


class uc_award_lost_to_student_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit award lost to student income"
    documentation = (
        "How much higher the year's Universal Credit award would be, after the "
        "benefit cap and before deductions for debts, if the family had no "
        "student income. It is uc_student_income_reduction, less any part of it "
        "that the benefit cap (Universal Credit Regulations 2013 reg. 81) "
        "would have taken off instead. Nil for a family that doesn't claim."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "claims_universal_credit"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/81",
    )

    def formula(benunit, period, parameters):
        reduction = benunit("uc_student_income_reduction", period)
        if not (reduction > 0).any():
            return reduction
        # The most that the award could rise before the benefit cap stopped it.
        room_under_the_cap = max_(
            0,
            benunit("uc_benefit_cap", period)
            + benunit("uc_childcare_element", period)
            - benunit("uc_benefit_cap_welfare_benefits", period),
        )
        forgoes = benunit("forgoes_universal_credit_for_tax_free_childcare", period)
        return where(forgoes, 0, min_(reduction, room_under_the_cap))
