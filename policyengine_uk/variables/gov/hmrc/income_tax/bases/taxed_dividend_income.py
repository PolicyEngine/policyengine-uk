from policyengine_uk.model_api import *


class taxed_dividend_income(Variable):
    value_type = float
    entity = Person
    label = "Dividend income after deductions and the dividend nil-rate amount"
    documentation = (
        "Deducts allowances and reliefs allocated to dividends and the dividend "
        "nil-rate amount from taxable_dividend_income, with a floor of zero. The "
        "nil-rate amount still occupies its place in the tax bands."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Income Tax Act 2007 s. 13",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/13",
        ),
        dict(
            title="Income Tax Act 2007 s. 13A",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/13A",
        ),
        dict(
            title="Income Tax Act 2007 s. 16",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/16",
        ),
    ]

    def formula(person, period, parameters):
        dividend_allowance = parameters(
            period
        ).gov.hmrc.income_tax.allowances.dividend_allowance
        return max_(
            0,
            person("taxable_dividend_income", period)
            - person("received_allowances_dividend_income", period)
            - dividend_allowance,
        )
