from policyengine_uk.model_api import *
from policyengine_uk.utils.scottish_child_payment import (
    annual_scottish_child_payment,
    qualifying_months,
)


class scottish_child_payment(Variable):
    label = "Scottish Child Payment"
    documentation = (
        "Scottish Child Payment amount for this child. "
        "Paid to eligible children in families receiving qualifying benefits. "
        "Where the rate or the age limit changes partway through a year, the "
        "weeks after the change take the later terms: seven weeks at the start "
        "of the scheme in 2020-21, and 20 weeks at £25 for children under 16 "
        "in 2022-23. A Universal Credit award that lasts for some months of "
        "the year pays for its own weeks."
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
        # Get SCP parameters
        p = parameters(period).gov.social_security_scotland.scottish_child_payment
        months = qualifying_months(person, period, parameters)
        annual_amount = annual_scottish_child_payment(p, person("age", period), months)

        # Child-level take-up (generated stochastically in dataset)
        would_claim = person("would_claim_scp", period)

        return annual_amount * would_claim
