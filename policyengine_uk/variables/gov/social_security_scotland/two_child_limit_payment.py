from policyengine_uk.model_api import *


class two_child_limit_payment(Variable):
    label = "Two Child Limit Payment"
    documentation = (
        "Annual counterfactual payment for Scottish benefit units affected "
        "by the Universal Credit two-child limit. When a reform enables it, "
        "the model multiplies the monthly Universal Credit child element "
        "by 12 for each affected child. The draft regulations specified an "
        "initial £292.81 per affected child per assessment period and required "
        "a Universal Credit award for that period. The Scottish Government "
        "dropped the proposal after the UK Government decided to remove "
        "the two-child limit. The baseline pays £0."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        "https://www.gov.scot/publications/draft-two-child-limit-payment-scotland-regulations-2026/",
        "https://www.gov.scot/publications/social-security-scotland-act-2018-progress-report-2025-2026/pages/5/",
    ]

    def formula(benunit, period, parameters):
        in_scotland = benunit.household("country", period).decode_to_str() == "SCOTLAND"

        # A reform can enable the proposed scheme.
        in_effect = parameters(
            period
        ).gov.social_security_scotland.two_child_limit_payment.in_effect

        uc_child_amount = parameters(
            period
        ).gov.dwp.universal_credit.elements.child.amount

        is_child_limit_affected = benunit.members("uc_is_child_limit_affected", period)
        affected_children = benunit.sum(is_child_limit_affected)

        annual_payment = affected_children * uc_child_amount * MONTHS_IN_YEAR

        return in_scotland * in_effect * annual_payment
