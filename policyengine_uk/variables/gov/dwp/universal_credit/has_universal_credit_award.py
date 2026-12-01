from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input


class has_universal_credit_award(Variable):
    label = "Has a Universal Credit award"
    documentation = (
        "The claimant or couple claims Universal Credit and qualifies before "
        "the benefit cap and debt deductions, reports a positive payment "
        "personally, or supplies a positive payment for their benefit unit. "
        "A positive estimate before the cap only counts when there is a claim."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = bool

    def formula(benunit, period, parameters):
        # Read supplied payments without calculating the benefit cap, which
        # can itself depend on a passported Housing Benefit award.
        payment = supplied_input(benunit, "universal_credit", period)
        paid = payment > 0 if payment is not None else False
        person = benunit.members
        reported = benunit.any(
            person("is_claimant_or_partner", period)
            & (person("universal_credit_reported", period) > 0)
        )
        return (
            paid
            | reported
            | (
                benunit("claims_universal_credit", period)
                & benunit("is_uc_entitled", period)
            )
        )
