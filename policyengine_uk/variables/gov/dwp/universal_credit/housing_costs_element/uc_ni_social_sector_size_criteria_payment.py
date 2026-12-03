from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.benefit_cap.uc_benefit_cap_reduction import (
    uc_cap_reduction_from_welfare_benefits,
)
from policyengine_uk.variables.gov.dwp.universal_credit.deductions._reduction_allocation import (
    allocate_uc_reductions,
)


class uc_ni_social_sector_size_criteria_payment(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Northern Ireland Universal Credit social sector size criteria supplementary payment"
    documentation = (
        "The annual equivalent of Northern Ireland’s statutory welfare "
        "supplementary payment for Universal Credit recipients with a "
        "social rent under-occupancy deduction. If the UC award is smaller "
        "than that deduction, the model uses the award without the deduction, "
        "keeping the benefit cap and the housing-loss ceiling. The payment "
        "counts in household benefits, HBAI income and government spending. "
        "The model assesses Universal Credit and other social security "
        "entitlements separately. The regulations commenced on 20 March 2025. "
        "The annual snapshot gives zero in model year 2024 and first includes "
        "the payment in model year 2025. A 6 April 2024 to 5 April 2025 flow "
        "total includes 17 days from commencement, worth £39.12 for a "
        "constant £840 annual deduction."
    )
    reference = (
        "https://www.legislation.gov.uk/nisi/2015/2006/article/137A",
        "https://www.legislation.gov.uk/nisr/2025/58/regulation/1/made",
        "https://www.legislation.gov.uk/nisr/2025/58/regulation/4/made",
        "https://www.legislation.gov.uk/nisr/2025/58/regulation/5/made",
        "https://www.legislation.gov.uk/nisr/2025/58/regulation/11/made",
        "https://www.legislation.gov.uk/nisr/2025/58/regulation/13/made",
        "https://www.legislation.gov.uk/nisr/2025/58/regulation/14/made",
    )

    def formula_2025(benunit, period, parameters):
        country = benunit.value_from_first_person(
            benunit.members.household("country", period)
        )
        in_ni = country == country.possible_values.NORTHERN_IRELAND
        housing = benunit("uc_housing_costs_element", period)
        award = benunit("universal_credit", period) + benunit("uc_deductions", period)
        deduction = benunit("uc_social_rent_under_occupancy_deduction", period)
        eligible = in_ni & (housing > 0) & (award > 0)
        standard_payment = where(eligible, deduction, 0)
        small_award = eligible & (award < deduction)
        if not small_award.any():
            return standard_payment

        # For a positive housing element and award, removing the deduction
        # leaves the work allowance unchanged and increases pre-cap UC by
        # the deduction. Count that increase in the cap's welfare benefits.
        pre_cap_without_deduction = (
            benunit("universal_credit_pre_benefit_cap", period) + deduction
        )
        cap_without_deduction = uc_cap_reduction_from_welfare_benefits(
            benunit("uc_benefit_cap_welfare_benefits", period) + deduction,
            benunit("uc_benefit_cap", period),
            benunit("uc_childcare_element", period),
        )
        p = parameters(period).gov.dwp.universal_credit.deductions
        _, applied_cap = allocate_uc_reductions(
            pre_cap_without_deduction,
            cap_without_deduction,
            benunit("uc_deduction_rate", period)
            * benunit("uc_standard_allowance", period)
            * benunit("uc_award_carries_deductions", period),
            benunit("uc_maximum_reduction", period),
            p.minimum_payable * MONTHS_IN_YEAR,
        )
        award_without_deduction = max_(pre_cap_without_deduction - applied_cap, 0)
        # Regulation 5(2) uses the counterfactual only for a small award.
        # With positive housing, the deduction equals the housing loss in
        # the Article 137A(6) ceiling.
        return where(
            small_award, min_(award_without_deduction, deduction), standard_payment
        )
