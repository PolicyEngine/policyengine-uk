from policyengine_uk.model_api import *


class ni_class_1_contracted_out_earnings(Variable):
    label = "Earnings qualifying for contracted-out Class 1 rebates"
    entity = Person
    definition_period = MONTH
    value_type = float
    unit = GBP
    defined_for = "ni_class_1_primary_liable"
    reference = "https://www.legislation.gov.uk/ukpga/1993/48/section/41/2015-04-06"

    def formula(person, period, parameters):
        class_1 = parameters(period).gov.hmrc.national_insurance.class_1
        # Use the same 52 weekly limits and even pay as the primary charge.
        lower = class_1.thresholds.lower_earnings_limit * WEEKS_IN_YEAR
        upper = class_1.contracted_out.upper_accrual_point * WEEKS_IN_YEAR
        earnings = person("ni_class_1_income", period.this_year)
        member = person("is_in_contracted_out_pension_scheme", period.this_year)
        return member * max_(min_(earnings, upper) - lower, 0) / MONTHS_IN_YEAR
