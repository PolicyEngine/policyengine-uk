from policyengine_uk.model_api import *
from policyengine_uk.utils.employee_ni import contracted_out_primary, director_paydays


class ni_class_4(Variable):
    value_type = float
    entity = Person
    label = "NI Class 4 contributions"
    definition_period = YEAR
    unit = GBP
    defined_for = "ni_class_4_liable"
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/15"

    def formula(person, period, parameters):
        class_4 = parameters(period).gov.hmrc.national_insurance.class_4
        # Schedule 2: Class 4 is charged on the Chapter 2 trade profits less
        # the para 3 loss reliefs; Class 1 contributions are not a deduction.
        profits = person("ni_class_4_profits", period)
        add_rate_income = max_(
            profits - class_4.contribution_scale.components[2].threshold,
            0,
        )
        # Nil where a reform puts the upper limit below the lower one.
        main_rate_income = max_(
            max_(
                profits - class_4.contribution_scale.components[1].threshold,
                0,
            )
            - add_rate_income,
            0,
        )
        pre_maximum_amount = (
            main_rate_income * class_4.contribution_scale.components[1].rate
            + add_rate_income * class_4.contribution_scale.components[2].rate
        )
        maximum_amount = person("ni_class_4_maximum", period)
        # Regulation 100(1): the annual maximum applies only where primary
        # Class 1 (or, before 6 April 2024, Class 2) contributions are also
        # payable for the year.
        includes_class_2 = class_4.annual_maximum.includes_class_2
        maximum_applies = (person("ni_class_1_employee", period) > 0) | np.logical_and(
            includes_class_2, person("ni_class_2", period) > 0
        )
        if period.start.year == 2015:
            # A section 41 rebate can absorb the entire primary contribution.
            class_1 = parameters(period).gov.hmrc.national_insurance.class_1
            paydays = director_paydays(person, period)
            maximum_applies |= (
                contracted_out_primary(person, period, class_1, paydays) > 0
            )
        return max_(
            where(
                maximum_applies,
                min_(pre_maximum_amount, maximum_amount),
                pre_maximum_amount,
            ),
            0,
        )
