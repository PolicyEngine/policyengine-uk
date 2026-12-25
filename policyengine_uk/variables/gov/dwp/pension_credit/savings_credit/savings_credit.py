from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.variables.gov.dwp.pension_credit.savings_credit.savings_credit_income import (
    savings_credit_incomes,
)


class savings_credit(Variable):
    label = "Savings Credit"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/1",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/4",
        "https://www.legislation.gov.uk/uksi/2019/37/article/4",
    )
    documentation = (
        "The computed savings credit element of State Pension Credit, zero unless "
        "the benefit unit meets the shared Pension Credit entitlement conditions. "
        "An explicitly supplied input overrides the computed component. The "
        "component is calculated before Pension Credit take-up, which applies "
        "later to total Pension Credit entitlement; a positive component does "
        "not by itself establish an award in payment."
    )
    defined_for = "is_pension_credit_eligible"

    def formula(benunit, period, parameters):
        sc = parameters(period).gov.dwp.pension_credit.savings_credit
        relation_type = benunit("relation_type", period)
        # Everything here is in pence and in 64 bits. An award of any size
        # decides how Housing Benefit and Council Tax Reduction count income,
        # so the rounding of a stored amount must not leave a trace of one.
        threshold = 100 * sc.threshold[relation_type] * WEEKS_IN_YEAR
        guarantee = exact_pence(benunit("minimum_guarantee", period))
        standard_guarantee = exact_pence(benunit("standard_minimum_guarantee", period))
        income, qualifying, margin = savings_credit_incomes(
            benunit, period, parameters, guarantee, standard_guarantee
        )
        over_guarantee = max_(income - guarantee, 0)
        maximum = sc.rate.phase_in * max_(standard_guarantee - threshold, 0)
        built_up = sc.rate.phase_in * max_(qualifying - threshold, 0)
        award = min_(maximum, built_up) - sc.rate.phase_out * over_guarantee
        # How much the award moves with each penny of income.
        slope = np.abs(
            sc.rate.phase_in * (built_up < maximum)
            - sc.rate.phase_out * (over_guarantee > 0)
        )
        eligible = benunit("is_savings_credit_eligible", period)
        return where(award <= slope * margin, 0, max_(award, 0)) / 100 * eligible
