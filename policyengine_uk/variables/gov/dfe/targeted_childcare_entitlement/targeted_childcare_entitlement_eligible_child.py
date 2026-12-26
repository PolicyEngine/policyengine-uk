from policyengine_uk.model_api import *


class targeted_childcare_entitlement_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Targeted childcare eligibility before the birthday and school tests"
    definition_period = YEAR
    documentation = (
        "Family benefit eligibility or a looked-after child in England "
        "identified through the foster care plan input. The latter route "
        "is independent of income and applies only to that child."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/2147/regulation/1",
        "https://www.legislation.gov.uk/uksi/2014/2147/regulation/3",
        "https://www.legislation.gov.uk/uksi/2014/2147/regulation/4",
    )

    def formula(person, period, parameters):
        country = person.household("country", period)
        placement = (
            (country == country.possible_values.ENGLAND)
            & person("is_looked_after_child", period)
            & person("foster_child_work_agreed_for_free_hours", period)
        )
        return (
            person.benunit("targeted_childcare_entitlement_eligible", period)
            | placement
        )
