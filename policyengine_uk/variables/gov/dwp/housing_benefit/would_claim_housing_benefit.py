from policyengine_uk.model_api import *
from policyengine_uk.utils.data_source import built_from_data


class would_claim_housing_benefit(Variable):
    value_type = bool
    entity = BenUnit
    label = "Would claim Housing Benefit"
    documentation = (
        "Whether the family would claim Housing Benefit if eligible. A "
        "positive family total for reported Housing Benefit counts as a "
        "claim. For a hand-entered situation the model also uses "
        "claims_all_entitled_benefits, which defaults to true when the seven "
        "means-tested benefit reports it checks total less than £1. "
        "Data-built simulations use the Housing Benefit report alone. The "
        "same take-up rules apply in specified or temporary accommodation. "
        "A caller can also supply this flag directly."
    )
    definition_period = YEAR

    def formula(benunit, period, parameters):
        reported_hb = add(benunit, period, ["housing_benefit_reported"]) > 0
        # A data-built simulation claims only for families that report
        # Housing Benefit. A hand-entered family also claims under the
        # per-family take-up rule.
        if built_from_data(benunit.simulation):
            return reported_hb
        return benunit("claims_all_entitled_benefits", period) | reported_hb
