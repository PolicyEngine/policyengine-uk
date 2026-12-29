from policyengine_uk.model_api import *


class is_scp_eligible_child(Variable):
    label = "Eligible for Scottish Child Payment"
    documentation = (
        "Whether this child is young enough for Scottish Child Payment in at "
        "least part of the year. In 2022-23 the age limit rose from 6 to 16 on "
        "14 November."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    reference = "https://www.legislation.gov.uk/ssi/2020/351/regulation/18"

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.scottish_child_payment
        age = person("age", period)
        later = p.later_terms
        return (age < p.max_age) | ((later.weeks > 0) & (age < later.max_age))
