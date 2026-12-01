from policyengine_uk.model_api import *


class council_tax_reduction_working_age_former_partner_maintenance(Variable):
    value_type = float
    entity = Person
    label = "Former partner maintenance for working-age Council Tax Reduction"
    documentation = (
        "Annual maintenance from a former partner, including a former unmarried cohabitant, "
        "or a payment in lieu by the Secretary of State. Wales and Scotland before April 2022 "
        "use this amount for their family maintenance disregard. Supply the full qualifying "
        "amount here when the pooled spousal maintenance input does not describe it."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/49",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/4/paragraph/48/2022-03-31",
    )

    def formula(person, period, parameters):
        return person("spousal_maintenance_income", period)
