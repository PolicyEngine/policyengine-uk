from policyengine_uk.model_api import *


class cold_weather_payment_in_excluded_accommodation(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Claimant lives in accommodation excluded by Cold Weather Payment"
    default_value = False
    documentation = (
        "Set this input when the claimant lives in an independent hospital, "
        "an Abbeyfield establishment or a care home, including a residential "
        "or nursing home in Northern Ireland. In England and Wales, also "
        "set it for Polish Resettlement Act accommodation when the claimant "
        "receives a qualifying benefit other than Universal Credit. The "
        "eligibility formula applies the exceptions for a family member "
        "under five or a Child Tax Credit disability element."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/1988/1724/regulation/1A",
        "https://www.legislation.gov.uk/nisr/2010/344/regulation/2/made",
    )
