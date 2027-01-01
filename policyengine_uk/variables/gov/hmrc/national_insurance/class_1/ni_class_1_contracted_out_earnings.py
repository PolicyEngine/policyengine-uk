from policyengine_uk.model_api import *


class ni_class_1_contracted_out_earnings(Variable):
    label = "Earnings qualifying for contracted-out Class 1 rebates"
    documentation = (
        "For two jobs in 2015–16, enter the combined qualifying earnings "
        "even if no primary contribution was paid or entered. Apply the "
        "limits separately to unrelated jobs before adding the amounts. For "
        "one job whose pay changed during the year, or that ran beyond pension "
        "age, enter each month's own amount too: without it the model spreads "
        "the year's pay evenly."
    )
    entity = Person
    definition_period = MONTH
    value_type = float
    unit = GBP
    defined_for = "ni_class_1_primary_liable"
    reference = "https://www.legislation.gov.uk/ukpga/1993/48/section/41/2015-04-06"

    def formula(person, period, parameters):
        class_1 = parameters(period).gov.hmrc.national_insurance.class_1
        earnings = person("ni_class_1_income", period.this_year)
        return monthly_rebate_band(person, period.this_year, class_1, earnings)


def monthly_rebate_band(person, year, class_1, earnings):
    """Even pay, before testing liability on the month's payday."""
    member = person("is_in_contracted_out_pension_scheme", year)
    director = person("is_full_year_category_a_director", year)

    # SI 2001/1004 regs 8 and 11(2)(b), (4). Directors have an annual
    # period. Round monthly limits up before applying them to pay.
    def annual_limit(weekly):
        annual = weekly * WEEKS_IN_YEAR
        return where(
            director, annual, np.ceil(annual / MONTHS_IN_YEAR) * MONTHS_IN_YEAR
        )

    lower = annual_limit(class_1.thresholds.lower_earnings_limit)
    upper = annual_limit(class_1.contracted_out.upper_accrual_point)
    return member * max_(min_(earnings, upper) - lower, 0) / MONTHS_IN_YEAR
