from policyengine_uk.model_api import *


class uc_social_rent_listed_payer_share(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = "/1"
    label = "Share of joint social rent attributable to listed payers"
    documentation = (
        "The share of a joint social rent payment covered by the listed payers "
        "among all those liable for the same payment. The model uses the "
        "household rent payer flags for the common rent payment. Listed people "
        "are the claimant, their partner and the children or qualifying young "
        "people for whom they are responsible, using benefit-unit roles as the "
        "proxy for responsibility. The share is one when there are no payers "
        "outside that list."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/2",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/34",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        liable = person("is_liable_for_household_rent", period)
        listed = person("is_claimant_or_partner", period) | (
            person("uc_listed_young_rent_payer", period)
        )
        all_payers = benunit.value_from_first_person(person.household.sum(liable))
        listed_payers = benunit.sum(liable & listed)
        return where(all_payers > listed_payers, listed_payers / max_(all_payers, 1), 1)
