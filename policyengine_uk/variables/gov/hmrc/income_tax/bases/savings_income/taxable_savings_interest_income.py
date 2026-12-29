from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_difference


class taxable_savings_interest_income(Variable):
    value_type = float
    entity = Person
    label = "Amount of savings interest which is taxable"
    documentation = (
        "If you override this amount for anyone, enter it for everyone for that year. "
        "Omitted entries count as zero."
    )
    definition_period = YEAR
    reference = dict(
        title="Income Tax Act (Trading and Other Income) 2005, s. 369",
        href="https://www.legislation.gov.uk/ukpga/2005/5/section/369",
    )
    unit = GBP

    def formula(person, period, parameters):
        standard_interest = person("savings_interest_income", period)
        other_interest = person("other_investment_income", period)
        # To the penny, so that it adds up to exactly a limit where it should.
        total_interest = exact_difference(standard_interest, -other_interest)
        # Exempt interest is a separate additive input, not an allowance
        # against interest from unrelated taxable savings.
        return max_(0, total_interest)
