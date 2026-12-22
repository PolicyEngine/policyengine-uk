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
