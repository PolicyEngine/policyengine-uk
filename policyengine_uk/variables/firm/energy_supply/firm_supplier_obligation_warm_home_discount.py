from policyengine_uk.model_api import *


class firm_supplier_obligation_warm_home_discount(Variable):
    value_type = float
    entity = Firm
    label = "Warm Home Discount cost met by the firm as a licensed supplier (memo)"
    documentation = (
        "Amount supplied, not a computed rule: what the Warm Home Discount "
        "cost the firm in the year as a scheme electricity supplier, or a gas "
        "supplier connected to one, in Great Britain. It is the rebates it gave its customers (£150 each, "
        "on the notices the Secretary of State gives it) plus its spending on "
        "the scheme's other support for customers. For scheme years 1 to 11, "
        "add payments the firm made to other suppliers under the 2011 "
        "reconciliation regulations and take off those it received; no "
        "reconciliation rule was read for later years. Memo only: suppliers "
        "recover the cost from domestic customers' bills, so this is never a "
        "term of firm_tax, firm_borne_tax or any other total, like the other "
        "firm_supplier_obligation_ variables. Do not enter what customers "
        "paid the firm for the scheme in their bills, and a firm that is only "
        "a customer enters nothing. Household warm_home_discount is the "
        "rebate a household receives in England and Wales; it is worked out "
        "separately and does not read this amount. No cap, customer threshold "
        "or date is tested. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/uksi/2026/389/regulation/11/made",
        "https://www.legislation.gov.uk/uksi/2026/389/regulation/20/made",
        "https://www.legislation.gov.uk/uksi/2022/772/regulation/10",
        "https://www.legislation.gov.uk/uksi/2022/1073/regulation/9",
        "https://www.legislation.gov.uk/uksi/2011/1414/regulation/2",
    )
