from policyengine_uk.model_api import *


class firm_wales_disabled_apprentice_incentive_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Welsh disabled apprentice incentive received"
    documentation = (
        "The Welsh Government incentive the firm received in the year for "
        "recruiting disabled apprentices: £2,000 each, for at most 10 "
        "apprentices, until 31 July 2027. Formula: "
        "firm_wales_disabled_apprentices_recruited, limited to 10, times "
        "£2,000. The limit is over the life of the offer; it is applied to "
        "each year's count. Exchequer support: a term of "
        "firm_exchequer_support_received. It is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.wales/recruit-apprentice-guidance-employers/funding-and-eligibility"

    def formula(firm, period, parameters):
        p = parameters(period).gov.welsh_government.disabled_apprentice_incentive
        count = min_(
            max_(firm("firm_wales_disabled_apprentices_recruited", period), 0),
            p.max_learners,
        )
        return count * p.amount
