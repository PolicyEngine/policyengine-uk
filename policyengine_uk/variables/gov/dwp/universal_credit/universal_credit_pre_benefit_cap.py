from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    award_before_student_income,
    disabled_child_adjustment,
    supplied,
)


class universal_credit_pre_benefit_cap(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit before benefit cap"
    documentation = (
        "Total entitlement to Universal Credit: the maximum amount less the "
        "income reduction, or nothing for a family that takes Tax-Free "
        "Childcare instead (forgoes_universal_credit_for_tax_free_childcare)."
    )
    definition_period = YEAR
    unit = GBP
    category = BENEFIT
    defined_for = "claims_universal_credit"
    current_law_read = True

    def formula(benunit, period, parameters):
        # The tax on trade deep inside the income reduction reads this, and
        # under a reform it can measure how gains respond. Working it out here
        # first keeps that measurement from nesting inside the means tests.
        benunit.members("gift_aid_charge", period)
        maximum = benunit("uc_maximum_amount", period)
        award = maximum - benunit("uc_income_reduction", period)
        disability = disabled_child_adjustment(benunit, period, parameters)
        if disability is not None and not supplied(
            benunit, period, ["uc_income_reduction"]
        ):
            # Rounding each month's maximum can add pennies to the award.
            # Pay those here, without reporting a negative income reduction.
            varies = (maximum > 0) & (np.abs(disability) > HALF_PENNY).any(axis=0)
            before = award_before_student_income(benunit, period, parameters)
            student = benunit("uc_student_income_reduction", period)
            monthly = np.round(max_(0, before - np.round(student.astype(float), 2)), 2)
            # Each month rounds the maximum, the childcare, the taper and other
            # income. A larger difference comes from a reform of the reduction.
            pennies = MONTHS_IN_YEAR * 4 * HALF_PENNY + 0.001
            varies &= np.abs(monthly - award) < pennies
            award = where(varies, monthly, award)
        forgoes = benunit("forgoes_universal_credit_for_tax_free_childcare", period)
        return where(forgoes, 0, award)
