from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_difference


class taxable_property_income(Variable):
    value_type = float
    entity = Person
    label = "Amount of property income that is taxable"
    documentation = (
        "Property profits for income tax: property_income and rent-a-room "
        "receipts above the rent-a-room limit, less any finance costs still "
        "deductible (before 2020-21) and the property allowance deduction, "
        "floored at nil. The receipts above the limit are brought into account "
        "in the profits of the same UK property business (s. 797), so a loss "
        "on other lettings in the year comes off them. They are not relievable "
        "receipts for the property allowance. property_income also holds "
        "overseas lettings, a separate business; the model takes a loss in it "
        "as a UK one. "
        "If you override this amount for anyone, enter it for everyone for that year. "
        "Omitted entries count as zero."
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
            title="Income Tax (Trading and Other Income) Act 2005, s. 797",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/797",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 783BB(2)",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783BB",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        return max_(
            0,
            exact_difference(
                person("property_income", period),
                -person("taxable_rent_a_room_income", period),
                person("deductible_property_finance_costs", period),
                person("property_allowance_deduction", period),
            ),
        )
