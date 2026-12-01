from policyengine_uk.model_api import *


class warm_home_discount_customer_or_partner(Variable):
    value_type = bool
    entity = Person
    label = "Potential Warm Home Discount customer or their partner"
    definition_period = YEAR
    documentation = (
        "Whether this person can supply the household’s qualifying benefit "
        "through their own electricity account or their co-resident partner’s. "
        "When the household has no account information, every member can "
        "supply the benefit for the conditional rebate estimate."
    )

    def formula(person, period, parameters):
        status = person("warm_home_discount_account_status", period)
        named = status == status.possible_values.NAMED
        has_account_information = person.household.any(
            status != status.possible_values.UNKNOWN
        )
        claimant_or_partner = person("is_claimant_or_partner", period)
        named_in_couple = person.benunit.any(named & claimant_or_partner)
        return (
            ~has_account_information | named | (claimant_or_partner & named_in_couple)
        )
