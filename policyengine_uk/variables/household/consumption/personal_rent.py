from policyengine_uk.model_api import *
from policyengine_uk.utils.contributed_rent import (
    rent_multiplier,
    rent_owed_as_recorded,
)


class personal_rent(Variable):
    value_type = float
    entity = Person
    label = "Rent liable"
    documentation = (
        "The rent this person is liable for. Each family's share of the "
        "household's rent (see share_of_household_rent) sits on one person: "
        "the household head for the household head's family, otherwise the "
        "family's head. Anything a person pays the householder as a boarder "
        "or lodger is their own. Where the household head's family is the "
        "only one liable, the household head carries the whole rent. "
        "The contributed change to rents "
        "(gov.contrib.policyengine.economy.rent) is included, unless this "
        "rent is supplied or a reform gives it another formula. Both of those "
        "give the rent before that change, so a formula put in place of this "
        "one must not start from this one's result, which is already raised."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/24",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12B",
    )

    def formula(person, period, parameters):
        return rent_owed_as_recorded(person, period) * rent_multiplier(person, period)
