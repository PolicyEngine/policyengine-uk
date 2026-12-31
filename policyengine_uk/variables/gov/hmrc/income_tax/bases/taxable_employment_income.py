from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import exact_total
from policyengine_uk.utils.single_precision import exact_difference


def taxable_earnings(person, period):
    """Pay and benefits less deductions, to the penny, before it is stored."""
    pay = person("employment_income", period)
    deductions = exact_total(person, period, "employment_deductions")
    benefits = exact_total(person, period, "employment_benefits")
    # Benefits code earnings (ITEPA 2003 s. 63), held apart from pay and
    # statutory pay because Class 1 NICs and the means tests' earnings
    # leave them out.
    benefits_in_kind = person("benefits_in_kind", period)
    # Add to the penny. A 32-bit sum above £65,536 can be nearer another one.
    return max_(
        0,
        exact_difference(pay, -benefits, -benefits_in_kind, deductions),
    )


class taxable_employment_income(Variable):
    value_type = float
    entity = Person
    label = "Net taxable earnings"
    documentation = (
        "If you override this amount for anyone, enter it for everyone for that year. "
        "Omitted entries count as zero."
    )
    definition_period = YEAR
    reference = dict(
        title="Income Tax (Earnings and Pensions) Act 2003, s. 11",
        href="https://www.legislation.gov.uk/ukpga/2003/1/section/11",
    )
    unit = GBP

    def formula(person, period, parameters):
        return taxable_earnings(person, period)
