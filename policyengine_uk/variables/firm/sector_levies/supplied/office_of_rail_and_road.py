from policyengine_uk.model_api import *


class firm_railway_safety_levy_paid(Variable):
    value_type = float
    entity = Firm
    label = "Railway safety levy"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the railway "
        "safety levy the Office of Rail and Road determined for the firm "
        "for the year under the Railway Safety Levy Regulations 2006 (SI "
        "2006/1010), a share of ORR's safety costs by relevant turnover "
        "from railway services in Great Britain in the previous year. The "
        "current determination (bands, total and turnover base) was not "
        "read, so the amount is the firm's levy notice. A term of "
        "firm_statutory_levies through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2006/1010/contents"


class firm_orr_licence_fee_paid(Variable):
    value_type = float
    entity = Firm
    label = "ORR economic regulation licence fee"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the licence "
        "fee the Office of Rail and Road set for the firm under its railway "
        "licence conditions to recover the cost of economic regulation "
        "(mainly Network Rail). There is no published rate. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.orr.gov.uk/annual-report-and-accounts-2025-2026/financial-statements"
