from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    add_exact_with_statutory_marriage_allowance,
)
from policyengine_uk.utils.single_precision import exact_difference


class taxable_self_employment_income(Variable):
    value_type = float
    entity = Person
    label = "Amount of trading income that is taxable"
    documentation = (
        "If you override this amount for anyone, enter it for everyone for that year. "
        "Omitted entries count as zero."
    )
    definition_period = YEAR
    reference = dict(
        title="Income Tax Act (Trading and Other Income) 2005, s. 5",
        href="https://www.legislation.gov.uk/ukpga/2005/5/section/5",
    )
    unit = GBP

    def formula(person, period, parameters):
        self_employment_income = person("self_employment_income", period)
        deductions_list = parameters(
            period
        ).gov.hmrc.income_tax.bases.taxable_self_employment_income_deductions
        # To the penny, so that it adds up to exactly a limit where it should.
        deductions = add_exact_with_statutory_marriage_allowance(
            person, period, deductions_list, "taxable_self_employment_income_deductions"
        )
        return max_(0, exact_difference(self_employment_income, deductions))
