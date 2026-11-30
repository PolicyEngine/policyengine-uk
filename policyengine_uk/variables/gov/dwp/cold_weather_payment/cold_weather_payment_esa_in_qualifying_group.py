from policyengine_uk.model_api import *


class cold_weather_payment_esa_in_qualifying_group(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "In an ESA group that qualifies for Cold Weather Payment"
    documentation = (
        "Whether the claimant belongs to the ESA work-related activity group "
        "or support group. Set this for a work-related activity group member "
        "or to correct the model's ESA support component proxy. The "
        "assessment phase alone gives no group membership."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/1988/1724/regulation/1",
        "https://www.legislation.gov.uk/uksi/1988/1724/regulation/1A",
        "https://www.legislation.gov.uk/nisr/2017/51/schedule/1/paragraph/2/made",
    )

    def formula(person, period, parameters):
        return person("esa_includes_support_component", period)
