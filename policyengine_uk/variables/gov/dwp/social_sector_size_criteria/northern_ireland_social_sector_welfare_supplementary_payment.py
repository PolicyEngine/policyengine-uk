from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments
from policyengine_uk.variables.gov.dwp.housing_benefit.entitlement.housing_benefit_entitlement import (
    housing_benefit_entitlement,
)
from policyengine_uk.variables.gov.dwp.social_sector_size_criteria._size_criteria import (
    is_in_northern_ireland,
)


class northern_ireland_social_sector_welfare_supplementary_payment(Variable):
    value_type = float
    entity = BenUnit
    label = "Northern Ireland social sector size criteria Welfare Supplementary Payment"
    documentation = (
        "Statutory mitigation for a Northern Ireland social renter affected "
        "by the size criteria. For Housing Benefit, compare payable awards "
        "with and without the reduction, including the cap. For Universal "
        "Credit, use the deduction, subject to the small-award rule and "
        "the statutory ceiling on compensation. Annualise payments over "
        "effective-date segments with household circumstances held constant."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/nisi/2015/2006/article/137A",
        "https://www.legislation.gov.uk/nisr/2017/35",
        "https://www.legislation.gov.uk/nisr/2025/58",
    )

    def formula(benunit, period, parameters):
        northern_ireland = is_in_northern_ireland(benunit, period)
        if not northern_ireland.any():
            return benunit.empty_array()

        p = benunit.simulation.tax_benefit_system.parameters.gov.dwp.social_sector_size_criteria
        names = (
            "hb_applies_in_ni",
            "ni_hb_supplementary_payment_applies",
            "ni_hb_supplementary_payment_move_restriction",
            "ni_uc_supplementary_payment_applies",
        )
        hb_size_criteria_share = 0.0
        hb_payment_share = benunit.empty_array()
        uc_payment_share = 0.0
        for rules, share in fiscal_year_segments(
            {name: p.children[name] for name in names}, period.start.year
        ):
            if rules.hb_applies_in_ni:
                hb_size_criteria_share += share
            if rules.ni_hb_supplementary_payment_applies:
                moved = benunit(
                    "ni_housing_benefit_size_criteria_payment_disqualifying_move",
                    period,
                )
                eligible = (
                    ~moved
                    if rules.ni_hb_supplementary_payment_move_restriction
                    else True
                )
                hb_payment_share = hb_payment_share + share * eligible
            if rules.ni_uc_supplementary_payment_applies:
                uc_payment_share += share

        payment = benunit.empty_array()
        if hb_payment_share.any() and hb_size_criteria_share > 0:
            hb_deduction = benunit(
                "housing_benefit_social_sector_size_criteria_reduction", period
            )
            affected = northern_ireland & (hb_deduction > 0) & (hb_payment_share > 0)
            if affected.any():
                loss = housing_benefit_award_loss(benunit, period, parameters)
                payment += where(
                    affected, loss * (hb_payment_share / hb_size_criteria_share), 0
                )
        if uc_payment_share:
            uc_deduction = benunit("uc_social_sector_size_criteria_reduction", period)
            affected = northern_ireland & (uc_deduction > 0)
            if affected.any():
                payment += where(
                    affected,
                    uc_payment_share
                    * universal_credit_payment(benunit, period, uc_deduction),
                    0,
                )
        return payment


def housing_benefit_award_loss(benunit, period, parameters):
    eligible = benunit("housing_benefit_eligible", period) & benunit(
        "would_claim_housing_benefit", period
    )
    if not eligible.any():
        return benunit.empty_array()

    without = housing_benefit_entitlement.formula(
        benunit, period, parameters, apply_size_criteria=False
    )
    other_benefits = benunit("benefit_cap_welfare_benefits", period) - benunit(
        "housing_benefit_pre_benefit_cap", period
    )
    cap = benunit("housing_benefit_benefit_cap", period)
    minimum = (
        parameters(period).gov.dwp.housing_benefit.minimum_weekly_amount * WEEKS_IN_YEAR
    )
    payable_without = min_(without, max_(cap - other_benefits, minimum))
    actual = benunit("housing_benefit", period)
    return where(eligible, max_(payable_without - actual, 0), 0)


def universal_credit_payment(benunit, period, deduction):
    element = benunit("uc_housing_costs_element", period)
    element_without = max_(
        benunit("benunit_rent", period) - benunit("uc_non_dep_deductions", period),
        0,
    )
    # Article 137A(6) limits mitigation to the loss of the housing element.
    element_loss = min_(deduction, max_(element_without - element, 0))
    before_cap = benunit("universal_credit_pre_benefit_cap", period)
    after_cap = max_(before_cap - benunit("uc_benefit_cap_reduction", period), 0)
    eligible = (element > 0) & (after_cap > 0)
    small = eligible & (after_cap < deduction)
    if small.any():
        cap_excess_without = max_(
            benunit("uc_benefit_cap_welfare_benefits", period)
            + element_loss
            - benunit("uc_benefit_cap", period)
            - benunit("uc_childcare_element", period),
            0,
        )
        payable_without = max_(before_cap + element_loss - cap_excess_without, 0)
        deduction = where(small, payable_without, deduction)
    return where(eligible, min_(element_loss, deduction), 0)
