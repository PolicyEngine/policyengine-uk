from policyengine_uk.model_api import *


class property_finance_costs_relievable(Variable):
    value_type = float
    entity = Person
    label = "residential property finance costs available for relief"
    documentation = (
        "Adds the non-deductible share of the supplied current-year finance costs to "
        "the supplied amount brought forward."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 274A(2) to (6)",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/274A",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 274AA(4)",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/274AA",
        ),
    ]

    def formula(person, period, parameters):
        p = parameters(period).gov.hmrc.income_tax.reliefs.property_finance_costs
        current_year = p.disallowed_share * person("property_finance_costs", period)
        return current_year + person("property_finance_costs_brought_forward", period)
