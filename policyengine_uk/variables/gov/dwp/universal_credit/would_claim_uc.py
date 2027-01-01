from policyengine_uk.model_api import *


class would_claim_uc(Variable):
    value_type = bool
    entity = BenUnit
    label = "Would claim Universal Credit"
    documentation = (
        "Whether this family would claim Universal Credit if eligible. "
        "This defaults to true even when the family reports a legacy award. "
        "It gives no claim date and cannot establish when Income Support "
        "ended. A family that declines may still claim at legacy closure "
        "through would_claim_uc_at_legacy_closure. "
        "Generated stochastically in the dataset using take-up rates."
    )
    definition_period = YEAR

    # No formula - when in dataset, OpenFisca uses dataset value automatically
    # For policy calculator (non-dataset), defaults to True
    default_value = True
