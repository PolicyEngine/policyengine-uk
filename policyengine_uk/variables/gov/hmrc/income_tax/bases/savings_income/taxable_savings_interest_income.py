from policyengine_uk.model_api import *


class taxable_savings_interest_income(Variable):
    value_type = float
    entity = Person
    label = "Savings income in the Income Tax base"
    documentation = (
        "Adds ordinary savings interest and all other_investment_income, with a floor "
        "of zero. Supply exempt interest through tax_free_savings_income or the "
        "relevant ISA input. The model treats other_investment_income as savings even "
        "where a component may have a different statutory treatment."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 369",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/369",
        ),
        dict(
            title="Income Tax Act 2007 s. 18",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/18",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        standard_interest = person("savings_interest_income", period)
        other_interest = person("other_investment_income", period)
        total_interest = standard_interest + other_interest
        # Exempt interest is a separate additive input, not an allowance
        # against interest from unrelated taxable savings.
        return max_(0, total_interest)
