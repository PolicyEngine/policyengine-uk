from policyengine_uk.model_api import *


class firm_boe_payment_system_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Bank of England fees for recognised payment systems and specified service providers"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the fee the "
        "Bank of England bills a recognised payment system or specified "
        "service provider for supervision, set by the Bank within the "
        "national cap of £760,000 a year (Banking Act 2009 (Fees) "
        "Regulations 2018 reg 2(2)) and the £500,000 special project fee "
        "cap. The Bank's final 2026/27 fees were not published when read. A "
        "term of firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.bankofengland.co.uk/paper/2026/cp/the-boes-fees-regime-for-recognised-payment-systems-and-ssps-supervision-2026-27"


class firm_wholesale_cash_oversight_fee_paid(Variable):
    value_type = float
    entity = Firm
    label = "Bank of England wholesale cash oversight fee"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the oversight "
        "and special project fees the Bank of England bills a firm "
        "recognised as having market significance in wholesale cash "
        "distribution (Banking Act 2009 Part 5A), within the caps of "
        "£400,000 a calendar year for oversight and £150,000 for special "
        "projects (SI 2024/1344 reg 2). A term of firm_statutory_fees "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2024/1344"
