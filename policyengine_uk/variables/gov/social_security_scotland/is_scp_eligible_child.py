from policyengine_uk.model_api import *


class is_scp_eligible_child(Variable):
    label = "Meets the age limit for Scottish Child Payment"
    documentation = (
        "Whether the child's age is below the modelled age limit. The "
        "model uses annual age in place of age on the date of application. "
        "The original limit was under 6. The limit is under 16 from "
        "14 November 2022. The annual calculation samples the threshold "
        "on 30 April, so fiscal year 2022–23 still uses under 6."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/ssi/2020/351/regulation/18/2021-04-06",
        "https://www.legislation.gov.uk/ssi/2020/351/regulation/18",
        "https://www.legislation.gov.uk/ssi/2022/336/regulation/4/made",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.scottish_child_payment
        age = person("age", period)
        max_age = p.max_age
        return age < max_age
