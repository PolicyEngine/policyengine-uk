from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import income_tax_base


class taxed_dividend_income(Variable):
    value_type = float
    entity = Person
    label = "Dividend income which is taxed"
    definition_period = YEAR
    unit = GBP
    reference = dict(
        title="Income Tax (Trading and Other Income) Act 2005 s. 383",
        href="https://www.legislation.gov.uk/ukpga/2005/5/section/383",
    )

    def formula(person, period, parameters):
        dividend_allowance = parameters(
            period
        ).gov.hmrc.income_tax.allowances.dividend_allowance
        return max_(
            0,
            income_tax_base(person, "taxable_dividend_income", period)
            - person("received_allowances_dividend_income", period)
            - dividend_allowance,
        )
