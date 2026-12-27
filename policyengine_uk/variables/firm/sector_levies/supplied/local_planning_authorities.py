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
        "application fees in England that have no row in "
        "gov.fees.local_planning_authorities, such as work on an existing "
        "home, certificates of lawful use that follow the planning fee, the "
        "reduced fee for non-profit sports clubs, and fees before "
        "8 December 2026. Do not enter a fee that a row computes. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2012/2920"
