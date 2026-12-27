from policyengine_uk.model_api import *


class firm_judgment_interest_paid(Variable):
    value_type = float
    entity = Firm
    label = "Interest the firm paid on civil judgment debts"
    documentation = (
        "Simple interest the firm paid in the year on civil court judgments "
        "against it. Formula: firm_judgment_debt_pound_days_paid times "
        "gov.moj.judgment_interest.rate (8%), divided by 365. Paid to the "
        "judgment creditor, a term of firm_penalties_and_awards. Not "
        "modelled: the County Court's £5,000 and Northern Ireland's £200 "
        "thresholds; enter only judgments that carry interest."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/Vict/1-2/110/section/17"

    def formula(firm, period, parameters):
        rate = parameters(period).gov.moj.judgment_interest.rate
        days = max_(firm("firm_judgment_debt_pound_days_paid", period), 0)
        return days * rate / 365
