from policyengine_uk.model_api import *
from policyengine_uk.utils.scottish_child_payment import (
    scottish_child_payment_weekly_rate,
)


class scottish_child_payment(Variable):
    label = "Scottish Child Payment"
    documentation = (
        "Scottish Child Payment amount for this child. "
        "Pays eligible children in families receiving qualifying benefits. "
        "Weights the weekly rate and age limit together over the fiscal year."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    defined_for = "is_scp_eligible"
    reference = [
        "https://www.legislation.gov.uk/ssi/2020/351/contents",
        "https://www.gov.scot/policies/social-security/scottish-child-payment/",
    ]

    def formula(person, period, parameters):
        weekly_amount = scottish_child_payment_weekly_rate(person, period, parameters)
        return weekly_amount * WEEKS_IN_YEAR * person("would_claim_scp", period)
