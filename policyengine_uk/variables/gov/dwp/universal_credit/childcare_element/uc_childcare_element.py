from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.childcare_element._assessment_periods import (
    assessment_periods_with_childcare_inputs,
)


class uc_childcare_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit childcare element"
    definition_period = YEAR
    unit = GBP
    defined_for = "uc_childcare_element_claimed"
    documentation = (
        "Sums awards based on charges attributed to individual assessment "
        "periods, when supplied. With only annual charges, estimates the "
        "element using one age eligibility and rate snapshot and a steady "
        "pattern of care."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/34",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/35",
    )

    def formula(benunit, period, parameters):
        rate_date = period.start.offset(3, "month").offset(29, "day")
        p = parameters(rate_date).gov.dwp.universal_credit.elements.childcare
        person = benunit.members
        eligible = person("is_eligible_for_uc_childcare_costs", period)
        # Charges entered on a claimant or partner represent family childcare.
        family_charges = person("is_uc_claimant", period)
        eligible_childcare_expenses = benunit.sum(
            where(eligible | family_charges, person("childcare_expenses", period), 0)
        )
        covered_expenses = eligible_childcare_expenses * p.coverage_rate
        max_childcare = benunit("uc_maximum_childcare_element_amount", period)
        annual_estimate = min_(max_childcare, covered_expenses)

        has_dated_input = benunit.filled_array(False, dtype=bool)
        dated_element = benunit.filled_array(0, dtype=float)
        for month in assessment_periods_with_childcare_inputs(benunit, period):
            has_dated_input |= benunit.any(
                person("uc_childcare_assessment_period_expenses", month) >= 0
            )
            dated_element += benunit("uc_childcare_assessment_period_element", month)
        return where(has_dated_input, dated_element, annual_estimate)
