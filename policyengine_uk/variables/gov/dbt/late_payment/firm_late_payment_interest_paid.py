from policyengine_uk.model_api import *


class firm_late_payment_interest_paid(Variable):
    value_type = float
    entity = Firm
    label = "Statutory late payment interest the firm paid"
    documentation = (
        "Statutory interest the firm paid in the year on business debts it "
        "paid late, under the Late Payment of Commercial Debts (Interest) Act "
        "1998. Formula: firm_late_commercial_debt_pound_days_paid times "
        "(gov.dbt.late_payment.margin, 8%, plus "
        "gov.dbt.late_payment.reference_bank_rate), divided by 365. The rate "
        "is fixed by the reference date before the debt fell due; the model "
        "uses the January to June rate of the year. Paid to the creditor, a "
        "term of firm_penalties_and_awards."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/1675/article/4"

    def formula(firm, period, parameters):
        p = parameters(period).gov.dbt.late_payment
        days = max_(firm("firm_late_commercial_debt_pound_days_paid", period), 0)
        return days * (p.margin + p.reference_bank_rate) / 365
