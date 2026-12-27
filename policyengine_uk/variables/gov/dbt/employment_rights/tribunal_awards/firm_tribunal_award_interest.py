from policyengine_uk.model_api import *


class firm_tribunal_award_interest(Variable):
    value_type = float
    entity = Firm
    label = "Interest the firm paid on late employment tribunal awards"
    documentation = (
        "Interest the firm paid in the year on employment tribunal awards it "
        "paid late, in Great Britain (Employment Tribunals (Interest) Order "
        "1990 (made as the Industrial Tribunals (Interest) Order 1990), as amended by SI 2013/1671: interest at the Judgments Act rate "
        "after 14 days). Formula: firm_tribunal_award_pound_days_late times "
        "gov.moj.judgment_interest.rate (8%), divided by 365. Northern "
        "Ireland's rate is not modelled: no rate was verified. Paid to the employee, a term of firm_penalties_and_awards."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/1990/479/made",
        "https://www.legislation.gov.uk/uksi/2013/1671/made",
    ]

    def formula(firm, period, parameters):
        rate = parameters(period).gov.moj.judgment_interest.rate
        days = max_(firm("firm_tribunal_award_pound_days_late", period), 0)
        return days * rate / 365
