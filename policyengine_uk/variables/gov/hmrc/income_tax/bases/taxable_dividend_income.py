from policyengine_uk.model_api import *


class taxable_dividend_income(Variable):
    value_type = float
    entity = Person
    label = "Dividends in the Income Tax base"
    documentation = (
        "Uses dividend income with a floor of zero. The model applies "
        "allowances and rates later and gives any life policy deficiency "
        "relief as a separate Step 6 tax reduction."
    )
    definition_period = YEAR
    reference = dict(
        title="Income Tax (Trading and Other Income) Act 2005 s. 383",
        href="https://www.legislation.gov.uk/ukpga/2005/5/section/383",
    )
    unit = GBP

    def formula(person, period, parameters):
        return max_(0, person("dividend_income", period))
