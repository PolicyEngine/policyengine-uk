from policyengine_uk.model_api import *


class ni_class_4_main(Variable):
    value_type = float
    entity = Person
    label = "NI Class 4 main contributions"
    definition_period = YEAR
    unit = GBP
    defined_for = "ni_class_4_liable"
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/15"

    def formula(person, period, parameters):
        class_4 = parameters(period).gov.hmrc.national_insurance.class_4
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
        return main_rate_income * class_4.contribution_scale.components[1].rate
