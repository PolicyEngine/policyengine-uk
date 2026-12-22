from policyengine_uk.model_api import *


class firm_riot_compensation_received(Variable):
    value_type = float
    entity = Firm
    label = "Riot compensation received (memo)"
    documentation = (
        "An amount supplied, not a computed rule, and a memo in no total: "
        "compensation the firm itself received in the year from a local "
        "policing body under the Riot Compensation Act 2016 (England and "
        "Wales) for uninsured or under-insured direct loss. Sums its "
        "insurer recovered are left out. Each claim is capped at £1 "
        "million; the cap is not coded. Compensation for a loss, not "
        "support. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2016/8/section/8"
