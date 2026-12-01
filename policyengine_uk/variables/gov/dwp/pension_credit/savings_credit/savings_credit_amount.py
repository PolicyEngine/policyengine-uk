from policyengine_uk.model_api import *


class savings_credit_amount(Variable):
    label = "Savings Credit amount before age and award history conditions"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/7",
        "https://www.gov.uk/government/publications/pension-credit-technical-guidance/a-detailed-guide-to-pension-credit-for-advisers-and-others#savings-credit-calculation",
    )

    def formula(benunit, period, parameters):
        sc = parameters(period).gov.dwp.pension_credit.savings_credit
        threshold = sc.threshold[benunit("relation_type", period)]

        def weekly(variable):
            annual = benunit(variable, period).astype(np.float64)
            # Annual amounts use single-precision storage. Recover their penny
            # values before applying the weekly rounding rule.
            return np.round(annual, 2) / WEEKS_IN_YEAR

        qualifying_income = weekly("savings_credit_income")
        assessed_income = weekly("pension_credit_income")
        standard_guarantee = weekly("standard_minimum_guarantee")
        appropriate_guarantee = weekly("minimum_guarantee")

        # Remove floating-point noise before applying the penny rules.
        # Round the weekly maximum to the nearest penny, as in the DWP rates.
        maximum_pence = np.floor(
            np.round(
                100 * sc.rate.phase_in * max_(standard_guarantee - threshold, 0), 8
            )
            + 0.5
        )
        # Regulation 7(4) rounds Amount A up and Amount B down.
        qualifying_excess = max_(qualifying_income - threshold, 0)
        assessed_excess = max_(assessed_income - appropriate_guarantee, 0)
        amount_a = min_(
            maximum_pence,
            np.ceil(np.round(100 * sc.rate.phase_in * qualifying_excess, 8)),
        )
        amount_b = np.floor(np.round(100 * sc.rate.phase_out * assessed_excess, 8))
        return max_(amount_a - amount_b, 0) * WEEKS_IN_YEAR / 100
