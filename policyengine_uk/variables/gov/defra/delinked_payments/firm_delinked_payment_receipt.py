from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_delinked_payment_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Delinked payments received by the firm"
    documentation = (
        "Delinked payments, which replace the Basic Payment Scheme in "
        "England. The Rural Payments Agency pays them from Exchequer funds, "
        "once a year from 1 August, with no application. Formula: the "
        "reference amount (firm_delinked_payment_reference_amount, floored "
        "at 0) less a reduction of reduction_rate_up_to_threshold on the "
        "part up to reduction_threshold and reduction_rate_above_threshold "
        "on the part above it, all under gov.defra.delinked_payments. Each "
        "scheme year is read for the fiscal year it is paid in (scheme year "
        "2025 for 2025-26). Payments end with the 2027 scheme year, so the "
        "rule gives 0 from 2028. No verified published reductions cover the "
        "2024 scheme year, so 2024 and earlier also give 0: not modelled, "
        "not a finding that nothing was paid. Not modelled: the Lump Sum "
        "Exit Scheme, whose recipients get no delinked payments, and "
        "transfers of entitlement. The payment is a taxable trading receipt; "
        "it is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2025/568/made",
        "https://www.legislation.gov.uk/uksi/2026/599/made",
        "https://www.gov.uk/guidance/delinked-payments-replacing-the-basic-payment-scheme",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.defra.delinked_payments
        threshold = p.reduction_threshold
        reference_amount = max_(
            firm("firm_delinked_payment_reference_amount", period), 0
        )
        reduction = p.reduction_rate_up_to_threshold * min_(
            reference_amount, threshold
        ) + p.reduction_rate_above_threshold * max_(reference_amount - threshold, 0)
        return max_(reference_amount - reduction, 0)
