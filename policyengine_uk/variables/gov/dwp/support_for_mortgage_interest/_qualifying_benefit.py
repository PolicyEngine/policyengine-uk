from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence, whole_pence

# Loans began on 6 April 2018, and the parameters start then.
LOANS_BEGAN = 2018


def gets_universal_credit(benunit, period):
    """Entitled to Universal Credit, even if the benefit cap or deductions
    leave nothing to pay.

    The claimant or their partner must owe the mortgage (reg. 3(1) and (2)), so
    an award that only another adult in the benefit unit claims, such as an
    adult son, does not count.
    """
    person = benunit.members
    claims = benunit.any(
        person("is_claimant_or_partner", period)
        & person("is_uc_assessed_claimant", period)
    )
    return claims & (
        (benunit("universal_credit", period) > 0) | benunit("is_uc_entitled", period)
    )


def gets_legacy_benefit(benunit, period):
    """On Income Support, income-based Jobseeker's Allowance or income-related
    Employment and Support Allowance, and not on Universal Credit."""
    return benunit(
        "in_receipt_of_income_support_jsa_ib_or_esa_ir", period
    ) & ~gets_universal_credit(benunit, period)


def loan_payable_share(benunit, period, legacy):
    """Only an ESA-only award can end the loan at abolition before year end."""
    on_esa_alone = (
        legacy
        & (benunit("income_support", period) == 0)
        & (benunit("claimant_or_partner_jsa_income", period) == 0)
    )
    person = benunit.members
    esa_share = benunit.max(
        person("esa_income_payable_share", period)
        * person("is_claimant_or_partner", period)
    )
    return where(on_esa_alone, esa_share, 1)


def income_above_guarantee(benunit, period):
    """Pension Credit income less the minimum guarantee, in pence. Any excess
    comes off the loan (reg. 11(1), step 4)."""
    return exact_pence(benunit("pension_credit_income", period)) - exact_pence(
        benunit("minimum_guarantee", period)
    )


def on_pension_credit_route(benunit, period):
    """Entitled to Pension Credit, or not entitled only because of income equal
    to or above the guarantee.

    Regulation 2(1) also treats that second family as entitled where the
    income above the guarantee is less than the loan. The loan formula applies
    that limit, since it takes the income off the loan. Income and guarantee
    are compared to the nearest penny, because a stored income can be a
    fraction of a penny below the guarantee that it equals.
    """
    would_claim = (
        benunit("meets_pension_credit_age_conditions", period)
        & benunit("would_claim_pc", period)
        & (
            whole_pence(benunit("pension_credit_income", period))
            >= whole_pence(benunit("minimum_guarantee", period))
        )
    )
    return (
        ((benunit("pension_credit", period) > 0) | would_claim)
        & ~gets_universal_credit(benunit, period)
        & ~gets_legacy_benefit(benunit, period)
    )
