from policyengine_uk.model_api import *


class firm_cma_merger_target_uk_turnover(Variable):
    value_type = float
    entity = Firm
    label = (
        "UK turnover of the enterprise the firm acquires in a merger the CMA reviews"
    )
    documentation = (
        "The UK turnover, in the preceding business year, of the enterprise "
        "the firm acquires in a merger on which the CMA issues a phase 1 "
        "decision, which picks the merger fee band (SI 2003/1370 art 4). An "
        "input, not a charge: the tier measure of "
        "gov.fees.competition_and_markets_authority.merger_fee. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "currency-GBP"
    reference = "https://www.gov.uk/government/publications/merger-fees-payment-information/merger-fees-payment-information"


class firm_sms_levy_paid(Variable):
    value_type = float
    entity = Firm
    label = "Digital markets levy on firms with strategic market status"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the levy the "
        "Competition and Markets Authority charges a firm designated as "
        "having strategic market status, for a year to 31 March in which it "
        "was designated, towards the cost of its digital markets work "
        "(Digital Markets, Competition and Consumers Act 2024 s.110). The CMA "
        "works the levy out under its own rules, and no amount is published "
        "in advance. A term of firm_statutory_levies through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2024/13/section/110"
