from policyengine_uk.model_api import *


class is_liable_for_household_rent(Variable):
    value_type = bool
    entity = Person
    label = "Liable for the household's rent"
    documentation = (
        "Person-level indicator of liability for the household's rent. By "
        "default the claimant and any partner in the household head's survey "
        "benefit unit, or in a unit flagged as sharing the rent, represent "
        "the rent payers. Supply this flag when their actual liability is "
        "known. Universal Credit and Housing Benefit have separate inputs "
        "for scheme-specific liability decisions."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/24",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12B",
    )

    def formula(person, period, parameters):
        head_family = person.benunit("benunit_contains_household_head", period)
        sharer = person.benunit("liable_for_share_of_household_rent", period)
        return person("is_claimant_or_partner", period) & (head_family | sharer)
