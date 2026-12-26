from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class uses_cdp(Variable):
    label = "Uses the Child Disability Payment award schedule"
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.child_disability_payment
        if not p.in_effect:
            return person.empty_array()
        in_scotland = person.household("country", period) == Country.SCOTLAND
        legacy_age = person("age", period) < p.legacy_maximum_age
        return in_scotland & (
            person("has_transferred_to_cdp", period)
            | (p.legacy_transfer_complete & legacy_age)
        )
