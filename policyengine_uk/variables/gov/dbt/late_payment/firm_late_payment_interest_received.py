from policyengine_uk.model_api import *


class firm_late_payment_interest_received(Variable):
    value_type = float
    entity = Firm
    label = "Statutory late payment interest the firm received (memo)"
    documentation = (
        "A memo, in no total: statutory interest customers paid the firm "
        "in the year on debts they paid late, under the Late Payment of Commercial Debts (Interest) Act "
        "1998. Formula: firm_late_commercial_debt_pound_days_received times "
        "(gov.dbt.late_payment.margin, 8%, plus "
        "gov.dbt.late_payment.reference_bank_rate), divided by 365. The rate "
        "is fixed by the reference date before the debt fell due; the model "
        "uses the January to June rate of the year."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/1675/article/4"

    def formula(firm, period, parameters):
        p = parameters(period).gov.dbt.late_payment
        days = max_(firm("firm_late_commercial_debt_pound_days_received", period), 0)
        return days * (p.margin + p.reference_bank_rate) / 365
