from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount, exact_difference


class taxable_dividend_income(Variable):
    value_type = float
    entity = Person
    label = "Amount of dividend income that is taxable"
    documentation = (
        "Dividends charged to income tax. Before 2016-17 this is the dividend "
        "plus its tax credit of one-ninth, which counts as income for all "
        "income tax purposes (ITTOIA 2005 s. 398(1)); the credit then comes "
        "off the tax, after any tax reductions. dividend_income is the dividend "
        "paid, without the credit. The model treats every dividend as one "
        "that carries the credit. "
        "If you override this amount for anyone, enter it for everyone for that year. "
        "Omitted entries count as zero."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 383",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/383",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 398, as at 6 April 2015",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/398/2015-04-06",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        dividends = person("dividend_income", period)
        deficiency = person("deficiency_relief", period)
        # Nil from 2016-17.
        credit = parameters(period).gov.hmrc.income_tax.rates.dividend_tax_credit
        if credit:
            # In 64 bits from the dividend entered, so that the total is stored as
            # the nearest number to the exact one.
            gross = exact_amount(dividends) * (1 + credit)
            return max_(0, gross - exact_amount(deficiency))
        return max_(0, exact_difference(dividends, deficiency))
