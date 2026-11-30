from policyengine_uk.model_api import *


class scottish_child_payment(Variable):
    label = "Scottish Child Payment"
    documentation = (
        "The model attributes Scottish Child Payment to each eligible child "
        "whose responsible adult would claim. The responsible adult receives "
        "the award under the regulations. The model uses 52 weekly rates "
        "for a full year and omits the doubled rate in the event of the "
        "child's death."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    defined_for = "is_scp_eligible"
    reference = [
        "https://www.legislation.gov.uk/ssi/2020/351/regulation/18",
        "https://www.legislation.gov.uk/ssi/2020/351/regulation/20",
        "https://www.gov.scot/policies/social-security/scottish-child-payment/",
    ]

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.scottish_child_payment
        weekly_amount = p.amount
        would_claim = person("would_claim_scp", period)
        return weekly_amount * WEEKS_IN_YEAR * would_claim
