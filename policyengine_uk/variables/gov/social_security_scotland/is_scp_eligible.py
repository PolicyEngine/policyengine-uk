from policyengine_uk.model_api import *
from policyengine_uk.utils.scottish_child_payment import (
    receives_qualifying_benefit_besides_universal_credit,
)


class is_scp_eligible(Variable):
    label = "Eligible for Scottish Child Payment"
    documentation = (
        "Whether this person is eligible for Scottish Child Payment. "
        "Requires: eligible child, in Scotland, family receives qualifying benefit."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    reference = "https://www.legislation.gov.uk/ssi/2020/351/contents"

    def formula(person, period, parameters):
        # Check if household is in Scotland
        in_scotland = person.household("country", period).decode_to_str() == "SCOTLAND"

        # Get SCP parameters
        p = parameters(period).gov.social_security_scotland.scottish_child_payment
        later = p.later_terms

        # SCP is only available when an amount is paid in some week of the year
        # (i.e., from February 2021).
        scp_available = (p.amount > 0) | ((later.weeks > 0) & (later.amount > 0))

        # Check if child is eligible (age requirement)
        is_eligible_child = person("is_scp_eligible_child", period)

        # Check if family receives a qualifying benefit
        qb = p.qualifying_benefits
        benunit = person.benunit

        receives_uc = (benunit("universal_credit", period) > 0) & qb.universal_credit
        receives_qualifying_benefit = (
            receives_uc
            | receives_qualifying_benefit_besides_universal_credit(benunit, period, qb)
        )

        return (
            in_scotland
            & scp_available
            & is_eligible_child
            & receives_qualifying_benefit
        )
