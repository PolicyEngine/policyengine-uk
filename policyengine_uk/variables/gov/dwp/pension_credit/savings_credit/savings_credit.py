from policyengine_uk.model_api import *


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
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/7",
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
        income = np.round(benunit("savings_credit_income", period).astype("float64"), 2)
        claimant_income = np.round(
            benunit("pension_credit_income", period).astype("float64"), 2
        )
        minimum_guarantee = np.round(
            benunit("minimum_guarantee", period).astype("float64"), 2
        )
        standard_minimum_guarantee = benunit(
            "standard_minimum_guarantee", period
        ).astype("float64")
        sc = parameters(period).gov.dwp.pension_credit.savings_credit
        relation_type = benunit("relation_type", period)
        threshold = where(
            relation_type == relation_type.possible_values.COUPLE,
            sc.threshold.COUPLE,
            sc.threshold.SINGLE,
        )
        pence_per_annual_pound = 100 / WEEKS_IN_YEAR

        # The published weekly maximum is expressed to the nearest penny.
        maximum_pence = np.floor(
            np.round(
                sc.rate.phase_in
                * max_(standard_minimum_guarantee / WEEKS_IN_YEAR - threshold, 0)
                * 100,
                3,
            )
            + 0.5
        )
        # Regulation 7(4) resolves fractions of a penny in the claimant's
        # favour. Restore annual pennies after float32 storage before
        # applying the weekly rule.
        phase_in_pence = np.ceil(
            np.round(
                sc.rate.phase_in * max_(income / WEEKS_IN_YEAR - threshold, 0) * 100,
                8,
            )
        )
        phase_out_pence = np.floor(
            np.round(
                sc.rate.phase_out
                * max_(claimant_income - minimum_guarantee, 0)
                * pence_per_annual_pound,
                8,
            )
        )
        award_pence = max_(0, min_(maximum_pence, phase_in_pence) - phase_out_pence)
        return (
            award_pence
            / pence_per_annual_pound
            * benunit("is_savings_credit_eligible", period)
        )
