from policyengine_uk.model_api import *


class taxable_dividend_income(Variable):
    value_type = float
    entity = Person
    label = "Dividends in the Income Tax base"
    documentation = (
        "Uses gross dividend income with a floor of zero. For 2015-16, "
        "include any dividend tax credit in the gross input. The model applies "
        "allowances and rates later and gives any life policy deficiency "
        "relief as a separate Step 6 tax reduction."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 383",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/383",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 398 as at 6 April 2015",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/398/2015-04-06",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        return max_(0, person("dividend_income", period))
