from policyengine_uk.model_api import *


class council_tax_reduction_working_age_welsh_prescribed_payments(Variable):
    value_type = float
    entity = Person
    label = (
        "Welsh working-age Council Tax Reduction prescribed payments subject to the cap"
    )
    documentation = (
        "Annual payments in Welsh Schedule 9 paragraph 20, after any separate exemptions "
        "and before the shared cap. The model uses the Armed Forces Compensation Scheme "
        "amount as a proxy for a single eligible payment. Supply the applicable amount "
        "where this proxy does not describe the payments."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/20",
    )

    def formula(person, period, parameters):
        return person("afcs", period)
