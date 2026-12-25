from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.social_security_scotland.scottish_carer_supplement import (
    carer_support_component,
)


class carer_additional_person_payment(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    label = "Carer Additional Person Payment"
    documentation = (
        "From 15 March 2026, each additional qualifying person brings a "
        "tax-exempt payment for each week Carer Support Payment remains "
        "payable after overlap. We estimate award weeks as for the Scottish "
        "Carer Supplement. The annual snapshot first includes the payment in "
        "2026-27 and misses the March 2026 start."
    )
    reference = [
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14B",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/uksi/2026/93/made",
        "https://www.legislation.gov.uk/uksi/2026/246/made",
    ]

    def formula(person, period, parameters):
        scotland = parameters(period).gov.social_security_scotland
        count = max_(person("carer_additional_people_count", period), 0)
        return count * carer_support_component(
            person,
            period,
            scotland.carer_support_payment.rate,
            scotland.carer_additional_person_payment.rate,
        )
