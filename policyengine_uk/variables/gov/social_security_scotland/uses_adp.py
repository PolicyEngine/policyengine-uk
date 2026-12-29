from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class uses_adp(Variable):
    label = "Uses the Adult Disability Payment award schedule"
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.adult_disability_payment
        if not p.in_effect:
            return person.empty_array()
        in_scotland = person.household("country", period) == Country.SCOTLAND
        legacy_age = person("age", period) >= p.minimum_age
        return in_scotland & (
            person("has_transferred_to_adp", period)
            | (p.legacy_transfer_complete & legacy_age)
        )
