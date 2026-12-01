from policyengine_uk.model_api import *


class council_tax_reduction_working_age_welsh_prescribed_payments_disregard(Variable):
    value_type = float
    entity = Person
    label = "Welsh working-age Council Tax Reduction disregard for prescribed payments"
    documentation = (
        "Annual Schedule 9 paragraph 20 disregard before the shared cap. The model "
        "applies the prescribed weekly amount to a single payment. Supply the sum "
        "of the individual disregards where there are multiple eligible payments."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/20",
    )

    def formula(person, period, parameters):
        p = parameters(
            period.start.offset(3, "month")
        ).gov.local_authorities.wales.council_tax_reduction.working_age
        return min_(
            max_(
                0,
                person(
                    "council_tax_reduction_working_age_welsh_prescribed_payments",
                    period,
                ),
            ),
            p.prescribed_payment_disregard * WEEKS_IN_YEAR,
        )
