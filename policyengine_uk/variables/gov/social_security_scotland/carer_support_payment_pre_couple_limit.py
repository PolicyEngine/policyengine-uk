from policyengine_uk.model_api import *
from policyengine_uk.utils.carer_support_payment import (
    carer_support_payment_conditions,
)


class carer_support_payment_pre_couple_limit(Variable):
    value_type = float
    entity = Person
    label = "Carer Support Payment before the couple and overlap restrictions"
    documentation = (
        "The existing age, education, caring, earnings and take-up calculation before "
        "the same-person couple restriction and overlapping-benefit adjustment. "
        "This candidate amount is not final entitlement or payment."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2018/9/part/4",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/3",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/4",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/5",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/13",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14",
        "https://www.legislation.gov.uk/ssi/2023/302/schedule/2/paragraph/4",
    )

    def formula(person, period, parameters):
        if period.start.year < 2025:
            return person.empty_array()
        entitled, _ = carer_support_payment_conditions(person, period, parameters)
        rate = parameters(
            period
        ).gov.social_security_scotland.carer_support_payment.rate
        return entitled * rate * WEEKS_IN_YEAR
