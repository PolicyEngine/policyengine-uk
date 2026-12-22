from policyengine_uk.model_api import *


class firm_judgment_interest_received(Variable):
    value_type = float
    entity = Firm
    label = "Interest the firm received on civil judgment debts (memo)"
    documentation = (
        "A memo, in no total: simple interest paid to the firm in the year on "
        "civil court judgments in its favour. Formula: "
        "firm_judgment_debt_pound_days_received times "
        "gov.moj.judgment_interest.rate (8%), divided by 365."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/Vict/1-2/110/section/17"

    def formula(firm, period, parameters):
        rate = parameters(period).gov.moj.judgment_interest.rate
        days = max_(firm("firm_judgment_debt_pound_days_received", period), 0)
        return days * rate / 365
