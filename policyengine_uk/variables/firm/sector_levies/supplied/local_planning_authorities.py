from policyengine_uk.model_api import *


class firm_section_106_payments_paid(Variable):
    value_type = float
    entity = Firm
    label = "Section 106 planning obligation payments"
    documentation = (
        "An amount supplied by the firm, not a computed rule: cash the firm "
        "pays a local planning authority in England or Wales under section "
        "106 planning obligations, as negotiated for each site; obligations "
        "must meet the tests in CIL Regulations 2010 reg 122. Monitoring "
        "fees are entered in firm_section_106_monitoring_fees_paid, not "
        "here; obligations met in kind (affordable housing, works) are not "
        "a payment. A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/guidance/planning-obligations"


class firm_section_106_monitoring_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Section 106 monitoring fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: monitoring "
        "fees the firm pays a local planning authority in England under a "
        "section 106 agreement, set in the agreement (a percentage, a sum "
        "per obligation or another method) and proportionate to the cost of "
        "monitoring (CIL Regulations 2010 reg 122(2A), from 1 September "
        "2019). A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/guidance/planning-obligations"


class firm_planning_application_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "Planning application fees (England) not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: planning "
        "application fees in England other than the rows of "
        "gov.fees.local_planning_authorities for 1 to 49 dwellings, "
        "non-residential buildings up to 3,750 sq m and £310 prior "
        "approvals: 50 or more dwellings (£40,082 plus £236 per dwelling "
        "above 49, up to £513,512), non-residential buildings above 3,750 "
        "sq m (£37,950 plus £226 per 75 sq m, up to £513,512), outline "
        "applications by site area, and every other category of SI "
        "2012/2920 Schedule 1. A term of firm_statutory_fees through the "
        "fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.hounslow.gov.uk/planning-building/planning-fees-charges/2"
