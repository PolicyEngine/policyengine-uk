from policyengine_uk.model_api import *


class taxed_income(Variable):
    value_type = float
    entity = Person
    label = "Non-savings taxable income plus positive-rate savings and dividends"
    documentation = (
        "Adds non_savings_taxable_income, taxed_savings_income and "
        "taxed_dividend_income. The savings and dividend amounts exclude income "
        "charged at their zero rates."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Income Tax Act 2007 s. 12",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/12",
        ),
        dict(
            title="Income Tax Act 2007 s. 12A",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/12A",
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

    # Property income is taxed income too: non_savings_taxable_income adds it
    # to earned_taxable_income, which leaves it out because
    # property_income_tax taxes it separately.
    adds = [
        "non_savings_taxable_income",
        "taxed_savings_income",
        "taxed_dividend_income",
    ]
