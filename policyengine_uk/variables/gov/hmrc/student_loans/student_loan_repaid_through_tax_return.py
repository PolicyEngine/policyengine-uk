from policyengine_uk.model_api import *
from policyengine_uk.utils.pensions import trading_profits_before_losses


class student_loan_repaid_through_tax_return(Variable):
    value_type = bool
    entity = Person
    label = "Repays any student loan through a tax return"
    documentation = (
        "Whether the person files a Self Assessment return, so that any student "
        "loan repayment is worked out on total income for the year too (SI "
        "2009/470 reg. 29) and not on each month's Class 1 earnings alone (reg. "
        "44). The larger of the two is what the person repays in the year. The "
        "model does not know who files. It assumes that a person does if they "
        "have a trading profit above the trading allowance, or a trading loss "
        "that is set against other income, and that nobody else does. An "
        "employee can also have to file, for example for rent or large savings: "
        "set this to true for them. For those people the assumption leaves out "
        "9% (6% on a postgraduate loan) of their pensions and unearned income "
        "above whatever part of the threshold their pay leaves unused. It never "
        "charges them too much, because a return pays no payroll deductions back."
    )
    definition_period = YEAR
    reference = [
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/28",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/29",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/42",
    ]

    def formula(person, period, parameters):
        hmrc = parameters(period).gov.hmrc
        profit = trading_profits_before_losses(person, period, hmrc)
        relieved_loss = person("trade_loss_relief_against_general_income", period)
        entered = person("files_tax_return", period)
        return entered | (profit > 0) | (relieved_loss > 0)
