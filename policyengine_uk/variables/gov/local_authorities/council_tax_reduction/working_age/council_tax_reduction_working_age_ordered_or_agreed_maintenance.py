from policyengine_uk.model_api import *


class council_tax_reduction_working_age_ordered_or_agreed_maintenance(Variable):
    value_type = float
    entity = Person
    label = "Ordered or agreed maintenance for working-age Council Tax Reduction"
    documentation = (
        "Annual maintenance paid by a spouse, civil partner, former spouse or former civil "
        "partner under a court order or maintenance agreement, or a payment in lieu by the "
        "Secretary of State. Scotland uses this amount from April 2022. Supply zero to "
        "exclude a voluntary gift recorded in the pooled spousal maintenance input."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/57/2022-04-01",
    )

    def formula(person, period, parameters):
        return person("spousal_maintenance_income", period)
