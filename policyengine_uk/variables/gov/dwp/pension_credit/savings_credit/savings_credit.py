from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import replaces_definition
from policyengine_uk.variables.gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.minimum_guarantee import (
    minimum_guarantee as minimum_guarantee_variable,
)
from policyengine_uk.variables.gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.standard_minimum_guarantee import (
    standard_minimum_guarantee as standard_guarantee_variable,
)
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_income import (
    assessed_income,
    exact_pence,
    pension_credit_income,
)
from policyengine_uk.variables.gov.dwp.pension_credit.savings_credit.savings_credit_income import (
    excluded_income,
    savings_credit_income,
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
        "not by itself establish an award in payment. The annual calculation "
        "subtracts B from A before storage where income is known in pence. "
        "It omits weekly rounding under regulations 7(4) and 24A."
    )
    defined_for = "is_pension_credit_eligible"

    def formula(benunit, period, parameters):
        income = benunit("savings_credit_income", period)
        sc = parameters(period).gov.dwp.pension_credit.savings_credit
        relation_type = benunit("relation_type", period)
        threshold = sc.threshold[relation_type] * WEEKS_IN_YEAR
        minimum_guarantee = benunit("minimum_guarantee", period)
        standard_minimum_guarantee = benunit("standard_minimum_guarantee", period)
        claimant_income = benunit("pension_credit_income", period)
        income_over_threshold = max_(income - threshold, 0)
        income_over_mg = max_(claimant_income - minimum_guarantee, 0)
        maximum_savings_credit = sc.rate.phase_in * max_(
            standard_minimum_guarantee - threshold, 0
        )
        phased_in_sc = min_(
            maximum_savings_credit, sc.rate.phase_in * income_over_threshold
        )
        sc_reduction = sc.rate.phase_out * income_over_mg
        eligible = benunit("is_savings_credit_eligible", period)
        stored = max_(0, phased_in_sc - sc_reduction) * eligible
        # Reconstruct only the model's own assessment. A reform can replace
        # the income or guarantee calculation just as a caller can supply it.
        if not eligible.any() or any(
            replaces_definition(benunit, variable, period)
            for variable in (
                pension_credit_income,
                savings_credit_income,
                minimum_guarantee_variable,
                standard_guarantee_variable,
            )
        ):
            return stored

        # Section 3(4): multiply whole pence by whole percentages so equal
        # amounts cancel exactly. Convert to pounds only after subtraction.
        income_pence = assessed_income(benunit, period, parameters, in_pence=True)
        qualifying = income_pence - excluded_income(
            benunit, period, parameters, in_pence=True
        )
        standard = exact_pence(standard_minimum_guarantee)
        guarantee = standard + exact_pence(
            benunit("additional_minimum_guarantee", period)
        )
        threshold_pence = exact_pence(sc.threshold[relation_type]) * WEEKS_IN_YEAR
        a = exact_pence(sc.rate.phase_in) * max_(
            0, min_(standard, qualifying) - threshold_pence
        )
        b = exact_pence(sc.rate.phase_out) * max_(0, income_pence - guarantee)
        difference = a - b
        return where(
            np.isfinite(difference), max_(0, difference) / 10_000 * eligible, stored
        )
