from policyengine_uk.model_api import *


def is_social_rent(tenure):
    return (tenure == tenure.possible_values.RENT_FROM_COUNCIL) | (
        tenure == tenure.possible_values.RENT_FROM_HA
    )


def social_rent_payers(person, period):
    tenure = person.benunit("benunit_tenure_type", period)
    liable = is_social_rent(tenure) & person(
        "uc_liable_for_qualifying_household_rent", period
    )
    listed = person("uc_listed_adult_rent_payer", period) | person(
        "uc_listed_young_rent_payer", period
    )
    return liable, liable & listed


class uc_social_rent_listed_payer_share(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = "/1"
    label = "Share of joint social rent attributable to listed payers"
    documentation = (
        "The share of a joint social rent payment covered by the listed payers "
        "among all those liable for the same qualifying payment. Listed people "
        "are the single claimant or joint claimants and the children or "
        "qualifying young people for whom they are responsible. "
        "uc_listed_adult_rent_payer defaults to the claimant and partner "
        "roles, and benefit-unit roles are the proxy for responsibility. "
        "The share is one when all common rent "
        "payers are listed or the unit has no payers on that agreement."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/2",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/34",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        liable, listed = social_rent_payers(person, period)
        household_payers = benunit.value_from_first_person(person.household.sum(liable))
        return where(
            benunit.any(liable), benunit.sum(listed) / max_(household_payers, 1), 1
        )
