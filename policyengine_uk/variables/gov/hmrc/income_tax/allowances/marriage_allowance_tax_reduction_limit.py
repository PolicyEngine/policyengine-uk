from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax_reductions import (
    tax_left_after_earlier_reductions,
)


class marriage_allowance_tax_reduction_limit(Variable):
    value_type = float
    entity = Person
    label = "Tax available for the Marriage Allowance reduction"
    documentation = (
        "The Step 5 Income Tax left after earlier Step 6 reductions. This "
        "amount caps the Marriage Allowance tax reduction under ITA 2007 "
        "s. 29(2) and (3)."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax Act 2007 s. 29(2) and (3)",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/29",
        ),
        dict(
            title="Income Tax Act 2007 s. 27(2)",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/27",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        income_tax = parameters(period).gov.hmrc.income_tax
        return tax_left_after_earlier_reductions(
            person, period, income_tax, "marriage_allowance_tax_reduction"
        )
