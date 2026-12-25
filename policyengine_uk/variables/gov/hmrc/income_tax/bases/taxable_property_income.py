from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import (
    exact_amount_if_unique,
    exact_difference,
)


class taxable_property_income(Variable):
    value_type = float
    entity = Person
    label = "Amount of property income that is taxable"
    documentation = (
        "Property profits for income tax: property_income less any finance "
        "costs still deductible (before 2020-21) and the property allowance "
        "deduction, floored at nil. The formula adds rent-a-room receipts "
        "above the rent-a-room limit, which are profits of the same UK "
        "property business but are not relievable receipts for the property "
        "allowance."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 268",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/268",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 272A",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/272A",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 783BB(2)",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783BB",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        # To the penny, so that it adds up to exactly a limit where it should.
        profit = exact_difference(
            person("property_income", period),
            person("deductible_property_finance_costs", period),
            person("property_allowance_deduction", period),
        )
        return max_(0, profit) + exact_amount_if_unique(
            person("taxable_rent_a_room_income", period)
        )
