import numpy as np

from policyengine_uk.model_api import *


def _weekly_pence_above(annual_income, annual_floor, rate):
    pence_per_pound = rate * 100 / WEEKS_IN_YEAR
    excess = max_(annual_income.astype(np.float64) - annual_floor, 0)
    pence = excess * pence_per_pound

    # Annual totals can accumulate floating-point error as they sum inputs.
    # Preserve whole pennies within that precision. At zero, use half the
    # spacing to preserve the strict income threshold.
    nearest_penny = np.rint(pence)
    tolerance = (
        np.spacing(np.abs(annual_income)) + np.spacing(np.abs(annual_floor))
    ) * pence_per_pound
    tolerance = where(nearest_penny == 0, tolerance / 2, tolerance)
    return where(np.abs(pence - nearest_penny) <= tolerance, nearest_penny, pence)


def savings_credit_amount(benunit, period, parameters):
    """Annualise the tapered weekly amount under section 3 and regulation 7."""
    income = benunit("savings_credit_income", period)
    sc = parameters(period).gov.dwp.pension_credit.savings_credit
    relation_type = benunit("relation_type", period)
    threshold = sc.threshold[relation_type] * WEEKS_IN_YEAR
    minimum_guarantee = benunit("minimum_guarantee", period)
    standard_minimum_guarantee = benunit("standard_minimum_guarantee", period)
    claimant_income = benunit("pension_credit_income", period)
    maximum_pence = _weekly_pence_above(
        standard_minimum_guarantee, threshold, sc.rate.phase_in
    )
    phase_in_pence = _weekly_pence_above(income, threshold, sc.rate.phase_in)
    taper_pence = _weekly_pence_above(
        claimant_income, minimum_guarantee, sc.rate.phase_out
    )
    # Regulation 7(4) applies to the phase-in and taper, with a separate cap.
    amount_a = min_(maximum_pence, np.ceil(phase_in_pence))
    amount_b = np.floor(taper_pence)
    return max_(amount_a - amount_b, 0) * (WEEKS_IN_YEAR / 100)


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
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/7",
        "https://www.legislation.gov.uk/uksi/2019/37/article/4",
    )
    documentation = (
        "The computed savings credit element of State Pension Credit, zero unless "
        "the benefit unit meets the shared Pension Credit entitlement conditions. "
        "An explicitly supplied input overrides the computed component. The "
        "component is calculated before Pension Credit take-up, which applies "
        "later to total Pension Credit entitlement. The formula rounds the "
        "weekly phase-in up and taper down to whole pennies under regulation "
        "7(4), applies the separate maximum and annualises the result."
    )
    defined_for = "is_pension_credit_eligible"

    def formula(benunit, period, parameters):
        amount = savings_credit_amount(benunit, period, parameters)
        eligible = benunit("is_savings_credit_eligible", period)
        return amount * eligible
